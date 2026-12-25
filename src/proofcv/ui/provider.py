import asyncio

import streamlit as st

from proofcv.live_check import check, fingerprint
from proofcv.workflow.provider import PaidBudget
from proofcv.workflow.service import provider_for
from proofcv.workflow.state import WorkflowError


SYNTHETIC_CHECK_USD = 250_000


def qualification():
    return st.session_state.get("live_qualification")


def application_provider(settings, profile):
    return provider_for(settings, profile, qualification())


def provider_problem(provider, run):
    if provider.identity != run.model:
        return "This analysis uses a different model. Its results are saved under that model."
    try:
        provider.require_ready()
    except WorkflowError as exc:
        return str(exc)
    return ""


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
        paid = settings.is_official_openai
        consent = False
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
        if paid and not settings.provider_error:
            st.caption("Official OpenAI Responses API · Low reasoning. Live application requests use your API credits.")
            consent = st.checkbox("Approve this synthetic check up to an estimated US$0.25", key=f"paid-check-{key}")
        if st.button("Test live model", key=f"test-model-{key}", disabled=bool(
            settings.provider_error or invalid or paid and not consent
        )):
            with st.spinner("Testing evidence tools and verification with synthetic inputs..."):
                budget = PaidBudget(SYNTHETIC_CHECK_USD) if paid else None
                st.session_state["live_qualification"] = asyncio.run(check(settings, attempts=8, budget=budget))
            st.rerun()
