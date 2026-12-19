"use client";

import { useState } from "react";
import Chat from "./chat";
import Documents from "./documents";
import PasscodeDialog from "./passcode-dialog";
import styles from "./page.module.css";

type Tab = "chat" | "documents";

export default function Home() {
  // Choosing "admin" only changes what is shown. The backend checks the passcode on every
  // document request, so the dropdown itself protects nothing and doesn't need to.
  const [passcode, setPasscode] = useState<string | null>(null); // kept in memory only
  const [role, setRole] = useState<"user" | "admin">("user");
  const [askingPasscode, setAskingPasscode] = useState(false);
  const [tab, setTab] = useState<Tab>("chat");
  const [chatId, setChatId] = useState(0);

  function changeRole(next: string) {
    if (next === "user") {
      setRole("user");
      setTab("chat");
    } else if (passcode) {
      setRole("admin");
    } else {
      setAskingPasscode(true);
    }
  }

  function unlock(accepted: string) {
    setPasscode(accepted);
    setAskingPasscode(false);
    setRole("admin");
    setTab("documents");
  }

  return (
    <div className={styles.app}>
      <header className={styles.header}>
        <h1>Solstice Help</h1>
        {role === "admin" && (
          <nav className={styles.tabs}>
            <button type="button" aria-current={tab === "chat" ? "page" : undefined} onClick={() => setTab("chat")}>
              Chat
            </button>
            <button type="button" aria-current={tab === "documents" ? "page" : undefined} onClick={() => setTab("documents")}>
              Upload Documents
            </button>
          </nav>
        )}
        <div className={styles.controls}>
          {tab === "chat" && (
            <button type="button" className={styles.newChat} onClick={() => setChatId(chatId + 1)}>
              New chat
            </button>
          )}
          <select aria-label="Role" value={role} onChange={(e) => changeRole(e.target.value)}>
            <option value="user">User</option>
            <option value="admin">Knowledge Base Admin</option>
          </select>
        </div>
      </header>

      {/* Hidden rather than removed, so the conversation survives a visit to the other tab. */}
      <main className={styles.panel} hidden={tab !== "chat"}>
        <Chat key={chatId} />
      </main>
      {tab === "documents" && passcode && (
        <main className={styles.panel}>
          <Documents passcode={passcode} />
        </main>
      )}

      {askingPasscode && (
        <PasscodeDialog onAccepted={unlock} onCancel={() => setAskingPasscode(false)} />
      )}
    </div>
  );
}
