"""R8.1 regression for the observed live failure: an inefficient model that reads one span per
turn must NOT exhaust the 24-call investigation ceiling and leave criteria pending. The fair-share
reservation forces each group to finalize in time so all 24 criteria are assessed (0 pending).
No paid API calls.
"""
import asyncio
import json

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from eval.compare_batches import scripted_provider
from proofcv.config import Settings
from proofcv.storage import Storage
from proofcv.workflow import budget
from proofcv.workflow.graph import investigate
from proofcv.workflow.service import start_run
from proofcv.ingest.profile import add_document
from proofcv.schemas import Profile, SourceType

from tests.integration.test_r8_scale import SUPPORTED, build


class InefficientModel:
    """Reads candidate spans one at a time (like the observed live run). It only finalizes when
    the finish tool is the sole option (forced finalize), otherwise it keeps requesting reads."""

    def bind_tools(self, tools, **kwargs):
        names = {t["function"]["name"] for t in tools}
        self.only_finish = names == {"finish_assessment"}
        return self

    async def ainvoke(self, messages):
        group = json.loads(next(m.content for m in messages if isinstance(m, HumanMessage)))["criteria"]
        observed = {row["id"]: list(row["local_hits"]) for row in group}
        for req, res in zip(messages, messages[1:]):
            if isinstance(req, AIMessage) and isinstance(res, ToolMessage) and req.tool_calls:
                for key in req.tool_calls[0]["args"].get("requirement_ids", []):
                    observed.setdefault(key, []).extend(json.loads(res.content))
        if not self.only_finish:
            # Always ask to read one more span — the inefficient pattern that burned the budget.
            target = group[0]
            local = target["local_hits"]
            return AIMessage(content="", tool_calls=[{
                "name": "read_span", "id": f"r-{len(messages)}",
                "args": {"span_id": local[0]["span_id"] if local else "missing",
                         "requirement_ids": [target["id"]]},
            }])
        from proofcv.evidence.index import tokens
        criteria = []
        for row in group:
            findings = []
            for label in row["labels"]:
                words = set(tokens(label))
                hit = next((h for h in observed[row["id"]]
                            if h.get("span_id") and words and words <= set(tokens(h.get("text", "")))), None)
                findings.append({"status": "direct" if hit else "not_found",
                                 "span_ids": [hit["span_id"]] if hit else [],
                                 "rationale": "Observed." if hit else "No evidence."})
            criteria.append({"item": row["item"], "findings": findings})
        return AIMessage(content="", tool_calls=[{"name": "finish_assessment", "id": f"f-{len(messages)}",
                                                  "args": {"criteria": criteria}}])


def test_inefficient_model_still_assesses_all_24(tmp_path):
    async def journey():
        store = Storage(tmp_path / "r8.sqlite3")
        store.initialize()
        resume = "\n".join(SUPPORTED.values())
        source, _ = add_document(store, "R8 resume.txt", resume.encode(), SourceType.RESUME)
        team, _ = add_document(store, "R8 team.md",
                               b"The class team evaluated Kubernetes. Candidate ownership is unconfirmed.",
                               SourceType.DOCUMENT)
        profile = Profile(name="Synthetic R8", sources=(source.source_id, team.source_id), original=resume)
        store.save_profile(profile)
        settings = Settings(provider="openai", model="r8-ineff", openai_key="offline",
                            openai_base_url="http://127.0.0.1:9/v1")
        posting, rows = build(store)
        run = await start_run(store, profile, posting, settings)
        run = run.model_copy(update={"requirements": rows, "budgets": {
            **run.budgets, "approved_investigation_calls": 24, "approved_model_calls": 40}})
        store.save_run(run)
        provider = scripted_provider(settings)
        provider.client = InefficientModel()
        return await investigate(store, run, provider), store

    run, store = asyncio.run(journey())
    # The fair-share reservation guarantees every group finalizes: no pending, no budget drop.
    assert not run.pending_requirements, run.pending_requirements
    assert run.status == "investigated"
    assert len(run.matches) == len(run.requirements)
    assert store.model_attempts(run.run_id)["investigation"] <= budget.MAX_INVESTIGATION
