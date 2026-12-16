"use client";

import { useEffect, useState } from "react";
import AgentResponse from "@/components/AgentResponse";
import { askAgent, getHealth, listAnalyses, seedDemos } from "@/lib/api";
import type { AgentResult, AnalysisSummary, HealthStatus } from "@/lib/types";

const PRACTICE_SUGGESTIONS = [
  "What happens from 1 to 3 seconds?",
  "Where is C4 played on the guitar?",
  "What should I practice to improve my technique here?",
  "Compare the key hypotheses and explain why this scale fits.",
  "Inspect the guitar tab and fret range.",
];

const SONG_SUGGESTIONS = [
  "What chord progression is in this song?",
  "Tell me about this song and its audio analytics.",
  "What scale works for soloing over this song?",
  "What happens from 0 to 4 seconds?",
  "Compare the key hypotheses.",
];

const GENERAL_SUGGESTIONS = [
  "Why does A minor pentatonic share the same notes as C major pentatonic?",
  "How do Roman numeral chord progressions work?",
  "How should I practice difficult fret jumps?",
];

interface Turn {
  q: string;
  r: AgentResult;
}

export default function AskPage() {
  const [id, setId] = useState("");
  const [items, setItems] = useState<AnalysisSummary[]>([]);
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [q, setQ] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const [seeding, setSeeding] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const initialId = new URLSearchParams(window.location.search).get("id") ?? "";
    setId(initialId);
    listAnalyses().then(setItems).catch((e: Error) => setError(e.message));
    getHealth().then(setHealth).catch(() => {});
  }, []);

  const selected = items.find((it) => it.analysis_id === id);
  const suggestions = !id
    ? GENERAL_SUGGESTIONS
    : selected?.kind === "song"
      ? SONG_SUGGESTIONS
      : PRACTICE_SUGGESTIONS;

  async function handleSeedDemos() {
    setSeeding(true);
    setError(null);
    try {
      const res = await seedDemos();
      setItems(res.items);
      if (!id && res.seeded_ids.length > 0) {
        setId(res.seeded_ids[0]);
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSeeding(false);
    }
  }

  async function send(text: string) {
    const question = text.trim();
    if (!question) return;
    setBusy(true);
    setError(null);
    try {
      const r = await askAgent(question, id);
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
      <h1>Ask Versic · Agentic AI Console</h1>

      {health?.agent && (
        <div className="card" style={{ background: "var(--milk)" }}>
          <div style={{ display: "flex", flexWrap: "wrap", gap: 8, alignItems: "center", justifyContent: "space-between" }}>
            <div>
              <b>Agent Engine:</b>{" "}
              {health.agent.llm_configured
                ? `${health.agent.provider} (${health.agent.model})`
                : "Deterministic Offline Policy (no API key required)"}
            </div>
            <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
              <span className="pill">Max {health.agent.max_steps} tool steps</span>
              <span className="pill">{health.agent.tools.length} read-only tools</span>
              <span className="pill">{health.chunks} theory chunks</span>
            </div>
          </div>
          <div style={{ fontSize: 13, marginTop: 6, opacity: 0.85 }}>
            Available tools: <span className="mono">{health.agent.tools.join(", ")}</span>
          </div>
        </div>
      )}

      <div className="card">
        <div style={{ display: "flex", flexWrap: "wrap", gap: 10, alignItems: "center", justifyContent: "space-between", marginBottom: 10 }}>
          <label style={{ flex: 1, minWidth: 240 }}>
            Analysed song / recording{" "}
            <select value={id} onChange={(e) => setId(e.target.value)} style={{ maxWidth: "100%", marginTop: 4 }}>
              <option value="">General music theory (retrieve_theory tool)</option>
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
          <button type="button" className="ghost" onClick={handleSeedDemos} disabled={seeding}>
            {seeding ? "Loading demos..." : "Load Sample Demos"}
          </button>
        </div>

        <p style={{ fontSize: 13, marginTop: 0 }}>
          {id
            ? "Recording selected: the bounded agent selects read-only tools, checks evidence against tool outputs, and exposes its full decision trace."
            : "No recording selected: the agent searches the curated music-theory library, or click Load Sample Demos to test with a built-in riff and song."}
        </p>

        <div className="chips">
          {suggestions.map((s) => (
            <button key={s} className="chip" onClick={() => send(s)} disabled={busy}>{s}</button>
          ))}
        </div>

        <form onSubmit={(e) => { e.preventDefault(); send(q); }} style={{ display: "flex", gap: 8, marginTop: 8 }}>
          <input
            type="text"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder={id ? "Ask the agent about notes, chords, tabs, technique, or theory..." : "Ask a music-theory question..."}
            style={{ flex: 1 }}
            maxLength={500}
          />
          <button type="submit" disabled={busy || !q.trim()}>{busy ? "Reasoning..." : "Ask Agent"}</button>
        </form>
      </div>

      {error && <div className="card error">{error}</div>}

      {turns.map((t, i) => (
        <div key={i} className="card">
          <div style={{ fontSize: "1.05rem", fontWeight: 600 }}>{t.q}</div>
          <AgentResponse result={t.r} defaultOpenTrace={i === 0} />
        </div>
      ))}
    </main>
  );
}
