"use client";

import type { TabData } from "@/lib/types";
import { stringLabels } from "@/lib/tabText";

const STEP_W = 26;
const LINE_GAP = 26;
const TOP = 40;
const BOTTOM = 22;
const PAD = 8;
const LABEL_W = 34;

interface Props {
  tab: TabData;
  onSeek?: (seconds: number) => void;
}

export default function TabViewer({ tab, onSeek }: Props) {
  const nStrings = tab.tuning.names.length;
  const labels = stringLabels(tab.tuning.names);
  const measureW = tab.steps_per_bar * STEP_W + PAD * 2;
  const bodyW = tab.n_measures * measureW + 2;
  const height = TOP + (nStrings - 1) * LINE_GAP + BOTTOM;
  const yOf = (s: number) => TOP + (nStrings - 1 - s) * LINE_GAP;
  const firstY = yOf(nStrings - 1);
  const lastY = yOf(0);

  return (
    <div className="tabwrap">
      <svg width={LABEL_W} height={height} aria-hidden="true" style={{ flexShrink: 0, background: "#fff0f6" }}>
        {labels.map((l, s) => (
          <text key={s} x={LABEL_W - 10} y={yOf(s) + 4} textAnchor="end" fill="#713b60" fontSize={13} fontFamily="monospace">
            {l}
          </text>
        ))}
      </svg>

      <div className="tabscroll">
        <svg
          width={bodyW}
          height={height}
          role="img"
          aria-label={`Guitar tab, ${tab.n_measures} bars at ${Math.round(tab.bpm)} beats per minute, ${tab.n_events} notes`}
        >
          {labels.map((_, s) => (
            <line key={s} x1={0} x2={bodyW} y1={yOf(s)} y2={yOf(s)} stroke="#f7b6d2" strokeWidth={1.5} />
          ))}

          {Array.from({ length: tab.n_measures }, (_, m) => {
            const x0 = m * measureW;
            return (
              <g key={m}>
                <line x1={x0} x2={x0} y1={firstY} y2={lastY} stroke="#713b60" strokeWidth={1.5} />
                <text x={x0 + 6} y={16} fill="#713b60" fontSize={11}>{m + 1}</text>
                {Array.from({ length: tab.beats_per_bar }, (_, b) => {
                  const x = x0 + PAD + b * tab.steps_per_beat * STEP_W;
                  return (
                    <g key={b}>
                      <line x1={x} x2={x} y1={TOP - 12} y2={TOP - 6} stroke="#cdbdff" />
                      <text x={x + 3} y={TOP - 14} fill="#a58bb0" fontSize={10}>{b + 1}</text>
                    </g>
                  );
                })}
              </g>
            );
          })}
          <line x1={tab.n_measures * measureW} x2={tab.n_measures * measureW} y1={firstY} y2={lastY} stroke="#713b60" strokeWidth={2} />

          {tab.measures.map((m) =>
            m.events.map((e) => {
              const text = String(e.fret);
              const w = text.length * 9 + 8;
              const cx = m.index * measureW + PAD + e.step * STEP_W + STEP_W / 2;
              const cy = yOf(e.string);
              return (
                <g
                  key={`${m.index}-${e.step}-${e.string}`}
                  onClick={() => onSeek?.(e.start_s)}
                  style={onSeek ? { cursor: "pointer" } : undefined}
                >
                  <title>{`${e.name}, ${e.start_s.toFixed(2)} s`}</title>
                  <rect x={cx - w / 2} y={cy - 10} width={w} height={20} rx={10} fill="#ff75b5" />
                  <text x={cx} y={cy + 5} textAnchor="middle" fill="#ffffff" fontSize={14} fontWeight={700} fontFamily="monospace">
                    {text}
                  </text>
                </g>
              );
            })
          )}
        </svg>
      </div>
    </div>
  );
}
