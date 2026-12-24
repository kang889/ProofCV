import asyncio

from proofcv.config import Settings
from proofcv.evidence.index import read_span, search
from proofcv.ingest.profile import add_document
from proofcv.schemas import Claim, Kind, Metric, Proposition, Run, SourceType, Verdict
from proofcv.workflow.provider import Provider
from proofcv.workflow.verify import deterministic, verify_claim


def test_fake_span_and_metric_are_blocked(store, sample):
    _, run, _ = sample
    claim = Claim(claim_id="test", section="Projects", text="Reduced production latency by 40%.",
                  propositions=(Proposition(text="Reduced production latency by 40%.", span_ids=("fake",)),))
    verdict = asyncio.run(verify_claim(store, run, claim, Provider(Settings())))
    assert verdict.verdict == Verdict.REJECTED and "missing" in verdict.reason
    source, span = search(store, run.run_id, "Python")[0]
    claim = claim.model_copy(update={"propositions": (Proposition(
        text=claim.text, span_ids=(span.span_id,),
    ),)})
    assert "number" in deterministic(claim, {span.span_id: (source, span)})
    claim = claim.model_copy(update={"text": "Reduced latency by 20% on a production workload.",
                                    "propositions": (Proposition(
                                        text="Reduced latency by 20% on a production workload.",
                                        span_ids=(span.span_id,), metric=Metric(value="20", unit="%",
                                                                               scope="production workload"),
                                    ),)})
    local = span.model_copy(update={"excerpt": "Reduced latency by 20% in a local workload.",
                                    "evidence_kind": Kind.MEASUREMENT})
    assert "scope" in deterministic(claim, {span.span_id: (source, local)})
    repo = source.model_copy(update={"source_type": SourceType.REPO})
    project = span.model_copy(update={"evidence_kind": Kind.PROJECT})
    attribution = claim.model_copy(update={"text": project.excerpt, "propositions": (
        Proposition(text=project.excerpt, span_ids=(span.span_id,)),
    )})
    assert "contribution" in deterministic(attribution, {span.span_id: (repo, project)})
    assert read_span(store, run.run_id, span.span_id)


def test_conflicting_measurement_holds_candidate_statement(store):
    text = "Measured API latency at 17 ms over 45 local concurrent requests."
    source, _ = add_document(store, "resume.txt", text.encode(), SourceType.RESUME)
    measurement, _ = add_document(store, "record.txt",
                                  b"Measured API latency at 31 ms over 45 concurrent local requests.",
                                  SourceType.DOCUMENT)
    run = Run(profile_version="fixture", job_version="fixture", model="synthetic-demo/v1")
    store.save_run(run, job="Fixture", sources=(source.source_id, measurement.source_id))
    span = next(span for owner, span in search(store, run.run_id, "local latency") if owner == source)
    line = Claim(claim_id="fixture", section="Projects", text=text,
                 propositions=(Proposition(text=text, span_ids=(span.span_id,)),))
    checked = asyncio.run(verify_claim(store, run, line, Provider(Settings())))
    assert checked.verdict == Verdict.CONFLICT
    assert read_span(store, run.run_id, checked.conflict_span_ids[0])[0] == measurement
