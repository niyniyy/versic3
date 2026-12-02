"""Key, scale and pitch-class analysis from detected notes (and optional audio chroma)."""

import numpy as np

PITCH_CLASSES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]

# Krumhansl-Kessler key profiles
MAJOR_PROFILE = np.array([6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88])
MINOR_PROFILE = np.array([6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17])

# Temperley (2005) CBMS profiles - better calibrated for pop/rock/guitar audio chroma
TEMPERLEY_MAJOR = np.array([5.0, 2.0, 3.5, 2.0, 4.5, 4.0, 2.0, 4.5, 2.0, 3.5, 1.5, 4.0])
TEMPERLEY_MINOR = np.array([5.0, 2.0, 3.5, 4.5, 2.0, 4.0, 2.0, 4.5, 3.5, 2.0, 1.5, 4.0])

# name -> (semitone steps from the tonic, which key mode it belongs to)
SCALES = {
    "major": ([0, 2, 4, 5, 7, 9, 11], "major"),
    "major pentatonic": ([0, 2, 4, 7, 9], "major"),
    "mixolydian": ([0, 2, 4, 5, 7, 9, 10], "major"),
    "natural minor": ([0, 2, 3, 5, 7, 8, 10], "minor"),
    "minor pentatonic": ([0, 3, 5, 7, 10], "minor"),
    "blues": ([0, 3, 5, 6, 7, 10], "minor"),
    "dorian": ([0, 2, 3, 5, 7, 9, 10], "minor"),
}
MODE_BONUS = 0.02      # a scale that matches the key's mode wins close calls
SIZE_PENALTY = 0.01    # per scale tone: a smaller scale that fits is a tighter explanation
AMBIGUOUS_GAP = 0.03   # if the best two keys score this close, say the key is uncertain


def pitch_class_weights(notes: list) -> np.ndarray:
    """Share of the recording each pitch class takes, weighted by duration and confidence."""
    w = np.zeros(12)
    for n in notes:
        w[n["pitch_midi"] % 12] += (n["end_s"] - n["start_s"]) * max(n.get("confidence", 1.0), 0.05)
    total = w.sum()
    return w / total if total > 0 else w


def estimate_key(w: np.ndarray, top: int = 3, profile: str = "krumhansl") -> dict | None:
    if w.sum() == 0 or np.std(w) == 0:
        return None
    maj_p, min_p = (TEMPERLEY_MAJOR, TEMPERLEY_MINOR) if profile == "temperley" else (MAJOR_PROFILE, MINOR_PROFILE)
    cands = []
    for tonic in range(12):
        for mode, prof in (("major", maj_p), ("minor", min_p)):
            r = float(np.corrcoef(w, np.roll(prof, tonic))[0, 1])
            cands.append({"tonic": PITCH_CLASSES[tonic], "mode": mode, "score": round(r, 3)})
    cands.sort(key=lambda c: c["score"], reverse=True)
    best = dict(cands[0])
    best["alternatives"] = cands[1 : top]
    best["ambiguous"] = (cands[0]["score"] - cands[1]["score"]) < AMBIGUOUS_GAP
    return best


def identify_scale(w: np.ndarray, key: dict) -> dict | None:
    """Best scale built on the key's tonic. The tonic is fixed so that A minor pentatonic
    and C major pentatonic (the same notes) are never confused: the key decides."""
    if key is None:
        return None
    t = PITCH_CLASSES.index(key["tonic"])
    cands = []
    for name, (steps, family) in SCALES.items():
        pcs = [(t + s) % 12 for s in steps]
        inside = float(sum(w[p] for p in pcs))
        score = inside - SIZE_PENALTY * len(steps) + (MODE_BONUS if family == key["mode"] else 0.0)
        unused = [PITCH_CLASSES[p] for p in pcs if w[p] < 0.01]
        cands.append({
            "tonic": key["tonic"],
            "name": f"{key['tonic']} {name}",
            "pitch_classes": [PITCH_CLASSES[p] for p in pcs],
            "coverage": round(inside, 3),         # share of the recording inside this scale
            "unused": unused,                      # scale notes that were never played
            "match": round(score, 3),
        })
    cands.sort(key=lambda c: c["match"], reverse=True)
    best = dict(cands[0])
    best["alternatives"] = cands[1:3]
    return best


def pitch_class_table(w: np.ndarray, scale: dict | None) -> list:
    inside = set(scale["pitch_classes"]) if scale else set()
    return [{"name": PITCH_CLASSES[i], "weight": round(float(w[i]), 3), "in_scale": PITCH_CLASSES[i] in inside}
            for i in range(12)]


def chroma_from_audio(y, sr: int, hop_length: int = 2048, max_frames: int = 120, tuning: float = 0.0) -> dict:
    """12-bin chroma over time from the audio itself (needs librosa). Rows = time frames."""
    import librosa

    c = librosa.feature.chroma_cqt(
        y=y,
        sr=sr,
        hop_length=hop_length,
        fmin=librosa.note_to_hz("C2"),
        n_octaves=5,
        bins_per_octave=36,
        tuning=tuning,
    )   # 12 x frames
    if c.shape[1] > max_frames:
        step = int(np.ceil(c.shape[1] / max_frames))
        cols = c.shape[1] // step
        c = c[:, : cols * step].reshape(12, cols, step).mean(axis=2)
        hop_length *= step
    peak = float(c.max())
    c = c / peak if peak > 0 else c
    return {"hop_s": round(hop_length / sr, 4), "frames": int(c.shape[1]),
            "data": [[round(float(v), 2) for v in c[:, i]] for i in range(c.shape[1])]}


def chroma_from_notes(notes: list, duration_s: float, frames: int = 60) -> dict:
    """Same shape as chroma_from_audio, built from detected notes. Used when the audio chroma fails."""
    hop = duration_s / frames if frames and duration_s > 0 else 1.0
    grid = np.zeros((frames, 12))
    for n in notes:
        a = int(n["start_s"] / hop)
        b = min(frames, int(n["end_s"] / hop) + 1)
        grid[a:b, n["pitch_midi"] % 12] += max(n.get("confidence", 1.0), 0.05)
    peak = grid.max()
    grid = grid / peak if peak > 0 else grid
    return {"hop_s": round(hop, 4), "frames": frames,
            "data": [[round(float(v), 2) for v in row] for row in grid]}


def analyse(notes: list, y=None, sr: int = 22050, duration_s: float = 0.0) -> dict:
    """Everything the Theory Studio shows."""
    w = pitch_class_weights(notes)
    key = estimate_key(w)
    scale = identify_scale(w, key)
    try:
        chroma = chroma_from_audio(y, sr) if y is not None else chroma_from_notes(notes, duration_s)
    except Exception:
        chroma = chroma_from_notes(notes, duration_s)
    return {"key": key, "scale": scale, "pitch_classes": pitch_class_table(w, scale), "chroma": chroma}
