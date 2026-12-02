import importlib
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf
from fastapi.testclient import TestClient

from backend.checks import UploadError, check_media_upload
from backend.media import ffmpeg_exe
from backend.rag import BM25, answer, load_chunks
from backend.song_analytics import _clean_song_notes, _roman_numeral, analyse_song_audio
from backend.song_info import _parse_shazam, _pick_shazam_candidate, clean_title_guess


def _make_chord_wav(path: Path, sr: int = 22050):
    """Synthesize a clean A minor -> F major -> C major -> G major progression at 120 BPM."""
    chords = [
        [220.00, 261.63, 329.63],  # Am
        [174.61, 220.00, 261.63],  # F
        [261.63, 329.63, 392.00],  # C
        [196.00, 246.94, 293.66],  # G
    ]
    dur = 1.0
    t = np.linspace(0, dur, int(sr * dur), endpoint=False)
    segs = []
    for freqs in chords:
        env = np.minimum(1.0, t / 0.03) * np.exp(-1.5 * t)
        sig = sum(0.25 * np.sin(2 * np.pi * f * t) for f in freqs) * env
        segs.append(sig)
    sf.write(str(path), np.concatenate(segs), sr)


def test_media_upload_accepts_mp4_and_rejects_bad():
    mp4 = b"\x00\x00\x00\x18ftypisom" + b"\x00" * 2000
    assert check_media_upload("video.mp4", mp4, 10_000_000) == "mp4"
    try:
        check_media_upload("notes.txt", mp4, 10_000_000)
        assert False, "expected UploadError"
    except UploadError as e:
        assert e.status == 400


def test_clean_title_guess_and_shazam_parse():
    artist, title = clean_title_guess("Nirvana - Come As You Are (Official Video) #guitarcover.mp4")
    assert artist == "Nirvana" and title == "Come As You Are"

    assert clean_title_guess("Tears For Fears - Everybody Wants To Rule The World (Official Music Video) 4.mp3") == (
        "Tears For Fears",
        "Everybody Wants To Rule The World",
    )
    assert clean_title_guess("Come As You Are Guitar + Tabs #guitarsheetmusic.mp3") == (None, "Come As You Are")
    assert clean_title_guess("Bohemian Rhapsody - Isolated Guitar Solo.mp3") == (None, "Bohemian Rhapsody")

    parsed = _parse_shazam({
        "track": {
            "title": "Come As You Are",
            "subtitle": "Nirvana",
            "genres": {"primary": "Grunge"},
            "sections": [{"type": "SONG", "metadata": [{"title": "Album", "text": "Nevermind"}]}],
        }
    })
    assert parsed["title"] == "Come As You Are" and parsed["artist"] == "Nirvana" and parsed["album"] == "Nevermind"

    bad = {"title": "Skit", "artist": "BBJ"}
    good = {"title": "Everybody Wants To Rule The World", "artist": "Tears For Fears"}
    assert _pick_shazam_candidate([bad], "Tears For Fears", "Everybody Wants To Rule The World") is None
    assert _pick_shazam_candidate([bad, good], "Tears For Fears", "Everybody Wants To Rule The World") == good
    assert _pick_shazam_candidate([bad, bad], "Tears For Fears", "Everybody Wants To Rule The World") == bad


def test_analyse_song_audio_metrics(tmp_path):
    wav = tmp_path / "prog.wav"
    _make_chord_wav(wav)
    res = analyse_song_audio(str(wav), transcribe_fn=None, instrument="guitar", tuning_id="standard", title="Test")
    assert res["kind"] == "song"
    assert res["key"] is not None
    assert res["scale"] is not None
    assert res["tempo"]["bpm"] > 0
    assert [c["chord"] for c in res["chords"]["timeline"]] == ["Am", "F", "C", "G"]
    assert res["chords"]["roman_progression"] == "vi - IV - I - V"
    assert len(res["analytics"]["energy_curve"]) >= 6
    assert 0.0 <= res["analytics"]["harmonic_ratio"] <= 1.0


def test_detuned_key_and_song_note_cleanup(tmp_path):
    # Synthesize F#m -> D -> A -> E detuned +35 cents (between F# and G)
    sr = 22050
    shift = 2 ** (0.35 / 12)
    chords = [
        [185.00, 220.00, 277.18],  # F#m
        [146.83, 185.00, 220.00],  # D
        [220.00, 277.18, 329.63],  # A
        [164.81, 207.65, 246.94],  # E
    ]
    t = np.linspace(0, 1.0, sr, endpoint=False)
    segs = [sum(0.25 * np.sin(2 * np.pi * (f * shift) * t) for f in freqs) for freqs in chords]
    wav = tmp_path / "detuned.wav"
    sf.write(str(wav), np.concatenate(segs), sr)
    res = analyse_song_audio(str(wav), transcribe_fn=None)
    assert res["key"]["tonic"] in ("F#", "A")
    assert [c["chord"] for c in res["chords"]["timeline"]] == ["F#m", "D", "A", "E"]
    assert [_roman_numeral(c, "A", "minor") for c in ("Am", "Am7", "G7", "Cmaj7")] == ["i", "i7", "bVII7", "bIIImaj7"]

    raw_notes = [
        {"id": 0, "pitch_midi": 40, "start_s": 0.1, "end_s": 0.6, "confidence": 0.85, "name": "E2"},
        {"id": 1, "pitch_midi": 52, "start_s": 0.11, "end_s": 0.5, "confidence": 0.38, "name": "E3"},  # octave ghost
        {"id": 2, "pitch_midi": 59, "start_s": 0.12, "end_s": 0.5, "confidence": 0.40, "name": "B3"},  # 12th ghost
        {"id": 3, "pitch_midi": 55, "start_s": 0.8, "end_s": 1.3, "confidence": 0.78, "name": "G3"},
    ]
    cleaned = _clean_song_notes(raw_notes, percussive_ratio=0.05)
    assert [n["pitch_midi"] for n in cleaned] == [40, 55]


def test_rag_uses_song_context():
    idx = BM25(load_chunks())
    fake_analysis = {
        "song": {
            "title": "Come As You Are",
            "artist": "Nirvana",
            "genres": ["Grunge"],
            "education": {"song_summary": "Come As You Are is a 1991 song by Nirvana from Nevermind."},
        },
        "key": {"tonic": "E", "mode": "minor", "score": 0.88, "ambiguous": False, "alternatives": []},
        "scale": {"name": "E minor pentatonic", "coverage": 0.92, "unused": []},
        "tempo": {"bpm": 120.0, "stability": 0.96},
        "chords": {"progression": "Em -> D -> Em", "roman_progression": "i - bVII - i", "top_chords": [{"chord": "Em", "share": 0.7}]},
        "analytics": {"harmonic_ratio": 0.75, "percussive_ratio": 0.25, "brightness_hz": 1800, "dynamic_range_db": 12.0, "note_density": 3.5},
        "notes": [1, 2, 3],
    }
    res = answer("Tell me about Come As You Are and Nevermind", fake_analysis, idx)
    assert "Nevermind" in res["answer"]
    assert "wikipedia" in res["sources"]
    assert any("Come As You Are" in e for e in res["evidence"])


def test_song_analyze_endpoint_with_mp4(tmp_path, monkeypatch):
    monkeypatch.setenv("VERSIC_DB", str(tmp_path / "app.db"))
    import backend.db as db
    import backend.main as main
    importlib.reload(db)
    importlib.reload(main)

    wav = tmp_path / "clip.wav"
    mp4 = tmp_path / "clip.mp4"
    _make_chord_wav(wav)
    subprocess.run([ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error", "-i", str(wav), "-c:a", "aac", str(mp4)], check=True)

    async def fake_id(audio_path, filename=None, url_meta=None):
        return {
            "title": "Test Song",
            "artist": "Test Artist",
            "album": "Test Album",
            "genres": ["Rock"],
            "identified_by": "shazam",
            "education": {"song_summary": "Test Song is a demo track.", "artist_summary": None, "wiki_url": None, "tags": []},
        }

    monkeypatch.setattr(main, "identify_and_enrich", fake_id)
    monkeypatch.setattr(main, "get_transcriber", lambda prefer=None: (lambda p: [
        {"id": 0, "name": "A3", "pitch_midi": 57, "start_s": 0.1, "end_s": 0.8, "confidence": 0.9}
    ]))

    with TestClient(main.app) as client:
        r = client.post("/song/analyze", files={"file": ("clip.mp4", mp4.read_bytes(), "video/mp4")})
        assert r.status_code == 200, r.text
        data = r.json()
        assert data["song"]["title"] == "Test Song"
        assert data["key"] is not None
        assert data["tab"] is not None
        aid = data["analysis_id"]

        r2 = client.get("/analyses")
        assert r2.status_code == 200 and any(it["analysis_id"] == aid for it in r2.json()["items"])

        r3 = client.post("/ask", data={"question": "Tell me about Test Song", "analysis_id": aid})
        assert r3.status_code == 200 and "Test Song" in r3.json()["answer"]
