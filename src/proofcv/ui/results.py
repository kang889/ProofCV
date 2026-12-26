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
