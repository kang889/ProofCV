"""R9 offline: the grade-specific LangGraph runs over REAL local MCP (grade-scoped tools), grades
the full resume packet and scores. Demo model, no paid calls."""
import asyncio

from proofcv.config import Settings
from proofcv.ingest.profile import add_document
from proofcv.schemas import SourceType, Status, digest
from proofcv.storage import Storage
from proofcv.workflow.grade import resume_snapshot, run_grade, start_grade
from proofcv.workflow.scoring import rubric_rows
from proofcv.workflow.service import provider_for


POSTING = "\n".join([
    "Responsibilities",
    "- Write Python scripts",
    "- Review pull requests",
    "Requirements",
    "Required: Python or C++",
    "Required: SQL and Git",
    "- Docker",
    "- Kubernetes",
    "Preferred qualifications",
    "- Pytest",
    "Eligibility: Authorized to work locally",
])

RESUME = "\n".join([
    "Wrote Python scripts for a synthetic inventory project.",
    "Reviewed pull requests from teammates.",
    "Wrote SQL queries and tracked changes with Git.",
    "Containerised the app with Docker for local practice.",
    "Added Pytest cases for the service.",
])


def _grade(tmp_path):
    store = Storage(tmp_path / "grade.sqlite3")
    store.initialize()
    resume, _ = add_document(store, "resume.txt", RESUME.encode(), SourceType.RESUME)
    job, _ = add_document(store, "job.txt", POSTING.encode(), SourceType.JOB)
    settings = Settings()  # demo provider
    run = asyncio.run(start_grade(store, settings, resume.source_id, POSTING, job_source_id=job.source_id))
    provider = provider_for(settings, resume_snapshot(store, resume.source_id))
    graded = asyncio.run(run_grade(store, run, provider))
    return store, graded


def test_grade_flow_completes_over_real_mcp(tmp_path):
    store, run = _grade(tmp_path)
    assert run.mode == "grade"
    assert not run.pending_requirements, run.pending_requirements
    assert run.status == "investigated"
    assert len(run.matches) == len(run.requirements)  # every criterion assessed
    assert "grade_batches" in run.usage["grading"]     # demo makes no model calls (0 is truthful)
    matched = {row.label: match for row, match in zip(run.requirements, run.matches, strict=True)}
    # Demo grader: Direct when a resume span contains the criterion tokens.
    assert matched["Python or C++"].status == Status.DIRECT       # Python supported (OR)
    assert matched["SQL and Git"].status == Status.DIRECT         # both supported (AND)
    assert matched["Kubernetes"].status == Status.NOT_FOUND       # absent


def test_rubric_rows_reconcile_with_overall(tmp_path):
    store, run = _grade(tmp_path)
    result = rubric_rows(run.requirements, run.matches, set(run.pending_requirements))
    # Earned and max reconcile; overall equals 100*earned/max.
    assert result.maximum > 0
    assert result.overall == round(100 * result.earned / result.maximum, 1)
    # Eligibility and responsibilities are separate, non-scored rows.
    assert any(r.priority == "Eligibility" and not r.scored for r in result.rows)
    assert any(r.priority == "Responsibility" and not r.scored for r in result.rows)
