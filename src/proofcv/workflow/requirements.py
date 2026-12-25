import asyncio
import re
from dataclasses import dataclass
from html import unescape
from typing import Literal

from openai import APIStatusError, APITimeoutError
from pydantic import Field

from proofcv.schemas import Category, Criterion, Record, Requirement, digest
from proofcv.workflow.provider import STATUS_ERRORS, Provider, ProviderError
from proofcv.workflow.state import WorkflowError


EXTRACTION_TIMEOUT_SECONDS = 20
DEMO_SECTIONS = {
    "key responsibilities": Category.RESPONSIBILITY,
    "responsibilities": Category.RESPONSIBILITY,
    "requirements": Category.REQUIRED,
    "qualifications": Category.REQUIRED,
    "preferred qualifications": Category.PREFERRED,
    "preferred requirements": Category.PREFERRED,
    "desirable qualifications": Category.PREFERRED,
    "minimum qualifications": Category.REQUIRED,
    "key requirements": Category.REQUIRED,
    "eligibility": Category.ELIGIBILITY,
}


class Extraction(Record):
    requirements: tuple[Criterion, ...]


def normalize(job: str, rows: tuple[Criterion, ...], *, preserve_prior=False) -> tuple[Requirement, ...]:
    requirements = {}
    positions = {}
    for row in rows:
        if not row.excerpt.strip() or row.excerpt not in job:
            raise WorkflowError("A requirement excerpt could not be located in the job posting.")
        alternatives = tuple(dict.fromkeys(option.strip() for option in row.alternatives if option.strip()))
        if row.operator != "single" and len({x.casefold() for x in alternatives}) < 2:
            raise WorkflowError("AND and OR requirements need at least two distinct alternatives.")
        group = alternatives if row.operator != "single" else (row.label,)
        key = (row.operator, tuple(sorted(option.casefold().strip() for option in group)))
        previous = requirements.get(key)
        start = job.find(row.excerpt, positions.get(row.excerpt, 0))
        if start < 0:
            start = job.index(row.excerpt)
        end = start + len(row.excerpt)
        positions[row.excerpt] = end
        ranges = tuple(dict.fromkeys([*(previous.source_ranges if previous else ()), (start, end)]))
        if previous and (preserve_prior or previous.category == Category.REQUIRED or row.category != Category.REQUIRED):
            requirements[key] = previous.model_copy(update={"source_ranges": ranges})
            continue
        requirements[key] = Requirement(
            **row.model_dump(exclude={"alternatives"}), alternatives=alternatives,
            requirement_id=digest(f"{digest(job)}:{key}")[:16], source_ranges=ranges,
        )
    return tuple(requirements.values())


def extract_local(job: str) -> Extraction:
    categories = {
        "required": Category.REQUIRED, "preferred": Category.PREFERRED,
        "responsibility": Category.RESPONSIBILITY, "learn": Category.LEARNING,
        "eligibility": Category.ELIGIBILITY,
    }
    rows = []
    section = None
    for line in job.splitlines():
        if len(line) > 1600:
            continue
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
                explicit = re.search(r"\b\d+(?:\.\d+)?\+?\s*(?:years?|months?)\b", label, re.I)
                degree = re.match(r"(?i)(?:an? )?(diploma|degree|certificate) or (diploma|degree|certificate)(.*)", label)
                alternatives = tuple(f"{part}{degree[3]}"[:180] for part in degree.groups()[:2]) if degree else ()
                ambiguous = bool(re.search(r"\bor\b", label, re.I)) and not alternatives
                rows.append(Criterion(excerpt=line, label=label[:180].rstrip(), category=category,
                                      minimum=explicit[0] if explicit else "",
                                      operator="OR" if alternatives else "single", alternatives=alternatives,
                                      priority="ambiguous" if ambiguous else "standard"))
        elif line.strip():
            # shortcut: demo reads explicit section bullets, use live extraction for unstructured text
            section = DEMO_SECTIONS.get(line.strip().strip("#*: ").casefold())
    return Extraction(requirements=tuple(rows))


demo_extraction = extract_local


class EnrichedCriterion(Record):
    source_id: str
    label: str = Field(min_length=1, max_length=180)
    category: Category
    operator: Literal["single", "AND", "OR"] = "single"
    alternatives: tuple[str, ...] = Field(default=(), max_length=8)
    minimum: str = ""
    priority: Literal["standard", "high", "ambiguous"] = "standard"


class Enrichment(Record):
    requirements: tuple[EnrichedCriterion, ...] = Field(max_length=24)


@dataclass(frozen=True)
class ExtractionReport:
    rows: tuple[Requirement, ...]
    method: str
    unresolved: int
    error: str = ""
    notice: str = ""


def uncovered_lines(job, local):
    known = {row.excerpt for row in local}
    seen_section = False
    uncovered = {}
    offset = 0
    for line in job.splitlines(keepends=True):
        plain = line.rstrip("\r\n")
        heading = plain.strip().strip("#*: ").casefold() in DEMO_SECTIONS
        seen_section |= heading
        short_title = bool(local and not seen_section and len(plain) < 90 and
                           not any(mark in plain for mark in (".", ":", ";", "?"))
                           and re.match(r"\s*[-*•]\s", plain) is None)
        if plain.strip() and plain not in known and not heading and not short_title:
            for start in range(0, len(plain), 1500):
                excerpt = plain[start:start + 1500]
                if excerpt.strip():
                    uncovered[f"line-{offset + start}"] = excerpt
        offset += len(line)
    return uncovered


async def extract_report(job: str, provider: Provider) -> ExtractionReport:
    if not job.strip() or len(job) > 20_000:
        raise WorkflowError("Paste a job posting of 1?20,000 characters.")
    local = extract_local(job).requirements
    missing = uncovered_lines(job, local)
    rows = normalize(job, local)
    status = "local" if rows else "manual"
    notice = "More than 24 criteria were found. Review the complete list and select up to 24 for investigation." if len(rows) > 24 else ""
    if not missing or provider.settings.provider == "demo" and provider.client is None:
        return ExtractionReport(rows, status, len(missing), notice=notice)
    if provider.client is None:
        return ExtractionReport(rows, status, len(missing), "configuration", provider.settings.provider_error)
    context = {}
    used = 0
    for key, text in missing.items():
        if used + len(text) > 12_000 or len(context) >= 60:
            break
        context[key] = provider.clean(text)
        used += len(text)
    try:
        async with asyncio.timeout(EXTRACTION_TIMEOUT_SECONDS):
            proposed = await provider.structured(
                Enrichment,
                "Extract only explicit job criteria from the supplied numbered text segments. Use source_id from the "
                "input. Preserve categories, AND/OR and exact stated minimums. Skip headings or unrelated text.",
                {"segments": context},
            )
        additions = []
        covered = set()
        for row in proposed.requirements:
            if row.source_id not in context:
                raise ProviderError("invalid_output", "The provider cited a segment outside the supplied posting.")
            additions.append(Criterion(excerpt=missing[row.source_id], **row.model_dump(exclude={"source_id"})))
            covered.add(row.source_id)
        merged = normalize(job, (*local, *additions), preserve_prior=True)
        if len(merged) > 24:
            notice = "Review the complete list and select up to 24 criteria for investigation."
        return ExtractionReport(merged, "enriched" if additions else status, len(missing) - len(covered), notice=notice)
    except (APITimeoutError, TimeoutError):
        return ExtractionReport(rows, status, len(missing), "timeout", "The model provider did not respond in time.")
    except APIStatusError as exc:
        code, message = STATUS_ERRORS.get(exc.status_code, ("provider", "The provider could not complete extraction."))
        return ExtractionReport(rows, status, len(missing), code, message)
    except ProviderError as exc:
        return ExtractionReport(rows, status, len(missing), exc.code, str(exc))
    except (ValueError, TypeError):
        return ExtractionReport(rows, status, len(missing), "invalid_output", "The provider returned invalid criteria.")


async def extract(job: str, provider: Provider) -> tuple[Requirement, ...]:
    return (await extract_report(job, provider)).rows
