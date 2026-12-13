import os
import sys
from pathlib import Path

import streamlit as st

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.agent import run_agent
from backend.rag import BM25, env_llm, load_chunks
from scripts.demo_agent import ANALYSIS

st.set_page_config(page_title="Versic Agent Demo", page_icon="🎸")
st.title("Versic — Agentic RAG Demo")
st.write(
    "Ask about this illustrative guitar analysis. The agent chooses from read-only tools, "
    "retrieves theory passages, and checks its answer against returned evidence."
)
st.info("This is a synthetic example, not a transcription of your recording.")


@st.cache_resource
def get_index():
    return BM25(load_chunks())


def configure_optional_llm():
    from streamlit.errors import StreamlitSecretNotFoundError

    try:
        for name in ("GEMINI_API_KEY", "GEMINI_MODEL", "OPENAI_API_KEY", "OPENAI_MODEL"):
            if name not in os.environ:
                value = st.secrets.get(name)
                if value:
                    os.environ[name] = str(value)
    except StreamlitSecretNotFoundError:
        pass
    return env_llm()


with st.form("agent"):
    question = st.text_input(
        "Question",
        value="Why is this A minor pentatonic and not C major pentatonic?",
        max_chars=500,
    )
    submitted = st.form_submit_button("Ask the agent", type="primary")

if submitted:
    if not question.strip():
        st.error("Enter a question.")
    else:
        result = run_agent(
            question.strip(),
            ANALYSIS,
            get_index(),
            configure_optional_llm(),
        )
        st.session_state["agent_result"] = result

result = st.session_state.get("agent_result")
if result:
    st.subheader("Answer")
    st.markdown(result["text"])
    st.caption(
        f"Mode: {result['mode']} · Tool calls: {result['tool_calls']} · "
        f"Evidence validation: {'passed' if result['validated'] else 'failed'}"
    )
    with st.expander("Full tool trace", expanded=True):
        st.json(result["trace"])

st.caption(
    "The agent is limited to four read-only tool calls per question. "
    "Without an LLM key it uses the deterministic offline policy."
)
