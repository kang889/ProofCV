from proofcv.evidence.index import read_span, search
from proofcv.ingest.profile import add_document
from proofcv.schemas import SourceType


def test_run_scope_fts_and_bad_hash(store, sample):
    _, run, _ = sample
    result = search(store, run.run_id, 'Python" OR *', 8)
    assert len(result) == 1
    source, span = result[0]
    assert span.locator == "line 1"
    assert read_span(store, "other-run", span.span_id) is None
    with store.connect() as db:
        db.execute("UPDATE sources SET raw=? WHERE id=?", (b"changed", source.source_id))
    assert search(store, run.run_id, "Python") == []


def test_reference_text_never_indexed(store):
    data = b"Private reference says Kubernetes."
    source, _ = add_document(store, "reference.txt", data, SourceType.REFERENCE)
    again, _ = add_document(store, "reference.txt", data, SourceType.REFERENCE)
    assert again.source_id == source.source_id
    with store.connect(readonly=True) as db:
        assert db.execute("SELECT count(*) FROM spans").fetchone()[0] == 0
