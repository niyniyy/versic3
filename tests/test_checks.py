import pytest

from backend.checks import UploadError, check_upload

WAV = b"RIFF" + b"\x00" * 4 + b"WAVE" + b"\x00" * 2000


def status(name, data, limit=10_000_000):
    with pytest.raises(UploadError) as e:
        check_upload(name, data, limit)
    return e.value.status


def test_good_wav_passes():
    assert check_upload("a.wav", WAV, 10_000_000) == "wav"


def test_wrong_extension():
    assert status("a.txt", WAV) == 400


def test_empty_and_tiny():
    assert status("a.wav", b"") == 400
    assert status("a.wav", b"RIFF1234WAVE") == 400


def test_too_large():
    assert status("a.wav", WAV, limit=100) == 413


def test_name_says_wav_but_bytes_are_not_audio():
    assert status("a.wav", b"x" * 5000) == 400


def test_mp3_with_id3_tag():
    assert check_upload("a.mp3", b"ID3" + b"\x00" * 2000, 10_000_000) == "mp3"
