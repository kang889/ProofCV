"""Seed a synthetic 5/7 blocked-evidence improvement scenario into PROOFCV_DATA_DIR.

For rendered (Playwright) acceptance of the Improvements page only. Demo provider, no network,
synthetic data. Mirrors tests/integration/test_workspace_ui.py::_seed_blocked_5of7: three met
requirements, one uncovered operations/regulatory requirement, no GitHub repo and a BLOCKED
(incomplete) evidence check. Run: PROOFCV_DATA_DIR=<dir> python tests/e2e/seed_improvements.py
"""
import os

from proofcv.config import Settings
from proofcv.ingest.intake import attach, from_source, load_intake
from proofcv.ingest.profile import add_document
from proofcv.schemas import (Category, GapDecision, GapState, ImprovementSession, Match, Ownership,
                             Requirement, Run, SourceType, Status, digest)
from proofcv.storage import Storage
from proofcv.workflow.provider import Provider


def seed(data_dir):
    settings = Settings(data_dir=data_dir, provider="demo", model="synthetic-demo/v1")
    store = Storage(settings.data_dir / "proofcv.sqlite3")
    store.initialize()
    identity = Provider(settings).identity
    resume, original = add_document(store, "resume.txt",
        b"Built a trading simulator in Python that records simulated fills.", SourceType.RESUME)
    job, _ = add_document(store, "job.txt",
        b"Requirements\nRequired: Python\nRequired: SQL\nPreferred: Testing\n"
        b"Required: Operational best practices and regulatory requirements", SourceType.JOB)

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
    grade = Run(profile_version=digest("p"), job_version=digest("j"), model=identity, mode="grade",
                prompt_version="r11", score_policy="resume-evidence-v2", requirements=reqs,
                matches=matches, status="investigated")
    store.save_run(grade, job="posting", sources=(resume.source_id, job.source_id))
    session = ImprovementSession(
        original_grade_id=grade.run_id, evidence_run_id=grade.run_id, rubric_hash="r",
        original_hash=digest(original), manifest_hash="", model=identity,
        gaps=(GapDecision(requirement_id="req-ops", state=GapState.BLOCKED, checked=False,
                          reason="The evidence check did not finish."),))
    store.create_improvement(session)
    store.save_intake(attach(load_intake(store), from_source(resume, original, "file")).model_copy(
        update={"run_id": grade.run_id}))
    print(grade.run_id)


if __name__ == "__main__":
    import pathlib
    seed(pathlib.Path(os.environ["PROOFCV_DATA_DIR"]))
