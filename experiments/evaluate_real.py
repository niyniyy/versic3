r"""Score the whole versic3 pipeline on your own recordings.

Folder layout (run from the project root):
    eval\manifest.csv     clip,instrument,tuning,key,scale
                          riff1.wav,guitar,standard,A minor,A minor pentatonic
                          (tuning, key and scale are optional; leave blank to skip that check)
    eval\clips\riff1.wav  the recordings
    eval\refs\riff1.csv   onset_s,pitch[,string,fret]   the notes you checked by ear

Run:  python -m experiments.evaluate_real
Prints a table and saves eval\baseline.csv.
"""

import argparse
import csv
import time
from pathlib import Path

from backend.pipeline import run
from experiments.metrics import load_ref_csv, score_clip

HEADER = ["clip", "ref", "pred", "correct", "precision", "recall", "f1", "pitch_acc",
          "onset_err_ms", "tab_right", "tab_judged", "key_ok", "scale_ok", "seconds"]


def evaluate(root: Path, transcribe_fn) -> list:
    with open(root / "manifest.csv", newline="") as f:
        manifest = list(csv.DictReader(f))
    rows = []
    for m in manifest:
        clip = root / "clips" / m["clip"]
        ref_file = root / "refs" / (Path(m["clip"]).stem + ".csv")
        if not clip.exists() or not ref_file.exists():
            print(f"skip {m['clip']}: missing clip or refs file")
            continue
        ref = load_ref_csv(ref_file)
        t0 = time.time()
        result = run(str(clip), transcribe_fn, m.get("instrument") or "guitar",
                     (m.get("tuning") or "standard"), title=m["clip"])
        seconds = time.time() - t0
        s = score_clip(ref, result["notes"])

        def check(expected, got):
            if not (expected or "").strip():
                return ""
            return "yes" if got and got.lower() == expected.strip().lower() else "no"

        key = result["key"]
        key_name = f"{key['tonic']} {key['mode']}" if key else None
        scale_name = result["scale"]["name"] if result["scale"] else None
        rows.append([m["clip"], s["n_ref"], s["n_pred"], s["tp"],
                     round(s["precision"], 2), round(s["recall"], 2), round(s["f1"], 2),
                     round(s["pitch_acc"], 2),
                     "" if s["onset_err_ms"] is None else round(s["onset_err_ms"], 1),
                     s["tab_right"], s["tab_judged"],
                     check(m.get("key"), key_name), check(m.get("scale"), scale_name),
                     round(seconds, 1)])
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default="eval")
    args = ap.parse_args()
    root = Path(args.dir)
    from backend.transcribe import transcribe   # loads Basic Pitch

    rows = evaluate(root, transcribe)
    if not rows:
        raise SystemExit("Nothing was scored. Check eval\\manifest.csv and the file names.")
    out_path = root / "baseline.csv"
    with open(out_path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(HEADER)
        w.writerows(rows)

    print(f"{'clip':<20}{'ref':>5}{'pred':>6}{'P':>6}{'R':>6}{'pitch':>7}{'onset ms':>10}{'tab':>7}{'key':>5}{'scale':>7}{'sec':>6}")
    for r in rows:
        tab = f"{r[9]}/{r[10]}" if r[10] else "-"
        print(f"{r[0]:<20}{r[1]:>5}{r[2]:>6}{r[4]:>6.2f}{r[5]:>6.2f}{r[7]:>7.2f}{str(r[8]):>10}{tab:>7}{r[11] or '-':>5}{r[12] or '-':>7}{r[13]:>6}")
    tp, npred, nref = sum(r[3] for r in rows), sum(r[2] for r in rows), sum(r[1] for r in rows)
    print(f"\nAll clips: precision {tp / npred if npred else 0:.2f}, recall {tp / nref if nref else 0:.2f}, "
          f"mean time {sum(r[13] for r in rows) / len(rows):.1f} s")
    print(f"Saved {out_path}")


if __name__ == "__main__":
    main()
