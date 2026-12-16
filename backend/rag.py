"""Ask Versic: BM25 retrieval over knowledge/*.md + per-song Wikipedia/analytics context + evidence."""

import math
import os
import re
from pathlib import Path

import httpx

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent / "knowledge"
ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
_WORD = re.compile(r"[a-z0-9#]+")


def load_env(env_path: Path = ENV_PATH) -> None:
    """Load key=value pairs from a local .env file when the env var is unset or empty."""
    if not env_path.is_file():
        return
    try:
        from dotenv import dotenv_values
        values = dotenv_values(env_path)
    except ImportError:
        values = {}
        for raw_line in env_path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, val = line.split("=", 1)
            key = key.strip()
            val = val.strip().strip('"').strip("'")
            if key:
                values[key] = val
    for key, val in values.items():
        if key and val and not os.environ.get(key):
            os.environ[key] = val


def tokenize(text: str) -> list:
    return _WORD.findall(text.lower())


def load_chunks(directory: Path = KNOWLEDGE_DIR) -> list:
    """Split each .md file at '## ' headings. A chunk = one heading section."""
    chunks = []
    for f in sorted(Path(directory).glob("*.md")):
        title, buf = f.stem, []

        def flush():
            body = "\n".join(buf).strip()
            if body:
                chunks.append({"source": f.name, "title": title, "text": body})

        for line in f.read_text(encoding="utf-8").splitlines():
            if line.startswith("## "):
                flush()
                buf = []
                title = line[3:].strip()
            else:
                buf.append(line)
        flush()
    return chunks


class BM25:
    def __init__(self, chunks: list, k1: float = 1.5, b: float = 0.75):
        self.chunks, self.k1, self.b = chunks, k1, b
        self.docs = [tokenize(c["title"] + " " + c["title"] + " " + c["text"]) for c in chunks]
        self.avg = (sum(map(len, self.docs)) / len(self.docs)) if self.docs else 0
        df = {}
        for d in self.docs:
            for t in set(d):
                df[t] = df.get(t, 0) + 1
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}

    def search(self, query: str, k: int = 3) -> list:
        if not self.avg:
            return []
        q, out = tokenize(query), []
        for i, d in enumerate(self.docs):
            if not d:
                continue
            s = 0.0
            for t in q:
                f = d.count(t)
                if f:
                    s += self.idf.get(t, 0) * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * len(d) / self.avg))
            if s > 0:
                out.append((s, self.chunks[i]))
        out.sort(key=lambda x: x[0], reverse=True)
        return [dict(c, score=round(s, 3)) for s, c in out[:k]]


def evidence(analysis: dict) -> list:
    """Plain-language facts taken straight from the stored analysis."""
    ev = []
    song = analysis.get("song") or {}
    if song.get("title"):
        by = f" by {song['artist']}" if song.get("artist") else ""
        extra = []
        if song.get("album"):
            extra.append(f"album: {song['album']}")
        if song.get("release_date"):
            extra.append(f"released: {song['release_date']}")
        if song.get("genres"):
            extra.append("genres: " + ", ".join(song["genres"][:3]))
        suffix = f" ({', '.join(extra)})" if extra else ""
        ev.append(f"Identified song: {song['title']}{by}{suffix}.")

    key, scale = analysis.get("key"), analysis.get("scale")
    if key:
        note = " (close call with " + key["alternatives"][0]["tonic"] + " " + key["alternatives"][0]["mode"] + ")" \
            if key.get("ambiguous") and key.get("alternatives") else ""
        ev.append(f"Detected key: {key['tonic']} {key['mode']} (score {key['score']}){note}.")
    if scale:
        ev.append(f"Best scale: {scale['name']}, covering {round(scale['coverage'] * 100)}% of the playing.")
        if scale.get("unused"):
            ev.append("Scale notes never played: " + ", ".join(scale["unused"]) + ".")

    tempo = analysis.get("tempo") or {}
    if tempo.get("bpm"):
        stab = f", beat stability {round(tempo['stability'] * 100)}%" if tempo.get("stability") is not None else ""
        ev.append(f"Estimated tempo: {round(tempo['bpm'])} BPM{stab}.")

    chords = analysis.get("chords") or {}
    if chords.get("progression"):
        roman = f" (Roman: {chords['roman_progression']})" if chords.get("roman_progression") else ""
        ev.append(f"Detected chord movement: {chords['progression']}{roman}.")

    an = analysis.get("analytics") or {}
    if an:
        parts = []
        if an.get("harmonic_ratio") is not None:
            parts.append(f"{round(an['harmonic_ratio'] * 100)}% harmonic / {round(an['percussive_ratio'] * 100)}% percussive")
        if an.get("brightness_hz") is not None:
            parts.append(f"spectral brightness {an['brightness_hz']} Hz")
        if an.get("dynamic_range_db") is not None:
            parts.append(f"dynamic range {an['dynamic_range_db']} dB")
        if an.get("note_density") is not None:
            parts.append(f"{an['note_density']} notes/s")
        if parts:
            ev.append("Audio analytics: " + ", ".join(parts) + ".")

    notes = analysis.get("notes", [])
    if notes:
        ev.append(f"{len(notes)} notes detected.")
    return ev


def _song_chunks(analysis: dict | None) -> list:
    """Build dynamic RAG chunks from a song's Wikipedia/MusicBrainz context and chord analytics."""
    if not analysis:
        return []
    chunks = []
    song = analysis.get("song") or {}
    edu = song.get("education") or {}
    title = song.get("title") or "This song"
    if edu.get("song_summary"):
        chunks.append({"source": "wikipedia", "title": f"About {title}", "text": edu["song_summary"]})
    if edu.get("artist_summary"):
        artist = song.get("artist") or "Artist"
        chunks.append({"source": "wikipedia", "title": f"About {artist}", "text": edu["artist_summary"]})
    chords = analysis.get("chords") or {}
    if chords.get("top_chords"):
        summary = ", ".join(f"{c['chord']} ({round(c['share'] * 100)}%)" for c in chords["top_chords"])
        chunks.append({
            "source": "song_analytics",
            "title": "Chord breakdown and progression",
            "text": f"Dominant chords: {summary}. Sequence: {chords.get('progression', '')}.",
        })
    return chunks


DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"


def agent_llm_info() -> dict:
    """Report active LLM configuration without exposing secret values."""
    load_env()
    if os.getenv("GEMINI_API_KEY"):
        model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip().removeprefix("models/")
        return {"llm_configured": True, "provider": "gemini", "model": model}
    if os.getenv("OPENAI_API_KEY"):
        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
        return {"llm_configured": True, "provider": "openai", "model": model}
    return {"llm_configured": False, "provider": "offline-policy", "model": None}


def env_llm():
    """Return an optional LLM callable if GEMINI_API_KEY or OPENAI_API_KEY is set, else None."""
    load_env()
    gem_key = os.getenv("GEMINI_API_KEY")
    if gem_key:
        model = os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip().removeprefix("models/")

        def _call_gemini(prompt: str) -> str:
            headers = {"x-goog-api-key": gem_key}
            payload = {"contents": [{"parts": [{"text": prompt}]}]}
            r = httpx.post(
                f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                headers=headers,
                json=payload,
                timeout=25.0,
            )
            if r.status_code == 404 and model != DEFAULT_GEMINI_MODEL:
                r = httpx.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{DEFAULT_GEMINI_MODEL}:generateContent",
                    headers=headers,
                    json=payload,
                    timeout=25.0,
                )
            r.raise_for_status()
            return r.json()["candidates"][0]["content"]["parts"][0]["text"].strip()

        return _call_gemini

    oai_key = os.getenv("OPENAI_API_KEY")
    if oai_key:
        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")

        def _call_openai(prompt: str) -> str:
            r = httpx.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {oai_key}"},
                json={"model": model, "messages": [{"role": "user", "content": prompt}]},
                timeout=25.0,
            )
            r.raise_for_status()
            return r.json()["choices"][0]["message"]["content"].strip()

        return _call_openai

    return None


def search_with_analysis(query: str, analysis: dict | None, index: BM25 | None, k: int = 3) -> list:
    """Search static knowledge/*.md chunks plus dynamic per-song Wikipedia/chord chunks."""
    base_chunks = index.chunks if index is not None else []
    dyn_chunks = _song_chunks(analysis)
    if dyn_chunks and index is not None:
        merged_index = BM25(base_chunks + dyn_chunks, k1=index.k1, b=index.b)
        return merged_index.search(query, k)
    if dyn_chunks:
        return BM25(dyn_chunks).search(query, k)
    return index.search(query, k) if index is not None else []


def answer(question: str, analysis: dict | None, index: BM25, llm=None) -> dict:
    """llm: optional callable(prompt)->str. Without it, a grounded offline RAG answer is returned."""
    dyn_chunks = _song_chunks(analysis)
    hits = search_with_analysis(question, analysis, index, 4 if dyn_chunks else 3)

    ev = evidence(analysis) if analysis else []
    sources = sorted({h["source"] for h in hits})
    if llm is not None:
        prompt = ("Answer using ONLY the analysis facts and the notes below. "
                  "Be concise, educational, and accurate. If they do not contain the answer, say so.\n\n"
                  "ANALYSIS FACTS:\n- " + "\n- ".join(ev) +
                  "\n\nRETRIEVED CONTEXT:\n" + "\n\n".join(f"[{h['title']}] {h['text']}" for h in hits) +
                  f"\n\nQUESTION: {question}")
        try:
            return {"answer": llm(prompt), "evidence": ev, "sources": sources, "mode": "llm"}
        except Exception:
            pass

    if not hits and not ev:
        text = "I don't have anything about that yet. Upload a recording or ask about keys, scales or tabs."
    else:
        parts = []
        if ev:
            parts.append("From your recording: " + " ".join(ev))
        if hits:
            song_hits = [h for h in hits if h["source"] in ("wikipedia", "song_analytics")]
            theory_hits = [h for h in hits if h["source"] not in ("wikipedia", "song_analytics")]
            if song_hits:
                parts.append(f"{song_hits[0]['title']}: {song_hits[0]['text']}")
            if theory_hits:
                parts.append(f"Theory ({theory_hits[0]['title']}): {theory_hits[0]['text']}")
        text = "\n\n".join(parts)
    return {"answer": text.strip(), "evidence": ev, "sources": sources, "mode": "offline"}
