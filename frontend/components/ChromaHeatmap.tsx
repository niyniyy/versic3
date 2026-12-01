import type { Chroma } from "@/lib/types";

const NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
const W = 6; // px per time frame
const H = 16; // px per pitch class

/** light milk -> bubblegum */
function colour(v: number): string {
  const t = Math.max(0, Math.min(1, v));
  const r = Math.round(255 + (255 - 255) * t);
  const g = Math.round(240 + (117 - 240) * t);
  const b = Math.round(246 + (181 - 246) * t);
  return `rgb(${r},${g},${b})`;
}

export default function ChromaHeatmap({ chroma }: { chroma: Chroma }) {
  const frames = chroma.data.length;
  if (frames === 0) return <p>No chroma data.</p>;
  const labelW = 28;
  return (
    <div style={{ display: "flex" }}>
      <svg width={labelW} height={12 * H} aria-hidden="true" style={{ flexShrink: 0 }}>
        {NAMES.map((n, i) => (
          <text key={n} x={labelW - 4} y={(11 - i) * H + 12} textAnchor="end" fontSize={11} fill="#713b60">{n}</text>
        ))}
      </svg>
      <div style={{ overflowX: "auto" }}>
        <svg width={frames * W} height={12 * H} role="img" aria-label="Chroma heatmap: how strongly each pitch class sounds over time">
          {chroma.data.map((row, f) =>
            row.map((v, p) => (
              <rect key={`${f}-${p}`} x={f * W} y={(11 - p) * H} width={W} height={H} fill={colour(v)}>
                <title>{`${NAMES[p]} at ${(f * chroma.hop_s).toFixed(1)} s: ${v}`}</title>
              </rect>
            ))
          )}
        </svg>
      </div>
    </div>
  );
}
