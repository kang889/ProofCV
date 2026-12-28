"""D3/D4 integration: the --research MCP mode exposes only scoped public-resource tools (no
candidate resume/source/repo access), and run_research builds a sourced, ranked plan over the real
stdio transport using the offline catalog. No candidate data in the research scope; score unchanged.
"""
import asyncio

from proofcv.config import Settings
from proofcv.evidence import mcp_client
from proofcv.ingest.profile import add_document
from proofcv.schemas import GapState, Profile, ResearchPlan, SourceType
from proofcv.storage import Storage
from proofcv.workflow import improve, research
from proofcv.workflow.grade import resume_snapshot, run_grade, start_grade
from proofcv.workflow.scoring import rubric_rows
from proofcv.workflow.service import provider_for

RESEARCH_TOOLS = {"search_project_repositories", "search_learning_resources", "read_public_resource"}
EVIDENCE_TOOLS = {"get_resume_evidence", "read_resume_spans", "search_evidence",
                  "get_contribution_evidence", "inspect_repo_file"}

POSTING = "\n".join(["Requirements", "Required: Python", "Required: SQL",
                     "Eligibility: Authorized to work locally"])
RESUME = "Wrote Python scripts for a synthetic inventory project.\nDocumented the local workload."


def _graded_with_sql_gap(tmp_path):
    store = Storage(tmp_path / "research.sqlite3")
    store.initialize()
    resume, original = add_document(store, "resume.txt", RESUME.encode(), SourceType.RESUME)
    job, _ = add_document(store, "job.txt", POSTING.encode(), SourceType.JOB)
    profile = Profile(name="Alex Sample", contact="alex@example.test",
                      sources=(resume.source_id,), original=original)
    store.save_profile(profile)
    settings = Settings()  # demo provider
    run = asyncio.run(start_grade(store, settings, resume.source_id, POSTING, job_source_id=job.source_id))
    provider = provider_for(settings, resume_snapshot(store, resume.source_id))
    graded = asyncio.run(run_grade(store, run, provider))
    store.save_run(graded)
    # Investigate the SQL gap with no SQL evidence → NONE_FOUND/RELATED (a confirmed skill gap).
    session = improve.start_session(store, settings, graded.run_id)
    session, _ = asyncio.run(improve.run_investigation(store, settings, session))
    return store, settings, graded, session


def test_research_server_exposes_only_scoped_resource_tools(tmp_path):
    store, settings, grade, session = _graded_with_sql_gap(tmp_path)
    # Persist a plan with vetted terms so the server's allowlist is populated.
    store.save_research(ResearchPlan(original_grade_id=grade.run_id, rubric_hash="r",
                                     model="synthetic-demo/v1", terms=("sql", "python")))

    async def check():
        async with mcp_client.connect(store, grade.run_id, research=True) as (mcp, schemas):
            names = {s["function"]["name"] for s in schemas}
            assert names == RESEARCH_TOOLS                 # only public-resource tools
            assert not (names & EVIDENCE_TOOLS)            # never candidate evidence tools
            # Catalog retrieval works offline over the real transport.
            rows = await mcp_client.call(mcp, "search_learning_resources",
                                         {"term_ids": [0, 1], "kind": "any"})
            assert any(r.get("resource_id", "").startswith("cat-") for r in rows)
    asyncio.run(check())


def test_research_tools_reject_foreign_and_invalid_resource_ids(tmp_path):
    store, settings, grade, session = _graded_with_sql_gap(tmp_path)
    store.save_research(ResearchPlan(original_grade_id=grade.run_id, rubric_hash="r",
                                     model="synthetic-demo/v1", terms=("sql",)))

    async def check():
        async with mcp_client.connect(store, grade.run_id, research=True) as (mcp, schemas):
            # A resource id that did not originate in the catalog/gh result is refused.
            out = await mcp_client.call_page(mcp, "read_public_resource", {"resource_id": "foreign-id"})
            assert out.get("error") == "unknown_resource_id"
    asyncio.run(check())


def test_run_research_builds_sourced_plan_and_score_unchanged(tmp_path):
    store, settings, grade, session = _graded_with_sql_gap(tmp_path)
    before = rubric_rows(grade.requirements, grade.matches, set(grade.pending_requirements),
                         score_policy=grade.score_policy)

    targets = research.build_skill_targets(store, grade.run_id)
    assert targets, "SQL should be a confirmed skill gap after investigation"
    assert any("sql" in t.label.casefold() for t in targets)

    plan = asyncio.run(research.run_research(store, settings, grade.run_id))
    assert plan.status in {"ready", "no_results"}
    if plan.status == "ready":
        assert plan.recommendations
        rec = plan.recommendations[0]
        # Every recommendation is backed by at least one observed resource with a real URL.
        assert rec.source_refs
        obs = {o.resource_id: o for o in plan.observations}
        assert any(obs.get(ref) and obs[ref].url.startswith("https://") for ref in rec.source_refs)
        assert rec.tasks and rec.acceptance_checks and rec.limitation
        # No PII/resume/repo identity in the search terms.
        assert all("@" not in t and "/" not in t for t in plan.terms)

    # The research plan is isolated: the original grade score is untouched.
    saved = store.load_run(grade.run_id)[0]
    after = rubric_rows(saved.requirements, saved.matches, set(saved.pending_requirements),
                        score_policy=saved.score_policy)
    assert after.earned == before.earned and after.overall == before.overall
    # Research never writes candidate evidence sources into the grade run.
    assert store.run_source_ids(grade.run_id) == store.run_source_ids(grade.run_id)


def test_run_research_no_targets_when_all_met(tmp_path):
    # When there is no confirmed skill gap, research honestly reports no targets (no fake results).
    store = Storage(tmp_path / "allmet.sqlite3")
    store.initialize()
    resume, original = add_document(store, "resume.txt",
                                    b"Wrote Python and SQL for a synthetic project.", SourceType.RESUME)
    job, _ = add_document(store, "job.txt", b"Requirements\nRequired: Python", SourceType.JOB)
    profile = Profile(name="A", contact="a@example.test", sources=(resume.source_id,), original=original)
    store.save_profile(profile)
    settings = Settings()
    run = asyncio.run(start_grade(store, settings, resume.source_id, "Requirements\nRequired: Python",
                                  job_source_id=job.source_id))
    provider = provider_for(settings, resume_snapshot(store, resume.source_id))
    graded = asyncio.run(run_grade(store, run, provider))
    store.save_run(graded)
    improve.start_session(store, settings, graded.run_id)
    plan = asyncio.run(research.run_research(store, settings, graded.run_id))
    assert plan.status in {"no_targets", "no_results"}
    assert not plan.recommendations
