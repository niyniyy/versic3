"use client";

import { useEffect, useState } from "react";
import TabViewer from "@/components/TabViewer";
import { getAnalysis, rebuildTab } from "@/lib/api";
import { tabToAscii } from "@/lib/tabText";
import type { Analysis, TabData } from "@/lib/types";

export default function TabPage() {
  const [analysis, setAnalysis] = useState<Analysis | null>(null);
  const [tab, setTab] = useState<TabData | null>(null);
  const [bpm, setBpm] = useState(100);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [copied, setCopied] = useState(false);
  const [noId, setNoId] = useState(false);

  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get("id");
    if (!id) { setNoId(true); return; }
    getAnalysis(id)
      .then((a) => {
        setAnalysis(a);
        setTab(a.tab);
        if (a.tab) setBpm(Math.round(a.tab.bpm));
      })
      .catch((e: Error) => setError(e.message));
  }, []);

  async function apply() {
    if (!analysis) return;
    setBusy(true);
    setError(null);
    try {
      setTab(await rebuildTab(analysis.analysis_id, bpm));
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  async function copy() {
    if (!tab) return;
    try {
      await navigator.clipboard.writeText(tabToAscii(tab));
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      setError("Could not copy. Use Download instead.");
    }
  }

  function download() {
    if (!tab) return;
    const blob = new Blob([tabToAscii(tab)], { type: "text/plain" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "versic-tab.txt";
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <main className="page">
      <h1>Tab Studio</h1>
      {noId && <div className="card">Analyse a recording first, then open its tab from the results.</div>}
      {error && <div className="card error">{error}</div>}
      {analysis && !tab && <div className="card">This analysis has no tab (keys have no strings).</div>}
      {tab && (
        <>
          <div className="card">
            <div style={{ display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
              <label>
                Tempo{" "}
                <input type="number" min={30} max={260} value={bpm} onChange={(e) => setBpm(Number(e.target.value))} style={{ width: 90 }} />
              </label>
              <button onClick={apply} disabled={busy}>{busy ? "Redrawing..." : "Redraw"}</button>
              {analysis?.tempo?.fit_bpm && (
                <button className="ghost" onClick={() => setBpm(analysis.tempo!.fit_bpm as number)}>
                  Use suggested ({analysis.tempo.fit_bpm})
                </button>
              )}
              <button className="ghost" onClick={copy}>{copied ? "Copied!" : "Copy as text"}</button>
              <button className="ghost" onClick={download}>Download .txt</button>
            </div>
            <p style={{ fontSize: 13 }}>
              {tab.n_events} notes, {tab.n_measures} bars, tuning {tab.tuning.names.join(" ")}. One column is a sixteenth note.
              This tab is generated automatically: check it by ear.
            </p>
            {tab.unplaced > 0 && <p>{tab.unplaced} note(s) could not be placed on this instrument.</p>}
          </div>
          <div className="card"><TabViewer tab={tab} /></div>
        </>
      )}
    </main>
  );
}
