import importlib

import pytest


@pytest.fixture()
def store(tmp_path, monkeypatch):
    monkeypatch.setenv("VERSIC_DB", str(tmp_path / "t.db"))
    import backend.db as db
    importlib.reload(db)
    db.init_db()
    return db


RESULT = {"filename": "x.wav", "instrument": "guitar", "tuning": {"id": "standard"}, "notes": []}


def test_save_and_get_round_trip(store):
    aid = store.save_analysis(RESULT, {"bpm": 100})
    got = store.get_analysis(aid)
    assert got["analysis_id"] == aid and got["filename"] == "x.wav" and got["tab"] == {"bpm": 100}


def test_unknown_id_is_none(store):
    assert store.get_analysis("doesnotexist") is None


def test_update_tab(store):
    aid = store.save_analysis(RESULT, {"bpm": 100})
    assert store.update_tab(aid, {"bpm": 90}) is True
    assert store.get_analysis(aid)["tab"] == {"bpm": 90}
    assert store.update_tab("nope", {}) is False
