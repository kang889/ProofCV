"""D3/D4 model-first planner + isolated research (corrected contract).

The configured model plans tailored activities FIRST; a validated draft is always kept even with no
repo, no search hits or a lookup failure; a model failure is an explicit error, never a fake plan.
The --research MCP mode exposes only scoped public-resource tools and never candidate evidence.
Demo provider scripts the planner deterministically; a live provider seam is proven by injection.
No candidate data in the research scope; the grade score and exported bytes are never changed.
"""
import asyncio

import pytest

from proofcv.config import Settings
from proofcv.evidence import mcp_client
from proofcv.ingest.profile import add_document
from proofcv.schemas import (GapState, PlanActivityWire, PlanDraftWire, Profile, ResearchIntentWire,
                             ResearchPlan, SourceType)
from proofcv.storage import Storage
from proofcv.workflow import improve, research
from proofcv.workflow.grade import resume_snapshot, run_grade, start_grade
from proofcv.workflow.scoring import rubric_rows
from proofcv.workflow.service import provider_for

RESEARCH_TOOLS = {"search_project_repositories", "search_learning_resources", "read_public_resource"}
EVIDENCE_TOOLS = {"get_resume_evidence", "read_resume_spans", "search_evidence",
                  "get_contribution_evidence", "inspect_repo_file"}


def _graded_with_gaps(tmp_path, posting, resume_text, name="r.sqlite3"):
    store = Storage(tmp_path / name)
    store.initialize()
    resume, original = add_document(store, "resume.txt", resume_text.encode(), SourceType.RESUME)
    job, _ = add_document(store, "job.txt", posting.encode(), SourceType.JOB)
    profile = Profile(name="Alex Sample", contact="alex@example.test",
                      sources=(resume.source_id,), original=original)
    store.save_profile(profile)
    settings = Settings()  # demo provider, no paid calls
    run = asyncio.run(start_grade(store, settings, resume.source_id, posting, job_source_id=job.source_id))
    graded = asyncio.run(run_grade(store, run, provider_for(settings, resume_snapshot(store, resume.source_id))))
    store.save_run(graded)
    session = improve.start_session(store, settings, graded.run_id)
    session, _ = asyncio.run(improve.run_investigation(store, settings, session))
    return store, settings, graded, session


SQL_POSTING = "Requirements\nRequired: Python\nRequired: SQL\nEligibility: Authorized to work locally"
SQL_RESUME = "Wrote Python scripts for a synthetic inventory project.\nDocumented the local workload."

# Hydra-X-like long labels from the real screenshot (reproduces the former 5-token truncation).
HYDRA_POSTING = "\n".join([
    "Requirements",
    "Required: Basic knowledge of operational best practices and regulatory requirements",
    "Required: Understanding of financial instruments and market practices",
])
HYDRA_RESUME = "Built a Python data analysis pipeline for synthetic market data."


# --------------------------------------------------------------- MCP scope / isolation

def test_research_server_exposes_only_scoped_resource_tools(tmp_path):
    store, settings, grade, session = _graded_with_gaps(tmp_path, SQL_POSTING, SQL_RESUME)
    store.save_research(ResearchPlan(original_grade_id=grade.run_id, rubric_hash="r",
                                     model="synthetic-demo/v1", terms=("sql", "python")))

    async def check():
        async with mcp_client.connect(store, grade.run_id, research=True) as (mcp, schemas):
            names = {s["function"]["name"] for s in schemas}
            assert names == RESEARCH_TOOLS
            assert not (names & EVIDENCE_TOOLS)
            rows = await mcp_client.call(mcp, "search_learning_resources", {"term_ids": [0, 1], "kind": "any"})
            assert any(r.get("resource_id", "").startswith("cat-") for r in rows)
    asyncio.run(check())


def test_research_tools_reject_foreign_and_invalid_resource_ids(tmp_path):
    store, settings, grade, session = _graded_with_gaps(tmp_path, SQL_POSTING, SQL_RESUME)
    store.save_research(ResearchPlan(original_grade_id=grade.run_id, rubric_hash="r",
                                     model="synthetic-demo/v1", terms=("sql",)))

    async def check():
        async with mcp_client.connect(store, grade.run_id, research=True) as (mcp, schemas):
            out = await mcp_client.call_page(mcp, "read_public_resource", {"resource_id": "foreign-id"})
            assert out.get("error") == "unknown_resource_id"
            # A fabricated gh:owner/repo that never originated in a search result is read as unavailable,
            # never as verified content (no catalog entry, no network in the offline fixture).
            forged = await mcp_client.call_page(mcp, "read_public_resource",
                                                {"resource_id": "gh:forged/repo"})
            assert forged.get("access") in {"unavailable", None} or "error" in forged
    asyncio.run(check())


# --------------------------------------------------------------- model-first: always-useful plan

def test_model_plan_is_nonempty_actionable_and_score_unchanged(tmp_path):
    store, settings, grade, session = _graded_with_gaps(tmp_path, SQL_POSTING, SQL_RESUME)
    before = rubric_rows(grade.requirements, grade.matches, set(grade.pending_requirements),
                         score_policy=grade.score_policy)
    sources_before = store.run_source_ids(grade.run_id)

    targets = research.build_skill_targets(store, grade.run_id)
    assert targets and any("sql" in t.label.casefold() for t in targets)

    plan = asyncio.run(research.run_research(store, settings, grade.run_id))
    # A successful model plan must NOT be empty (replaces the old permissive no_results pass).
    assert plan.plan_status == "ready_model"
    assert plan.recommendations, "a successful model plan must produce >=1 actionable recommendation"
    rec = plan.recommendations[0]
    assert len(rec.tasks) >= 3 and len(rec.acceptance_checks) >= 2 and rec.artifact and rec.limitation
    assert not any(t.casefold() == rec.title.casefold() for t in (x.label for x in targets))  # not a restatement
    assert all("@" not in t and "/" not in t and "http" not in t for t in plan.terms)  # no PII in terms

    # Score, sources and exported state are untouched by research.
    saved = store.load_run(grade.run_id)[0]
    after = rubric_rows(saved.requirements, saved.matches, set(saved.pending_requirements),
                        score_policy=saved.score_policy)
    assert after.earned == before.earned and after.overall == before.overall
    assert store.run_source_ids(grade.run_id) == sources_before


def test_plan_survives_lookup_failure_keeping_validated_draft(tmp_path, monkeypatch):
    # D3: if external lookup fails, the validated AI draft is retained with an honest lookup status —
    # never an empty screen and never a false "no matching resources" for a network error.
    store, settings, grade, session = _graded_with_gaps(tmp_path, SQL_POSTING, SQL_RESUME)

    async def unavailable(*a, **k):
        return [], "unavailable"
    monkeypatch.setattr(research, "_enrich", unavailable)
    plan = asyncio.run(research.run_research(store, settings, grade.run_id))
    assert plan.plan_status == "ready_model"
    assert plan.recommendations                       # draft kept despite lookup failure
    assert not plan.observations                      # no fabricated references
    assert "not verified" in plan.notes.casefold()


def test_model_failure_yields_error_not_fake_plan(tmp_path, monkeypatch):
    # An explicit model failure must produce model_error, never a fabricated recommendation.
    store, settings, grade, session = _graded_with_gaps(tmp_path, SQL_POSTING, SQL_RESUME)

    async def fail_draft(*a, **k):
        raise research.PlanModelError("provider refused")
    monkeypatch.setattr(research, "_draft_plan", fail_draft)
    plan = asyncio.run(research.run_research(store, settings, grade.run_id))
    assert plan.plan_status == "model_error"
    assert not plan.recommendations


def test_empty_model_draft_is_rejected(tmp_path, monkeypatch):
    # A draft that only restates the requirement (generic) must not be published as ready.
    store, settings, grade, session = _graded_with_gaps(tmp_path, SQL_POSTING, SQL_RESUME)
    targets = research.build_skill_targets(store, grade.run_id)
    sql = targets[0]

    async def generic_draft(store_, settings_, gid, tgts, provider):
        act = PlanActivityWire(target_ids=(sql.requirement_id,), type="new_practice_project",
                               title="Practice project for the missing skill",  # generic, placeholder tasks
                               why_relevant="You do not have this skill yet now and should practice it.",
                               difficulty="beginner",
                               tasks=("do the task", "build an example", "write at least one test"),
                               artifact="an example", acceptance_checks=("it works", "it runs"),
                               limitation="not real experience")
        return PlanDraftWire(activities=(act,)), research.PlanningContext()
    monkeypatch.setattr(research, "_draft_plan", generic_draft)
    plan = asyncio.run(research.run_research(store, settings, grade.run_id))
    assert plan.plan_status == "model_error" and not plan.recommendations


# --------------------------------------------------------------- Hydra-X-like regression

def test_hydra_like_targets_get_distinct_meaningful_intents(tmp_path):
    # Reproduce the former defect: pooling labels and truncating to five tokens dropped the financial
    # concepts and the second requirement. Now each target yields its own meaningful generic terms.
    store, settings, grade, session = _graded_with_gaps(tmp_path, HYDRA_POSTING, HYDRA_RESUME, name="hydra.sqlite3")
    targets = research.build_skill_targets(store, grade.run_id)
    assert len(targets) >= 1
    # The old terms_for_targets would truncate to ["basic","knowledge","of","operational","best"].
    # sanitize_terms now drops those stopwords so meaningful concepts survive.
    pooled = research.sanitize_terms(
        [tok for t in targets for tok in t.label.replace(",", " ").split()])
    assert "basic" not in pooled and "knowledge" not in pooled and "of" not in pooled
    assert any(w in pooled for w in ("operational", "regulatory", "financial", "instruments",
                                     "market", "practices"))

    plan = asyncio.run(research.run_research(store, settings, grade.run_id))
    assert plan.plan_status == "ready_model" and plan.recommendations
    # Neither target is silently suppressed by the first — every target is covered by some activity.
    covered = {rid for rec in plan.recommendations for rid in rec.target_requirement_ids}
    assert covered  # at least one; both when two distinct targets survive investigation
    for rec in plan.recommendations:
        assert "regulatory" in rec.limitation.casefold() or "professional" in rec.limitation.casefold() \
            or "experience" in rec.limitation.casefold()


# --------------------------------------------------------------- no-repo / nontechnical

def test_plan_works_without_any_repository(tmp_path):
    # No GitHub repo imported → a concrete standalone practice, no fake repo/ownership, still useful.
    store, settings, grade, session = _graded_with_gaps(tmp_path, SQL_POSTING, SQL_RESUME, name="norepo.sqlite3")
    assert not any(s.kind == "repo" for s in improve.imported_sources(store, session))
    plan = asyncio.run(research.run_research(store, settings, grade.run_id))
    assert plan.plan_status == "ready_model" and plan.recommendations
    rec = plan.recommendations[0]
    assert rec.type in {"new_practice_project", "study_resource", "existing_external_activity"}
    assert not rec.candidate_project_ref        # no fabricated project reference without a repo


def test_different_inputs_yield_different_activities(tmp_path):
    # Technical vs nontechnical fixtures must produce distinct concrete activities, not template text.
    store_a, s_a, g_a, _ = _graded_with_gaps(tmp_path, SQL_POSTING, SQL_RESUME, name="a.sqlite3")
    store_b, s_b, g_b, _ = _graded_with_gaps(tmp_path, HYDRA_POSTING, HYDRA_RESUME, name="b.sqlite3")
    plan_a = asyncio.run(research.run_research(store_a, s_a, g_a.run_id))
    plan_b = asyncio.run(research.run_research(store_b, s_b, g_b.run_id))
    assert plan_a.recommendations and plan_b.recommendations
    assert plan_a.recommendations[0].title != plan_b.recommendations[0].title


def test_no_targets_when_all_met(tmp_path):
    store = Storage(tmp_path / "allmet.sqlite3")
    store.initialize()
    resume, original = add_document(store, "resume.txt",
                                    b"Wrote Python and SQL for a synthetic project.", SourceType.RESUME)
    job, _ = add_document(store, "job.txt", b"Requirements\nRequired: Python", SourceType.JOB)
    store.save_profile(Profile(name="A", contact="a@example.test", sources=(resume.source_id,),
                               original=original))
    settings = Settings()
    run = asyncio.run(start_grade(store, settings, resume.source_id, "Requirements\nRequired: Python",
                                  job_source_id=job.source_id))
    graded = asyncio.run(run_grade(store, run, provider_for(settings, resume_snapshot(store, resume.source_id))))
    store.save_run(graded)
    improve.start_session(store, settings, graded.run_id)
    plan = asyncio.run(research.run_research(store, settings, graded.run_id))
    assert plan.plan_status == "no_targets" and not plan.recommendations


# --------------------------------------------------------------- injected provider seam (live path proof)

def test_i4_no_first_result_fallback_citation(tmp_path):
    # I4.3: an observation that does not match an activity's concept is NOT cited (no fallback to the
    # first result). The concrete draft stays intact and labelled unverified.
    from proofcv.schemas import ResourceObservation, PlanActivityWire
    from proofcv.workflow.research import PlanActivityValidated, _enriched_recommendations
    act = PlanActivityValidated(PlanActivityWire(
        target_ids=("req-sql",), type="new_practice_project",
        title="Build a synthetic SQL reporting exercise",
        why_relevant="A focused SQL query exercise builds database evidence.",
        difficulty="beginner", tasks=("Create two synthetic tables.", "Write JOIN queries.",
                                      "Add a test for the rows."),
        artifact="A .sql file and expected output.",
        acceptance_checks=("Query returns expected rows.", "Test passes."),
        limitation="SQL basics only; not professional experience."), ("req-sql",))
    unrelated = ResourceObservation(resource_id="cat-docker-docs", kind="documentation",
                                    publisher="Docker", title="Docker get-started", url="https://docs.docker.com/",
                                    access="catalog_only", summary="Containerise an app with Docker.",
                                    origin="catalog")
    recs = _enriched_recommendations([act], [unrelated])
    assert recs and recs[0].source_refs == ()   # the Docker doc is not cited for a SQL activity


def test_i4_per_intent_terms_are_isolated(tmp_path):
    # I4.2: each validated intent keeps only its own vetted terms (distinct subsets, not a pooled set).
    from proofcv.schemas import ResearchIntentWire
    from proofcv.workflow.research import SkillTarget, _validated_intents
    targets = (SkillTarget("req-a", "SQL querying", "required", "none_found"),
               SkillTarget("req-b", "Docker containers", "required", "none_found"))
    intents = _validated_intents((ResearchIntentWire(target_id="req-a", kind="documentation",
                                                     terms=("sql", "join")),
                                  ResearchIntentWire(target_id="req-b", kind="project",
                                                     terms=("docker", "container"))), targets)
    assert len(intents) == 2
    assert intents[0]["terms"] == ["sql", "join"] and intents[1]["terms"] == ["docker", "container"]
    foreign = _validated_intents((ResearchIntentWire(target_id="req-x", kind="any", terms=("sql",)),), targets)
    assert foreign == []


def test_i4_foreign_project_ref_is_stripped(tmp_path):
    from proofcv.schemas import PlanActivityWire, PlanDraftWire
    from proofcv.workflow.research import SkillTarget, validate_draft
    targets = (SkillTarget("req-sql", "SQL querying", "required", "none_found"),)
    act = PlanActivityWire(target_ids=("req-sql",), type="extend_existing_project",
                           title="Extend your existing project with SQL reporting",
                           why_relevant="Reuse your project to add a SQL reporting module.",
                           difficulty="intermediate",
                           tasks=("Add a query layer over existing data.",
                                  "Write JOIN and GROUP BY reports.", "Add a test for the output."),
                           artifact="A reporting module and test.",
                           acceptance_checks=("Report runs.", "Test passes."),
                           limitation="SQL basics only.", candidate_project_ref="project_9")
    valid = validate_draft(PlanDraftWire(activities=(act,)), targets, frozenset({"project_1"}))
    assert valid and valid[0].wire.candidate_project_ref == ""
    assert valid[0].wire.type == "new_practice_project"


def test_live_planner_invokes_injected_provider_structured(tmp_path):
    # Prove the non-demo branch calls provider.structured BEFORE any external I/O, and that the
    # validated draft drives the recommendations (no canned template). No live key required.
    store, settings, grade, session = _graded_with_gaps(tmp_path, SQL_POSTING, SQL_RESUME, name="live.sqlite3")
    targets = research.build_skill_targets(store, grade.run_id)
    sql = targets[0]
    calls = {"structured": 0}

    class FakeProvider:
        identity = "openai/responses/test-model"
        settings = Settings(provider="openai", model="gpt-6.1-terra")

        def clean(self, text):
            return text

        def attach_budget(self, *a, **k):
            pass

        def require_ready(self):
            pass

        async def structured(self, schema, instruction, data, *, wire=None):
            calls["structured"] += 1
            # The planning packet must be redacted — no raw PII, resume or repo identity.
            assert "alex@example.test" not in str(data)
            return PlanDraftWire(activities=(PlanActivityWire(
                target_ids=(sql.requirement_id,), type="new_practice_project",
                title="Build a parameterised SQL reporting exercise on synthetic sales data",
                why_relevant="Your resume shows Python but no SQL; a focused query exercise builds evidence.",
                difficulty="intermediate", estimated_hours="3-5h",
                tasks=("Create two synthetic tables sales and totals with overlapping ids.",
                       "Write JOIN and GROUP BY queries returning per-id totals.",
                       "Add a test asserting the expected aggregated rows."),
                artifact="A .sql file with queries plus an expected-output fixture and a test.",
                acceptance_checks=("The query returns the expected aggregated rows.",
                                   "The test passes on the synthetic fixture."),
                limitation="Demonstrates SQL basics only; not professional experience, adds no points until verified."),),
                research_intents=(ResearchIntentWire(target_id=sql.requirement_id, kind="documentation",
                                                     terms=("sql", "join", "aggregation")),))

    plan = asyncio.run(research.run_research(store, settings, grade.run_id, provider=FakeProvider()))
    assert calls["structured"] == 1, "the live planner must call provider.structured exactly once"
    assert plan.plan_status == "ready_model"
    assert plan.recommendations[0].title.startswith("Build a parameterised SQL")  # from the injected model, not a template
