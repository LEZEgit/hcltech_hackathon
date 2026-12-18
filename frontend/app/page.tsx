"use client";

import { FormEvent, useEffect, useState } from "react";
import styles from "./page.module.css";

// Set in .env.local; inlined into the browser bundle at build time.
const API_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");
// Only if the backend sets APP_API_KEY. Anything NEXT_PUBLIC_ is visible to every visitor.
const API_KEY = process.env.NEXT_PUBLIC_API_KEY;

type Message = { role: "user" | "assistant" | "error"; text: string };
type Health = "checking" | "ok" | "down";

function headers(): HeadersInit {
  const h: Record<string, string> = { "Content-Type": "application/json" };
  if (API_KEY) h["X-API-Key"] = API_KEY;
  return h;
}

export default function Home() {
  const [health, setHealth] = useState<Health>("checking");
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [threadId, setThreadId] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    fetch(`${API_URL}/health`)
      .then((r) => setHealth(r.ok ? "ok" : "down"))
      .catch(() => setHealth("down"));
  }, []);

  async function send(e: FormEvent) {
    e.preventDefault();
    const message = input.trim();
    if (!message || loading) return;

    setMessages((m) => [...m, { role: "user", text: message }]);
    setInput("");
    setLoading(true);
    try {
      const res = await fetch(`${API_URL}/chat`, {
        method: "POST",
        headers: headers(),
        body: JSON.stringify(threadId ? { message, thread_id: threadId } : { message }),
      });
      if (!res.ok) {
        const body = await res.text();
        let detail = body;
        try {
          detail = JSON.parse(body).detail ?? body;
        } catch {}
        throw new Error(`HTTP ${res.status}: ${String(detail).slice(0, 400)}`);
      }
      const data: { thread_id: string; reply: string } = await res.json();
      setThreadId(data.thread_id);
      setMessages((m) => [...m, { role: "assistant", text: data.reply }]);
    } catch (err) {
      // A network or CORS failure shows up here as "Failed to fetch".
      const text = err instanceof Error ? err.message : String(err);
      setMessages((m) => [...m, { role: "error", text }]);
    } finally {
      setLoading(false);
    }
  }

  function newChat() {
    setMessages([]);
    setThreadId(null);
  }

  return (
    <main className={styles.main}>
      <header className={styles.header}>
        <h1>Backend chat test</h1>
        <span className={`${styles.status} ${styles[health]}`}>
          {API_URL} · {health === "checking" ? "checking…" : health === "ok" ? "connected" : "unreachable"}
        </span>
      </header>

      <div className={styles.log}>
        {messages.length === 0 && <p className={styles.empty}>Send a message to call POST /chat.</p>}
        {messages.map((m, i) => (
          <div key={i} className={`${styles.msg} ${styles[m.role]}`}>
            {m.text}
          </div>
        ))}
        {loading && <div className={`${styles.msg} ${styles.assistant}`}>Thinking…</div>}
      </div>

      <form className={styles.form} onSubmit={send}>
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder="Type a message"
          autoFocus
        />
        <button type="submit" disabled={loading || !input.trim()}>
          Send
        </button>
        <button type="button" onClick={newChat} disabled={loading}>
          New chat
        </button>
      </form>
      {threadId && <p className={styles.thread}>thread_id: {threadId}</p>}
    </main>
  );
}
