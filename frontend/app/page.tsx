"use client";

import { FormEvent, useState } from "react";
import { Answer, askQuestion } from "./api";
import styles from "./page.module.css";

const MAX_LENGTH = 500; // same limit as the backend
const EXAMPLES = [
  "How do I reset my password?",
  "What's the maximum number of rows I can export to CSV?",
  "When are invoices sent?",
];

type Result = { kind: "answer"; data: Answer } | { kind: "error"; message: string };
type Exchange = { id: number; question: string; result?: Result };

export default function Home() {
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [input, setInput] = useState("");
  const loading = exchanges.length > 0 && !exchanges[0].result;

  async function ask(text: string) {
    const question = text.trim();
    if (question.length < 3 || loading) return;

    const id = exchanges.length;
    setExchanges((prev) => [{ id, question }, ...prev]);
    setInput("");

    let result: Result;
    try {
      result = { kind: "answer", data: await askQuestion(question) };
    } catch (err) {
      result = { kind: "error", message: err instanceof Error ? err.message : String(err) };
    }
    setExchanges((prev) => prev.map((e) => (e.id === id ? { ...e, result } : e)));
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    ask(input);
  }

  return (
    <main className={styles.main}>
      <header>
        <h1>Solstice Help</h1>
        <p className={styles.muted}>
          Ask a question about Solstice. Answers come only from our documentation, with the source
          shown.
        </p>
      </header>

      <form className={styles.form} onSubmit={submit}>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Type your question"
          aria-label="Your question"
          maxLength={MAX_LENGTH}
          autoFocus
        />
        <button type="submit" disabled={loading || input.trim().length < 3}>
          Ask
        </button>
      </form>

      {exchanges.length === 0 && (
        <div className={styles.examples}>
          {EXAMPLES.map((q) => (
            <button key={q} type="button" onClick={() => ask(q)}>
              {q}
            </button>
          ))}
        </div>
      )}

      <div className={styles.list} aria-live="polite">
        {exchanges.map((e) => (
          <section key={e.id} className={styles.card}>
            <h2>{e.question}</h2>
            <ResultView result={e.result} />
          </section>
        ))}
      </div>

      {exchanges.length > 0 && (
        <p className={styles.muted}>Each question is answered on its own, without the earlier ones.</p>
      )}
    </main>
  );
}

function ResultView({ result }: { result?: Result }) {
  if (!result) return <p className={styles.muted}>Checking the documentation…</p>;
  if (result.kind === "error") return <p className={styles.error}>{result.message}</p>;

  const { status, answer, citations } = result.data;
  if (status === "no_answer") {
    return (
      <>
        <p>{answer}</p>
        <p className={styles.muted}>
          Our documentation doesn&apos;t fully cover this. Try rewording it, asking one thing at a
          time, or contacting support.
        </p>
      </>
    );
  }
  return (
    <>
      <p className={styles.answer}>{answer}</p>
      <div className={styles.sources}>
        <h3>Sources</h3>
        {citations.map((c, i) => (
          <details key={i}>
            <summary>{c.title}</summary>
            <blockquote>{c.excerpt}</blockquote>
          </details>
        ))}
      </div>
    </>
  );
}
