from pathlib import PurePath

from proofcv.evidence.index import ingest
from proofcv.ingest.documents import IngestError, document_blocks
from proofcv.schemas import Source, SourceType, digest
from proofcv.storage import Storage


def add_document(store: Storage, name: str, data: bytes, kind: SourceType, *,
                 locator: str = "", public: bool = False) -> tuple[Source, str]:
    key = digest(data)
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
                    access_state="unsupported" if notice else "ok")
    return ingest(store, source, raw, blocks), "\n".join(block.excerpt for block in blocks)
