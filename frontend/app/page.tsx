import Link from "next/link";

const PETALS = Array.from({ length: 10 }, (_, i) => ({
  left: `${(i * 10 + 4) % 100}%`,
  duration: `${9 + (i % 5) * 2}s`,
  delay: `${(i * 1.3) % 8}s`,
}));

export default function Home() {
  return (
    <main className="page">
      {PETALS.map((p, i) => (
        <span key={i} className="petal" style={{ left: p.left, animationDuration: p.duration, animationDelay: p.delay }}>
          &#127800;
        </span>
      ))}
      <div className="card" style={{ textAlign: "center", padding: "40px 20px" }}>
        <h1>versic &#127926;</h1>
        <p style={{ fontSize: "1.15rem" }}>
          Drop in a song video or guitar recording. Versic identifies the song, extracts the key, scale, tempo, chords,
          and guitar tab, and explains the music theory behind it.
        </p>
        <div style={{ display: "flex", gap: 10, justifyContent: "center", flexWrap: "wrap" }}>
          <Link className="btn" href="/song">Open Song Analyser</Link>
          <Link className="btn ghost" href="/analyse">Analyse Guitar Practice</Link>
        </div>
      </div>
      <div className="grid">
        <div className="card">
          <h2>Song Analyser</h2>
          Upload a music video or paste a YouTube link to identify the track and get its key, scale, tempo, chords, and background.
        </div>
        <div className="card">
          <h2>Practice &amp; Tab Studio</h2>
          Record or upload guitar audio and inspect playable tabs, fretboard scale overlays, and pitch heatmaps.
        </div>
        <div className="card">
          <h2>Ask Versic (Agentic AI)</h2>
          Ask a bounded, tool-using agent grounded in your recording&apos;s notes, chords, tabs, technique diagnostics, and theory library.
        </div>
        <div className="card">
          <h2>Journal</h2>
          Keep track of songs and recordings you analysed, with badges and quick links back to every report.
        </div>
      </div>
    </main>
  );
}
