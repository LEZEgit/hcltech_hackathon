// Set in .env.local; inlined into the browser bundle at build time.
const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");
// Only if the backend sets APP_API_KEY. Anything NEXT_PUBLIC_ is visible to every visitor.
const API_KEY = process.env.NEXT_PUBLIC_API_KEY;

// Answers usually take 2-6 s. This leaves room for a cold start (~10 s) and one slow retry.
const TIMEOUT_MS = 60_000;

export type Citation = { doc_id: string; title: string; excerpt: string };
export type Answer = { status: "answered" | "no_answer"; answer: string; citations: Citation[] };

/** Asks the backend. Throws an Error whose message can be shown to the user. */
export async function askQuestion(question: string): Promise<Answer> {
  const headers: Record<string, string> = { "Content-Type": "application/json" };
  if (API_KEY) headers["X-API-Key"] = API_KEY;

  let res: Response;
  try {
    res = await fetch(`${API_URL}/ask`, {
      method: "POST",
      headers,
      body: JSON.stringify({ question }),
      signal: AbortSignal.timeout(TIMEOUT_MS),
    });
  } catch {
    // Network failure, CORS rejection or timeout: the browser doesn't say which.
    throw new Error("Couldn't reach the assistant. Please try again in a moment.");
  }
  if (res.ok) return res.json();

  const body = await res.json().catch(() => null);
  // "detail" is a string for our own errors, and a list for validation errors.
  throw new Error(
    typeof body?.detail === "string"
      ? body.detail
      : "That question couldn't be processed. Please reword it and try again."
  );
}
