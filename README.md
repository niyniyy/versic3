# Versic

Versic analyzes guitar recordings and can answer questions grounded in the analysis and a small music-theory library. This repository contains work from two related projects: the earlier music-analysis project and the newer Agentic AI coursework. The latter adds a bounded, evidence-checked tool-using agent; it does not claim ownership of the reused transcription and RAG foundations.

## What is reused vs. new

- **Reused from the earlier music-analysis project:** guitar transcription/model code in `crnn/` and `backend/transcribe.py`, music theory and tab generation, the Next.js interface, FastAPI service, and BM25 retrieval in `backend/rag.py`.
- **Agentic AI coursework:** `backend/agent.py`, its read-only tools, tool-selection loop, output grounding checks, repair/fallback behavior, tool trace, and tests. The agent can use an LLM when configured, or the deterministic offline policy without a key.

## Run locally

Use Python 3.11 (also recorded in `.python-version`) and Node.js 20.9 or newer (the frontend is pinned to Node 22 in `frontend/.nvmrc`). The default backend dependencies use Basic Pitch; TensorFlow and Keras are pinned to compatible versions. The larger PyTorch and Hugging Face packages for the custom CRNN are optional.

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
set -a && . ./.env && set +a
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

On Windows, activate with `.venv\\Scripts\\Activate.ps1` in PowerShell instead of the `source` command. If you want to run the custom CRNN locally, install its additional dependencies with `python -m pip install -r requirements-crnn.txt`. For CPU-only CRNN inference, install the CPU PyTorch wheel appropriate for your platform. If this environment predates the pinned versions, recreate it or reinstall from `requirements.txt`; do not upgrade TensorFlow and Keras independently.

In another terminal:

```bash
cd frontend
npm ci
cp .env.example .env.local
npm run dev
```

Open `http://localhost:3000`. Upload a WAV, MP3, FLAC, or OGG on **Analyse**, then open **Ask Versic** and select that analysis to use the agent and inspect its trace. The agent works without an API key in `offline-policy` mode. Set `GEMINI_API_KEY` or `OPENAI_API_KEY` in the backend environment to enable model-driven tool selection.

## Tests and agent demo

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m scripts.demo_agent
```

The demo runs the same agent on a small synthetic example and prints its mode, tool calls, and response. With no LLM key it demonstrates the offline policy; it is not evidence of a real-LLM run.

## Environment variables

Copy `.env.example` for local backend settings. Never commit `.env`, `.env.local`, or API keys.

| Variable | Purpose |
| --- | --- |
| `GEMINI_API_KEY` | Optional Gemini key for model-driven agent responses. |
| `OPENAI_API_KEY` | Optional OpenAI key; used if no Gemini key is set. |
| `GEMINI_MODEL` / `OPENAI_MODEL` | Optional model names; defaults are set in `backend/rag.py`. |
| `VERSIC_MODEL` | `crnn` or `basic_pitch`. Defaults to CRNN, with automatic Basic Pitch fallback if its checkpoint is absent. |
| `CRNN_CKPT` | Path to a locally supplied `crnn_best.pt`; defaults to `~/versic3/models/crnn_best.pt`. The legacy `VERSIC_CRNN_CKPT` is accepted if `CRNN_CKPT` is unset. |
| `CRNN_REPO_ID` | Optional Hugging Face model repo ID, such as `yourname/versic3-crnn`; use for a private cloud-hosted checkpoint instead of copying the file onto the app host. |
| `CRNN_FILENAME` | Filename inside the Hugging Face model repo; defaults to `crnn_best.pt`. |
| `HF_TOKEN` | Optional Hugging Face read token for downloading a private model. Store it only in the deployment platform's secret settings. |
| `VERSIC_DB` | Optional SQLite path. Hosted local disks may be ephemeral. |
| `FRONTEND_ORIGINS` | Comma-separated allowed browser origins for FastAPI CORS. |
| `NEXT_PUBLIC_API_URL` | FastAPI base URL used by the Next.js frontend; set in `frontend/.env.local` locally and in Vercel for production. |

`/health` reports the active transcriber and whether Basic Pitch is being used as a fallback. The checked-in `render.yaml` selects Basic Pitch because no CRNN checkpoint is present in this repository. To use a newly trained checkpoint, install the optional CRNN dependencies, set `VERSIC_MODEL=crnn` and configure `CRNN_CKPT` or the Hugging Face repo variables. Do not commit the checkpoint or upload it to an ephemeral deployment filesystem.

## Retrain the CRNN on Colab

Open [`notebooks/versic3_crnn_colab.ipynb`](notebooks/versic3_crnn_colab.ipynb) in Google Colab, select a T4 GPU runtime, and run each cell in order. The notebook verifies 52 Guitar-TECHS audio/MIDI pairs, preprocesses the data, runs a P1-only smoke test and 4,000-step training, then evaluates the held-out P2 set once. Checkpoints and logs are saved to `MyDrive/versic3_models`; the notebook has separate optional cells to download each artifact or upload the checkpoint directly from Drive to a private Hugging Face model repo.

## Deployment

The **complete application** is the Next.js frontend in `frontend/` and the FastAPI/music-analysis/agent backend in `backend/`. Deploy these as separate services.

1. **Backend on Render:** sign in to Render, choose **New → Blueprint**, and connect this GitHub repo on `main`. Render reads `render.yaml`, installs the default Basic Pitch dependencies without PyTorch, and starts `backend.main`. Copy the backend URL when it finishes deploying.
2. **Frontend on Vercel:** import the same repo, set **Root Directory** to `frontend`, choose Next.js, and add `NEXT_PUBLIC_API_URL` equal to the Render backend URL (no trailing slash). Deploy and copy the frontend URL.
3. In Render's backend environment settings, set `FRONTEND_ORIGINS` to the exact Vercel origin (for example `https://versic3.vercel.app`, no path or trailing slash), then restart/redeploy the backend.
4. **Use your trained model:** upload the Colab checkpoint directly from Drive to a private Hugging Face model repo using the notebook's optional upload cell. To run CRNN on Render, change the Render build command to install CPU-only PyTorch and `requirements-crnn.txt`; set `VERSIC_MODEL=crnn`, `CRNN_REPO_ID=yourname/versic3-crnn`, `CRNN_FILENAME=crnn_best.pt`, and `HF_TOKEN` in Render's environment settings. Redeploy and confirm `/health` reports `transcriber.active` as `crnn`. Until then, the default deployment uses Basic Pitch and avoids the large PyTorch package.
5. Open the Vercel site, analyze a recording from **Analyse** or **Song Analyser**, then open **Ask Versic** and select that analysis to see the agent response and trace.

Add `GEMINI_API_KEY` or `OPENAI_API_KEY` only in Render's backend secrets if you want LLM-backed agent decisions; the agent works without them using its offline policy. Never expose backend secrets in Vercel `NEXT_PUBLIC_*` variables or GitHub.

**Deployment status:** not deployed yet; deployment requires signing into Render and Vercel and connecting this repo. I cannot authenticate to those accounts for you. Render's free filesystem is ephemeral: temporary uploads are removed and SQLite analysis history can disappear after restarts/redeploys. Audio transcription is CPU/memory intensive, and free instances may sleep or hit resource limits; use an appropriate instance size for a reliable live demo.

## Known limitations and evaluation

- There is no `crnn_best.pt` or Guitar-TECHS dataset in this repository. Do not claim the custom CRNN runs in deployment. The API falls back to Basic Pitch and reports that in `/health`.
- Basic Pitch's real-audio behavior and the deployed runtime still need an end-to-end check with a representative recording.
- **Earlier lost run only:** frame F1 0.942 and onset F1 0.778 were measured on a held-out slice of P1. They are not results from the Colab retraining and are not cross-player performance.
- **Colab retraining:** record the new P1 validation values from `train_log.csv` separately from the P2 held-out results in `crnn_results.csv` and the evaluator's `ALL:` line. No new P2 metrics are available until the notebook is run. Do not use P2 to tune thresholds or training.
- Cross-player performance must be reported exactly as the new P2 evaluation produces it, even if weak. Chord detection is the weakest analysis case.
- Agent tests cover scripted LLM behavior and offline policy. A real-LLM test with three questions has not been run in this environment because no Gemini/OpenAI key is available. Report each question's mode and trace only after running it with your own key; explain any fallback validation error rather than weakening the validator.
- The SQLite database is local storage, not a durable multi-user database. The song-identification flow depends on external services and may not recognize every recording.

## Submission artifacts

Run `python -m scripts.demo_agent` for a terminal demonstration. Record the deployed browser workflow yourself after configuring the hosting URLs and (if needed) an LLM key. To create a source ZIP without local secrets, datasets, model weights, or frontend build artifacts:

```bash
git archive --format=zip --output=versic3-submission.zip HEAD
```

The archive contains tracked source only; it will not include an untracked model, dataset, `.env`, `node_modules`, or generated database.
