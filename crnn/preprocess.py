"""Turn the Guitar-TECHS folders into training arrays.

    python -m crnn.preprocess --data ~/versic3/datasets --out ~/versic3/features
Optional: --only singlenotes     (just one category, for a quick test)
Writes one .npz per (player, category, audio source, take).
"""

import argparse
import time
from pathlib import Path

import numpy as np

from .labels import FPS, estimate_lag, kept_notes, notes_to_grids, shift_grid


def find_pairs(root: Path, only=None):
    pairs = []
    for audio_dir in sorted(root.rglob("audio")):
        if "__MACOSX" in audio_dir.parts or not audio_dir.is_dir():
            continue
        base = audio_dir.parent                      # e.g. P1_singlenotes/P1_singlenotes
        if "_" not in base.name:
            continue
        player, category = base.name.split("_", 1)
        if only and category != only:
            continue
        for src_dir in sorted(p for p in audio_dir.iterdir() if p.is_dir()):
            for wav in sorted(src_dir.glob("*.wav")):
                if wav.name.startswith("._"):
                    continue
                key = wav.stem.split("_", 1)[1] if "_" in wav.stem else wav.stem
                mid = base / "midi" / f"midi_{key}.mid"
                if not mid.exists():
                    cands = sorted((base / "midi").glob(f"*{key}*.mid"))
                    if not cands:
                        print(f"  no MIDI for {wav}, skipped")
                        continue
                    mid = cands[0]
                pairs.append({"player": player, "category": category, "source": src_dir.name,
                              "key": key, "wav": wav, "mid": mid})
    return pairs


def process(pair, out_dir: Path):
    import pretty_midi
    from .features import audio_to_features
    import librosa

    t0 = time.time()
    X, db = audio_to_features(str(pair["wav"]))
    T = X.shape[1]
    pm = pretty_midi.PrettyMIDI(str(pair["mid"]))
    raw = [(n.start, n.end, n.pitch) for ins in pm.instruments for n in ins.notes]
    min_dur = 0.5 if pair["category"] == "singlenotes" else 0.08   # drops short crosstalk notes
    notes = kept_notes(raw, min_dur)
    frame, onset = notes_to_grids(notes, T, FPS, min_dur)

    env = librosa.onset.onset_strength(S=db, sr=22050, hop_length=512)
    lag = estimate_lag(env, onset, max_lag=8)
    frame, onset = shift_grid(frame, lag), shift_grid(onset, lag)
    ref = np.array([(s + lag / FPS, e + lag / FPS, p) for s, e, p in notes], dtype=np.float32).reshape(-1, 3)

    name = f"{pair['player']}_{pair['category']}_{pair['source']}_{pair['key']}.npz"
    np.savez_compressed(out_dir / name, X=X.astype(np.float16), frame=frame, onset=onset, ref=ref, lag=lag)
    print(f"  {name}: {T / FPS / 60:.1f} min, {len(notes)}/{len(raw)} notes kept, "
          f"label shift {lag} frames ({lag / FPS * 1000:+.0f} ms), {time.time() - t0:.0f}s")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="~/versic3/datasets")
    ap.add_argument("--out", default="~/versic3/features")
    ap.add_argument("--only", default=None, help="e.g. singlenotes")
    a = ap.parse_args()
    root, out = Path(a.data).expanduser(), Path(a.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    pairs = find_pairs(root, a.only)
    print(f"{len(pairs)} audio/MIDI pairs found")
    for p in pairs:
        process(p, out)
    print("done")


if __name__ == "__main__":
    main()
