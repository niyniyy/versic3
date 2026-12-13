"use client";

import { useEffect, useState } from "react";
import { ask, askAgent, listAnalyses } from "@/lib/api";
import type { AgentResult, AnalysisSummary, AskResult } from "@/lib/types";

const SUGGESTIONS = [
  "What happens from 1 to 3 seconds?",
  "Why might this be a minor pentatonic scale?",
  "Where is C4 played?",
  "Compare the key hypotheses.",
];

interface Turn { q: string; r: AskResult | AgentResult }

function isAgentResult(result: AskResult | AgentResult): result is AgentResult {
  return "trace" in result;
}

function AgentResponse({ result }: { result: AgentResult }) {
  const sections = [
    ["Observed", result.answer.observed.map((claim) => claim.claim)],
    ["Inferred", result.answer.inferred.map((claim) => claim.claim)],
    ["Suggestions", result.answer.suggestions],
    ["Limitations", result.answer.limitations],
  ] as const;

  return (
    <>
      <div style={{ marginTop: 8 }}>
        <span style={{ borderRadius: 999, padding: "4px 10px", background: "#fce7f3", fontSize: 12 }}>
          {result.mode} · {result.tool_calls} tool calls · {result.validated ? "validated" : "validation failed"}
        </span>
      </div>
      {sections.map(([title, claims]) => claims.length > 0 && (
        <section key={title} style={{ marginTop: 12 }}>
          <div style={{ fontWeight: 600 }}>{title}</div>
          <ul style={{ marginTop: 4 }}>
            {claims.map((claim, j) => <li key={j}>{claim}</li>)}
          </ul>
        </section>
      ))}
      <details style={{ marginTop: 12 }}>
        <summary>Agent tool trace</summary>
        <ol style={{ paddingLeft: 22 }}>
          {result.trace.map((step, j) => (
            <li key={j} style={{ margin: "10px 0" }}>
              <b>{step.action}{step.name ? `: ${step.name}` : ""}</b>
              {step.args !== undefined && <pre style={{ whiteSpace: "pre-wrap" }}>Arguments: {JSON.stringify(step.args, null, 2)}</pre>}
              {step.result !== undefined && <pre style={{ whiteSpace: "pre-wrap" }}>Result: {JSON.stringify(step.result, null, 2)}</pre>}
              {step.error && <p className="error">{step.error}</p>}
              {step.problems && <p>{step.problems.join("; ")}</p>}
            </li>
          ))}
        </ol>
      </details>
    </>
  );
}

export default function AskPage() {
  const [id, setId] = useState("");
  const [items, setItems] = useState<AnalysisSummary[]>([]);
  const [q, setQ] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setId(new URLSearchParams(window.location.search).get("id") ?? "");
    listAnalyses().then(setItems).catch((e: Error) => setError(e.message));
  }, []);

  async function send(text: string) {
    const question = text.trim();
    if (!question) return;
    setBusy(true);
    setError(null);
    try {
      const r = id ? await askAgent(question, id) : await ask(question, "");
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
              <option value="">General music theory (RAG only)</option>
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
        <p style={{ fontSize: 13 }}>
          {id
            ? "A recording is selected: questions use the bounded agent and display its tool trace."
            : "Select an analysis to use the agent. Without one, questions use general theory retrieval."}
        </p>
        <div className="chips">
          {SUGGESTIONS.map((s) => (
            <button key={s} className="chip" onClick={() => send(s)} disabled={busy || !id}>{s}</button>
          ))}
        </div>
        <form onSubmit={(e) => { e.preventDefault(); send(q); }} style={{ display: "flex", gap: 8 }}>
          <input
            type="text"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder={id ? "Ask the agent about this recording or music theory" : "Ask about music theory"}
            style={{ flex: 1 }}
            maxLength={500}
          />
          <button type="submit" disabled={busy || !q.trim()}>{busy ? "Thinking..." : id ? "Ask agent" : "Ask RAG"}</button>
        </form>
      </div>

      {error && <div className="card error">{error}</div>}

      {turns.map((t, i) => (
        <div key={i} className="card">
          <b>{t.q}</b>
          {isAgentResult(t.r) ? (
            <AgentResponse result={t.r} />
          ) : (
            <>
              <p style={{ whiteSpace: "pre-wrap" }}>{t.r.answer}</p>
              {t.r.evidence.length > 0 && (
                <>
                  <div style={{ fontSize: 13, fontWeight: 600 }}>From your recording</div>
                  <ul style={{ marginTop: 4 }}>{t.r.evidence.map((e, j) => <li key={j}>{e}</li>)}</ul>
                </>
              )}
              <div style={{ fontSize: 13 }}>
                Sources: {t.r.sources.length ? t.r.sources.join(", ") : "none"} · mode: {t.r.mode}
              </div>
            </>
          )}
        </div>
      ))}
    </main>
  );
}
