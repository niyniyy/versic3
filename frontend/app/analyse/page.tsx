"use client";

import { useEffect, useRef, useState } from "react";
import Dashboard from "@/components/Dashboard";
import { analyzeFile, getAnalysis, type Stage } from "@/lib/api";
import { addToJournal } from "@/lib/journal";
import type { Analysis, Instrument } from "@/lib/types";

export default function AnalysePage() {
  const [file, setFile] = useState<File | null>(null);
  const [instrument, setInstrument] = useState<Instrument>("guitar");
  const [over, setOver] = useState(false);
  const [stage, setStage] = useState<Stage | null>(null);
  const [percent, setPercent] = useState(0);
  const [elapsed, setElapsed] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Analysis | null>(null);
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const busy = stage !== null;

  // reopen a stored analysis from ?id=
  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get("id");
    if (!id) return;
    getAnalysis(id).then(setResult).catch((e: Error) => setError(e.message));
  }, []);

  // elapsed timer while working
  useEffect(() => {
    if (!busy) return;
    const t0 = Date.now();
    setElapsed(0);
    const timer = setInterval(() => setElapsed(Math.floor((Date.now() - t0) / 1000)), 500);
    return () => clearInterval(timer);
  }, [busy]);

  function pick(f: File | null) {
    setFile(f);
    setError(null);
    if (audioUrl) URL.revokeObjectURL(audioUrl);
    setAudioUrl(f ? URL.createObjectURL(f) : null);
  }

  async function run() {
    if (!file) return;
    setError(null);
    setResult(null);
    setStage("uploading");
    setPercent(0);
    try {
      const r = await analyzeFile(file, instrument, "standard", (s, p) => {
        setStage(s);
        if (p !== undefined) setPercent(p);
      });
      setResult(r);
      addToJournal({
        id: r.analysis_id,
        filename: file.name,
        key: r.key ? `${r.key.tonic} ${r.key.mode}` : "unknown",
        scale: r.scale ? r.scale.name : "unknown",
        notes: r.notes.length,
        savedAt: new Date().toISOString(),
      });
      window.history.replaceState(null, "", `/analyse?id=${r.analysis_id}`);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setStage(null);
    }
  }

  const label =
    stage === "uploading" ? `Uploading... ${percent}%` : stage === "analysing" ? "Listening to your recording..." : "";

  return (
    <main className="page">
      <h1>Analyse</h1>
      <div className="card">
        <div
          className={"drop" + (over ? " over" : "")}
          onClick={() => inputRef.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setOver(true); }}
          onDragLeave={() => setOver(false)}
          onDrop={(e) => {
            e.preventDefault();
            setOver(false);
            const f = e.dataTransfer.files?.[0];
            if (f) pick(f);
          }}
        >
          {file ? <b>{file.name}</b> : <>Drop a wav, mp3, flac or ogg here, or click to choose</>}
          <input
            ref={inputRef}
            type="file"
            accept=".wav,.mp3,.flac,.ogg"
            style={{ display: "none" }}
            onChange={(e) => pick(e.target.files?.[0] ?? null)}
          />
        </div>

        {audioUrl && <audio controls src={audioUrl} style={{ width: "100%", marginTop: 12 }} />}

        <div style={{ marginTop: 14, display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
          <label>
            Instrument{" "}
            <select value={instrument} onChange={(e) => setInstrument(e.target.value as Instrument)}>
              <option value="guitar">Guitar</option>
              <option value="bass">Bass</option>
              <option value="keys">Keys (no tab)</option>
            </select>
          </label>
          <button onClick={run} disabled={!file || busy}>{busy ? "Working..." : "Analyse"}</button>
          {busy && <span>{label} {elapsed}s</span>}
        </div>
        {busy && <div className="bar"><div style={{ width: stage === "uploading" ? `${percent}%` : "100%" }} /></div>}
        {stage === "analysing" && <p style={{ fontSize: 13 }}>The first run loads the model, so it can take a minute.</p>}
      </div>

      {error && (
        <div className="card error">
          <b>Something went wrong.</b>
          <p>{error}</p>
          {file && <button onClick={run}>Try again</button>}
        </div>
      )}

      {result && <Dashboard a={result} />}
    </main>
  );
}
