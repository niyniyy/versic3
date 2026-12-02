"""Upload checks that run before any audio code, with messages a musician can act on."""

from pathlib import Path

ALLOWED_EXT = (".wav", ".mp3", ".flac", ".ogg")
MEDIA_EXT = (".wav", ".mp3", ".flac", ".ogg", ".mp4", ".mov", ".webm", ".mkv", ".m4a", ".aac", ".avi")
MIN_BYTES = 1000  # anything smaller cannot hold audio worth analysing


class UploadError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(message)
        self.status = status
        self.message = message


def sniff(data: bytes):
    """Identify the container from its first bytes. Returns 'wav', 'mp3', 'flac', 'ogg' or None."""
    head = data[:12]
    if head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return "wav"
    if head[:4] == b"fLaC":
        return "flac"
    if head[:4] == b"OggS":
        return "ogg"
    if head[:3] == b"ID3" or (len(head) > 1 and head[0] == 0xFF and (head[1] & 0xE0) == 0xE0):
        return "mp3"
    return None


def sniff_media(data: bytes):
    """Identify audio or video container from header bytes."""
    kind = sniff(data)
    if kind:
        return kind
    head = data[:16]
    if len(head) >= 8 and head[4:8] == b"ftyp":
        return "mp4"
    if head[:4] == b"\x1a\x45\xdf\xa3":
        return "webm"
    if head[:4] == b"RIFF" and head[8:12] == b"AVI ":
        return "avi"
    if len(head) >= 2 and head[0] == 0xFF and (head[1] & 0xF0) == 0xF0:
        return "aac"
    return None


def check_upload(filename, data: bytes, max_bytes: int) -> str:
    """Returns the detected format, or raises UploadError(status, message)."""
    ext = Path(filename or "").suffix.lower()
    if ext not in ALLOWED_EXT:
        raise UploadError(400, "Unsupported file type. Please upload a WAV, MP3, FLAC or OGG recording.")
    if len(data) == 0:
        raise UploadError(400, "The uploaded file is empty.")
    if len(data) > max_bytes:
        raise UploadError(413, f"File too large. The limit is {max_bytes // (1024 * 1024)} MB.")
    if len(data) < MIN_BYTES:
        raise UploadError(400, "That file is too small to be a real recording.")
    kind = sniff(data)
    if kind is None:
        raise UploadError(400, "This does not look like an audio file, even though its name ends in "
                               f"{ext}. Please export it again as WAV or MP3.")
    return kind


def check_media_upload(filename, data: bytes, max_bytes: int) -> str:
    """Validate an uploaded audio or video file for the Song Analyser."""
    ext = Path(filename or "").suffix.lower()
    if ext not in MEDIA_EXT:
        raise UploadError(400, "Unsupported file type. Upload a video (MP4, MOV, MKV, WEBM) or audio (WAV, MP3, FLAC, OGG, M4A).")
    if len(data) == 0:
        raise UploadError(400, "The uploaded file is empty.")
    if len(data) > max_bytes:
        raise UploadError(413, f"File too large. The limit is {max_bytes // (1024 * 1024)} MB.")
    if len(data) < MIN_BYTES:
        raise UploadError(400, "That file is too small to be a real recording.")
    kind = sniff_media(data)
    return kind or ext.lstrip(".")


def mp3_help() -> str:
    return ("This MP3 could not be decoded on the server. Convert it to WAV and upload that instead.")
