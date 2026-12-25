import asyncio
import json
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest

from proofcv.config import OPENAI_ENDPOINT, TERRA_MODEL, Settings
from proofcv.ingest.profile import add_document
from proofcv.schemas import Profile, ResumeLine, SourceType, Status
from proofcv.workflow import provider as provider_module
from proofcv.workflow.drafting import EditDecomposition, EditDecompositionWire, Proposal, ProposalWire, ResumeLineWire
from proofcv.workflow.graph import investigate
from proofcv.workflow.provider import PaidBudget, Provider, ProviderError
from proofcv.workflow.requirements import Enrichment, EnrichmentWire
from proofcv.workflow.service import start_run
from proofcv.workflow.verify import VerificationBatch, VerificationBatchWire


def official(**updates):
    return Settings(provider="openai", openai_key="fixture", allow_paid=True, model=TERRA_MODEL,
                    openai_base_url=OPENAI_ENDPOINT).model_copy(update=updates)


def native_json(value):
    return {"type": "message", "id": "msg_fixture", "role": "assistant", "status": "completed",
            "content": [{"type": "output_text", "text": json.dumps(value), "annotations": []}]}


def response(output, *, status="completed", incomplete=None):
    return httpx.Response(200, json={
        "id": "resp_fixture", "object": "response", "created_at": 1, "status": status,
        "model": TERRA_MODEL, "output": output, "error": None, "incomplete_details": incomplete,
        "parallel_tool_calls": False, "tool_choice": "auto", "tools": [],
        "usage": {"input_tokens": 120, "output_tokens": 30, "total_tokens": 150,
                  "input_tokens_details": {"cached_tokens": 0},
                  "output_tokens_details": {"reasoning_tokens": 12}},
    })


def mock_transport(monkeypatch, handler):
    original = provider_module.ChatOpenAI

    def offline(**kwargs):
        if client := kwargs.get("http_async_client"):
            client._transport = httpx.MockTransport(handler)
            client._mounts = {}
        return original(**kwargs)

    monkeypatch.setattr(provider_module, "ChatOpenAI", offline)


def strict_objects(schema):
    if not isinstance(schema, dict):
        return
    if schema.get("type") == "object":
        assert schema["additionalProperties"] is False
        assert set(schema["required"]) == schema["properties"].keys()
    assert "default" not in schema
    for value in schema.values():
        if isinstance(value, list):
            for child in value:
                strict_objects(child)
        elif isinstance(value, dict):
            strict_objects(value)


def check_request(request):
    assert str(request.url) == f"{OPENAI_ENDPOINT}/responses"
    payload = json.loads(request.content)
    assert payload["model"] == TERRA_MODEL
    assert payload["reasoning"] == {"effort": "low"}
    assert payload["store"] is False and payload.get("previous_response_id") is None
    assert "reasoning.encrypted_content" in payload["include"]
    assert payload["max_output_tokens"] == 2400
    assert "provider" not in payload and "messages" not in payload
    assert payload["text"]["format"]["strict"] is True
    strict_objects(payload["text"]["format"]["schema"])
    return payload


def test_official_replays_real_mcp_results_and_requires_first_action_per_group(store, monkeypatch):
    requests = []
    transport_failures = []

    def reply(request):
        payload = check_request(request)
        requests.append(payload)
        assert payload["parallel_tool_calls"] is False
        assert all(tool["strict"] and tool["name"] != "finish_assessment" for tool in payload["tools"])
        for tool in payload["tools"]:
            strict_objects(tool["parameters"])
        data = json.loads(next(item["content"] for item in payload["input"] if item.get("role") == "user"))
        criterion = data["criteria"][0]
        span = criterion["local_hits"][0]["span_id"]
        call_id = "call_" + criterion["id"]
        turn = len(requests)
        if turn in {1, 4}:
            assert payload["tool_choice"] == "required"
            assert not any(item.get("type") == "function_call_output" for item in payload["input"])
            action, arguments = ("search_evidence", {"query": criterion["labels"][0], "source_types": None, "top_k": None}
                                 ) if turn == 1 else ("read_span", {"span_id": span})
            return response([
                {"type": "reasoning", "id": "rs_fixture", "summary": [], "encrypted_content": "opaque-fixture"},
                {"type": "function_call", "id": f"fc_fixture_{turn}", "call_id": call_id, "name": action,
                 "arguments": json.dumps({**arguments, "requirement_ids": [criterion["id"]]}), "status": "completed"},
            ])
        assert payload["tool_choice"] == "auto"
        output = next(item for item in payload["input"] if item["type"] == "function_call_output")
        assert output["call_id"] == call_id
        assert json.loads(output["output"])[0]["span_id"] == span
        assert all("parsed_arguments" not in item for item in payload["input"])
        assert any(item.get("encrypted_content") == "opaque-fixture" for item in payload["input"])
        if turn == 2:
            return response([{"type": "function_call", "id": "fc_followup", "call_id": call_id + "_read",
                              "name": "read_span", "status": "completed", "arguments": json.dumps({
                                  "span_id": json.loads(output["output"])[0]["span_id"],
                                  "requirement_ids": [criterion["id"]],
                              })}])
        if turn == 3:
            assert any(item.get("type") == "function_call_output" and item.get("call_id") == call_id + "_read"
                       for item in payload["input"])
        return response([native_json({"findings": [{
            "item": 1, "alternative": 1, "status": "direct", "span_ids": [span], "rationale": "Exact evidence.",
            "gap": "", "eligibility": "unknown", "conflict": False,
        }]})])

    def capture(request):
        try:
            return reply(request)
        except Exception as exc:
            transport_failures.append(exc)
            raise

    mock_transport(monkeypatch, capture)

    async def journey():
        settings = official()
        original = "Built a Python exercise.\nWrote SQL queries for class."
        source, _ = add_document(store, "Synthetic.txt", original.encode(), SourceType.RESUME)
        profile = Profile(name="Synthetic Applicant", original=original, sources=(source.source_id,))
        store.save_profile(profile)
        provider = Provider(settings, paid_budget=PaidBudget(250_000))
        provider.synthetic_check = True
        run = await start_run(store, profile, "Required: Python\nRequired: SQL", settings)
        run = run.model_copy(update={"requirements": tuple(
            row.model_copy(update={"user_reviewed": True}) for row in run.requirements
        )})
        try:
            result = await investigate(store, run, provider, group_size=1)
        finally:
            await provider.client.root_async_client.close()
        if transport_failures:
            raise transport_failures[0]
        assert [row.status for row in result.matches] == [Status.DIRECT, Status.DIRECT]
        assert len(requests) == 5 and not result.pending_requirements
        assert [row["action"] for row in result.trace if "action" in row] == ["search_evidence", "read_span", "read_span"]
        assert provider.usage()["reasoning_tokens"] == 60
        assert provider.usage()["cost"] == 0.00135
        assert provider.paid_budget.reserved == 1350

    asyncio.run(journey())


def test_native_forced_finalize_serializes_tool_choice_none(store, monkeypatch):
    """R7.2: once the exploration quota is spent, the native route must send a tools-disabled
    (tool_choice='none') structured-assessment request and assess from the observed evidence."""
    requests = []
    failures = []

    def reply(request):
        payload = check_request(request)
        requests.append(payload)
        data = json.loads(next(item["content"] for item in payload["input"] if item.get("role") == "user"))
        criterion = data["criteria"][0]
        span = criterion["local_hits"][0]["span_id"]
        call_id = "call_" + criterion["id"]
        turn = len(requests)
        # Keep requesting a read while exploring (turns 1-3), each a genuine observation.
        if payload["tool_choice"] != "none":
            assert payload.get("tools"), "exploration turns must still offer tools"
            return response([
                {"type": "reasoning", "id": "rs", "summary": [], "encrypted_content": "opaque"},
                {"type": "function_call", "id": f"fc_{turn}", "call_id": f"{call_id}_{turn}", "name": "read_span",
                 "status": "completed",
                 "arguments": json.dumps({"span_id": span, "requirement_ids": [criterion["id"]]})},
            ])
        # Forced final: no tools offered, structured assessment required.
        assert not payload.get("tools")
        return response([native_json({"findings": [{
            "item": 1, "alternative": 1, "status": "direct", "span_ids": [span], "rationale": "From observed evidence.",
            "gap": "", "eligibility": "unknown", "conflict": False,
        }]})])

    def capture(request):
        try:
            return reply(request)
        except Exception as exc:
            failures.append(exc)
            raise

    mock_transport(monkeypatch, capture)

    async def journey():
        settings = official()
        original = "Built a Python exercise for a class project."
        source, _ = add_document(store, "Synthetic.txt", original.encode(), SourceType.RESUME)
        profile = Profile(name="Synthetic Applicant", original=original, sources=(source.source_id,))
        store.save_profile(profile)
        provider = Provider(settings, paid_budget=PaidBudget(250_000))
        provider.synthetic_check = True
        run = await start_run(store, profile, "Required: Python", settings)
        run = run.model_copy(update={"requirements": tuple(
            row.model_copy(update={"user_reviewed": True}) for row in run.requirements
        )})
        try:
            result = await investigate(store, run, provider, group_size=1)
        finally:
            await provider.client.root_async_client.close()
        if failures:
            raise failures[0]
        # The forced final request was sent with tools disabled and produced a real assessment.
        assert any(payload["tool_choice"] == "none" for payload in requests)
        assert not result.pending_requirements
        assert result.matches[0].status == Status.DIRECT and result.matches[0].span_ids

    asyncio.run(journey())


@pytest.mark.parametrize(("schema", "wire", "value"), [
    (VerificationBatch, VerificationBatchWire, {"verdicts": [
        {"item": 1, "verdict": "supported", "reason": "Exact text.", "supported_requirements": []},
    ]}),
    (Proposal, ProposalWire, {"lines": []}),
    (ResumeLine, ResumeLineWire, {"section": "Projects", "entry": "Inventory project", "text": "Built a Python exercise.",
                                 "propositions": [{"text": "Built a Python exercise.", "span_ids": ["span"],
                                                   "ownership_ids": [], "metric": None}]}),
    (EditDecomposition, EditDecompositionWire, {"propositions": [
        {"text": "Led the entire project.", "span_ids": ["span"], "ownership_ids": [], "metric": None},
    ]}),
    (Enrichment, EnrichmentWire, {"requirements": []}),
])
def test_native_structured_paths_serialize_strict_schemas(monkeypatch, schema, wire, value):
    def reply(request):
        payload = check_request(request)
        assert payload["text"]["format"]["name"] == wire.__name__
        return response([native_json(value)])

    mock_transport(monkeypatch, reply)

    async def journey():
        provider = Provider(official(), paid_budget=PaidBudget(250_000))
        provider.synthetic_check = True
        try:
            assert isinstance(await provider.structured(schema, "Synthetic test.", {}, wire=wire), schema)
        finally:
            await provider.client.root_async_client.close()

    asyncio.run(journey())


@pytest.mark.parametrize(("output", "metadata", "code"), [
    ([], {"status": "incomplete", "incomplete": {"reason": "max_output_tokens"}}, "output_limit"),
    ([{"type": "message", "id": "msg_fixture", "role": "assistant", "status": "completed",
       "content": [{"type": "refusal", "refusal": "Synthetic refusal."}]}], {}, "refusal"),
])
def test_refusal_and_incomplete_fail_closed(monkeypatch, output, metadata, code):
    mock_transport(monkeypatch, lambda request: response(output, **metadata))

    async def journey():
        provider = Provider(official(), paid_budget=PaidBudget(250_000))
        provider.synthetic_check = True
        try:
            with pytest.raises(ProviderError) as error:
                await provider.structured(Proposal, "Synthetic test.", {}, wire=ProposalWire)
            assert error.value.code == code
        finally:
            await provider.client.root_async_client.close()

    asyncio.run(journey())


def test_paid_opt_in_and_reservation_prevent_unapproved_requests(monkeypatch):
    assert Provider(official(allow_paid=False)).client is None
    assert Provider(official(openai_base_url="")).client is None
    unqualified = Provider(official())
    with pytest.raises(ProviderError, match="Test the configured"):
        unqualified.require_ready()
    unqualified.synthetic_check = True
    with pytest.raises(ProviderError, match="spending allowance"):
        unqualified.require_ready()
    mock_transport(monkeypatch, lambda request: pytest.fail("A request bypassed the paid budget."))

    async def journey():
        provider = Provider(official(), paid_budget=PaidBudget(1))
        provider.synthetic_check = True
        try:
            with pytest.raises(ProviderError) as error:
                await provider.structured(Proposal, "Synthetic test.", {}, wire=ProposalWire)
            assert error.value.code == "paid_budget"
        finally:
            await provider.client.root_async_client.close()

    asyncio.run(journey())


def test_live_cli_stops_at_first_failed_stage(monkeypatch):
    from proofcv import live_check

    seen = []

    async def check(settings, *, attempts, stage, budget):
        seen.append((stage, budget))
        return live_check.Qualification({
            "code": "ready" if stage == "minimal" else "invalid_assessment",
            "checked_at": datetime.now(UTC).isoformat(),
        }, live_check.fingerprint(settings))

    monkeypatch.setattr(live_check, "check", check)
    args = SimpleNamespace(max_usd=250_000, stage="scale", repeat=2)
    assert asyncio.run(live_check.cli(args, official())) == 1
    assert [stage for stage, _ in seen] == ["minimal", "full"]
    assert seen[0][1] is seen[1][1]
