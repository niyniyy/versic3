"""Tiny SQLite store for analyses. One file, no server.

Day 3 adds a users table and fills in analyses.user_id.
"""

import json
import os
import sqlite3
import uuid
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

DB_PATH = Path(os.getenv("VERSIC_DB", Path(__file__).resolve().parents[1] / "data" / "versic.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS analyses (
    analysis_id TEXT PRIMARY KEY,
    user_id     INTEGER,
    filename    TEXT,
    instrument  TEXT NOT NULL,
    tuning      TEXT,
    status      TEXT NOT NULL,
    result_json TEXT NOT NULL,
    tab_json    TEXT,
    created_at  TEXT NOT NULL
);
"""


def _connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(str(DB_PATH))


def init_db():
    with closing(_connect()) as con:
        con.execute(SCHEMA)
        con.commit()


def save_analysis(result: dict, tab, user_id=None) -> str:
    """Stores the result and its tab. Returns the new analysis id."""
    analysis_id = uuid.uuid4().hex[:12]
    created = datetime.now(timezone.utc).isoformat(timespec="seconds")
    tuning = (result.get("tuning") or {}).get("id")
    with closing(_connect()) as con:
        con.execute(
            "INSERT INTO analyses VALUES (?,?,?,?,?,?,?,?,?)",
            (analysis_id, user_id, result.get("filename"), result["instrument"], tuning,
             "done", json.dumps(result), json.dumps(tab) if tab else None, created),
        )
        con.commit()
    return analysis_id


def get_analysis(analysis_id: str):
    """Returns the stored result with its tab and id, or None."""
    with closing(_connect()) as con:
        row = con.execute(
            "SELECT result_json, tab_json, created_at FROM analyses WHERE analysis_id=?",
            (analysis_id,),
        ).fetchone()
    if not row:
        return None
    result = json.loads(row[0])
    result["analysis_id"] = analysis_id
    result["tab"] = json.loads(row[1]) if row[1] else None
    result["created_at"] = row[2]
    return result


def update_tab(analysis_id: str, tab: dict) -> bool:
    with closing(_connect()) as con:
        cur = con.execute("UPDATE analyses SET tab_json=? WHERE analysis_id=?",
                          (json.dumps(tab), analysis_id))
        con.commit()
        return cur.rowcount == 1


def list_analyses(limit: int = 30) -> list:
    """Return recent analyses summary rows, newest first."""
    with closing(_connect()) as con:
        rows = con.execute(
            "SELECT analysis_id, filename, instrument, result_json, created_at "
            "FROM analyses ORDER BY rowid DESC LIMIT ?",
            (limit,),
        ).fetchall()
    out = []
    for aid, fname, inst, rjson, created in rows:
        r = json.loads(rjson)
        key = r.get("key")
        scale = r.get("scale")
        song = r.get("song")
        out.append({
            "analysis_id": aid,
            "filename": fname,
            "instrument": inst,
            "kind": r.get("kind", "practice"),
            "song": {"title": song.get("title"), "artist": song.get("artist")} if song else None,
            "key": f"{key['tonic']} {key['mode']}" if key else "unknown",
            "scale": scale["name"] if scale else "unknown",
            "bpm": (r.get("tempo") or {}).get("bpm"),
            "notes": len(r.get("notes", [])),
            "created_at": created,
        })
    return out
