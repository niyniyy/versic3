import importlib
import sys
import types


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


def test_remote_checkpoint_download_uses_private_hf_token(monkeypatch, tmp_path):
    import backend.crnn_infer as crnn_infer

    calls = {}
    cached_path = tmp_path / "cached.pt"

    def fake_download(**kwargs):
        calls.update(kwargs)
        return str(cached_path)

    hf_module = types.ModuleType("huggingface_hub")
    hf_module.__path__ = []
    hf_module.hf_hub_download = fake_download
    utils_module = types.ModuleType("huggingface_hub.utils")
    utils_module.HfHubHTTPError = type("HfHubHTTPError", (Exception,), {})
    monkeypatch.setattr(crnn_infer, "CKPT", str(tmp_path / "missing.pt"))
    monkeypatch.setattr(crnn_infer, "HF_REPO_ID", "student/versic3-crnn")
    monkeypatch.setattr(crnn_infer, "HF_FILENAME", "crnn_best.pt")
    monkeypatch.setenv("HF_TOKEN", "test-token")
    monkeypatch.setitem(sys.modules, "huggingface_hub", hf_module)
    monkeypatch.setitem(sys.modules, "huggingface_hub.utils", utils_module)

    assert crnn_infer._checkpoint_path() == str(cached_path)
    assert calls == {
        "repo_id": "student/versic3-crnn",
        "filename": "crnn_best.pt",
        "repo_type": "model",
        "token": "test-token",
    }


def test_transcriber_status_reports_remote_crnn(monkeypatch, tmp_path):
    from backend import crnn_infer, main

    monkeypatch.setenv("VERSIC_MODEL", "crnn")
    monkeypatch.setattr(crnn_infer, "CKPT", str(tmp_path / "not-present.pt"))
    monkeypatch.setattr(crnn_infer, "HF_REPO_ID", "student/versic3-crnn")
    monkeypatch.setattr(crnn_infer, "HF_FILENAME", "crnn_best.pt")

    status = main.transcriber_status()
    assert status == {
        "requested": "crnn",
        "active": "crnn",
        "fallback": False,
        "checkpoint": "student/versic3-crnn/crnn_best.pt",
    }
