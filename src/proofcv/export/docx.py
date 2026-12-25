from io import BytesIO

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.shared import Inches, Pt, RGBColor

from proofcv.schemas import Draft, Profile

SECTIONS = ("Education", "Experience", "Projects", "Technical Skills")


def sections(draft: Draft):
    # R8.4: group each section's claims by entry heading in first-seen order so the exported
    # document shows every entry (degree, role, project) with its bullets, not a flat list.
    for section in SECTIONS:
        claims = [claim for claim in draft.claims if claim.section == section]
        if not claims:
            continue
        entries: list[tuple[str, list[str]]] = []
        index: dict[str, int] = {}
        for claim in claims:
            key = claim.entry.strip()
            if key not in index:
                index[key] = len(entries)
                entries.append((key, []))
            entries[index[key]][1].append(claim.text)
        yield section, entries


def add_link(paragraph, url: str):
    relation = paragraph.part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)
    link = OxmlElement("w:hyperlink")
    link.set(qn("r:id"), relation)
    run = OxmlElement("w:r")
    props = OxmlElement("w:rPr")
    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    props.append(underline)
    run.append(props)
    text = OxmlElement("w:t")
    text.text = url
    run.append(text)
    link.append(run)
    paragraph._p.append(link)


def render(profile: Profile, draft: Draft, *, compact: bool = False) -> bytes:
    document = Document()
    document.core_properties.author = ""
    document.core_properties.title = "Resume"
    page = document.sections[0]
    page.page_width, page.page_height = Inches(8.5), Inches(11)
    page.top_margin = page.bottom_margin = Inches(0.65 if compact else 0.75)
    page.left_margin = page.right_margin = Inches(0.72)

    normal = document.styles["Normal"]
    normal.font.name = profile.resume_font
    normal.font.size = Pt(11)
    normal.font.color.rgb = RGBColor.from_string("18201F")
    normal.paragraph_format.space_after = Pt(3 if compact else 5)
    normal.paragraph_format.line_spacing = 1.05
    normal.paragraph_format.keep_together = True

    title = document.styles["Title"]
    title.font.name, title.font.size = profile.resume_font, Pt(19)
    title.font.color.rgb = RGBColor.from_string("18201F")
    title.paragraph_format.space_after = Pt(3)
    title.paragraph_format.keep_with_next = True

    heading = document.styles["Heading 1"]
    heading.font.name, heading.font.size, heading.font.bold = profile.resume_font, Pt(12), True
    heading.font.color.rgb = RGBColor.from_string("18201F")
    heading.paragraph_format.space_before = Pt(6 if compact else 10)
    heading.paragraph_format.space_after = Pt(2)
    heading.paragraph_format.keep_with_next = True

    bullet = document.styles.add_style("Resume bullet", WD_STYLE_TYPE.PARAGRAPH)
    bullet.base_style = normal
    bullet.paragraph_format.left_indent = Inches(0.16)
    bullet.paragraph_format.first_line_indent = Inches(-0.16)
    document.add_paragraph(profile.name, style="Title")
    if profile.contact:
        document.add_paragraph(profile.contact)
    for url in profile.links:
        add_link(document.add_paragraph(), str(url))
    for label, entries in sections(draft):
        document.add_heading(label, level=1)
        for entry, lines in entries:
            if entry:
                paragraph = document.add_paragraph()
                run = paragraph.add_run(entry)
                run.bold = True
            for line in lines:
                document.add_paragraph(f"•  {line}", style="Resume bullet")
    output = BytesIO()
    document.save(output)
    return output.getvalue()
