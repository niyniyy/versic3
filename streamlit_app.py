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


def main():
    st.set_page_config(page_title="Versic | Guitar Analysis", page_icon="🎸")
    st.title("Versic — Guitar Practice Analysis")
    st.write("Upload a short guitar recording to estimate its notes, key, scale, tempo, and playable tab.")
    st.caption("This demo focuses on the final-year music-analysis project. Agentic RAG coursework modules remain in the repository but are not part of this deployment.")

    checkpoint = Path(os.getenv(
        "VERSIC_CRNN_CKPT",
        str(Path.home() / "versic3" / "models" / "crnn_best.pt"),
    ))
    models = ["Basic Pitch"]
    if checkpoint.is_file():
        models.append("CRNN (trained model)")
    else:
        st.info("The trained CRNN checkpoint is not available in this deployment. Basic Pitch will be used.")

    with st.form("analysis_form"):
        uploaded_file = st.file_uploader(
            "Audio file (WAV, MP3, FLAC, or OGG; max 40 MB)",
            type=["wav", "mp3", "flac", "ogg"],
        )
        tuning_label = st.selectbox("Guitar tuning", list(TUNINGS))
        model = st.selectbox("Transcription model", models)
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
    if not result:
        return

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


if __name__ == "__main__":
    main()
