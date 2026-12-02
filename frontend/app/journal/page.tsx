"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { listAnalyses } from "@/lib/api";
import { badges, clearJournal, loadJournal, type JournalEntry } from "@/lib/journal";
import type { AnalysisSummary } from "@/lib/types";

export default function JournalPage() {
  const [entries, setEntries] = useState<JournalEntry[]>([]);
  const [serverItems, setServerItems] = useState<AnalysisSummary[]>([]);

  useEffect(() => {
    setEntries(loadJournal());
    listAnalyses().then(setServerItems).catch(() => {});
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

      {serverItems.length === 0 && entries.length === 0 && (
        <div className="card">
          Nothing here yet. Try <Link href="/song">Song Analyser</Link> or <Link href="/analyse">Practice Analyse</Link>.
        </div>
      )}

      {serverItems.map((it) => {
        const title = it.song?.title
          ? `${it.song.title}${it.song.artist ? " — " + it.song.artist : ""}`
          : (it.filename || it.analysis_id);
        const openHref = it.kind === "song" ? `/song?id=${it.analysis_id}` : `/analyse?id=${it.analysis_id}`;
        return (
          <div key={it.analysis_id} className="card">
            <span className="pill">{it.kind === "song" ? "Song" : "Practice"}</span>{" "}
            <b>{title}</b>
            <div>
              {it.key} &middot; {it.scale}
              {it.bpm ? ` · ${Math.round(it.bpm)} BPM` : ""} &middot; {it.notes} notes
            </div>
            <div style={{ fontSize: 13 }}>{new Date(it.created_at).toLocaleString()}</div>
            <p>
              <Link className="btn" href={openHref}>Open Report</Link>{" "}
              <Link className="btn ghost" href={`/tab?id=${it.analysis_id}`}>Tab</Link>{" "}
              <Link className="btn ghost" href={`/ask?id=${it.analysis_id}`}>Ask</Link>
            </p>
          </div>
        );
      })}

      {entries.length > 0 && (
        <button className="ghost" onClick={() => { clearJournal(); setEntries([]); }}>Clear browser badges</button>
      )}
    </main>
  );
}
