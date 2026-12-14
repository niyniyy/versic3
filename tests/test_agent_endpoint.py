from fastapi.testclient import TestClient

from backend import main


ANALYSIS = {
    "instrument": "guitar",
    "duration_s": 1.0,
    "warnings": [],
    "notes": [
        {"id": 0, "name": "A3", "pitch_midi": 57, "start_s": 0.0, "end_s": 0.4,
         "confidence": 0.9, "string": 3, "fret": 2}
    ],
    "key": {
        "tonic": "A", "mode": "minor", "score": 0.9, "ambiguous": False,
        "alternatives": [{"tonic": "C", "mode": "major", "score": 0.8}],
    },
    "scale": {"name": "A minor pentatonic", "coverage": 1.0, "unused": []},
    "tempo": {"bpm": 100},
}


def test_agent_endpoint_works_without_llm_and_returns_tool_results(monkeypatch):
    monkeypatch.setattr(main.db, "get_analysis", lambda analysis_id: ANALYSIS)
    monkeypatch.setattr(main, "env_llm", lambda: None)

    with TestClient(main.app) as client:
        response = client.post(
            "/agent",
            data={"question": "What happens from 0 to 1 seconds?", "analysis_id": "demo"},
        )

    assert response.status_code == 200
    result = response.json()
    assert result["mode"] == "offline-policy"
    assert result["validated"] is True
    assert any(step.get("result") for step in result["trace"] if step["action"] == "tool")


def test_agent_endpoint_rejects_missing_analysis(monkeypatch):
    monkeypatch.setattr(main.db, "get_analysis", lambda analysis_id: None)
    with TestClient(main.app) as client:
        response = client.post("/agent", data={"question": "What key?", "analysis_id": "missing"})
    assert response.status_code == 404
