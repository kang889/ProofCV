"""Seed the blocked single- or three-gap scenario using synthetic data and no remote calls."""
import os
import sys
from pathlib import Path

from proofcv.config import Settings
from proofcv.ingest.intake import attach, from_source, load_intake
from proofcv.ingest.profile import add_document
from proofcv.schemas import (Category, GapDecision, GapState, ImprovementSession, Match, Ownership,
                             PlanActivityWire, PlanDraftWire, Requirement, Run, SourceType, Status, digest)
from proofcv.storage import Storage
from proofcv.workflow.provider import Provider


def seed(data_dir, *, multi=False):
    settings = Settings(data_dir=data_dir, provider="demo", model="synthetic-demo/v1")
    store = Storage(settings.data_dir / "proofcv.sqlite3")
    store.initialize()
    identity = Provider(settings).identity
    resume_text = (b"Built a Python application that records synthetic weather observations." if multi
                   else b"Built a trading simulator in Python that records simulated fills.")
    resume, original = add_document(store, "resume.txt", resume_text, SourceType.RESUME)

    def req(rid, label, cat=Category.REQUIRED):
        return Requirement(requirement_id=rid, excerpt=f"{cat.value}: {label}", label=label,
                           category=cat, assessment_type="qualification")
    reqs = (req("req-py", "Python"), req("req-sql", "SQL"),
            req("req-test", "Testing", Category.PREFERRED),
            req("req-ops", "Operational best practices and regulatory requirements"))
    met = lambda rid: Match(requirement_id=rid, status=Status.DIRECT, rationale="Shown in your resume.",
                            ownership=Ownership.SELF_REPORTED)
    matches = (met("req-py"), met("req-sql"), met("req-test"),
               Match(requirement_id="req-ops", status=Status.NOT_FOUND,
                     rationale="Your resume describes a trading simulator.",
                     gap="It doesn't show how you reconcile trades or apply regulatory requirements."))
    if multi:
        reqs = (req("python", "Python"), req("linux", "Linux command-line workflow"),
                req("sqlite", "SQLite reporting", Category.PREFERRED),
                req("testing", "Automated testing for scheduled data quality checks", Category.PREFERRED))
        matches = (
            met("python"),
            Match(requirement_id="linux", status=Status.NOT_FOUND,
                  rationale="The resume describes a Python application.", gap="Linux command-line work is not shown."),
            Match(requirement_id="sqlite", status=Status.NOT_FOUND, rationale="SQLite reporting is not shown."),
            Match(requirement_id="testing", status=Status.TRANSFERABLE,
                  rationale="The resume describes automated measurements.",
                  gap="Scheduled data quality checks are not shown."),
        )
    posting = "Requirements\n" + "\n".join(r.excerpt for r in reqs)
    job, _ = add_document(store, "job.txt", posting.encode(), SourceType.JOB)
    grade = Run(profile_version=digest("p"), job_version=digest("j"), model=identity, mode="grade",
                prompt_version="r11", score_policy="resume-evidence-v2", requirements=reqs,
                matches=matches, status="investigated")
    store.save_run(grade, job=posting, sources=(resume.source_id, job.source_id))
    session = ImprovementSession(
        original_grade_id=grade.run_id, evidence_run_id=grade.run_id, rubric_hash="r",
        original_hash=digest(original), manifest_hash="", model=identity,
        gaps=tuple(GapDecision(requirement_id=m.requirement_id, state=GapState.BLOCKED, checked=False,
                               reason="The evidence check did not finish.")
                   for m in matches if m.status != Status.DIRECT))
    store.create_improvement(session)
    store.save_intake(attach(load_intake(store), from_source(resume, original, "file")).model_copy(
        update={"run_id": grade.run_id}))
    print(grade.run_id)


def _shared_draft(_context, targets):
    target_ids = tuple(target.requirement_id for target in targets)
    with (Path(os.environ["PROOFCV_DATA_DIR"]) / "planner-calls.txt").open("a") as calls:
        print(",".join(target_ids), file=calls)
    return PlanDraftWire(activities=(PlanActivityWire(
        target_ids=target_ids, type="new_practice_project", title="Build a weather data audit on Linux",
        why_relevant="Extend the weather data in your Python application with SQLite reports and scheduled checks.",
        difficulty="intermediate", estimated_hours="4–8 hours",
        tasks=("Run a Python data importer from the Linux command line.",
               "Load a reproducible sample of weather observations into SQLite.",
               "Create a SQL report for missing and out-of-range measurements.",
               "Schedule a data quality test with a deliberately invalid input."),
        artifact="A documented audit script, sample SQLite database, and validation tests.",
        acceptance_checks=("The report flags all three deliberately invalid rows.", "The scheduled test passes on clean data."),
        limitation="This sample demonstrates a local workflow. Production operations require separate evidence.",
    ),))

async def no_public_lookup(*_args, **_kwargs):
    return [], "unavailable"

if __name__ == "__main__":
    if "--serve-shared" in sys.argv:
        from proofcv.ui.app import main
        from proofcv.workflow import research

        os.environ.update(PROOFCV_PROVIDER="demo", PROOFCV_MODEL="synthetic-demo/v1", PROOFCV_ALLOW_PAID="false")
        research._demo_draft = _shared_draft
        research._enrich = no_public_lookup
        main()
    else:
        seed(Path(os.environ["PROOFCV_DATA_DIR"]), multi="--multi" in sys.argv)
