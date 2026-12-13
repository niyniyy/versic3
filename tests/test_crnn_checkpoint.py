import importlib


def test_crnn_checkpoint_environment_override(monkeypatch, tmp_path):
    checkpoint = tmp_path / "crnn_best.pt"
    monkeypatch.setenv("CRNN_CKPT", str(checkpoint))
    monkeypatch.delenv("VERSIC_CRNN_CKPT", raising=False)

    import backend.crnn_infer as crnn_infer

    previous = crnn_infer.CKPT
    try:
        importlib.reload(crnn_infer)
        assert crnn_infer.CKPT == str(checkpoint)
    finally:
        crnn_infer.CKPT = previous


def test_transcriber_status_uses_crnn_when_checkpoint_exists(monkeypatch, tmp_path):
    from backend import crnn_infer, main

    checkpoint = tmp_path / "crnn_best.pt"
    monkeypatch.setenv("VERSIC_MODEL", "crnn")
    monkeypatch.setattr(crnn_infer, "CKPT", str(checkpoint))

    status = main.transcriber_status()
    assert status["active"] == "basic_pitch" and status["fallback"] is True

    checkpoint.write_bytes(b"checkpoint")
    status = main.transcriber_status()
    assert status["active"] == "crnn" and status["fallback"] is False
