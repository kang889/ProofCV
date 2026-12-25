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


# R9.3: per-criterion rubric rows from the SAME canonical calculation as the overall result.
STATUS_LABELS = {Status.DIRECT: "Met", Status.TRANSFERABLE: "Partial",
                 Status.NOT_FOUND: "Not evidenced", Status.UNKNOWN: "Unclear evidence"}
PRIORITY_LABELS = {Category.REQUIRED: "Required", Category.PREFERRED: "Preferred",
                   Category.RESPONSIBILITY: "Responsibility", Category.LEARNING: "Learning outcome",
                   Category.ELIGIBILITY: "Eligibility"}
ELIGIBILITY_LABELS = {"met": "Met", "not met": "Not met", "unknown": "Not established"}


@dataclass(frozen=True)
class RubricRow:
    requirement_id: str
    label: str
    priority: str           # Required / Preferred / Responsibility / Learning outcome / Eligibility
    category: Category
    max_points: int         # 0 for eligibility and non-scored rows
    earned: float | None    # None when pending (not yet assessed)
    assessment: str         # Met / Partial / Not evidenced / Unclear evidence / Pending / Not scored / eligibility word
    pending: bool
    scored: bool            # participates in the overall denominator
    eligibility: str = ""   # met / not met / unknown, eligibility rows only


@dataclass(frozen=True)
class RubricResult:
    rows: tuple[RubricRow, ...]
    earned: float
    maximum: int
    overall: float | None   # None when any scored row is pending or the denominator is zero
    counts: dict[str, int]  # Met / Partial / Not evidenced / Unclear evidence / Pending
    pending: int
    assessed: int           # scored rows with a completed assessment
    scored_total: int       # scored rows (assessed + pending)


def score_string(row: RubricRow) -> str:
    # Readable earned/max for the table, e.g. "2/2", "0.5/1", "—" for pending, "N/A" for non-scored.
    if not row.scored:
        return "N/A"
    if row.pending or row.earned is None:
        return "—"
    earned = int(row.earned) if row.earned == int(row.earned) else row.earned
    return f"{earned}/{row.max_points}"


# Input: requirements, matches, pending requirement IDs | Action: one canonical pass producing the
# deduped per-criterion rubric and the overall resume-match score | Output: RubricResult (R9.3)
def rubric_rows(requirements: tuple[Requirement, ...], matches: tuple[Match, ...],
                pending_ids=frozenset()) -> RubricResult:
    by_id = {match.requirement_id: match for match in matches}
    groups: dict = {}
    order: list = []
    for row in requirements:
        labels = row.alternatives if row.operator != "single" else (row.label,)
        key = (row.category == Category.ELIGIBILITY, row.operator,
               tuple(sorted(label.strip().casefold() for label in labels)))
        if key not in groups:
            order.append(key)
            groups[key] = row
        elif weight(row) > weight(groups[key]):
            groups[key] = row
    rows: list[RubricRow] = []
    counts: Counter = Counter()
    earned_total = 0.0
    maximum = 0
    pending_count = 0
    assessed = scored_total = 0
    any_pending_scored = False
    for key in order:
        row = groups[key]
        match = by_id.get(row.requirement_id)
        is_pending = row.requirement_id in pending_ids
        if row.category == Category.ELIGIBILITY:
            state = match.eligibility if match and not is_pending else "unknown"
            rows.append(RubricRow(row.requirement_id, row.label, PRIORITY_LABELS[row.category], row.category,
                                  0, None, "Pending" if is_pending else ELIGIBILITY_LABELS[state],
                                  is_pending, False, eligibility=state))
            pending_count += is_pending
            continue
        units = weight(row)
        if units == 0:  # non-scored responsibilities / learning outcomes
            rows.append(RubricRow(row.requirement_id, row.label, PRIORITY_LABELS[row.category], row.category,
                                  0, None, "Pending" if is_pending else "Not scored", is_pending, False))
            pending_count += is_pending
            continue
        maximum += units
        scored_total += 1
        if is_pending or match is None:
            rows.append(RubricRow(row.requirement_id, row.label, PRIORITY_LABELS[row.category], row.category,
                                  units, None, "Pending", True, True))
            counts["Pending"] += 1
            pending_count += 1
            any_pending_scored = True
            continue
        points = units * FACTORS[match.status]
        earned_total += points
        assessment = STATUS_LABELS[match.status]
        counts[assessment] += 1
        assessed += 1
        rows.append(RubricRow(row.requirement_id, row.label, PRIORITY_LABELS[row.category], row.category,
                              units, points, assessment, False, True))
    overall = None if any_pending_scored or maximum == 0 else round(100 * earned_total / maximum, 1)
    return RubricResult(tuple(rows), earned_total, maximum, overall, dict(counts),
                        pending_count, assessed, scored_total)
