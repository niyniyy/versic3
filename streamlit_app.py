import os
import tempfile
from pathlib import Path

import streamlit as st

from backend.checks import UploadError, check_upload
from backend.pipeline import run

MAX_BYTES = 40 * 1024 * 1024
TUNINGS = {
    "Standard": "standard",
    "Drop D": "dropd",
    "Half-step down": "halfdown",
}
SAMPLE_ANALYSIS = {
    "instrument": "guitar",
    "duration_s": 4.0,
    "warnings": [],
    "notes": [
        {"id": i, "name": name, "pitch_midi": pitch, "start_s": i * 0.5,
         "end_s": i * 0.5 + 0.4, "confidence": 0.9, "string": 3, "fret": 2}
        for i, (name, pitch) in enumerate(
            [("A3", 57), ("C4", 60), ("D4", 62), ("E4", 64),
             ("D4", 62), ("C4", 60), ("A3", 57), ("E3", 52)]
        )
    ],
    "key": {
        "tonic": "A", "mode": "minor", "score": 0.91, "ambiguous": False,
        "alternatives": [{"tonic": "C", "mode": "major", "score": 0.80}],
    },
    "scale": {
        "tonic": "A", "name": "A minor pentatonic", "coverage": 1.0, "unused": [],
    },
    "tempo": {"bpm": 100},
}


def get_transcriber(model: str):
    if model == "Basic Pitch":
        from backend.transcribe import transcribe
    else:
        from backend.crnn_infer import transcribe
    return transcribe


def render_tab(tab: dict) -> str:
    names = tab["tuning"]["names"]
    lines = []
    for string in reversed(range(len(names))):
        label = names[string].rstrip("0123456789").ljust(2)
        line = f"{label}|"
        for measure in tab["measures"]:
            cells = ["--"] * tab["steps_per_bar"]
            for event in measure["events"]:
                if event["string"] == string:
                    cells[event["step"]] = str(event["fret"]).ljust(2, "-")
            line += "".join(cells) + "|"
        lines.append(line)
    return "\n".join(lines)


def analyze(uploaded_file, tuning: str, model: str) -> dict:
    data = uploaded_file.getvalue()
    extension = check_upload(uploaded_file.name, data, MAX_BYTES)
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=f".{extension}", delete=False) as temp:
            temp.write(data)
            temp_path = Path(temp.name)
        return run(
            str(temp_path),
            get_transcriber(model),
            instrument="guitar",
            tuning_id=tuning,
            title=uploaded_file.name,
        )
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


@st.cache_resource
def get_rag_index():
    from backend.rag import BM25, load_chunks
    return BM25(load_chunks())


def get_agent_llm():
    load_app_secrets()
    from backend.rag import env_llm

    return env_llm()


def load_app_secrets():
    from streamlit.errors import StreamlitSecretNotFoundError

    try:
        names = (
            "GEMINI_API_KEY", "GEMINI_MODEL", "OPENAI_API_KEY", "OPENAI_MODEL",
            "CRNN_CKPT", "VERSIC_CRNN_CKPT", "CRNN_REPO_ID", "CRNN_FILENAME",
            "HF_TOKEN", "VERSIC_MODEL",
        )
        for name in names:
            if name not in os.environ:
                value = st.secrets.get(name)
                if value:
                    os.environ[name] = str(value)
    except StreamlitSecretNotFoundError:
        return


def main():
    load_app_secrets()
    st.set_page_config(page_title="Versic | Guitar Analysis", page_icon="🎸")
    st.title("Versic — Guitar Practice Analysis")
    st.write("Upload a short guitar recording to estimate its notes, key, scale, tempo, and playable tab.")
    st.caption("This demo focuses on the final-year music-analysis project. Agentic RAG coursework modules remain in the repository but are not part of this deployment.")

    checkpoint = Path(os.getenv(
        "CRNN_CKPT",
        os.getenv("VERSIC_CRNN_CKPT", str(Path.home() / "versic3" / "models" / "crnn_best.pt")),
    ))
    remote_checkpoint = bool(os.getenv("CRNN_REPO_ID"))
    models = ["Basic Pitch"]
    if checkpoint.is_file() or remote_checkpoint:
        models.append("CRNN (trained model)")
    else:
        st.info("No CRNN checkpoint is configured. Basic Pitch will be used.")

    with st.form("analysis_form"):
        uploaded_file = st.file_uploader(
            "Audio file (WAV, MP3, FLAC, or OGG; max 40 MB)",
            type=["wav", "mp3", "flac", "ogg"],
        )
        tuning_label = st.selectbox("Guitar tuning", list(TUNINGS))
        preferred = os.getenv("VERSIC_MODEL", "basic_pitch").strip().lower()
        default_model = "CRNN (trained model)" if preferred == "crnn" and len(models) > 1 else "Basic Pitch"
        model = st.selectbox("Transcription model", models, index=models.index(default_model))
        submitted = st.form_submit_button("Analyze recording", type="primary")

    if submitted:
        st.session_state.pop("analysis_result", None)
        if uploaded_file is None:
            st.error("Choose an audio file first.")
        else:
            try:
                with st.spinner("Transcribing and analyzing the recording..."):
                    st.session_state["analysis_result"] = analyze(
                        uploaded_file, TUNINGS[tuning_label], model
                    )
            except UploadError as error:
                st.error(error.message)
            except (ImportError, RuntimeError, OSError) as error:
                st.error(f"Analysis could not run: {error}")

    result = st.session_state.get("analysis_result")
    if result:
        key = result.get("key")
        scale = result.get("scale")
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Key", f"{key['tonic']} {key['mode']}" if key else "Unknown")
        col2.metric("Scale", scale["name"] if scale else "Unknown")
        col3.metric("Tempo", f"{result['tempo']['bpm']} BPM" if result.get("tempo") else "—")
        col4.metric("Notes detected", len(result["notes"]))

        if key and key["ambiguous"]:
            st.caption("Key estimate is uncertain; the top two key matches are close.")
        for warning in result["warnings"]:
            st.warning(warning)

        if result["notes"]:
            st.subheader("Detected notes")
            st.dataframe(
                [
                    {
                        "Note": note["name"],
                        "Start (s)": note["start_s"],
                        "End (s)": note["end_s"],
                        "Confidence": note["confidence"],
                    }
                    for note in result["notes"]
                ],
                use_container_width=True,
                hide_index=True,
            )

        if result.get("tab"):
            st.subheader("Guitar tab")
            st.code(render_tab(result["tab"]), language="text")
            st.caption(
                f"{result['tab']['n_measures']} measures · "
                f"{result['tab']['n_events']} playable notes · "
                f"{result['tab']['tuning']['id']} tuning"
            )
        st.caption(f"Analysis time: {result['processing_s']} seconds")

    st.divider()
    st.header("Agentic RAG coursework demo")
    st.write("Ask about the recording or the music-theory library. The agent selects bounded tools, retrieves evidence, and validates its final answer.")
    has_analysis = result is not None
    context_options = ["Synthetic example (illustration only)"]
    if has_analysis:
        context_options.append("Most recent uploaded analysis")
    context_label = st.selectbox("Evidence context", context_options)
    if context_label == "Most recent uploaded analysis":
        analysis = result
    else:
        analysis = SAMPLE_ANALYSIS
        st.caption("The built-in example is synthetic; it is not the result of an audio recording.")

    with st.form("agent_form"):
        question = st.text_input(
            "Question",
            value="Why might this be A minor pentatonic?",
            max_chars=500,
        )
        ask_agent = st.form_submit_button("Ask the agent", type="primary")

    if ask_agent:
        if not question.strip():
            st.error("Enter a question for the agent.")
        else:
            from backend.agent import run_agent

            with st.spinner("Retrieving evidence and running agent tools..."):
                st.session_state["agent_result"] = run_agent(
                    question.strip(), analysis, get_rag_index(), get_agent_llm()
                )

    agent_result = st.session_state.get("agent_result")
    if agent_result:
        st.subheader("Grounded response")
        st.markdown(agent_result["text"])
        st.caption(
            f"Mode: {agent_result['mode']} · Tool calls: {agent_result['tool_calls']} · "
            f"Evidence validation: {'passed' if agent_result['validated'] else 'failed'}"
        )
        with st.expander("Agent tool trace"):
            st.json(agent_result["trace"])
    with st.expander("How this agent works"):
        st.write(
            "The agent can inspect a time segment, find a note, compare key hypotheses, "
            "retrieve music-theory passages, and summarize the analysis. It is limited to "
            "four tool calls per question and validates its claims against the returned evidence."
        )
        if not os.getenv("GEMINI_API_KEY") and not os.getenv("OPENAI_API_KEY"):
            st.info("No LLM API key is configured, so the deterministic offline tool-selection policy is used.")


if __name__ == "__main__":
    main()
