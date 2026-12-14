# Versic

Versic turns a guitar recording into notes, a key and scale, a playable tab, and answers to questions about what was played.

**Author:** Hariniy Gunaseelan (PRN 230200014), Sai University, Chennai
**Course:** Mini Project (CDS 421)
**Faculty guide:** Dr. Ashok Chandrasekaran

## What it does

1. Upload a guitar recording (WAV, MP3, FLAC or OGG).
2. A CRNN trained on guitar data transcribes it into notes. If no trained model is available, the pretrained Basic Pitch model is used as a fallback.
3. Versic estimates the key, scale, tempo and chroma, and builds a chord-aware guitar tab.
4. Ask Versic answers questions using a small music-theory library and quotes numbers from your own analysis.
5. The Song Analyser identifies a track and fetches background information.

Pages: Home, Analyse, Tab Studio, Journal, Ask Versic, Song Analyser.

## Architecture

- **Frontend:** Next.js 16, React 19, TypeScript (`frontend/`)
- **Backend:** Python 3.11, FastAPI, SQLite (`backend/`)
- **Transcription:** custom CRNN in PyTorch (`crnn/`, `backend/crnn_infer.py`), with a Basic Pitch fallback (`backend/transcribe.py`)
- **Analysis:** key, scale, tempo and chroma (`backend/theory.py`); chord-aware string and fret placement (`backend/fretting.py`, `backend/tabdata.py`)
- **Retrieval:** BM25 over the markdown library in `knowledge/` (`backend/rag.py`)

API routes: `GET /health`, `POST /analyze`, `POST /song/analyze`, `GET /analyses`, `GET /analysis/{id}`, `POST /analysis/{id}/tab`, `POST /ask`.

### How the CRNN works

Audio is resampled to mono 22,050 Hz and converted to a constant-Q spectrogram (147 bins, 3 per semitone, E2 to E6, hop 512). Three convolutional layers and a two-layer bidirectional GRU feed two output heads: one predicts whether each of 49 pitches is sounding, the other whether a note starts. The outputs are decoded into notes (onset threshold 0.5, frame threshold 0.4, minimum length 60 ms).

## Run locally

Requires **Python 3.11** (newer versions such as 3.14 fail to install some pinned packages) and **Node.js 20.9 or newer**.

Backend:

```bash
python3.11 -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
cp .env.example .env               # Windows: copy .env.example .env
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

Frontend (second terminal):

```bash
cd frontend
npm ci
cp .env.example .env.local         # Windows: copy .env.example .env.local
npm run dev
```

Open http://localhost:3000. The frontend runs on port **3000** and the API on port **8000**. `FRONTEND_ORIGINS` must be the frontend's address (`http://localhost:3000`), not the API's.

Upload a recording on **Analyse**, then open **Tab Studio** or **Ask Versic** for that analysis.

## Environment variables

Copy `.env.example` and set values locally. Never commit `.env`, `.env.local` or API keys.

| Variable | Purpose |
| --- | --- |
| `VERSIC_MODEL` | `crnn` or `basic_pitch`. Defaults to `crnn`, with an automatic Basic Pitch fallback if no checkpoint is found. |
| `CRNN_CKPT` | Path to a trained `crnn_best.pt` (default `~/versic3/models/crnn_best.pt`). |
| `GEMINI_API_KEY` / `OPENAI_API_KEY` | Optional. Lets Ask Versic phrase its answers with a language model. Without a key, answers are built directly from the retrieved passages and your analysis. |
| `GEMINI_MODEL` / `OPENAI_MODEL` | Optional model names. |
| `VERSIC_DB` | Optional path to the SQLite file. |
| `FRONTEND_ORIGINS` | Comma-separated browser origins allowed by CORS. |
| `NEXT_PUBLIC_API_URL` | API base URL used by the frontend (default `http://127.0.0.1:8000`). |

`GET /health` reports which transcriber is active and whether the Basic Pitch fallback is in use.

## Using the trained CRNN

The checkpoint is not stored in this repository (model weights and datasets are git-ignored). To use your own trained model, copy `crnn_best.pt` to the default path or set `CRNN_CKPT`, set `VERSIC_MODEL=crnn`, restart the backend, and check that `/health` shows `crnn` as the active transcriber. Without a checkpoint the app uses Basic Pitch.

## Retraining the CRNN

Open `notebooks/versic3_crnn_colab.ipynb` in Google Colab, choose a T4 GPU runtime, and run the cells in order. The notebook downloads the Guitar-TECHS dataset (Zenodo record 14963133, CC BY 4.0), preprocesses it, trains on player P1 (single notes and scales), and evaluates once on player P2, who is never used for training. Checkpoints and logs are saved to Google Drive.

Command-line equivalent (from the repo root, with the data in `datasets/`):

```bash
python -m crnn.preprocess --data datasets --out features
python -m crnn.train --features features --train-players P1 --steps 4000 --out models
python -m crnn.evaluate --ckpt models/crnn_best.pt --features features --players P2
```

## Results

The CRNN was trained on player P1 and tested on 26 files from player P2, who was not seen in training. A note counts as correct when the pitch matches and the onset is within 50 ms. Note end times are not scored.

| Reference notes | Predicted | Correct | Precision | Recall | F1 |
| --- | --- | --- | --- | --- | --- |
| 6,716 | 6,639 | 6,498 | 0.979 | 0.968 | 0.973 |

The two lowest-scoring files were G scales (F1 0.823 and 0.819).

## Tests

```bash
python -m pytest -q
```

The frontend production build can be checked with `cd frontend && npm run build`.

## Limitations

- The model was trained and tested on single notes and scales from two players in one studio setup. Chords, phone recordings, other guitars and other rooms have not been evaluated, and chords are expected to be the weakest case.
- Only note pitch and onset are scored. Note lengths and the string and fret choices are not evaluated.
- The Basic Pitch fallback has not been measured and depends on specific TensorFlow and Keras versions.
- The SQLite history is local storage, not a durable multi-user database.
- A public deployment was not completed. The application runs locally.
- Song identification depends on external services and may not recognise every recording.
- Tabs are generated automatically, so check them by ear.

## Data and credits

- Guitar-TECHS dataset: Pedroza et al., arXiv:2501.03720; Zenodo record 14963133 (CC BY 4.0).
- Basic Pitch (Spotify): Bittner et al., ICASSP 2022.
- Libraries: PyTorch, librosa, pretty_midi, FastAPI, Next.js.
