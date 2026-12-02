"use client";

import Link from "next/link";
import { useState } from "react";
import { ask } from "@/lib/api";
import type { Analysis, AskResult } from "@/lib/types";
import ChromaHeatmap from "./ChromaHeatmap";
import Fretboard from "./Fretboard";
import PitchChart from "./PitchChart";

const STANDARD = [40, 45, 50, 55, 59, 64];

const SONG_QUESTIONS = [
  "Tell me about this song",
  "What chords are in this song?",
  "What scale works for soloing over this?",
  "Why does this key fit?",
  "How does the tempo and energy feel?",
];

function fmtDuration(sec: number): string {
  const s = Math.max(0, Math.round(sec));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${m}:${String(r).padStart(2, "0")}`;
}

export default function SongReport({ a }: { a: Analysis }) {
  const song = a.song;
  const edu = song?.education;
  const an = a.analytics;
  const chords = a.chords;
  const key = a.key ? `${a.key.tonic} ${a.key.mode}` : "Unknown";
  const tuning = a.tuning?.midi ?? STANDARD;

  const [q, setQ] = useState("");
  const [busy, setBusy] = useState(false);
  const [askErr, setAskErr] = useState<string | null>(null);
  const [turns, setTurns] = useState<{ q: string; r: AskResult }[]>([]);

  async function sendQuestion(text: string) {
    const clean = text.trim();
    if (!clean) return;
    setBusy(true);
    setAskErr(null);
    try {
      const r = await ask(clean, a.analysis_id);
      setTurns((prev) => [{ q: clean, r }, ...prev]);
      setQ("");
    } catch (e) {
      setAskErr((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div>
      {a.warnings.map((w, i) => (
        <div key={i} className="card warn">{w}</div>
      ))}

      {/* Song Identity Hero Card */}
      <div className="card" style={{ display: "flex", gap: 18, alignItems: "center", flexWrap: "wrap" }}>
        {song?.cover_art && (
          <img
            src={song.cover_art}
            alt={song.title ?? "Album cover"}
            style={{ width: 108, height: 108, borderRadius: 16, objectFit: "cover", border: "2px solid var(--sakura)" }}
          />
        )}
        <div style={{ flex: 1, minWidth: 220 }}>
          <div style={{ fontSize: 12, fontWeight: 600, opacity: 0.75, textTransform: "uppercase" }}>
            {song?.identified_by === "shazam"
              ? "Identified via Audio Fingerprint"
              : song?.identified_by === "url_metadata"
                ? "Identified via Video Metadata"
                : song?.identified_by === "filename"
                  ? "Matched from Filename"
                  : "Unidentified Track (Audio Analytics Ready)"}
          </div>
          <h2 style={{ fontSize: "1.6rem", marginTop: 2 }}>
            {song?.title || a.filename || "Analysed Song"}
          </h2>
          {song?.artist && <div style={{ fontSize: "1.1rem", fontWeight: 500 }}>{song.artist}</div>}
          <div style={{ fontSize: 13, marginTop: 4, opacity: 0.85 }}>
            {[song?.album, song?.release_date, song?.label].filter(Boolean).join(" · ") || `Duration ${fmtDuration(a.duration_s)}`}
          </div>
          {(song?.genres?.length || edu?.tags?.length) ? (
            <div style={{ marginTop: 8 }}>
              {(song?.genres?.length ? song.genres : edu?.tags ?? []).map((g) => (
                <span key={g} className="pill">{g}</span>
              ))}
            </div>
          ) : null}
          <div style={{ marginTop: 10, display: "flex", gap: 10, flexWrap: "wrap" }}>
            {edu?.wiki_url && (
              <a className="btn ghost" href={edu.wiki_url} target="_blank" rel="noreferrer" style={{ padding: "5px 14px", fontSize: 13 }}>
                Wikipedia
              </a>
            )}
            {song?.shazam_url && (
              <a className="btn ghost" href={song.shazam_url} target="_blank" rel="noreferrer" style={{ padding: "5px 14px", fontSize: 13 }}>
                Track Link
              </a>
            )}
          </div>
        </div>
      </div>

      {/* Core Musical Metrics */}
      <div className="grid">
        <div className="card stat"><div className="big">{key}</div><div className="label">Key</div></div>
        <div className="card stat">
          <div className="big">{a.scale ? a.scale.name.replace(a.scale.tonic + " ", "") : "-"}</div>
          <div className="label">Best Scale ({a.scale ? `${Math.round(a.scale.coverage * 100)}% fit` : "-"})</div>
        </div>
        <div className="card stat">
          <div className="big">{a.tempo ? `${Math.round(a.tempo.bpm)}` : "-"}</div>
          <div className="label">
            Tempo BPM{a.tempo?.stability !== undefined ? ` (${Math.round(a.tempo.stability * 100)}% steady)` : ""}
          </div>
        </div>
        <div className="card stat"><div className="big">{fmtDuration(a.duration_s)}</div><div className="label">Analysed Length</div></div>
        <div className="card stat"><div className="big">{a.notes.length}</div><div className="label">Transcribed Notes</div></div>
      </div>

      {a.key?.ambiguous && a.key.alternatives[0] && (
        <div className="card warn">
          Close call: {key} is very close to {a.key.alternatives[0].tonic} {a.key.alternatives[0].mode} (relative major/minor keys share the same notes).
        </div>
      )}

      {/* Educational Song Background */}
      {(edu?.song_summary || edu?.artist_summary) && (
        <div className="card">
          <h2>About the Song</h2>
          {edu.song_summary && <p style={{ marginTop: 4 }}>{edu.song_summary}</p>}
          {edu.artist_summary && (
            <>
              <h3>Artist Context</h3>
              <p style={{ marginTop: 4, opacity: 0.92 }}>{edu.artist_summary}</p>
            </>
          )}
        </div>
      )}

      {/* Chord Progression & Harmony */}
      {chords && chords.timeline.length > 0 && (
        <div className="card">
          <h2>Chord Progression &amp; Harmony</h2>
          {chords.progression && (
            <p>
              <b>Detected movement:</b> <span className="mono">{chords.progression}</span>
            </p>
          )}
          {chords.roman_progression && (
            <p>
              <b>Roman numerals ({key}):</b> <span className="mono">{chords.roman_progression}</span>
            </p>
          )}
          {chords.top_chords.length > 0 && (
            <div style={{ display: "grid", gap: 8, marginTop: 10 }}>
              {chords.top_chords.map((c) => (
                <div key={c.chord} style={{ display: "flex", alignItems: "center", gap: 10 }}>
                  <span className="mono" style={{ width: 46, fontWeight: 600 }}>{c.chord}</span>
                  <div className="bar" style={{ flex: 1, marginTop: 0 }}>
                    <div style={{ width: `${Math.round(c.share * 100)}%` }} />
                  </div>
                  <span style={{ width: 42, textAlign: "right", fontSize: 13 }}>{Math.round(c.share * 100)}%</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Audio & Production Analytics */}
      {an && (
        <div className="card">
          <h2>Audio &amp; Production Analytics</h2>
          <div className="grid" style={{ marginTop: 8 }}>
            <div className="card" style={{ margin: 0, background: "var(--milk)" }}>
              <b>Harmonic vs Percussive</b>
              <div style={{ fontSize: "1.25rem", fontWeight: 600, marginTop: 4 }}>
                {Math.round(an.harmonic_ratio * 100)}% / {Math.round(an.percussive_ratio * 100)}%
              </div>
              <div className="bar"><div style={{ width: `${Math.round(an.harmonic_ratio * 100)}%` }} /></div>
            </div>
            <div className="card" style={{ margin: 0, background: "var(--milk)" }}>
              <b>Spectral Brightness</b>
              <div style={{ fontSize: "1.25rem", fontWeight: 600, marginTop: 4 }}>{an.brightness_hz} Hz</div>
              <div style={{ fontSize: 13, opacity: 0.8 }}>
                {an.brightness_hz < 1500 ? "Warm / dark mix" : an.brightness_hz < 2600 ? "Balanced midrange" : "Bright / crisp treble"}
              </div>
            </div>
            <div className="card" style={{ margin: 0, background: "var(--milk)" }}>
              <b>Dynamic Range</b>
              <div style={{ fontSize: "1.25rem", fontWeight: 600, marginTop: 4 }}>{an.dynamic_range_db} dB</div>
              <div style={{ fontSize: 13, opacity: 0.8 }}>
                {an.dynamic_range_db < 10 ? "Steady / compressed loudness" : "Expressive quiet-to-loud contrast"}
              </div>
            </div>
            <div className="card" style={{ margin: 0, background: "var(--milk)" }}>
              <b>Note Density &amp; Range</b>
              <div style={{ fontSize: "1.25rem", fontWeight: 600, marginTop: 4 }}>{an.note_density} notes/s</div>
              <div style={{ fontSize: 13, opacity: 0.8 }}>{an.pitch_range ?? "-"}</div>
            </div>
          </div>

          {an.energy_curve.length > 0 && (
            <div style={{ marginTop: 16 }}>
              <b>Energy &amp; Dynamics Over Time</b>
              <div style={{ display: "flex", alignItems: "flex-end", gap: 4, height: 100, marginTop: 8 }}>
                {an.energy_curve.map((pt, idx) => (
                  <div
                    key={idx}
                    title={`${pt.t_s}s: ${Math.round(pt.energy * 100)}% peak energy`}
                    style={{
                      flex: 1,
                      height: `${Math.max(6, Math.round(pt.energy * 100))}%`,
                      background: "var(--bubblegum)",
                      borderRadius: "6px 6px 2px 2px",
                    }}
                  />
                ))}
              </div>
              <div style={{ display: "flex", justifyContent: "space-between", fontSize: 12, opacity: 0.75, marginTop: 4 }}>
                <span>0:00</span>
                <span>{fmtDuration(a.duration_s / 2)}</span>
                <span>{fmtDuration(a.duration_s)}</span>
              </div>
            </div>
          )}
        </div>
      )}

      {/* Theory Visuals */}
      {a.scale && (
        <div className="card">
          <h2>Scale &amp; Play-Along Guide: {a.scale.name}</h2>
          <p>{a.scale.pitch_classes.map((p) => <span key={p} className="pill">{p}</span>)}</p>
          <p>
            {Math.round(a.scale.coverage * 100)}% of the song&apos;s harmonic energy sits inside this scale.
            {a.scale.unused.length > 0 && <> Unused scale tones: {a.scale.unused.join(", ")}.</>}
          </p>
        </div>
      )}

      <div className="card"><h2>Pitch Class Distribution</h2><PitchChart data={a.pitch_classes} /></div>
      <div className="card"><h2>Harmonic Chroma Over Time</h2><ChromaHeatmap chroma={a.chroma} /></div>
      {a.scale && (
        <div className="card">
          <h2>Scale on the Guitar Fretboard</h2>
          <Fretboard tuning={tuning} scaleNotes={a.scale.pitch_classes} root={a.scale.tonic} />
        </div>
      )}

      {/* Inline RAG Assistant for the Analysed Song */}
      <div className="card">
        <h2>Ask Versic About This Song (RAG)</h2>
        <p style={{ fontSize: 14, marginTop: 0 }}>
          Answers are grounded in this song&apos;s audio analytics, chords, Wikipedia context, and music-theory notes.
        </p>
        <div className="chips">
          {SONG_QUESTIONS.map((item) => (
            <button key={item} className="chip" onClick={() => sendQuestion(item)} disabled={busy}>{item}</button>
          ))}
        </div>
        <form onSubmit={(e) => { e.preventDefault(); sendQuestion(q); }} style={{ display: "flex", gap: 8, marginTop: 8 }}>
          <input
            type="text"
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Ask about this song's key, chords, soloing scale, or history"
            style={{ flex: 1 }}
          />
          <button type="submit" disabled={busy || !q.trim()}>{busy ? "Thinking..." : "Ask"}</button>
        </form>
        {askErr && <div className="card error" style={{ marginTop: 10 }}>{askErr}</div>}
        {turns.map((t, idx) => (
          <div key={idx} className="card" style={{ background: "var(--milk)" }}>
            <b>{t.q}</b>
            <p style={{ whiteSpace: "pre-wrap", marginBottom: 6 }}>{t.r.answer}</p>
            <div style={{ fontSize: 12, opacity: 0.8 }}>
              Sources: {t.r.sources.length ? t.r.sources.join(", ") : "analysis"} &middot; mode: {t.r.mode}
            </div>
          </div>
        ))}
      </div>

      <div className="card">
        {a.tab && <Link className="btn" href={`/tab?id=${a.analysis_id}`}>Open Tab Studio</Link>}{" "}
        <Link className="btn ghost" href={`/ask?id=${a.analysis_id}`}>Full Ask Versic Page</Link>
      </div>
    </div>
  );
}
