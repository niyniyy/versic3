# versic3

This repository currently contains two related but distinct scopes:

- **Final-year project:** music transcription, theory analysis, and guitar tab generation.
- **Agentic AI coursework:** the agentic RAG modules in `backend/agent.py` and `backend/rag.py`.

The Streamlit demo below is intentionally focused on the final-year project; it does not remove or deploy the coursework modules.

Python 3.11 only (Basic Pitch does not support 3.12+).

    py -3.11 -m venv .venv ; .venv\Scripts\activate
    pip install -r requirements.txt
    python -m pytest -q            # 36 tests, no audio/model needed
    uvicorn backend.main:app --reload --port 8000

## Streamlit demo

Run the final-year guitar-analysis demo directly, without starting the FastAPI or Next.js services:

    streamlit run streamlit_app.py

For Streamlit Community Cloud, select `streamlit_app.py` as the app file and Python 3.11 in the deployment settings. The demo uses Basic Pitch by default. To use the trained CRNN instead, make its checkpoint available and set `VERSIC_CRNN_CKPT` to its path. The checkpoint is not included in this repository, so do not select CRNN unless you have supplied it.

The database and agentic RAG coursework are not needed for this demo.

Modules: transcribe.py (Basic Pitch + cleaning), fretting.py (chord-aware string/fret),
tabdata.py (measures), theory.py (key/scale/chroma), rag.py (BM25 + evidence),
pipeline.py (glue), main.py (FastAPI), db.py, checks.py. Knowledge base: knowledge/*.md.
NOT yet run against real Basic Pitch / FastAPI: main.py and transcribe.transcribe().
