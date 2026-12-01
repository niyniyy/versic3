import Link from "next/link";
import type { Analysis } from "@/lib/types";
import PitchChart from "./PitchChart";
import ChromaHeatmap from "./ChromaHeatmap";
import Fretboard from "./Fretboard";

const STANDARD = [40, 45, 50, 55, 59, 64];

export default function Dashboard({ a }: { a: Analysis }) {
  const key = a.key ? `${a.key.tonic} ${a.key.mode}` : "Unknown";
  const tuning = a.tuning?.midi ?? STANDARD;
  return (
    <div>
      {a.warnings.map((w, i) => (
        <div key={i} className="card warn">{w}</div>
      ))}

      <div className="grid">
        <div className="card stat"><div className="big">{key}</div><div className="label">Key</div></div>
        <div className="card stat"><div className="big">{a.scale ? a.scale.name.replace(a.scale.tonic + " ", "") : "-"}</div><div className="label">Scale</div></div>
        <div className="card stat"><div className="big">{a.notes.length}</div><div className="label">Notes found</div></div>
        <div className="card stat"><div className="big">{a.tempo ? Math.round(a.tempo.bpm) : "-"}</div><div className="label">Tempo (BPM, estimated)</div></div>
        <div className="card stat"><div className="big">{a.processing_s}s</div><div className="label">Processing time</div></div>
      </div>

      {a.key?.ambiguous && a.key.alternatives[0] && (
        <div className="card warn">
          Close call: this could also be {a.key.alternatives[0].tonic} {a.key.alternatives[0].mode}. Short clips often sound
          the same in a relative major and minor. Trust your ears.
        </div>
      )}

      {a.scale && (
        <div className="card">
          <h2>Scale: {a.scale.name}</h2>
          <p>
            {a.scale.pitch_classes.map((p) => <span key={p} className="pill">{p}</span>)}
          </p>
          <p>
            {Math.round(a.scale.coverage * 100)}% of what you played is inside this scale.
            {a.scale.unused.length > 0 && <> Scale notes you did not play: {a.scale.unused.join(", ")}.</>}
          </p>
        </div>
      )}

      <div className="card"><h2>Which notes you used</h2><PitchChart data={a.pitch_classes} /></div>
      <div className="card"><h2>Chroma over time</h2><ChromaHeatmap chroma={a.chroma} /></div>
      {a.scale && (
        <div className="card">
          <h2>The scale on the fretboard</h2>
          <Fretboard tuning={tuning} scaleNotes={a.scale.pitch_classes} root={a.scale.tonic} />
        </div>
      )}

      <div className="card">
        {a.tab ? (
          <Link className="btn" href={`/tab?id=${a.analysis_id}`}>Open Tab Studio</Link>
        ) : (
          <span>No tab for this instrument.</span>
        )}{" "}
        <Link className="btn ghost" href={`/ask?id=${a.analysis_id}`}>Ask Versic about this</Link>
      </div>
    </div>
  );
}
