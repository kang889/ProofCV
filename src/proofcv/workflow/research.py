"""D3/D4 bounded public-resource skill-gap research.

Completely separate from grading and candidate evidence: triggered only by an explicit "Find
projects and resources" action, never from upload/tab/refresh. Public search requests use only a
vetted list of generic skill nouns — never resume, job text, repository identity or any PII. A
ResearchPlan is future work, never candidate evidence, and never changes the resume score.
"""
import re
from dataclasses import dataclass
from time import monotonic

import httpx

from proofcv.schemas import (
    GapState, Recommendation, ResearchPlan, ResourceObservation, SourceType, digest,
)
from proofcv.workflow.improve import grade_complete, rubric_fingerprint
from proofcv.workflow.scoring import rubric_rows
from proofcv.workflow.state import WorkflowError

# Caps (D3 §5): bounded research allowance within the shared root budget.
MAX_TARGETS = 3
MAX_TERMS = 5
GENERIC_STOP = {"the", "and", "with", "for", "experience", "years", "team", "work", "strong"}
TERM = re.compile(r"[A-Za-z][A-Za-z0-9+#.-]{0,30}")


# --------------------------------------------------------------- privacy: term sanitisation

def sanitize_terms(raw_terms) -> tuple[str, ...]:
    # Input: candidate-derived generic nouns | Action: keep only safe short domain/technology tokens,
    # reject URLs, emails, @, paths, quotes and anything resembling PII | Output: ≤5 vetted terms.
    out = []
    for term in raw_terms:
        term = (term or "").strip().casefold()
        if (not term or len(term) > 80 or " " in term or "@" in term or "/" in term
                or any(c in term for c in "\"'<>\\:") or "http" in term):
            continue
        if not TERM.fullmatch(term) or term in GENERIC_STOP:
            continue
        if term not in out:
            out.append(term)
        if len(out) >= MAX_TERMS:
            break
    return tuple(out)


# --------------------------------------------------------------- local target determination

@dataclass(frozen=True)
class SkillTarget:
    requirement_id: str
    label: str
    priority: str          # "required" | "preferred"
    status: str            # the gap/assessment status


def build_skill_targets(store, original_grade_id: str) -> tuple[SkillTarget, ...]:
    # Input: original grade id | Action: locally determine eligible skill gaps (missing/partial/
    # unclear qualifications with a completed candidate investigation and no supported edit yet),
    # required-before-preferred, in posting order | Output: ≤3 targets. No hard eligibility/preference.
    saved = store.load_run(original_grade_id)
    if saved is None or not grade_complete(saved[0]):
        return ()
    grade = saved[0]
    session = store.improvement_for(original_grade_id)
    result = rubric_rows(grade.requirements, grade.matches, set(grade.pending_requirements),
                         score_policy=grade.score_policy)
    gap_state = {g.requirement_id: g for g in (session.gaps if session else ())}
    supported = {c.requirement_ids[0] for c in (session.changes if session else ())
                 if c.requirement_ids and c.choice.value in {"selected", "edited"}}
    targets = []
    for row in result.rows:
        if not row.scored or row.pending or _is_direct(grade, row.requirement_id):
            continue
        rid = row.requirement_id
        if rid in supported:
            continue  # a verified edit exists; don't prescribe duplicate learning
        gap = gap_state.get(rid)
        # Only after a completed candidate investigation (not BLOCKED/UNCHECKED/ASK/SKIPPED).
        if gap is not None and gap.state in {GapState.NONE_FOUND, GapState.RELATED}:
            priority = _priority(grade, rid)
            targets.append(SkillTarget(rid, row.label, priority, gap.state.value))
    required = [t for t in targets if t.priority == "required"]
    preferred = [t for t in targets if t.priority != "required"]
    return tuple((required + preferred)[:MAX_TARGETS])


def _is_direct(grade, requirement_id):
    match = next((m for m in grade.matches if m.requirement_id == requirement_id), None)
    return match is not None and match.status.value == "direct"


def _priority(grade, requirement_id):
    row = next((r for r in grade.requirements if r.requirement_id == requirement_id), None)
    return row.category.value if row else "preferred"


def terms_for_targets(targets) -> tuple[str, ...]:
    # Derive a vetted generic term list from target labels (technology/domain nouns only).
    words = []
    for target in targets:
        for token in re.findall(r"[A-Za-z][A-Za-z0-9+#.-]*", target.label):
            words.append(token)
    return sanitize_terms(words)


# --------------------------------------------------------------- real public GitHub search

def github_repo_search(terms, kind, *, transport=None, deadline_seconds: float = 10) -> list[dict]:
    # Input: vetted generic terms + kind | Action: GET api.github.com/search/repositories with fixed
    # filters, bounded, no token/redirects | Output: up to 5 lightweight filtered result records.
    from proofcv.ingest.github import get_json, IngestError
    query = " ".join(terms[:5])
    if kind == "example":
        query += " example"
    deadline = monotonic() + deadline_seconds
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    try:
        with httpx.Client(base_url="https://api.github.com", headers=headers,
                          follow_redirects=False, transport=transport) as client:
            payload = get_json(client, "/search/repositories", deadline,
                               q=query, per_page=5, page=1)
    except (httpx.HTTPError, IngestError, KeyError, TypeError, ValueError, TimeoutError):
        return [{"error": "search_unavailable"}]
    items = payload.get("items") if isinstance(payload, dict) else None
    if not isinstance(items, list):
        return [{"error": "invalid_search_response"}]
    results = []
    for item in items[:5]:
        if not isinstance(item, dict):
            continue
        # Filter unsuitable repos; star count is NOT treated as mastery.
        if item.get("private") or item.get("archived") or item.get("disabled") or item.get("fork"):
            continue
        full = item.get("full_name")
        if not isinstance(full, str) or not re.fullmatch(r"[\w.-]+/[\w.-]+", full):
            continue
        license_info = item.get("license") or {}
        results.append({
            "resource_id": f"gh:{full}",
            "kind": kind,
            "full_name": full,
            "url": f"https://github.com/{full}",
            "description": (item.get("description") or "")[:240],
            "license": (license_info.get("spdx_id") if isinstance(license_info, dict) else "") or "",
        })
    if payload.get("incomplete_results"):
        results.append({"note": "incomplete_results"})
    return results or [{"error": "no_match"}]


# --------------------------------------------------------------- read a public resource

def read_resource(store, original_grade_id, resource_id, *, transport=None,
                  deadline_seconds: float = 10) -> dict:
    # Input: a resource_id originating from THIS research event (catalog id or gh:owner/repo) |
    # Action: read bounded public metadata/README (never an arbitrary URL/path) | Output: observation.
    from proofcv.workflow.research_catalog import catalog_entry
    entry = catalog_entry(resource_id)
    if entry is not None:
        return {"resource_id": resource_id, "kind": entry.kind, "publisher": entry.publisher,
                "title": entry.title, "url": entry.url, "access": "catalog_only",
                "summary": f"{entry.title} — {entry.publisher}. {entry.access_note}".strip(),
                "notes": entry.access_note}
    if resource_id.startswith("gh:"):
        full = resource_id[3:]
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", full):
            return {"error": "invalid_resource_id"}
        return _read_github_readme(full, transport=transport, deadline_seconds=deadline_seconds)
    return {"error": "unknown_resource_id"}


def _read_github_readme(full, *, transport=None, deadline_seconds=10) -> dict:
    import base64
    from proofcv.ingest.github import get_json, IngestError
    deadline = monotonic() + deadline_seconds
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    try:
        with httpx.Client(base_url="https://api.github.com", headers=headers,
                          follow_redirects=False, transport=transport) as client:
            meta = get_json(client, f"/repos/{full}", deadline)
            if meta.get("private"):
                return {"error": "not_public"}
            readme = get_json(client, f"/repos/{full}/readme", deadline)
    except (httpx.HTTPError, IngestError, KeyError, TypeError, ValueError, TimeoutError):
        return {"resource_id": f"gh:{full}", "access": "unavailable", "error": "read_unavailable"}
    content = ""
    if readme.get("encoding") == "base64":
        try:
            content = base64.b64decode(readme.get("content", "")).decode("utf-8", errors="replace")[:1500]
        except ValueError:
            content = ""
    commit = readme.get("sha", "")
    return {"resource_id": f"gh:{full}", "kind": "example", "publisher": full.split("/")[0],
            "title": full, "url": f"https://github.com/{full}", "version": commit,
            "access": "read", "content_hash": digest(content) if content else "",
            "summary": content[:400], "license": (meta.get("license") or {}).get("spdx_id", "") or ""}


# --------------------------------------------------------------- bounded research orchestration

async def run_research(store, settings, original_grade_id: str, *, transport=None) -> ResearchPlan:
    # Input: explicit research consent on a completed grade | Action: locally plan safe targets, run a
    # bounded scoped-MCP research loop (demo scripts it; live model directs it), validate observed
    # results, build ≤3 ranked recommendations | Output: a persisted ResearchPlan. Never touches score.
    saved = store.load_run(original_grade_id)
    if saved is None or not grade_complete(saved[0]):
        raise WorkflowError("Finish the assessment before researching skill gaps.")
    grade = saved[0]
    session = store.improvement_for(original_grade_id)
    targets = build_skill_targets(store, original_grade_id)
    comparison_id = session.revised_grade_id if session else ""
    terms = terms_for_targets(targets)
    plan = ResearchPlan(
        original_grade_id=original_grade_id, comparison_grade_id=comparison_id,
        rubric_hash=rubric_fingerprint(grade), manifest_hash=session.manifest_hash if session else "",
        gap_fingerprint=digest("|".join(f"{t.requirement_id}:{t.status}" for t in targets)),
        model="synthetic-demo/v1" if settings.provider == "demo" else _model_identity(settings),
        terms=terms,
    )
    if not targets:
        plan = plan.model_copy(update={"status": "no_targets",
                                       "notes": "No confirmed skill gaps to research. "
                                                "Hard eligibility and preferences are excluded."})
        return store.save_research(plan)
    if not terms:
        plan = plan.model_copy(update={"status": "no_results",
                                       "notes": "The skills could not be safely generalised for public search."})
        return store.save_research(plan)
    # Persist terms first so the research MCP server can read the vetted allowlist.
    store.save_research(plan)
    observations, notes = await _research_loop(store, settings, original_grade_id, terms, transport)
    recommendations = _build_recommendations(targets, observations, session)
    status = "ready" if recommendations else ("no_results" if observations else "unavailable")
    plan = plan.model_copy(update={"observations": tuple(observations),
                                   "recommendations": tuple(recommendations),
                                   "status": status, "notes": notes})
    return store.save_research(plan)


def _model_identity(settings):
    from proofcv.workflow.provider import Provider
    return Provider(settings).identity


async def _research_loop(store, settings, original_grade_id, terms, transport):
    # Connect the research-scoped MCP for the duration of this authorised run only. The demo path
    # scripts deterministic tool choices; a live model would choose term IDs and kinds instead.
    from proofcv.evidence import mcp_client
    observations: list[ResourceObservation] = []
    term_ids = list(range(len(terms)))
    try:
        async with mcp_client.connect(store, original_grade_id, research=True) as (session, schemas):
            names = {s["function"]["name"] for s in schemas}
            if "search_learning_resources" not in names:
                return [], "The research tools were unavailable."
            # 1) retrieve reviewed catalog resources, 2) read the most relevant one (demo-deterministic).
            catalog = await mcp_client.call(session, "search_learning_resources",
                                            {"term_ids": term_ids, "kind": "any"})
            for row in catalog[:3]:
                rid = row.get("resource_id")
                if not rid:
                    continue
                read = await mcp_client.call_page(session, "read_public_resource", {"resource_id": rid})
                observations.append(_observation_from(row, read))
            # Also try a public repository example (bounded, filtered). Demo/offline returns no_match.
            repos = await mcp_client.call(session, "search_project_repositories",
                                          {"term_ids": term_ids, "kind": "example"})
            for row in repos[:1]:
                rid = row.get("resource_id")
                if rid and "error" not in row:
                    read = await mcp_client.call_page(session, "read_public_resource", {"resource_id": rid})
                    observations.append(_observation_from(row, read))
    except (OSError, TimeoutError, ExceptionGroup, ValueError):
        return observations, "Some research sources were unavailable."
    return observations, ""


def _observation_from(search_row, read_row) -> ResourceObservation:
    read_row = read_row if isinstance(read_row, dict) else {}
    access = read_row.get("access", "catalog_only")
    if "error" in read_row:
        access = "unavailable"
    return ResourceObservation(
        resource_id=str(search_row.get("resource_id", read_row.get("resource_id", "")))[:120],
        kind=_valid_kind(search_row.get("kind") or read_row.get("kind")),
        publisher=str(search_row.get("publisher", read_row.get("publisher", "")))[:180],
        title=str(search_row.get("title", read_row.get("title", search_row.get("full_name", ""))))[:240],
        url=str(search_row.get("url", read_row.get("url", "")))[:600],
        version=str(read_row.get("version", ""))[:120],
        content_hash=str(read_row.get("content_hash", "")),
        access=access if access in {"read", "metadata_only", "catalog_only", "unavailable"} else "catalog_only",
        summary=str(read_row.get("summary", search_row.get("description", "")))[:600],
        origin="github_search" if str(search_row.get("resource_id", "")).startswith("gh:") else "catalog",
        notes=str(search_row.get("access_note", ""))[:400],
    )


def _valid_kind(value):
    return value if value in {"example", "project", "simulation", "documentation"} else "documentation"


def _build_recommendations(targets, observations, session) -> list[Recommendation]:
    # D4: deterministic eligibility/relevance gates, then ≤3 ranked actionable cards. At least one
    # read/catalog observation must back a plan; metadata-only is a limited link, not proof of content.
    usable = [o for o in observations if o.access in {"read", "catalog_only"} and o.url]
    if not usable:
        return []
    out = []
    primary = targets[0]
    refs = [o.resource_id for o in usable[:2]]
    # Prefer extending an existing imported repo when the candidate has one.
    has_repo = _candidate_has_repo(session)
    rec_type = "extend_existing_project" if has_repo else "new_practice_project"
    verb = "Extend your existing project to" if has_repo else "Build a small practice project to"
    out.append(Recommendation(
        target_requirement_ids=(primary.requirement_id,),
        missing_components=(primary.label,),
        type=rec_type,
        title=f"{verb} demonstrate {primary.label}",
        why_relevant=f"“{primary.label}” was not evidenced in your resume for this job. The linked resource "
                     "shows a concrete, achievable way to build demonstrable experience.",
        difficulty="intermediate",
        estimated_hours="4-8h",
        time_label="estimate",
        prerequisites=(),
        tasks=(f"Study the linked resource for {primary.label}.",
               "Implement a small, synthetic-data example that exercises the skill.",
               "Write at least one test for a normal and one for an edge case.",
               "Document how to run and verify it."),
        artifact="A small repository or document with working code/output and a short README.",
        acceptance_checks=("The example runs and produces the expected output.",
                           "Tests cover a normal and an edge case."),
        source_refs=tuple(refs),
        limitation="A practice project does not establish professional experience and adds no resume points "
                   "until you add verifiable evidence through the normal assessment.",
        candidate_project_ref="",
    ))
    # Up to two alternatives from remaining targets / simulations.
    sims = [o for o in usable if o.kind == "simulation"]
    for extra in targets[1:3]:
        ref = next((o.resource_id for o in usable
                    if extra.label.split()[0].casefold() in (o.summary + o.title).casefold()), refs[0])
        out.append(Recommendation(
            target_requirement_ids=(extra.requirement_id,),
            missing_components=(extra.label,),
            type="study_resource",
            title=f"Study resource for {extra.label}",
            why_relevant=f"“{extra.label}” is also not fully evidenced. Start with the linked official resource.",
            difficulty="beginner",
            estimated_hours="2-4h",
            time_label="estimate",
            tasks=(f"Read the linked resource for {extra.label}.",
                   "Write a short note explaining the concept in your own words."),
            artifact="A short written explanation or small exercise.",
            acceptance_checks=("You can explain the concept without the source.",),
            source_refs=(ref,),
            limitation="Reading alone does not establish experience; add verifiable work to change your score.",
        ))
    if sims:
        sim = sims[0]
        out.append(Recommendation(
            target_requirement_ids=(primary.requirement_id,),
            missing_components=(primary.label,),
            type="existing_external_activity",
            title=f"Complete the {sim.title}",
            why_relevant="A role-specific simulation gives structured practice for this area.",
            difficulty="beginner",
            estimated_hours=_sim_duration(sim),
            time_label="published" if _sim_duration(sim) else "unknown",
            tasks=("Follow the provider's own instructions to complete the simulation.",),
            artifact="The provider's completion output.",
            acceptance_checks=("You finish the simulation's own tasks.",),
            source_refs=(sim.resource_id,),
            limitation="A simulation is practice, not employment, and does not establish professional experience.",
        ))
    return out[:3]


def _sim_duration(observation) -> str:
    from proofcv.workflow.research_catalog import catalog_entry
    entry = catalog_entry(observation.resource_id)
    return entry.duration if entry else ""


def _candidate_has_repo(session) -> bool:
    if session is None:
        return False
    return any(c.requirement_ids for c in session.changes) or bool(session.manifest_hash)


def run_research_sync(store, settings, original_grade_id, *, transport=None):
    import asyncio
    return asyncio.run(run_research(store, settings, original_grade_id, transport=transport))


def is_stale(store, plan: ResearchPlan) -> bool:
    # D4: research becomes stale when the grade, comparison, rubric, manifest or gap state changes.
    saved = store.load_run(plan.original_grade_id)
    if saved is None:
        return True
    session = store.improvement_for(plan.original_grade_id)
    current = build_skill_targets(store, plan.original_grade_id)
    fingerprint = digest("|".join(f"{t.requirement_id}:{t.status}" for t in current))
    manifest = session.manifest_hash if session else ""
    comparison = session.revised_grade_id if session else ""
    return (fingerprint != plan.gap_fingerprint or manifest != plan.manifest_hash
            or comparison != plan.comparison_grade_id
            or rubric_fingerprint(saved[0]) != plan.rubric_hash)

