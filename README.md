# Versic

Versic analyzes guitar recordings and can answer questions grounded in the analysis and a small music-theory library. This repository contains work from two related projects: the earlier music-analysis project and the newer Agentic AI coursework. The latter adds a bounded, evidence-checked tool-using agent; it does not claim ownership of the reused transcription and RAG foundations.

## What is reused vs. new

- **Reused from the earlier music-analysis project:** guitar transcription/model code in `crnn/` and `backend/transcribe.py`, music theory and tab generation, the Next.js interface, FastAPI service, and BM25 retrieval in `backend/rag.py`.
- **Agentic AI coursework:** `backend/agent.py`, its read-only tools, tool-selection loop, output grounding checks, repair/fallback behavior, tool trace, and tests. The agent can use an LLM when configured, or the deterministic offline policy without a key.

## Run locally

Use Python 3.11 (also recorded in `.python-version`) and Node.js 20.9 or newer (the frontend is pinned to Node 22 in `frontend/.nvmrc`).

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
set -a && . ./.env && set +a
uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000
```

In another terminal:

```bash
cd frontend
npm ci
cp .env.example .env.local
npm run dev
```

Open `http://localhost:3000`. Upload a WAV, MP3, FLAC, or OGG on **Analyse**, then open **Ask Versic** and select that analysis to use the agent and inspect its trace. The agent works without an API key in `offline-policy` mode. Set `GEMINI_API_KEY` or `OPENAI_API_KEY` in the backend environment to enable model-driven tool selection.

For a **small-dependency, agent-only deployment** that avoids installing audio/CRNN packages, choose `agent_demo/app.py` as the Streamlit Community Cloud app file. Its `agent_demo/requirements.txt` contains only the Streamlit, NumPy, and HTTP client requirements. It uses a clearly labelled synthetic sample and does not provide audio transcription.

The full music-analysis Streamlit entry point is `streamlit run streamlit_app.py`; it uses the root `requirements.txt` and therefore installs the heavier audio/ML dependencies. Use this only when deploying the full audio app, not for the quick agent demo.

## Tests and agent demo

```bash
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

`/health` reports the active transcriber and whether Basic Pitch is being used as a fallback. The checked-in `render.yaml` selects Basic Pitch because no CRNN checkpoint is present in this repository. To use a newly trained checkpoint, place the file on the backend host's persistent storage, set `VERSIC_MODEL=crnn` and `CRNN_CKPT` to its absolute path, and restart the backend. Do not commit the checkpoint or upload it to an ephemeral deployment filesystem.

## Retrain the CRNN on Colab

Open [`notebooks/versic3_crnn_colab.ipynb`](notebooks/versic3_crnn_colab.ipynb) in Google Colab, select a T4 GPU runtime, and run each cell in order. The notebook verifies 52 Guitar-TECHS audio/MIDI pairs, preprocesses the data, runs a P1-only smoke test and 4,000-step training, then evaluates the held-out P2 set once. Checkpoints and logs are saved to `MyDrive/versic3_models`; the notebook has separate optional cells to download each artifact or upload the checkpoint directly from Drive to a private Hugging Face model repo.

The app's default local checkpoint path is `~/versic3/models/crnn_best.pt`. For a local checkout, copy the downloaded checkpoint to that path, or set `CRNN_CKPT` to wherever you saved it. For a cloud app without model storage, use the notebook's optional private Hugging Face upload cell, then set `CRNN_REPO_ID=yourname/versic3-crnn`, `HF_TOKEN` (a read token), and `VERSIC_MODEL=crnn` in the hosting platform's secret settings. Streamlit downloads and caches the model on first analysis; `/health` reports that the remote model is configured. Keep the repo private and never put the Hugging Face token in Git or a `NEXT_PUBLIC_*` variable.

### Streamlit Community Cloud + private checkpoint

1. In Streamlit Community Cloud, deploy this repo's `main` branch with `streamlit_app.py` as the app file. The dependency install and app run happen on Streamlit's hosted machine, not your local device.
2. In Google Colab, run the notebook's optional private Hugging Face upload cells. Create/enter a Hugging Face **write** token only in the hidden prompt; the notebook creates a private model repo and uploads the checkpoint directly from Drive.
3. In Hugging Face, create a separate **read** token scoped to that private model repo. In the Streamlit app settings, open **Secrets** and add:

   ```toml
   VERSIC_MODEL = "crnn"
   CRNN_REPO_ID = "your-huggingface-name/versic3-crnn"
   CRNN_FILENAME = "crnn_best.pt"
   HF_TOKEN = "hf_your_read_token"
   ```

4. Reboot/redeploy the Streamlit app. It should show the CRNN option; choose it for analysis. The first transcription downloads/caches the checkpoint from Hugging Face. Never add the token or checkpoint to GitHub. If the private repo or token is unavailable, the configured model download reports an error; remove `VERSIC_MODEL` or set it to `basic_pitch` to use the fallback.

### Deploy the lightweight agent demo now

1. In Streamlit Community Cloud, choose **Create app** and authorize the GitHub repo if prompted.
2. Select repository `niyniyy/versic3`, branch `main`, and app file `agent_demo/app.py`.
3. Click **Deploy**. Streamlit installs the small dependency list from `agent_demo/requirements.txt`; your local disk and the CRNN checkpoint are not needed.
4. Ask a question using the synthetic example. It should report `offline-policy` without an LLM key and show its tool trace. This deploys the Agentic AI coursework demonstration only; it does not transcribe uploaded audio.

For model-driven answers, add `GEMINI_API_KEY` or `OPENAI_API_KEY` under Streamlit app **Settings → Secrets**, then reboot. Never commit secrets.

## Deployment

The app is prepared for a separate FastAPI backend and Next.js frontend deployment:

1. Deploy the repository's `render.yaml` as a Render Blueprint. Set `FRONTEND_ORIGINS` to the exact Vercel site origin. Add at most one LLM key in the Render environment if desired.
2. Import this repository into Vercel with the **Root Directory** set to `frontend`. Set `NEXT_PUBLIC_API_URL` to the Render service URL (no trailing slash), then redeploy.
3. Check `https://<your-render-service>/health`, then test upload and agent trace from the Vercel site.

**Deployment links:** not deployed yet. This session has no Render/Vercel credentials, so no public service URLs can be created or verified here. Render's free local filesystem is ephemeral: uploaded temp files are deleted after processing, and SQLite analysis history may be lost on redeploy or instance replacement. Use persistent storage/a managed database if history must survive.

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
