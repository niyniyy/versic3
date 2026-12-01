r"""Write a DRAFT reference file for a clip, so you only have to fix it instead of typing it.

    python -m experiments.draft_ref eval\clips\riff1.wav guitar

The draft comes from the detector. Scoring the detector against its own draft gives a fake
100 percent. Listen to the clip and edit every row: fix wrong pitches, delete notes that were
not played, add missed ones. string 1 = lowest string.
"""

import csv
import sys
from pathlib import Path

from backend.fretting import assign_positions
from backend.tabs import get_tuning


def write_draft(clip: Path, notes: list, instrument: str, tuning: str) -> Path:
    resolved = get_tuning(instrument, tuning)
    if resolved:
        assign_positions(notes, resolved[1], resolved[2])
    out = clip.parent.parent / "refs" / (clip.stem + ".csv")
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["onset_s", "pitch", "string", "fret"])
        for n in notes:
            s = n.get("string")
            w.writerow([n["start_s"], n["name"], "" if s is None else s + 1,
                        "" if n.get("fret") is None else n["fret"]])
    return out


def main():
    if len(sys.argv) < 3:
        raise SystemExit("usage: python -m experiments.draft_ref <clip> <guitar|bass> [tuning]")
    clip, instrument = Path(sys.argv[1]), sys.argv[2]
    tuning = sys.argv[3] if len(sys.argv) > 3 else "standard"
    from backend.transcribe import transcribe
    notes = transcribe(str(clip))
    out = write_draft(clip, notes, instrument, tuning)
    print(f"Wrote {out} with {len(notes)} notes. Now listen to the clip and correct every row.")


if __name__ == "__main__":
    main()
