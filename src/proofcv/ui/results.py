"""R9 rubric-first Results view and the simplified grade Inputs runner (readable native UI)."""
import asyncio

import streamlit as st

from proofcv.evidence.index import read_span
from proofcv.schemas import SourceType
from proofcv.ui.provider import application_provider, provider_problem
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
                                                                 repos_text=repos, account=account.strip()))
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
    from proofcv.workflow.improve import grade_complete

    # D2 common header: match headline, met/unresolved counts, important eligibility alerts and a
    # single screen-level Edit inputs — all shown once above the three tabs.
    _results_header(store, settings, run, result, r10)

    # D2: exactly three Results views; default to Assessment for a new run.
    tabs = st.tabs(["Assessment", "Improve resume", "Build skills"])
    with tabs[0]:
        _assessment_tab(store, run, result, r10, posting)
    with tabs[1]:
        if grade_complete(run) and result.scored_total:
            _improvement_section(store, settings, run)
        else:
            st.info("Finish the assessment above before improving the resume.")
    with tabs[2]:
        if grade_complete(run) and result.scored_total:
            _build_skills_tab(store, settings, run, result)
        else:
            st.info("Complete the assessment to see a skill-development plan.")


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


# --- R11 improvement workflow on the Results screen (coordinated single action) -------------------

def _improvement_section(store, settings, run):
    from proofcv.workflow import improve

    session = store.improvement_for(run.run_id)
    if session is None:
        st.info("No improvement session yet. Re-run the assessment from Inputs to investigate gaps.")
        return

    labels = {r.requirement_id: r.label for r in run.requirements}

    # D1/D2: investigation ran automatically on submit. No add-evidence forms and no manual
    # "Find evidence" button on the normal path — only a bounded Continue/Retry when work is unfinished.
    from proofcv.schemas import GapState
    unchecked = [g for g in session.gaps if g.state == GapState.UNCHECKED]
    blocked = [g for g in session.gaps if g.state == GapState.BLOCKED]
    if unchecked or blocked:
        n = len(unchecked) + len(blocked)
        st.caption(f"{n} requirement(s) still need investigation (budget-bounded or a transient failure).")
        if st.button("Continue investigating", key=f"imp-cont-{session.id}"):
            _run_investigation(store, settings, session)

    # Clarification questions + verified suggestions (the core of this tab).
    _findings(store, settings, session, labels)
    if session.changes:
        _suggestions(store, settings, session, labels, run)
    else:
        st.info("No verified changes found yet. Answer any question above, or see the Build skills tab "
                "for ways to develop the missing experience.")

    # Preview, approve, export, before/after.
    if improve.selected_changes(session):
        _preview_and_export(store, settings, session, labels)
    elif session.changes:
        st.info("Select at least one suggestion above to preview and approve the revised resume.")

    _source_details(store, session)


def _source_details(store, session):
    # D2: read-only, collapsed confirmation of what was imported — never an add/import form.
    from proofcv.workflow import improve
    sources = improve.imported_sources(store, session)
    with st.expander("Candidate sources"):
        if not sources:
            st.caption("No repositories were imported. The assessment stands on the resume alone. "
                       "To add repositories, use Edit inputs.")
            return
        for src in sources:
            st.markdown(f"**{src.title}** · {src.kind.replace('_', ' ')} · {src.span_count} searchable excerpt(s)")
            if src.preview:
                st.caption(f"“{src.preview}”")
        st.caption("To change or remove a repository, use Edit inputs.")


def _run_investigation(store, settings, session):
    from proofcv.workflow import improve
    with st.status("Investigating gaps with your authorised evidence…", expanded=True) as status:
        try:
            _, report = asyncio.run(improve.run_investigation(store, settings, session))
            for line in report.steps:
                st.write("• " + line)
            summary = (f"Investigated {report.investigated} gap(s): {report.suggested} suggestion(s), "
                       f"{report.questions} question(s), {report.none_found} with no supporting evidence.")
            status.update(label=summary, state="complete")
            st.rerun()
        except WorkflowError as exc:
            status.update(label="Investigation could not complete", state="error")
            st.error(str(exc))


def _findings(store, settings, session, labels):
    from proofcv.schemas import GapState
    from proofcv.workflow import improve
    investigated = [g for g in session.gaps if g.state not in {GapState.UNCHECKED}]
    if not investigated:
        return
    st.markdown("**What the agent found**")
    # Clarification questions first — these are the only interactive pauses.
    for gap in session.gaps:
        if gap.state == GapState.ASK and gap.question:
            with st.container(border=True):
                st.markdown(f"**{labels.get(gap.requirement_id, gap.requirement_id)}** · needs your input")
                st.caption(gap.reason)
                st.write(gap.question)
                answer = st.text_input("Your answer", key=f"imp-ans-{gap.requirement_id}")
                cols = st.columns(2)
                if cols[0].button("Answer and continue", key=f"imp-conf-{gap.requirement_id}"):
                    _call(lambda s: asyncio.run(improve_answer(store, settings, s, gap.requirement_id, answer)),
                          session)
                if cols[1].button("Skip this one", key=f"imp-skip-{gap.requirement_id}"):
                    _call(lambda s: improve.skip_gap(store, s, gap.requirement_id), session)
    # Other outcomes, read-only, grouped by meaning.
    for gap in session.gaps:
        if gap.state in {GapState.RELATED, GapState.NONE_FOUND, GapState.BLOCKED, GapState.SKIPPED}:
            label = labels.get(gap.requirement_id, gap.requirement_id)
            with st.container(border=True):
                human = {GapState.RELATED: "related evidence only",
                         GapState.NONE_FOUND: "not evidenced in your sources",
                         GapState.BLOCKED: "evidence service unavailable — use Continue investigating",
                         GapState.SKIPPED: "skipped by you"}[gap.state]
                st.markdown(f"**{label}** · {human}")
                if gap.reason:
                    st.caption(gap.reason)
                if gap.next_action:
                    st.caption(f"Suggested next step · {gap.next_action}")


async def improve_answer(store, settings, session, requirement_id, answer):
    from proofcv.workflow import improve
    return await improve.answer_and_continue(store, settings, session, requirement_id, answer)


def _suggestions(store, settings, session, labels, run):
    from proofcv.schemas import ReviewChoice
    from proofcv.workflow import improve
    st.markdown("**Suggested resume improvements**")
    for change in session.changes:
        with st.container(border=True):
            st.caption("For requirement · " + ", ".join(labels.get(k, k) for k in change.requirement_ids))
            st.markdown("**Add this line:**")
            st.success(change.claim.text)
            with st.expander("Why this is supported"):
                st.caption(change.claim.reason or "Independently verified against your authorised evidence.")
            picked = change.choice == ReviewChoice.SELECTED
            cols = st.columns(2)
            if cols[0].button("Remove from resume" if picked else "Add to resume",
                              key=f"imp-sel-{change.change_id}", type="primary" if not picked else "secondary"):
                _call(lambda s: improve.set_choice(store, s, change.change_id,
                      ReviewChoice.DECLINED if picked else ReviewChoice.SELECTED), session)
            cols[1].caption(f"Status · {'added' if picked else change.choice.value}")


def _preview_and_export(store, settings, session, labels):
    from proofcv.workflow import improve
    st.markdown("**Preview and approve the revised resume**")
    st.caption("Your original resume lines are preserved; the selected additions are appended.")
    for claim in improve.preview_claims(store, session):
        st.write(f"• {claim.text}")
    if session.phase != "approved" or not session.approval:
        if st.button("Approve complete resume", type="primary", key=f"imp-approve-{session.id}"):
            _call(lambda s: improve.approve(store, s), session)
        return
    if st.button("Export and compare", type="primary", key=f"imp-export-{session.id}"):
        with st.status("Rendering, checking and regrading the exported document…", expanded=True) as status:
            try:
                updated, docx, comparison = asyncio.run(improve.export_and_regrade(store, settings, session))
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
        st.markdown("**Before and after**")
        before = "N/A" if comparison.original is None else f"{comparison.original:.1f}%"
        after = "N/A" if comparison.revised is None else f"{comparison.revised:.1f}%"
        delta = "" if comparison.delta is None else f"  ({comparison.delta:+.1f} pts)"
        cols = st.columns(2)
        cols[0].metric("Original", before,
                       help=f"{comparison.original_points:g} of {comparison.maximum} points")
        cols[1].metric("Revised", after, delta=delta or None)
        cols[1].caption(f"{comparison.revised_points:g} of {comparison.maximum} points")
        st.caption("The revised document was regraded against the original frozen rubric from the exported bytes. "
                   "The change is computed from points, not rounded percentages. A lower score is valid — the "
                   "comparison is honest, not inflated.")
    if docx is not None:
        st.download_button("Download revised resume (DOCX)", docx, file_name="resume.docx",
                           mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                           key=f"imp-dl-{session.id}")


def _call(fn, *args):
    try:
        fn(*args)
        st.rerun()
    except WorkflowError as exc:
        st.error(str(exc))


# --- D3/D4 Build skills tab ------------------------------------------------------------------------

def _build_skills_tab(store, settings, run, result):
    from proofcv.workflow import research
    targets = research.build_skill_targets(store, run.run_id)
    # D3/D4 simplified header: a count from the actual target state, one primary action.
    st.subheader("Build skills")
    st.write(f"**{len(targets)} requirement(s) to improve**")
    plan = store.research_for(run.run_id)
    stale = plan is not None and research.is_stale(store, plan)

    st.caption("Uses your configured AI to plan next steps from your gaps and existing work. "
               "May use credits; public searches use only general skill terms. Plans never change your score.")
    label = "Get my improvement plan" if plan is None or stale else "Regenerate plan"
    if st.button(label, key=f"research-{run.run_id}", type="primary", disabled=not targets):
        with st.status("Planning your next steps with AI…", expanded=True) as status:
            try:
                plan = asyncio.run(research.run_research(store, settings, run.run_id))
                status.update(label="Plan ready", state="complete")
            except WorkflowError as exc:
                status.update(label="Could not generate a plan", state="error")
                st.error(str(exc))
                return
            st.rerun()
    if not targets:
        st.info("No confirmed skill gaps to plan. Either every scored requirement is met, or the gaps "
                "still need investigation on the Improve resume tab.")
        return
    if stale:
        st.warning("Your inputs or gaps changed since this plan was generated. Regenerate for a fresh plan.")
    if plan is None:
        return
    _render_research_plan(store, run, plan)


def _render_research_plan(store, run, plan):
    from proofcv.workflow import research
    labels = {r.requirement_id: r.label for r in run.requirements}
    # Distinct plan-generation status vs lookup status (D4).
    if plan.plan_status == "no_targets" or plan.status == "no_targets":
        st.info(plan.notes or "No confirmed skill gaps to plan.")
        return
    if plan.plan_status == "model_error" or not plan.recommendations:
        st.error(plan.notes or "The planning model did not return a usable plan. Try again.")
        return
    project_names = _project_names(store, run.run_id)
    verified_refs = any(o.url for o in plan.observations)
    if not verified_refs:
        st.caption("ℹ **AI-generated plan — references not verified.**")
    obs_by_id = {o.resource_id: o for o in plan.observations}
    for position, rec in enumerate(plan.recommendations):
        _render_recommendation(rec, position, labels, obs_by_id, project_names)
    with st.expander("Learning plan details"):
        st.caption(f"Plan status · {plan.plan_status} · lookup · {plan.lookup_status}")
        st.caption(f"Search terms (generic, no PII) · {', '.join(plan.terms) or 'none'}")
        st.caption(f"Resources observed · {len(plan.observations)}")
        st.caption("Learning plans are never added to your resume evidence or score.")


def _render_recommendation(rec, position, labels, obs_by_id, project_names):
    heading = "Recommended first" if position == 0 else "Alternative"
    with st.container(border=True):
        st.markdown(f"**{heading}**")
        title = rec.title
        # Hydrate an opaque project ref to its real local name only when valid.
        if rec.candidate_project_ref and rec.candidate_project_ref in project_names:
            title = title.replace("your existing project", project_names[rec.candidate_project_ref])
        st.markdown(f"### {title}")
        gaps = ", ".join(labels.get(k, k) for k in rec.target_requirement_ids)
        st.caption(f"{rec.type.replace('_', ' ')} · {rec.difficulty} · {rec.estimated_hours} "
                   f"({rec.time_label})")
        st.caption(f"Addresses · {gaps}")
        st.write(f"**Why this:** {rec.why_relevant}")
        if rec.prerequisites:
            st.caption("Prerequisites · " + "; ".join(rec.prerequisites))
        if rec.tasks:
            st.markdown("**Tasks**")
            for i, task in enumerate(rec.tasks, start=1):
                st.write(f"{i}. {task}")
        if rec.artifact:
            st.write(f"**Deliverable:** {rec.artifact}")
        if rec.acceptance_checks:
            st.write("**Done when:** " + "; ".join(rec.acceptance_checks))
        refs = [obs_by_id.get(ref) for ref in rec.source_refs]
        refs = [o for o in refs if o and o.url]
        if refs:
            st.markdown("**Resources**")
            for obs in refs:
                access = {"read": "read", "catalog_only": "link", "metadata_only": "metadata only",
                          "unavailable": "could not check"}.get(obs.access, obs.access)
                st.markdown(f"🔗 [{obs.title or obs.url}]({obs.url}) · {obs.publisher} · {access}")
                if obs.notes:
                    st.caption(obs.notes)
        else:
            st.caption("No verified references — this plan is AI-generated.")
        if rec.limitation:
            st.caption(f"⚠ Limits: {rec.limitation}")


def _project_names(store, original_grade_id):
    # Map opaque project refs (project_1, …) to real imported-repo display names for local hydration.
    session = store.improvement_for(original_grade_id)
    if session is None:
        return {}
    from proofcv.workflow import improve
    names = {}
    for i, src in enumerate((s for s in improve.imported_sources(store, session) if s.kind == "repo"), start=1):
        names[f"project_{i}"] = src.title
    return names
