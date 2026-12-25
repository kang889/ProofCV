from collections import Counter
from dataclasses import dataclass

from proofcv.schemas import Category, Draft, Match, Requirement, Run, SourceType, Status, Verdict
from proofcv.evidence.index import read_span
from proofcv.workflow.graph import FACTORS


@dataclass(frozen=True)
class Scores:
    fit: float | None
    original: float | None
    coverage: float | None
    denominator: int
    fit_points: float
    original_points: float
    coverage_points: float
    counts: dict[str, int]
    eligibility: dict[str, str]


def weight(requirement: Requirement) -> int:
    if requirement.category == Category.REQUIRED:
        return 2
    if requirement.category == Category.PREFERRED:
        return 1
    return int(requirement.category == Category.RESPONSIBILITY and requirement.score_responsibility)


def score(requirements: tuple[Requirement, ...], matches: tuple[Match, ...],
          original_ids=frozenset(), covered_ids=frozenset()) -> Scores:
    by_id = {match.requirement_id: match for match in matches}
    groups = {}
    for row in requirements:
        labels = row.alternatives if row.operator != "single" else (row.label,)
        key = (row.category == Category.ELIGIBILITY, row.operator, tuple(sorted(label.strip().casefold() for label in labels)))
        if key not in groups or weight(row) > weight(groups[key]):
            groups[key] = row
    eligibility = {}
    counts = Counter()
    fit_points = original_points = coverage_points = 0.0
    denominator = 0
    for row in groups.values():
        match = by_id.get(row.requirement_id)
        if row.category == Category.ELIGIBILITY:
            eligibility[row.label] = match.eligibility if match else "unknown"
            continue
        status = match.status if match else Status.UNKNOWN
        counts[status.value] += 1
        units = weight(row)
        denominator += units
        points = units * FACTORS[status]
        fit_points += points
        if row.requirement_id in original_ids:
            original_points += points
        if row.requirement_id in covered_ids:
            coverage_points += points

    def percent(points):
        return round(100 * points / denominator, 1) if denominator else None

    return Scores(percent(fit_points), percent(original_points), percent(coverage_points), denominator,
                  fit_points, original_points, coverage_points, dict(counts), eligibility)


def score_run(store, run: Run, draft: Draft | None = None) -> Scores:
    original = set()
    for match in run.matches:
        requirement = next(item for item in run.requirements if item.requirement_id == match.requirement_id)
        if match.status in {Status.DIRECT, Status.TRANSFERABLE}:
            source_groups = (match.alternatives.values() if requirement.operator == "AND" else (match,))
            if all(any(
                found and found[0].source_type == SourceType.RESUME
                for span_id in member.span_ids if (found := read_span(store, run.run_id, span_id))
            ) for member in source_groups):
                original.add(match.requirement_id)
    covered = set()
    if draft and draft.approval:
        covered = {requirement for claim in draft.claims if claim.verdict == Verdict.SUPPORTED
                   for requirement in claim.verified_requirements}
    return score(run.requirements, run.matches, original, covered)
