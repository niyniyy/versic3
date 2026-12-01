"""audio file -> notes -> tab + theory. No web code here, so it is fully testable."""

import time

from . import theory
from .fretting import assign_positions
from .tabdata import build_tab, suggest_bpm
from .tabs import get_tuning, midi_name


def run(path: str, transcribe_fn, instrument="guitar", tuning_id="standard", bpm=None, title="recording") -> dict:
    t0 = time.time()
    notes = transcribe_fn(path)
    duration = max((n["end_s"] for n in notes), default=0.0)
    out = {"instrument": instrument, "notes": notes, "duration_s": round(duration, 2),
           "warnings": [], "tab": None, "tuning": None}
    if not notes:
        out["warnings"].append("No notes were detected. Try a clearer or louder recording.")

    resolved = get_tuning(instrument, tuning_id)
    if resolved and notes:
        tid, open_midi, max_fret = resolved
        unplaced = assign_positions(notes, open_midi, max_fret)
        if unplaced:
            out["warnings"].append(f"{unplaced} note(s) could not be placed on the {instrument} and were left off the tab.")
        tuning = {"id": tid, "names": [midi_name(m) for m in open_midi], "midi": open_midi}
        fit = suggest_bpm(notes)
        use_bpm = bpm or fit or 100
        out["tuning"] = tuning
        out["tempo"] = {"bpm": use_bpm, "fit_bpm": fit}
        out["tab"] = build_tab(notes, instrument, tuning, use_bpm, notes[0]["start_s"], title)

    out.update(theory.analyse(notes, duration_s=duration))
    out["processing_s"] = round(time.time() - t0, 2)
    return out
