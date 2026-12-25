import asyncio
import re
from dataclasses import dataclass, replace
from typing import Literal

from openai import APIStatusError, APITimeoutError
from pydantic import Field

from proofcv.schemas import Category, Criterion, Record, Requirement, digest
from proofcv.workflow.job_segments import JobSegment, display, segment_posting
from proofcv.workflow.provider import STATUS_ERRORS, Provider, ProviderError
from proofcv.workflow.state import WorkflowError


EXTRACTION_TIMEOUT_SECONDS = 20
MINIMUM = re.compile(r"\b\d+(?:\.\d+)?\+?\s*(?:years?|months?)\b", re.I)


class Extraction(Record):
    requirements: tuple[Criterion, ...]


def normalize(job: str, rows: tuple[Criterion, ...], *, offsets=()) -> tuple[Requirement, ...]:
    if offsets and len(offsets) != len(rows):
        raise WorkflowError("Each requirement needs a posting range.")
    requirements = []
    positions = {}
    job_version = digest(job)
    for index, row in enumerate(rows):
        if offsets:
            start, end = offsets[index]
        else:
            start = job.find(row.excerpt, positions.get(row.excerpt, 0))
            end = start + len(row.excerpt)
            positions[row.excerpt] = end
        if start < 0 or end > len(job) or not row.excerpt.strip() or job[start:end] != row.excerpt:
            raise WorkflowError("A requirement excerpt could not be located in the job posting.")
        alternatives = tuple(dict.fromkeys(option.strip() for option in row.alternatives if option.strip()))
        if row.operator != "single" and len({x.casefold() for x in alternatives}) < 2:
            raise WorkflowError("AND and OR requirements need at least two distinct alternatives.")
        key = (start, end, row.category, row.operator, row.label.casefold(), alternatives)
        requirements.append(Requirement(
            **row.model_dump(exclude={"alternatives"}), alternatives=alternatives,
            requirement_id=digest(f"{job_version}:{key}")[:16], source_ranges=((start, end),),
        ))
    if len({row.requirement_id for row in requirements}) != len(requirements):
        raise WorkflowError("Two criteria use the same posting range and wording.")
    return tuple(requirements)


def local_criterion(segment: JobSegment) -> Criterion:
    label, category = segment.text, segment.category
    if segment.explicit:
        label = label.rstrip(". ")
    elif category == Category.RESPONSIBILITY and ":" in label:
        label = label.partition(":")[0].strip() or label
    if category == Category.REQUIRED and re.search(
        r"\b(?:(?:will be|is) an advantage|preferred|nice to have)\b", label, re.I
    ):
        category = Category.PREFERRED
    minimum = MINIMUM.search(segment.text)
    degree = re.match(r"(?:an? )?(diploma|degree|certificate) or (diploma|degree|certificate)(.*)", label, re.I)
    alternatives = tuple(f"{part}{degree[3]}"[:180] for part in degree.groups()[:2]) if degree else ()
    operator = "OR" if alternatives else "single"
    if segment.explicit and not alternatives:
        connector = re.search(r"\s(or|and)\s", label, re.I)
        if connector:
            operator = connector[1].upper()
            alternatives = tuple(re.split(rf"\s{connector[1]}\s", label, flags=re.I))
    ambiguous = bool(re.search(r"\bor\b", label, re.I)) and not alternatives
    return Criterion(excerpt=segment.raw, label=label[:180].rstrip(), category=category,
                     minimum=minimum[0] if minimum else "", operator=operator, alternatives=alternatives,
                     priority="ambiguous" if ambiguous else "standard")


def extract_local(job: str) -> Extraction:
    return Extraction(requirements=tuple(local_criterion(item) for item in segment_posting(job) if item.category))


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


class EnrichedCriterionWire(Record):
    source_id: str
    label: str
    category: Category
    operator: Literal["single", "AND", "OR"]
    alternatives: list[str]
    minimum: str
    priority: Literal["standard", "high", "ambiguous"]


class EnrichmentWire(Record):
    requirements: list[EnrichedCriterionWire]


@dataclass(frozen=True)
class ExtractionReport:
    rows: tuple[Requirement, ...]
    method: str
    pending: tuple[JobSegment, ...] = ()
    excluded: int = 0
    error: str = ""
    notice: str = ""

    @property
    def unresolved(self):
        return len(self.pending)


LIMIT_NOTICE = "More than 24 criteria were found. Review the complete list and select up to 24 for investigation."


def local_report(job: str) -> ExtractionReport:
    if not job.strip() or len(job) > 20_000:
        raise WorkflowError("Paste a job posting of 1 to 20,000 characters.")
    segments = segment_posting(job)
    classified = [s for s in segments if s.category]
    pending = tuple(s for s in segments if not s.category and s.reason != "Unrelated section")
    rows = normalize(job, tuple(map(local_criterion, classified)), offsets=[(s.start, s.end) for s in classified])
    return ExtractionReport(rows, "local" if rows else "manual", pending,
                            len(segments) - len(classified) - len(pending),
                            notice=LIMIT_NOTICE if len(rows) > 24 else "")


async def extract_report(job: str, provider: Provider, *, saved: ExtractionReport | None = None,
                         enrich=True) -> ExtractionReport:
    report = saved or local_report(job)
    if not enrich or not report.pending or provider.settings.provider == "demo" and provider.client is None:
        return report
    if provider.client is None:
        return replace(report, error="configuration", notice=provider.settings.provider_error)
    context = {}
    segments = {s.source_id: s for s in report.pending}
    used = 0
    for key, segment in segments.items():
        if used + len(segment.text) > 12_000 or len(context) >= 60:
            continue
        context[key] = provider.clean(segment.text)
        used += len(segment.text)
    if not context:
        return replace(report, notice="Review the remaining long segments using the saved posting.")
    try:
        async with asyncio.timeout(EXTRACTION_TIMEOUT_SECONDS + provider.settings.request_seconds - 20):
            proposed = await provider.structured(
                Enrichment,
                "Extract only explicit job criteria from the supplied text segments. Use an input source_id. "
                "Keep exact stated minimums and qualifiers, and omit headings and unrelated text.",
                {"segments": context}, wire=EnrichmentWire,
            )
        additions = []
        covered = set()
        invalid = False
        for row in proposed.requirements:
            segment = segments.get(row.source_id)
            if row.source_id not in context or row.source_id in covered:
                invalid = True
                continue
            minimum = display(row.minimum).casefold()
            if ((minimum and minimum not in segment.text.casefold())
                    or any(stated.casefold() not in minimum for stated in MINIMUM.findall(segment.text))):
                invalid = True
                continue
            criterion = Criterion(excerpt=segment.raw, **row.model_dump(exclude={"source_id"}))
            try:
                additions.extend(normalize(job, (criterion,), offsets=[(segment.start, segment.end)]))
            except WorkflowError:
                invalid = True
                continue
            covered.add(row.source_id)
        rows = tuple(sorted((*report.rows, *additions), key=lambda row: row.source_ranges or ((len(job), len(job)),)))
        pending = tuple(s for s in report.pending if s.source_id not in covered)
        return replace(report, rows=rows, pending=pending, method="enriched" if additions else report.method,
                       error="invalid_output" if invalid else "",
                       notice=("Some AI suggestions could not be matched to the saved posting." if invalid else
                               LIMIT_NOTICE if len(rows) > 24 else ""))
    except (APITimeoutError, TimeoutError):
        return replace(report, error="timeout", notice="The model provider did not respond in time.")
    except APIStatusError as exc:
        code, message = STATUS_ERRORS.get(exc.status_code, ("provider", "The provider could not complete extraction."))
        return replace(report, error=code, notice=message)
    except ProviderError as exc:
        return replace(report, error=exc.code, notice=str(exc))
    except (ValueError, TypeError):
        return replace(report, error="invalid_output", notice="The provider returned invalid criteria.")


async def extract(job: str, provider: Provider) -> tuple[Requirement, ...]:
    return (await extract_report(job, provider)).rows
