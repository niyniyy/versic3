# Versic — Agentic AI Guitar & Song Analysis Assistant

Versic turns a guitar recording or full song into transcribed notes, key and scale estimates, chord progressions, playable guitar tabs, and evidence-grounded explanations from a bounded, tool-using AI agent.

**Author:** Hariniy Gunaseelan  
**Course:** Agentic AI & Autonomous Intelligence — Final Project  
**Team / Roll Number:** *(Single-author project; add roll number / team table here before final submission if required)*

> Detailed academic & technical documentation: [docs/PROJECT_DOCUMENTATION.md](docs/PROJECT_DOCUMENTATION.md)  
> Video demonstration walkthrough: [docs/DEMO_GUIDE.md](docs/DEMO_GUIDE.md)

---

## What it does

1. **Practice Analysis (`/analyse`)**: Upload a guitar recording (WAV, MP3, FLAC, or OGG). A custom PyTorch CRNN (with a Basic Pitch fallback) transcribes notes, estimates key, scale, tempo, and chroma, and builds a playable tab.
2. **Song Analyser (`/song`)**: Upload audio/video or paste a media URL to identify the track, extract chord progressions and Roman numerals, compute audio/production analytics, and fetch Wikipedia/MusicBrainz background.
3. **Tab Studio (`/tab`) & Journal (`/journal`)**: Inspect and re-time guitar tabs and review saved analyses stored in SQLite.
4. **Ask Versic — Bounded Agentic AI (`/ask` & inline in `/song`)**: A tool-using agent inspects the analysed recording via 9 read-only tools, retrieves music theory and song context via BM25, verifies every claim against real tool evidence, and exposes its full decision trace.

---

## Agentic AI Architecture

Versic separates **signal perception** (audio transcription and theory analysis) from **agentic reasoning** (`backend/agent.py`):

- **Bounded ReAct-style Loop (`MAX_STEPS = 5`)**: When `GEMINI_API_KEY` or `OPENAI_API_KEY` is configured, the LLM iteratively selects read-only tools, observes sanitized tool output (`<<DATA ... DATA>>`), and synthesizes a structured JSON answer (`observed`, `inferred`, `suggestions`, `limitations`).
- **9 Read-Only, Schema-Validated Tools**:
  - `get_analysis_summary` — overall key, scale, tempo, chord progression, tab overview, and warnings
  - `inspect_segment(start_s, end_s)` — notes (with IDs, times, string/fret) and active chords in a bounded window (`<= 30 s`)
  - `find_note(name)` — all occurrences and fretboard positions of a note or pitch class
  - `compare_key_hypotheses` — candidate key correlations and relative major/minor ambiguity
  - `inspect_chords` — chord progression, Roman numerals, top chord shares, and timeline
  - `inspect_tab` — tuning, BPM, measure count, fret range, string counts, and opening measures
  - `inspect_technique` — busiest 2-second burst, largest fret jumps, string skips, and out-of-scale notes
  - `get_song_context` — song metadata, Wikipedia summaries, and production analytics (harmonic/percussive ratio, brightness, dynamic range)
  - `retrieve_theory(query)` — BM25 search over `knowledge/*.md` plus per-song context chunks
- **Grounding Validator & Self-Repair**: `validate_answer()` checks that every `observed` claim cites actual note IDs returned by a tool (or a tool actually called) and every `inferred` claim cites a called tool or retrieved source. Unverified answers are rejected once for LLM self-repair, then safely replaced by the deterministic `offline-policy` fallback.
- **Zero-Key Offline Policy**: Without an API key, `offline_plan()` and `offline_answer()` deterministically select tools, execute them, and produce a validated answer with the full decision trace.

API routes: `GET /health`, `POST /demo/seed`, `POST /analyze`, `POST /song/analyze`, `GET /analyses`, `GET /analysis/{id}`, `POST /analysis/{id}/tab`, `POST /ask`, `POST /agent`.

---

## Run locally

Requires **Python 3.11** (newer versions such as 3.14 fail to install some pinned packages like TensorFlow 2.15) and **Node.js 20.9 or newer**.

### 1. Backend (Terminal 1)

```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1          # macOS/Linux: source .venv/bin/activate
python -m pip install -r requirements.txt
copy .env.example .env               # macOS/Linux: cp .env.example .env
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

### 2. Frontend (Terminal 2)

```powershell
cd frontend
npm ci
copy .env.example .env.local         # macOS/Linux: cp .env.example .env.local
npm run dev
```

Open **http://localhost:3000**. Go to **Ask Versic** (`/ask`) and click **Load Sample Demos** to test the Agent immediately on a built-in guitar riff and song progression, or upload your own recording on **Practice** (`/analyse`) or **Song Analyser** (`/song`).

### 3. CLI Agent Demo (No server or API key required)

```bash
python -m scripts.demo_agent
```

---

## Environment variables

Copy `.env.example` to `.env` (backend) and `frontend/.env.example` to `frontend/.env.local`. **Never commit `.env`, `.env.local`, or personal API keys.** The backend automatically loads `.env` at startup without overriding shell/cloud environment variables.

| Variable | Purpose |
| --- | --- |
| `VERSIC_MODEL` | `crnn` or `basic_pitch` (`.env.example` defaults to `basic_pitch`; `crnn` falls back to Basic Pitch if no checkpoint is found). |
| `CRNN_CKPT` | Path to a trained `crnn_best.pt` (default `./models/crnn_best.pt`). |
| `GEMINI_API_KEY` / `OPENAI_API_KEY` | Optional. Enables LLM reasoning in Ask Versic. Without either key, the agent runs in validated `offline-policy` mode. |
| `GEMINI_MODEL` / `OPENAI_MODEL` | Optional model names (defaults: `gemini-2.5-flash`, `gpt-4o-mini`). |
| `VERSIC_DB` | Optional path to the SQLite database file (default `./data/versic.db`). |
| `FRONTEND_ORIGINS` | Comma-separated browser origins allowed by CORS (e.g. `http://localhost:3000` or your deployed Vercel URL). |
| `NEXT_PUBLIC_API_URL` | API base URL used by the frontend (default `http://127.0.0.1:8000`). |

---

## Deployment

- **Backend (Render)**: Deploy using [`render.yaml`](render.yaml) (`uvicorn backend.main:app --host 0.0.0.0 --port $PORT`, health check `/health`). Set `FRONTEND_ORIGINS` to your deployed frontend URL and optionally add `GEMINI_API_KEY` or `OPENAI_API_KEY` in Render's Environment settings.
- **Frontend (Vercel)**: Import `frontend/` as the root directory on Vercel, set `NEXT_PUBLIC_API_URL` to your Render backend URL, and deploy (`npm run build`).
- **Live Deployment Link**: *(Add your deployed Vercel/Render URL here after deploying)*

---

## Tests & Build Verification

```bash
python -m pytest -q
cd frontend && npm run build
```

---

## CRNN Model & Results

Audio is resampled to mono 22,050 Hz and converted to a constant-Q spectrogram (147 bins, 3 per semitone, E2 to E6, hop 512). Three convolutional layers and a two-layer bidirectional GRU feed onset and frame heads (onset threshold 0.5, frame threshold 0.4, minimum length 60 ms). Evaluated on 26 unseen files from player P2 in the Guitar-TECHS dataset:

| Reference notes | Predicted | Correct | Precision | Recall | F1 |
| --- | --- | --- | --- | --- | --- |
| 6,716 | 6,639 | 6,498 | 0.979 | 0.968 | 0.973 |

---

## Limitations

- Automatic transcription models (CRNN and Basic Pitch) were trained/evaluated primarily on clean guitar audio and may introduce pitch or timing errors on dense mixes.
- SQLite storage is intended for single-instance/demo usage rather than multi-tenant cloud persistence.
- Song identification depends on external services (`shazamio` / metadata lookup) and may not recognize every recording.
- Tabs and practice suggestions are generated automatically and should be verified by ear.

## Data and credits

- Guitar-TECHS dataset: Pedroza et al., arXiv:2501.03720; Zenodo record 14963133 (CC BY 4.0).
- Basic Pitch (Spotify): Bittner et al., ICASSP 2022.
- Libraries: PyTorch, librosa, pretty_midi, FastAPI, Next.js.
