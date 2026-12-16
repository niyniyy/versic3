# Versic Agentic AI — Demonstration Guide


1. Start the backend (`uvicorn backend.main:app --reload --host 127.0.0.1 --port 8000`) and frontend (`cd frontend && npm run dev`).
2. Optional: Add `GEMINI_API_KEY` or `OPENAI_API_KEY` to `.env` if you want to show `llm` mode, or leave it blank to demonstrate deterministic `offline-policy` mode (or show both!).
3. Open **http://localhost:3000/ask**.

## Suggested Demo Flow



### Loading Data & Tool Selection (0:45 – 1:45)
- Click **Load Sample Demos** (or show a recording you analysed on `/analyse` or `/song`).
- Select the **Demo A Minor Riff** (`[practice]`).
- Click **"Where is C4 played on the guitar?"** and then **"What should I practice to improve my technique here?"**.
- Open the **Agent Decision & Tool Trace**:
  - Highlight each step's **Decision** reason, tool name (`get_analysis_summary`, `find_note`, `inspect_technique`, `retrieve_theory`), arguments, and JSON tool results.
  - Point out the **Evidence Verified** badge and note ID tags (`#1`, `#5`) under **Observed**, plus **Suggestions** and **Limitations**.

### Song Analysis & Chord/Context Tools (1:45 – 2:45)
- Switch the dropdown to **Demo Indie Progression** (`[song]`) or open `/song?id=...`.
- Ask **"What chord progression is in this song?"** and **"Tell me about this song and its audio analytics."**.
- Show `inspect_chords` (returning `Am -> F -> C -> G` and Roman numerals `i - bVI - bIII - bVII`) and `get_song_context` (harmonic/percussive ratio, brightness, dynamic range).

### Guardrails & CLI Verification (2:45 – 3:45)
- Briefly show `backend/agent.py` or run `python -m scripts.demo_agent` and `python -m pytest -q` in the terminal to prove:
  - Unknown tools and out-of-bounds segments are refused (`ToolError`).
  - Fabricated note IDs are caught by `validate_answer()` and trigger self-repair / deterministic fallback.
  - All 72 tests pass cleanly with zero API keys committed to Git.
