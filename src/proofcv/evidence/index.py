import json
import re
from collections.abc import Iterable

from proofcv.ingest.documents import Block, IngestError, document_blocks
from proofcv.schemas import Source, SourceType, Span, digest
from proofcv.storage import Storage


TOKEN = re.compile(r"[^\W_]+(?:\+\+|#)?", re.UNICODE)
ALIASES = {"k8s": "kubernetes", "js": "javascript", "cpp": "c++", "postgres": "postgresql"}


def tokens(text: str) -> list[str]:
    return [ALIASES.get(word, word) for word in TOKEN.findall(text.lower())]


def ingest(store: Storage, source: Source, raw: bytes, blocks: Iterable[Block], *,
           snapshot: bytes | None = None) -> Source:
    if digest(raw) != source.sha256:
        raise ValueError("Source hash does not match the uploaded content.")
    spans = []
    if source.source_type not in {SourceType.REFERENCE, SourceType.JOB} and source.access_state == "ok":
        for number, block in enumerate(blocks):
            span = Span(
                span_id=digest(f"{source.source_id}:{number}")[:24], source_id=source.source_id,
                version=source.version, excerpt=block.excerpt, locator=block.locator,
                sha256=digest(block.excerpt), evidence_kind=block.kind, file_id=block.file_id,
                start=block.start, end=block.end, link=block.link,
            )
            spans.append(span)
    with store.connect() as db:
        rows = db.execute("SELECT record FROM sources WHERE json_extract(record, '$.sha256')=?",
                          (source.sha256,))
        for row in rows:
            cached = Source.model_validate_json(row[0])
            keys = ("source_type", "title", "locator", "version", "privacy", "access_state", "notice",
                    "owner_selected", "selection_key", "snapshot_sha256")
            if all(getattr(cached, key) == getattr(source, key) for key in keys):
                return cached
        db.execute("INSERT INTO sources VALUES (?, ?, ?)", (source.source_id, source.model_dump_json(), raw))
        if snapshot is not None:
            if source.snapshot_sha256 != digest(snapshot):
                raise ValueError("Web snapshot hash does not match the fetched content.")
            db.execute("INSERT INTO web_snapshots VALUES (?, ?)", (source.source_id, snapshot))
        db.executemany("INSERT INTO spans VALUES (?, ?, ?)",
                       ((s.span_id, s.source_id, s.model_dump_json()) for s in spans))
        db.executemany("INSERT INTO search VALUES (?, ?)", (
            (s.span_id, s.excerpt + " " + " ".join(tokens(s.excerpt))) for s in spans
        ))
    return source


def authorized_sources(store: Storage, run_id: str) -> list[Source]:
    with store.connect(readonly=True) as db:
        rows = db.execute("""SELECT s.record FROM sources s JOIN run_sources r ON r.source_id=s.id
                             WHERE r.run_id=? ORDER BY s.rowid""", (run_id,)).fetchall()
    return [source for row in rows if (source := Source.model_validate_json(row[0])).owner_selected]


def valid(row) -> tuple[Source, Span] | None:
    if row is None:
        return None
    source = Source.model_validate_json(row["source"])
    span = Span.model_validate_json(row["span"])
    if (source.owner_selected and source.access_state == "ok"
            and source.source_type not in {SourceType.REFERENCE, SourceType.JOB}
            and span.source_id == source.source_id and span.version == source.version
            and span.sha256 == digest(span.excerpt) and source.sha256 == digest(row["raw"])):
        return source, span
    return None


SELECT = """SELECT s.record AS source, e.record AS span, s.raw
            FROM spans e JOIN sources s ON s.id=e.source_id
            JOIN run_sources r ON r.source_id=s.id"""


def read_span(store: Storage, run_id: str, span_id: str, *, exact: bool = False) -> tuple[Source, Span] | None:
    with store.connect(readonly=True) as db:
        row = db.execute(SELECT + " WHERE r.run_id=? AND e.id=?", (run_id, span_id)).fetchone()
    result = valid(row)
    if exact and result:
        source, span = result
        raw = row["raw"]
        try:
            if source.source_type == SourceType.REPO:
                bundle = json.loads(raw)
                if span.evidence_kind.value == "ownership":
                    witnessed = span.excerpt in bundle["contributions"]
                else:
                    witnessed = span.excerpt in bundle["files"].get(span.file_id, "")
            else:
                witnessed = any(
                    block.locator == span.locator and block.excerpt == span.excerpt
                    for block in document_blocks(source.title, raw, source.source_type)
                )
        except (IngestError, ValueError, KeyError, TypeError):
            witnessed = False
        if not witnessed:
            return None
    return result


def source_spans(store: Storage, run_id: str, source_types: tuple[SourceType, ...]) -> list[tuple[Source, Span]]:
    # R8.2/R8.4: return every valid span of the candidate's own sources in document order so the
    # full master resume structure (education, experience, projects, skills) reaches drafting,
    # not only the first FTS hits. Immutable exact locators are preserved by valid().
    types = tuple(item.value for item in source_types)
    clause = " AND json_extract(s.record, '$.source_type') IN (" + ",".join("?" for _ in types) + ")" if types else ""
    with store.connect(readonly=True) as db:
        rows = db.execute(SELECT + " WHERE r.run_id=?" + clause + " ORDER BY s.rowid, e.rowid",
                          (run_id, *types)).fetchall()
    return [item for row in rows if (item := valid(row))]


def search(store: Storage, run_id: str, query: str, top_k: int = 8,
           source_types: tuple[SourceType, ...] = ()) -> list[tuple[Source, Span]]:
    terms = list(dict.fromkeys(tokens(query[:200])))[:12]
    if not terms:
        return []
    fts = " OR ".join(f'"{term}"' for term in terms)
    types = tuple(item.value for item in source_types)
    filter_types = " AND json_extract(s.record, '$.source_type') IN (" + ",".join("?" for _ in types) + ")" if types else ""
    with store.connect(readonly=True) as db:
        rows = db.execute(
            SELECT + " JOIN search ON search.span_id=e.id WHERE r.run_id=? AND search MATCH ?"
            + filter_types + " ORDER BY bm25(search), e.id LIMIT ?",
            (run_id, fts, *types, max(1, min(8, top_k))),
        ).fetchall()
    return [item for row in rows if (item := valid(row))]
