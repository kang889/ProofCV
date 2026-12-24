import asyncio
from threading import current_thread

from proofcv.config import Settings
from proofcv.schemas import Status
from proofcv.workflow.graph import investigate
from proofcv.workflow.provider import Provider
from proofcv.workflow.requirements import extract


def test_review_tool_choices_and_budget(store, sample):
    _, run, job = sample

    async def journey():
        model = Provider(Settings())
        rows = await extract(job, model)
        approved = tuple(item.model_copy(update={"user_reviewed": True}) for item in rows)
        thread = current_thread()
        progress = []
        def tick(done, total):
            assert current_thread() is thread
            progress.append((done, total))
        result = await investigate(store, run.model_copy(update={"requirements": approved}), model, tick)
        assert progress == [(1, 2), (2, 2)]
        assert [match.status for match in result.matches] == [Status.DIRECT, Status.NOT_FOUND]
        assert [event["action"] for event in result.trace if "action" in event] == [
            "search_evidence", "search_evidence", "list_sources",
        ]
        capped = await investigate(store, run.model_copy(update={"requirements": approved}),
                                   Provider(Settings(per_job=1)))
        assert capped.matches[1].status == Status.UNKNOWN
        assert capped.trace[-1]["stop"] == "tool_budget"

    asyncio.run(journey())
