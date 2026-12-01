import type { TabData } from "./types";

const CELL = 3; // characters per grid step

/** "E2" -> "E". The highest string gets a lowercase letter if it matches the lowest (E A D G B e). */
export function stringLabels(names: string[]): string[] {
  const letters = names.map((n) => n.replace(/[0-9-]/g, ""));
  return letters.map((l, i) =>
    i === letters.length - 1 && letters.length > 1 && l === letters[0]
      ? l.toLowerCase()
      : l
  );
}

/** Plain-text tab for download and copy. Built from the same data the viewer draws. */
export function tabToAscii(tab: TabData, barsPerRow = 2): string {
  const labels = stringLabels(tab.tuning.names);
  const width = Math.max(...labels.map((l) => l.length));
  const spb = tab.steps_per_bar;

  const out: string[] = [
    "versic tab",
    `Song: ${tab.title}`,
    `Tuning: ${tab.tuning.names.join(" ")} (${tab.tuning.id})   Tempo: ${Math.round(tab.bpm)} BPM   Time: 4/4   One column = one sixteenth note`,
    "Generated automatically as a playable arrangement. Check it by ear.",
    "",
  ];

  for (let first = 0; first < tab.n_measures; first += barsPerRow) {
    const last = Math.min(tab.n_measures, first + barsPerRow);

    let ruler = " ".repeat(width + 1);
    for (let b = first; b < last; b++) {
      for (let s = 0; s < spb; s++) {
        ruler +=
          s % tab.steps_per_beat === 0
            ? String(s / tab.steps_per_beat + 1).padEnd(CELL, " ")
            : " ".repeat(CELL);
      }
      ruler += " ";
    }
    out.push(ruler.trimEnd());

    for (let s = labels.length - 1; s >= 0; s--) {
      let line = labels[s].padEnd(width, " ") + "|";
      for (let b = first; b < last; b++) {
        const cells = new Map<number, number>();
        for (const e of tab.measures[b].events) {
          if (e.string === s) cells.set(e.step, e.fret);
        }
        for (let k = 0; k < spb; k++) {
          const fret = cells.get(k);
          line +=
            fret === undefined ? "-".repeat(CELL) : String(fret).padEnd(CELL, "-");
        }
        line += "|";
      }
      out.push(line);
    }
    out.push("");
  }
  return out.join("\n");
}
