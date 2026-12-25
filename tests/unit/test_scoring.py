from proofcv.schemas import Category, Match, Requirement, Status
from proofcv.workflow.scoring import score


def test_weighted_coverage_and_eligibility():
    rows = tuple(Requirement(requirement_id=str(i), excerpt=label, label=label, category=category)
                 for i, (label, category) in enumerate([
                     ("Python", Category.REQUIRED), ("MCP", Category.REQUIRED),
                     ("PyTorch", Category.PREFERRED), ("Work authorization", Category.ELIGIBILITY),
                 ]))
    matches = tuple(Match(requirement_id=str(i), status=status, rationale="Fixture")
                    for i, status in enumerate((Status.DIRECT, Status.TRANSFERABLE, Status.UNKNOWN)))
    result = score(rows, matches, {"1"}, {"0", "2"})
    assert (result.fit, result.original, result.coverage) == (60.0, 20.0, 40.0)
    assert result == score(rows, matches, {"1"}, {"0", "2"})
    assert result.eligibility == {"Work authorization": "unknown"}
    assert score((rows[-1],), ()).fit is None
    assert score((*rows, rows[0]), matches).fit == 60.0
    duty = rows[0].model_copy(update={"requirement_id": "duty", "category": Category.RESPONSIBILITY})
    assert score((duty, *rows), matches).fit == 60.0
