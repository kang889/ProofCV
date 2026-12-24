from proofcv.evidence.index import search
from proofcv.evidence.tools import EvidenceTools


def test_tools_scope_and_path(sample, store):
    _, run, _ = sample
    source, span = search(store, run.run_id, "Python")[0]
    assert EvidenceTools(store, "unselected").read_span(span.span_id)["error"] == "span_unavailable"
    tools = EvidenceTools(store, run.run_id)
    assert tools.inspect_repo_file(source.source_id, "../", 1, 4)[0]["error"] == "file_range_unavailable"
    assert tools.get_contribution_evidence(source.source_id, "owner")[0]["error"] == "repo_unavailable"
