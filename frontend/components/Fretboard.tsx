const NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"];
const FRETS = 12;
const FW = 52;
const SH = 28;
const DOTS = [3, 5, 7, 9];

interface Props {
  tuning: number[]; // MIDI of open strings, lowest first
  scaleNotes: string[]; // e.g. ["A","C","D","E","G"]
  root: string;
}

export default function Fretboard({ tuning, scaleNotes, root }: Props) {
  const n = tuning.length;
  const left = 30;
  const width = left + (FRETS + 1) * FW;
  const height = n * SH + 20;
  const yOf = (s: number) => 14 + (n - 1 - s) * SH + SH / 2 - 6;
  const set = new Set(scaleNotes);

  return (
    <div style={{ overflowX: "auto" }}>
      <svg width={width} height={height} role="img" aria-label={`Fretboard showing ${scaleNotes.join(" ")}`}>
        {Array.from({ length: FRETS + 1 }, (_, f) => (
          <line key={f} x1={left + f * FW} x2={left + f * FW} y1={yOf(n - 1)} y2={yOf(0)} stroke={f === 0 ? "#713b60" : "#f7b6d2"} strokeWidth={f === 0 ? 4 : 2} />
        ))}
        {Array.from({ length: n }, (_, s) => (
          <line key={s} x1={left} x2={width} y1={yOf(s)} y2={yOf(s)} stroke="#cdbdff" strokeWidth={1.5} />
        ))}
        {DOTS.map((f) => (
          <text key={f} x={left + f * FW - FW / 2} y={height - 2} textAnchor="middle" fontSize={11} fill="#a58bb0">{f}</text>
        ))}
        {tuning.map((open, s) =>
          Array.from({ length: FRETS + 1 }, (_, f) => {
            const name = NAMES[(open + f) % 12];
            if (!set.has(name)) return null;
            const cx = f === 0 ? left - 14 : left + f * FW - FW / 2;
            const isRoot = name === root;
            return (
              <g key={`${s}-${f}`}>
                <circle cx={cx} cy={yOf(s)} r={11} fill={isRoot ? "#ff75b5" : "#cdbdff"} />
                <text x={cx} y={yOf(s) + 4} textAnchor="middle" fontSize={10} fill={isRoot ? "#fff" : "#713b60"} fontWeight={600}>{name}</text>
              </g>
            );
          })
        )}
      </svg>
    </div>
  );
}
