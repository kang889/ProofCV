from dataclasses import dataclass
from io import BytesIO
from pathlib import PurePath
from zipfile import ZipFile

from docx import Document
from docx.table import Table
from pypdf import PdfReader

from proofcv.schemas import Kind, SourceType

MAX_UPLOAD = 8_000_000
TEXT_TYPES = {".txt", ".md", ".csv", ".json"}


@dataclass(frozen=True)
class Block:
    excerpt: str
    locator: str
    kind: Kind
    file_id: str = ""
    start: int = 1
    end: int = 1
    link: str | None = None


class IngestError(ValueError):
    pass


def docx_blocks(data: bytes) -> list[tuple[str, str]]:
    with ZipFile(BytesIO(data)) as archive:
        if sum(item.file_size for item in archive.infolist()) > 24_000_000:
            raise IngestError("The DOCX expands beyond the supported size.")
    blocks = []
    for number, element in enumerate(Document(BytesIO(data)).iter_inner_content(), 1):
        if isinstance(element, Table):
            for row_number, row in enumerate(element.rows, 1):
                for column, cell in enumerate(row.cells, 1):
                    blocks.append((f"table {number}, row {row_number}, column {column}", cell.text))
        else:
            blocks.append((f"paragraph {number}", element.text))
    return blocks


def pdf_blocks(data: bytes) -> list[tuple[str, str]]:
    reader = PdfReader(BytesIO(data))
    if reader.is_encrypted or len(reader.pages) > 50:
        raise IngestError("Upload an unencrypted PDF of at most 50 pages.")
    pages = [(f"page {number}", page.extract_text() or "")
             for number, page in enumerate(reader.pages, 1)]
    if sum(char.isalnum() for _, page in pages for char in page) < 20:
        raise IngestError("PDF has too little selectable text. Paste a transcription or upload DOCX.")
    return pages


def document_blocks(name: str, data: bytes, source_type: SourceType) -> list[Block]:
    if len(data) > MAX_UPLOAD:
        raise IngestError("Upload a file of at most 8 MB.")
    suffix = PurePath(name).suffix.lower()
    try:
        if suffix == ".docx":
            rows = docx_blocks(data)
        elif suffix == ".pdf":
            rows = pdf_blocks(data)
        elif suffix in TEXT_TYPES:
            rows = [(f"line {i}", line) for i, line in enumerate(data.decode("utf-8-sig").splitlines(), 1)]
        else:
            raise IngestError("Use DOCX, text-based PDF, TXT, MD, CSV or JSON.")
    except IngestError:
        raise
    except Exception as exc:
        raise IngestError("The file could not be read. Try an unlocked document or UTF-8 text.") from exc

    kind = Kind.ASSERTION if source_type == SourceType.RESUME else Kind.PROJECT
    if source_type == SourceType.CONFIRMATION:
        kind = Kind.OWNERSHIP
    blocks = []
    for locator, excerpt in rows:
        for offset in range(0, len(excerpt), 1800):
            part = excerpt[offset:offset + 1800]
            if part.strip():
                place = f"{locator}, characters {offset + 1}–{offset + len(part)}" if len(excerpt) > 1800 else locator
                blocks.append(Block(part, place, kind))
    if not blocks:
        raise IngestError("The source contains no readable text.")
    return blocks
