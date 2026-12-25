"""R8.1/R8.6 offline: a realistic 24-criterion mixed posting (duties, required incl. OR + AND,
preferred, eligibility, absent-required) completes investigation under the production planner
and graph with real local MCP and a deterministic scripted provider. No paid API calls.
"""
import asyncio

from eval.compare_batches import scripted_provider
from proofcv.config import Settings
from proofcv.evidence.index import read_span
from proofcv.ingest.profile import add_document
from proofcv.schemas import Category, Criterion, Profile, SourceType, Status
from proofcv.storage import Storage
from proofcv.workflow import budget
from proofcv.workflow.graph import investigate
from proofcv.workflow.requirements import normalize
from proofcv.workflow.scoring import score_run
from proofcv.workflow.service import start_run

from tests.integration.test_scale_reliability import scale_model

SUPPORTED = {
    "Python": "Built a Python inventory service for a synthetic class project.",
    "SQL": "Wrote SQL queries against a synthetic inventory database.",
    "Git": "Tracked the project in Git with regular commits.",
    "SQLite": "Stored the practice application's records in SQLite.",
    "HTML": "Built an HTML form for the practice inventory page.",
    "CSS": "Styled the practice inventory page with CSS.",
    "Excel": "Maintained an Excel workbook to reconcile synthetic inventory records.",
    "Pandas": "Used Pandas to clean synthetic inventory tables.",
    "Bash": "Wrote Bash scripts for local practice workflows.",
    "Linux": "Ran the practice application on a local Linux workstation.",
    "Pytest": "Wrote Pytest cases for the inventory service.",
    "Documentation": "Wrote documentation for the inventory project.",
    "Unit testing": "Added unit testing for the service functions.",
    "Code review": "Reviewed teammates' pull requests on the project.",
}
ABSENT = ("Kubernetes", "Terraform", "Redis", "Snowflake", "Rust")
OR_ALTERNATIVES = ("Python", "C++")          # Python supported -> OR = Direct
AND_ALTERNATIVES = ("SQL", "Git")            # both supported -> AND = Direct


def build(store):
    lines = [
        ("Write Python scripts", Category.RESPONSIBILITY, "single", ()),
        ("Review pull requests", Category.RESPONSIBILITY, "single", ()),
        ("Write unit tests", Category.RESPONSIBILITY, "single", ()),
        ("Maintain documentation", Category.RESPONSIBILITY, "single", ()),
        ("Python or C++", Category.REQUIRED, "OR", OR_ALTERNATIVES),
        ("SQL and Git", Category.REQUIRED, "AND", AND_ALTERNATIVES),
        ("SQLite", Category.REQUIRED, "single", ()),
        ("HTML", Category.REQUIRED, "single", ()),
        ("CSS", Category.REQUIRED, "single", ()),
        ("Excel", Category.REQUIRED, "single", ()),
        ("Pandas", Category.REQUIRED, "single", ()),
        ("Bash", Category.REQUIRED, "single", ()),
        ("Linux", Category.REQUIRED, "single", ()),
        ("Kubernetes", Category.REQUIRED, "single", ()),
        ("Terraform", Category.REQUIRED, "single", ()),
        ("Redis", Category.REQUIRED, "single", ()),
        ("Snowflake", Category.REQUIRED, "single", ()),
        ("Rust", Category.REQUIRED, "single", ()),
        ("Pytest", Category.PREFERRED, "single", ()),
        ("Documentation", Category.PREFERRED, "single", ()),
        ("Unit testing", Category.PREFERRED, "single", ()),
        ("Code review", Category.PREFERRED, "single", ()),
        ("Operations analysis", Category.RESPONSIBILITY, "single", ()),
        ("Authorised to work locally", Category.ELIGIBILITY, "single", ()),
    ]
    posting = "\n".join(label for label, *_ in lines)
    criteria = tuple(Criterion(label=label, excerpt=label, category=category, operator=operator, alternatives=alts)
                     for label, category, operator, alts in lines)
    offsets = tuple((posting.index(label), posting.index(label) + len(label)) for label, *_ in lines)
    rows = tuple(row.model_copy(update={"user_reviewed": True})
                 for row in normalize(posting, criteria, offsets=offsets))
    return posting, rows


def test_twenty_four_criteria_complete_offline(tmp_path):
    async def journey():
        store = Storage(tmp_path / "r8.sqlite3")
        store.initialize()
        resume = "\n".join(SUPPORTED.values())
        source, _ = add_document(store, "R8 resume.txt", resume.encode(), SourceType.RESUME)
        team, _ = add_document(store, "R8 team.md",
                               b"The class team evaluated Kubernetes. Candidate ownership is unconfirmed.",
                               SourceType.DOCUMENT)
        profile = Profile(name="Synthetic R8", sources=(source.source_id, team.source_id), original=resume)
        store.save_profile(profile)
        settings = Settings(provider="openai", model="r8-script", openai_key="offline",
                            openai_base_url="http://127.0.0.1:9/v1")
        posting, rows = build(store)
        assert len(rows) >= 24
        run = await start_run(store, profile, posting, settings)
        # Approve the 24/40 plan for six groups (R8.1), as the production path would on explicit consent.
        run = run.model_copy(update={"requirements": rows, "budgets": {
            **run.budgets, "approved_investigation_calls": 24, "approved_model_calls": 40}})
        store.save_run(run)
        assert budget.group_count(len(rows)) == 6
        run = await investigate(store, run, scale_model(settings))
        return run, store

    run, store = asyncio.run(journey())
    # R8.1: a completed 24-criterion run has no pending criteria and reaches investigated status.
    assert not run.pending_requirements, run.pending_requirements
    assert run.status == "investigated"
    assert all("tool_budget" not in (e.get("stop") or "") for e in run.trace)
    assert len(run.matches) == len(run.requirements)

    matched = {row.label: match for row, match in zip(run.requirements, run.matches, strict=True)}
    assert matched["Python or C++"].status == Status.DIRECT
    assert matched["SQL and Git"].status == Status.DIRECT
    assert matched["Kubernetes"].status not in {Status.DIRECT, Status.TRANSFERABLE}  # team-only
    for label in ABSENT:
        if label != "Kubernetes":
            assert matched[label].status == Status.NOT_FOUND, (label, matched[label].status)
    for match in run.matches:
        for key in match.span_ids:
            assert read_span(store, run.run_id, key, exact=True) is not None

    scores = score_run(store, run)
    assert scores.fit is not None and scores.denominator > 0
    attempts = store.model_attempts(run.run_id)
    assert attempts["investigation"] <= budget.MAX_INVESTIGATION
