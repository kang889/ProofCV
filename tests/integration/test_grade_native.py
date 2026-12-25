"""R9.1/R9.2 native path over real local MCP with mocked OpenAI Responses HTTP (no paid calls):
the grade graph answers directly with the strict schema, and also exercises the single optional
model-directed MCP follow-up before a tools-disabled final grade."""
import asyncio
import json

from proofcv.ingest.profile import add_document
from proofcv.schemas import SourceType, Status
from proofcv.workflow.grade import resume_snapshot, run_grade, start_grade
from proofcv.workflow.provider import PaidBudget, Provider
from proofcv.workflow.service import provider_for

from tests.integration.test_official_responses import (
    check_request, mock_transport, native_json, official, response,
)

POSTING = "Required: Python\nRequired: SQL"
RESUME = "Built a Python exercise.\nWrote SQL queries for a class project."


def _setup(store):
    resume, _ = add_document(store, "resume.txt", RESUME.encode(), SourceType.RESUME)
    job, _ = add_document(store, "job.txt", POSTING.encode(), SourceType.JOB)
    return resume, job


def _grade_findings(data):
    # Build one direct finding per criterion/alternative, citing the first supplied resume span.
    span = data["resume_spans"][0]["span_id"]
    return {"findings": [
        {"item": c["item"], "alternative": 1, "status": "direct", "span_ids": [span],
         "rationale": "Resume states it.", "gap": "", "eligibility": "unknown"}
        for c in data["criteria"]
    ]}


def _run(store, settings, resume, job):
    run = asyncio.run(start_grade(store, settings, resume.source_id, POSTING, job_source_id=job.source_id))
    provider = Provider(settings, paid_budget=PaidBudget(250_000))
    provider.synthetic_check = True
    assert provider.identity == run.model

    async def journey():
        try:
            return await run_grade(store, run, provider)
        finally:
            await provider.client.root_async_client.close()

    return asyncio.run(journey()), provider


def test_native_direct_grade(store, monkeypatch):
    requests = []

    def reply(request):
        payload = check_request(request)
        requests.append(payload)
        data = json.loads(next(i["content"] for i in payload["input"] if i.get("role") == "user"))
        assert "resume_spans" in data and data["resume_spans"]      # full MCP packet supplied
        assert payload["tool_choice"] == "auto"                      # grade mode never forces a tool
        return response([native_json(_grade_findings(data))])

    mock_transport(monkeypatch, reply)
    run, _ = _run(store, official(), *_setup(store))
    assert not run.pending_requirements and run.status == "investigated"
    assert all(m.status == Status.DIRECT for m in run.matches)
    assert run.usage["grading"]["grade_batches"] == 1      # one model call, no follow-up
    assert run.usage["grading"]["tool_calls"] == 0


def test_native_optional_follow_up(store, monkeypatch):
    requests = []

    def reply(request):
        payload = check_request(request)
        requests.append(payload)
        data = json.loads(next(i["content"] for i in payload["input"] if i.get("role") == "user"))
        span = data["resume_spans"][0]["span_id"]
        if len(requests) == 1:
            # First grading turn: request one scoped follow-up read.
            assert payload["tool_choice"] == "auto"
            assert any(t["name"] == "read_resume_spans" for t in payload["tools"])
            return response([{"type": "function_call", "id": "fc_1", "call_id": "call_followup",
                              "name": "read_resume_spans", "status": "completed",
                              "arguments": json.dumps({"span_ids": [span]})}])
        # Final turn: tools disabled, must return the strict grade.
        assert payload["tool_choice"] == "none" and not payload.get("tools")
        output = next(i for i in payload["input"] if i.get("type") == "function_call_output")
        assert output["call_id"] == "call_followup"
        return response([native_json(_grade_findings(data))])

    mock_transport(monkeypatch, reply)
    run, _ = _run(store, official(), *_setup(store))
    assert not run.pending_requirements and run.status == "investigated"
    assert all(m.status == Status.DIRECT for m in run.matches)
    # One model-directed MCP follow-up, then a tools-disabled final: 2 model calls, 1 tool call.
    assert run.usage["grading"]["grade_batches"] == 2
    assert run.usage["grading"]["tool_calls"] == 1
