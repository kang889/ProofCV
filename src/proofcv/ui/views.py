import asyncio

import streamlit as st

from proofcv.evidence.index import authorized_sources, read_span
from proofcv.export.audit import export
from proofcv.export.docx import sections
from proofcv.schemas import Category, Criterion, SourceType, Status, Verdict, digest
from proofcv.ui.provider import application_provider, provider_problem, qualification
from proofcv.workflow import budget
from proofcv.workflow.drafting import attest, generate, revise
from proofcv.workflow.graph import investigate
from proofcv.workflow.requirements import normalize
from proofcv.workflow.scoring import score_run, weight
from proofcv.workflow.service import (
    pending_report, reextract, retry_extraction, save_requirements, saved_requirements, start_run, with_extraction,
)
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


def source_range(posting, excerpt, original):
    if original and excerpt == original.excerpt and original.source_ranges:
        return original.source_ranges[0]
    start = posting.find(excerpt)
    if not excerpt.strip() or start == -1 or posting.find(excerpt, start + 1) != -1:
        raise WorkflowError("Use an exact, unique posting excerpt or add the criterion from a saved segment.")
    return start, start + len(excerpt)


def recovery_actions(store, settings, profile, run, posting, pending, blocked):
    if pending:
        st.caption(f"{len(pending)} posting segments need review.")
    if pending or not run.requirements:
        with st.expander("Review unclassified text" if pending else "Add a criterion", expanded=not run.requirements):
            selected = st.selectbox("Posting segment", pending, format_func=lambda item: item.text[:112]) if pending else None
            if selected:
                st.text(selected.raw, width="stretch")
            with st.form(f"add-criterion-{run.run_id}-{selected.start if selected else 'manual'}"):
                label = st.text_input("Criterion", max_chars=180, value=selected.text[:180] if selected else "")
                category = st.selectbox("Category", list(Category), format_func=str)
                excerpt = selected.raw if selected else st.text_area("Exact posting excerpt")
                add = st.form_submit_button("Add criterion", disabled=blocked)
                ignore = st.form_submit_button("Ignore segment", disabled=blocked) if selected else False
            if add or ignore:
                try:
                    (saved, _, _), _ = saved_requirements(store, run.run_id)
                    if saved != run or run.status != "extracted":
                        raise WorkflowError("Reopen the latest analysis before changing its criteria.")
                    span = (selected.start, selected.end) if selected else source_range(posting, excerpt, None)
                    if add:
                        item = normalize(posting, (Criterion(label=label.strip(), excerpt=excerpt,
                                                             category=category),), offsets=[span])[0]
                        run = run.model_copy(update={"requirements": (*run.requirements, item)})
                    else:
                        run.extraction["ignored"] = [*run.extraction.get("ignored", []), span]
                    run.extraction["acknowledged"] = False
                    store.save_run(with_extraction(run, pending_report(run, posting)))
                    st.rerun()
                except (ValueError, WorkflowError) as exc:
                    st.error(str(exc) if isinstance(exc, WorkflowError) else "Enter a criterion and exact posting excerpt.")
    if not run.requirements and st.button("Re-extract from saved posting", disabled=blocked):
        try:
            recovered = reextract(store, run.run_id)
            st.session_state["reextracted"] = (run.run_id, len(recovered.requirements))
            st.rerun()
        except WorkflowError as exc:
            st.error(str(exc))
    if run.status == "extracted" and not run.requirements:
        with st.expander("Edit saved posting"):
            revised = st.text_area("Job description", posting, max_chars=20_000)
            if st.button("Analyse edited posting", disabled=not revised.strip() or revised == posting):
                try:
                    source = next((source for source in authorized_sources(store, run.run_id)
                                   if source.source_type == SourceType.JOB), None)
                    result = asyncio.run(start_run(store, profile, revised, settings,
                                                   url=source.locator if source else ""))
                    intake = store.intake()
                    if intake:
                        store.save_intake(intake.model_copy(update={"run_id": result.run_id}))
                    st.rerun()
                except WorkflowError as exc:
                    st.error(str(exc))


def requirements_form(store, settings, profile, run, posting):
    provider = application_provider(settings, profile)
    problem = provider_problem(provider, run)

    pending = pending_report(run, posting).pending
    edited, changed = [], False
    if run.requirements:
        rows = [{"Criterion": row.label, "Category": row.category.value, "Priority": row.priority,
                 "Group": row.operator, "Alternatives": " | ".join(row.alternatives), "Minimum": row.minimum,
                 "Score responsibility": row.score_responsibility, "Posting excerpt": row.excerpt,
                 "Source": row.requirement_id} for row in run.requirements]
        revision = digest(str(rows))[:12]
        details = st.toggle("Show scoring details and posting excerpts", key=f"details-{run.run_id}")
        columns = ["Criterion", "Category", "Priority"]
        if details:
            columns += ["Group", "Alternatives", "Minimum", "Score responsibility", "Posting excerpt"]
        edited = st.data_editor(
            rows, key=f"criteria-{run.run_id}-{revision}", width="stretch", hide_index=True, num_rows="delete",
            height=min(320, 38 * (len(rows) + 1) + 4),
            column_order=columns, disabled=["Source"],
            column_config={
                "Criterion": st.column_config.TextColumn(width="medium", required=True),
                "Category": st.column_config.SelectboxColumn(options=[item.value for item in Category], required=True),
                "Group": st.column_config.SelectboxColumn(options=["single", "AND", "OR"], required=True),
                "Priority": st.column_config.SelectboxColumn(options=["standard", "high", "ambiguous"]),
                "Score responsibility": st.column_config.CheckboxColumn(),
                "Posting excerpt": st.column_config.TextColumn(required=True),
                "Source": None,
            },
        )
        changed = list(edited) != rows
    needs_ack = bool(pending or run.extraction.get("excluded") or run.extraction.get("ignored"))
    acknowledged = st.checkbox(
        "I reviewed the unclassified, ignored and excluded text",
        value=run.extraction.get("acknowledged", False), key=f"ack-{run.run_id}-{len(pending)}",
    ) if needs_ack else True
    if run.status != "extracted":
        st.caption("Saving changed criteria clears the evidence results and resume draft for this application.")
    if st.button("Save reviewed requirements", disabled=not edited):
        try:
            old = {row.requirement_id: row for row in run.requirements}
            criteria = tuple(Criterion(
                label=value(row.get("Criterion")), excerpt=str(row.get("Posting excerpt") or ""),
                category=row.get("Category"), operator=row.get("Group") or "single",
                alternatives=tuple(value(item) for item in value(row.get("Alternatives")).split("|") if value(item)),
                priority=row.get("Priority") or "standard", minimum=value(row.get("Minimum")),
            ) for row in edited)
            offsets = tuple(source_range(posting, row.excerpt, old.get(record.get("Source")))
                            for row, record in zip(criteria, edited, strict=True))
            save_requirements(store, run, criteria, offsets,
                              (bool(row.get("Score responsibility")) for row in edited), acknowledged)
            st.rerun()
        except WorkflowError as exc:
            st.error(str(exc))
        except ValueError:
            st.error("Check the categories, alternate groups and exact posting excerpts.")
    if run.status != "extracted":
        return
    recovery_actions(store, settings, profile, run, posting, pending, changed)
    if pending and settings.provider == "openai":
        if st.button("Retry AI interpretation", disabled=bool(problem or changed)):
            try:
                with st.spinner("Interpreting unresolved segments from the saved posting..."):
                    asyncio.run(retry_extraction(store, run.run_id, settings, qualification()))
                st.rerun()
            except WorkflowError as exc:
                st.error(str(exc))
    if problem:
        st.caption(problem)
    if changed:
        st.caption("Save your changes before investigating.")
    reviewed = (bool(run.requirements) and len(run.requirements) <= 24 and
                all(row.user_reviewed for row in run.requirements) and
                (not needs_ack or acknowledged and run.extraction.get("acknowledged")))
    label = "Confirm and investigate" if settings.provider == "openai" else "Confirm and investigate in demo mode"
    if st.button(label, type="primary", disabled=bool(problem or not reviewed or changed)):
        try:
            (saved, _, _), _ = saved_requirements(store, run.run_id)
            if run != saved:
                raise WorkflowError("Reopen the latest analysis before investigating.")
            progress = st.progress(0, text="Starting evidence investigation...")
            result = asyncio.run(investigate(
                store, run, provider, lambda done, total: progress.progress(
                    done / total, text=f"Investigated {done} of {total} criteria"),
            ))
            store.save_run(result)
            st.rerun()
        except WorkflowError as exc:
            st.error(str(exc))
        except Exception:
            st.error("Investigation was interrupted. Reopen the saved analysis to retry any unfinished criteria.")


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
    source = next((source for source in authorized_sources(store, run.run_id)
                   if source.source_type == SourceType.JOB), None)
    with st.expander("Review the job posting", expanded=not run.requirements):
        st.text(posting, width="stretch")
        if source and source.locator:
            st.link_button("Open original posting", source.locator)
    if (source and settings.provider == "openai" and run.model != application_provider(settings, profile).identity
            and st.button("Start a new analysis with the current model")):
        try:
            saved_requirements(store, run.run_id)
            result = asyncio.run(start_run(store, profile, posting, settings, job_source_id=source.source_id))
            intake = store.intake()
            if intake:
                store.save_intake(intake.model_copy(update={"run_id": result.run_id}))
            st.rerun()
        except WorkflowError as exc:
            st.error(str(exc))
    st.subheader("Requirements to review" if run.status == "extracted" else "Requirements")
    categories = [(Category.RESPONSIBILITY, "duties"), (Category.REQUIRED, "required"),
                  (Category.PREFERRED, "preferred"), (Category.LEARNING, "learning"), (Category.ELIGIBILITY, "eligibility")]
    counts = [f"{n} {label}" for category, label in categories
              if (n := sum(row.category == category for row in run.requirements))]
    if counts:
        total = len(run.requirements)
        noun = "criterion" if total == 1 else "criteria"
        st.caption(" · ".join([f"{total} {noun} found from the saved posting", *counts]))
    if excluded := run.extraction.get("excluded", 0):
        st.caption(f"{excluded} text segments excluded from unrelated sections.")
    if ignored := len(run.extraction.get("ignored", ())):
        st.caption(f"{ignored} text segments marked as ignored.")
    if notice := run.extraction.get("notice"):
        st.warning(notice + (" Your posting and local criteria are saved." if run.extraction.get("error") else ""))
    if not run.requirements:
        st.info("Your posting is saved. Add a criterion from its text or re-extract the saved posting.")
        if st.session_state.get("reextracted") == (run.run_id, 0):
            st.caption("Re-extraction found no classified criteria. Review the saved text below.")
    if run.status in {"partial", "investigated", "review", "approved", "exported"}:
        with st.expander("Edit requirements"):
            requirements_form(store, settings, profile, run, posting)
    else:
        requirements_form(store, settings, profile, run, posting)
    if not run.matches and not run.pending_requirements:
        return
    evidence_workspace(store, settings, profile, run, posting, draft)


def row_status(match):
    return "Conflict" if match.ownership == "conflict" else match.status.value.replace("_", " ").capitalize()


def inspector(store, run, requirement, match, *, pending=False):
    st.markdown(f"**{requirement.label}**")
    st.text(requirement.excerpt)
    st.caption(f"{requirement.category.value.replace('_', ' ').capitalize()} · Weight {weight(requirement)}"
               + (f" · Minimum {requirement.minimum}" if requirement.minimum else ""))
    if requirement.operator != "single" and requirement.alternatives:
        st.caption(f"{requirement.operator} group · " + " | ".join(requirement.alternatives))
    if match is None:
        st.info("This criterion has not been assessed yet.")
        return
    if pending:
        # R7.4: a pending criterion is queued, not an assessed Unknown — say why and keep its reason.
        st.warning("Pending · not yet assessed. Retry the incomplete investigation to finish it.")
        if match.gap:
            st.caption(f"Reason · {match.rationale}")
        return
    st.text(f"Status · {row_status(match)}")
    st.text(f"{match.rationale} Ownership: {match.ownership.value.replace('_', ' ')}.")
    if match.gap:
        st.caption(f"Gap · {match.gap}")
    if len(match.alternatives) > 1:
        for label, item in match.alternatives.items():
            st.caption(f"{label} · {item.status.value.replace('_', ' ').capitalize()}")
    evidence_box(store, run, list(match.span_ids))


def agent_activity(store, settings, run, draft):
    assessed = len(run.matches)
    total = len(run.requirements)
    pending = len(run.pending_requirements)
    done = assessed - pending
    with st.status("Investigation complete" if not pending else f"Investigation partial · {done} of {total} assessed",
                   state="complete" if not pending else "error", expanded=False):
        if total:
            st.progress(min(done / total, 1.0) if total else 0.0)
        usage = run.usage.get("investigation", {})
        tool_calls = usage.get("tool_calls")
        models = ", ".join(usage.get("actual_models", ())) or run.model
        st.caption(f"Model · {models}" + (f" · {tool_calls} evidence tool calls" if tool_calls is not None else ""))
        if run.trace:
            labels = {row.requirement_id: row.label for row in run.requirements}
            with st.expander("Investigation trace"):
                for event in run.trace:
                    detail = (event.get("action") or event.get("stop") or event.get("correction")
                              or ("local shortlist" if event.get("shortlist") else "step"))
                    scope = ", ".join(labels[key] for key in event.get("requirement_ids", [event.get("requirement_id")])
                                      if key in labels)
                    spans = event.get("span_ids")
                    seconds = event.get("seconds")
                    suffix = []
                    if spans is not None:
                        suffix.append(f"{len(spans)} spans")
                    if event.get("error"):
                        suffix.append(f"error: {event['error'].replace('_', ' ')}")
                    if seconds is not None:
                        suffix.append(f"{seconds:g}s")
                    st.text(f"{scope} · {detail.replace('_', ' ')}"
                            + (f" ({', '.join(suffix)})" if suffix else ""))
                    if query := event.get("query"):
                        st.caption(query)


def evidence_workspace(store, settings, profile, run, posting, draft):
    st.subheader("Evidence and gaps")
    scores = score_run(store, run, draft)
    pending_set = set(run.pending_requirements)
    pending = len(pending_set)
    total = len(run.requirements)
    assessed = total - pending
    if pending:
        # R7.4: a partial investigation is not a finished candidate fit; withhold the headline %.
        st.warning(f"Investigation incomplete · {assessed} of {total} assessed, {pending} pending. "
                   "Candidate fit is pending until every criterion is assessed.")
        if scores.denominator:
            st.caption(f"Verified points so far · {scores.fit_points:g} of {scores.denominator} total possible "
                       "(not a final fit).")
        if scores.counts:
            st.caption("Assessed · " + " · ".join(
                f"{status.replace('_', ' ').capitalize()} {count}" for status, count in scores.counts.items()))
    else:
        print_fit(scores)
    agent_activity(store, settings, run, draft)

    by_id = {item.requirement_id: item for item in run.matches}
    status_filter = st.selectbox("Filter by status",
                                 ["All", "Direct", "Transferable", "Not found", "Unknown", "Conflict", "Pending"])
    visible, table = [], []
    for row in run.requirements:
        match = by_id.get(row.requirement_id)
        if match is None:
            continue
        # R7.4: a criterion still queued for assessment is Pending, distinct from an assessed Unknown.
        status = "Pending" if row.requirement_id in pending_set else row_status(match)
        if status_filter == "All" or status == status_filter:
            visible.append(row)
            table.append({"Requirement": row.label, "Status": status, "Weight": weight(row),
                          "Cited": len(match.span_ids)})
    if not table:
        st.info("No requirements have this status.")
    else:
        grid, panel = st.columns([3, 2], gap="large")
        with grid:
            # Native single-row selection; map the returned position into the filtered list (not the label).
            event = st.dataframe(table, width="stretch", hide_index=True, on_select="rerun",
                                 selection_mode="single-row",
                                 key=f"grid-{run.run_id}-{status_filter}")
            rows = event.get("selection", {}).get("rows", []) if hasattr(event, "get") else []
            index = rows[0] if rows and rows[0] < len(visible) else 0
        with panel:
            chosen = visible[index]
            inspector(store, run, chosen, by_id.get(chosen.requirement_id),
                      pending=chosen.requirement_id in pending_set)

    provider = application_provider(settings, profile)
    problem = provider_problem(provider, run)
    if problem and (run.pending_requirements or not draft):
        st.caption(problem)
    if run.pending_requirements:
        st.info(f"{pending} criteria are unassessed. Completed evidence is saved.")
        if run.investigation_resumes < 1 and not draft:
            # R7.4: gate retry on the effective DB-derived budget, not raw settings defaults.
            used = store.model_attempts(run.run_id)
            caps = budget.effective(settings, run.budgets, budget.group_count(total))
            exhausted = (used.get("investigation", 0) >= caps.investigation
                         or sum(used.values()) >= caps.total)
            if st.button("Retry incomplete investigation",
                         disabled=bool(problem or exhausted)):
                try:
                    with st.spinner("Retrying incomplete criteria…"):
                        resumed = asyncio.run(investigate(store, run, provider, resume=True))
                        store.save_run(resumed)
                    st.rerun()
                except WorkflowError as exc:
                    st.error(str(exc))
            if exhausted:
                st.caption("This analysis reached its call limit. Its completed evidence remains available.")
        # R8.1: never draft/score/export from an unfinished investigation. Completed evidence and
        # the retry path above stay available, but generation waits until every criterion is assessed.
        st.info("Finish assessing every criterion before generating a resume.")
        return
    if draft:
        if st.button("Open draft", type="primary"):
            go("Review & export")
    elif st.button("Generate resume", type="primary", disabled=bool(problem)):
        try:
            with st.spinner("Drafting and independently checking each line…"):
                reviewed, draft = asyncio.run(generate(store, run, provider))
                store.save_run(reviewed, draft=draft)
            go("Review & export")
        except WorkflowError as exc:
            st.error(str(exc))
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
    provider = application_provider(settings, candidate)
    problem = provider_problem(provider, run)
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
    preview, evidence = st.columns([5, 4], gap="large")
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
            for label, entries in sections(draft):
                st.markdown(f"**{label}**")
                for entry, lines in entries:
                    if entry:
                        st.markdown(f"*{entry}*")
                    for line in lines:
                        st.text(f"• {line}")
            if not draft.claims:
                st.warning("The run found no lines that could be proposed. Add evidence in Inputs and analyse again.")
    with evidence:
        st.subheader("Claim evidence")
        if problem:
            st.caption(problem)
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
                    edit = st.form_submit_button(f"Recheck line {number}", disabled=bool(problem))
                    remove = st.form_submit_button(f"Remove line {number}")
                if edit or remove:
                    if edit and not text.strip():
                        st.error("Enter the revised line or remove it.")
                    else:
                        try:
                            changed = asyncio.run(revise(store, run, draft, claim.claim_id,
                                                         text.strip() if edit else None,
                                                         provider))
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
