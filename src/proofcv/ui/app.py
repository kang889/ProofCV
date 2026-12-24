import sqlite3

import streamlit as st

from proofcv.config import load_settings
from proofcv.storage import Storage
from proofcv.ui.views import analyse_view, profile_view, review_view

STAGES = ("Profile", "Analyse", "Review & export")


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
        profile = store.profile()
        saved = store.load_run()
    except (OSError, sqlite3.Error):
        st.error("ProofCV cannot open local storage. Check that PROOFCV_DATA_DIR is writable.")
        st.stop()
    current = saved if profile and saved and saved[0].profile_version == profile.version else None
    if "next_stage" in st.session_state:
        st.session_state["stage"] = st.session_state.pop("next_stage")
    elif "stage" not in st.session_state:
        st.session_state["stage"] = (
            STAGES[2] if current and current[2] else STAGES[1] if profile else STAGES[0]
        )

    st.title("ProofCV")
    stage = st.radio("Workflow step", STAGES, key="stage", horizontal=True, label_visibility="collapsed")
    if settings.provider == "demo":
        st.write("Synthetic demo mode. Extraction and verification use a local stub.")
    else:
        st.write("Selected evidence excerpts may be sent to your configured model provider.")
    if stage == "Profile":
        profile_view(store, settings, profile)
    elif not profile:
        st.info("Save a profile to start an analysis.")
        if st.button("Open profile"):
            st.session_state["next_stage"] = "Profile"
            st.rerun()
    elif stage == "Analyse":
        analyse_view(store, settings, profile, current)
    else:
        review_view(store, settings, profile, current)


if __name__ == "__main__":
    main()
