"""Song identification (Shazam + metadata fallback) and free Wikipedia/MusicBrainz song context."""

import re
import tempfile
from pathlib import Path
from urllib.parse import quote

import httpx

from .media import extract_wav, probe_duration_s

_UA = {"User-Agent": "versic3-music-educator/0.2 (https://github.com/niyniyy/versic3)"}
_NOISE_RE = re.compile(
    r"(\[[^\]]*\]|\([^\)]*(official|music\s*video|video|audio|lyrics|tab|cover|tutorial|hd|4k|\d+)[^\)]*\)|#\S+)",
    re.IGNORECASE,
)
_NOISE_WORDS_RE = re.compile(
    r"\b(guitar|tabs?|tutorial|lesson|easy|sheet\s*music|cover|audio|video|isolated|solo|"
    r"backing\s*track|karaoke|instrumental|official|music\s*video|live)\b",
    re.IGNORECASE,
)
_STOPWORDS = {"the", "a", "an", "and", "or", "of", "in", "on", "to", "for", "with", "by", "feat", "ft"}


def clean_title_guess(raw: str | None) -> tuple[str | None, str | None]:
    """Best-effort (artist, title) split from a filename or YouTube title."""
    if not raw:
        return None, None
    stem = Path(raw).stem if "." in raw and "/" not in raw else raw
    cleaned = _NOISE_RE.sub(" ", stem)
    cleaned = _NOISE_WORDS_RE.sub(" ", cleaned)
    cleaned = cleaned.replace("+", " ")
    # Strip trailing duplicate-download counters like " 4" when preceded by whitespace
    cleaned = re.sub(r"\s+\d{1,2}$", "", cleaned.strip())
    cleaned = re.sub(r"\s+", " ", cleaned).strip(" -_|+")
    if not cleaned:
        return None, None
    if " - " in cleaned:
        artist, title = (part.strip(" -_|+") for part in cleaned.split(" - ", 1))
        if artist and title:
            return artist, title
        return None, title or artist or None
    cleaned = cleaned.strip(" -_|+")
    return None, cleaned or None


def _tokens(text: str | None) -> set[str]:
    if not text:
        return set()
    return {w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) >= 2 and w not in _STOPWORDS}


def _matches_hint(parsed: dict, hint_artist: str | None, hint_title: str | None) -> bool:
    p_toks = _tokens(parsed.get("title")) | _tokens(parsed.get("artist"))
    h_toks = _tokens(hint_title) | _tokens(hint_artist)
    if not p_toks or not h_toks:
        return False
    return len(p_toks & h_toks) >= 1


def _parse_shazam(res: dict) -> dict | None:
    track = (res or {}).get("track")
    if not track:
        return None
    title = track.get("title")
    artist = track.get("subtitle")
    if not title:
        return None
    genres = []
    primary_genre = (track.get("genres") or {}).get("primary")
    if primary_genre:
        genres.append(primary_genre)

    album = None
    release_date = None
    label = None
    for sec in track.get("sections", []):
        if sec.get("type") == "SONG":
            for meta in sec.get("metadata", []):
                k = (meta.get("title") or "").lower()
                if k == "album":
                    album = meta.get("text")
                elif k == "released":
                    release_date = meta.get("text")
                elif k == "label":
                    label = meta.get("text")

    images = track.get("images") or {}
    return {
        "title": title,
        "artist": artist,
        "album": album,
        "release_date": release_date,
        "label": label,
        "genres": genres,
        "cover_art": images.get("coverarthq") or images.get("coverart"),
        "shazam_url": track.get("url"),
        "identified_by": "shazam",
    }


def _sample_offsets(dur: float) -> list[float]:
    if dur <= 18.0:
        return [0.0]
    if dur <= 45.0:
        return [round(dur * 0.25, 1), round(dur * 0.55, 1), 0.0]
    return [round(dur * 0.30, 1), round(dur * 0.55, 1), round(dur * 0.72, 1), round(dur * 0.15, 1)]


def _pick_shazam_candidate(
    candidates: list[dict], hint_artist: str | None = None, hint_title: str | None = None
) -> dict | None:
    """Resolve Shazam candidates, requiring consensus before overriding a clear Artist - Title hint."""
    if not candidates:
        return None
    for cand in candidates:
        if _matches_hint(cand, hint_artist, hint_title):
            return cand

    counts: dict[tuple[str, str], int] = {}
    by_key: dict[tuple[str, str], dict] = {}
    for cand in candidates:
        key = ((cand.get("title") or "").lower().strip(), (cand.get("artist") or "").lower().strip())
        counts[key] = counts.get(key, 0) + 1
        by_key.setdefault(key, cand)

    best_key, best_count = max(counts.items(), key=lambda x: x[1])
    if best_count >= 2:
        return by_key[best_key]
    if hint_artist and hint_title:
        return None
    return candidates[0]


async def recognize_with_shazam(
    audio_path: str, hint_artist: str | None = None, hint_title: str | None = None
) -> dict | None:
    """Fingerprint multiple clips from the main body of the audio using shazamio."""
    from shazamio import Shazam

    dur = probe_duration_s(audio_path) or 30.0
    offsets = _sample_offsets(dur)
    shazam = Shazam()
    candidates = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, start_s in enumerate(offsets):
            clip = str(Path(tmp) / f"fp_{i}.wav")
            try:
                extract_wav(audio_path, clip, sr=44100, start_s=start_s, max_s=12.0)
                res = await shazam.recognize(clip)
                parsed = _parse_shazam(res)
                if not parsed:
                    continue
                if _matches_hint(parsed, hint_artist, hint_title):
                    return parsed
                candidates.append(parsed)
                # If two offsets agree even without a hint match, stop early
                key = ((parsed.get("title") or "").lower().strip(), (parsed.get("artist") or "").lower().strip())
                if sum(1 for c in candidates if ((c.get("title") or "").lower().strip(), (c.get("artist") or "").lower().strip()) == key) >= 2:
                    return parsed
            except Exception:
                continue
    return _pick_shazam_candidate(candidates, hint_artist, hint_title)


def _wiki_summary(query: str, client: httpx.Client) -> dict | None:
    try:
        r = client.get(
            "https://en.wikipedia.org/w/api.php",
            params={"action": "query", "list": "search", "srsearch": query, "format": "json", "srlimit": 3},
        )
        r.raise_for_status()
        hits = (r.json().get("query") or {}).get("search") or []
        if not hits:
            return None
        title = hits[0]["title"]
        s = client.get(f"https://en.wikipedia.org/api/rest_v1/page/summary/{quote(title)}")
        s.raise_for_status()
        data = s.json()
        extract = (data.get("extract") or "").strip()
        if not extract:
            return None
        return {
            "page_title": data.get("title") or title,
            "summary": extract,
            "url": ((data.get("content_urls") or {}).get("desktop") or {}).get("page"),
        }
    except Exception:
        return None


def _musicbrainz_lookup(title: str, artist: str | None, client: httpx.Client) -> dict | None:
    try:
        q = f'recording:"{title}"' + (f' AND artist:"{artist}"' if artist else "")
        r = client.get(
            "https://musicbrainz.org/ws/2/recording/",
            params={"query": q, "fmt": "json", "limit": 3},
        )
        r.raise_for_status()
        recs = r.json().get("recordings") or []
        if not recs:
            return None
        rec = recs[0]
        tags = [t["name"] for t in (rec.get("tags") or [])[:5] if t.get("name")]
        rel = (rec.get("releases") or [{}])[0]
        ac = rec.get("artist-credit") or []
        mb_artist = ac[0].get("name") if ac and isinstance(ac[0], dict) else None
        return {
            "mbid": rec.get("id"),
            "artist": mb_artist,
            "first_release_date": rec.get("first-release-date") or rel.get("date"),
            "album": rel.get("title"),
            "tags": tags,
        }
    except Exception:
        return None


def fetch_song_education(song: dict) -> dict:
    """Gather free educational background from Wikipedia and MusicBrainz for an identified song."""
    title = song.get("title")
    artist = song.get("artist")
    if not title:
        return {}

    edu = {"song_summary": None, "artist_summary": None, "wiki_url": None, "tags": []}
    with httpx.Client(headers=_UA, timeout=5.0, follow_redirects=True) as client:
        mb = _musicbrainz_lookup(title, artist, client)
        if mb:
            edu["tags"] = mb["tags"]
            if not artist and mb.get("artist"):
                artist = mb["artist"]
                song["artist"] = artist
            if not song.get("release_date") and mb.get("first_release_date"):
                song["release_date"] = mb["first_release_date"]
            if not song.get("album") and mb.get("album"):
                song["album"] = mb["album"]
            if mb.get("tags") and not song.get("genres"):
                song["genres"] = mb["tags"][:3]

        q_song = f"{title} {artist} song" if artist else f"{title} song"
        w_song = _wiki_summary(q_song, client)
        if w_song:
            edu["song_summary"] = w_song["summary"]
            edu["wiki_url"] = w_song["url"]
        if artist:
            w_art = _wiki_summary(f"{artist} band musician", client)
            if w_art and w_art["page_title"] != (w_song or {}).get("page_title"):
                edu["artist_summary"] = w_art["summary"]
    return edu


async def identify_and_enrich(audio_path: str, filename: str | None = None, url_meta: dict | None = None) -> dict:
    """Identify a song from audio, falling back to URL metadata or filename, then enrich via Wikipedia/MusicBrainz."""
    hint_artist, hint_title = clean_title_guess(
        (url_meta or {}).get("raw_title") or (url_meta or {}).get("title") or filename
    )
    if url_meta and url_meta.get("artist") and not hint_artist:
        hint_artist = url_meta.get("artist")

    song = await recognize_with_shazam(audio_path, hint_artist=hint_artist, hint_title=hint_title)
    if song is None:
        if url_meta and url_meta.get("title"):
            guess_artist, guess_title = clean_title_guess(url_meta.get("raw_title") or url_meta.get("title"))
            song = {
                "title": guess_title or url_meta.get("title"),
                "artist": url_meta.get("artist") or guess_artist,
                "album": None,
                "release_date": None,
                "label": None,
                "genres": [],
                "cover_art": url_meta.get("thumbnail"),
                "shazam_url": url_meta.get("webpage_url"),
                "identified_by": "url_metadata",
            }
        else:
            guess_artist, guess_title = clean_title_guess(filename)
            song = {
                "title": guess_title,
                "artist": guess_artist,
                "album": None,
                "release_date": None,
                "label": None,
                "genres": [],
                "cover_art": None,
                "shazam_url": None,
                "identified_by": "filename" if guess_title else "unknown",
            }
    elif url_meta and not song.get("cover_art"):
        song["cover_art"] = url_meta.get("thumbnail")

    edu = fetch_song_education(song)
    song["education"] = edu
    return song
