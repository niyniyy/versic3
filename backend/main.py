"""versic3 API. Thin on purpose: all logic lives in pipeline.py, theory.py, fretting.py, rag.py."""

import os
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from . import db
from .checks import UploadError, check_upload
from .pipeline import run
from .agent import run_agent
from .rag import BM25, answer, load_chunks
try:
    from .rag import env_llm
except ImportError:          # the minimal rag.py has no model hook
    env_llm = lambda: None
from .tabdata import build_tab

INDEX = None


def get_transcriber():
    """VERSIC_MODEL=crnn (default) or basic_pitch. Imported lazily so the server starts either way."""
    if os.getenv("VERSIC_MODEL", "crnn") == "basic_pitch":
        from .transcribe import transcribe
    else:
        from .crnn_infer import transcribe
    return transcribe
MAX_BYTES = 40 * 1024 * 1024


@asynccontextmanager
async def lifespan(app):
    global INDEX
    db.init_db()
    INDEX = BM25(load_chunks())
    yield


app = FastAPI(title="versic3", version="0.1.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
def health():
    return {"ok": True, "chunks": len(INDEX.chunks) if INDEX else 0}


@app.post("/analyze")
async def analyze(file: UploadFile = File(...), instrument: str = Form("guitar"),
                  tuning: str = Form("standard")):
    data = await file.read()
    try:
        kind = check_upload(file.filename or "", data, MAX_BYTES)
        ext = "." + kind
    except UploadError as e:
        raise HTTPException(status_code=e.status, detail=e.message)
    transcribe = get_transcriber()
    with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as tmp:
        tmp.write(data)
        path = tmp.name
    try:
        result = run(path, transcribe, instrument, tuning, title=file.filename or "recording")
    except Exception as e:
        raise HTTPException(status_code=422, detail=f"Could not analyse this file: {e}")
    finally:
        os.unlink(path)
    result["filename"] = file.filename
    tab = result.pop("tab")
    result["analysis_id"] = db.save_analysis(result, tab)
    result["tab"] = tab
    return result


@app.get("/analysis/{analysis_id}")
def get_analysis(analysis_id: str):
    r = db.get_analysis(analysis_id)
    if r is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    return r


@app.post("/analysis/{analysis_id}/tab")
def rebuild_tab(analysis_id: str, bpm: float = Form(..., ge=30, le=260)):
    r = db.get_analysis(analysis_id)
    if r is None or not r.get("tuning"):
        raise HTTPException(status_code=404, detail="Analysis not found")
    notes = [n for n in r["notes"] if n.get("string") is not None]
    tab = build_tab(notes, r["instrument"], r["tuning"], bpm, notes[0]["start_s"] if notes else 0, r["tab"]["title"])
    db.update_tab(analysis_id, tab)
    return tab


@app.post("/ask")
def ask(question: str = Form(...), analysis_id: str = Form("")):
    a = db.get_analysis(analysis_id) if analysis_id else None
    return answer(question, a, INDEX)


@app.post("/agent")
def agent(question: str = Form(..., max_length=500), analysis_id: str = Form(...)):
    """Tool-using agent: picks tools, checks its evidence, returns a grounded answer plus the trace."""
    a = db.get_analysis(analysis_id)
    if a is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    try:
        llm = env_llm()
    except Exception:
        llm = None
    return run_agent(question, a, INDEX, llm)
