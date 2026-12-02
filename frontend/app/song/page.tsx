"use client";

import { useEffect, useRef, useState } from "react";
import SongReport from "@/components/SongReport";
import { analyzeSong, getAnalysis, type Stage } from "@/lib/api";
import { addToJournal } from "@/lib/journal";
import type { Analysis, Instrument } from "@/lib/types";

export default function SongPage() {
  const [file, setFile] = useState<File | null>(null);
  const [url, setUrl] = useState("");
  const [instrument, setInstrument] = useState<Instrument>("guitar");
  const [tuning, setTuning] = useState("standard");
  const [over, setOver] = useState(false);
  const [stage, setStage] = useState<Stage | null>(null);
  const [percent, setPercent] = useState(0);
  const [elapsed, setElapsed] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<Analysis | null>(null);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);
  const [isVideo, setIsVideo] = useState(false);
  const inputRef = useRef<HTMLInputElement | null>(null);
  const busy = stage !== null;

  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get("id");
    if (!id) return;
    getAnalysis(id).then(setResult).catch((e: Error) => setError(e.message));
  }, []);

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
    if (previewUrl) URL.revokeObjectURL(previewUrl);
    if (f) {
      setUrl("");
      setIsVideo(f.type.startsWith("video/") || /\.(mp4|mov|webm|mkv|avi|m4v)$/i.test(f.name));
      setPreviewUrl(URL.createObjectURL(f));
    } else {
      setPreviewUrl(null);
      setIsVideo(false);
    }
  }

  async function run() {
    if (!file && !url.trim()) return;
    setError(null);
    setResult(null);
    setStage(file ? "uploading" : "analysing");
    setPercent(0);
    try {
      const r = await analyzeSong(
        { file, url: file ? "" : url.trim(), instrument, tuning },
        (s, p) => {
          setStage(s);
          if (p !== undefined) setPercent(p);
        }
      );
      setResult(r);
      const label = r.song?.title ? (r.song.artist ? `${r.song.title} - ${r.song.artist}` : r.song.title) : (file?.name || url.trim());
      addToJournal({
        id: r.analysis_id,
        filename: label,
        key: r.key ? `${r.key.tonic} ${r.key.mode}` : "unknown",
        scale: r.scale ? r.scale.name : "unknown",
        notes: r.notes.length,
        savedAt: new Date().toISOString(),
      });
      window.history.replaceState(null, "", `/song?id=${r.analysis_id}`);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setStage(null);
    }
  }

  const label =
    stage === "uploading"
      ? `Uploading video/audio... ${percent}%`
      : stage === "analysing"
        ? "Identifying song, tracking chords, key, tempo & notes..."
        : "";

  return (
    <main className="page">
      <h1>Song Analyser</h1>
      <p style={{ marginTop: 0 }}>
        Throw in a song&apos;s video file or paste a video link. Versic identifies the song, extracts accurate key, scale,
        tempo, chords, and audio analytics, and pulls educational background for Q&amp;A.
      </p>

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
          {file ? <b>{file.name}</b> : <>Drop a song video or audio here (MP4, MOV, MKV, WEBM, MP3, WAV, M4A)</>}
          <input
            ref={inputRef}
            type="file"
            accept="video/*,audio/*,.mp4,.mov,.webm,.mkv,.m4a,.mp3,.wav,.flac,.ogg,.aac"
            style={{ display: "none" }}
            onChange={(e) => pick(e.target.files?.[0] ?? null)}
          />
        </div>

        {previewUrl && (
          isVideo ? (
            <video controls src={previewUrl} style={{ width: "100%", maxHeight: 280, marginTop: 12, borderRadius: 12 }} />
          ) : (
            <audio controls src={previewUrl} style={{ width: "100%", marginTop: 12 }} />
          )
        )}

        <div style={{ marginTop: 14 }}>
          <label style={{ display: "block", fontSize: 14, fontWeight: 500, marginBottom: 4 }}>
            Or paste a YouTube / video URL
          </label>
          <div style={{ display: "flex", gap: 8 }}>
            <input
              type="text"
              value={url}
              onChange={(e) => { setUrl(e.target.value); if (e.target.value.trim() && file) pick(null); }}
              placeholder="https://www.youtube.com/watch?v=..."
              style={{ flex: 1 }}
            />
            {file && <button type="button" className="ghost" onClick={() => pick(null)}>Clear file</button>}
          </div>
        </div>

        <div style={{ marginTop: 14, display: "flex", gap: 10, alignItems: "center", flexWrap: "wrap" }}>
          <label>
            Instrument{" "}
            <select value={instrument} onChange={(e) => setInstrument(e.target.value as Instrument)}>
              <option value="guitar">Guitar</option>
              <option value="keys">Keys (no tab)</option>
            </select>
          </label>
          {instrument === "guitar" && (
            <label>
              Tuning{" "}
              <select value={tuning} onChange={(e) => setTuning(e.target.value)}>
                <option value="standard">Standard (E2 A2 D3 G3 B3 E4)</option>
                <option value="dropd">Drop D (D2 A2 D3 G3 B3 E4)</option>
                <option value="halfdown">Half-Step Down (Eb)</option>
              </select>
            </label>
          )}
          <button onClick={run} disabled={(!file && !url.trim()) || busy}>
            {busy ? "Analysing..." : "Analyse Song"}
          </button>
          {busy && <span>{label} {elapsed}s</span>}
        </div>

        {busy && <div className="bar"><div style={{ width: stage === "uploading" ? `${percent}%` : "100%" }} /></div>}
      </div>

      {error && (
        <div className="card error">
          <b>Could not analyse song.</b>
          <p>{error}</p>
          {(file || url.trim()) && <button onClick={run}>Try again</button>}
        </div>
      )}

      {result && <SongReport a={result} />}
    </main>
  );
}
