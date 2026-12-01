"""Ask Versic: small BM25 retrieval over knowledge/*.md plus evidence from the real analysis.
Never invents findings: every answer cites the analysis numbers and the knowledge file it used."""

import math
import re
from pathlib import Path

KNOWLEDGE_DIR = Path(__file__).resolve().parent.parent / "knowledge"
_WORD = re.compile(r"[a-z0-9#]+")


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
                flush(); buf = []; title = line[3:].strip()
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
    key, scale = analysis.get("key"), analysis.get("scale")
    if key:
        note = " (close call with " + key["alternatives"][0]["tonic"] + " " + key["alternatives"][0]["mode"] + ")" \
            if key.get("ambiguous") and key.get("alternatives") else ""
        ev.append(f"Detected key: {key['tonic']} {key['mode']} (score {key['score']}){note}.")
    if scale:
        ev.append(f"Best scale: {scale['name']}, covering {round(scale['coverage'] * 100)}% of the playing.")
        if scale.get("unused"):
            ev.append("Scale notes never played: " + ", ".join(scale["unused"]) + ".")
    notes = analysis.get("notes", [])
    if notes:
        ev.append(f"{len(notes)} notes detected.")
    return ev


def answer(question: str, analysis: dict | None, index: BM25, llm=None) -> dict:
    """llm: optional callable(prompt)->str. Without it, a deterministic offline answer is returned."""
    hits = index.search(question, 3)
    ev = evidence(analysis) if analysis else []
    sources = sorted({h["source"] for h in hits})
    if llm is not None:
        prompt = ("Answer using ONLY the analysis facts and the theory notes below. "
                  "If they do not contain the answer, say so.\n\nANALYSIS FACTS:\n- " + "\n- ".join(ev) +
                  "\n\nTHEORY NOTES:\n" + "\n\n".join(h["text"] for h in hits) + f"\n\nQUESTION: {question}")
        try:
            return {"answer": llm(prompt), "evidence": ev, "sources": sources, "mode": "llm"}
        except Exception:
            pass
    if not hits and not ev:
        text = "I don't have anything about that yet. Upload a recording or ask about keys, scales or tabs."
    else:
        text = ("From your recording: " + " ".join(ev) + "\n\n" if ev else "") + \
               ("Theory: " + hits[0]["text"] if hits else "")
    return {"answer": text.strip(), "evidence": ev, "sources": sources, "mode": "offline"}
