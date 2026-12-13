"""Your trained CRNN as the transcriber for the app."""

import os
from pathlib import Path

_MODEL = None
CKPT = os.getenv(
    "CRNN_CKPT",
    os.getenv("VERSIC_CRNN_CKPT", str(Path.home() / "versic3" / "models" / "crnn_best.pt")),
)
HF_REPO_ID = os.getenv("CRNN_REPO_ID", "").strip()
HF_FILENAME = os.getenv("CRNN_FILENAME", "crnn_best.pt").strip()


def _checkpoint_path() -> str:
    if Path(CKPT).is_file():
        return CKPT
    if HF_REPO_ID:
        from huggingface_hub import hf_hub_download
        from huggingface_hub.utils import HfHubHTTPError

        try:
            return hf_hub_download(
                repo_id=HF_REPO_ID,
                filename=HF_FILENAME,
                repo_type="model",
                token=os.getenv("HF_TOKEN") or None,
            )
        except HfHubHTTPError as error:
            raise RuntimeError(
                f"Could not download {HF_FILENAME} from Hugging Face model repo "
                f"{HF_REPO_ID}: {error}"
            ) from error
    raise RuntimeError(
        f"The CRNN checkpoint was not found at {CKPT}, and CRNN_REPO_ID is not configured. "
        "Set CRNN_CKPT to a local checkpoint path or CRNN_REPO_ID to a Hugging Face model repo."
    )


def _load():
    global _MODEL
    if _MODEL is None:
        import torch
        from crnn.model import load_model
        dev = "cuda" if torch.cuda.is_available() else "cpu"
        _MODEL = (load_model(_checkpoint_path(), dev), dev)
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
