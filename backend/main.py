"""versic3 API. Thin on purpose: all logic lives in pipeline.py, song_analytics.py, song_info.py, rag.py."""

import os
import tempfile
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware

from . import db
from .agent import run_agent
from .checks import UploadError, check_media_upload, check_upload
from .media import MAX_ANALYSE_S, download_url_audio, extract_wav, probe_duration_s
from .pipeline import run
from .rag import BM25, answer, env_llm, load_chunks
from .song_analytics import analyse_song_audio
from .song_info import identify_and_enrich
from .tabdata import build_tab

INDEX = None
MAX_BYTES = 40 * 1024 * 1024
MAX_SONG_BYTES = 200 * 1024 * 1024


def get_transcriber(prefer: str | None = None):
    """VERSIC_MODEL=crnn (default) or basic_pitch. Imported lazily so the server starts either way."""
    choice = prefer or os.getenv("VERSIC_MODEL", "crnn")
    if choice == "basic_pitch":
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


app = FastAPI(title="versic3", version="0.2.0", lifespan=lifespan)
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


@app.get("/health")
def health():
    return {"ok": True, "chunks": len(INDEX.chunks) if INDEX else 0}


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
    result["kind"] = "practice"
    tab = result.pop("tab")
    result["analysis_id"] = db.save_analysis(result, tab)
    result["tab"] = tab
    return result


@app.post("/song/analyze")
async def analyze_song(
    file: UploadFile | None = File(None),
    url: str = Form(""),
    instrument: str = Form("guitar"),
    tuning: str = Form("standard"),
):
    """Identify a song from an uploaded video/audio or URL and compute educational analytics."""
    import time

    t0 = time.time()
    url = (url or "").strip()
    if file is None and not url:
        raise HTTPException(status_code=400, detail="Upload a video/audio file or paste a video URL.")

    with tempfile.TemporaryDirectory() as tmpdir:
        url_meta = None
        display_name = "song"
        raw_path = None

        if file is not None and file.filename:
            data = await file.read()
            try:
                check_media_upload(file.filename, data, MAX_SONG_BYTES)
            except UploadError as e:
                raise HTTPException(status_code=e.status, detail=e.message)
            ext = Path(file.filename).suffix.lower() or ".mp4"
            raw_path = str(Path(tmpdir) / f"upload{ext}")
            Path(raw_path).write_bytes(data)
            display_name = file.filename
        else:
            try:
                raw_path, url_meta = download_url_audio(url, tmpdir)
                display_name = (url_meta or {}).get("raw_title") or url
            except ValueError as e:
                raise HTTPException(status_code=400, detail=str(e))
            except Exception as e:
                raise HTTPException(status_code=422, detail=f"Could not download audio from URL: {e}")

        wav_path = str(Path(tmpdir) / "analysis.wav")
        try:
            full_dur = probe_duration_s(raw_path)
            extract_wav(raw_path, wav_path, sr=22050, start_s=0.0, max_s=MAX_ANALYSE_S)
        except Exception as e:
            raise HTTPException(status_code=422, detail=f"Could not extract audio from this video/file: {e}")

        song = await identify_and_enrich(raw_path, filename=file.filename if file else None, url_meta=url_meta)
        song_title = song.get("title") or display_name

        try:
            transcribe_fn = get_transcriber("basic_pitch")
        except Exception:
            transcribe_fn = get_transcriber("crnn")

        try:
            result = analyse_song_audio(
                wav_path,
                transcribe_fn=transcribe_fn,
                instrument=instrument,
                tuning_id=tuning,
                title=song_title,
            )
        except Exception as e:
            raise HTTPException(status_code=422, detail=f"Could not analyse song audio: {e}")

        if full_dur and full_dur > MAX_ANALYSE_S:
            result["warnings"].append(
                f"Video is {round(full_dur / 60, 1)} min long; analysed the first {MAX_ANALYSE_S // 60} minutes."
            )

    result["song"] = song
    result["source_url"] = url or None
    result["filename"] = song_title if not (file and file.filename) else file.filename
    result["processing_s"] = round(time.time() - t0, 2)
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
    return answer(question, a, INDEX, llm=env_llm())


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
