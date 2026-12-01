"use client";

import { useEffect, useState } from "react";
import { ask } from "@/lib/api";
import type { AskResult } from "@/lib/types";

const SUGGESTIONS = ["What is the key?", "Why this scale?", "How do I read the tab?", "What is a minor pentatonic scale?"];

interface Turn { q: string; r: AskResult }

export default function AskPage() {
  const [id, setId] = useState("");
  const [q, setQ] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setId(new URLSearchParams(window.location.search).get("id") ?? "");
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
        {id ? <>Answering about your recording <span className="mono">{id}</span>.</> : <>No recording selected. Answers will be general theory. Analyse a recording first for answers about your own playing.</>}
        <div className="chips">
          {SUGGESTIONS.map((s) => (
            <button key={s} className="chip" onClick={() => send(s)} disabled={busy}>{s}</button>
          ))}
        </div>
        <form onSubmit={(e) => { e.preventDefault(); send(q); }} style={{ display: "flex", gap: 8 }}>
          <input type="text" value={q} onChange={(e) => setQ(e.target.value)} placeholder="Ask about your key, scale or tab" style={{ flex: 1 }} />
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
