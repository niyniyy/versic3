"""Score a trained model on players it has never seen, using the same note matching as for Basic Pitch.

    python -m crnn.evaluate --ckpt ~/versic3/models/crnn_best.pt --features ~/versic3/features --players P2
Writes crnn_results.csv next to the checkpoint.
"""

import argparse
import csv
from pathlib import Path

import numpy as np
import torch

from .labels import FPS, decode_notes, match_onsets
from .model import load_model


@torch.no_grad()
def predict_full(model, X, device):
    x = torch.from_numpy(X.astype(np.float32))[None, None].to(device)
    lf, lo = model(x)
    return torch.sigmoid(lf)[0].cpu().numpy(), torch.sigmoid(lo)[0].cpu().numpy()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--ckpt", default="~/versic3/models/crnn_best.pt")
    ap.add_argument("--features", default="~/versic3/features")
    ap.add_argument("--players", default="P2")
    ap.add_argument("--on-thr", type=float, default=0.5)
    ap.add_argument("--fr-thr", type=float, default=0.4)
    a = ap.parse_args()

    device = "cuda" if torch.cuda.is_available() else "cpu"
    ckpt = Path(a.ckpt).expanduser()
    model = load_model(str(ckpt), device)
    rows, tot = [], {"tp": 0, "pred": 0, "ref": 0}
    for f in sorted(Path(a.features).expanduser().glob("*.npz")):
        if f.name.split("_")[0] not in set(a.players.split(",")):
            continue
        d = np.load(f)
        pf, po = predict_full(model, d["X"], device)
        pred = decode_notes(pf, po, FPS, a.on_thr, a.fr_thr)
        ref = [tuple(map(float, r)) for r in d["ref"]]
        ref = [(s, e, int(p)) for s, e, p in ref]
        m = match_onsets(ref, pred)
        fp = (pf > 0.5); fy = d["frame"] > 0
        ftp = int((fp & fy).sum()); ffp = int((fp & ~fy).sum()); ffn = int((~fp & fy).sum())
        fpr, frc = ftp / max(ftp + ffp, 1), ftp / max(ftp + ffn, 1)
        ff1 = 2 * fpr * frc / max(fpr + frc, 1e-9)
        rows.append([f.name, len(ref), len(pred), m["tp"], round(m["precision"], 3), round(m["recall"], 3),
                     round(m["f1"], 3), "" if m["onset_err_ms"] is None else round(m["onset_err_ms"], 1), round(ff1, 3)])
        tot["tp"] += m["tp"]; tot["pred"] += len(pred); tot["ref"] += len(ref)
        print(f"{f.name}: ref {len(ref)} pred {len(pred)} correct {m['tp']}  P {m['precision']:.2f} R {m['recall']:.2f} "
              f"F1 {m['f1']:.2f}  frame F1 {ff1:.2f}")
    p = tot["tp"] / max(tot["pred"], 1); r = tot["tp"] / max(tot["ref"], 1)
    print(f"\nALL: note precision {p:.3f}, recall {r:.3f}, F1 {2 * p * r / max(p + r, 1e-9):.3f}")
    out = ckpt.parent / "crnn_results.csv"
    with open(out, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["file", "ref", "pred", "correct", "precision", "recall", "f1", "onset_err_ms", "frame_f1"])
        w.writerows(rows)
    print(f"saved {out}")


if __name__ == "__main__":
    main()
