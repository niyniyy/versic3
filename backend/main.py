import os
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from . import db
from .agent import MAX_STEPS, TOOLS, run_agent
from .checks import UploadError, check_media_upload, check_upload
from .demo_data import build_demo_analyses
from .media import download_url_audio, extract_wav
from .pipeline import run
from .rag import BM25, answer, load_chunks
from .song_analytics import analyse_song_audio
from .song_info import identify_and_enrich
try:
    from .rag import agent_llm_info, env_llm, load_env
except ImportError:          # the minimal rag.py has no model hook
    env_llm = lambda: None
    load_env = lambda: None
    agent_llm_info = lambda: {"llm_configured": False, "provider": "offline-policy", "model": None}
from .tabdata import build_tab

load_env()

INDEX = None
MAX_BYTES = 40 * 1024 * 1024
MAX_MEDIA_BYTES = 200 * 1024 * 1024


def transcriber_status():
    """Report the configured transcriber and fall back when the CRNN artifact is absent."""
    requested = os.getenv("VERSIC_MODEL", "crnn").strip().lower()
    if requested == "basic_pitch":
        return {"requested": requested, "active": "basic_pitch", "fallback": False}
    if requested != "crnn":
        raise RuntimeError("VERSIC_MODEL must be either 'crnn' or 'basic_pitch'.")
    from .crnn_infer import CKPT, HF_FILENAME, HF_REPO_ID
    if Path(CKPT).is_file() or HF_REPO_ID:
        status = {"requested": requested, "active": "crnn", "fallback": False}
        if HF_REPO_ID and not Path(CKPT).is_file():
            status["checkpoint"] = f"{HF_REPO_ID}/{HF_FILENAME}"
        else:
            status["checkpoint"] = CKPT
        return status
    return {
        "requested": requested,
        "active": "basic_pitch",
        "fallback": True,
        "reason": f"CRNN checkpoint not found at {CKPT}; using Basic Pitch.",
    }


def get_transcriber(prefer=None):
    """Load the selected transcriber lazily; use Basic Pitch when CRNN weights are unavailable."""
    active = prefer or transcriber_status()["active"]
    if active == "basic_pitch":
        from .transcribe import transcribe
    else:
        from .crnn_infer import transcribe
    return transcribe


@asynccontextmanager
async def lifespan(app):
    global INDEX
    db.init_db()
    INDEX = BM25(load_chunks())
    yield


app = FastAPI(title="versic3", version="0.1.0", lifespan=lifespan)
cors_origins = [
    origin.strip()
    for origin in os.getenv(
        "FRONTEND_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"
    ).split(",")
    if origin.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health():
    try:
        transcriber = transcriber_status()
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=str(e))
    return {
        "ok": True,
        "chunks": len(INDEX.chunks) if INDEX else 0,
        "transcriber": transcriber,
        "agent": {
            **agent_llm_info(),
            "max_steps": MAX_STEPS,
            "tools": list(TOOLS.keys()),
        },
    }


@app.get("/analyses")
def list_analyses():
    return {"items": db.list_analyses()}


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
    try:
        llm = env_llm()
    except Exception:
        llm = None
    return answer(question, a, INDEX, llm)


@app.post("/song/analyze")
async def analyze_song(
    file: UploadFile | None = File(None),
    url: str = Form(""),
    instrument: str = Form("guitar"),
    tuning: str = Form("standard"),
):
    has_upload = file is not None
    has_url = bool(url.strip())
    if has_upload == has_url:
        raise HTTPException(status_code=400, detail="Provide either one media file or a video URL.")
    with TemporaryDirectory() as work_dir:
        try:
            url_meta = None
            if file is not None:
                data = await file.read()
                kind = check_media_upload(file.filename or "", data, MAX_MEDIA_BYTES)
                source_path = Path(work_dir) / f"upload.{kind}"
                source_path.write_bytes(data)
                wav_path = str(Path(work_dir) / "analysis.wav")
                extract_wav(str(source_path), wav_path)
                filename = file.filename
            else:
                wav_path, url_meta = download_url_audio(url, work_dir)
                filename = url
            song = await identify_and_enrich(wav_path, filename=filename, url_meta=url_meta)
            result = analyse_song_audio(
                wav_path,
                transcribe_fn=get_transcriber(),
                instrument=instrument,
                tuning_id=tuning,
                title=song.get("title") or filename or "recording",
            )
        except UploadError as e:
            raise HTTPException(status_code=e.status, detail=e.message)
        except (ValueError, RuntimeError, OSError) as e:
            raise HTTPException(status_code=422, detail=f"Could not analyse this media: {e}")
        result["song"] = song
        result["filename"] = filename
        tab = result.pop("tab")
        result["analysis_id"] = db.save_analysis(result, tab)
        result["tab"] = tab
        return result


@app.post("/demo/seed")
def seed_demo_analyses():
    """Seed built-in practice and song demo analyses so evaluators can test the agent immediately."""
    existing = {item.get("filename"): item["analysis_id"] for item in db.list_analyses(limit=100)}
    seeded_ids = []
    for demo in build_demo_analyses():
        fname = demo.get("filename")
        if fname in existing:
            seeded_ids.append(existing[fname])
            continue
        tab = demo.pop("tab")
        aid = db.save_analysis(demo, tab)
        seeded_ids.append(aid)
    return {"seeded_ids": seeded_ids, "items": db.list_analyses()}


@app.post("/agent")
def agent(question: str = Form(..., max_length=500), analysis_id: str = Form("")):
    """Tool-using agent: picks tools, checks its evidence, returns a grounded answer plus the trace."""
    aid = analysis_id.strip()
    a = db.get_analysis(aid) if aid else None
    if aid and a is None:
        raise HTTPException(status_code=404, detail="Analysis not found")
    try:
        llm = env_llm()
    except Exception:
        llm = None
    return run_agent(question, a, INDEX, llm)
