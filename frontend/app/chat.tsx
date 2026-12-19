"use client";

import { FormEvent, KeyboardEvent, useEffect, useRef, useState } from "react";
import { askQuestion, Citation, HistoryTurn, StageName } from "./api";
import styles from "./chat.module.css";

const MIN_LENGTH = 3; // same limits as the backend
const MAX_LENGTH = 500;
const MAX_HISTORY = 3;
const MAX_HISTORY_ANSWER = 2000;
const EXAMPLES = [
  "How do I reset my password?",
  "What's the maximum number of rows I can export to CSV?",
  "When are invoices sent?",
  "How do I set up single sign-on?",
];
const STAGE_TEXT: Record<StageName, string> = {
  understanding: "Reading the conversation…",
  searching: "Searching the documentation…",
  checking: "Checking whether the docs answer this…",
  writing: "Writing the answer…",
};

type Turn = {
  id: number;
  question: string;
  state: StageName | "answered" | "partial" | "no_answer" | "error" | "stopped";
  text: string;
  notCovered: string;
  interpretedAs: string;
  citations: Citation[];
};

const isPending = (turn?: Turn) => turn !== undefined && turn.state in STAGE_TEXT;

/** The last few finished exchanges, so the backend can work out what a follow-up refers to. */
function recentHistory(turns: Turn[]): HistoryTurn[] {
  return turns
    .filter((t) => ["answered", "partial", "no_answer"].includes(t.state))
    .slice(-MAX_HISTORY)
    .map((t) => ({
      // The full form, so "and for X?" after "and for Y?" still has its topic.
      question: t.interpretedAs || t.question,
      answer: t.text.slice(0, MAX_HISTORY_ANSWER),
    }));
}

/** The conversation. Remount it (with a new key) to start a new chat. */
export default function Chat() {
  const [turns, setTurns] = useState<Turn[]>([]);
  const [input, setInput] = useState("");
  const nextId = useRef(0);
  const abort = useRef<AbortController | null>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);
  const followRef = useRef(true); // false once the user scrolls up to read

  const loading = isPending(turns.at(-1));
  const canSend = !loading && input.trim().length >= MIN_LENGTH;

  useEffect(() => {
    const el = scrollRef.current;
    if (el && followRef.current) el.scrollTop = el.scrollHeight;
  }, [turns]);

  useEffect(() => () => abort.current?.abort(), []); // stop the request when the chat is closed

  function trackScroll() {
    const el = scrollRef.current;
    if (el) followRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 80;
  }

  async function ask(text: string) {
    const question = text.trim();
    if (loading || question.length < MIN_LENGTH) return;

    const id = nextId.current++;
    const update = (change: (turn: Turn) => Partial<Turn>) =>
      setTurns((all) => all.map((t) => (t.id === id ? { ...t, ...change(t) } : t)));

    const controller = new AbortController();
    abort.current = controller;
    followRef.current = true;
    setTurns((all) => [...all, { id, question, state: "searching", text: "", notCovered: "", interpretedAs: "", citations: [] }]);
    setInput("");
    inputRef.current?.focus();

    try {
      const result = await askQuestion(question, recentHistory(turns), controller.signal, {
        onStage: (state) => update(() => ({ state })),
        onDelta: (delta) => update((t) => ({ text: t.text + delta })),
      });
      update(() => ({
        state: result.status,
        text: result.answer,
        notCovered: result.not_covered,
        interpretedAs: result.interpreted_as,
        citations: result.citations,
      }));
    } catch (err) {
      if (controller.signal.aborted) update(() => ({ state: "stopped" }));
      // Replaces any partial text: half an answer without sources could mislead.
      else update(() => ({ state: "error", text: err instanceof Error ? err.message : String(err) }));
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    ask(input);
  }

  function onKeyDown(e: KeyboardEvent) {
    // isComposing: Enter is confirming a character in an input method editor, not sending.
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      ask(input);
    }
  }

  return (
    <>
      <div className={styles.scroll} ref={scrollRef} onScroll={trackScroll}>
        {turns.length === 0 ? (
          <div className={styles.welcome}>
            <h2>What would you like to know?</h2>
            <p>Answers come only from the Solstice documentation, with the source shown.</p>
            <div className={styles.examples}>
              {EXAMPLES.map((q) => (
                <button key={q} type="button" onClick={() => ask(q)}>
                  {q}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className={styles.thread}>
            {turns.map((turn) => (
              <div key={turn.id} className={styles.turn}>
                <p className={styles.question}>{turn.question}</p>
                <Reply turn={turn} />
              </div>
            ))}
          </div>
        )}
      </div>

      <footer className={styles.footer}>
        <form className={styles.composer} onSubmit={submit}>
          <textarea
            ref={inputRef}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={onKeyDown}
            placeholder="Ask a question"
            aria-label="Your question"
            rows={1}
            maxLength={MAX_LENGTH}
            autoFocus
          />
          {loading ? (
            <button type="button" aria-label="Stop" onClick={() => abort.current?.abort()}>
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <rect x="7" y="7" width="10" height="10" rx="1.5" fill="currentColor" />
              </svg>
            </button>
          ) : (
            <button type="submit" aria-label="Send" disabled={!canSend}>
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <path d="M12 19V5M6 11l6-6 6 6" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" />
              </svg>
            </button>
          )}
        </form>
        <p>Answers come only from the documentation. Follow-ups use your last {MAX_HISTORY} questions.</p>
      </footer>
    </>
  );
}

function Reply({ turn }: { turn: Turn }) {
  const { state, text, notCovered, interpretedAs, citations } = turn;

  if (isPending(turn) && !text) {
    return (
      <p className={styles.stage} role="status">
        {STAGE_TEXT[state as StageName]}
      </p>
    );
  }
  if (state === "error") {
    return (
      <p className={styles.error} role="alert">
        {text}
      </p>
    );
  }
  return (
    <div className={styles.reply} aria-live="polite" aria-busy={isPending(turn)}>
      {interpretedAs && <p className={styles.note}>Understood as: {interpretedAs}</p>}
      {text && <p className={isPending(turn) ? styles.streaming : undefined}>{text}</p>}
      {state === "stopped" && (
        <p className={styles.note}>{text ? "Stopped. This answer is incomplete." : "Stopped."}</p>
      )}
      {state === "partial" && (
        <p className={styles.note}>
          This is only part of the answer.{" "}
          {notCovered ? `Our documentation doesn't cover: ${notCovered}` : "Contact support for the rest."}
        </p>
      )}
      {state === "no_answer" && (
        <p className={styles.note}>
          Our documentation doesn&apos;t fully cover this. Try rewording it, asking one thing at a
          time, or contacting support.
        </p>
      )}
      {citations.length > 0 && (
        <div className={styles.sources}>
          <h3>Sources</h3>
          {citations.map((c, i) => (
            <details key={i}>
              <summary>
                {c.title}
                {c.page ? `, page ${c.page}` : ""}
              </summary>
              <blockquote>{c.excerpt}</blockquote>
            </details>
          ))}
        </div>
      )}
    </div>
  );
}
