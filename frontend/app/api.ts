// Set in .env.local; inlined into the browser bundle at build time.
const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");
// Only if the backend sets APP_API_KEY. Anything NEXT_PUBLIC_ is visible to every visitor.
const API_KEY = process.env.NEXT_PUBLIC_API_KEY;

// Answers usually take 2-6 s. This leaves room for a cold start (~10 s) and one slow retry.
const TIMEOUT_MS = 60_000;

const UNREACHABLE = "Couldn't reach the assistant. Please try again in a moment.";

export type Citation = { doc_id: string; title: string; excerpt: string; page: number | null };
export type Answer = {
  status: "answered" | "partial" | "no_answer";
  answer: string;
  not_covered: string;
  citations: Citation[];
  interpreted_as: string; // for a follow-up: the full question that was answered
};
export type HistoryTurn = { question: string; answer: string };
export type StageName = "understanding" | "searching" | "checking" | "writing";

type StreamEvent =
  | { type: "stage"; stage: StageName }
  | { type: "delta"; text: string }
  | { type: "done"; result: Answer }
  | { type: "error"; message: string };

type Handlers = { onStage: (stage: StageName) => void; onDelta: (text: string) => void };

/** The "detail" of an error response. It is a string for our own errors, a list for validation. */
async function errorDetail(res: Response, fallback: string): Promise<string> {
  const body = await res.json().catch(() => null);
  return typeof body?.detail === "string" ? body.detail : fallback;
}

/**
 * Asks the backend, reporting progress as it streams, and returns the final answer.
 * Throws an Error whose message can be shown to the user. `signal` lets the user stop it.
 */
export async function askQuestion(
  question: string,
  history: HistoryTurn[],
  signal: AbortSignal,
  { onStage, onDelta }: Handlers
): Promise<Answer> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (API_KEY) headers["X-API-Key"] = API_KEY;

  let res: Response;
  try {
    res = await fetch(`${API_URL}/ask/stream`, {
      method: "POST",
      headers,
      body: JSON.stringify({ question, history }),
      signal: AbortSignal.any([signal, AbortSignal.timeout(TIMEOUT_MS)]),
    });
  } catch {
    // Network failure, CORS rejection or timeout: the browser doesn't say which.
    throw new Error(UNREACHABLE);
  }

  if (!res.ok || !res.body) {
    throw new Error(
      await errorDetail(res, "That question couldn't be processed. Please reword it and try again.")
    );
  }

  for await (const event of readEvents(res.body)) {
    if (event.type === "stage") onStage(event.stage);
    else if (event.type === "delta") onDelta(event.text);
    else if (event.type === "done") return event.result;
    else throw new Error(event.message);
  }
  // The stream ended without "done": whatever was shown may be incomplete.
  throw new Error(UNREACHABLE);
}

/** One JSON event per line. A network chunk can end in the middle of a line or a character. */
async function* readEvents(body: ReadableStream<Uint8Array>): AsyncGenerator<StreamEvent> {
  const reader = body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  try {
    while (true) {
      const { done, value } = await reader.read().catch(() => {
        throw new Error(UNREACHABLE);
      });
      if (done) return;
      buffer += decoder.decode(value, { stream: true });
      const lines = buffer.split("\n");
      buffer = lines.pop() ?? "";
      for (const line of lines) if (line) yield JSON.parse(line);
    }
  } finally {
    reader.cancel().catch(() => {});
  }
}

// Document management. The passcode is typed by the admin and checked by the backend on every call.

export type UploadedDocument = { doc_id: string; title: string; pages: number };
export type Passage = { page: number; text: string };

async function adminRequest(passcode: string, path: string, init?: RequestInit): Promise<Response> {
  // Header values can't contain every character; the backend would reject these anyway.
  if (!/^[\x20-\x7e]+$/.test(passcode)) throw new Error("Wrong passcode.");
  const headers: Record<string, string> = { "X-Admin-Passcode": passcode };
  if (API_KEY) headers["X-API-Key"] = API_KEY;

  let res: Response;
  try {
    res = await fetch(`${API_URL}/documents${path}`, {
      ...init,
      headers,
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch {
    throw new Error("Couldn't reach the server. Please try again in a moment.");
  }
  if (!res.ok) throw new Error(await errorDetail(res, "Something went wrong. Please try again."));
  return res;
}

export async function listDocuments(passcode: string): Promise<UploadedDocument[]> {
  return (await adminRequest(passcode, "")).json();
}

export async function uploadDocument(passcode: string, file: File): Promise<UploadedDocument> {
  const body = new FormData();
  body.append("file", file);
  return (await adminRequest(passcode, "", { method: "POST", body })).json();
}

export async function getPassages(passcode: string, docId: string): Promise<Passage[]> {
  return (await adminRequest(passcode, `/${encodeURIComponent(docId)}`)).json();
}

export async function deleteDocument(passcode: string, docId: string): Promise<void> {
  await adminRequest(passcode, `/${encodeURIComponent(docId)}`, { method: "DELETE" });
}
