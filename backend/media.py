"""Extract audio from uploaded videos/audio or download audio from video URLs."""

import os
import re
import shutil
import subprocess
from pathlib import Path
from urllib.parse import urlparse


MAX_ANALYSE_S = 360  # cap full-song analysis at 6 minutes for responsive runtime


def ffmpeg_exe() -> str:
    """Return a working ffmpeg binary path (system PATH or bundled imageio-ffmpeg)."""
    sys_ff = shutil.which("ffmpeg")
    if sys_ff:
        return sys_ff
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def _ensure_ffmpeg_on_path():
    exe = Path(ffmpeg_exe())
    ff_dir = str(exe.parent)
    if ff_dir not in os.environ.get("PATH", "").split(os.pathsep):
        os.environ["PATH"] = ff_dir + os.pathsep + os.environ.get("PATH", "")
    return str(exe)


def probe_duration_s(path: str) -> float | None:
    """Return media duration in seconds using soundfile or ffmpeg stderr fallback."""
    try:
        import soundfile as sf
        info = sf.info(path)
        if info.frames > 0 and info.samplerate > 0:
            return float(info.frames / info.samplerate)
    except Exception:
        pass
    exe = _ensure_ffmpeg_on_path()
    proc = subprocess.run([exe, "-i", path], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", proc.stderr)
    if not m:
        return None
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))


def extract_wav(src_path: str, dst_wav: str, sr: int = 22050, start_s: float = 0.0, max_s: float | None = MAX_ANALYSE_S) -> str:
    """Convert any video or audio file to mono PCM WAV via ffmpeg."""
    exe = _ensure_ffmpeg_on_path()
    cmd = [exe, "-y", "-hide_banner", "-loglevel", "error"]
    if start_s > 0:
        cmd += ["-ss", f"{start_s:.2f}"]
    cmd += ["-i", src_path]
    if max_s is not None:
        cmd += ["-t", f"{max_s:.2f}"]
    cmd += ["-vn", "-ac", "1", "-ar", str(sr), "-f", "wav", dst_wav]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0 or not Path(dst_wav).exists() or Path(dst_wav).stat().st_size < 100:
        err = proc.stderr.strip() or "ffmpeg could not extract an audio track"
        raise RuntimeError(err)
    return dst_wav


def validate_media_url(url: str) -> str:
    """Basic validation for user-supplied video/audio URLs."""
    url = (url or "").strip()
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        raise ValueError("Please enter a valid http:// or https:// video URL.")
    return url


def download_url_audio(url: str, out_dir: str) -> tuple[str, dict]:
    """Download best audio track from a video URL via yt-dlp. Returns (audio_path, metadata)."""
    import yt_dlp

    url = validate_media_url(url)
    exe = _ensure_ffmpeg_on_path()
    out_tmpl = str(Path(out_dir) / "dl_%(id)s.%(ext)s")
    opts = {
        "format": "bestaudio/best",
        "outtmpl": out_tmpl,
        "noplaylist": True,
        "quiet": True,
        "no_warnings": True,
        "ffmpeg_location": str(Path(exe).parent),
        "postprocessors": [{"key": "FFmpegExtractAudio", "preferredcodec": "wav"}],
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        if not info:
            raise RuntimeError("Could not read metadata from that URL.")
        vid = info.get("id", "audio")
        wav = Path(out_dir) / f"dl_{vid}.wav"
        if not wav.exists():
            cands = sorted(Path(out_dir).glob(f"dl_{vid}.*"))
            if not cands:
                raise RuntimeError("yt-dlp did not produce an audio file.")
            wav = cands[0]
        meta = {
            "title": info.get("track") or info.get("title"),
            "artist": info.get("artist") or info.get("creator") or info.get("uploader"),
            "raw_title": info.get("title"),
            "uploader": info.get("uploader"),
            "duration_s": info.get("duration"),
            "webpage_url": info.get("webpage_url") or url,
            "thumbnail": info.get("thumbnail"),
        }
        return str(wav), meta
