"""D3/D4 model-first skill-gap improvement planner with bounded public-resource enrichment.

Triggered only by an explicit "Get my improvement plan" action — never from upload/tab/refresh. The
configured model plans 1-3 tailored activities FIRST, from a redacted PlanningContext (gaps + the
candidate's own verified skills/project summaries), and the validated draft is persisted BEFORE any
external I/O. Optional bounded scoped-MCP research then enriches the draft with real observed
references; if lookup fails or finds nothing, the validated AI plan is kept and labelled
"references not verified". The model never supplies URLs — the server maps validated observation IDs
to canonical links. Public search requests carry only generic skill terms, never resume, job text,
repository identity or any PII. A ResearchPlan is future work: never candidate evidence, never scored.
"""
import re
from dataclasses import dataclass, field
from time import monotonic

import httpx

from proofcv.schemas import (
    GapState, PlanDraftWire, Recommendation, ResearchPlan, ResourceObservation, SourceType, digest,
)
from proofcv.workflow.improve import grade_complete, rubric_fingerprint
from proofcv.workflow.scoring import rubric_rows
from proofcv.workflow.service import provider_for
from proofcv.workflow.state import WorkflowError

# Caps (D3 §5): bounded research allowance within the shared root budget.
MAX_TARGETS = 3
MAX_TERMS = 5
MAX_INTENTS = 2
GENERIC_STOP = {"the", "and", "with", "for", "experience", "years", "team", "work", "strong",
                "basic", "knowledge", "of", "a", "an", "to", "in", "on", "skills", "ability"}
TERM = re.compile(r"[A-Za-z][A-Za-z0-9+#.-]{0,30}")

PLAN_INSTRUCTION = (
    "You are a candidate-side learning planner. Work from the missing qualification component(s) and "
    "the candidate's existing verified skills and project summaries. Design the smallest realistic "
    "activity that produces inspectable evidence — never a restatement of the requirement. Prefer "
    "extending an existing project when one is genuinely applicable (use its opaque ref); otherwise a "
    "standalone mini-project, a practical non-coding exercise, a study resource, or a role simulation. "
    "If there is no repository, design a feasible standalone activity. Give 3-5 concrete ordered tasks "
    "with real inputs and outputs, one tangible artifact and at least two measurable completion checks. "
    "Explain limits honestly: a practice activity never replaces employment, regulated credentials or "
    "employer judgment, and adds no resume points until verified. Do NOT invent URLs, named courses, "
    "durations or citations — leave research to the optional enrichment step. Optionally add up to two "
    "research intents with generic domain nouns (no identities, URLs or job phrases) to look up real "
    "references. Return 1-3 distinct tailored activities, best first."
)


# --------------------------------------------------------------- privacy: term sanitisation

def sanitize_terms(raw_terms) -> tuple[str, ...]:
    # Input: model-selected generic nouns/short phrases | Action: keep only safe short domain tokens,
    # split multiword phrases and validate each token, drop URLs/emails/@/paths/quotes/stopwords/PII |
    # Output: <=5 vetted terms. A short phrase is validated token-by-token, not as free search syntax.
    out = []
    for raw in raw_terms:
        raw = (raw or "").strip().casefold()
        if not raw or len(raw) > 80 or "@" in raw or "/" in raw or "http" in raw:
            continue
        if any(c in raw for c in "\"'<>\\:"):
            continue
        # A multiword phrase: validate each constituent token, keep the phrase only if all are clean.
        tokens = raw.split()
        if not tokens or len(tokens) > 4:
            continue
        if any(not TERM.fullmatch(tok) or tok in GENERIC_STOP for tok in tokens):
            # Drop stopwords but keep a meaningful remainder for single-concept phrases.
            tokens = [tok for tok in tokens if TERM.fullmatch(tok) and tok not in GENERIC_STOP]
            if not tokens:
                continue
        phrase = " ".join(tokens)
        if phrase and phrase not in out:
            out.append(phrase)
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
    # Input: original grade id | Action: I1 — derive eligible practice targets from the COMPLETED
    # resume grade alone. A scored, non-pending, not-directly-met qualification with no verified/
    # pending edit is eligible. Evidence context (missing session, no repo, UNCHECKED, BLOCKED, a
    # failed/incomplete check or a legacy unchecked negative) NEVER vetoes a document target — it is
    # only recorded as status. Required before preferred, posting order | Output: <=3 targets.
    saved = store.load_run(original_grade_id)
    if saved is None or not grade_complete(saved[0]):
        return ()
    grade = saved[0]
    session = store.improvement_for(original_grade_id)
    result = rubric_rows(grade.requirements, grade.matches, set(grade.pending_requirements),
                         score_policy=grade.score_policy)
    gap_state = {g.requirement_id: g for g in (session.gaps if session else ())}
    # I2: a change covers ALL its requirement IDs (including a pending-review proposal); only an
    # explicitly declined change does not. Declining wording alone never creates a skill-gap target.
    supported = {rid for c in (session.changes if session else ())
                 if c.choice.value != "declined" for rid in c.requirement_ids}
    targets = []
    for row in result.rows:
        # row.scored already excludes behavioral, preference and eligibility (hard credential) rows.
        if not row.scored or row.pending or _is_direct(grade, row.requirement_id):
            continue
        rid = row.requirement_id
        if rid in supported:
            continue  # a verified/pending edit covers this component; no duplicate practice
        gap = gap_state.get(rid)
        # I1/I2: the document coverage (uncovered scored qualification) decides eligibility. The
        # evidence outcome only adds CONTEXT — it must never veto. Exclude only states the candidate
        # has already handled or that have active recovery/clarification of their own card:
        #   - CONFIRMED  : a declaration exists; propose_change handles it, not practice.
        #   - ASK        : an open clarification question owns this card (practice stays secondary).
        #   - SKIPPED    : the candidate explicitly skipped this component.
        #   - SUPPORTED  : attributable evidence found; an edit (not practice) follows.
        # Everything else — None (no session/no repo/no check), UNCHECKED, BLOCKED (failed/incomplete),
        # NONE_FOUND, RELATED — leaves the document target ELIGIBLE for a resume-based plan.
        if gap is not None and gap.state in {GapState.CONFIRMED, GapState.ASK, GapState.SKIPPED,
                                             GapState.SUPPORTED}:
            continue
        priority = _priority(grade, rid)
        status = gap.state.value if gap is not None else "unchecked"
        targets.append(SkillTarget(rid, row.label, priority, status))
    required = [t for t in targets if t.priority == "required"]
    preferred = [t for t in targets if t.priority != "required"]
    return tuple((required + preferred)[:MAX_TARGETS])


def _is_direct(grade, requirement_id):
    match = next((m for m in grade.matches if m.requirement_id == requirement_id), None)
    return match is not None and match.status.value == "direct"


def _priority(grade, requirement_id):
    row = next((r for r in grade.requirements if r.requirement_id == requirement_id), None)
    return row.category.value if row else "preferred"


# --------------------------------------------------------------- redacted planning context

@dataclass
class ProjectSummary:
    ref: str            # opaque local id, e.g. project_1
    label: str          # candidate-visible display name (hydrated locally, never sent to public search)
    summary: str        # short paraphrase of indexed content


@dataclass
class PlanningContext:
    targets: list[dict] = field(default_factory=list)   # {id, component, status}
    verified_skills: list[str] = field(default_factory=list)
    projects: list[ProjectSummary] = field(default_factory=list)
    stack: list[str] = field(default_factory=list)

    def packet(self) -> dict:
        # The redacted packet sent to the planning model: no PII, no raw repo/job, no identities.
        return {
            "targets": self.targets,
            "verified_skills": self.verified_skills[:12],
            "projects": [{"ref": p.ref, "summary": p.summary[:280]} for p in self.projects[:3]],
            "stack": self.stack[:12],
        }


def build_planning_context(store, original_grade_id, targets, provider) -> PlanningContext:
    # Input: grade + targets | Action: assemble a redacted context — met qualification labels as
    # verified skills, pseudonymised imported-repo summaries, general stack | Output: PlanningContext.
    grade = store.load_run(original_grade_id)[0]
    session = store.improvement_for(original_grade_id)
    result = rubric_rows(grade.requirements, grade.matches, set(grade.pending_requirements),
                         score_policy=grade.score_policy)
    verified = [provider.clean(r.label) for r in result.rows
                if r.scored and not r.pending and _is_direct(grade, r.requirement_id)]
    projects = []
    if session is not None:
        from proofcv.workflow import improve
        for i, src in enumerate(improve.imported_sources(store, session), start=1):
            if src.kind == "repo":
                projects.append(ProjectSummary(ref=f"project_{i}", label=src.title,
                                               summary=provider.clean(src.preview or src.title)))
    ctx = PlanningContext(
        targets=[{"id": t.requirement_id, "component": provider.clean(t.label), "status": t.status}
                 for t in targets],
        verified_skills=list(dict.fromkeys(verified)),
        projects=projects,
        stack=list(dict.fromkeys(verified))[:8],
    )
    return ctx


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


# --------------------------------------------------------------- model-first planning

def _is_generic_restatement(activity, target_labels) -> bool:
    # Reject a draft activity that merely restates the requirement or uses placeholder tasks.
    title = activity.title.casefold()
    if any(label.casefold().strip() == title for label in target_labels):
        return True
    placeholder = re.compile(r"build (an?|a small) example|write at least one test$|do (the|this) (task|activity)",
                             re.I)
    specific = [t for t in activity.tasks if len(t.split()) >= 4 and not placeholder.search(t)]
    return len(specific) < 2


def validate_draft(draft: PlanDraftWire, targets, valid_project_refs=frozenset()) -> "list[PlanActivityValidated]":
    # Input: model draft + local targets + authorised project refs | Action: reject foreign target
    # IDs and generic restatements; strip any unknown/foreign candidate_project_ref (never hydrate a
    # project the context didn't authorise) | Output: validated activities (may be empty).
    target_ids = {t.requirement_id for t in targets}
    labels = {t.requirement_id: t.label for t in targets}
    out = []
    for act in draft.activities:
        tids = tuple(t for t in act.target_ids if t in target_ids)
        if not tids:
            continue
        if _is_generic_restatement(act, [labels[t] for t in tids]):
            continue
        # I4.3: a project ref must be one the planning context actually authorised; otherwise drop it.
        if act.candidate_project_ref and act.candidate_project_ref not in valid_project_refs:
            act = act.model_copy(update={"candidate_project_ref": "",
                                         "type": "new_practice_project"
                                         if act.type == "extend_existing_project" else act.type})
        out.append(PlanActivityValidated(act, tids))
    return out


@dataclass
class PlanActivityValidated:
    wire: object            # PlanActivityWire
    target_ids: tuple


async def _draft_plan(store, settings, original_grade_id, targets, provider):
    # First substantive model call, BEFORE any external I/O. Demo/tests script a deterministic draft;
    # the live path calls provider.structured(PlanDraftWire, ...) over the redacted planning packet.
    if provider is None:
        raise PlanModelError("No qualified model provider is available.", code="configuration")
    ctx = build_planning_context(store, original_grade_id, targets, provider)
    # Demo/offline path: a scripted deterministic draft. Decide by the PROVIDER's own settings so an
    # injected non-demo provider (tests / live) always exercises the real structured planner.
    prov_settings = getattr(provider, "settings", settings)
    if prov_settings.provider == "demo" and getattr(provider, "client", None) is None:
        return _demo_draft(ctx, targets), ctx
    from proofcv.workflow.provider import ProviderError
    # I1: validate readiness explicitly before any dispatch so a missing/expired qualification is a
    # clean readiness error, not a generic failure. provider.structured also enforces this.
    try:
        provider.require_ready()
    except ProviderError as exc:
        raise PlanModelError(str(exc), code=exc.code) from exc
    provider.attach_budget(store, original_grade_id, "research")
    try:
        draft = await provider.structured(PlanDraftWire, PLAN_INSTRUCTION, ctx.packet(), wire=PlanDraftWire)
    except ProviderError as exc:
        raise PlanModelError(str(exc), code=exc.code) from exc
    except (ValueError, TypeError, KeyError) as exc:
        raise PlanModelError(str(exc), code="invalid_output") from exc
    return draft, ctx


class PlanModelError(WorkflowError):
    # I1.4: carry a typed code (configuration/unqualified/rate_limit/timeout/invalid_output/…) so the
    # UI can distinguish readiness (offer model settings) from a transient error (offer retry).
    def __init__(self, message, *, code="model_error"):
        super().__init__(message)
        self.code = code


def _demo_draft(ctx: PlanningContext, targets) -> PlanDraftWire:
    # Deterministic scripted planner for demo/tests: a concrete, non-generic activity per target with
    # real per-intent generic terms. Mirrors a model response shape; NEVER a hardcoded live claim.
    from proofcv.schemas import PlanActivityWire, ResearchIntentWire
    activities = []
    intents = []
    project_ref = ctx.projects[0].ref if ctx.projects else ""
    for i, target in enumerate(targets[:MAX_TARGETS]):
        component = target.label
        concept = _concept_terms(component)
        use_project = i == 0 and bool(project_ref)
        activities.append(PlanActivityWire(
            target_ids=(target.requirement_id,),
            type="extend_existing_project" if use_project else "new_practice_project",
            title=(f"Add a {concept[0]} module to your existing project" if use_project
                   else f"Build a small {concept[0]} project with synthetic data"),
            why_relevant=(f"“{component}” is not yet evidenced. "
                          + ("Extending your existing project reuses real work and avoids a large new build."
                             if use_project else
                             "A focused standalone build produces inspectable evidence quickly.")),
            difficulty="intermediate",
            estimated_hours="4-8h",
            prerequisites=(),
            tasks=(f"Generate synthetic records relevant to {concept[0]}.",
                   f"Implement the core {concept[0]} logic with clear inputs and outputs.",
                   "Add tests for a normal case and an intentionally broken case.",
                   "Produce an output report and document how to run and verify it."),
            artifact=f"A small {concept[0]} module with synthetic records, an output report and tests.",
            acceptance_checks=("The normal case produces the expected output.",
                               "Introduced errors are detected and reported."),
            limitation=f"This demonstrates {concept[0]} basics only; it does not establish professional "
                       "experience, regulated credentials or employer judgment, and adds no resume points "
                       "until you add verifiable evidence.",
            candidate_project_ref=project_ref if use_project else "",
        ))
        if len(intents) < MAX_INTENTS:
            intents.append(ResearchIntentWire(target_id=target.requirement_id,
                                              kind="any", terms=tuple(concept[:3])))
    return PlanDraftWire(activities=tuple(activities), research_intents=tuple(intents))


def _concept_terms(label: str) -> list[str]:
    # Extract meaningful generic concept nouns from a (possibly long) requirement label.
    tokens = [t for t in re.findall(r"[A-Za-z][A-Za-z0-9+#.-]*", label.casefold())
              if t not in GENERIC_STOP and len(t) > 2]
    return tokens or [label.casefold()[:20] or "skill"]


# --------------------------------------------------------------- bounded research orchestration

async def run_research(store, settings, original_grade_id: str, *, transport=None, provider=None,
                       qualification=None) -> ResearchPlan:
    # D3 model-first: plan (model) -> persist draft -> optional scoped MCP enrichment -> finalise.
    # A valid draft is ALWAYS kept, even with no repo, no search hits or a lookup failure. A model
    # failure yields an explicit model_error, never a fabricated plan. The score is never touched.
    saved = store.load_run(original_grade_id)
    if saved is None or not grade_complete(saved[0]):
        raise WorkflowError("Finish the assessment before building a skill plan.")
    grade = saved[0]
    session = store.improvement_for(original_grade_id)
    targets = build_skill_targets(store, original_grade_id)
    comparison_id = session.revised_grade_id if session else ""
    if provider is None:
        # I1: build the provider from the authorised original snapshot, carrying the live-model
        # qualification. No unqualified live fallback — require_ready gates it inside _draft_plan.
        from proofcv.workflow.grade import resume_snapshot
        from proofcv.schemas import SourceType as _ST
        from proofcv.workflow.grade import authorized_ids
        resume_id = next(iter(authorized_ids(store, original_grade_id, _ST.RESUME)), None)
        provider = provider_for(settings, resume_snapshot(store, resume_id), qualification) if resume_id else None
    plan = ResearchPlan(
        original_grade_id=original_grade_id, comparison_grade_id=comparison_id,
        rubric_hash=rubric_fingerprint(grade), manifest_hash=session.manifest_hash if session else "",
        gap_fingerprint=digest("|".join(f"{t.requirement_id}:{t.status}" for t in targets)),
        model="synthetic-demo/v1" if settings.provider == "demo" else (provider.identity if provider else "unknown"),
    )
    if not targets:
        return store.save_research(plan.model_copy(update={
            "status": "no_targets", "plan_status": "no_targets", "lookup_status": "not_run",
            "notes": "No confirmed skill gaps to plan. Hard eligibility and preferences are excluded."}))

    # 1) Model planning draft FIRST — before any external I/O.
    try:
        draft, ctx = await _draft_plan(store, settings, original_grade_id, targets, provider)
    except PlanModelError as exc:
        readiness = exc.code in {"configuration", "unqualified", "model_unavailable", "paid_budget"}
        message = ("Check model settings — the live model is not ready." if readiness
                   else f"The planning model did not return a usable plan ({exc.code}). Try again.")
        return store.save_research(plan.model_copy(update={
            "status": "unavailable", "plan_status": "model_error", "lookup_status": "not_run",
            "notes": f"[{exc.code}] {message}"}))
    valid = validate_draft(draft, targets, frozenset(p.ref for p in ctx.projects))
    if not valid:
        return store.save_research(plan.model_copy(update={
            "status": "unavailable", "plan_status": "model_error", "lookup_status": "not_run",
            "notes": "The model plan was generic or invalid. Try again."}))

    # 2) Persist the validated draft IMMEDIATELY, independent of any external resource.
    draft_recs = _rank([_recommendation_from(act, []) for act in valid], targets)
    intents = _validated_intents(draft.research_intents, targets)
    terms = tuple(dict.fromkeys(t for intent in intents for t in intent["terms"]))
    plan = plan.model_copy(update={"recommendations": tuple(draft_recs), "terms": terms,
                                   "plan_status": "ready_model", "lookup_status": "not_run",
                                   "status": "ready",
                                   "notes": "AI-generated plan — references not verified."})
    store.save_research(plan)

    # 3) Optional bounded enrichment via scoped MCP. Keep the draft if lookup fails/finds nothing.
    try:
        observations, lookup_status = await _enrich(store, original_grade_id, intents)
    except (OSError, TimeoutError, ExceptionGroup, ValueError):
        observations, lookup_status = [], "unavailable"
    recs = _rank(_enriched_recommendations(valid, observations), targets)
    note = ("AI-generated plan — references not verified." if not observations
            else "Plan enriched with observed public references.")
    return store.save_research(plan.model_copy(update={
        "observations": tuple(observations), "recommendations": tuple(recs),
        "lookup_status": lookup_status, "status": "ready", "notes": note}))


def _validated_intents(wire_intents, targets) -> list[dict]:
    # Per-intent sanitisation (D3.2 §2): each intent keeps only vetted generic terms for its target.
    target_ids = {t.requirement_id for t in targets}
    out = []
    for intent in wire_intents[:MAX_INTENTS]:
        if intent.target_id not in target_ids:
            continue
        terms = sanitize_terms(intent.terms)
        if not terms:
            continue
        out.append({"target_id": intent.target_id, "kind": intent.kind, "terms": list(terms)})
    return out


async def _enrich(store, original_grade_id, intents):
    # Model-selected discovery over the real --research stdio scope. I4: each intent searches with
    # ONLY its own vetted term indices (no accidental combined query), one search reserved per
    # distinct intent before any fallback, and errors-as-rows are distinguished from empty results.
    from proofcv.evidence import mcp_client
    if not intents:
        return [], "not_run"
    # Persist the union of vetted terms as the allowlist and map each term to its stable index.
    union = tuple(dict.fromkeys(t for intent in intents for t in intent["terms"]))
    plan = store.research_for(original_grade_id)
    if plan is not None:
        store.save_research(plan.model_copy(update={"terms": union}))
    index_of = {term: i for i, term in enumerate(union)}
    observations: list[ResourceObservation] = []
    saw_error = False
    saw_empty = False
    try:
        async with mcp_client.connect(store, original_grade_id, research=True) as (session, schemas):
            names = {s["function"]["name"] for s in schemas}
            if "search_learning_resources" not in names:
                return [], "unavailable"
            searches = 0
            reads = 0
            for intent in intents[:MAX_INTENTS]:
                if searches >= 2:
                    break
                ids = [index_of[t] for t in intent["terms"] if t in index_of]
                if not ids:
                    continue
                searches += 1
                rows = await mcp_client.call(session, "search_learning_resources",
                                             {"term_ids": ids, "kind": intent["kind"]})
                hits = [r for r in rows if r.get("resource_id") and "error" not in r]
                if any("error" in r for r in rows):
                    saw_error = True
                elif not hits:
                    saw_empty = True
                for row in hits[:2]:
                    if reads >= 2:
                        break
                    reads += 1
                    read = await mcp_client.call_page(session, "read_public_resource",
                                                      {"resource_id": row["resource_id"]})
                    observations.append(_observation_from(row, read))
            # Fallback GitHub example search only with leftover search budget — never before every
            # distinct intent had its own catalog search.
            if not observations and searches < 2 and reads < 2 and intents:
                ids = [index_of[t] for t in intents[0]["terms"] if t in index_of]
                if ids:
                    repos = await mcp_client.call(session, "search_project_repositories",
                                                  {"term_ids": ids, "kind": "example"})
                    good = [r for r in repos if r.get("resource_id") and "error" not in r]
                    if any("error" in r for r in repos):
                        saw_error = True
                    for row in good[:1]:
                        read = await mcp_client.call_page(session, "read_public_resource",
                                                          {"resource_id": row["resource_id"]})
                        observations.append(_observation_from(row, read))
    except (OSError, TimeoutError, ExceptionGroup, ValueError):
        return observations, ("partial" if observations else "unavailable")
    if observations:
        return observations, "found"
    if saw_error:
        return [], "unavailable"       # a provider/tool error is NOT "no matching resources"
    if saw_empty:
        return [], "no_match"
    return [], "no_match"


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


def _recommendation_from(act: "PlanActivityValidated", source_refs) -> Recommendation:
    wire = act.wire
    return Recommendation(
        target_requirement_ids=act.target_ids,
        missing_components=(),
        type=wire.type,
        title=wire.title,
        why_relevant=wire.why_relevant,
        difficulty=wire.difficulty,
        estimated_hours=wire.estimated_hours or "unknown",
        time_label="estimate" if wire.estimated_hours else "unknown",
        prerequisites=wire.prerequisites,
        tasks=wire.tasks,
        artifact=wire.artifact,
        acceptance_checks=wire.acceptance_checks,
        source_refs=tuple(source_refs),
        limitation=wire.limitation,
        candidate_project_ref=wire.candidate_project_ref,
    )


def _enriched_recommendations(valid, observations) -> list[Recommendation]:
    # Map observed references into each activity by shared target/concept. The model never supplies
    # URLs; only server-validated observation IDs with real URLs become source_refs. I4.3: if no
    # observation is genuinely relevant, OMIT the citation (no first-result fallback) — the concrete
    # draft stays intact and labelled unverified.
    usable = [o for o in observations if o.access in {"read", "catalog_only"} and o.url]
    out = []
    for act in valid:
        refs = []
        concept = " ".join(_concept_terms(act.wire.title + " " + act.wire.why_relevant))
        concept_tokens = set(concept.split()[:6])
        for obs in usable:
            hay = (obs.summary + " " + obs.title).casefold()
            if any(tok in hay for tok in concept_tokens):
                refs.append(obs.resource_id)
        out.append(_recommendation_from(act, refs[:3]))
    return out


def group_recommendations(recs, target_ids) -> list[Recommendation]:
    grouped = {}
    identities = {}
    for rec in recs:
        matched = tuple(rid for rid in target_ids if rid in rec.target_requirement_ids)
        if not matched:
            continue
        # Older saved plans have opaque IDs. Equivalent model activities can have different IDs.
        identity = (rec.type, rec.candidate_project_ref, " ".join(rec.title.casefold().split()),
                    rec.tasks, rec.artifact, rec.acceptance_checks)
        key = identities.setdefault(rec.recommendation_id, identity)
        if key in grouped:
            existing = grouped[key]
            matched = tuple(rid for rid in target_ids if rid in matched or rid in existing.target_requirement_ids)
            refs = tuple(dict.fromkeys(existing.source_refs + rec.source_refs))
            rec = existing.model_copy(update={"source_refs": refs[:6]})
        grouped[key] = rec.model_copy(update={"target_requirement_ids": matched})
    return list(grouped.values())


def _rank(recs, targets) -> list[Recommendation]:
    required_ids = {t.requirement_id for t in targets if t.priority == "required"}
    unique = group_recommendations(recs, tuple(t.requirement_id for t in targets))
    unique.sort(key=lambda rec: not required_ids.intersection(rec.target_requirement_ids))
    return unique[:3]


def run_research_sync(store, settings, original_grade_id, *, transport=None, provider=None):
    import asyncio
    return asyncio.run(run_research(store, settings, original_grade_id, transport=transport, provider=provider))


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
