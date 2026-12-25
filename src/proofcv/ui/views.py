import asyncio

import streamlit as st

from proofcv.evidence.index import authorized_sources, read_span
from proofcv.export.audit import export
from proofcv.export.docx import sections
from proofcv.schemas import Category, Criterion, Profile, SourceType, Status, Verdict
from proofcv.workflow.drafting import attest, generate, revise
from proofcv.workflow.graph import investigate
from proofcv.workflow.requirements import normalize
from proofcv.workflow.scoring import score_run, weight
from proofcv.workflow.service import provider_for
from proofcv.workflow.state import WorkflowError
from proofcv.workflow.verify import approve, validate_export

def go(stage):
    st.session_state["next_stage"] = stage
    st.rerun()


def value(text):
    return str(text or "").strip()


def evidence_box(store, run, ids):
    if not ids:
        st.caption("No cited evidence.")
    for key in dict.fromkeys(ids):
        found = read_span(store, run.run_id, key)
        if not found:
            st.warning("This evidence is no longer available for the pinned run.")
            continue
        source, span = found
        st.text(f"{source.title} · {span.locator}")
        st.caption(f"{source.source_type.value.replace('_', ' ').capitalize()} · "
                   f"{span.evidence_kind.value.replace('_', ' ')} · {source.privacy}")
        st.text(span.excerpt, width="stretch")
        if span.link and source.privacy == "public":
            st.link_button("Open pinned source", str(span.link))


def requirements_form(store, settings, profile, run, posting):
    rows = [{"Criterion": row.label, "Category": row.category.value, "Group": row.operator,
             "Alternatives": " | ".join(row.alternatives), "Priority": row.priority,
             "Minimum": row.minimum, "Score responsibility": row.score_responsibility, "Posting excerpt": row.excerpt}
            for row in run.requirements]
    if not rows:
        rows = [{"Criterion": "", "Category": Category.REQUIRED.value, "Group": "single", "Alternatives": "",
                 "Priority": "standard", "Minimum": "", "Score responsibility": False, "Posting excerpt": ""}]
    with st.form(f"requirements-{run.run_id}"):
        edited = st.data_editor(
            rows, width="stretch", hide_index=True, num_rows="dynamic",
            column_config={
                "Criterion": st.column_config.TextColumn(required=True),
                "Category": st.column_config.SelectboxColumn(options=[item.value for item in Category], required=True),
                "Group": st.column_config.SelectboxColumn(options=["single", "AND", "OR"], required=True),
                "Priority": st.column_config.SelectboxColumn(options=["standard", "high", "ambiguous"]),
                "Score responsibility": st.column_config.CheckboxColumn(),
                "Posting excerpt": st.column_config.TextColumn(required=True),
            },
        )
        confirmed = st.form_submit_button(
            "Confirm and investigate" if run.status == "extracted" else "Confirm changes and investigate", type="primary",
            disabled=bool(settings.provider_error),
        )
        reviewed_only = st.form_submit_button("Save reviewed requirements") if settings.provider_error else False
    if confirmed or reviewed_only:
        try:
            if not edited or len(edited) > 24:
                raise WorkflowError("Review between 1 and 24 requirements.")
            criteria = tuple(Criterion(
                label=value(row.get("Criterion")), excerpt=value(row.get("Posting excerpt")),
                category=row.get("Category"), operator=row.get("Group") or "single",
                alternatives=tuple(value(item) for item in value(row.get("Alternatives")).split("|") if value(item)),
                priority=row.get("Priority") or "standard", minimum=value(row.get("Minimum")),
            ) for row in edited)
            scored = {value(row.get("Criterion")).casefold() for row in edited if row.get("Score responsibility")}
            ranges = {row.excerpt: row.source_ranges for row in run.requirements}
            reviewed = tuple(row.model_copy(update={
                "user_reviewed": True, "score_responsibility": row.label.casefold() in scored,
                "source_ranges": ranges.get(row.excerpt, row.source_ranges),
            }) for row in normalize(posting, criteria))
            provider = provider_for(settings, profile)
            if run.model.startswith("openai/") and settings.provider == "demo":
                raise WorkflowError("Reopen this application with a live provider to investigate it.")
            run = run.model_copy(update={"requirements": reviewed, "status": "extracted", "matches": (),
                                         "pending_requirements": (), "model": provider.identity})
            store.save_run(run)
            if reviewed_only:
                st.rerun()
            progress = st.progress(0, text="Investigating selected sources…")
            result = asyncio.run(investigate(
                store, run, provider, lambda done, total: progress.progress(
                    done / total, text=f"Investigated {done} of {total} requirements"),
            ))
            store.save_run(result)
            st.rerun()
        except WorkflowError as exc:
            st.error(str(exc))
        except ValueError:
            st.error("Check the categories, alternate groups and exact posting excerpts.")
        except Exception:
            st.error("Local evidence investigation failed. Check the configured provider and retry.")


def print_fit(scores):
    if scores.fit is None:
        st.write("**Candidate fit** · Not applicable")
    else:
        st.write(f"**Candidate fit** · {scores.fit:.1f}%")
        st.write(f"{scores.fit_points:g} of {scores.denominator} weighted evidence points. "
                   "Required: 2. Preferred: 1. Direct: 1. Transferable: 0.5.")
    if scores.counts:
        st.caption(" · ".join(f"{status.replace('_', ' ').capitalize()} {count}"
                              for status, count in scores.counts.items()))
    if scores.eligibility:
        st.write("**Eligibility**")
        for label, status in scores.eligibility.items():
            st.text(f"{label} · {status.capitalize()}")


def analyse_view(store, settings, profile, current):
    st.header("Requirements & evidence")
    if not current:
        st.info("Add your resume and job posting from Inputs to begin.")
        if st.button("Open inputs"):
            go("Inputs")
        return
    run, posting, draft = current
    with st.expander("Review the job posting"):
        st.text(posting)
        source = next((source for source in authorized_sources(store, run.run_id)
                       if source.source_type == SourceType.JOB), None)
        if source and source.locator:
            st.link_button("Open original posting", source.locator)
    st.subheader("Requirements to confirm" if run.status == "extracted" else "Requirements")
    if run.extraction:
        methods = {"local": "Local extraction", "enriched": "Local extraction with AI interpretation",
                   "manual": "Manual review"}
        st.caption(methods.get(run.extraction.get("method"), "Requirement review"))
        if notice := run.extraction.get("notice"):
            st.warning(notice)
        if run.extraction.get("unresolved"):
            st.info("Review the posting and add any missing criteria using exact excerpts.")
    if not run.requirements:
        if settings.provider == "demo":
            st.warning("Use bullets under Requirements or Responsibilities, or lines like ‘Required: Python’ in demo mode.")
        else:
            st.warning("No requirements extracted. Paste the posting’s qualifications or responsibilities and try again.")
    if run.status in {"investigated", "review", "approved", "exported"}:
        with st.expander("Edit requirements"):
            requirements_form(store, settings, profile, run, posting)
    else:
        requirements_form(store, settings, profile, run, posting)
    if not run.matches:
        return
    st.subheader("Evidence and gaps")
    print_fit(score_run(store, run, draft))
    by_id = {item.requirement_id: item for item in run.matches}
    status_filter = st.selectbox("Filter by status", ["All", "Direct", "Transferable", "Not found", "Unknown", "Conflict"])
    visible = []
    table = []
    for row in run.requirements:
        match = by_id.get(row.requirement_id)
        if match is None:
            continue
        status = "Conflict" if match.ownership == "conflict" else match.status.value.replace("_", " ").capitalize()
        if status_filter == "All" or status == status_filter:
            visible.append(row)
            table.append({"Requirement": row.label, "Status": status, "Weight": weight(row),
                          "Evidence": len(match.span_ids), "Gap": match.gap})
    if table:
        st.dataframe(table, width="stretch", hide_index=True)
        chosen = st.selectbox("Inspect a requirement", visible, format_func=lambda row: row.label)
        match = by_id[chosen.requirement_id]
        st.text(chosen.excerpt)
        st.text(f"{chosen.category.value.replace('_', ' ').capitalize()} · Weight {weight(chosen)}")
        if chosen.minimum:
            st.text(f"Explicit minimum · {chosen.minimum}")
        st.text(f"{match.rationale} Ownership: {match.ownership.value.replace('_', ' ')}.")
        if len(match.alternatives) > 1:
            for label, item in match.alternatives.items():
                st.text(f"{label} · {item.status.value.replace('_', ' ').capitalize()}")
        evidence_box(store, run, list(match.span_ids))
    else:
        st.info("No requirements have this status.")
    with st.expander("Investigation trace"):
        labels = {row.requirement_id: row.label for row in run.requirements}
        for event in run.trace:
            detail = event.get("action") or event.get("stop") or "local shortlist"
            scope = ", ".join(labels[key] for key in event.get("requirement_ids", [event["requirement_id"]])
                              if key in labels)
            st.text(f"{scope} · {detail.replace('_', ' ')}")
            if query := event.get("query"):
                st.text(query)
    if run.pending_requirements:
        st.info(f"{len(run.pending_requirements)} criteria remain unassessed.")
        if run.investigation_resumes < 1 and not draft:
            used = store.model_attempts(run.run_id)
            exhausted = (used.get("investigation", 0) >= settings.investigation_calls
                         or sum(used.values()) >= settings.model_calls)
            increase = st.checkbox("Allow up to four additional model calls for this retry") if exhausted else False
            if st.button("Retry incomplete investigation",
                         disabled=bool(settings.provider_error or exhausted and not increase)):
                try:
                    if increase:
                        run = run.model_copy(update={"budgets": {
                            **run.budgets,
                            "approved_model_calls": min(48, settings.model_calls + 4),
                            "approved_investigation_calls": min(24, settings.investigation_calls + 4),
                        }})
                    with st.spinner("Retrying incomplete criteria…"):
                        resumed = asyncio.run(investigate(store, run, provider_for(settings, profile), resume=True))
                        store.save_run(resumed)
                    st.rerun()
                except WorkflowError as exc:
                    st.error(str(exc))
    if draft:
        if st.button("Open draft", type="primary"):
            go("Review & export")
    elif st.button("Generate resume", type="primary", disabled=bool(settings.provider_error)):
        try:
            with st.spinner("Drafting and independently checking each line…"):
                reviewed, draft = asyncio.run(generate(store, run, provider_for(settings, profile)))
                store.save_run(reviewed, draft=draft)
            go("Review & export")
        except Exception:
            st.error("Could not draft a resume from this run. Check the configured provider and try again.")


def save_draft(store, run, draft, status="review"):
    st.session_state.pop("export", None)
    store.save_run(run.model_copy(update={"status": status}), draft=draft)
    st.rerun()


def review_view(store, settings, candidate, current):
    st.header("Review & export")
    if not current or current[2] is None:
        st.info("Generate a verified draft from the Analyse step.")
        if st.button("Open analysis"):
            go("Requirements & evidence")
        return
    run, _, draft = current
    profile = store.profile()
    if profile and profile.version != candidate.version:
        profile = None
    from proofcv.ui.intake import identity_form
    with st.expander("Resume identity", expanded=profile is None):
        if identity_form(store, candidate, profile):
            save_draft(store, run, draft.model_copy(update={"approval": ""}))
    scores = score_run(store, run, draft)
    if scores.original is not None:
        proposed = f"{scores.coverage:.1f}%" if draft.approval else "Approve to calculate"
        st.write(f"**Resume coverage** · Original {scores.original:.1f}% · Proposed {proposed}")
        st.write(f"Same {scores.denominator} weighted points and job requirements as candidate fit.")
    else:
        st.caption("Resume coverage is not applicable for these requirements.")
    preview, evidence = st.columns([1, 1], gap="large")
    with preview:
        view = st.radio("Resume preview", ["Proposed", "Original"], horizontal=True)
        if view == "Original":
            st.text(candidate.original)
        else:
            if profile:
                st.subheader(profile.name)
                if profile.contact:
                    st.text(profile.contact)
                for url in profile.links:
                    st.text(str(url))
            for label, lines in sections(draft):
                st.markdown(f"**{label}**")
                for line in lines:
                    st.text(f"• {line}")
            if not draft.claims:
                st.warning("The run found no lines that could be proposed. Add evidence in Inputs and analyse again.")
    with evidence:
        st.subheader("Claim evidence")
        for number, claim in enumerate(draft.claims, 1):
            title = f"Line {number} · {claim.verdict.value.capitalize()}"
            if claim.attestation_required:
                title += " · Confirmed by candidate" if claim.candidate_confirmed else " · Confirmation needed"
            with st.expander(title, expanded=claim.verdict != Verdict.SUPPORTED):
                st.text(claim.text)
                st.text(claim.reason)
                evidence_box(store, run, [*claim.conflict_span_ids, *(key for item in claim.propositions
                                          for key in (*item.span_ids, *item.ownership_ids))])
                if claim.attestation_required and not claim.candidate_confirmed:
                    if st.button(f"Confirm line {number}", key=f"confirm-{claim.claim_id}"):
                        save_draft(store, run, attest(draft, claim.claim_id))
                with st.form(f"edit-{claim.claim_id}"):
                    text = st.text_input(f"Edit line {number}", value=claim.text, max_chars=500)
                    edit = st.form_submit_button(f"Recheck line {number}")
                    remove = st.form_submit_button(f"Remove line {number}")
                if edit or remove:
                    if edit and not text.strip():
                        st.error("Enter the revised line or remove it.")
                    else:
                        try:
                            changed = asyncio.run(revise(store, run, draft, claim.claim_id,
                                                         text.strip() if edit else None,
                                                         provider_for(settings, candidate)))
                            save_draft(store, run, changed)
                        except (WorkflowError, ValueError) as exc:
                            st.error(str(exc))
    st.divider()
    if profile and draft.approval:
        try:
            validate_export(store, profile, run, draft)
        except WorkflowError as exc:
            st.warning(str(exc))
            draft = draft.model_copy(update={"approval": ""})
    ready = profile is not None and bool(draft.claims) and all(claim.verdict == Verdict.SUPPORTED and
                                     (not claim.attestation_required or claim.candidate_confirmed)
                                     for claim in draft.claims)
    if not draft.approval or profile is None:
        if st.button("Approve verified draft", disabled=not ready, type="primary"):
            try:
                save_draft(store, run, approve(store, profile, run, draft), "approved")
            except WorkflowError as exc:
                st.error(str(exc))
        if not ready:
            st.caption("Confirm your identity and resolve any lines still awaiting review.")
        st.download_button("Download DOCX", data=b"", disabled=True)
        return
    st.success("Draft approved")
    if st.button("Prepare downloads", type="primary"):
        try:
            with st.spinner("Rendering and checking the approved documents…"):
                st.session_state["export"] = (draft.approval, export(store, profile, run, draft, settings))
        except WorkflowError as exc:
            st.error(str(exc))
    cached = st.session_state.get("export")
    if cached and cached[0] == draft.approval:
        artifacts = cached[1]
        prefix = f"proofcv-{run.run_id[:8]}"
        st.download_button("Download DOCX", artifacts.docx, f"{prefix}-resume.docx",
                           "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
        if artifacts.pdf:
            st.download_button("Download PDF", artifacts.pdf, f"{prefix}-resume.pdf", "application/pdf")
        else:
            st.warning(f"DOCX available. {artifacts.warning}")
        with st.expander("Private evidence report"):
            st.caption("Contains private evidence and excerpts. Keep it separate from your application.")
            st.download_button("Download evidence JSON", artifacts.report_json, f"{prefix}-evidence_report.json",
                               "application/json")
            st.download_button("Download evidence Markdown", artifacts.report_md,
                               f"{prefix}-evidence_report.md", "text/markdown")
