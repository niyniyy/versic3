"""Train the CRNN.

Quick smoke test (2 minutes, catches bugs):
    python -m crnn.train --features ~/versic3/features --train-players P1 --tiny
Real run:
    python -m crnn.train --features ~/versic3/features --train-players P1 --steps 4000 --out ~/versic3/models
Saves crnn_best.pt (best validation onset F1) and crnn_last.pt, plus train_log.csv.
"""

import argparse
import csv
import time
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

from .labels import N_BINS, N_PITCH, WIN
from .model import CRNN


def load_items(feat_dir: Path, players):
    items = []
    for f in sorted(feat_dir.glob("*.npz")):
        if f.name.split("_")[0] not in players:
            continue
        d = np.load(f)
        items.append({"name": f.name, "X": d["X"], "frame": d["frame"], "onset": d["onset"]})
    return items


def split_val(items, frac=0.1):
    """Last 10 percent of every file is validation (contiguous, so no window overlaps training)."""
    train, val = [], []
    for it in items:
        T = it["X"].shape[1]
        cut = int(T * (1 - frac))
        train.append({k: (v[..., :cut] if k != "name" else v) for k, v in it.items()})
        val.append({k: (v[..., cut:] if k != "name" else v) for k, v in it.items()})
    return train, val


def batch(items, bs, rng, device, augment=True):
    lens = np.array([it["X"].shape[1] for it in items], float)
    xs, yf, yo = [], [], []
    for _ in range(bs):
        it = items[rng.choice(len(items), p=lens / lens.sum())]
        T = it["X"].shape[1]
        a = rng.integers(0, max(T - WIN, 0) + 1)
        x, f, o = it["X"][:, a:a + WIN], it["frame"][:, a:a + WIN], it["onset"][:, a:a + WIN]
        if x.shape[1] < WIN:
            pad = WIN - x.shape[1]
            x, f, o = (np.pad(v, ((0, 0), (0, pad))) for v in (x, f, o))
        x = x.astype(np.float32)
        if augment:
            x = np.clip(x + rng.uniform(-0.08, 0.08) + rng.normal(0, 0.01, x.shape), 0, 1)
        xs.append(x); yf.append(f); yo.append(o)
    t = lambda a: torch.from_numpy(np.stack(a)).to(device)
    return t(xs).unsqueeze(1).float(), t(yf).float(), t(yo).float()


@torch.no_grad()
def validate(model, val_items, device):
    model.eval()
    tp = {"f": 0, "o": 0}; fp = {"f": 0, "o": 0}; fn = {"f": 0, "o": 0}
    for it in val_items:
        if it["X"].shape[1] < 20:
            continue
        x = torch.from_numpy(it["X"].astype(np.float32))[None, None].to(device)
        lf, lo = model(x)
        for key, logit, y in (("f", lf, it["frame"]), ("o", lo, it["onset"])):
            p = (torch.sigmoid(logit)[0].cpu().numpy() > 0.5)
            yb = y > 0
            tp[key] += int((p & yb).sum()); fp[key] += int((p & ~yb).sum()); fn[key] += int((~p & yb).sum())
    model.train()
    out = {}
    for k in ("f", "o"):
        pr = tp[k] / max(tp[k] + fp[k], 1); rc = tp[k] / max(tp[k] + fn[k], 1)
        out[k] = 2 * pr * rc / max(pr + rc, 1e-9)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--features", default="~/versic3/features")
    ap.add_argument("--out", default="~/versic3/models")
    ap.add_argument("--train-players", default="P1")
    ap.add_argument("--steps", type=int, default=4000)
    ap.add_argument("--bs", type=int, default=16)
    ap.add_argument("--lr", type=float, default=1e-3)
    ap.add_argument("--val-every", type=int, default=250)
    ap.add_argument("--tiny", action="store_true", help="smoke test: tiny model, 40 steps")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()

    torch.manual_seed(a.seed); rng = np.random.default_rng(a.seed)
    device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cpu":
        torch.set_num_threads(max(1, torch.get_num_threads()))
    feat, out = Path(a.features).expanduser(), Path(a.out).expanduser()
    out.mkdir(parents=True, exist_ok=True)

    items = load_items(feat, set(a.train_players.split(",")))
    if not items:
        raise SystemExit(f"No feature files for players {a.train_players} in {feat}. Run crnn.preprocess first.")
    train, val = split_val(items)
    print(f"device {device}; {len(train)} training files, {sum(i['X'].shape[1] for i in train) / 43.07 / 60:.1f} min of audio")

    steps, val_every = (40, 20) if a.tiny else (a.steps, a.val_every)
    model = CRNN(ch=8, hid=32) if a.tiny else CRNN()
    model.to(device).train()
    print(f"{sum(p.numel() for p in model.parameters()) / 1e6:.2f}M parameters")
    opt = torch.optim.AdamW(model.parameters(), lr=a.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=steps)
    pw_f, pw_o = torch.tensor(3.0, device=device), torch.tensor(10.0, device=device)

    log = open(out / "train_log.csv", "w", newline=""); w = csv.writer(log)
    w.writerow(["step", "loss", "val_frame_f1", "val_onset_f1", "seconds"])
    best, t0, run = -1.0, time.time(), 0.0
    for step in range(1, steps + 1):
        x, yf, yo = batch(train, a.bs, rng, device)
        lf, lo = model(x)
        loss = F.binary_cross_entropy_with_logits(lf, yf, pos_weight=pw_f) + \
               F.binary_cross_entropy_with_logits(lo, yo, pos_weight=pw_o)
        opt.zero_grad(); loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
        opt.step(); sched.step()
        run = 0.98 * run + 0.02 * loss.item() if step > 1 else loss.item()
        if step % 10 == 0:
            print(f"step {step}/{steps} loss {run:.3f} ({time.time() - t0:.0f}s)", flush=True)
        if step % val_every == 0 or step == steps:
            v = validate(model, val, device)
            print(f"  VALIDATION frame F1 {v['f']:.3f}  onset F1 {v['o']:.3f}", flush=True)
            w.writerow([step, round(run, 4), round(v["f"], 4), round(v["o"], 4), round(time.time() - t0)]); log.flush()
            ck = {"model": model.state_dict(), "cfg": model.cfg}
            torch.save(ck, out / "crnn_last.pt")
            if v["o"] > best:
                best = v["o"]; torch.save(ck, out / "crnn_best.pt")
    print(f"finished in {(time.time() - t0) / 60:.1f} min; best validation onset F1 {best:.3f}; saved to {out}")


if __name__ == "__main__":
    main()
