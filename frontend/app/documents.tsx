"use client";

import { DragEvent, useEffect, useState } from "react";
import {
  deleteDocument,
  getPassages,
  listDocuments,
  Passage,
  UploadedDocument,
  uploadDocument,
} from "./api";
import styles from "./documents.module.css";

const MAX_MB = 10; // same limit as the backend

type Notice = { kind: "success" | "error"; text: string };

const messageOf = (err: unknown) => (err instanceof Error ? err.message : String(err));

export default function Documents({ passcode }: { passcode: string }) {
  const [documents, setDocuments] = useState<UploadedDocument[] | null>(null);
  const [notice, setNotice] = useState<Notice | null>(null);
  const [busy, setBusy] = useState<string | null>(null); // what is in progress, if anything
  const [dragging, setDragging] = useState(false);
  const [open, setOpen] = useState<{ docId: string; passages: Passage[] } | null>(null);

  useEffect(() => {
    listDocuments(passcode)
      .then(setDocuments)
      .catch((err) => setNotice({ kind: "error", text: messageOf(err) }));
  }, [passcode]);

  /** Runs one action at a time, then reloads the list. */
  async function run(label: string, action: () => Promise<string>) {
    setBusy(label);
    setNotice(null);
    try {
      const text = await action();
      setNotice({ kind: "success", text });
      setDocuments(await listDocuments(passcode));
    } catch (err) {
      setNotice({ kind: "error", text: messageOf(err) });
    } finally {
      setBusy(null);
    }
  }

  function upload(files: FileList | null) {
    const file = files?.[0];
    if (!file || busy) return;
    if (files.length > 1) return setNotice({ kind: "error", text: "Upload one PDF at a time." });
    if (file.size > MAX_MB * 1024 * 1024) {
      return setNotice({ kind: "error", text: `The file is larger than ${MAX_MB} MB.` });
    }
    run(`Uploading ${file.name}…`, async () => {
      const doc = await uploadDocument(passcode, file);
      return `${doc.title} was added. The assistant can use it now.`;
    });
  }

  function onDrop(e: DragEvent) {
    e.preventDefault();
    setDragging(false);
    upload(e.dataTransfer.files);
  }

  function remove(doc: UploadedDocument) {
    if (!window.confirm(`Delete ${doc.title}? The assistant will stop using it.`)) return;
    run(`Deleting ${doc.title}…`, async () => {
      await deleteDocument(passcode, doc.doc_id);
      setOpen(null);
      return `${doc.title} was deleted.`;
    });
  }

  async function toggleText(docId: string) {
    if (open?.docId === docId) return setOpen(null);
    try {
      setOpen({ docId, passages: await getPassages(passcode, docId) });
    } catch (err) {
      setNotice({ kind: "error", text: messageOf(err) });
    }
  }

  return (
    <div className={styles.scroll}>
      <div className={styles.content}>
        <h2>Upload documents</h2>

        <label
          className={`${styles.dropzone} ${dragging ? styles.dragging : ""}`}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={onDrop}
        >
          <input
            type="file"
            accept="application/pdf,.pdf"
            disabled={busy !== null}
            onChange={(e) => {
              upload(e.target.files);
              e.target.value = ""; // so the same file can be chosen again
            }}
          />
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <path d="M12 16V4M7 9l5-5 5 5M4 16v4h16v-4" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
          </svg>
          <span>{busy ?? "Drag a PDF here, or click to choose a file"}</span>
          <small>One PDF at a time, up to {MAX_MB} MB and 50 pages. Scanned pages aren&apos;t supported.</small>
        </label>

        {notice && (
          <p className={styles[notice.kind]} role={notice.kind === "error" ? "alert" : "status"}>
            {notice.text}
          </p>
        )}

        <h3>Uploaded documents</h3>
        {documents === null && !notice && <p className={styles.muted}>Loading…</p>}
        {documents?.length === 0 && <p className={styles.muted}>Nothing uploaded yet.</p>}
        <ul className={styles.list}>
          {documents?.map((doc) => (
            <li key={doc.doc_id}>
              <div className={styles.row}>
                <div>
                  <p className={styles.title}>{doc.title}</p>
                  <p className={styles.muted}>
                    {doc.pages} {doc.pages === 1 ? "page" : "pages"}
                  </p>
                </div>
                <button type="button" aria-expanded={open?.docId === doc.doc_id} onClick={() => toggleText(doc.doc_id)}>
                  {open?.docId === doc.doc_id ? "Hide text" : "View text"}
                </button>
                <button type="button" disabled={busy !== null} onClick={() => remove(doc)}>
                  Delete
                </button>
              </div>
              {open?.docId === doc.doc_id && (
                <div className={styles.passages}>
                  <p className={styles.muted}>
                    This is everything the assistant can read, including text that is invisible in the
                    PDF. Check it for anything unexpected.
                  </p>
                  {open.passages.map((p, i) => (
                    <div key={i}>
                      <h4>Page {p.page}</h4>
                      <p>{p.text}</p>
                    </div>
                  ))}
                </div>
              )}
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}
