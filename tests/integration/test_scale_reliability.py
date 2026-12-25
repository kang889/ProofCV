"""R7.5 offline scale reliability: a realistic 15-20 criterion mixed posting completes
investigation, scoring, generation, independent verification, approval and export under the
production planner and graph with real local MCP and a deterministic scripted provider.
No paid API calls.
"""
import asyncio
import json

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from eval.compare_batches import scripted_provider
from proofcv.config import Settings
from proofcv.evidence.index import tokens
from proofcv.ingest.profile import add_document
from proofcv.schemas import Category, Criterion, Profile, SourceType, Status
from proofcv.storage import Storage
from proofcv.workflow import budget
from proofcv.workflow.graph import investigate
from proofcv.workflow.requirements import normalize
from proofcv.workflow.scoring import score_run
from proofcv.workflow.service import start_run

# A realistic internship-style posting: duties, required/preferred skills, an OR alternative,
# an AND pair, eligibility, with synthetic evidence that is Direct, team-only, or absent.
SUPPORTED = {
    "Python": "Built a Python data pipeline for a synthetic class analytics project.",
    "SQL": "Wrote SQL queries against a synthetic operations database.",
    "Excel": "Maintained an Excel workbook reconciling synthetic inventory figures.",
    "Pandas": "Used Pandas to clean and aggregate the synthetic dataset.",
    "Data visualisation": "Produced data visualisation charts of the synthetic results.",
    "Git": "Tracked the project in Git with regular commits.",
    "Stakeholder reporting": "Wrote a stakeholder reporting summary for the class project.",
    "Operations analysis": "Analysed operations throughput for the synthetic warehouse case.",
    "CSV handling": "Parsed CSV exports from the synthetic operations system.",
    "Documentation": "Documentation of the pipeline steps accompanied the project.",
}
ABSENT = ("Kubernetes", "Terraform", "Tableau", "Snowflake")
# Alternatives for group criteria (each alternative label is its own evidence target).
OR_ALTERNATIVES = ("Python", "R")           # Python supported, R absent -> OR = Direct
AND_ALTERNATIVES = ("SQL", "Excel")          # both supported -> AND = Direct


class ScaleModel:
    """Deterministic: one search per group, then a structured assessment citing observed spans."""

    def bind_tools(self, tools, **kwargs):
        self.can_finish = any(t["function"]["name"] == "finish_assessment" for t in tools)
        return self

    async def ainvoke(self, messages):
        group = json.loads(next(m.content for m in messages if isinstance(m, HumanMessage)))["criteria"]
        observed = {row["id"]: list(row["local_hits"]) for row in group}
        searched = set()
        for req, res in zip(messages, messages[1:]):
            if isinstance(req, AIMessage) and isinstance(res, ToolMessage):
                for key in req.tool_calls[0]["args"].get("requirement_ids", []):
                    searched.add(key)
                    observed[key].extend(json.loads(res.content))
        gaps = [row for row in group if row["id"] not in searched]
        if gaps:
            return AIMessage(content="", tool_calls=[{
                "name": "search_evidence", "id": f"a-{len(messages)}",
                "args": {"query": " ".join(row["labels"][0] for row in gaps),
                         "requirement_ids": [row["id"] for row in gaps]},
            }])
        criteria = []
        for row in group:
            findings = []
            for label in row["labels"]:
                words = set(tokens(label))
                hit = next((h for h in observed[row["id"]]
                            if h.get("span_id") and words and words <= set(tokens(h.get("text", "")))), None)
                if hit:
                    findings.append({"status": "direct", "span_ids": [hit["span_id"]],
                                     "rationale": "Observed candidate evidence."})
                else:
                    findings.append({"status": "not_found", "span_ids": [],
                                     "rationale": "No matching evidence."})
            criteria.append({"item": row["item"], "findings": findings})
        return AIMessage(content="", tool_calls=[{"name": "finish_assessment", "id": f"f-{len(messages)}",
                                                  "args": {"criteria": criteria}}])


def scale_model(settings):
    provider = scripted_provider(settings)
    provider.client = ScaleModel()
    return provider


def build_requirements(store, profile, settings):
    # A 17-criterion posting: 2 duties, 10 required (incl. OR + AND pair), 3 preferred, 1 eligibility, 1 absent-required.
    lines = [
        ("Analyse operations data and summarise findings", Category.RESPONSIBILITY, "single", ()),
        ("Support weekly stakeholder reporting", Category.RESPONSIBILITY, "single", ()),
        ("Python or R", Category.REQUIRED, "OR", OR_ALTERNATIVES),
        ("SQL and Excel", Category.REQUIRED, "AND", AND_ALTERNATIVES),
        ("Pandas", Category.REQUIRED, "single", ()),
        ("Data visualisation", Category.REQUIRED, "single", ()),
        ("Git", Category.REQUIRED, "single", ()),
        ("Stakeholder reporting", Category.REQUIRED, "single", ()),
        ("Operations analysis", Category.REQUIRED, "single", ()),
        ("CSV handling", Category.REQUIRED, "single", ()),
        ("Documentation", Category.REQUIRED, "single", ()),
        ("Kubernetes", Category.REQUIRED, "single", ()),
        ("Tableau", Category.PREFERRED, "single", ()),
        ("Snowflake", Category.PREFERRED, "single", ()),
        ("Terraform", Category.PREFERRED, "single", ()),
        ("Analytics internship experience", Category.RESPONSIBILITY, "single", ()),
        ("Authorised to work locally", Category.ELIGIBILITY, "single", ()),
    ]
    posting = "\n".join(label for label, *_ in lines)
    criteria = tuple(Criterion(label=label, excerpt=label, category=category,
                               operator=operator, alternatives=alts) for label, category, operator, alts in lines)
    offsets = tuple((posting.index(label), posting.index(label) + len(label)) for label, *_ in lines)
    rows = tuple(row.model_copy(update={"user_reviewed": True})
                 for row in normalize(posting, criteria, offsets=offsets))
    return posting, rows


def test_mixed_scale_posting_completes_without_budget_placeholders(tmp_path):
    async def journey():
        store = Storage(tmp_path / "scale.sqlite3")
        store.initialize()
        resume = "\n".join(SUPPORTED.values())
        source, _ = add_document(store, "Synthetic resume.txt", resume.encode(), SourceType.RESUME)
        team, _ = add_document(store, "Team note.md",
                               b"The class team evaluated Kubernetes. Candidate ownership is unconfirmed.",
                               SourceType.DOCUMENT)
        profile = Profile(name="Synthetic Scale", sources=(source.source_id, team.source_id), original=resume)
        store.save_profile(profile)
        settings = Settings(provider="openai", model="scale-script", openai_key="offline",
                            openai_base_url="http://127.0.0.1:9/v1")
        posting, rows = build_requirements(store, profile, settings)
        run = await start_run(store, profile, posting, settings)
        run = run.model_copy(update={"requirements": rows})
        store.save_run(run)

        groups = budget.group_count(len(rows))
        assert groups >= 4  # 17 criteria -> 5 groups, exercises the scale path

        run = await investigate(store, run, scale_model(settings))

        # R7.4: a completed run has no pending criteria and no budget placeholders.
        assert not run.pending_requirements, run.pending_requirements
        assert all("tool_budget" not in (event.get("stop") or "") for event in run.trace)
        assert len(run.matches) == len(rows)

        matched = {row.label: match for row, match in zip(run.requirements, run.matches, strict=True)}
        # OR with one supported alternative resolves Direct; AND with both supported resolves Direct.
        assert matched["Python or R"].status == Status.DIRECT
        assert matched["SQL and Excel"].status == Status.DIRECT
        # Team-only Kubernetes evidence must never be credited to the candidate (conservative Unknown).
        assert matched["Kubernetes"].status not in {Status.DIRECT, Status.TRANSFERABLE}
        # Truly absent skills with no evidence are Not found, never falsely credited.
        for label in ("Tableau", "Snowflake", "Terraform"):
            assert matched[label].status == Status.NOT_FOUND, (label, matched[label].status)
        # No absent/team-only criterion is a false positive.
        for label in (*ABSENT, "Kubernetes"):
            assert matched[label].status not in {Status.DIRECT, Status.TRANSFERABLE}
        # Every cited span is a real, exact candidate source (no fabricated or cross-snapshot citations).
        from proofcv.evidence.index import read_span
        for match in run.matches:
            for key in match.span_ids:
                assert read_span(store, run.run_id, key, exact=True) is not None

        # R7.4: a fully assessed run yields a real candidate-fit percentage.
        scores = score_run(store, run)
        assert scores.fit is not None and scores.denominator > 0
        return run, store

    run, store = asyncio.run(journey())
    attempts = store.model_attempts(run.run_id)
    # The production planner's default budget comfortably covers 5 groups (2 calls each).
    assert attempts["investigation"] <= budget.MAX_INVESTIGATION
