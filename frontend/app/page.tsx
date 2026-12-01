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
          Play something. Versic listens, writes the guitar tab, finds the key and scale, and explains it.
        </p>
        <Link className="btn" href="/analyse">Upload a recording</Link>
      </div>
      <div className="grid">
        <div className="card"><h2>Analyse</h2>Upload a wav or mp3 and see the notes, key, scale and tempo.</div>
        <div className="card"><h2>Tab Studio</h2>A playable guitar tab. Change the tempo and copy it as text.</div>
        <div className="card"><h2>Ask Versic</h2>Questions answered from your own recording and a small theory library.</div>
        <div className="card"><h2>Journal</h2>Everything you analysed, with badges to collect.</div>
      </div>
    </main>
  );
}
