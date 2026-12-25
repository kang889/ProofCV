"""R9.3: the canonical rubric_rows reconciles with the overall and matches the 5/8 example."""
from proofcv.schemas import Category, Match, Ownership, Requirement, Status, digest
from proofcv.workflow.scoring import rubric_rows, score, score_string


def req(label, category, operator="single", alternatives=()):
    return Requirement(label=label, excerpt=label, category=category, operator=operator,
                       alternatives=alternatives, requirement_id=digest(label)[:16], user_reviewed=True)


def match(requirement_id, status, eligibility="unknown"):
    return Match(requirement_id=requirement_id, status=status, rationale="r", eligibility=eligibility,
                 ownership=Ownership.SELF_REPORTED)


def test_five_of_eight_example():
    # required C++/Python 2/2, required SQL 1/2, required trading systems 0/2,
    # preferred Linux 1/1, preferred Git 1/1 -> 5/8 = 62.5%, 3 met, 1 partial, 1 not evidenced.
    rows = [
        req("C++ or Python", Category.REQUIRED, "OR", ("C++", "Python")),
        req("SQL", Category.REQUIRED),
        req("Trading systems", Category.REQUIRED),
        req("Linux", Category.PREFERRED),
        req("Git", Category.PREFERRED),
    ]
    matches = (
        match(rows[0].requirement_id, Status.DIRECT),
        match(rows[1].requirement_id, Status.TRANSFERABLE),
        match(rows[2].requirement_id, Status.NOT_FOUND),
        match(rows[3].requirement_id, Status.DIRECT),
        match(rows[4].requirement_id, Status.DIRECT),
    )
    result = rubric_rows(tuple(rows), matches)
    assert result.earned == 5 and result.maximum == 8 and result.overall == 62.5
    assert result.counts == {"Met": 3, "Partial": 1, "Not evidenced": 1}
    # Reconciles exactly with the overall score() calculation.
    assert score(tuple(rows), matches).fit == 62.5
    strings = {r.label: score_string(r) for r in result.rows}
    assert strings["C++ or Python"] == "2/2" and strings["SQL"] == "1/2" and strings["Trading systems"] == "0/2"


def test_pending_withholds_overall():
    rows = (req("Python", Category.REQUIRED), req("SQL", Category.REQUIRED))
    matches = (match(rows[0].requirement_id, Status.DIRECT),)
    result = rubric_rows(rows, matches, pending_ids={rows[1].requirement_id})
    assert result.overall is None            # no completed total while a scored row is pending
    assert result.pending == 1 and result.assessed == 1 and result.scored_total == 2
    pending_row = next(r for r in result.rows if r.requirement_id == rows[1].requirement_id)
    assert pending_row.assessment == "Pending" and score_string(pending_row) == "—"


def test_eligibility_and_unscored_separate():
    rows = (
        req("Python", Category.REQUIRED),
        req("Authorized to work", Category.ELIGIBILITY),
        req("Attend standups", Category.RESPONSIBILITY),
    )
    matches = (
        match(rows[0].requirement_id, Status.DIRECT),
        match(rows[1].requirement_id, Status.UNKNOWN, eligibility="met"),
    )
    result = rubric_rows(rows, matches)
    assert result.maximum == 2 and result.overall == 100.0     # only Python is scored
    elig = next(r for r in result.rows if r.category == Category.ELIGIBILITY)
    duty = next(r for r in result.rows if r.category == Category.RESPONSIBILITY)
    assert elig.assessment == "Met" and not elig.scored and score_string(elig) == "N/A"
    assert duty.assessment == "Not scored" and not duty.scored


def test_denominator_zero_is_not_applicable():
    rows = (req("Attend standups", Category.RESPONSIBILITY),)
    result = rubric_rows(rows, ())
    assert result.maximum == 0 and result.overall is None


def test_dedup_collapses_equivalent_criteria():
    a = req("Python", Category.REQUIRED)
    b = req("python", Category.PREFERRED)   # same normalized label; highest weight kept
    result = rubric_rows((a, b), (match(a.requirement_id, Status.DIRECT),))
    scored = [r for r in result.rows if r.scored]
    assert len(scored) == 1 and scored[0].max_points == 2    # kept the Required (weight 2), not doubled
