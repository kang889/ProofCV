import asyncio

import pytest

from proofcv.config import Settings
from proofcv.schemas import Verdict
from proofcv.workflow.drafting import attest, generate, revise
from proofcv.workflow.graph import investigate
from proofcv.workflow.provider import Provider
from proofcv.workflow.requirements import extract
from proofcv.workflow.scoring import score_run
from proofcv.workflow.state import WorkflowError
from proofcv.workflow.verify import approve, validate_export


def test_approve_then_edit_rechecks_and_blocks_export(store, sample):
    profile, run, job = sample

    async def journey():
        provider = Provider(Settings())
        requirements = tuple(row.model_copy(update={"user_reviewed": True}) for row in await extract(job, provider))
        assessed = await investigate(store, run.model_copy(update={"requirements": requirements}), provider)
        reviewed, draft = await generate(store, assessed, provider)
        assert draft.claims[0].verdict == Verdict.SUPPORTED
        with pytest.raises(WorkflowError, match="confirm"):
            approve(store, profile, reviewed, draft)
        for claim in draft.claims:
            draft = attest(draft, claim.claim_id)
        approved = approve(store, profile, reviewed, draft)
        validate_export(store, profile, reviewed, approved)
        result = score_run(store, reviewed, approved)
        assert result.coverage == result.fit == 66.7
        edit = await revise(store, reviewed, approved, approved.claims[0].claim_id,
                            "Built a Python runner for 10,000 users.", provider)
        assert edit.approval == "" and edit.claims[0].verdict == Verdict.REJECTED
        with pytest.raises(WorkflowError):
            validate_export(store, profile, reviewed, edit)
        store.save_profile(profile.model_copy(update={"version": "changed"}))
        with pytest.raises(WorkflowError, match="changed"):
            validate_export(store, profile, reviewed, approved)

    asyncio.run(journey())
