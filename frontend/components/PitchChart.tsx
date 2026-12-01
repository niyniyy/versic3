import type { PitchClass } from "@/lib/types";

export default function PitchChart({ data }: { data: PitchClass[] }) {
  const max = Math.max(0.0001, ...data.map((d) => d.weight));
  return (
    <div>
      <div style={{ display: "flex", alignItems: "flex-end", gap: 6, height: 150 }}>
        {data.map((d) => (
          <div key={d.name} style={{ flex: 1, textAlign: "center" }} title={`${d.name}: ${Math.round(d.weight * 100)}%`}>
            <div
              style={{
                height: Math.max(3, (d.weight / max) * 120),
                background: d.in_scale ? "#ff75b5" : "#cdbdff",
                borderRadius: "8px 8px 2px 2px",
              }}
            />
            <div style={{ fontSize: 12, marginTop: 4, fontWeight: d.in_scale ? 600 : 400 }}>{d.name}</div>
          </div>
        ))}
      </div>
      <p style={{ fontSize: 13, margin: "8px 0 0" }}>
        Pink bars are notes inside the detected scale. Lavender bars are outside it.
      </p>
    </div>
  );
}
