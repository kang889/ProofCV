"""R9 rubric-first Results view and the simplified grade Inputs runner (readable native UI)."""
import asyncio

import streamlit as st

from proofcv.evidence.index import read_span
from proofcv.schemas import SourceType
from proofcv.ui.provider import application_provider, provider_problem, qualification
from proofcv.workflow.grade import resume_snapshot, run_grade, start_grade
from proofcv.workflow.scoring import rubric_rows, score_string
from proofcv.workflow.state import WorkflowError

RESUME_TYPES = ["pdf", "docx", "txt"]


def go(stage):
    st.session_state["next_stage"] = stage
    st.rerun()


def run_grade_journey(store, settings, resume_source_id, job_text, job_source_id):
    # R9.1: one action — pin, extract rubric, grade over MCP, score — with truthful progress.
    status = st.status("Analysing your resume…", expanded=True)
    try:
        with status:
            st.write("Reading resume and building the job rubric…")
            snapshot = resume_snapshot(store, resume_source_id)
            provider = application_provider(settings, snapshot)
            run = asyncio.run(start_grade(store, settings, resume_source_id, job_text,
                                          job_source_id=job_source_id, provider=provider))
            if provider.identity != run.model:
                raise WorkflowError("The configured model changed. Try analysing again.")
            total = len(run.requirements)
            st.write(f"Reading resume evidence and grading {total} requirement(s)…")
            graded = asyncio.run(run_grade(store, run, provider))
            store.save_run(graded)
        status.update(label="Analysis complete", state="complete")
        return graded
    except WorkflowError as exc:
        status.update(label="Could not complete the analysis", state="error")
        st.error(str(exc))
    except Exception:
        status.update(label="Could not complete the analysis", state="error")
        st.error("The analysis was interrupted. Check the configured model and try again.")
    return None


def grade_inputs_view(store, settings, draft):
    # D2: one ProofCV brand header (app.py renders st.title); this page carries only a page heading.
    st.header("Assess your resume")
    st.caption("Assess your resume against a job and find evidence-backed improvements. "
               "Your resume and the job posting are all you need.")
    problem = provider_block(settings)

    # Single intake form: nothing runs until explicit submit; typing/expanding does no work.
    with st.form("intake", clear_on_submit=False, enter_to_submit=False):
        upload = st.file_uploader("Your resume (PDF, DOCX or TXT)", RESUME_TYPES,
                                  help="Read locally. Contact details are not sent to the model.")
        if draft.master:
            st.caption(f"Selected resume · {draft.master.title}")
        job_text = st.text_area("Job posting", value=draft.job_input, height=220, key="grade-job-input",
                                help="Paste the full posting text, up to 20,000 characters.")
        repos = st.text_area("GitHub repositories (optional)", height=90, key="grade-repos",
                             help="Up to three public repos, one 'owner/repo' or URL per line. Submitting "
                                  "authorises fetching only these public repos and sending redacted excerpts "
                                  "to your configured provider. Leave blank to assess the resume alone.")
        with st.expander("Your GitHub username (optional, for contribution attribution)"):
            account = st.text_input("GitHub username", key="grade-account",
                                    help="Only signed commits by this account are used to attribute work. "
                                         "Self-reported; never inferred from a repository.")
        submitted = st.form_submit_button("Analyse and improve my resume", type="primary",
                                          disabled=bool(problem))
    if submitted:
        _analyse(store, settings, draft, upload, job_text, repos, account)

    # Secondary actions outside the form (never trigger analysis on rerun).
    if settings.provider == "demo":
        st.caption("Demo mode · model responses are simulated; the MCP transport, scoring and export are real.")
        if st.button("Try sample (demo)"):
            _load_demo(store, settings)


def _load_demo(store, settings):
    from proofcv.workflow import improve
    with st.status("Loading the synthetic demo…", expanded=False) as status:
        try:
            improve.seed_demo_scenario_sync(store, settings)
            status.update(label="Demo ready", state="complete")
            st.session_state["show_saved_run"] = True
            go("Results")
        except WorkflowError as exc:
            status.update(label="Could not load the demo", state="error")
            st.error(str(exc))


def provider_block(settings):
    # Only a plain blocking explanation when the model is genuinely unavailable; otherwise nothing.
    if settings.provider != "openai":
        return ""
    if settings.provider_error:
        st.warning("The model provider is not configured: " + settings.provider_error)
        return settings.provider_error
    return ""


def _analyse(store, settings, draft, upload, job_text, repos="", account=""):
    from proofcv.ingest.intake import attach, import_input, load_intake
    from proofcv.workflow import improve
    draft = load_intake(store) if store.intake() else draft
    if not upload and not draft.master:
        st.error("Upload a readable PDF, DOCX or TXT resume to continue.")
        return
    if not job_text.strip():
        st.error("Paste the job posting text to continue.")
        return
    if upload:
        item = import_input(store, "master_resume", "file", upload.getvalue(), name=upload.name)
        if item.status != "ready":
            st.error(item.notice or "That resume could not be read. Try a text-based PDF, DOCX or TXT file.")
            return
        draft = attach(draft, item)
        store.save_intake(draft)
    job = import_input(store, "job", "text", job_text)
    if job.status not in {"ready", "needs_review"}:
        st.error(job.notice or "That job posting could not be read. Paste the posting text and try again.")
        return
    draft = attach(draft, job)
    store.save_intake(draft.model_copy(update={"job_input": job_text}))
    graded = run_grade_journey(store, settings, draft.master.source_id, job.preview, job.source_id)
    if graded is None:
        return
    store.save_intake(store.intake().model_copy(update={"run_id": graded.run_id, "job": None}))
    # D1: one submit triggers assessment, repository import and the automatic gap investigation.
    from proofcv.workflow.improve import grade_complete
    if grade_complete(graded):
        try:
            with st.status("Reading selected repositories and checking gaps…", expanded=False) as status:
                _, report = asyncio.run(improve.auto_investigate(store, settings, graded.run_id,
                                                                 repos_text=repos, account=account.strip(),
                                                                 qualification=qualification()))
                status.update(label="Assessment and improvement suggestions ready", state="complete")
        except WorkflowError as exc:
            st.warning(str(exc))  # a repo/agent problem never blocks the useful resume-only assessment
    st.session_state["show_saved_run"] = True
    go("Results")


def results_view(store, settings, run, posting):
    if run is None or run.mode != "grade":
        st.header("Resume assessment")
        st.info("Upload a resume and paste a job posting to see your resume match.")
        if st.button("Go to inputs"):
            go("Inputs")
        return
    policy = run.score_policy
    r10 = policy == "resume-evidence-v2"
    result = rubric_rows(run.requirements, run.matches, set(run.pending_requirements), score_policy=policy)

    # I3 common header: match headline, met/unresolved counts, important eligibility alerts and a
    # single screen-level Edit inputs — all shown once above the two tabs.
    _results_header(store, settings, run, result, r10)

    # I3: exactly two Results views. The shared header (score + Edit inputs) renders once above them.
    tabs = st.tabs(["Assessment", "Improvements"])
    with tabs[0]:
        _assessment_tab(store, run, result, r10, posting)
    with tabs[1]:
        if result.scored_total:
            _improvements_tab(store, settings, run, result)
        else:
            st.info("This posting has no scored qualifications, so there is no improvement plan to build.")


def _results_header(store, settings, run, result, r10):
    st.header("Resume assessment")
    headline, points = st.columns([1, 2], vertical_alignment="center")
    with headline:
        if result.overall is None:
            st.metric("Resume match", "Pending" if result.scored_total else "N/A")
        else:
            st.metric("Resume match", f"{result.overall:.1f}%")
    with points:
        if result.scored_total == 0:
            st.write("**No numerically assessed qualifications** in this posting.")
        elif result.pending:
            st.write(f"**{result.assessed} of {result.scored_total} requirements assessed** · "
                     f"{result.earned:g} of {result.maximum} points so far (partial).")
        else:
            earned = int(result.earned) if result.earned == int(result.earned) else result.earned
            met = sum(1 for r in result.rows if r.scored and not r.pending and _is_met(run, r.requirement_id))
            unresolved = result.scored_total - met
            st.write(f"**{earned} of {result.maximum} points** · {met} fully met · "
                     f"{unresolved} not fully evidenced.")
        counts = " · ".join(f"{name} {n}" for name, n in result.counts.items())
        if counts:
            st.caption(counts)
    if r10:
        st.caption("Based only on demonstrable qualifications; behavioral, preference and eligibility requirements "
                   "are shown separately and don't affect this score. Not an employer ATS score or interview "
                   "prediction.")
    else:
        st.caption("Previous scoring policy. Resume match reflects only what this resume states against the pasted "
                   "posting. It is not an employer ATS score or interview prediction.")
    # Important eligibility alerts stay visible outside the tabs.
    for row in result.rows:
        if row.category.value == "eligibility" and "not" in (row.assessment or "").casefold():
            st.warning(f"Eligibility · {row.label}: {row.assessment}")
    if result.pending:
        st.warning(f"{result.pending} requirement(s) are still Pending. The score appears once every "
                   "scored requirement is assessed.")
        problem = provider_problem(_grade_provider(store, settings, run), run)
        if st.button("Retry unfinished requirements", disabled=bool(problem)):
            _retry(store, settings, run)
    if st.button("Edit inputs"):
        go("Inputs")


def _is_met(run, requirement_id):
    match = next((m for m in run.matches if m.requirement_id == requirement_id), None)
    return match is not None and match.status.value == "direct"


def _assessment_tab(store, run, result, r10, posting):
    if r10:
        selected = _r10_sections(store, run, result)
    else:
        selected = _legacy_sections(run, result)
    if selected is not None:
        _detail(store, run, selected)
    with st.expander("Sources and assessment details"):
        usage = run.usage.get("grading", {})
        st.write(f"Policy · {run.score_policy}")
        st.write(f"Model grading calls · {usage.get('grade_batches', 0)}")
        st.write(f"Resume evidence follow-up tool calls · {usage.get('tool_calls', 0)}")
        excluded = len([r for r in result.rows if not r.scored])
        st.write(f"Non-scored requirements (behavioral / preference / eligibility / context) · {excluded}")
        st.caption("Your resume evidence was read locally over a scoped evidence service. No external sources "
                   "were used for the assessment.")
        if usage.get("error"):
            st.caption(f"Note · {usage['error'].replace('_', ' ')}")
        with st.expander("Job posting"):
            st.text(posting, width="stretch")


def _legacy_sections(run, result):
    # R9 layout: scored rubric table + filter, eligibility/other grouped below.
    scored = [row for row in result.rows if row.scored]
    extra = [row for row in result.rows if not row.scored]
    st.subheader("Job requirements")
    selected = _requirement_table(run, scored, "legacy")
    if extra:
        st.subheader("Eligibility and other criteria")
        for row in extra:
            label = row.assessment if row.category.value == "eligibility" else "Not scored"
            st.write(f"**{row.label}** · {row.priority} · {label}")
    return selected


def _r10_sections(store, run, result):
    # R10.4: Skills and experience (scored) + separate behavioral / preference / other groups.
    from proofcv.workflow.scoring import (GROUP_BEHAVIORAL, GROUP_OTHER, GROUP_PREFERENCE,
                                          GROUP_QUALIFICATION, r10_group)
    buckets = {GROUP_QUALIFICATION: [], GROUP_BEHAVIORAL: [], GROUP_PREFERENCE: [], GROUP_OTHER: []}
    for row in result.rows:
        buckets[r10_group(row)].append(row)
    st.subheader("Skills and experience")
    selected = _requirement_table(run, buckets[GROUP_QUALIFICATION], "quals", scored=True)
    picked = [selected] if selected is not None else []
    for title, group in (("Behavioral competencies", GROUP_BEHAVIORAL),
                         ("Motivation and working preferences", GROUP_PREFERENCE),
                         ("Eligibility and other criteria", GROUP_OTHER)):
        rows = buckets[group]
        if not rows:
            continue
        st.subheader(title)
        chosen = _requirement_table(run, rows, group, scored=False)
        if chosen is not None:
            picked.append(chosen)
    # One shared detail: prefer the qualification selection, else the last clicked group.
    return picked[0] if picked else None


def _requirement_table(run, rows, key, *, scored=True):
    if not rows:
        st.info("No requirements in this group.")
        return None
    visible = rows
    if scored:
        choices = ["All", "Required", "Preferred"]
        chosen_filter = st.radio("Show", choices, horizontal=True, label_visibility="collapsed",
                                 key=f"grade-filter-{run.run_id}-{key}")
        visible = [row for row in rows if chosen_filter == "All" or row.priority == chosen_filter]
        key = f"{key}-{chosen_filter}"
        if not visible:
            st.info("No requirements match this filter.")
            return None
    if scored:
        table = [{"Requirement": row.label, "Priority": row.priority, "Assessment": row.assessment,
                  "Score": score_string(row)} for row in visible]
        column_config = {"Score": st.column_config.TextColumn(width="small")}
    else:
        table = [{"Requirement": row.label, "Priority": row.priority, "Assessment": row.assessment}
                 for row in visible]
        column_config = None
    event = st.dataframe(table, width="stretch", hide_index=True, on_select="rerun",
                         selection_mode="single-row", column_config=column_config,
                         key=f"grade-grid-{run.run_id}-{key}")
    selected_rows = event.get("selection", {}).get("rows", []) if hasattr(event, "get") else []
    if not selected_rows:
        return None
    index = selected_rows[0] if selected_rows[0] < len(visible) else 0
    return visible[index]


def _detail(store, run, row):
    st.subheader("Selected requirement")
    requirement = next((r for r in run.requirements if r.requirement_id == row.requirement_id), None)
    match = next((m for m in run.matches if m.requirement_id == row.requirement_id), None)
    if requirement is None:
        st.info("Select a requirement from the table to see the detail.")
        return
    st.markdown(f"**{requirement.label}**")
    st.text(requirement.excerpt, width="stretch")
    if row.scored:
        st.write(f"{row.priority} · {row.assessment} · {score_string(row)}")
    else:
        st.write(f"{row.priority} · {row.assessment}")
    if match is not None:
        if row.pending:
            st.caption("Pending · not yet assessed.")
        else:
            st.caption(match.rationale)
            if match.gap:
                st.caption(f"Suggestion · {match.gap}")
        ids = list(dict.fromkeys(match.span_ids))
        if ids:
            st.markdown("**Resume evidence**")
            for key in ids:
                found = read_span(store, run.run_id, key)
                if found:
                    _, span = found
                    st.caption(span.locator)
                    st.text(span.excerpt, width="stretch")
        elif not row.pending:
            st.caption("No resume evidence was cited for this requirement.")


def _grade_provider(store, settings, run):
    resume_id = next((s.source_id for s in _resume_sources(store, run.run_id)), None)
    snapshot = resume_snapshot(store, resume_id) if resume_id else run
    return application_provider(settings, snapshot)


def _resume_sources(store, run_id):
    from proofcv.evidence.index import authorized_sources
    return [s for s in authorized_sources(store, run_id) if s.source_type == SourceType.RESUME]


def _retry(store, settings, run):
    provider = _grade_provider(store, settings, run)
    with st.status("Retrying unfinished requirements…", expanded=True) as status:
        try:
            graded = asyncio.run(run_grade(store, run, provider, resume=True))
            store.save_run(graded)
            status.update(label="Retry complete", state="complete")
            st.rerun()
        except WorkflowError as exc:
            status.update(label="Retry failed", state="error")
            st.error(str(exc))


# --- I3 unified Improvements page: one card per requirement, one clear next action ----------------

def _improvements_tab(store, settings, run, result):
    # Build one ordered view model keyed by requirement, then render one card per requirement with a
    # single next action: retry an incomplete check, answer a question, review a verified edit, or
    # generate a development activity. Shared changes/plans appear once with all affected labels.
    from proofcv.schemas import GapState, ReviewChoice
    from proofcv.workflow import research
    session = store.improvement_for(run.run_id)
    labels = {r.requirement_id: r.label for r in run.requirements}
    priorities = {r.requirement_id: r.category.value for r in run.requirements}

    gaps = {g.requirement_id: g for g in (session.gaps if session else ())}
    changes_by_req = {}
    for change in (session.changes if session else ()):
        for rid in change.requirement_ids:
            changes_by_req.setdefault(rid, change)
    plan = store.research_for(run.run_id)
    plan_targets = {t.requirement_id for t in research.build_skill_targets(store, run.run_id)}

    ordered = [row for row in result.rows if row.scored]
    ordered.sort(key=lambda row: 0 if priorities.get(row.requirement_id) == "required" else 1)

    rendered_changes = set()
    any_action = False
    for row in ordered:
        rid = row.requirement_id
        if _is_met(run, rid) and not row.pending:
            continue  # met rows need no improvement action
        any_action = True
        gap = gaps.get(rid)
        change = changes_by_req.get(rid)
        with st.container(border=True):
            prio = priorities.get(rid, "preferred").capitalize()
            st.markdown(f"**{row.label}**")
            st.caption(f"{prio} \u00b7 {score_string(row)}")
            if row.pending:
                _pending_card(store, settings, run, rid)
            elif change is not None and change.change_id not in rendered_changes:
                rendered_changes.add(change.change_id)
                _edit_card(store, settings, session, change, labels)
            elif gap is not None and gap.state == GapState.ASK and gap.question:
                _question_card(store, settings, session, gap)
            elif gap is not None and gap.state == GapState.SKIPPED and rid not in plan_targets:
                st.caption("You skipped this one. It stays skipped unless you re-run from Edit inputs.")
            elif rid in plan_targets:
                # I3/UX: an eligible document target leads with the plan. A genuinely failed or
                # incomplete evidence stage is offered once, quietly, as a secondary retry — never
                # a retry-only screen. "Based on your resume" is used when no check ran / no repo.
                _learning_card(store, settings, run, rid, labels, plan)
                _secondary_recovery(store, settings, session, rid, gap)
            elif gap is None or gap.state in {GapState.BLOCKED, GapState.UNCHECKED}:
                _recovery_card(store, settings, session, rid, gap)
            else:
                st.caption("Checked. No verified resume change was found for this requirement.")

    if not any_action:
        st.success("Your resume covers all scored requirements.")

    if session is not None and improve_selected(session):
        _review_section(store, settings, session, labels)

    _scope_details(store, session)


def improve_selected(session):
    from proofcv.workflow import improve
    return bool(improve.selected_changes(session))


def _pending_card(store, settings, run, rid):
    st.caption("This requirement is still being assessed.")
    problem = provider_problem(_grade_provider(store, settings, run), run)
    if problem:
        st.caption(problem)
    if st.button("Retry assessment", key=f"imp-pending-{rid}", disabled=bool(problem)):
        _retry(store, settings, run)


def _recovery_card(store, settings, session, rid, gap):
    # Incomplete / unavailable / unchecked: never implies missing experience (I2/I3).
    if session is None:
        st.caption("This evidence check hasn't run yet. Re-analyse from Edit inputs.")
        return
    reason = gap.reason if gap and gap.reason else "This evidence check hasn't finished yet."
    st.caption(f"We couldn't finish checking your evidence. {reason}")
    problem = _improve_problem(store, settings, session)
    if problem:
        st.caption(f"Check model settings \u00b7 {problem}")
        if st.button("Check model settings", key=f"imp-settings-{rid}"):
            go("Inputs")
        return
    if st.button("Retry evidence check", key=f"imp-retry-{rid}"):
        _run_investigation(store, settings, session, retry_ids=(rid,))


def _question_card(store, settings, session, gap):
    st.caption(gap.reason)
    st.write(gap.question)
    answer = st.text_input("Your answer", key=f"imp-ans-{gap.requirement_id}",
                           label_visibility="collapsed", placeholder="One sentence about what you did")
    cols = st.columns([1, 1, 3])
    if cols[0].button("Save answer", key=f"imp-conf-{gap.requirement_id}", type="primary"):
        _call(lambda s: asyncio.run(improve_answer(store, settings, s, gap.requirement_id, answer)), session)
    if cols[1].button("Skip", key=f"imp-skip-{gap.requirement_id}"):
        from proofcv.workflow import improve
        _call(lambda s: improve.skip_gap(store, s, gap.requirement_id), session)


def _edit_card(store, settings, session, change, labels):
    from proofcv.schemas import ReviewChoice
    from proofcv.workflow import improve
    others = [labels.get(k, k) for k in change.requirement_ids]
    if len(others) > 1:
        st.caption("Also addresses \u00b7 " + ", ".join(others))
    st.markdown("**Suggested wording**")
    st.success(change.claim.text)
    st.caption(change.claim.reason or "Independently verified against your authorised evidence.")
    picked = change.choice == ReviewChoice.SELECTED
    cols = st.columns([1, 1, 3])
    if cols[0].button("Decline" if picked else "Add to resume", key=f"imp-sel-{change.change_id}",
                      type="secondary" if picked else "primary"):
        _call(lambda s: improve.set_choice(store, s, change.change_id,
              ReviewChoice.DECLINED if picked else ReviewChoice.SELECTED), session)
    cols[1].caption("Added" if picked else "Not added")
    with st.expander("View evidence"):
        spans = change.claim.propositions[0].span_ids if change.claim.propositions else ()
        for ref in spans:
            found = read_span(store, session.evidence_run_id, ref)
            if found:
                _, span = found
                st.caption(span.locator)
                st.text(span.excerpt, width="stretch")


def _learning_card(store, settings, run, rid, labels, plan):
    # UX: lead with what the resume demonstrates and the uncovered component (never "you lack this"),
    # then one obvious primary action. The evidence recovery line is added separately as secondary.
    st.caption(_coverage_observation(run, rid))
    if plan is not None and plan.plan_status == "ready_model" and plan.recommendations:
        _plan_for_requirement(store, settings, run, plan, rid, labels)
        return
    if plan is not None and plan.plan_status == "model_error":
        readiness = plan.notes.startswith(("[configuration]", "[unqualified]", "[model_unavailable]",
                                           "[paid_budget]"))
        st.caption(plan.notes.split("] ", 1)[-1] if "]" in plan.notes else plan.notes)
        if readiness and st.button("Check model settings", key=f"plan-settings-{rid}"):
            go("Inputs")
            return
    st.caption("Uses AI credits. Public searches use general skill terms. Your score stays the same.")
    problem = _improve_problem(store, settings, store.improvement_for(run.run_id))
    if problem:
        st.caption(f"Check model settings \u00b7 {problem}")
        if st.button("Check model settings", key=f"plan-settings2-{rid}"):
            go("Inputs")
        return
    if st.button("Generate my improvement plan", key=f"plan-gen-{rid}", type="primary"):
        _generate_plan(store, settings, run)


def _coverage_observation(run, rid):
    # A plain-language line about what the resume demonstrates and the uncovered component, drawn
    # from the grader's own rationale/gap for this requirement. Never implies the person lacks ability.
    match = next((m for m in run.matches if m.requirement_id == rid), None)
    if match is not None and match.gap:
        base = match.rationale.strip() if match.rationale else ""
        return (f"{base} {match.gap}".strip() if base else match.gap)
    if match is not None and match.rationale:
        return match.rationale.strip()
    return "This part of the requirement isn't shown yet. Build evidence with a short practice activity."


def _secondary_recovery(store, settings, session, rid, gap):
    # UX secondary line beside an eligible plan action. "Based on your resume" when no check ran /
    # no repo was imported; a quiet retry only when a real stage actually failed and can resume.
    from proofcv.schemas import GapState
    if session is None or gap is None:
        st.caption("Based on your resume. We couldn't check additional evidence.")
        return
    if gap.state == GapState.BLOCKED:
        reason = gap.reason or "The evidence check didn't finish."
        cols = st.columns([3, 1], vertical_alignment="center")
        cols[0].caption(f"Based on your resume. {reason}")
        problem = _improve_problem(store, settings, session)
        if problem:
            cols[1].caption("Model unavailable")
        elif cols[1].button("Retry evidence check", key=f"imp-retry2-{rid}"):
            _run_investigation(store, settings, session, retry_ids=(rid,))
        return
    if gap.state == GapState.RELATED:
        st.caption("Partial coverage found. Some related evidence transfers; the rest needs practice.")
        return
    st.caption("Based on your resume. We couldn't check additional evidence.")


def _plan_for_requirement(store, settings, run, plan, rid, labels):
    project_names = _project_names(store, run.run_id)
    obs_by_id = {o.resource_id: o for o in plan.observations}
    recs = [r for r in plan.recommendations if rid in r.target_requirement_ids] or list(plan.recommendations)[:1]
    for position, rec in enumerate(recs[:3]):
        _render_recommendation(rec, position, labels, obs_by_id, project_names)
    with st.expander("Plan details"):
        st.caption(f"Plan status \u00b7 {plan.plan_status} \u00b7 lookup \u00b7 {plan.lookup_status}")
        st.caption(f"Search terms (generic, no PII) \u00b7 {', '.join(plan.terms) or 'none'}")
        st.caption("Uses AI credits. Your score stays the same.")
        if st.button("Regenerate plan", key=f"plan-regen-{rid}"):
            _generate_plan(store, settings, run)


def _generate_plan(store, settings, run):
    from proofcv.workflow import research
    # I1: build the qualified provider from the authorised original snapshot and pass it in; never a
    # silent unqualified fallback. This button is the only billable planning trigger.
    provider = _grade_provider(store, settings, run)
    problem = provider_problem(provider, run)
    if problem:
        st.error(f"Check model settings \u2014 {problem}")
        return
    with st.status("Planning your next steps with AI...", expanded=True) as status:
        try:
            plan = asyncio.run(research.run_research(store, settings, run.run_id, provider=provider))
        except WorkflowError as exc:
            status.update(label="Could not generate a plan", state="error")
            st.error(str(exc))
            return
        if plan.plan_status == "ready_model" and plan.recommendations:
            status.update(label="Plan ready", state="complete")
        else:
            status.update(label="The model did not return a usable plan", state="error")
    st.rerun()


def _improve_problem(store, settings, session):
    if session is None:
        return ""
    run = store.load_run(session.original_grade_id)
    if run is None:
        return ""
    return provider_problem(_grade_provider(store, settings, run[0]), run[0])


def _run_investigation(store, settings, session, *, retry_ids=None):
    from proofcv.workflow import improve
    with st.status("Checking your evidence...", expanded=True) as status:
        try:
            _, report = asyncio.run(improve.run_investigation(store, settings, session,
                                                              qualification=qualification(),
                                                              retry_ids=retry_ids))
            status.update(label="Evidence check complete", state="complete")
            st.rerun()
        except WorkflowError as exc:
            status.update(label="Evidence check could not complete", state="error")
            st.error(str(exc))


async def improve_answer(store, settings, session, requirement_id, answer):
    from proofcv.workflow import improve
    return await improve.answer_and_continue(store, settings, session, requirement_id, answer,
                                             qualification=qualification())


def _review_section(store, settings, session, labels):
    from proofcv.workflow import improve
    st.divider()
    st.subheader("Review revised resume")
    st.caption("Your original resume lines are preserved; the selected additions are appended.")
    for claim in improve.preview_claims(store, session):
        st.write(f"\u2022 {claim.text}")
    if session.phase != "approved" or not session.approval:
        if st.button("Approve and export", type="primary", key=f"imp-approve-{session.id}"):
            _call(lambda s: improve.approve(store, s), session)
        return
    if st.button("Export and compare", type="primary", key=f"imp-export-{session.id}"):
        with st.status("Rendering, checking and regrading the exported document...", expanded=True) as status:
            try:
                updated, docx, comparison = asyncio.run(
                    improve.export_and_regrade(store, settings, session, qualification=qualification()))
                st.session_state[f"imp-docx-{session.id}"] = docx
                st.session_state[f"imp-cmp-{session.id}"] = comparison
                status.update(label="Exported and regraded", state="complete")
            except WorkflowError as exc:
                status.update(label="Export failed", state="error")
                st.error(str(exc))
                return
    docx = st.session_state.get(f"imp-docx-{session.id}")
    comparison = st.session_state.get(f"imp-cmp-{session.id}")
    if comparison is not None:
        before = "N/A" if comparison.original is None else f"{comparison.original:.1f}%"
        after = "N/A" if comparison.revised is None else f"{comparison.revised:.1f}%"
        delta = "" if comparison.delta is None else f"  ({comparison.delta:+.1f} pts)"
        cols = st.columns(2)
        cols[0].metric("Original", before, help=f"{comparison.original_points:g} of {comparison.maximum} points")
        cols[1].metric("Revised", after, delta=delta or None)
        cols[1].caption(f"{comparison.revised_points:g} of {comparison.maximum} points")
        st.caption("Regraded against the original frozen rubric from the exported bytes. A lower score is valid.")
    if docx is not None:
        st.download_button("Download revised resume (DOCX)", docx, file_name="resume.docx",
                           mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                           key=f"imp-dl-{session.id}")


def _scope_details(store, session):
    if session is None:
        return
    from proofcv.workflow import improve
    sources = improve.imported_sources(store, session)
    with st.expander("Sources and details"):
        if not sources:
            st.caption("No repositories were imported. To add one, use Edit inputs.")
        for src in sources:
            st.markdown(f"**{src.title}** \u00b7 {src.kind.replace('_', ' ')} \u00b7 {src.span_count} searchable excerpt(s)")
            if src.preview:
                st.caption(f"\u201c{src.preview}\u201d")


def _call(fn, *args):
    try:
        fn(*args)
        st.rerun()
    except WorkflowError as exc:
        st.error(str(exc))


def _render_recommendation(rec, position, labels, obs_by_id, project_names):
    title = rec.title
    if rec.candidate_project_ref and rec.candidate_project_ref in project_names:
        title = title.replace("your existing project", project_names[rec.candidate_project_ref])
    container = st.container(border=True) if position == 0 else st.expander(f"Other option \u00b7 {title}")
    with container:
        if position == 0:
            st.markdown(f"**{title}**")
        gaps = ", ".join(labels.get(k, k) for k in rec.target_requirement_ids)
        st.caption(f"{rec.type.replace('_', ' ')} \u00b7 {rec.difficulty} \u00b7 {rec.estimated_hours} "
                   f"({rec.time_label}) \u00b7 addresses {gaps}")
        st.write(rec.why_relevant)
        for i, task in enumerate(rec.tasks, start=1):
            st.write(f"{i}. {task}")
        if rec.artifact:
            st.caption(f"Deliverable \u00b7 {rec.artifact}")
        if rec.acceptance_checks:
            st.caption("Done when \u00b7 " + "; ".join(rec.acceptance_checks))
        refs = [obs_by_id.get(ref) for ref in rec.source_refs]
        refs = [o for o in refs if o and o.url]
        if refs:
            with st.expander("View resources"):
                for obs in refs:
                    access = {"read": "read", "catalog_only": "suggested reading",
                              "metadata_only": "metadata only", "unavailable": "could not check"}.get(
                                  obs.access, obs.access)
                    st.markdown(f"[{obs.title or obs.url}]({obs.url}) \u00b7 {obs.publisher} \u00b7 {access}")
        else:
            st.caption("No verified references \u2014 this is an AI-generated plan.")
        if rec.limitation:
            st.caption(f"\u26a0 {rec.limitation}")


def _project_names(store, original_grade_id):
    session = store.improvement_for(original_grade_id)
    if session is None:
        return {}
    from proofcv.workflow import improve
    names = {}
    for i, src in enumerate((s for s in improve.imported_sources(store, session) if s.kind == "repo"), start=1):
        names[f"project_{i}"] = src.title
    return names
