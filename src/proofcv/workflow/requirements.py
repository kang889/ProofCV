import re

from pydantic import Field

from proofcv.schemas import Category, Criterion, Record, Requirement, digest
from proofcv.workflow.provider import Provider
from proofcv.workflow.state import WorkflowError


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
    return Extraction(requirements=tuple(rows[:24]))


async def extract(job: str, provider: Provider) -> tuple[Requirement, ...]:
    if not job.strip() or len(job) > 20_000:
        raise WorkflowError("Paste a job posting of 1–20,000 characters.")
    clean_job = provider.clean(job)
    if provider.client:
        proposed = await provider.structured(
            Extraction,
            "Extract explicit technical criteria and eligibility, each with a verbatim posting excerpt. "
            "Collapse duplicates. Preserve AND/OR, units, priority, ambiguity and learning outcomes. "
            "Use short technology or qualification labels and at most 24 grouped criteria.",
            {"posting": clean_job},
        )
    else:
        proposed = demo_extraction(clean_job)
    return normalize(job, proposed.requirements)
