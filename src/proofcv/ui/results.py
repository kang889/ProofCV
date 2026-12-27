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
    st.header("Resume assessment")
    st.caption("Upload your resume and paste a job posting. ProofCV compares the resume to this posting only.")
    problem = provider_block(settings)

    upload = st.file_uploader("1. Resume (PDF or DOCX)", RESUME_TYPES,
                              help="We read the resume text locally. Contact details are not sent to the model.")
    if draft.master:
        st.caption(f"Selected resume · {draft.master.title}")
    job_text = st.text_area("2. Job posting", value=draft.job_input, height=240,
                            key="grade-job-input",
                            help="Paste the full posting text, up to 20,000 characters.")
    analyse = st.button("Analyse resume", type="primary", disabled=bool(problem))
    if analyse:
        _analyse(store, settings, draft, upload, job_text)


def provider_block(settings):
    # Only a plain blocking explanation when the model is genuinely unavailable; otherwise nothing.
    if settings.provider != "openai":
        return ""
    if settings.provider_error:
        st.warning("The model provider is not configured: " + settings.provider_error)
        return settings.provider_error
    return ""


def _analyse(store, settings, draft, upload, job_text):
    from proofcv.ingest.intake import import_input, load_intake
    draft = load_intake(store) if store.intake() else draft
    if not upload and not draft.master:
        st.error("Upload a readable PDF or DOCX resume to continue.")
        return
    if not job_text.strip():
        st.error("Paste the job posting text to continue.")
        return
    if upload:
        item = import_input(store, "master_resume", "file", upload.getvalue(), name=upload.name)
        if item.status != "ready":
            st.error(item.notice or "That resume could not be read. Try a text-based PDF, DOCX or TXT file.")
            return
        from proofcv.ingest.intake import attach
        draft = attach(draft, item)
        store.save_intake(draft)
    job = import_input(store, "job", "text", job_text)
    if job.status not in {"ready", "needs_review"}:
        st.error(job.notice or "That job posting could not be read. Paste the posting text and try again.")
        return
    from proofcv.ingest.intake import attach
    draft = attach(draft, job)
    store.save_intake(draft.model_copy(update={"job_input": job_text}))
    graded = run_grade_journey(store, settings, draft.master.source_id, job.preview, job.source_id)
    if graded is not None:
        store.save_intake(store.intake().model_copy(update={"run_id": graded.run_id, "job": None}))
        st.session_state["show_saved_run"] = True
        go("Results")


def results_view(store, settings, run, posting):
    st.header("Resume assessment")
    if run is None or run.mode != "grade":
        st.info("Upload a resume and paste a job posting to see your resume match.")
        if st.button("Go to inputs"):
            go("Inputs")
        return
    policy = run.score_policy
    r10 = policy == "resume-evidence-v2"
    result = rubric_rows(run.requirements, run.matches, set(run.pending_requirements), score_policy=policy)

    # 1. Prominent Resume match headline + points + counts (R9.4 / R10.4).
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
            st.write(f"**{earned} of {result.maximum} points** across {result.scored_total} scored requirements.")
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
    if result.pending:
        st.warning(f"{result.pending} requirement(s) are still Pending. The score appears once every "
                   "scored requirement is assessed.")
        problem = provider_problem(_grade_provider(store, settings, run), run)
        if st.button("Retry unfinished requirements", disabled=bool(problem)):
            _retry(store, settings, run)

    if r10:
        selected = _r10_sections(store, run, result)
    else:
        selected = _legacy_sections(run, result)
    if selected is not None:
        _detail(store, run, selected)

    # R11: the improvement workflow lives on the Results screen, only when the baseline is complete.
    from proofcv.workflow.improve import grade_complete
    if grade_complete(run) and result.scored_total:
        _improvement_section(store, settings, run)

    with st.expander("How it was assessed"):
        usage = run.usage.get("grading", {})
        st.write(f"Policy · {policy}")
        st.write(f"Model grading calls · {usage.get('grade_batches', 0)}")
        st.write(f"Resume evidence follow-up tool calls · {usage.get('tool_calls', 0)}")
        excluded = len([r for r in result.rows if not r.scored])
        st.write(f"Non-scored requirements (behavioral / preference / eligibility / context) · {excluded}")
        st.caption("Your resume evidence was read locally over a scoped evidence service. No external sources "
                   "were used.")
        if usage.get("error"):
            st.caption(f"Note · {usage['error'].replace('_', ' ')}")
        with st.expander("Job posting"):
            st.text(posting, width="stretch")

    if st.button("Edit inputs"):
        go("Inputs")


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


# --- R11 improvement workflow on the Results screen -----------------------------------------------

def _improvement_section(store, settings, run):
    from proofcv.schemas import GapState, ReviewChoice
    from proofcv.workflow import improve

    st.divider()
    st.subheader("Improve this resume")
    st.caption("Optionally add evidence you can truthfully back up. Only the text you approve into the exported "
               "document can change the score — discoveries and confirmations never add points on their own.")
    session = store.improvement_for(run.run_id)
    if session is None:
        if st.button("Start improving", type="primary"):
            try:
                improve.start_session(store, settings, run.run_id)
                st.rerun()
            except WorkflowError as exc:
                st.error(str(exc))
        return

    labels = {r.requirement_id: r.label for r in run.requirements}

    with st.expander("Add evidence (optional)", expanded=not session.changes):
        st.caption("Add only evidence you can truthfully back up. A public page or repo, or pasted text. "
                   "URLs alone are not proof of ownership.")
        portfolio = st.text_input("Portfolio URL or pasted text", key=f"imp-port-{session.id}",
                                  help="A public HTTPS link is fetched and parsed; anything else is treated as text.")
        if st.button("Add portfolio evidence", key=f"imp-add-{session.id}"):
            try:
                improve.add_portfolio(store, session, portfolio)
                st.rerun()
            except WorkflowError as exc:
                st.error(str(exc))
        repo = st.text_input("GitHub repository (owner/repo or URL)", key=f"imp-repo-{session.id}")
        account = st.text_input("Your GitHub username (optional, for contribution attribution)",
                               key=f"imp-acct-{session.id}",
                               help="Only signed commits by this account are used to attribute work.")
        if st.button("Add GitHub repository", key=f"imp-addrepo-{session.id}"):
            with st.status("Fetching the public repository…", expanded=False) as status:
                try:
                    improve.add_github_repo(store, session, repo, account=account.strip())
                    status.update(label="Repository indexed", state="complete")
                    st.rerun()
                except WorkflowError as exc:
                    status.update(label="Could not add the repository", state="error")
                    st.error(str(exc))

    st.markdown("**Gaps to improve**")
    for gap in session.gaps:
        label = labels.get(gap.requirement_id, gap.requirement_id)
        with st.container(border=True):
            st.markdown(f"**{label}** · {gap.state.value.replace('_', ' ')}")
            if gap.reason:
                st.caption(gap.reason)
            cols = st.columns(3)
            if gap.state == GapState.UNCHECKED:
                if cols[0].button("Investigate", key=f"imp-inv-{gap.requirement_id}"):
                    _run(lambda: improve.investigate_gap(store, settings, session, gap.requirement_id),
                         "Investigating…")
            if gap.state == GapState.ASK and gap.question:
                st.write(gap.question)
                answer = st.text_input("Your answer", key=f"imp-ans-{gap.requirement_id}")
                if cols[0].button("Confirm", key=f"imp-conf-{gap.requirement_id}"):
                    _call(improve.add_confirmation, store, session, gap.requirement_id, answer)
            if gap.state in {GapState.SUPPORTED, GapState.CONFIRMED}:
                if cols[0].button("Suggest a change", key=f"imp-prop-{gap.requirement_id}"):
                    _run(lambda: improve.propose_change(store, settings, session, gap.requirement_id),
                         "Drafting a cited change…")
            if gap.next_action:
                st.caption(f"Next step · {gap.next_action}")
            if gap.state not in {GapState.SKIPPED, GapState.CONFIRMED, GapState.SUPPORTED}:
                if cols[1].button("Skip", key=f"imp-skip-{gap.requirement_id}"):
                    _call(improve.skip_gap, store, session, gap.requirement_id)

    if session.changes:
        st.markdown("**Suggested changes**")
        for change in session.changes:
            with st.container(border=True):
                st.write(change.claim.text)
                st.caption("Suggested addition · " + ", ".join(labels.get(k, k) for k in change.requirement_ids))
                cols = st.columns(2)
                picked = change.choice == ReviewChoice.SELECTED
                if cols[0].button("Decline" if picked else "Select",
                                  key=f"imp-sel-{change.change_id}"):
                    _call(improve.set_choice, store, session, change.change_id,
                          ReviewChoice.DECLINED if picked else ReviewChoice.SELECTED)
                st.caption(f"Status · {change.choice.value}")

        if improve.selected_changes(session):
            _preview_and_export(store, settings, session, labels)


def _preview_and_export(store, settings, session, labels):
    from proofcv.workflow import improve
    st.markdown("**Preview and approve**")
    for claim in improve.preview_claims(store, session):
        st.write(f"• {claim.text}")
    if session.phase != "approved" or not session.approval:
        if st.button("Approve complete resume", type="primary", key=f"imp-approve-{session.id}"):
            _call(improve.approve, store, session)
        return
    if st.button("Export and compare", type="primary", key=f"imp-export-{session.id}"):
        with st.status("Rendering, checking and regrading…", expanded=True) as status:
            try:
                updated, docx, comparison = asyncio.run(improve.export_and_regrade(store, settings, session))
                st.session_state[f"imp-docx-{session.id}"] = docx
                st.session_state[f"imp-cmp-{session.id}"] = comparison
                status.update(label="Done", state="complete")
            except WorkflowError as exc:
                status.update(label="Export failed", state="error")
                st.error(str(exc))
                return
    docx = st.session_state.get(f"imp-docx-{session.id}")
    comparison = st.session_state.get(f"imp-cmp-{session.id}")
    if comparison is not None:
        before = "N/A" if comparison.original is None else f"{comparison.original:.1f}%"
        after = "N/A" if comparison.revised is None else f"{comparison.revised:.1f}%"
        delta = "" if comparison.delta is None else f" ({comparison.delta:+.1f} pts)"
        st.success(f"Before · {before}  →  After · {after}{delta}")
        st.caption("The revised document was regraded against the original frozen rubric. A lower score is valid.")
    if docx is not None:
        st.download_button("Download revised resume (DOCX)", docx, file_name="resume.docx",
                           mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                           key=f"imp-dl-{session.id}")


def _run(action, label):
    with st.status(label, expanded=False) as status:
        try:
            action()
            status.update(label="Done", state="complete")
            st.rerun()
        except WorkflowError as exc:
            status.update(label="Could not complete", state="error")
            st.error(str(exc))


def _call(fn, *args):
    try:
        fn(*args)
        st.rerun()
    except WorkflowError as exc:
        st.error(str(exc))
