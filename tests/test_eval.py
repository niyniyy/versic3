import csv

from experiments.draft_ref import write_draft
from experiments.evaluate_real import evaluate


def fake(path):
    pitches = [57, 60, 62, 64, 62, 60, 57, 52]
    return [{"start_s": i * 0.5, "end_s": i * 0.5 + 0.4, "pitch_midi": p, "confidence": 0.9, "id": i, "name": "x"}
            for i, p in enumerate(pitches)]


def test_draft_then_evaluate(tmp_path):
    (tmp_path / "clips").mkdir()
    (tmp_path / "clips" / "riff.wav").write_bytes(b"x")
    from backend.tabs import midi_name
    notes = fake("")
    for n in notes:
        n["name"] = midi_name(n["pitch_midi"])
    write_draft(tmp_path / "clips" / "riff.wav", notes, "guitar", "standard")
    with open(tmp_path / "manifest.csv", "w", newline="") as f:
        csv.writer(f).writerows([["clip", "instrument", "tuning", "key", "scale"],
                                 ["riff.wav", "guitar", "standard", "A minor", "A minor pentatonic"]])
    rows = evaluate(tmp_path, fake)
    r = rows[0]
    assert r[1] == r[2] == r[3] == 8            # ref, pred, correct
    assert r[4] == r[5] == 1.0                  # precision, recall
    assert r[9] == r[10] == 8                   # string/fret all right
    assert r[11] == "yes" and r[12] == "yes"
