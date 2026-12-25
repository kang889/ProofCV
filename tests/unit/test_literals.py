"""R8.3: numeric literal / version / date classification in the deterministic verifier."""
from proofcv.ingest.profile import add_document
from proofcv.schemas import Claim, Metric, Proposition, Run, SourceType, digest
from proofcv.workflow.literals import identifier_numbers, identifier_tokens, measured_numbers
from proofcv.workflow.verify import deterministic, evidence_for


def test_version_and_date_numbers_are_not_measurements():
    assert measured_numbers("Used C++20 and Python 3.12") == set()
    assert "20" in identifier_numbers("Used C++20")
    assert "2020" in identifier_numbers("Graduated in 2020")
    assert measured_numbers("Reduced latency by 40% over 1000 requests") == {"40%", "1000"}
    assert "c++20" in identifier_tokens("Wrote modern C++20 code")


def _resume_claim(store, text, evidence_text, metric=None):
    source, _ = add_document(store, "resume.txt", evidence_text.encode(), SourceType.RESUME)
    run = Run(profile_version="fixture", job_version=digest(evidence_text), model="synthetic-demo/v1")
    store.save_run(run, job="Fixture", sources=(source.source_id,))
    from proofcv.evidence.index import search
    span = search(store, run.run_id, "latency project tool code")[0][1]
    prop = Proposition(text=text, span_ids=(span.span_id,), metric=metric)
    claim = Claim(claim_id="x", section="Projects", text=text, propositions=(prop,))
    return deterministic(claim, evidence_for(store, run.run_id, claim))


def test_cpp20_supported_without_metric_rejection(store):
    # The version "20" must no longer be treated as a measured quantity needing a metric.
    reason = _resume_claim(store, "Built a tool in C++20 for a class project.",
                           "Built a tool in C++20 for a class project.")
    assert reason == ""


def test_cpp23_rejected_when_evidence_says_cpp20(store):
    reason = _resume_claim(store, "Built a tool in C++23 for a class project.",
                           "Built a tool in C++20 for a class project.")
    assert "version or date" in reason


def test_year_evidence_does_not_support_version(store):
    reason = _resume_claim(store, "Wrote C++20 code.", "Finished the project in 2020.")
    assert "version or date" in reason


def test_measured_result_still_requires_metric(store):
    # A rephrased (non-verbatim) numeric result with no metric is still rejected.
    reason = _resume_claim(store, "Improved latency by 40% for users.",
                           "Cut latency by 40% in production.")
    assert "metric" in reason or "qualifier" in reason
