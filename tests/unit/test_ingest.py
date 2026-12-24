from io import BytesIO

from docx import Document
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from proofcv.evidence.index import search
from proofcv.ingest.profile import add_document
from proofcv.schemas import Run, SourceType


def test_docx_order_and_scanned_pdf(store):
    doc = Document()
    doc.add_paragraph("First paragraph")
    doc.add_table(rows=1, cols=1).cell(0, 0).text = "Table entry"
    doc.add_paragraph("Last paragraph")
    raw = BytesIO()
    doc.save(raw)
    source, text = add_document(store, "resume.docx", raw.getvalue(), SourceType.RESUME)
    assert source.access_state == "ok"
    assert text.splitlines() == ["First paragraph", "Table entry", "Last paragraph"]
    writer = PdfWriter()
    writer.add_blank_page(width=612, height=792)
    raw = BytesIO()
    writer.write(raw)
    source, text = add_document(store, "scanned.pdf", raw.getvalue(), SourceType.RESUME)
    assert source.access_state == "unsupported"
    assert "selectable text" in source.notice
    assert text == ""


def test_text_pdf_is_indexed_with_page_locator(store):
    writer = PdfWriter()
    page = writer.add_blank_page(width=612, height=792)
    font = DictionaryObject({NameObject("/Type"): NameObject("/Font"),
                             NameObject("/Subtype"): NameObject("/Type1"),
                             NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({
        NameObject("/Font"): DictionaryObject({NameObject("/F1"): font}),
    })
    content = DecodedStreamObject()
    content.set_data(b"BT /F1 11 Tf 72 720 Td (Synthetic Python project evidence.) Tj ET")
    page[NameObject("/Contents")] = writer._add_object(content)
    output = BytesIO()
    writer.write(output)
    source, original = add_document(store, "text.pdf", output.getvalue(), SourceType.RESUME)
    run = Run(profile_version="fixture", job_version="fixture", model="fixture")
    store.save_run(run, job="Fixture", sources=(source.source_id,))
    _, cited = search(store, run.run_id, "Python")[0]
    assert cited.locator == "page 1" and cited.excerpt == original
