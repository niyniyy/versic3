"""Pure numpy: constants, note -> label grids, alignment, and the decoder. No audio or torch here."""

import numpy as np

SR = 22050
HOP = 512
FPS = SR / HOP            # ~43.07 frames per second
LOW, HIGH = 40, 88        # E2 .. E6
N_PITCH = HIGH - LOW + 1  # 49
BINS_PER_SEMITONE = 3
N_BINS = N_PITCH * BINS_PER_SEMITONE   # 147
WIN = 215                 # ~5 seconds


def notes_to_grids(notes, n_frames, fps=FPS, min_dur=0.08):
    """notes: iterable of (start_s, end_s, pitch). Returns (frame, onset), each uint8 (N_PITCH, n_frames).
    Onset is marked on the start frame and one frame either side."""
    frame = np.zeros((N_PITCH, n_frames), np.uint8)
    onset = np.zeros((N_PITCH, n_frames), np.uint8)
    for s, e, p in notes:
        p = int(p)
        if not (LOW <= p <= HIGH) or e - s < min_dur:
            continue
        r = p - LOW
        a = int(round(s * fps))
        b = max(a + 1, int(round(e * fps)))
        if a >= n_frames or b <= 0:
            continue
        frame[r, max(a, 0):min(b, n_frames)] = 1
        for k in (a - 1, a, a + 1):
            if 0 <= k < n_frames:
                onset[r, k] = 1
    return frame, onset


def kept_notes(notes, min_dur=0.08):
    return [(float(s), float(e), int(p)) for s, e, p in notes if LOW <= int(p) <= HIGH and e - s >= min_dur]


def estimate_lag(env, onset_grid, max_lag=8):
    """How many frames the labels must move LATER to line up with the audio (negative = earlier)."""
    env = np.asarray(env, float)
    env = np.clip(env - np.median(env), 0, None)
    lab = onset_grid.max(axis=0).astype(float)
    # the stored onsets are 3 frames wide; keep only the centre frame so the peak is sharp
    centre = lab * np.roll(lab, 1) * np.roll(lab, -1)
    if centre.sum() > 0:
        lab = centre
    T = min(len(env), len(lab))
    env, lab = env[:T], lab[:T]
    best_lag, best = 0, -1.0
    for lag in range(-max_lag, max_lag + 1):
        if lag >= 0:
            c = float(env[lag:] @ lab[:T - lag])
        else:
            c = float(env[:T + lag] @ lab[-lag:])
        if c > best:
            best, best_lag = c, lag
    return best_lag


def shift_grid(grid, lag):
    out = np.zeros_like(grid)
    if lag > 0:
        out[:, lag:] = grid[:, :-lag]
    elif lag < 0:
        out[:, :lag] = grid[:, -lag:]
    else:
        out = grid.copy()
    return out


def decode_notes(frame_prob, onset_prob, fps=FPS, on_thr=0.5, fr_thr=0.4, min_dur=0.06):
    """Probabilities (N_PITCH, T) -> list of (start_s, end_s, midi_pitch, confidence)."""
    from scipy.signal import find_peaks

    notes = []
    T = frame_prob.shape[1]
    for r in range(N_PITCH):
        peaks, props = find_peaks(onset_prob[r], height=on_thr, distance=2)
        for i, t0 in enumerate(peaks):
            limit = peaks[i + 1] if i + 1 < len(peaks) else T
            t1 = t0 + 1
            while t1 < limit and frame_prob[r, t1] >= fr_thr:
                t1 += 1
            if (t1 - t0) / fps < min_dur:
                continue
            notes.append((t0 / fps, t1 / fps, LOW + r, float(props["peak_heights"][i])))
    notes.sort(key=lambda n: (n[0], n[2]))
    return notes


def match_onsets(ref, pred, tol=0.05):
    """Greedy one-to-one match: same pitch, onsets within tol seconds. ref/pred: (start, end, pitch, ...)."""
    used, tp, errs = set(), 0, []
    for rs, _, rp, *_ in sorted(ref):
        best, bj = tol + 1e-9, None
        for j, (ps, _, pp, *_) in enumerate(pred):
            if j in used or pp != rp:
                continue
            d = abs(ps - rs)
            if d <= tol and d < best:
                best, bj = d, j
        if bj is not None:
            used.add(bj)
            tp += 1
            errs.append(best * 1000)
    p = tp / len(pred) if pred else 0.0
    r = tp / len(ref) if ref else 0.0
    f1 = 2 * p * r / (p + r) if p + r else 0.0
    return {"tp": tp, "precision": p, "recall": r, "f1": f1,
            "onset_err_ms": (sum(errs) / len(errs)) if errs else None}
