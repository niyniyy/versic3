import type { AgentResult } from "@/lib/types";

const MODE_LABEL: Record<AgentResult["mode"], string> = {
  llm: "LLM Reasoning Agent",
  "offline-policy": "Offline Policy Agent",
  fallback: "Deterministic Fallback",
};

export default function AgentResponse({
  result,
  defaultOpenTrace = false,
}: {
  result: AgentResult;
  defaultOpenTrace?: boolean;
}) {
  return (
    <div>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 8 }}>
        <span className="pill" style={{ background: "#fce7f3", fontWeight: 600 }}>
          {MODE_LABEL[result.mode] ?? result.mode}
        </span>
        <span className="pill">
          {result.tool_calls} tool call{result.tool_calls === 1 ? "" : "s"}
        </span>
        <span
          className="pill"
          style={{
            background: result.validated ? "#dcfce7" : "#ffe3ea",
            color: result.validated ? "#166534" : "#9d174d",
            fontWeight: 600,
          }}
        >
          {result.validated ? "Evidence Verified" : "Validation Failed"}
        </span>
      </div>

      {result.answer.observed.length > 0 && (
        <section style={{ marginTop: 12 }}>
          <div style={{ fontWeight: 600 }}>Observed (direct recording evidence)</div>
          <ul style={{ marginTop: 4, paddingLeft: 20 }}>
            {result.answer.observed.map((c, j) => (
              <li key={j} style={{ marginBottom: 4 }}>
                <span>{c.claim}</span>
                <span style={{ display: "inline-flex", flexWrap: "wrap", gap: 4, marginLeft: 6 }}>
                  {c.tool && (
                    <span className="mono" style={{ fontSize: 11, background: "var(--milk)", padding: "1px 7px", borderRadius: 999 }}>
                      {c.tool}
                    </span>
                  )}
                  {c.event_ids && c.event_ids.length > 0 && (
                    <span className="mono" style={{ fontSize: 11, background: "var(--lavender)", padding: "1px 7px", borderRadius: 999 }}>
                      notes: {c.event_ids.slice(0, 6).map((id) => `#${id}`).join(", ")}
                      {c.event_ids.length > 6 ? ` +${c.event_ids.length - 6}` : ""}
                    </span>
                  )}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {result.answer.inferred.length > 0 && (
        <section style={{ marginTop: 12 }}>
          <div style={{ fontWeight: 600 }}>Inferred (musical interpretation &amp; theory)</div>
          <ul style={{ marginTop: 4, paddingLeft: 20 }}>
            {result.answer.inferred.map((c, j) => (
              <li key={j} style={{ marginBottom: 4 }}>
                <span>{c.claim}</span>
                {c.evidence && c.evidence.length > 0 && (
                  <span style={{ display: "inline-flex", flexWrap: "wrap", gap: 4, marginLeft: 6 }}>
                    {c.evidence.map((ev, k) => (
                      <span key={k} className="mono" style={{ fontSize: 11, background: "var(--milk)", padding: "1px 7px", borderRadius: 999 }}>
                        {ev}
                      </span>
                    ))}
                  </span>
                )}
              </li>
            ))}
          </ul>
        </section>
      )}

      {result.answer.suggestions.length > 0 && (
        <section style={{ marginTop: 12 }}>
          <div style={{ fontWeight: 600 }}>Practice &amp; Playing Suggestions</div>
          <ul style={{ marginTop: 4, paddingLeft: 20 }}>
            {result.answer.suggestions.map((s, j) => (
              <li key={j}>{s}</li>
            ))}
          </ul>
        </section>
      )}

      {result.answer.limitations.length > 0 && (
        <section style={{ marginTop: 12 }}>
          <div style={{ fontWeight: 600 }}>Limitations &amp; Uncertainty</div>
          <ul style={{ marginTop: 4, paddingLeft: 20 }}>
            {result.answer.limitations.map((lim, j) => (
              <li key={j}>{lim}</li>
            ))}
          </ul>
        </section>
      )}

      <details style={{ marginTop: 12 }} open={defaultOpenTrace}>
        <summary style={{ cursor: "pointer", fontWeight: 600 }}>
          Agent Decision &amp; Tool Trace ({result.trace.length} step{result.trace.length === 1 ? "" : "s"})
        </summary>
        <ol style={{ paddingLeft: 22, marginTop: 8 }}>
          {result.trace.map((step, j) => (
            <li key={j} style={{ margin: "10px 0" }}>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 6, alignItems: "center" }}>
                <b>
                  {step.action}
                  {step.name ? `: ${step.name}` : ""}
                </b>
                {step.ok === true && (
                  <span className="pill" style={{ background: "#dcfce7", color: "#166534", fontSize: 11 }}>ok</span>
                )}
                {step.ok === false && (
                  <span className="pill" style={{ background: "#ffe3ea", color: "#9d174d", fontSize: 11 }}>refused</span>
                )}
                {step.validated && (
                  <span className="pill" style={{ background: "#dcfce7", color: "#166534", fontSize: 11 }}>verified</span>
                )}
              </div>
              {step.thought && (
                <div style={{ fontSize: 13, marginTop: 3, opacity: 0.9 }}>
                  <i>Decision:</i> {step.thought}
                </div>
              )}
              {step.args !== undefined && (
                <pre className="mono" style={{ whiteSpace: "pre-wrap", fontSize: 12, background: "var(--milk)", padding: 8, borderRadius: 10, margin: "6px 0" }}>
                  Args: {JSON.stringify(step.args, null, 2)}
                </pre>
              )}
              {step.result !== undefined && (
                <pre className="mono" style={{ whiteSpace: "pre-wrap", fontSize: 12, background: "var(--milk)", padding: 8, borderRadius: 10, margin: "6px 0", maxHeight: 240, overflowY: "auto" }}>
                  Result: {JSON.stringify(step.result, null, 2)}
                </pre>
              )}
              {step.error && <p className="error" style={{ padding: "6px 10px", borderRadius: 10 }}>{step.error}</p>}
              {step.problems && <p className="warn" style={{ padding: "6px 10px", borderRadius: 10 }}>{step.problems.join("; ")}</p>}
            </li>
          ))}
        </ol>
      </details>
    </div>
  );
}
