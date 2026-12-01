import pytest


def test_missing_checkpoint_gives_clear_error(monkeypatch):
    pytest.importorskip("torch")
    from backend import crnn_infer
    monkeypatch.setattr(crnn_infer, "CKPT", "/nonexistent/model.pt")
    monkeypatch.setattr(crnn_infer, "_MODEL", None)
    with pytest.raises(RuntimeError, match="not found"):
        crnn_infer.transcribe("x.wav")
