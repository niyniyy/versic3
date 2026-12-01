"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { badges, clearJournal, loadJournal, type JournalEntry } from "@/lib/journal";

export default function JournalPage() {
  const [entries, setEntries] = useState<JournalEntry[]>([]);

  useEffect(() => {
    setEntries(loadJournal());
  }, []);

  return (
    <main className="page">
      <h1>Music Journal</h1>
      <div className="card">
        <h2>Badges</h2>
        <div className="chips">
          {badges(entries).map((b) => (
            <span key={b.name} className="pill" style={{ opacity: b.earned ? 1 : 0.45 }} title={b.hint}>
              {b.earned ? "★ " : "☆ "}{b.name}
            </span>
          ))}
        </div>
      </div>

      {entries.length === 0 && <div className="card">Nothing here yet. <Link href="/analyse">Analyse a recording</Link> and it will appear.</div>}

      {entries.map((e) => (
        <div key={e.id} className="card">
          <b>{e.filename}</b>
          <div>{e.key} &middot; {e.scale} &middot; {e.notes} notes</div>
          <div style={{ fontSize: 13 }}>{new Date(e.savedAt).toLocaleString()}</div>
          <p>
            <Link className="btn" href={`/analyse?id=${e.id}`}>Open</Link>{" "}
            <Link className="btn ghost" href={`/tab?id=${e.id}`}>Tab</Link>{" "}
            <Link className="btn ghost" href={`/ask?id=${e.id}`}>Ask</Link>
          </p>
        </div>
      ))}

      {entries.length > 0 && (
        <button className="ghost" onClick={() => { clearJournal(); setEntries([]); }}>Clear journal (this browser only)</button>
      )}
    </main>
  );
}
