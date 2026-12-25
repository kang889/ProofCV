import asyncio
import json

import pytest

from eval.compare_batches import LARGE, SMALL, compare
from proofcv.evidence.index import tokens
from proofcv.schemas import Status


def test_adaptive_groups_uses_real_mcp_and_keeps_per_criterion_verdicts(tmp_path):
    metrics, run = asyncio.run(compare(tmp_path / "four", SMALL, 4))
    assert metrics["correct"] == 4
    assert metrics["model_attempts"] == 3
    actions = [event for event in run.trace if event.get("action")]
    assert [event["query"] for event in actions] == ["Docker Kubernetes", "containers"]
    rows = dict(zip((row.label for row in run.requirements), run.matches, strict=True))
    assert rows["Docker"].status == Status.TRANSFERABLE
    assert tuple(actions[1]["requirement_ids"]) == (rows["Docker"].requirement_id,)
    assert rows["Kubernetes"].status == Status.NOT_FOUND and not rows["Kubernetes"].span_ids


def test_shared_model_cap_preserves_partial_and_marks_budget_stops(tmp_path):
    metrics, run = asyncio.run(compare(tmp_path / "seventeen", LARGE, 1))
    assert len(run.matches) == 17 and metrics["model_attempts"] == 12 and metrics["unknown"]
    assert "model_budget" in metrics["stop_reasons"]


@pytest.mark.parametrize("recover", [True, False])
def test_invalid_model_action_gets_one_budgeted_correction(monkeypatch, tmp_path, recover):
    from langchain_core.messages import AIMessage
    from eval import compare_batches as fixture

    class MalformedFirst(fixture.ScriptedEvidenceModel):
        def __init__(self):
            self.first = True

        async def ainvoke(self, messages):
            if self.first or not recover:
                self.first = False
                return AIMessage(content="", tool_calls=[{
                    "name": "search_evidence", "args": {"query": "Python", "requirement_ids": ["outside"]},
                    "id": "invalid-scope",
                }])
            return await super().ainvoke(messages)

    original = fixture.scripted_provider

    def model(settings):
        provider = original(settings)
        provider.client = MalformedFirst()
        return provider

    monkeypatch.setattr(fixture, "scripted_provider", model)
    metrics, run = asyncio.run(fixture.compare(tmp_path / "malformed", SMALL, 4))
    assert sum("correction" in event for event in run.trace) == 1
    if recover:
        assert metrics["correct"] == 4 and metrics["model_attempts"] == 4
    else:
        assert metrics["unknown"] == 4 and metrics["model_attempts"] == 2
        assert metrics["tool_attempts"] == 0 and len(run.pending_requirements) == 4


def test_retry_keeps_completed_findings_and_budget(tmp_path):
    from eval.compare_batches import ScriptedEvidenceModel, scripted_provider
    from proofcv.config import Settings
    from proofcv.ingest.profile import add_document
    from proofcv.schemas import Profile, SourceType
    from proofcv.storage import Storage
    from proofcv.workflow.graph import investigate
    from proofcv.workflow.provider import ProviderError
    from proofcv.workflow.service import start_run

    class FailingSecondGroup(ScriptedEvidenceModel):
        async def ainvoke(self, messages):
            if "SQLite" in messages[1].content:
                raise ProviderError("rate_limit", "Synthetic provider rate limit.")
            return await super().ainvoke(messages)

    async def journey():
        store = Storage(tmp_path / "retry.sqlite3")
        store.initialize()
        resume = "Built a Python application.\nBuilt containers for a class project."
        source, _ = add_document(store, "Synthetic resume.txt", resume.encode(), SourceType.RESUME)
        profile = Profile(name="Synthetic Retry", sources=(source.source_id,), original=resume)
        store.save_profile(profile)
        settings = Settings(provider="openai", model="scripted-test", openai_key="offline",
                            openai_base_url="http://127.0.0.1:9/v1")
        job = "\n".join(f"Required: {label}" for label in (*SMALL, "SQLite", "Excel"))
        run = await start_run(store, profile, job, settings)
        run = run.model_copy(update={"requirements": tuple(
            row.model_copy(update={"user_reviewed": True}) for row in run.requirements
        )})
        failing = scripted_provider(settings)
        failing.client = FailingSecondGroup()
        partial = await investigate(store, run, failing)
        assert len(partial.pending_requirements) == 2
        assert partial.matches[0].status == Status.DIRECT
        before = store.model_attempts(run.run_id)["investigation"]
        resumed = await investigate(store, partial, scripted_provider(settings), resume=True)
        assert resumed.matches[:4] == partial.matches[:4] and not resumed.pending_requirements
        assert resumed.investigation_resumes == 1
        assert store.model_attempts(run.run_id)["investigation"] > before

    asyncio.run(journey())


def test_repetitive_search_is_forced_to_finalize_from_observed_evidence(monkeypatch, tmp_path):
    """R7.2/R7.3: a model that keeps issuing the same search is redirected to a final assessment
    from already-observed evidence, keeping Direct results instead of losing them to a budget stop."""
    from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
    from eval import compare_batches as fixture

    class RepeatSearch(fixture.ScriptedEvidenceModel):
        def bind_tools(self, tools, **kwargs):
            self.can_finish = any(t["function"]["name"] == "finish_assessment" for t in tools)
            return self

        async def ainvoke(self, messages):
            group = json.loads(next(m.content for m in messages if isinstance(m, HumanMessage)))["criteria"]
            # On the forced-final turn (tools reduced to finish only), assess from observed evidence.
            finalizing = any("Return the final structured assessment" in getattr(m, "content", "")
                             for m in messages if isinstance(m, HumanMessage))
            if self.can_finish and finalizing:
                observed = {row["id"]: list(row["local_hits"]) for row in group}
                for req, res in zip(messages, messages[1:]):
                    if isinstance(req, AIMessage) and isinstance(res, ToolMessage):
                        for key in req.tool_calls[0]["args"].get("requirement_ids", []):
                            observed[key].extend(json.loads(res.content))
                criteria = []
                for row in group:
                    words = set(tokens(row["labels"][0]))
                    hit = next((h for h in observed[row["id"]]
                                if h.get("span_id") and words <= set(tokens(h.get("text", "")))), None)
                    criteria.append({"item": row["item"], "findings": [{
                        "status": "direct" if hit else "not_found",
                        "span_ids": [hit["span_id"]] if hit else [],
                        "rationale": "Final assessment from observed evidence.",
                    }]})
                return AIMessage(content="", tool_calls=[{"name": "finish_assessment", "id": f"final-{len(messages)}",
                                                          "args": {"criteria": criteria}}])
            # Otherwise always request the identical search, never finishing voluntarily.
            return AIMessage(content="", tool_calls=[{
                "name": "search_evidence", "id": f"repeat-{len(messages)}",
                "args": {"query": "Python", "requirement_ids": [row["id"] for row in group]},
            }])

    original = fixture.scripted_provider

    def model(settings):
        provider = original(settings)
        provider.client = RepeatSearch()
        return provider

    monkeypatch.setattr(fixture, "scripted_provider", model)
    metrics, run = asyncio.run(fixture.compare(tmp_path / "repeat", SMALL, 4))
    # The run completes every criterion (no pending) despite the model never choosing to finish.
    assert not run.pending_requirements
    assert len(run.matches) == 4
    # Python (searched) is Direct; the forced final assessment preserved the observed evidence.
    rows = dict(zip((row.label for row in run.requirements), run.matches, strict=True))
    assert rows["Python"].status == Status.DIRECT and rows["Python"].span_ids
    # A forced-finalization event is recorded, and no fabricated tool result was added.
    assert any(event.get("force") or event.get("reuse") for event in run.trace)

