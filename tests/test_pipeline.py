from backend.pipeline import run


def fake(path):
    pitches = [57, 60, 62, 64, 62, 60, 57, 52]
    return [{"start_s": i * 0.5, "end_s": i * 0.5 + 0.4, "pitch_midi": p, "confidence": 0.9, "id": i, "name": "x"}
            for i, p in enumerate(pitches)]


def test_full_run():
    r = run("x.wav", fake)
    assert r["key"]["tonic"] == "A" and r["scale"]["name"] == "A minor pentatonic"
    assert r["tab"]["n_events"] == 8 and r["tuning"]["names"][0] == "E2"
    assert r["tempo"]["bpm"] and r["warnings"] == []


def test_empty_audio():
    r = run("x.wav", lambda p: [])
    assert r["tab"] is None and r["key"] is None and r["warnings"]


def test_instrument_without_tab():
    r = run("x.wav", fake, instrument="keys")
    assert r["tab"] is None and r["key"] is not None


def test_bpm_override():
    assert run("x.wav", fake, bpm=90)["tab"]["bpm"] == 90
