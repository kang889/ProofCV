import asyncio

import streamlit as st

from proofcv.ingest.intake import (
    attach, confirmed_profile, identity_suggestions, import_input, is_url, load_intake, remove,
)
from proofcv.ingest.web import safe_url
from proofcv.schemas import IntakeDraft
from proofcv.ui.views import go
from proofcv.workflow.provider import preflight
from proofcv.workflow.service import demo_run, provider_for, start_run
from proofcv.workflow.state import WorkflowError

RESUME_TYPES = ["pdf", "docx", "txt"]
SUPPORT_TYPES = [*RESUME_TYPES, "md", "csv", "json"]


def remember(store, field, key):
    text = st.session_state[key]
    if field == "job_input" and len(text) > 20_000:
        st.session_state["show_saved_run"] = False
        return
    if field == "job_input" and is_url(text):
        try:
            text = safe_url(text.strip())
        except ValueError:
            return
    draft = load_intake(store)
    store.save_intake(draft.model_copy(update={field: text}))
    if field == "job_input":
        st.session_state["show_saved_run"] = False


def show_item(item):
    st.text(f"{item.title} · {item.role.replace('_', ' ')} · {item.status.replace('_', ' ')}")
    if item.locator:
        st.caption(item.locator)
    if item.notice:
        st.warning(item.notice)
    if item.preview:
        with st.expander(f"Preview {item.title}"):
            st.text(item.preview)


def save_items(store, draft, entries):
    for item in entries:
        draft = attach(draft, item)
        store.save_intake(draft)
        if item.source_id and item.source_id not in store.intake_sources(draft):
            store.discard_unused_source(item.source_id)
    return draft


def optional_inputs(store, settings, draft):
    with st.expander("Additional evidence"):
        kind = st.selectbox("Evidence type", ["Portfolio", "GitHub repository", "Supporting documents",
                                               "Candidate declaration", "Reference resume"])
        publication = st.text_area("Portfolio URL or text", key="portfolio-entry") if kind == "Portfolio" else ""
        repository = st.text_input("GitHub URL or owner/repo", key="repository-entry") if kind == "GitHub repository" else ""
        account = st.text_input("Confirmed GitHub account (optional)", key="account-entry") if repository else ""
        if kind == "Supporting documents":
            uploads = st.file_uploader("Supporting files", SUPPORT_TYPES, accept_multiple_files=True)
            supporting_text = st.text_area("Supporting evidence text")
        else:
            uploads, supporting_text = [], ""
        declaration = st.text_area("Statement you can personally confirm") if kind == "Candidate declaration" else ""
        reference = st.file_uploader("Reference resume for style", RESUME_TYPES) if kind == "Reference resume" else None
        if st.button("Add evidence"):
            token = settings.github_token.get_secret_value() if settings.github_token else ""
            with st.spinner("Importing evidence…"):
                if publication.strip():
                    method = "url" if is_url(publication) else "text"
                    draft = save_items(store, draft, [import_input(store, "portfolio", method, publication.strip())])
                if repository.strip():
                    draft = save_items(store, draft, [
                        import_input(store, "repo", "url", repository, token=token, account=account),
                    ])
                if len(uploads) > 12:
                    st.error("Select up to 12 supporting files at a time.")
                for upload in uploads[:12]:
                    draft = save_items(store, draft, [
                        import_input(store, "support", "file", upload.getvalue(), name=upload.name),
                    ])
                if supporting_text.strip():
                    draft = save_items(store, draft, [import_input(store, "support", "text", supporting_text)])
                if declaration.strip():
                    draft = save_items(store, draft, [import_input(store, "declaration", "text", declaration)])
                if reference:
                    draft = save_items(store, draft, [
                        import_input(store, "reference", "file", reference.getvalue(), name=reference.name),
                    ])
    return draft


def source_list(store, settings, draft):
    if not (draft.evidence or draft.failures):
        return
    st.subheader("Evidence library")
    for item in (*draft.evidence, *draft.failures):
        show_item(item)
        controls = st.columns(2)
        with controls[0]:
            if st.button(f"Remove {item.title}", key=f"remove-{item.item_id}"):
                store.save_intake(remove(draft, item))
                st.rerun()
        if item.method == "url" and item.locator and item in draft.failures:
            with controls[1]:
                if st.button(f"Retry {item.title}", key=f"retry-{item.item_id}"):
                    token = settings.github_token.get_secret_value() if settings.github_token else ""
                    item_new = import_input(store, item.role, "url", item.locator, token=token,
                                            account=item.ownership_account)
                    store.save_intake(attach(draft, item_new, retry_id=item.item_id))
                    st.rerun()
    st.caption("Removing a source deselects it for future applications. Saved run snapshots remain in local storage.")


def inputs_view(store, settings, draft):
    st.header("Inputs")
    if settings.provider == "openai":
        with st.expander("Model provider"):
            st.text(settings.model or "Model not configured")
            if st.button("Test live provider", disabled=bool(settings.provider_error)):
                try:
                    with st.spinner("Checking structured responses and tool calling with synthetic input…"):
                        asyncio.run(preflight(provider_for(settings, draft.candidate())))
                    st.success("The provider returned structured results and made a tool call.")
                except WorkflowError as exc:
                    st.warning(str(exc))
                except Exception:
                    st.warning("The provider check failed. Check the model and endpoint.")
    if settings.provider == "demo" and not draft.master and not draft.evidence:
        if st.button("Load synthetic example"):
            result, _ = asyncio.run(demo_run(store, settings))
            go("Requirements & evidence")
    if draft.run_id:
        saved = store.load_run(draft.run_id)
        if saved and saved[0].profile_version == draft.version and st.button("Open saved analysis"):
            st.session_state["show_saved_run"] = True
            go("Requirements & evidence")

    st.subheader("Master resume")
    if draft.master:
        show_item(draft.master)
    master_key = "master-resume-text"
    with st.expander("Replace master resume" if draft.master else "Add master resume", expanded=not bool(draft.master)):
        master_method = st.radio("Resume input", ["Upload file", "Paste text"], horizontal=True)
        master_file = st.file_uploader("Upload master resume", RESUME_TYPES) if master_method == "Upload file" else None
        master_text = st.text_area("Master resume text", value=draft.resume_input, max_chars=100_000, key=master_key,
                                   on_change=remember, args=(store, "resume_input", master_key)) if master_method == "Paste text" else ""
        import_master = st.button("Import master resume")
        if draft.master and st.button("Remove saved master resume"):
            store.save_intake(remove(draft, draft.master))
            st.rerun()

    st.subheader("Job posting")
    if draft.job:
        show_item(draft.job)
        if st.button("Remove imported job"):
            store.save_intake(remove(draft, draft.job))
            st.rerun()
    job_method = st.radio("Job input", ["Paste text or URL", "Upload file"], horizontal=True)
    job_key = "new-job-input"
    job_file = st.file_uploader("Upload job posting", RESUME_TYPES) if job_method == "Upload file" else None
    typed = st.text_area("Job description or public URL", value=draft.job_input, key=job_key,
                         help="Paste a public link or up to 20,000 characters of posting text.",
                         on_change=remember, args=(store, "job_input", job_key)) if job_method == "Paste text or URL" else ""
    with st.expander("Posting reference"):
        locator = st.text_input("Original posting URL (optional)", help="Use this with pasted or uploaded posting text.")
    review_needed = draft.job and draft.job.status == "needs_review"
    revised = st.text_area("Review imported job text", value=draft.job.preview,
                           key=f"job-preview-{draft.job.item_id}") if review_needed else ""
    import_job = st.button("Import job posting")
    draft = optional_inputs(store, settings, draft)
    start = st.button("Analyse application", type="primary")
    if import_master or import_job or start:
        draft = load_intake(store) if store.intake() else draft
        old = draft
        error = False
        if import_master or (start and (master_file or master_text.strip())):
            item = (import_input(store, "master_resume", "file", master_file.getvalue(), name=master_file.name)
                    if master_file else import_input(store, "master_resume", "text", master_text))
            draft = save_items(store, draft, [item])
            error |= item.status != "ready"
        if import_job or (start and (job_file or typed.strip()) and not (review_needed and typed.strip() == draft.job.locator)):
            st.session_state["show_saved_run"] = False
            if job_file:
                item = import_input(store, "job", "file", job_file.getvalue(), name=job_file.name, locator=locator)
            else:
                kind = "url" if is_url(typed) else "text"
                with st.spinner("Importing job posting…"):
                    item = import_input(store, "job", kind, typed.strip() if kind == "url" else typed, locator=locator)
            draft = save_items(store, draft, [item])
            error |= item.status not in {"ready", "needs_review"}
        if import_master or import_job:
            if not error:
                st.session_state["clear_input_fields"] = (master_key,) if import_master else (job_key,)
                st.rerun()
        elif not error:
            if draft.job and draft.job.status == "needs_review":
                if not (review_needed and draft.job == old.job):
                    st.session_state["clear_input_fields"] = (job_key,)
                    st.rerun()
                if revised != draft.job.preview:
                    item = import_input(store, "job", "text", revised, locator=draft.job.locator)
                    draft = save_items(store, draft, [item])
                    error = item.status != "ready"
            if not draft.master or not draft.job:
                st.error("Import a readable master resume and job posting to continue.")
            elif not error:
                try:
                    with st.spinner("Extracting requirements…"):
                        result = asyncio.run(start_run(store, store.candidate() or draft.candidate(),
                                                       draft.job.preview, settings, job_source_id=draft.job.source_id))
                    store.save_intake(draft.model_copy(update={"run_id": result.run_id, "job": None, "job_input": ""}))
                    st.session_state["clear_input_fields"] = (job_key, master_key)
                    st.session_state["show_saved_run"] = True
                    go("Requirements & evidence")
                except WorkflowError as exc:
                    st.error(str(exc))
    source_list(store, settings, draft)


def identity_form(store, candidate, profile):
    suggested = identity_suggestions(candidate.original)
    with st.form("confirm-identity"):
        st.subheader("Confirm resume identity")
        name = st.text_input("Full name", value=profile.name if profile else suggested["name"], max_chars=120)
        contact = st.text_input("Contact line (optional)", value=profile.contact if profile else suggested["contact"],
                                max_chars=180)
        links = st.text_input("Public links (comma separated)",
                              value=", ".join(map(str, profile.links if profile else suggested["links"])))
        fonts = ["Calibri", "Times New Roman"]
        font = st.selectbox("Resume typography", fonts, index=fonts.index(profile.resume_font) if profile else 0)
        if st.form_submit_button("Confirm identity"):
            try:
                snapshot = candidate.model_dump(include={"version", "sources", "original"})
                from proofcv.schemas import CandidateSnapshot
                store.save_profile(confirmed_profile(CandidateSnapshot(**snapshot), name, contact,
                                                     [link.strip() for link in links.split(",") if link.strip()],
                                                     font=font))
                return True
            except ValueError:
                st.error("Enter a name and use public HTTPS links for any links you include.")
    return False
