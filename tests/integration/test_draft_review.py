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


def test_live_verifier_batches_original_sources_and_blocks_missing_results(store, sample):
    from langchain_core.messages import AIMessage
    from proofcv.evidence.index import search
    from proofcv.schemas import Claim, Draft, Proposition
    from proofcv.workflow.verify import VerificationBatch, verify_claims

    profile, run, _ = sample
    model = Provider(Settings(provider="openai", model="synthetic-verifier", openai_key="offline-fixture",
                              openai_base_url="http://127.0.0.1:9/v1"))
    model.synthetic_check = True
    run = run.model_copy(update={"model": model.identity})
    store.save_run(run)
    spans = [span for _, span in search(store, run.run_id, "Python workloads")]
    claims = tuple(Claim(claim_id=str(i), section="Projects", text=span.excerpt,
                         propositions=(Proposition(text=span.excerpt, span_ids=(span.span_id,)),))
                   for i, span in enumerate(spans))

    class Client:
        def with_structured_output(self, schema, **kwargs):
            assert schema == VerificationBatch
            return self

        async def ainvoke(self, conversation):
            import json
            data = json.loads(conversation[1].content)["claims"]
            assert [row["item"] for row in data] == [1, 2]
            assert all(row["sources"] and "writer_reason" not in row for row in data)
            return {"raw": AIMessage(content=""), "parsed": VerificationBatch.model_validate({
                "verdicts": [{"item": 1, "verdict": "supported", "reason": "Exact fixture statement."}]
            })}

    model.client = Client()
    verified = asyncio.run(verify_claims(store, run, claims, model))
    assert [row.verdict for row in verified] == [Verdict.SUPPORTED, Verdict.UNKNOWN]
    assert verified[0].verifier == "live" and store.model_attempts(run.run_id) == {"verification": 1}
    draft = attest(Draft(run_id=run.run_id, profile_version=profile.version, claims=verified), "0")
    with pytest.raises(WorkflowError, match="Reverify"):
        approve(store, profile, run, draft)


@pytest.mark.parametrize("outage", [False, True])
def test_draft_repairs_semantic_unknown_once_and_does_not_retry_an_outage(store, sample, monkeypatch, outage):
    from proofcv.evidence.index import search
    from proofcv.schemas import Match, Proposition, ResumeLine, Status
    from proofcv.workflow.drafting import Proposal
    from proofcv.workflow.provider import ProviderError
    from proofcv.workflow.verify import VerificationBatch

    _, run, job = sample
    provider = Provider(Settings(provider="openai", model="fixture", openai_key="fixture",
                                 openai_base_url="http://127.0.0.1:9/v1"))
    provider.synthetic_check = True
    _, span = search(store, run.run_id, "Python")[0]
    line = ResumeLine(section="Projects", text=span.excerpt,
                      propositions=(Proposition(text=span.excerpt, span_ids=(span.span_id,)),))
    calls = []

    async def structured(schema, instruction, data, **kwargs):
        calls.append(schema)
        if schema is Proposal:
            return Proposal(lines=(line,))
        if schema is ResumeLine:
            return line
        if outage:
            raise ProviderError("timeout", "Synthetic verifier unavailable.")
        return VerificationBatch.model_validate({"verdicts": [{
            "item": 1, "verdict": "supported" if ResumeLine in calls else "unknown", "reason": "Synthetic verdict.",
        }]})

    monkeypatch.setattr(provider, "structured", structured)

    async def journey():
        requirements = await extract(job, Provider(Settings()))
        match = Match(requirement_id=requirements[0].requirement_id, status=Status.DIRECT,
                      rationale="Exact synthetic evidence.", span_ids=(span.span_id,))
        assessed = run.model_copy(update={"status": "investigated", "model": provider.identity,
                                          "requirements": requirements, "matches": (match,)})
        store.save_run(assessed)
        _, draft = await generate(store, assessed, provider)
        if outage:
            assert calls == [Proposal, VerificationBatch]
            assert draft.claims[0].verdict == Verdict.UNKNOWN
        else:
            assert calls == [Proposal, VerificationBatch, ResumeLine, VerificationBatch]
            assert draft.claims[0].verifier == "live" and draft.claims[0].verdict == Verdict.SUPPORTED

    asyncio.run(journey())
