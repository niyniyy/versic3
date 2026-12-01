from backend.rag import BM25, answer, evidence, load_chunks

ANALYSIS = {"key": {"tonic": "A", "mode": "minor", "score": 0.9, "ambiguous": False, "alternatives": []},
            "scale": {"name": "A minor pentatonic", "coverage": 1.0, "unused": []}, "notes": [1, 2, 3]}


def test_chunks_load():
    ch = load_chunks()
    assert len(ch) >= 6 and {"source", "title", "text"} <= set(ch[0])


def test_search_finds_pentatonic():
    top = BM25(load_chunks()).search("what is the minor pentatonic scale", 1)[0]
    assert top["title"] == "Minor pentatonic scale"


def test_search_tab_question():
    assert BM25(load_chunks()).search("how do I read the tab strings", 1)[0]["source"] == "guitar_tabs.md"


def test_answer_offline_uses_evidence():
    r = answer("why minor pentatonic?", ANALYSIS, BM25(load_chunks()))
    assert r["mode"] == "offline" and "A minor" in r["answer"] and "100%" in " ".join(r["evidence"])


def test_answer_llm_and_fallback():
    idx = BM25(load_chunks())
    assert answer("key?", ANALYSIS, idx, llm=lambda p: "ok")["mode"] == "llm"
    def boom(p): raise RuntimeError
    assert answer("key?", ANALYSIS, idx, llm=boom)["mode"] == "offline"


def test_no_hits_no_analysis():
    assert "don't have" in answer("zzzqqq", None, BM25(load_chunks()))["answer"]
