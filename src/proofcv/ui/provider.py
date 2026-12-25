import asyncio

import streamlit as st

from proofcv.live_check import check, fingerprint
from proofcv.workflow.service import provider_for


def qualification():
    return st.session_state.get("live_qualification")


def application_provider(settings, profile):
    return provider_for(settings, profile, qualification())


def model_status(settings, key):
    if settings.provider != "openai":
        return
    current = qualification()
    ready = bool(current and current.ready(settings))
    invalid = settings.is_openrouter and not settings.model.endswith(":free")
    attempted = bool(current and current.fingerprint == fingerprint(settings) and current.record["code"] != "ready")
    status = "Not tested"
    if ready:
        status = "Ready"
    elif settings.provider_error or invalid or attempted:
        status = "Unavailable"
        if attempted and current.record["code"] in {"invalid_output", "verification_gate", "incompatible",
                                                     "invalid_assessment", "invalid_model_action"}:
            status = "Incompatible"
    with st.expander(f"Live model · {status}"):
        st.text(settings.model or "No model configured")
        if settings.provider_error:
            st.warning(settings.provider_error)
        elif invalid:
            st.warning("Set PROOFCV_MODEL in .env to an exact free OpenRouter model ID. Then test the model here.")
        elif ready:
            st.success(f"Ready. Last checked {current.record['checked_at']}.")
        elif attempted:
            st.warning(current.record["message"])
            if settings.is_openrouter:
                st.caption("Retry the check when the route is available, or set another exact free model in .env.")
        else:
            st.caption("Not tested in this session. Testing uses synthetic evidence.")
        if st.button("Test live model", key=f"test-model-{key}", disabled=bool(
            settings.provider_error or invalid
        )):
            with st.spinner("Testing evidence tools and verification with synthetic inputs..."):
                st.session_state["live_qualification"] = asyncio.run(check(settings, attempts=8))
            st.rerun()
