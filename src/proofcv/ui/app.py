import sqlite3

import streamlit as st

from proofcv.config import load_settings
from proofcv.ingest.intake import load_intake
from proofcv.storage import Storage
from proofcv.ui.provider import model_status, status_label
from proofcv.ui.results import grade_inputs_view, results_view

STAGES = ("Inputs", "Results")


def main():
    st.set_page_config(page_title="ProofCV", layout="wide")
    try:
        settings = load_settings()
    except ValueError:
        st.error("Check the provider, model and key in your local ProofCV configuration.")
        st.stop()
    store = Storage(settings.data_dir / "proofcv.sqlite3")
    try:
        store.initialize()
        draft = load_intake(store)
        saved = store.load_run(draft.run_id) if draft.run_id else None
    except (OSError, sqlite3.Error):
        st.error("ProofCV cannot open local storage. Check that PROOFCV_DATA_DIR is writable.")
        st.stop()
    # R9: the current result is the saved grade run for this intake; it stays visible on reopen.
    current = saved if saved and saved[0].mode == "grade" else None
    for key in st.session_state.pop("clear_input_fields", ()):
        st.session_state.pop(key, None)
    if "next_stage" in st.session_state:
        st.session_state["stage"] = st.session_state.pop("next_stage")
    elif st.session_state.get("stage") not in STAGES:
        # R11 refresh-safety: on a fresh load, reopen a completed assessment on Results so the user
        # sees their score immediately; otherwise start on Inputs.
        st.session_state["stage"] = STAGES[1] if current and current[0].status in {
            "investigated", "partial"} else STAGES[0]

    header = st.columns([3, 2], gap="small", vertical_alignment="center")
    with header[0]:
        st.title("ProofCV")
    with header[1]:
        st.markdown(f"<p style='text-align:right;margin:0;color:#52605D'>Model · {status_label(settings)}</p>",
                    unsafe_allow_html=True)
    # Centralize the live-model test block once per rerun in the sidebar (R6.1).
    with st.sidebar:
        st.subheader("Model")
        if settings.provider == "demo":
            st.caption("Synthetic demo mode. Grading uses a local stub, not a live model.")
        else:
            st.caption("Only resume excerpts (no contact details) are sent to your configured model provider.")
            if settings.provider_error:
                st.warning(settings.provider_error)
            model_status(settings, "workspace")
    stage = st.radio("Workflow step", STAGES, key="stage", horizontal=True, label_visibility="collapsed")
    with st.container(width=1200):
        if stage == STAGES[0]:
            grade_inputs_view(store, settings, draft)
        else:
            posting = current[1] if current else ""
            results_view(store, settings, current[0] if current else None, posting)


if __name__ == "__main__":
    main()
