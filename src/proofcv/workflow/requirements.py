import asyncio
import re
from html import unescape

from openai import APIStatusError, APITimeoutError
from pydantic import Field

from proofcv.schemas import Category, Criterion, Record, Requirement, digest
from proofcv.workflow.provider import Provider
from proofcv.workflow.state import WorkflowError


PROVIDER_ERRORS = {
    401: "The model provider rejected your API key. Check OPENAI_API_KEY in .env.",
    403: "The model provider denied access. Check your key's permissions and provider settings.",
    404: "The configured model is unavailable. Check PROOFCV_MODEL in .env and choose an available model.",
    429: "The model provider is rate-limiting requests. Wait a moment and try Extract requirements again.",
}
EXTRACTION_TIMEOUT_SECONDS = 20
DEMO_SECTIONS = {
    "key responsibilities": Category.RESPONSIBILITY,
    "responsibilities": Category.RESPONSIBILITY,
    "requirements": Category.REQUIRED,
    "qualifications": Category.REQUIRED,
    "preferred qualifications": Category.PREFERRED,
}


class Extraction(Record):
    requirements: tuple[Criterion, ...] = Field(max_length=24)


def normalize(job: str, rows: tuple[Criterion, ...]) -> tuple[Requirement, ...]:
    requirements = {}
    for row in rows:
        if not row.excerpt.strip() or row.excerpt not in job:
            raise WorkflowError("A requirement excerpt could not be located in the job posting.")
        alternatives = tuple(dict.fromkeys(option.strip() for option in row.alternatives if option.strip()))
        if row.operator != "single" and len({x.casefold() for x in alternatives}) < 2:
            raise WorkflowError("AND and OR requirements need at least two distinct alternatives.")
        group = alternatives if row.operator != "single" else (row.label,)
        key = (row.operator, tuple(sorted(option.casefold().strip() for option in group)))
        previous = requirements.get(key)
        if previous and (previous.category == Category.REQUIRED or row.category != Category.REQUIRED):
            continue
        requirements[key] = Requirement(
            **row.model_dump(exclude={"alternatives"}), alternatives=alternatives,
            requirement_id=digest(f"{digest(job)}:{key}")[:16],
        )
    return tuple(requirements.values())


def demo_extraction(job: str) -> Extraction:
    categories = {
        "required": Category.REQUIRED, "preferred": Category.PREFERRED,
        "responsibility": Category.RESPONSIBILITY, "learn": Category.LEARNING,
        "eligibility": Category.ELIGIBILITY,
    }
    rows = []
    section = None
    for line in job.splitlines():
        item = re.fullmatch(r"\s*(Required|Preferred|Responsibility|Learn|Eligibility):\s*(.{1,170})", line, re.I)
        if item:
            label = item[2].rstrip(". ")
            alternatives = tuple(re.split(r"\s+or\s+|\s+and\s+", label, flags=re.I))
            operator = "single"
            if len(alternatives) > 1:
                operator = "OR" if re.search(r"\sor\s", label, re.I) else "AND"
            rows.append(Criterion(excerpt=line, label=label, category=categories[item[1].lower()],
                                  operator=operator, alternatives=alternatives if operator != "single" else ()))
            continue

        bullet = re.fullmatch(r"\s*[-*•]\s+(.{1,1500})\s*", line)
        if section and bullet:
            label = unescape(bullet[1]).replace("**", "").strip()
            if section == Category.RESPONSIBILITY and ":" in label:
                label = label.partition(":")[0].strip() or label
            if label:
                category = section
                if section == Category.REQUIRED and re.search(r"\b(?:will be|is) an advantage\b", label, re.I):
                    category = Category.PREFERRED
                rows.append(Criterion(excerpt=line, label=label[:180].rstrip(), category=category))
        elif line.strip():
            # shortcut: demo reads explicit section bullets, use live extraction for unstructured text
            section = DEMO_SECTIONS.get(line.strip().strip("#*: ").casefold())
    return Extraction(requirements=tuple(rows[:24]))


async def extract(job: str, provider: Provider) -> tuple[Requirement, ...]:
    if not job.strip() or len(job) > 20_000:
        raise WorkflowError("Paste a job posting of 1–20,000 characters.")
    clean_job = provider.clean(job)
    if provider.client:
        try:
            async with asyncio.timeout(EXTRACTION_TIMEOUT_SECONDS):
                proposed = await provider.structured(
                    Extraction,
                    "Extract explicit qualifications, responsibilities and eligibility, each with a verbatim posting excerpt. "
                    "Collapse duplicates. Preserve AND/OR, units, priority, ambiguity and learning outcomes. "
                    "Use short criterion labels and at most 24 grouped criteria.",
                    {"posting": clean_job},
                )
        except (APITimeoutError, TimeoutError) as exc:
            raise WorkflowError(
                f"The model provider did not respond within {EXTRACTION_TIMEOUT_SECONDS:g} seconds. Try Extract requirements again."
            ) from exc
        except APIStatusError as exc:
            message = PROVIDER_ERRORS.get(exc.status_code)
            if message is None:
                raise
            raise WorkflowError(message) from exc
    else:
        proposed = demo_extraction(clean_job)
    return normalize(job, proposed.requirements)
