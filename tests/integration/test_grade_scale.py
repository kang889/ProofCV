"""R9.2 scale: a realistic 24+ criterion posting grades over the real grade graph/MCP with no
silently dropped requirements; OR/AND/dedup/eligibility/absent handled correctly. Demo model."""
import asyncio

from proofcv.config import Settings
from proofcv.ingest.profile import add_document
from proofcv.schemas import SourceType, Status
from proofcv.storage import Storage
from proofcv.workflow.grade import resume_snapshot, run_grade, start_grade
from proofcv.workflow.scoring import rubric_rows
from proofcv.workflow.service import provider_for

DUTIES = ["Write Python scripts", "Review pull requests", "Write unit tests", "Maintain documentation"]
REQUIRED_SINGLE = ["SQLite", "HTML", "CSS", "Excel", "Pandas", "Bash", "Linux", "JSON", "REST APIs"]
ABSENT = ["Kubernetes", "Terraform", "Redis", "Snowflake", "Rust"]
PREFERRED = ["Pytest", "Markdown", "Code review"]


def posting():
    return "\n".join([
        "Responsibilities", *(f"- {d}" for d in DUTIES),
        "Requirements", "Required: Python or C++", "Required: SQL and Git",
        *(f"- {s}" for s in REQUIRED_SINGLE), *(f"- {s}" for s in ABSENT),
        "Preferred qualifications", *(f"- {p}" for p in PREFERRED),
        "Eligibility: Authorized to work locally",
    ])


RESUME = "\n".join([
    "Wrote Python scripts and reviewed pull requests for the inventory service.",
    "Wrote unit tests and maintained documentation.",
    "Wrote SQL queries and tracked changes with Git.",
    "Stored records in SQLite; built an HTML form styled with CSS.",
    "Cleaned tables with Pandas; kept an Excel workbook.",
    "Wrote Bash scripts on a local Linux workstation.",
    "Parsed JSON and called REST APIs. Added Pytest cases.",
    "Wrote project notes in Markdown. Did code review.",
])


def test_grade_24_plus_criteria_complete(tmp_path):
    store = Storage(tmp_path / "scale.sqlite3")
    store.initialize()
    job = posting()
    resume, _ = add_document(store, "resume.txt", RESUME.encode(), SourceType.RESUME)
    job_src, _ = add_document(store, "job.txt", job.encode(), SourceType.JOB)
    settings = Settings()  # demo
    run = asyncio.run(start_grade(store, settings, resume.source_id, job, job_source_id=job_src.source_id))
    assert len(run.requirements) >= 24, f"expected >=24 criteria, got {len(run.requirements)}"
    provider = provider_for(settings, resume_snapshot(store, resume.source_id))
    graded = asyncio.run(run_grade(store, run, provider))

    assert not graded.pending_requirements
    assert len(graded.matches) == len(graded.requirements)   # nothing dropped
    matched = {row.label: m for row, m in zip(graded.requirements, graded.matches, strict=True)}
    assert matched["Python or C++"].status == Status.DIRECT   # OR, Python present
    assert matched["SQL and Git"].status == Status.DIRECT     # AND, both present
    for label in ABSENT:
        assert matched[label].status == Status.NOT_FOUND, (label, matched[label].status)
    result = rubric_rows(graded.requirements, graded.matches, set(graded.pending_requirements))
    assert result.overall is not None and 0 <= result.overall <= 100
    # Eligibility is a separate non-scored row.
    assert any(r.priority == "Eligibility" and not r.scored for r in result.rows)
