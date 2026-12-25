from io import BytesIO

from docx import Document
from docx.opc.constants import RELATIONSHIP_TYPE
from pypdf import PdfReader

from proofcv.export.docx import sections
from proofcv.schemas import Draft, Profile
from proofcv.workflow.state import WorkflowError


def expected(profile: Profile, draft: Draft) -> list[str]:
    elements = [profile.name, *([profile.contact] if profile.contact else []), *map(str, profile.links)]
    for label, entries in sections(draft):
        elements.append(label)
        for entry, lines in entries:
            if entry:
                elements.append(entry)
            elements.extend(lines)
    return elements


def normalize(text: str) -> str:
    return " ".join(text.split())


def verify_docx(data: bytes, profile: Profile, draft: Draft):
    document = Document(BytesIO(data))
    actual = [p.text.removeprefix("•  ") for p in document.paragraphs]
    links = [rel.target_ref for rel in document.part.rels.values()
             if rel.reltype == RELATIONSHIP_TYPE.HYPERLINK and rel.is_external]
    if actual != expected(profile, draft) or links != list(map(str, profile.links)):
        raise WorkflowError("The DOCX text or links differ from the approved draft.")


def verify_pdf(data: bytes, profile: Profile, draft: Draft):
    document = PdfReader(BytesIO(data))
    if len(document.pages) != 1:
        raise WorkflowError("The resume exceeded one page. Remove a lower-priority line and approve again.")
    page = document.pages[0]
    actual = normalize((page.extract_text() or "").replace("•", ""))
    if actual != normalize(" ".join(expected(profile, draft)).replace("•", "")):
        raise WorkflowError("The PDF parser did not recover the approved text in order.")
    links = []
    for reference in page.get("/Annots", []):
        action = reference.get_object().get("/A")
        if action and action.get("/URI"):
            url = str(action["/URI"])
            if url not in links:
                links.append(url)
    if links != list(dict.fromkeys(map(str, profile.links))):
        raise WorkflowError("The PDF links differ from the confirmed profile.")
