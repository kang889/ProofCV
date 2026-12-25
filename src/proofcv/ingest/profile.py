from pathlib import PurePath

from proofcv.evidence.index import ingest
from proofcv.ingest.documents import IngestError, document_blocks
from proofcv.schemas import Source, SourceType, digest
from proofcv.storage import Storage


def document_text(name, data, blocks):
    if blocks and PurePath(name).suffix.lower() in {".txt", ".md", ".csv", ".json"}:
        return data.decode("utf-8-sig")
    return "\n".join(block.excerpt for block in blocks)


def add_document(store: Storage, name: str, data: bytes, kind: SourceType, *,
                 locator: str = "", public: bool = False, snapshot: bytes | None = None) -> tuple[Source, str]:
    key = digest(snapshot if snapshot is not None else data)
    file = PurePath(name.replace("\\", "/"))
    title = file.stem[:140] + file.suffix[:20]
    try:
        blocks = document_blocks(name, data, kind)
        notice = ""
    except IngestError as exc:
        blocks = []
        notice = str(exc)
    raw = data if blocks else b""
    source = Source(source_type=kind, title=title, locator=locator, sha256=digest(raw), version=key,
                    privacy="public" if public else "private", notice=notice,
                    access_state="unsupported" if notice else "ok",
                    snapshot_sha256=digest(snapshot) if snapshot is not None else "")
    stored = ingest(store, source, raw, blocks, snapshot=snapshot)
    return stored, document_text(title, data, blocks)
