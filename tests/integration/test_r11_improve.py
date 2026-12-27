"""R11 golden improvement journey over the real grade/regrade path and demo verifier.

Covers the P6 definition of done end-to-end on synthetic data with no paid calls:
grade → start session → consented evidence → investigate a gap → confirm an ambiguous
attribution → propose a cited change → approve → export DOCX → regrade on the frozen
rubric → before/after comparison. Also exercises isolation and failure paths.
"""
import asyncio

import pytest

from proofcv.config import Settings
from proofcv.ingest.profile import add_document
from proofcv.schemas import GapState, Profile, ReviewChoice, SourceType, Verdict
from proofcv.storage import Storage
from proofcv.workflow import improve
from proofcv.workflow.grade import resume_snapshot, run_grade, start_grade
from proofcv.workflow.service import provider_for
from proofcv.workflow.state import WorkflowError

POSTING = "\n".join([
    "Requirements",
    "Required: Python",
    "Required: SQL",
    "Eligibility: Authorized to work locally",
])
# Resume demonstrates Python directly but NOT SQL — SQL is the improvable gap.
RESUME = "\n".join([
    "Wrote Python scripts for a synthetic inventory project.",
    "Documented the local workload for the team.",
])


def _graded(tmp_path):
    store = Storage(tmp_path / "r11.sqlite3")
    store.initialize()
    resume, original = add_document(store, "resume.txt", RESUME.encode(), SourceType.RESUME)
    job, _ = add_document(store, "job.txt", POSTING.encode(), SourceType.JOB)
    profile = Profile(name="Alex Sample", contact="alex@example.test",
                      sources=(resume.source_id,), original=original)
    store.save_profile(profile)
    settings = Settings()  # demo provider, no paid calls
    run = asyncio.run(start_grade(store, settings, resume.source_id, POSTING, job_source_id=job.source_id))
    provider = provider_for(settings, resume_snapshot(store, resume.source_id))
    graded = asyncio.run(run_grade(store, run, provider))
    store.save_run(graded)
    return store, settings, graded


def test_golden_improvement_journey(tmp_path):
    store, settings, grade = _graded(tmp_path)
    # Session is created exactly once and bound to the grade.
    session = improve.start_session(store, settings, grade.run_id)
    assert session.evidence_run_id and session.evidence_run_id != grade.run_id
    assert improve.start_session(store, settings, grade.run_id).id == session.id  # idempotent

    # A SQL gap is queued (Python is met directly and is NOT a gap).
    sql = next(g for g in session.gaps if store.load_run(session.evidence_run_id)[0]
               .requirements[[r.requirement_id for r in grade.requirements].index(g.requirement_id)].label == "SQL")
    assert sql.state == GapState.UNCHECKED

    # No evidence selected yet → investigating the gap finds nothing.
    session = asyncio.run(improve.investigate_gap(store, settings, session, sql.requirement_id))
    found = next(g for g in session.gaps if g.requirement_id == sql.requirement_id)
    assert found.state in {GapState.NONE_FOUND, GapState.RELATED}
    assert found.next_action  # a practical task is offered

    # Candidate confirms the ambiguous attribution: a dated CONFIRMATION source scoped to the gap.
    session = improve.add_confirmation(store, session, sql.requirement_id,
                                       "Wrote SQL queries to aggregate the synthetic inventory tables.")
    confirmed = next(g for g in session.gaps if g.requirement_id == sql.requirement_id)
    assert confirmed.state == GapState.CONFIRMED and confirmed.refs

    # Propose a cited change; it is independently verified (demo accepts the exact declaration).
    session = asyncio.run(improve.propose_change(store, settings, session, sql.requirement_id))
    change = next(c for c in session.changes if sql.requirement_id in c.requirement_ids)
    assert change.claim.verdict == Verdict.SUPPORTED

    # Review: select it, approve the complete preview.
    session = improve.set_choice(store, session, change.change_id, ReviewChoice.SELECTED)
    session = improve.approve(store, session)
    assert session.phase == "approved" and session.approval

    # Export + regrade on the frozen rubric; the comparison is real.
    session, docx, comparison = asyncio.run(improve.export_and_regrade(store, settings, session))
    assert docx[:2] == b"PK"  # a real DOCX (zip) container
    assert session.revised_grade_id and session.revised_grade_id != grade.run_id
    assert comparison.maximum == improve.compare(grade, grade).maximum  # identical frozen maxima
    # The revised document now states SQL, so the revised score is >= original.
    assert comparison.original is not None and comparison.revised is not None
    assert comparison.revised >= comparison.original


def test_original_score_never_changes(tmp_path):
    store, settings, grade = _graded(tmp_path)
    before = store.load_run(grade.run_id)[0]
    session = improve.start_session(store, settings, grade.run_id)
    # The original grade run's matches/pending are untouched by session creation.
    after = store.load_run(grade.run_id)[0]
    assert before.matches == after.matches
    assert before.pending_requirements == after.pending_requirements
    assert session.original_grade_id == grade.run_id


def test_evidence_run_is_isolated_from_grade(tmp_path):
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    session = improve.add_portfolio_text(store, session, "Portfolio", "Built a SQL reporting dashboard.")
    grade_sources = store.run_source_ids(grade.run_id)
    evidence_sources = store.run_source_ids(session.evidence_run_id)
    # The portfolio source is authorised for the evidence run only, never the grade.
    portfolio = (evidence_sources - grade_sources)
    assert portfolio and not (portfolio & grade_sources)


def test_stale_revision_is_rejected(tmp_path):
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    # Two concurrent reads at the same revision; the second write is stale.
    improve.add_portfolio_text(store, session, "A", "Built one SQL report.")
    with pytest.raises(ValueError):
        store.save_improvement(session.model_copy(update={"revision": session.revision + 1}),
                               expected_revision=session.revision)


def test_approve_requires_a_selected_change(tmp_path):
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    with pytest.raises(WorkflowError):
        improve.approve(store, session)


def test_revoking_source_invalidates_dependent_change(tmp_path):
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    sql = session.gaps[0]
    session = improve.add_confirmation(store, session, sql.requirement_id, "Wrote SQL joins on synthetic tables.")
    session = asyncio.run(improve.propose_change(store, settings, session, sql.requirement_id))
    assert session.changes
    # Find the confirmation SOURCE id behind the gap's span ref, then revoke it.
    from proofcv.evidence.index import read_span
    span_ref = next(g for g in session.gaps if g.requirement_id == sql.requirement_id).refs[-1]
    confirmation_source = read_span(store, session.evidence_run_id, span_ref)[0].source_id
    session = improve.revoke_source(store, session, confirmation_source)
    # The dependent change and the approval are gone.
    assert not any(sql.requirement_id in c.requirement_ids for c in session.changes)
    assert session.approval == ""
