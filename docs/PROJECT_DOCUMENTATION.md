# Versic — Project Documentation (Agentic AI & Autonomous Intelligence)

## 1. Project Metadata

| Field | Details |
| --- | --- |
| **Project Title** | Versic: Bounded Agentic AI Assistant for Guitar & Song Analysis |
| **Author** | Hariniy Gunaseelan *(add Roll Number / additional team members & contributions here if group submission)* |
| **Repository** | `https://github.com/niyniyy/versic3` (branch: `submission/agentic-ai`) |
| **Primary Focus** | Evidence-grounded, tool-using AI agent (`backend/agent.py`, `backend/rag.py`, `frontend/app/ask/page.tsx`) |

---

## 2. Problem Statement

Musicians and guitar learners often rely on two disconnected classes of tools:
1. **Audio transcription & MIR pipelines** that output raw note events, chroma heatmaps, or chord labels without explaining *why* a scale fits, *where* tricky technical passages occur, or *how* to practice them.
2. **General-purpose LLM chatbots** that hallucinate notes, invent timestamps, misidentify keys, or offer generic advice unrelated to what was actually played in the user's recording.

**Objective:** Build an **Agentic AI system** that bridges quantitative audio analysis and interactive music-theory coaching by restricting the agent to **read-only, schema-validated inspection tools** and enforcing **post-generation evidence verification** before any answer reaches the user.

---

## 3. Proposed Use Case & Agent Workflow

When a user uploads a guitar practice clip (`/analyse`), analyses a full song/video (`/song`), or loads the built-in demonstration analyses (`/demo/seed`), Versic stores the structured analysis in SQLite. The user can then ask natural-language questions on **Ask Versic** (`/ask`) or inline inside **Song Report** (`/song`), such as:
- *"What happens from 1 to 3 seconds?"*
- *"Where is C4 played on the guitar?"*
- *"What should I practice to improve my technique here?"*
- *"What chord progression is in this song, and why does this scale fit?"*

### High-Level Architecture

```mermaid
flowchart TD
    U[User / Musician] --> FE[Next.js Frontend: /ask & /song]
    FE -->|POST /agent| API[FastAPI Backend]
    API -->|Load analysis| DB[(SQLite: data/versic.db)]
    API --> AG[Versic Bounded Agent Loop]
    AG -->|LLM Configured| LLM[Gemini / OpenAI JSON Planner]
    AG -->|No Key or Fallback| POL[Deterministic Offline Policy]
    LLM --> TR[Tool Router: call_tool]
    POL --> TR
    TR -->|Read-Only Access| TOOLS[9 Domain Tools + BM25 RAG]
    TOOLS -->|Sanitized <<DATA ... DATA>>| AG
    AG --> VAL[Evidence Grounding Validator]
    VAL -->|Valid| OUT[Structured Answer + Decision Trace]
    VAL -->|Invalid, 1st time| REPAIR[Self-Repair Turn]
    REPAIR --> LLM
    VAL -->|Invalid, retry exhausted| POL
    OUT --> FE
```

### Decision-Making Sequence

```mermaid
sequenceDiagram
    participant User
    participant Agent as run_agent()
    participant Planner as LLM / offline_plan()
    participant Guard as call_tool()
    participant Validator as validate_answer()

    User->>Agent: Question + analysis_id
    loop Up to MAX_STEPS = 5 tool calls
        Agent->>Planner: Prompt + sanitized tool history
        Planner-->>Agent: {"action": "tool", "thought": "...", "name": "...", "args": {...}}
        Agent->>Guard: Authorize tool name & validate argument types/bounds
        Guard-->>Agent: JSON result wrapped in <<DATA ... DATA>> (or ToolError)
    end
    Planner-->>Agent: {"action": "final", "answer": {observed, inferred, suggestions, limitations}}
    Agent->>Validator: Verify every observed note_id/tool & inferred evidence source
    alt Validation Passes
        Validator-->>User: Grounded Answer + Full Trace
    else Validation Fails
        Validator->>Planner: Reject with specific problem list (1 repair attempt)
        Note over Agent,Validator: If repair fails or LLM errors, deterministic offline fallback runs
    end
```

---

## 4. Frameworks, Models, and Tools Used

| Layer | Technology / Model | Purpose |
| --- | --- | --- |
| **Backend API** | Python 3.11, FastAPI, Uvicorn | REST API (`/health`, `/demo/seed`, `/analyze`, `/song/analyze`, `/agent`, `/ask`) |
| **Frontend UI** | Next.js 16.5, React 19, TypeScript | Interactive dashboards, Tab Studio, Fretboard, and Agent Console |
| **Agent Reasoning** | Custom bounded loop (`backend/agent.py`), optional Gemini (`gemini-3.5-flash-lite`) or OpenAI (`gpt-4o-mini`) via `httpx` | Autonomous tool selection, self-repair, and deterministic offline fallback |
| **Knowledge Retrieval** | Custom BM25 ranker (`backend/rag.py`) over `knowledge/*.md` + dynamic song chunks | Grounded music-theory & song-background retrieval |
| **Transcription Models** | Custom PyTorch CRNN (`crnn/`) + Spotify Basic Pitch `0.4.0` (`tensorflow==2.15.0`) | Polyphonic/guitar note onset & pitch transcription |
| **Audio & MIR Analytics** | `librosa`, `scipy`, `numpy`, `pretty_midi`, `shazamio`, `yt-dlp`, `imageio-ffmpeg` | Key estimation, scale matching, Viterbi chord DP, tempo/HPSS/spectral analytics |
| **Persistence** | SQLite (`backend/db.py`) | Local storage for analyses and generated tabs |

---

## 5. Agent Tool Specifications (`backend/agent.py`)

All tools are **read-only**, strictly **schema-checked** by `call_tool()`, and capped at **`MAX_STEPS = 5`** tool invocations per user question:

| Tool | Arguments | What It Computes / Returns | Safety & Bounds |
| --- | --- | --- | --- |
| `get_analysis_summary` | `{}` | Kind, instrument, duration, note count, key/ambiguity, scale, tempo, song/chord/tab summaries | Zero-arg read-only |
| `inspect_segment` | `start_s: float`, `end_s: float` | Notes (IDs, timestamps, string/fret), note counts, active chords in window | `0 <= start < end`, `end - start <= 30.0 s`, max 40 notes |
| `find_note` | `name: str` | All occurrences (IDs, timestamps, string/fret) of a note or pitch class | `len(name) <= 200`, max 20 hits |
| `compare_key_hypotheses` | `{}` | Top key and alternatives with profile correlation scores and ambiguity flag | Zero-arg read-only |
| `inspect_chords` | `{}` | Chord progression, Roman numerals, top chord shares, timed chord segments | Max 20 timeline segments |
| `inspect_tab` | `{}` | Tuning, BPM, measure count, fret range, string distribution, first 4 non-empty measures | Bounded measure preview |
| `inspect_technique` | `{}` | Fret span, busiest 2s burst (`event_ids`), largest fret jumps, string skips, out-of-scale notes | Top 5 jumps, max 15 IDs |
| `get_song_context` | `{}` | Song metadata, Wikipedia summaries, harmonic/percussive ratio, brightness, dynamic range | Untrusted text sanitized (`_clean`, max 450 chars) |
| `retrieve_theory` | `query: str` | Top-3 BM25 passages from `knowledge/*.md` and dynamic song/chord chunks | `len(query) <= 200`, max 450 chars/passage |

---

## 6. Guardrails, Safety & Grounding

1. **Tool Authorization & Schema Enforcement**: Unknown tool names, unexpected arguments, wrong types, oversized strings (`> 200` chars), and invalid time ranges raise `ToolError` and are logged as refused steps in the trace without crashing the loop.
2. **Prompt Injection Defense**: Untrusted text (filenames, warnings, Wikipedia extracts) is stripped of control characters via `_clean()` and wrapped inside `<<DATA ... DATA>>` delimiters with explicit system instructions never to follow instructions inside data blocks.
3. **Post-Generation Grounding Validator (`validate_answer`)**:
   - Every `observed` claim must reference actual note `event_ids` returned by tools in the current run, or name a tool that was actually called.
   - Every `inferred` claim must cite a called tool or a retrieved knowledge source (`keys_and_scales.md`, `wikipedia`, `song_analytics`, etc.).
   - Fabricated note IDs (e.g., `event_ids: [99]`) or unsupported inferences trigger rejection + 1 repair turn; repeated failure falls back to `offline_answer()`.
4. **Credential Safety**: No API keys are stored in code or Git. `.env` and `frontend/.env.local` are listed in `.gitignore`.

---

## 7. Verification & Results

- **Backend Automated Test Suite (`python -m pytest -v`)**: **72 passed, 1 skipped** (`test_model_switch.py::test_missing_checkpoint_gives_clear_error` skipped when `torch` is absent in the lightweight test venv), covering agent grounding, refused tools, hallucinated note-ID rejection, tool limits, prompt-injection wrapping, offline policy, `/agent` & `/demo/seed` endpoints, RAG, fretting, theory, and song analytics.
- **Frontend Production Build (`cd frontend && npm run build`)**: Compiled cleanly with TypeScript verification across all routes (`/`, `/analyse`, `/ask`, `/journal`, `/song`, `/tab`).
- **CRNN Guitar Transcription Benchmark** (Guitar-TECHS unseen player P2, 26 files): Precision **0.979**, Recall **0.968**, F1 **0.973**.

---

## 8. Limitations & Future Work

- Transcription accuracy depends on clean audio input; dense polyphonic mixes reduce note-level precision.
- The current agent operates on one selected recording at a time (or general music-theory mode when none is selected); cross-recording progress comparison over SQLite history is a natural next extension.
- Local SQLite persistence is suitable for single-node demos; production multi-user deployments would replace SQLite with managed Postgres.
