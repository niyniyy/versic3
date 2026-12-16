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


def test_agent_endpoint_general_mode_and_demo_seed(tmp_path, monkeypatch):
    import importlib

    monkeypatch.setenv("VERSIC_DB", str(tmp_path / "agent_demo.db"))
    import backend.db as db
    importlib.reload(db)
    monkeypatch.setattr(main, "db", db)
    monkeypatch.setattr(main, "env_llm", lambda: None)

    with TestClient(main.app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert "agent" in health.json() and len(health.json()["agent"]["tools"]) >= 9

        general = client.post("/agent", data={"question": "Explain minor pentatonic scale", "analysis_id": ""})
        assert general.status_code == 200
        assert general.json()["validated"] is True

        seeded = client.post("/demo/seed")
        assert seeded.status_code == 200
        ids = seeded.json()["seeded_ids"]
        assert len(ids) == 2

        # Idempotent re-seed does not duplicate rows
        seeded_again = client.post("/demo/seed")
        assert seeded_again.json()["seeded_ids"] == ids

        song_resp = client.post("/agent", data={"question": "What chord progression is in this song?", "analysis_id": ids[1]})
        assert song_resp.status_code == 200
        assert song_resp.json()["validated"] is True
        assert "Am -> F -> C -> G" in song_resp.json()["text"]

