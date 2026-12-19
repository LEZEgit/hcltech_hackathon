"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import { listDocuments } from "./api";
import styles from "./page.module.css";

type Props = { onAccepted: (passcode: string) => void; onCancel: () => void };

export default function PasscodeDialog({ onAccepted, onCancel }: Props) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const [passcode, setPasscode] = useState("");
  const [error, setError] = useState("");
  const [checking, setChecking] = useState(false);

  useEffect(() => {
    const dialog = dialogRef.current;
    dialog?.showModal();
    return () => dialog?.close();
  }, []);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setChecking(true);
    setError("");
    try {
      await listDocuments(passcode); // any admin request tells us whether it is right
      onAccepted(passcode);
    } catch (err) {
      setError(err instanceof Error ? err.message : String(err));
      setChecking(false);
    }
  }

  return (
    <dialog ref={dialogRef} className={styles.dialog} aria-labelledby="passcode-title" onCancel={onCancel}>
      <form onSubmit={submit}>
        <h2 id="passcode-title">Knowledge Base Admin</h2>
        <label>
          Admin passcode
          <input
            type="password"
            value={passcode}
            onChange={(e) => setPasscode(e.target.value)}
            autoComplete="off"
            autoFocus
          />
        </label>
        {error && (
          <p className={styles.error} role="alert">
            {error}
          </p>
        )}
        <div className={styles.dialogActions}>
          <button type="button" onClick={onCancel}>
            Cancel
          </button>
          <button type="submit" className={styles.primary} disabled={checking || !passcode}>
            {checking ? "Checking…" : "Continue"}
          </button>
        </div>
      </form>
    </dialog>
  );
}
