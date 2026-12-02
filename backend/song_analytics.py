"""Audio-level music theory, chord progression, beat/tempo, and educational song analytics."""

import os
import tempfile

import numpy as np

from . import theory
from .fretting import assign_positions
from .tabdata import build_tab
from .tabs import get_tuning, midi_name
from .theory import PITCH_CLASSES

_MAJOR_T = np.array([1.0, 0, 0, 0, 0.85, 0, 0, 0.90, 0, 0, 0, 0])
_MINOR_T = np.array([1.0, 0, 0, 0.85, 0, 0, 0, 0.90, 0, 0, 0, 0])
_DOM7_T = np.array([1.0, 0, 0, 0, 0.80, 0, 0, 0.85, 0, 0, 0.70, 0])
_MIN7_T = np.array([1.0, 0, 0, 0.80, 0, 0, 0, 0.85, 0, 0, 0.70, 0])
_MAJ7_T = np.array([1.0, 0, 0, 0, 0.80, 0, 0, 0.85, 0, 0, 0, 0.70])

_CHORD_SPECS = (
    ("", _MAJOR_T, 0.0, (0, 4, 7)),
    ("m", _MINOR_T, 0.0, (0, 3, 7)),
    ("7", _DOM7_T, 0.03, (0, 4, 7, 10)),
    ("m7", _MIN7_T, 0.03, (0, 3, 7, 10)),
    ("maj7", _MAJ7_T, 0.04, (0, 4, 7, 11)),
)


def _build_chord_bank():
    names, vecs, roots, penalties, pc_sets = [], [], [], [], []
    for root in range(12):
        for suffix, tmpl, pen, intervals in _CHORD_SPECS:
            v = np.roll(tmpl, root)
            names.append(f"{PITCH_CLASSES[root]}{suffix}")
            vecs.append(v / np.linalg.norm(v))
            roots.append(root)
            penalties.append(pen)
            pc_sets.append(frozenset((root + iv) % 12 for iv in intervals))
    return names, np.stack(vecs), np.array(roots), np.array(penalties), pc_sets


_T_NAMES, _T_MAT, _T_ROOTS, _T_PEN, _T_PCS = _build_chord_bank()


def _diatonic_bonus(key: dict | None) -> np.ndarray:
    """Small tie-breaker bonus for chords whose tones belong to the detected key."""
    if not key or key.get("tonic") not in PITCH_CLASSES:
        return np.zeros(len(_T_NAMES))
    t = PITCH_CLASSES.index(key["tonic"])
    steps = (0, 2, 4, 5, 7, 9, 11) if key.get("mode") == "major" else (0, 2, 3, 5, 7, 8, 10)
    scale_pcs = frozenset((t + s) % 12 for s in steps)
    return np.array([0.04 if pcs.issubset(scale_pcs) else 0.0 for pcs in _T_PCS])


def _energy_weighted_pitch_classes(chroma: np.ndarray) -> np.ndarray:
    """Summarize chroma into a 12-bin pitch-class distribution weighted by frame energy above noise floor."""
    frame_e = chroma.sum(axis=0)
    peak_e = float(np.max(frame_e)) if frame_e.size else 0.0
    if peak_e <= 0:
        return np.zeros(12)
    floor = max(float(np.percentile(frame_e, 25)), peak_e * 0.05, 1e-6)
    active = frame_e >= floor
    if not np.any(active):
        active = frame_e > 0
    c_norm = chroma[:, active] / np.maximum(frame_e[active], 1e-8)
    w = (c_norm * frame_e[active]).sum(axis=1)
    total = float(w.sum())
    return (w / total) if total > 0 else np.zeros(12)


def _estimate_chords(
    chroma: np.ndarray,
    bass_chroma: np.ndarray,
    beat_frames: np.ndarray,
    duration_s: float,
    sr: int = 22050,
    hop_length: int = 512,
    key: dict | None = None,
) -> dict:
    """Detect a beat-synchronous chord progression via exact Viterbi DP without cross-beat smearing."""
    import librosa

    n_frames = chroma.shape[1]
    if n_frames < 4:
        return {"timeline": [], "top_chords": [], "progression": "", "roman_progression": ""}

    if len(beat_frames) >= 2:
        boundaries = librosa.util.fix_frames(np.clip(beat_frames, 0, n_frames), x_min=0, x_max=n_frames)
        sync = librosa.util.sync(chroma, boundaries, aggregate=np.median)
        sync_bass = librosa.util.sync(bass_chroma, boundaries, aggregate=np.median)
        times = librosa.frames_to_time(boundaries, sr=sr, hop_length=hop_length)
    else:
        n_seg = min(16, max(4, n_frames // 22))
        boundaries = np.linspace(0, n_frames, n_seg + 1, dtype=int)
        sync = librosa.util.sync(chroma, boundaries, aggregate=np.median)
        sync_bass = librosa.util.sync(bass_chroma, boundaries, aggregate=np.median)
        times = boundaries * (hop_length / sr)

    n_seg = sync.shape[1]
    if n_seg == 0:
        return {"timeline": [], "top_chords": [], "progression": "", "roman_progression": ""}

    norms = np.linalg.norm(sync, axis=0)
    nz = norms[norms > 1e-6]
    energy_floor = max(float(np.median(nz)) * 0.08, 1e-6) if nz.size else 1e-6
    active = norms >= energy_floor

    sync_n = sync / np.maximum(norms[None, :], 1e-8)
    bass_norms = np.linalg.norm(sync_bass, axis=0)
    bass_n = sync_bass / np.maximum(bass_norms[None, :], 1e-8)
    # Gate bass influence by how much low-register energy is actually present relative to total chroma.
    bass_gate = np.minimum(1.0, (bass_norms / np.maximum(norms, 1e-8)) * 2.0)[None, :]

    raw_cos = _T_MAT @ sync_n
    scores = raw_cos + 0.15 * (bass_n[_T_ROOTS, :] * bass_gate) + _diatonic_bonus(key)[:, None] - _T_PEN[:, None]

    n_chords = len(_T_NAMES)
    switch_pen = 0.14
    dp = scores[:, 0].copy()
    back = np.zeros((n_seg, n_chords), dtype=int)
    states_idx = np.arange(n_chords)
    for t in range(1, n_seg):
        best_prev_idx = int(dp.argmax())
        switch_val = float(dp[best_prev_idx]) - switch_pen
        use_stay = dp >= switch_val
        dp = np.where(use_stay, dp, switch_val) + scores[:, t]
        back[t] = np.where(use_stay, states_idx, best_prev_idx)

    states = np.zeros(n_seg, dtype=int)
    states[-1] = int(dp.argmax())
    for t in range(n_seg - 1, 0, -1):
        states[t - 1] = back[t, states[t]]

    timeline = []
    for i in range(n_seg):
        st = int(states[i])
        conf = float(raw_cos[st, i])
        label = _T_NAMES[st] if (active[i] and conf >= 0.50) else "N.C."
        t_start = float(times[i])
        t_end = float(times[i + 1]) if i + 1 < len(times) else duration_s
        if timeline and timeline[-1]["chord"] == label:
            timeline[-1]["end_s"] = round(t_end, 2)
            timeline[-1]["confidence"] = round(max(timeline[-1]["confidence"], conf), 3)
        else:
            timeline.append({
                "chord": label,
                "start_s": round(t_start, 2),
                "end_s": round(t_end, 2),
                "confidence": round(conf, 3),
            })

    cleaned = []
    for c in timeline:
        if c["chord"] == "N.C.":
            continue
        if (c["end_s"] - c["start_s"]) < 0.35 and len(timeline) > 3:
            continue
        if cleaned and cleaned[-1]["chord"] == c["chord"]:
            cleaned[-1]["end_s"] = c["end_s"]
            cleaned[-1]["confidence"] = max(cleaned[-1]["confidence"], c["confidence"])
        else:
            cleaned.append(c)

    counts = {}
    for c in cleaned:
        dur = max(0.1, c["end_s"] - c["start_s"])
        counts[c["chord"]] = counts.get(c["chord"], 0.0) + dur
    total_dur = max(sum(counts.values()), 1e-6)
    top = [
        {"chord": k, "share": round(v / total_dur, 3)}
        for k, v in sorted(counts.items(), key=lambda x: x[1], reverse=True)[:6]
    ]
    seq = [c["chord"] for c in cleaned[:16]]
    return {"timeline": cleaned[:120], "top_chords": top, "progression": " -> ".join(seq)}


def _parse_chord_label(chord: str) -> tuple[str, str]:
    for suffix in ("maj7", "m7", "7", "m"):
        if chord.endswith(suffix):
            return chord[: -len(suffix)], suffix
    return chord, ""


def _roman_numeral(chord: str, tonic: str, mode: str) -> str:
    root, quality = _parse_chord_label(chord)
    if root not in PITCH_CLASSES or tonic not in PITCH_CLASSES:
        return chord
    semi = (PITCH_CLASSES.index(root) - PITCH_CLASSES.index(tonic)) % 12
    deg = {0: "I", 1: "bII", 2: "II", 3: "bIII", 4: "III", 5: "IV",
           6: "bV", 7: "V", 8: "bVI", 9: "VI", 10: "bVII", 11: "VII"}[semi]
    if quality in ("m", "m7"):
        deg = deg.lower()
        suffix = "7" if quality == "m7" else ""
    else:
        suffix = quality
    return f"{deg}{suffix}"


def _clean_song_notes(notes: list, percussive_ratio: float) -> list:
    """Suppress weak percussive bleed and octave/12th overtone ghosts in full-song note output."""
    if not notes:
        return []
    kept = []
    # Index notes by start time for fast ghost lookup
    for n in notes:
        p, conf, st = n["pitch_midi"], n.get("confidence", 0.0), n["start_s"]
        is_ghost = False
        if conf < 0.50:
            for other in notes:
                if other is n:
                    continue
                if abs(other["start_s"] - st) <= 0.06 and (p - other["pitch_midi"]) in (12, 19):
                    if other.get("confidence", 0.0) >= max(conf / 0.7, 0.50):
                        is_ghost = True
                        break
        if not is_ghost:
            kept.append(n)

    if percussive_ratio > 0.15 and len(kept) > 20:
        strong = [n for n in kept if n.get("confidence", 0.0) >= 0.30]
        if len(strong) >= max(8, len(kept) // 4):
            kept = strong

    for i, n in enumerate(kept):
        n["id"] = i
    return kept


def analyse_song_audio(wav_path: str, transcribe_fn=None, instrument: str = "guitar",
                       tuning_id: str = "standard", title: str = "song") -> dict:
    """Compute accurate song key, scale, tempo, chords, production analytics, and optional note transcription."""
    import librosa
    import soundfile as sf

    y, sr = librosa.load(wav_path, sr=22050, mono=True)
    duration_s = float(len(y) / sr) if sr else 0.0
    if duration_s < 0.5:
        raise ValueError("Audio clip is too short to analyse.")

    # Single-STFT HPSS avoids redundant transforms on long songs
    D = librosa.stft(y)
    D_harm, D_perc = librosa.decompose.hpss(D)
    y_harm = librosa.istft(D_harm, length=len(y))
    harm_e = float(np.sum(np.abs(D_harm) ** 2))
    perc_e = float(np.sum(np.abs(D_perc) ** 2))
    tot_e = max(harm_e + perc_e, 1e-12)
    harmonic_ratio = round(harm_e / tot_e, 3)

    # 1. Tuning-corrected, energy-weighted harmonic CQT chroma
    tuning = float(librosa.estimate_tuning(y=y_harm, sr=sr))
    chroma_cqt = librosa.feature.chroma_cqt(
        y=y_harm,
        sr=sr,
        hop_length=512,
        fmin=librosa.note_to_hz("C2"),
        n_octaves=5,
        bins_per_octave=36,
        tuning=tuning,
        norm=None,
    )
    bass_chroma = librosa.feature.chroma_cqt(
        y=y_harm,
        sr=sr,
        hop_length=512,
        fmin=librosa.note_to_hz("C2"),
        n_octaves=2,
        bins_per_octave=36,
        tuning=tuning,
        norm=None,
    )
    w_audio = _energy_weighted_pitch_classes(chroma_cqt)
    chroma_vis = theory.chroma_from_audio(y_harm, sr, tuning=tuning)

    # 2. Polyphonic note transcription (on harmonic stem when drums are significant)
    raw_notes = []
    if transcribe_fn:
        if (1.0 - harmonic_ratio) > 0.12:
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tmp:
                harm_wav = tmp.name
            try:
                sf.write(harm_wav, y_harm, sr)
                raw_notes = transcribe_fn(harm_wav)
            finally:
                if os.path.exists(harm_wav):
                    os.unlink(harm_wav)
        else:
            raw_notes = transcribe_fn(wav_path)
    notes = _clean_song_notes(raw_notes, 1.0 - harmonic_ratio)

    # 3. Fuse audio chroma + note fundamental pitches (reduces overtone bias on guitar solos/riffs)
    w = w_audio
    if len(notes) >= 6:
        w_notes = theory.pitch_class_weights(notes)
        if w_notes.sum() > 0:
            note_blend = 0.35 if harmonic_ratio > 0.75 else 0.20
            w = (1.0 - note_blend) * w_audio + note_blend * w_notes
            w_sum = float(w.sum())
            if w_sum > 0:
                w = w / w_sum

    key = theory.estimate_key(w, profile="temperley")
    scale = theory.identify_scale(w, key)
    pitch_classes = theory.pitch_class_table(w, scale)

    # 4. Tempo & Beat tracking
    onset_env = librosa.onset.onset_strength(y=y, sr=sr, hop_length=512)
    tempo_raw, beat_frames = librosa.beat.beat_track(
        onset_envelope=onset_env, sr=sr, hop_length=512, start_bpm=112.0
    )
    bpm = float(np.atleast_1d(tempo_raw)[0]) if np.size(tempo_raw) else 100.0
    beat_times = librosa.frames_to_time(beat_frames, sr=sr, hop_length=512)
    if len(beat_times) >= 3:
        ibis = np.diff(beat_times)
        med = float(np.median(ibis))
        cv = float(np.std(ibis) / med) if med > 0 else 1.0
        tempo_stability = round(max(0.0, min(1.0, 1.0 - cv)), 3)
    else:
        tempo_stability = 0.0

    # 5. Chord progression timeline
    chords = _estimate_chords(chroma_cqt, bass_chroma, beat_frames, duration_s, sr=sr, hop_length=512, key=key)
    if key and chords["timeline"]:
        chords["roman_progression"] = " - ".join(
            _roman_numeral(c["chord"], key["tonic"], key["mode"]) for c in chords["timeline"][:12]
        )
    else:
        chords["roman_progression"] = ""

    # 6. Production & Energy Analytics
    rms = librosa.feature.rms(y=y, frame_length=2048, hop_length=512)[0]
    rms_db = librosa.amplitude_to_db(np.maximum(rms, 1e-6), ref=np.max)
    dynamic_range_db = round(float(np.percentile(rms_db, 95) - np.percentile(rms_db, 10)), 1)

    centroid = librosa.feature.spectral_centroid(y=y, sr=sr)[0]
    brightness_hz = round(float(np.mean(centroid)))

    n_buckets = min(24, max(6, len(rms)))
    chunks = np.array_split(rms, n_buckets)
    peak_rms = max(float(np.max(rms)), 1e-6)
    energy_curve = [
        {"t_s": round((i + 0.5) * (duration_s / n_buckets), 1), "energy": round(float(np.mean(c) / peak_rms), 3)}
        for i, c in enumerate(chunks) if len(c)
    ]

    note_density = round(len(notes) / max(duration_s, 1.0), 2)
    if notes:
        pitches = [n["pitch_midi"] for n in notes]
        pitch_range = f"{midi_name(min(pitches))} to {midi_name(max(pitches))}"
    else:
        pitch_range = None

    tab = None
    tuning_info = None
    warnings = []
    resolved = get_tuning(instrument, tuning_id)
    if resolved and notes:
        tid, open_midi, max_fret = resolved
        unplaced = assign_positions(notes, open_midi, max_fret)
        if unplaced:
            warnings.append(f"{unplaced} note(s) fell outside the {instrument} range and were omitted from the tab.")
        tuning_info = {"id": tid, "names": [midi_name(m) for m in open_midi], "midi": open_midi}
        tab = build_tab(notes, instrument, tuning_info, round(bpm), notes[0]["start_s"], title)

    return {
        "kind": "song",
        "instrument": instrument,
        "duration_s": round(duration_s, 2),
        "notes": notes,
        "warnings": warnings,
        "tab": tab,
        "tuning": tuning_info,
        "tempo": {"bpm": round(bpm, 1), "fit_bpm": round(bpm), "stability": tempo_stability, "beats": len(beat_times)},
        "key": key,
        "scale": scale,
        "pitch_classes": pitch_classes,
        "chroma": chroma_vis,
        "chords": chords,
        "analytics": {
            "harmonic_ratio": harmonic_ratio,
            "percussive_ratio": round(1.0 - harmonic_ratio, 3),
            "brightness_hz": brightness_hz,
            "dynamic_range_db": dynamic_range_db,
            "note_density": note_density,
            "pitch_range": pitch_range,
            "energy_curve": energy_curve,
        },
    }
