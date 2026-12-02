"use client";

import { useEffect, useState } from "react";
import { ask, listAnalyses } from "@/lib/api";
import type { AnalysisSummary, AskResult } from "@/lib/types";

const SUGGESTIONS = [
  "Tell me about this song",
  "What is the key and why does this scale fit?",
  "What chords are in this song?",
  "What scale works for soloing?",
  "How do I read the tab?",
];

interface Turn { q: string; r: AskResult }

export default function AskPage() {
  const [id, setId] = useState("");
  const [items, setItems] = useState<AnalysisSummary[]>([]);
  const [q, setQ] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setId(new URLSearchParams(window.location.search).get("id") ?? "");
    listAnalyses().then(setItems).catch(() => {});
  }, []);

  async function send(text: string) {
    const question = text.trim();
    if (!question) return;
    setBusy(true);
    setError(null);
    try {
      const r = await ask(question, id);
      setTurns((t) => [{ q: question, r }, ...t]);
      setQ("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <main className="page">
      <h1>Ask Versic</h1>
      <div className="card">
        <div style={{ marginBottom: 10 }}>
          <label>
            Analysed song / recording{" "}
            <select value={id} onChange={(e) => setId(e.target.value)} style={{ maxWidth: "100%" }}>
              <option value="">General music theory (no recording selected)</option>
              {items.map((it) => {
                const label = it.song?.title
                  ? `${it.song.title}${it.song.artist ? " - " + it.song.artist : ""}`
                  : (it.filename || it.analysis_id);
                return (
                  <option key={it.analysis_id} value={it.analysis_id}>
                    [{it.kind}] {label} ({it.key})
                  </option>
                );
              })}
            </select>
          </label>
        </div>

        <div className="chips">
          {SUGGESTIONS.map((s) => (
            <button key={s} className="chip" onClick={() => send(s)} disabled={busy}>{s}</button>
          ))}
        </div>
        <form onSubmit={(e) => { e.preventDefault(); send(q); }} style={{ display: "flex", gap: 8 }}>
          <input type="text" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask about your song, key, chords, scale or tab" style={{ flex: 1 }} />
          <button type="submit" disabled={busy || !q.trim()}>{busy ? "Thinking..." : "Ask"}</button>
        </form>
      </div>

      {error && <div className="card error">{error}</div>}

      {turns.map((t, i) => (
        <div key={i} className="card">
          <b>{t.q}</b>
          <p style={{ whiteSpace: "pre-wrap" }}>{t.r.answer}</p>
          {t.r.evidence.length > 0 && (
            <>
              <div style={{ fontSize: 13, fontWeight: 600 }}>From your recording</div>
              <ul style={{ marginTop: 4 }}>{t.r.evidence.map((e, j) => <li key={j}>{e}</li>)}</ul>
            </>
          )}
          <div style={{ fontSize: 13 }}>
            Sources: {t.r.sources.length ? t.r.sources.join(", ") : "none"} &middot; mode: {t.r.mode}
          </div>
        </div>
      ))}
    </main>
  );
}
