# versic3 backend

Python 3.11 only (Basic Pitch does not support 3.12+).

    py -3.11 -m venv .venv ; .venv\Scripts\activate
    pip install -r requirements.txt
    python -m pytest -q            # 36 tests, no audio/model needed
    uvicorn backend.main:app --reload --port 8000

Modules: transcribe.py (Basic Pitch + cleaning), fretting.py (chord-aware string/fret),
tabdata.py (measures), theory.py (key/scale/chroma), rag.py (BM25 + evidence),
pipeline.py (glue), main.py (FastAPI), db.py, checks.py. Knowledge base: knowledge/*.md.
NOT yet run against real Basic Pitch / FastAPI: main.py and transcribe.transcribe().
