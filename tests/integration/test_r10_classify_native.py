"""R10.1 live classification over mocked OpenAI Responses HTTP (no paid calls): start_grade sends
ONE strict classification pass that sees the job only, persists typed rows and the v2 score policy,
and the grade graph then grades those typed rows. Demo/unqualified providers fall back to local."""
import asyncio
import json

from proofcv.ingest.profile import add_document
from proofcv.schemas import AssessmentType, SourceType
from proofcv.workflow.grade import resume_snapshot, run_grade, start_grade
from proofcv.workflow.provider import PaidBudget, Provider

from tests.integration.test_official_responses import (
    check_request, mock_transport, native_json, official, response,
)

POSTING = "\n".join([
    "Requirements",
    "Required: Knowledge of operational regulation",
    "Required: Comfortable in a startup environment",
    "Eligibility: Currently enrolled as an undergraduate",
])
RESUME = "Studied operational regulation in a markets course."


def _qualified(settings):
    provider = Provider(settings, paid_budget=PaidBudget(250_000))
    provider.synthetic_check = True
    return provider


def test_start_grade_classifies_job_only_in_one_pass(store, monkeypatch):
    requests = []

    def reply(request):
        payload = check_request(request)
        requests.append(payload)
        data = json.loads(next(i["content"] for i in payload["input"] if i.get("role") == "user"))
        assert "segments" in data and "resume_spans" not in data   # classifier sees the JOB only
        assert RESUME not in json.dumps(data)                      # never the resume
        ids = list(data["segments"])
        # Return one typed decision per supplied segment, verbatim quotes.
        segments = []
        for sid in ids:
            text = data["segments"][sid]
            if "operational regulation" in text:
                crit = [{"label": "Knowledge of operational regulation", "category": "required",
                         "assessment_type": "qualification", "operator": "single", "alternatives": [],
                         "minimum": "", "priority": "standard", "quote": text, "reason": "skill"}]
            elif "startup" in text:
                crit = [{"label": "Comfortable in a startup environment", "category": "required",
                         "assessment_type": "preference", "operator": "single", "alternatives": [],
                         "minimum": "", "priority": "standard", "quote": text, "reason": "comfort"}]
            elif "undergraduate" in text:
                crit = [{"label": "Currently enrolled as an undergraduate", "category": "eligibility",
                         "assessment_type": "eligibility", "operator": "single", "alternatives": [],
                         "minimum": "", "priority": "standard", "quote": text, "reason": "enrolment"}]
            else:
                segments.append({"source_id": sid, "disposition": "noncriterion", "criteria": [],
                                 "reason": "heading"})
                continue
            segments.append({"source_id": sid, "disposition": "criteria", "criteria": crit, "reason": "ok"})
        return response([native_json({"segments": segments})])

    mock_transport(monkeypatch, reply)
    resume, _ = add_document(store, "resume.txt", RESUME.encode(), SourceType.RESUME)
    job, _ = add_document(store, "job.txt", POSTING.encode(), SourceType.JOB)

    async def go():
        provider = _qualified(official())
        try:
            return await start_grade(store, official(), resume.source_id, POSTING,
                                     job_source_id=job.source_id, provider=provider)
        finally:
            await provider.client.root_async_client.close()

    run = asyncio.run(go())
    assert len(requests) == 1                      # one logical classification pass for a small posting
    assert run.score_policy == "resume-evidence-v2" and run.prompt_version == "r10"
    assert run.extraction["method"] == "classified"
    types = {r.label: r.assessment_type for r in run.requirements}
    assert types["Knowledge of operational regulation"] == AssessmentType.QUALIFICATION
    assert types["Comfortable in a startup environment"] == AssessmentType.PREFERENCE
    assert types["Currently enrolled as an undergraduate"] == AssessmentType.ELIGIBILITY
    assert all(POSTING[a:b] == r.excerpt for r in run.requirements for a, b in r.source_ranges)


def test_fabricated_quote_leaves_segment_pending(store, monkeypatch):
    def reply(request):
        payload = check_request(request)
        data = json.loads(next(i["content"] for i in payload["input"] if i.get("role") == "user"))
        segments = [{"source_id": sid, "disposition": "criteria", "reason": "x", "criteria": [
            {"label": "Invented", "category": "required", "assessment_type": "qualification",
             "operator": "single", "alternatives": [], "minimum": "", "priority": "standard",
             "quote": "text that is not in the segment", "reason": "r"}]} for sid in data["segments"]]
        return response([native_json({"segments": segments})])

    mock_transport(monkeypatch, reply)
    resume, _ = add_document(store, "resume.txt", RESUME.encode(), SourceType.RESUME)
    job, _ = add_document(store, "job.txt", POSTING.encode(), SourceType.JOB)

    async def go():
        provider = _qualified(official())
        try:
            return await start_grade(store, official(), resume.source_id, POSTING,
                                     job_source_id=job.source_id, provider=provider)
        finally:
            await provider.client.root_async_client.close()

    run = asyncio.run(go())
    # Non-verbatim quotes are rejected: no criteria accepted, segments recorded as pending.
    assert run.extraction["error"] == "invalid_output"
    assert run.extraction["unresolved"] >= 1


def test_demo_provider_falls_back_to_local_classification(store):
    from proofcv.config import Settings
    from proofcv.workflow.service import provider_for
    resume, _ = add_document(store, "resume.txt", RESUME.encode(), SourceType.RESUME)
    job, _ = add_document(store, "job.txt", POSTING.encode(), SourceType.JOB)
    settings = Settings()  # demo
    provider = provider_for(settings, resume_snapshot(store, resume.source_id))
    run = asyncio.run(start_grade(store, settings, resume.source_id, POSTING,
                                  job_source_id=job.source_id, provider=provider))
    assert run.score_policy == "resume-evidence-v2"
    assert run.extraction["method"] in {"local", "manual"}      # deterministic local classifier
    # Demo grade still completes end to end.
    graded = asyncio.run(run_grade(store, run, provider))
    assert len(graded.matches) == len(graded.requirements)
