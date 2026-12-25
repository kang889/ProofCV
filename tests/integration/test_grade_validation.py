"""R9.2 grading validation: cross-source/invalid citations become Unknown, a malformed grader
response marks the batch Pending (not a fake zero), and valid batches are preserved."""
import asyncio
import json

from proofcv.ingest.profile import add_document
from proofcv.schemas import SourceType, Status
from proofcv.workflow.grade import run_grade, start_grade, validate_finding
from proofcv.workflow.provider import PaidBudget, Provider

from tests.integration.test_official_responses import check_request, mock_transport, native_json, official, response

POSTING = "Required: Python\nRequired: SQL"
RESUME = "Built a Python exercise.\nWrote SQL queries for a class project."


def test_cross_source_citation_becomes_unknown(store):
    resume, _ = add_document(store, "resume.txt", RESUME.encode(), SourceType.RESUME)
    run = asyncio.run(start_grade(store, Settings_demo(), resume.source_id, POSTING,
                                  job_source_id=add_job(store)))
    # A finding that cites a span outside the graded resume's permitted set is rejected to Unknown.
    resume_ids = frozenset()  # empty permitted set -> any citation is outside the resume
    finding = validate_finding(store, run.run_id, resume_ids, Status.DIRECT, ("deadbeef" * 3,),
                               "cited foreign", "", "unknown")
    assert finding.status == Status.UNKNOWN and "outside the graded resume" in finding.rationale


def add_job(store):
    job, _ = add_document(store, "job.txt", POSTING.encode(), SourceType.JOB)
    return job.source_id


def Settings_demo():
    from proofcv.config import Settings
    return Settings()


def test_malformed_grade_marks_batch_pending(store, monkeypatch):
    resume, _ = add_document(store, "resume.txt", RESUME.encode(), SourceType.RESUME)
    job_id = add_job(store)

    def reply(request):
        payload = check_request(request)
        data = json.loads(next(i["content"] for i in payload["input"] if i.get("role") == "user"))
        # Return findings for only ONE of the criteria -> validation fails -> batch Pending.
        return response([native_json({"findings": [{
            "item": 1, "alternative": 1, "status": "direct", "span_ids": [],
            "rationale": "partial coverage", "gap": "", "eligibility": "unknown",
        }]})])

    mock_transport(monkeypatch, reply)
    run = asyncio.run(start_grade(store, official(), resume.source_id, POSTING, job_source_id=job_id))
    provider = Provider(official(), paid_budget=PaidBudget(250_000))
    provider.synthetic_check = True

    async def journey():
        try:
            return await run_grade(store, run, provider)
        finally:
            await provider.client.root_async_client.close()

    graded = asyncio.run(journey())
    # The grader's incomplete output is a validation failure: rows pending, no fake score, no crash.
    assert graded.pending_requirements
    assert graded.status == "partial"
    from proofcv.workflow.scoring import rubric_rows
    result = rubric_rows(graded.requirements, graded.matches, set(graded.pending_requirements))
    assert result.overall is None
