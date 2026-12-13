"""Your trained CRNN as the transcriber for the app."""

import os
from pathlib import Path

_MODEL = None
CKPT = os.getenv(
    "CRNN_CKPT",
    os.getenv("VERSIC_CRNN_CKPT", str(Path.home() / "versic3" / "models" / "crnn_best.pt")),
)


def _load():
    global _MODEL
    if _MODEL is None:
        import torch
        from crnn.model import load_model
        if not Path(CKPT).exists():
            raise RuntimeError(f"The CRNN model file was not found at {CKPT}. Train it first, or run the server "
                               "with VERSIC_MODEL=basic_pitch.")
        dev = "cuda" if torch.cuda.is_available() else "cpu"
        _MODEL = (load_model(CKPT, dev), dev)
    return _MODEL


def transcribe(path: str) -> list:
    import numpy as np
    import torch
    from crnn.features import audio_to_features
    from crnn.labels import FPS, decode_notes
    from .transcribe import clean_events

    model, dev = _load()
    X, _ = audio_to_features(path)
    with torch.no_grad():
        lf, lo = model(torch.from_numpy(X)[None, None].to(dev))
        pf, po = torch.sigmoid(lf)[0].cpu().numpy(), torch.sigmoid(lo)[0].cpu().numpy()
    events = [(s, e, p, c, None) for s, e, p, c in decode_notes(pf, po, FPS)]
    return clean_events(events)
