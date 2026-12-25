import re
from dataclasses import dataclass
from html import unescape

from proofcv.schemas import Category


SECTIONS = {
    Category.RESPONSIBILITY: ("key responsibilities", "responsibilities", "duties", "what you'll do", "what you will do"),
    Category.REQUIRED: ("requirements", "qualifications", "minimum qualifications", "required qualifications",
                        "key requirements", "essential", "essential requirements", "what you bring"),
    Category.PREFERRED: ("preferred qualifications", "preferred requirements", "desirable qualifications",
                         "desirable", "nice to have"),
    Category.LEARNING: ("learning outcomes", "what you'll learn"),
    Category.ELIGIBILITY: ("eligibility", "eligibility requirements"),
}
HEADINGS = {name: category for category, names in SECTIONS.items() for name in names}
UNRELATED = {"other information", "about us", "about the company", "benefits", "what we offer",
             "compensation", "how to apply", "application process", "equal opportunity"}
NEWLINES = "\r\n\v\f\x1c\x1d\x1e\x85\u2028\u2029"
MARKER = re.compile(r"^\s*(?:[-*+\u2022\u25e6\u25aa\u2023\u2013\u2014]|\d+[.)]|\(\d+\)|[a-z][.)]|\([a-z]\))\s+", re.I)
EXPLICIT = re.compile(r"^(Required|Preferred|Responsibility|Learn|Eligibility)\s*:\s*(.+)$", re.I)
EXPLICIT_CATEGORIES = {category.value: category for category in Category} | {"learn": Category.LEARNING}


@dataclass(frozen=True)
class JobSegment:
    start: int
    end: int
    raw: str
    text: str
    category: Category | None
    reason: str = ""
    explicit: bool = False

    @property
    def source_id(self) -> str:
        return f"line-{self.start}"


def display(text: str) -> str:
    text = unescape(text).replace("**", "").replace("__", "").replace("\u2019", "'")
    text = re.sub(r"(?<!\w)([*_])([^*_]+)\1(?!\w)", r"\2", text)
    return " ".join(text.split())


def segment_posting(job: str) -> tuple[JobSegment, ...]:
    segments = []
    section = None
    reason = "Unclassified text"
    offset = 0
    previous_indent = None
    previous_marked = False
    for physical in job.splitlines(keepends=True):
        start, offset = offset, offset + len(physical)
        raw = physical.rstrip(NEWLINES)
        marker = MARKER.match(unescape(raw))
        body = unescape(raw)[marker.end():] if marker else raw
        text = display(body)
        if not text:
            previous_indent = None
            continue
        end = start + len(raw)
        heading = re.sub(r"^#{1,6}\s+", "", text).rstrip(": ").casefold()
        explicit = EXPLICIT.fullmatch(text)
        if not marker and heading in HEADINGS:
            section, reason = HEADINGS[heading], ""
            previous_indent = None
            continue
        if not marker and heading in UNRELATED:
            section, reason = None, "Unrelated section"
            previous_indent = None
            continue
        if not marker and not explicit and (
            re.match(r"^#{1,6}\s+", text) or (text.endswith(":") and len(text.split()) <= 10)
        ):
            section, reason = None, "Unclassified section"
            segments.append(JobSegment(start, end, raw, text, None, "Unclassified heading"))
            previous_indent = None
            continue
        indent = len(raw) - len(raw.lstrip())
        previous = segments[-1] if previous_indent is not None else None
        if not marker and not explicit and previous and (
            indent > previous_indent
            or (previous_marked and " " in previous.text and not previous.text.endswith((".", "!", "?", ";"))
                and re.match(r"^[a-z]", text))
            or previous.raw.endswith("  ")
        ):
            segments[-1] = JobSegment(previous.start, end, job[previous.start:end],
                                      f"{previous.text} {text}", previous.category,
                                      previous.reason, previous.explicit)
        else:
            category = EXPLICIT_CATEGORIES[explicit[1].casefold()] if explicit else section
            segments.append(JobSegment(start, end, raw, explicit[2] if explicit else text,
                                       category, "" if category else reason, bool(explicit)))
            previous_indent = indent
            previous_marked = bool(marker)
    return tuple(segments)
