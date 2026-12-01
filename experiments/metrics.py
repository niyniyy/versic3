"""Note-level scoring: a predicted note is correct if its pitch matches exactly
and its start is within 50 ms of a reference note. Each reference note can be
used once."""

import csv
import re


def match_notes(ref, pred, tol=0.05):
    """ref: [{'pitch','start'}], pred: [{'pitch_midi','start_s'}].
    Returns (true_positives, octave_errors)."""
    used = set()
    tp = 0
    for r in ref:
        for j, p in enumerate(pred):
            if j in used:
                continue
            if abs(p["start_s"] - r["start"]) <= tol and p["pitch_midi"] == r["pitch"]:
                used.add(j)
                tp += 1
                break
    octave = 0
    for r in ref:
        for j, p in enumerate(pred):
            if j in used:
                continue
            if abs(p["start_s"] - r["start"]) <= tol and abs(p["pitch_midi"] - r["pitch"]) == 12:
                used.add(j)
                octave += 1
                break
    return tp, octave


def prf(tp, n_pred, n_ref):
    p = tp / n_pred if n_pred else 0.0
    r = tp / n_ref if n_ref else 0.0
    f = 2 * p * r / (p + r) if (p + r) else 0.0
    return p, r, f


# ---------- real-recording scoring (Day 1) ----------

_NAMES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def note_to_midi(text: str) -> int:
    """'40' -> 40, 'E2' -> 40, 'F#3' -> 54, 'Bb2' -> 46."""
    t = text.strip()
    if t.lstrip("-").isdigit():
        return int(t)
    m = re.fullmatch(r"([A-Ga-g])([#b]?)(-?\d)", t)
    if not m:
        raise ValueError(f"Cannot read note '{text}'. Use a MIDI number or a name like E2 or F#3.")
    n = _NAMES[m.group(1).upper()] + {"#": 1, "b": -1, "": 0}[m.group(2)]
    return n + 12 * (int(m.group(3)) + 1)


def load_ref_csv(path):
    """Columns: onset_s, pitch, and optionally string, fret (string 1 = lowest). Returns note dicts."""
    out = []
    with open(path, newline="") as f:
        for row in csv.DictReader(f):
            if not (row.get("onset_s") or "").strip():
                continue
            n = {"start": float(row["onset_s"]), "pitch": note_to_midi(row["pitch"]),
                 "string": None, "fret": None}
            if (row.get("string") or "").strip() and (row.get("fret") or "").strip():
                n["string"] = int(row["string"]) - 1   # file is 1-based, code is 0-based
                n["fret"] = int(row["fret"])
            out.append(n)
    return sorted(out, key=lambda n: n["start"])


def pair_notes(ref, pred, tol=0.05):
    """One-to-one pairs (ref_index, pred_index): same pitch, onsets within tol seconds."""
    used, pairs = set(), []
    for i, r in enumerate(ref):
        for j, p in enumerate(pred):
            if j not in used and p["pitch_midi"] == r["pitch"] and abs(p["start_s"] - r["start"]) <= tol:
                used.add(j)
                pairs.append((i, j))
                break
    return pairs


def score_clip(ref, pred, tol=0.05, loose=0.10):
    """The five numbers the project spec asks for, except processing time (measured by the caller)."""
    pairs = pair_notes(ref, pred, tol)
    tp = len(pairs)
    p, r, f1 = prf(tp, len(pred), len(ref))
    onset_err = [abs(pred[j]["start_s"] - ref[i]["start"]) * 1000 for i, j in pairs]

    # pitch accuracy ignores strict timing: did a detected note with the right pitch start near it?
    near = 0
    for r_ in ref:
        if any(p_["pitch_midi"] == r_["pitch"] and abs(p_["start_s"] - r_["start"]) <= loose for p_ in pred):
            near += 1

    judged = [(i, j) for i, j in pairs if ref[i]["string"] is not None]
    right = sum(1 for i, j in judged
                if pred[j].get("string") == ref[i]["string"] and pred[j].get("fret") == ref[i]["fret"])
    return {
        "n_ref": len(ref), "n_pred": len(pred), "tp": tp,
        "precision": p, "recall": r, "f1": f1,
        "pitch_acc": near / len(ref) if ref else 0.0,
        "onset_err_ms": sum(onset_err) / len(onset_err) if onset_err else None,
        "tab_judged": len(judged), "tab_right": right,
    }
