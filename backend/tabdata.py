"""Turns detected notes into a structured tab: measures, strings, frets, timing.

This is the data that gets stored, drawn and exported. The ASCII tab is only
one view of it.
"""

import statistics

STEPS_PER_BEAT = 4          # sixteenth-note grid
BEATS_PER_BAR = 4           # 4/4 only for now
STEPS_PER_BAR = STEPS_PER_BEAT * BEATS_PER_BAR
TAB_VERSION = 1


def suggest_bpm(notes: list):
    """Guess a tempo from the typical gap between note starts, folded into 70..160 BPM."""
    starts = sorted(n["start_s"] for n in notes)
    gaps = [b - a for a, b in zip(starts, starts[1:]) if b - a > 0.08]
    if len(gaps) < 2:
        return None
    bpm = 60.0 / statistics.median(gaps)
    while bpm < 70:
        bpm *= 2
    while bpm > 160:
        bpm /= 2
    return round(bpm)


def build_tab(notes: list, instrument: str, tuning: dict, bpm: float, offset_s: float, title: str) -> dict:
    """notes must already carry 'string' and 'fret' (see tabs.assign_frets)."""
    bpm = max(30.0, min(260.0, float(bpm)))
    step_s = 60.0 / bpm / STEPS_PER_BEAT

    taken = set()
    placed = []
    unplaced = 0
    for n in notes:
        if n.get("string") is None or n.get("fret") is None:
            unplaced += 1
            continue
        step = max(0, round((n["start_s"] - offset_s) / step_s))
        while (step, n["string"]) in taken:   # never overwrite a column
            step += 1
        taken.add((step, n["string"]))
        length = max(1, round((n["end_s"] - n["start_s"]) / step_s))
        placed.append({"step": step, "string": n["string"], "fret": n["fret"],
                       "length": length, "midi": n["pitch_midi"], "name": n["name"],
                       "note_id": n["id"], "start_s": n["start_s"]})

    last = max((p["step"] for p in placed), default=0)
    n_measures = max(1, last // STEPS_PER_BAR + 1)
    measures = [{"index": i, "events": []} for i in range(n_measures)]
    for p in sorted(placed, key=lambda e: (e["step"], e["string"])):
        m, s = divmod(p["step"], STEPS_PER_BAR)
        measures[m]["events"].append({**p, "step": s})
        # 'step' is now the position inside its measure, 0..15

    return {
        "version": TAB_VERSION,
        "title": title,
        "instrument": instrument,
        "tuning": {"id": tuning["id"], "names": tuning["names"], "midi": tuning["midi"]},
        "bpm": round(bpm, 1),
        "beats_per_bar": BEATS_PER_BAR,
        "steps_per_beat": STEPS_PER_BEAT,
        "steps_per_bar": STEPS_PER_BAR,
        "offset_s": round(offset_s, 3),
        "n_measures": n_measures,
        "n_events": len(placed),
        "unplaced": unplaced,
        "measures": measures,
    }
