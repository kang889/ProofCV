"""R10 gold fixtures (offline, synthetic): assessment-type classification on the local/demo path,
the independent priority/type logic, optionality fixes, and the pure qualification-only scorer.

Human labels are written here before any model output. The demo classifier is conservative and
deterministic; live model semantic accuracy is NOT claimed from these fixtures (R10 §7).
"""
from proofcv.schemas import AssessmentType, Category, Match, Ownership, Requirement, Status, digest
from proofcv.workflow.job_segments import segment_posting
from proofcv.workflow.requirements import local_criterion, local_report
from proofcv.workflow.scoring import rubric_rows, score_string


# --- classification: Hydra-X-like paraphrased requirements (not copied) ---------------------------

def classify(line):
    # One explicit requirement line -> its local Criterion (category + assessment_type).
    segment = next(s for s in segment_posting(line) if s.category)
    return local_criterion(segment)


def test_optionality_would_be_advantageous_is_preferred_not_required():
    c = classify("Required: Ability to read and write basic code would be advantageous")
    assert c.category == Category.PREFERRED           # context-bound optionality downgrades the clause
    assert c.assessment_type == AssessmentType.QUALIFICATION


def test_preferred_provider_is_not_an_optionality_qualifier():
    c = classify("Required: Experience with the preferred provider platform")
    assert c.category == Category.REQUIRED            # "preferred provider" is a noun phrase, not optional


def test_preference_cue_classifies_as_preference():
    c = classify("Required: Comfortable in a startup environment")
    assert c.assessment_type == AssessmentType.PREFERENCE
    assert c.category == Category.REQUIRED            # priority independent of type


def test_startup_experience_is_qualification_not_preference():
    c = classify("Required: Experience working in a startup environment")
    assert c.assessment_type == AssessmentType.QUALIFICATION


def test_behavioral_cue_classifies_as_behavioral():
    for line in ("Required: Takes initiative", "Required: Able to meet tight deadlines",
                 "Required: Self-motivated"):
        assert classify(line).assessment_type == AssessmentType.BEHAVIORAL


def test_technical_requirement_stays_qualification():
    c = classify("Required: Knowledge of operational regulation")
    assert c.assessment_type == AssessmentType.QUALIFICATION


def test_eligibility_and_context_types():
    elig = classify("Eligibility: Currently enrolled as an undergraduate")
    assert elig.assessment_type == AssessmentType.ELIGIBILITY
    duty = classify("Responsibility: Support the operations team")
    assert duty.assessment_type == AssessmentType.CONTEXT


def test_mixed_and_group_is_mixed_unscored_with_reason():
    # Explicit "self-motivated and interested in custody" mixes behavioral + preference.
    c = classify("Required: Self-motivated and interested in custody operations")
    assert c.operator == "AND"
    assert c.assessment_type == AssessmentType.MIXED_UNSCORED and c.classification_reason


def test_report_preserves_every_requirement_and_exact_excerpts():
    job = "\n".join([
        "Requirements",
        "Required: Knowledge of operational regulation",
        "Required: Comfortable in a startup environment",
        "- Able to code would be advantageous",
        "Eligibility: Currently enrolled as an undergraduate",
    ])
    report = local_report(job)
    assert len(report.rows) == 4            # nothing dropped
    assert all(job[a:b] == row.excerpt for row in report.rows for a, b in row.source_ranges)
    types = {row.label: row.assessment_type for row in report.rows}
    assert types["Knowledge of operational regulation"] == AssessmentType.QUALIFICATION
    assert types["Comfortable in a startup environment"] == AssessmentType.PREFERENCE
    coding = next(r for r in report.rows if "code" in r.label)
    assert coding.category == Category.PREFERRED and coding.assessment_type == AssessmentType.QUALIFICATION


# --- R10 pure qualification-only scoring (§6) -----------------------------------------------------

def req(label, category, atype, operator="single", alternatives=()):
    return Requirement(label=label, excerpt=label, category=category, operator=operator,
                       alternatives=alternatives, assessment_type=atype,
                       requirement_id=digest(label)[:16], user_reviewed=True)


def match(rid, status, eligibility="unknown", gap=""):
    return Match(requirement_id=rid, status=status, rationale="r", gap=gap, eligibility=eligibility,
                 ownership=Ownership.SELF_REPORTED)


V2 = "resume-evidence-v2"


def _worked_fixture():
    rows = [
        req("Python", Category.REQUIRED, AssessmentType.QUALIFICATION),          # Met 2/2
        req("SQL", Category.REQUIRED, AssessmentType.QUALIFICATION),             # Partial 1/2
        req("Coding advantageous", Category.PREFERRED, AssessmentType.QUALIFICATION),  # Met 1/1
        req("Takes initiative", Category.REQUIRED, AssessmentType.BEHAVIORAL),   # N/A
        req("Interest in custody", Category.REQUIRED, AssessmentType.PREFERENCE),# N/A
        req("Current student", Category.ELIGIBILITY, AssessmentType.ELIGIBILITY),# N/A
        req("Support the team", Category.RESPONSIBILITY, AssessmentType.CONTEXT),# N/A
    ]
    matches = (
        match(rows[0].requirement_id, Status.DIRECT),
        match(rows[1].requirement_id, Status.TRANSFERABLE),
        match(rows[2].requirement_id, Status.DIRECT),
        match(rows[3].requirement_id, Status.DIRECT),          # behavioral "Supporting evidence"
        match(rows[4].requirement_id, Status.NOT_FOUND),       # preference "Needs confirmation"
        match(rows[5].requirement_id, Status.UNKNOWN, eligibility="met"),
    )
    return tuple(rows), matches


def test_worked_fixture_scores_four_of_five_80_percent():
    rows, matches = _worked_fixture()
    result = rubric_rows(rows, matches, score_policy=V2)
    assert result.earned == 4 and result.maximum == 5 and result.overall == 80.0
    assert result.scored_total == 3                 # only the three qualifications are scored
    labels = {r.label: r.assessment for r in result.rows}
    assert labels["Takes initiative"] == "Supporting evidence"
    assert labels["Interest in custody"] == "Needs confirmation"
    assert labels["Current student"] == "Met"       # eligibility met, but not scored
    scores = {r.label: score_string(r) for r in result.rows}
    assert scores["Python"] == "2/2" and scores["SQL"] == "1/2" and scores["Coding advantageous"] == "1/1"
    assert scores["Takes initiative"] == "N/A" and scores["Interest in custody"] == "N/A"


def test_qualitative_change_does_not_change_the_score():
    rows, matches = _worked_fixture()
    base = rubric_rows(rows, matches, score_policy=V2).overall
    # Flip the preference row to a self-reported direct: the headline is unchanged.
    flipped = tuple(match(m.requirement_id, Status.DIRECT) if m.requirement_id == rows[4].requirement_id
                    else m for m in matches)
    assert rubric_rows(rows, flipped, score_policy=V2).overall == base == 80.0


def test_pending_scored_qualification_withholds_score():
    rows, matches = _worked_fixture()
    pending = {rows[1].requirement_id}             # SQL pending
    result = rubric_rows(rows, matches, pending, score_policy=V2)
    assert result.overall is None


def test_pending_classification_withholds_even_if_scored_rows_complete():
    # An unresolved (pending) non-scored row still withholds the headline in R10 (could be scored).
    rows, matches = _worked_fixture()
    pending = {rows[3].requirement_id}             # a behavioral row left unresolved
    result = rubric_rows(rows, matches, pending, score_policy=V2)
    assert result.overall is None


def test_only_personal_or_eligibility_gives_na_not_pending():
    rows = (
        req("Takes initiative", Category.REQUIRED, AssessmentType.BEHAVIORAL),
        req("Current student", Category.ELIGIBILITY, AssessmentType.ELIGIBILITY),
    )
    matches = (match(rows[0].requirement_id, Status.DIRECT),
               match(rows[1].requirement_id, Status.UNKNOWN, eligibility="met"))
    result = rubric_rows(rows, matches, score_policy=V2)
    assert result.scored_total == 0 and result.overall is None and result.maximum == 0


def test_filters_do_not_change_the_denominator():
    rows, matches = _worked_fixture()
    result = rubric_rows(rows, matches, score_policy=V2)
    # The denominator is computed over all scored qualifications regardless of any UI filter.
    assert result.maximum == 5


def test_dedup_keeps_distinct_assessment_types():
    # Same label text but different types must remain distinct rows under R10.
    a = req("Python", Category.REQUIRED, AssessmentType.QUALIFICATION)
    b = Requirement(label="Python", excerpt="Python interest", category=Category.REQUIRED,
                    assessment_type=AssessmentType.PREFERENCE, requirement_id=digest("py-pref")[:16],
                    user_reviewed=True)
    result = rubric_rows((a, b), (match(a.requirement_id, Status.DIRECT),), score_policy=V2)
    assert len([r for r in result.rows if r.label == "Python"]) == 2


def test_legacy_policy_scores_required_regardless_of_type():
    # score_policy "1" keeps R9 behavior (category-based), ignoring assessment_type.
    rows = (req("Takes initiative", Category.REQUIRED, AssessmentType.BEHAVIORAL),)
    result = rubric_rows(rows, (match(rows[0].requirement_id, Status.DIRECT),), score_policy="1")
    assert result.maximum == 2 and result.overall == 100.0
