"""Shows the agent working, with no server and no API key.

    python -m scripts.demo_agent
Uses a small built-in analysis (an A minor riff). With GEMINI_API_KEY or OPENAI_API_KEY set and an
env_llm() in backend/rag.py, it also runs the model-driven agent.
"""

import json

from backend.agent import run_agent
from backend.rag import BM25, load_chunks

NAMES = [("A3", 57), ("C4", 60), ("D4", 62), ("E4", 64), ("D4", 62), ("C4", 60), ("A3", 57), ("E3", 52)]
ANALYSIS = {
    "instrument": "guitar", "duration_s": 4.0, "warnings": [],
    "notes": [{"id": i, "name": n, "pitch_midi": p, "start_s": i * 0.5, "end_s": i * 0.5 + 0.4, "confidence": 0.9,
               "string": 3, "fret": 2} for i, (n, p) in enumerate(NAMES)],
    "key": {"tonic": "A", "mode": "minor", "score": 0.91, "ambiguous": False, "alternatives": [{"tonic": "C", "mode": "major", "score": 0.80}]},
    "scale": {"tonic": "A", "name": "A minor pentatonic", "coverage": 1.0, "unused": []},
    "tempo": {"bpm": 100},
}


def main():
    index = BM25(load_chunks())
    llm = None
    try:
        from backend.rag import env_llm
        llm = env_llm()
    except Exception:
        pass
    for q in (
        "What happens from 1 to 2 seconds?",
        "Where is C4 played?",
        "What should I practice to improve my technique here?",
        "Why is this A minor pentatonic and not C major pentatonic?",
    ):
        r = run_agent(q, ANALYSIS, index, llm)
        print("=" * 70)
        print("QUESTION:", q)
        print("MODE:", r["mode"], "| tool calls:", r["tool_calls"], "| validated:", r["validated"])
        for t in r["trace"]:
            reason = f" ({t['thought']})" if t.get("thought") else ""
            print(
                "  step",
                t["step"],
                t["action"],
                t.get("name", ""),
                json.dumps(t.get("args", "")) if t.get("args") else "",
                ("" if t.get("ok", True) else "REFUSED: " + t["error"]) + reason,
            )
        print(r["text"])


if __name__ == "__main__":
    main()
