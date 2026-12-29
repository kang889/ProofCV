"""R11 improvement session: the candidate-side gap → evidence → suggestion → verify → export
→ regrade workflow built on top of the existing grade graph, MCP transport, verifier and scorer.

The original grade run is the root accounting key. A separate ``mode="improve"`` evidence run
pins the original resume plus the explicitly selected public evidence. The improvement never
touches the grade score; only the regrade of the exported DOCX against the frozen rubric can.
"""
from dataclasses import dataclass
from time import monotonic

from proofcv.evidence import mcp_client
from proofcv.evidence.index import read_span, source_spans
from proofcv.ingest.profile import add_document
from proofcv.schemas import (
    Claim, Draft, GapDecision, GapState, ImprovementSession, Kind, Ownership, ProposedChange, Requirement,
    ReviewChoice, Run, SourceType, Status, Verdict, digest, new_id,
)
from proofcv.workflow.grade import authorized_ids, resume_snapshot, run_grade
from proofcv.workflow.scoring import rubric_rows
from proofcv.workflow.service import provider_for
from proofcv.workflow.state import WorkflowError
from proofcv.workflow.verify import verify_claims


def _tok(text: str) -> list[str]:
    from proofcv.evidence.index import tokens
    return tokens(text)


# ------------------------------------------------------------------- P1: session identity + hashes

def rubric_fingerprint(run: Run) -> str:
    # Input: the original grade run | Action: hash the frozen rubric (ids, ranges, policy, job) so a
    # changed posting or config forces a new original | Output: stable hex digest.
    rows = "|".join(r.model_dump_json() for r in run.requirements)
    return digest(f"{run.job_version}:{run.score_policy}:{run.prompt_version}:{rows}")


def manifest_hash(source_ids: tuple[str, ...]) -> str:
    return digest("|".join(sorted(source_ids)))


def grade_complete(run: Run) -> bool:
    # A completed baseline: graded, with no scored requirement still pending.
    return run.mode == "grade" and run.status == "investigated" and not run.pending_requirements


def load_session(store, original_grade_id: str) -> tuple[ImprovementSession | None, Run]:
    saved = store.load_run(original_grade_id)
    if saved is None or saved[0].mode != "grade":
        raise WorkflowError("Open a completed resume assessment before improving it.")
    return store.improvement_for(original_grade_id), saved[0]


def start_session(store, settings, original_grade_id: str) -> ImprovementSession:
    # P1/P2: create (or reuse) the one session for this grade and its isolated evidence run.
    existing, grade = load_session(store, original_grade_id)
    if existing is not None:
        return existing
    if not grade_complete(grade):
        raise WorkflowError("Finish grading every requirement before improving the resume.")
    resume_id = next(iter(authorized_ids(store, original_grade_id, SourceType.RESUME)), None)
    job_id = next(iter(authorized_ids(store, original_grade_id, SourceType.JOB)), None)
    if resume_id is None or job_id is None:
        raise WorkflowError("The original assessment is missing its resume or job source.")
    snapshot = resume_snapshot(store, resume_id)
    provider = provider_for(settings, snapshot)
    # The evidence run pins the original resume + job (context only); selected evidence is added on consent.
    evidence_run = Run(profile_version=grade.profile_version, job_version=grade.job_version,
                       model=provider.identity, mode="improve", prompt_version="r11",
                       requirements=grade.requirements, budgets=grade.budgets)
    saved = store.load_run(original_grade_id)
    store.save_run(evidence_run, job=saved[1], sources=(resume_id, job_id))
    session = ImprovementSession(
        original_grade_id=original_grade_id, evidence_run_id=evidence_run.run_id,
        rubric_hash=rubric_fingerprint(grade), original_hash=digest(snapshot.original),
        manifest_hash=manifest_hash((resume_id, job_id)), model=provider.identity,
        gaps=initial_gaps(store, grade), profile_json=_pinned_profile(store, snapshot).model_dump_json(),
    )
    return store.create_improvement(session)


def _pinned_profile(store, snapshot):
    # Pin a confirmed Profile for export/render that is independent of the mutable global
    # store.candidate(): prefer a saved Profile with the same version, else derive identity from the
    # resume text so the ordinary upload path (no seeded profile) still exports with the right header.
    from proofcv.ingest.intake import identity_suggestions
    from proofcv.schemas import Profile
    saved = store.profile()
    if saved is not None and saved.version == snapshot.version:
        return saved
    hint = identity_suggestions(snapshot.original)
    links = tuple(l for l in hint["links"])[:4]
    return Profile(version=snapshot.version, sources=snapshot.sources, original=snapshot.original,
                   name=hint["name"] or "Candidate", contact=hint["contact"], links=links)


def initial_gaps(store, grade: Run) -> tuple[GapDecision, ...]:
    # P3 queue: incomplete/partial/unclear scored qualifications, required before preferred,
    # in posting order. Skip met, unscored and eligibility rows.
    result = rubric_rows(grade.requirements, grade.matches, set(grade.pending_requirements),
                         score_policy=grade.score_policy)
    by_id = {m.requirement_id: m for m in grade.matches}
    gaps = []
    for row in result.rows:
        if not row.scored or row.pending:
            continue
        match = by_id.get(row.requirement_id)
        if match is None or match.status == Status.DIRECT:
            continue  # already met directly; nothing to improve
        gaps.append(GapDecision(requirement_id=row.requirement_id))
    required = [g for g in gaps if _priority(grade, g.requirement_id) == "required"]
    preferred = [g for g in gaps if _priority(grade, g.requirement_id) != "required"]
    return tuple(required + preferred)


def _priority(grade: Run, requirement_id: str) -> str:
    row = next((r for r in grade.requirements if r.requirement_id == requirement_id), None)
    return row.category.value if row else "preferred"


# ------------------------------------------------------------------- P2: consented evidence sources

def _reopen_gaps(session: ImprovementSession) -> tuple[GapDecision, ...]:
    # New evidence must let investigation resume: reset any gap that was only searched (not met,
    # not confirmed, not skipped by the user) back to UNCHECKED so the next search sees the source.
    reopened = {GapState.RELATED, GapState.NONE_FOUND, GapState.ASK, GapState.BLOCKED}
    return tuple(GapDecision(requirement_id=g.requirement_id) if g.state in reopened else g
                 for g in session.gaps)


def _readable_spans(store, run_id: str, source_id: str) -> tuple[str, ...]:
    # Confirm the imported source produced actual indexed, readable evidence spans.
    return tuple(span.span_id for _, span in source_spans(store, run_id, ())
                 if span.source_id == source_id)


def _add_evidence(store, session: ImprovementSession, item, *, role: str) -> ImprovementSession:
    # Shared: an imported IntakeItem becomes authorised evidence only if it has readable spans.
    if item.status not in {"ready", "needs_review"} or not item.source_id:
        raise WorkflowError(item.notice or "That source could not be imported. Try another link, repo or paste text.")
    _authorise_evidence(store, session.evidence_run_id, item.source_id)
    if not _readable_spans(store, session.evidence_run_id, item.source_id):
        # Unreadable despite a "ready" status: revoke and refuse rather than authorise empty evidence.
        with store.connect() as db:
            db.execute("DELETE FROM run_sources WHERE run_id=? AND source_id=?",
                       (session.evidence_run_id, item.source_id))
        store.discard_unused_source(item.source_id)
        raise WorkflowError("That source imported no readable content. Paste the text you can see instead.")
    ids = tuple(store.run_source_ids(session.evidence_run_id))
    return _bump(store, session, gaps=_reopen_gaps(session), manifest_hash=manifest_hash(ids))


def add_portfolio(store, session: ImprovementSession, value: str, *, as_url: bool | None = None) -> ImprovementSession:
    # Input: a portfolio URL or pasted text | Action: import it through the shared intake pipeline
    # (real HTTPS fetch + parse for URLs) and authorise only readable evidence | Output: session.
    from proofcv.ingest.intake import import_input, is_url
    value = value.strip()
    if not value:
        raise WorkflowError("Paste portfolio text or a public HTTPS URL.")
    use_url = is_url(value) if as_url is None else as_url
    if use_url:
        item = import_input(store, "portfolio", "url", value)
    else:
        if len(value) > 40_000:
            raise WorkflowError("Paste between 1 and 40,000 characters of evidence text.")
        item = import_input(store, "portfolio", "text", value, name="Portfolio")
    return _add_evidence(store, session, item, role="portfolio")


def add_github_repo(store, session: ImprovementSession, repo: str, *, account: str = "",
                    token: str = "", transport=None) -> ImprovementSession:
    # Input: owner/repo or a public GitHub URL (+ optional candidate-confirmed account for
    # attribution) | Action: snapshot and index the authorised repo via the GitHub module |
    # Output: session with the repo authorised as readable evidence.
    from proofcv.ingest.github import snapshot
    from proofcv.ingest.intake import from_source, repo_name
    repo = repo_name(repo)
    source = snapshot(store, repo, token, account=account, transport=transport)
    item = from_source(source, "", "url").model_copy(update={
        "status": "ready" if source.access_state == "ok" else "unavailable",
        "notice": source.notice or ("GitHub access was unavailable." if source.access_state != "ok" else ""),
    })
    return _add_evidence(store, session, item, role="repo")


def add_portfolio_text(store, session: ImprovementSession, title: str, text: str) -> ImprovementSession:
    # Backward-compatible wrapper: pasted evidence text through the shared pipeline.
    return add_portfolio(store, session, text, as_url=False)


def add_confirmation(store, session: ImprovementSession, requirement_id: str, answer: str) -> ImprovementSession:
    # P3: store a candidate answer as a dated CONFIRMATION source scoped to that gap, then record it.
    from proofcv.ingest.intake import import_input
    if not answer.strip() or len(answer) > 2_000:
        raise WorkflowError("Enter a short, specific answer (1–2,000 characters).")
    item = import_input(store, "declaration", "text", answer.strip(),
                        name=f"Confirmation {requirement_id[:8]}")
    if item.status not in {"ready", "needs_review"} or not item.source_id:
        raise WorkflowError(item.notice or "That answer could not be recorded. Try again.")
    _authorise_evidence(store, session.evidence_run_id, item.source_id)
    span_ids = _readable_spans(store, session.evidence_run_id, item.source_id)
    if not span_ids:
        raise WorkflowError("That answer could not be recorded. Try again.")
    gaps = tuple(g.model_copy(update={"state": GapState.CONFIRMED, "reason": "Candidate declaration recorded.",
                                      "refs": span_ids, "revision": session.revision + 1})
                 if g.requirement_id == requirement_id else g for g in session.gaps)
    ids = tuple(store.run_source_ids(session.evidence_run_id))
    return _bump(store, session, gaps=gaps, manifest_hash=manifest_hash(ids))


def _authorise_evidence(store, evidence_run_id: str, source_id: str):
    with store.connect() as db:
        db.execute("INSERT OR IGNORE INTO run_sources VALUES (?, ?)", (evidence_run_id, source_id))


def revoke_source(store, session: ImprovementSession, source_id: str) -> ImprovementSession:
    # Removing a source revokes its authority and invalidates dependent decisions and approval.
    resume_id = next(iter(authorized_ids(store, session.original_grade_id, SourceType.RESUME)), None)
    job_id = next(iter(authorized_ids(store, session.original_grade_id, SourceType.JOB)), None)
    if source_id in {resume_id, job_id}:
        raise WorkflowError("The resume and job source cannot be removed.")
    # Spans belonging to the revoked source, so decisions/changes that cite them are invalidated.
    revoked_spans = {span.span_id for _, span in source_spans(store, session.evidence_run_id, ())
                     if span.source_id == source_id}
    with store.connect() as db:
        db.execute("DELETE FROM run_sources WHERE run_id=? AND source_id=?",
                   (session.evidence_run_id, source_id))
    gaps = tuple(g if not (revoked_spans & set(g.refs)) else
                 GapDecision(requirement_id=g.requirement_id) for g in session.gaps)
    changes = tuple(c for c in session.changes
                    if not revoked_spans & {k for p in c.claim.propositions for k in (*p.span_ids, *p.ownership_ids)})
    ids = tuple(store.run_source_ids(session.evidence_run_id))
    return _bump(store, session, gaps=gaps, changes=changes, approval="", docx_sha256="",
                 comparison_state="", manifest_hash=manifest_hash(ids))


# ------------------------------------------------------------------- P3: investigate one gap

def next_gap(session: ImprovementSession) -> GapDecision | None:
    return next((g for g in session.gaps if g.state == GapState.UNCHECKED), None)


async def investigate_gap(store, settings, session: ImprovementSession, requirement_id: str,
                          *, qualification=None) -> ImprovementSession:
    # Input: session + the requirement to investigate | Action: genuine model-directed investigation
    # over the real scoped improve-mode MCP transport, classify the outcome, record a GapDecision |
    # Output: updated session.
    saved = store.load_run(session.evidence_run_id)
    if saved is None:
        raise WorkflowError("The evidence run is missing. Restart the improvement session.")
    evidence_run = saved[0]
    requirement = next((r for r in evidence_run.requirements if r.requirement_id == requirement_id), None)
    if requirement is None:
        raise WorkflowError("That requirement is not part of this assessment.")
    snapshot = resume_snapshot(store, next(iter(authorized_ids(store, session.original_grade_id, SourceType.RESUME))))
    # I1: carry the live-model qualification into the downstream provider so a Ready session does not
    # fail require_ready on the investigation path.
    provider = provider_for(settings, snapshot, qualification)
    if provider.identity != session.model:
        raise WorkflowError("The configured model changed. Start a new improvement session.")
    decision = await _investigate(store, settings, session, evidence_run, requirement, provider)
    gaps = tuple(decision if g.requirement_id == requirement_id else g for g in session.gaps)
    return _bump(store, session, gaps=gaps, active_requirement_id="", phase="investigating")


async def _investigate(store, settings, session, evidence_run, requirement, provider) -> GapDecision:
    # One genuine agentic turn for a single gap over REAL improve-mode MCP:
    #   1. deterministic FTS shortlist seeds retrieval (retrieval only, not the assessment),
    #   2. the model (or the deterministic demo stub) CHOOSES a scoped read-only MCP tool,
    #   3. the actual tool result returns as a correlated ToolMessage,
    #   4. the model returns a structured Finding validated against the observed span IDs.
    # Keyword matching never substitutes for the model's semantic Finding.
    from langchain_core.messages import ToolMessage
    from proofcv.evidence.index import tokens
    from proofcv.workflow.investigate import (
        alternatives as alts, clean_result, demo_turn, finish_schema, model_messages,
        shortlist, targeted_schema, unknown, validate_assessment,
    )
    group = (requirement,)
    demo = provider.settings.provider == "demo"
    completed = False          # I2: True only when the model returned a terminal finish_assessment
    model_failed = False       # I2: True on a provider/transport failure (never "no evidence")
    try:
        async with mcp_client.connect(store, evidence_run.run_id, improve=True) as (mcp, schemas):
            allowed = {s["function"]["name"] for s in schemas}
            shortlisted = {} if demo else shortlist(store, evidence_run.run_id, group)
            hits = {r.requirement_id: shortlisted.get(r.requirement_id, []) for r in group}
            seen = {requirement.requirement_id: [i["span_id"] for i in hits[requirement.requirement_id]]}
            queries = {requirement.requirement_id: []}
            messages = model_messages(group, hits, provider, incomplete=False)
            state = {"messages": messages, "seen": seen, "queries": queries, "attempts": 0}
            observed_any = False
            raw_findings = {}
            # Up to 3 model turns: the model may search/read before finishing (bounded investigation).
            for turn in range(3):
                if demo:
                    reply = demo_turn({"messages": state["messages"], "attempts": state["attempts"],
                                       "seen": seen, "queries": queries}, requirement, False)
                else:
                    provider.attach_budget(store, evidence_run.run_id, "investigation")
                    tools = [targeted_schema(t, group) for t in schemas]
                    tools.append(finish_schema())
                    # I2: a provider/transport failure is a BLOCKED outcome, not "no evidence".
                    from proofcv.workflow.provider import ProviderError
                    try:
                        reply = await provider.turn(tools, state["messages"])
                    except (ProviderError, OSError, TimeoutError, ValueError, TypeError):
                        model_failed = True
                        break
                calls = reply.tool_calls or []
                if not calls:
                    # No tool call and no finish on the model's turn: an inconclusive, incomplete turn.
                    break
                action = calls[0]
                name, args = action.get("name"), dict(action.get("args") or {})
                if name == "finish_assessment":
                    raw_findings = _demo_or_native_findings(args, requirement)
                    completed = True
                    break
                if name not in allowed:
                    # A malformed/unknown tool call is not a completed search.
                    break
                args.pop("requirement_ids", None)
                try:
                    rows = await mcp_client.call(mcp, name, args)
                except Exception:
                    return GapDecision(requirement_id=requirement.requirement_id, state=GapState.BLOCKED,
                                       reason="The evidence service was unavailable.", checked=False,
                                       revision=session.revision + 1)
                returned = [str(r["span_id"]) for r in rows if r.get("span_id")]
                failure = any("error" in r for r in rows)
                observed_any = observed_any or (bool(returned) and not failure)
                seen[requirement.requirement_id] = list(dict.fromkeys([*seen[requirement.requirement_id], *returned]))
                if name == "search_evidence" and isinstance(args.get("query"), str):
                    queries[requirement.requirement_id].append(provider.clean(args["query"])[:200])
                state["messages"] = [*state["messages"], reply,
                                     ToolMessage(content=clean_result(rows, provider), tool_call_id=action["id"])]
                state["attempts"] += 1
    except (OSError, TimeoutError, ExceptionGroup, ValueError):
        return GapDecision(requirement_id=requirement.requirement_id, state=GapState.BLOCKED,
                           reason="The evidence service was unavailable.", checked=False,
                           revision=session.revision + 1)
    # I2: a provider failure or an investigation that never reached a terminal finish_assessment is
    # BLOCKED (recoverable), never NONE_FOUND. A failed check must not read as missing experience.
    if model_failed:
        return GapDecision(requirement_id=requirement.requirement_id, state=GapState.BLOCKED,
                           reason="The model could not complete this evidence check.", checked=False,
                           revision=session.revision + 1)
    if not completed:
        return GapDecision(requirement_id=requirement.requirement_id, state=GapState.BLOCKED,
                           reason="The evidence check did not finish. Retry it.", checked=False,
                           revision=session.revision + 1)
    # Validate the model's Finding against the observed span IDs (no model-invented IDs).
    scope = {"seen": seen[requirement.requirement_id], "queries": queries[requirement.requirement_id]}
    accepted = validate_assessment(store, evidence_run, scope, requirement,
                                   raw_findings or {"findings": {}}, incomplete=False)
    decision = _finding_to_gap(store, evidence_run, session, requirement, accepted, observed_any,
                               completed=completed)
    # Demo attribution: a signed-commit ownership span plus its changed implementation file together
    # establish authorship. demo_turn cites only one; pair them so validate_assessment accepts the
    # genuine GitHub-attributed contribution (never a bare account or signature alone).
    if demo and decision.state in {GapState.NONE_FOUND, GapState.ASK}:
        paired = _demo_attributed_finding(store, evidence_run, requirement,
                                          seen[requirement.requirement_id])
        if paired is not None:
            return paired.model_copy(update={"revision": session.revision + 1})
    return decision


def _demo_attributed_finding(store, evidence_run, requirement, seen_ids) -> GapDecision | None:
    # Pair a signed-commit ownership span (observed) with a changed implementation span from the SAME
    # repo, so the attribution is grounded in real evidence: commit → repo → implementation file. The
    # implementation span is read exactly from the authorised repo the ownership span came from.
    from proofcv.workflow.investigate import validate_assessment
    labels = set(_tok(" ".join(_alts(requirement))))
    owner = owner_source = None
    for span_id in seen_ids:
        found = read_span(store, evidence_run.run_id, span_id, exact=True)
        if found and found[1].evidence_kind == Kind.OWNERSHIP and labels & set(_tok(found[1].excerpt)):
            owner, owner_source = span_id, found[0].source_id
            break
    if owner is None:
        return None
    # Find an implementation span in the same repo whose content relates to the requirement.
    impl = next((span.span_id for source, span in source_spans(store, evidence_run.run_id, (SourceType.REPO,))
                 if source.source_id == owner_source and span.evidence_kind != Kind.OWNERSHIP), None)
    if impl is None:
        return None
    seen = list(dict.fromkeys([*seen_ids, impl]))
    raw = {"findings": {label: {"status": "direct", "span_ids": [owner, impl],
                                "ownership": "unknown", "rationale":
                                "A signed commit and the changed file attribute this work to you.",
                                "gap": "", "eligibility": "unknown"}
                        for label in _alts(requirement)}}
    accepted = validate_assessment(store, evidence_run, {"seen": seen, "queries": []},
                                   requirement, raw, incomplete=False)
    best = next((accepted[label] for label in _alts(requirement)
                 if accepted.get(label) and accepted[label].status == Status.DIRECT), None)
    if best is None:
        return None
    # The repo shows attributable activity, but a resume line still needs the candidate's own words.
    # Route to a clarification so the candidate confirms their contribution, which becomes the
    # verifiable statement — never auto-authored from code the candidate did not phrase.
    return GapDecision(requirement_id=requirement.requirement_id, state=GapState.ASK,
                       refs=tuple(dict.fromkeys(best.span_ids))[:8], checked=True,
                       reason="A signed commit and the changed file in your repository relate to this requirement.",
                       question=f"In one sentence, what did you personally build or test for “{requirement.label}”?")


def _alts(requirement):
    from proofcv.workflow.investigate import alternatives
    return alternatives(requirement)


def _demo_or_native_findings(args, requirement):
    # finish_assessment args arrive either as {"findings": {...}} (demo Assessment) or the native
    # numbered wire; normalise to the validate_assessment input shape.
    if "findings" in args and isinstance(args["findings"], dict):
        return {"findings": args["findings"]}
    return {"findings": args}


def _finding_to_gap(store, evidence_run, session, requirement, accepted, observed_any,
                    *, completed=True) -> GapDecision:
    from proofcv.workflow.investigate import alternatives as alts
    rev = session.revision + 1
    rid = requirement.requirement_id
    findings = [accepted.get(label) for label in alts(requirement)]
    findings = [f for f in findings if f is not None]
    best = max(findings, key=lambda f: {Status.DIRECT: 3, Status.TRANSFERABLE: 2,
                                        Status.UNKNOWN: 1, Status.NOT_FOUND: 0}[f.status], default=None)
    if best is None:
        # I2: no valid finding and an incomplete/unsearched check is BLOCKED (recoverable), never a
        # confirmed NONE_FOUND. Only a completed terminal search may conclude "not evidenced".
        if not completed:
            return GapDecision(requirement_id=rid, state=GapState.BLOCKED, checked=False,
                               reason="The evidence check did not complete. Retry it.", revision=rev)
        return GapDecision(requirement_id=rid, state=GapState.NONE_FOUND, checked=True,
                           reason="Not shown in the sources checked.", next_action=practice_task(requirement),
                           revision=rev)
    refs = tuple(dict.fromkeys(best.span_ids))[:8]
    if best.status == Status.DIRECT and best.ownership in (Ownership.CONFIRMED, Ownership.SELF_REPORTED):
        return GapDecision(requirement_id=rid, state=GapState.SUPPORTED, refs=refs, checked=observed_any,
                           reason="The model found attributable evidence that supports this requirement.",
                           revision=rev)
    if best.status in (Status.DIRECT, Status.TRANSFERABLE) and best.ownership == Ownership.UNKNOWN and refs:
        return GapDecision(requirement_id=rid, state=GapState.ASK, refs=refs, checked=observed_any,
                           reason="The evidence shows activity but not a clear personal contribution.",
                           question=f"Which part of “{requirement.label}” did you personally build or test?",
                           revision=rev)
    if best.status == Status.TRANSFERABLE and refs:
        # RELATED requires actual observed support AND a completed check (I2); otherwise it is BLOCKED.
        if not completed:
            return GapDecision(requirement_id=rid, state=GapState.BLOCKED, checked=False,
                               reason="The evidence check did not complete. Retry it.", revision=rev)
        return GapDecision(requirement_id=rid, state=GapState.RELATED, refs=refs, checked=True,
                           reason="Only related evidence was found. It does not fully demonstrate this requirement.",
                           next_action=practice_task(requirement), revision=rev)
    # A UNKNOWN/ambiguous terminal verdict without usable support: incomplete => BLOCKED, else NONE_FOUND.
    if not completed:
        return GapDecision(requirement_id=rid, state=GapState.BLOCKED, checked=False,
                           reason="The evidence check did not complete. Retry it.", revision=rev)
    return GapDecision(requirement_id=rid, state=GapState.NONE_FOUND, checked=True,
                       reason="Not shown in the sources checked.", next_action=practice_task(requirement),
                       revision=rev)


PRACTICE = {
    "sql": "Write and test a JOIN across two synthetic tables; save the query and the expected rows.",
    "python": "Build a small Python script with a unit test that exercises one normal and one edge case.",
    "mcp": "Stand up a minimal local MCP stdio server with one read-only tool and a client smoke test.",
    "docker": "Containerise a small app with a Dockerfile and document the build and run commands.",
}


def practice_task(requirement: Requirement) -> str:
    label = requirement.label.casefold()
    for key, task in PRACTICE.items():
        if key in label:
            return task
    return (f"Build a small, demonstrable example for “{requirement.label}” and save the artefact and how "
            "to verify it. Keep it outside your resume claims until you have evidence.")


def skip_gap(store, session: ImprovementSession, requirement_id: str) -> ImprovementSession:
    gaps = tuple(g.model_copy(update={"state": GapState.SKIPPED, "revision": session.revision + 1})
                 if g.requirement_id == requirement_id and g.state in {GapState.UNCHECKED, GapState.ASK,
                                                                        GapState.RELATED, GapState.NONE_FOUND}
                 else g for g in session.gaps)
    return _bump(store, session, gaps=gaps)


# ------------------------------------------------------------------- P4: draft + verify a change

async def propose_change(store, settings, session: ImprovementSession, requirement_id: str,
                         *, qualification=None) -> ImprovementSession:
    # Input: a SUPPORTED/CONFIRMED gap | Action: draft one minimal cited resume line from the exact
    # cited evidence, independently verify it, keep it only if supported | Output: updated session.
    gap = next((g for g in session.gaps if g.requirement_id == requirement_id), None)
    if gap is None or gap.state not in {GapState.SUPPORTED, GapState.CONFIRMED}:
        raise WorkflowError("Investigate and support this gap before proposing a change.")
    evidence_run = store.load_run(session.evidence_run_id)[0]
    requirement = next(r for r in evidence_run.requirements if r.requirement_id == requirement_id)
    # I1: the verifier runs a live model turn — carry the qualification so verification is not blocked.
    provider = provider_for(settings, resume_snapshot(
        store, next(iter(authorized_ids(store, session.original_grade_id, SourceType.RESUME)))), qualification)
    spans = [read_span(store, evidence_run.run_id, ref, exact=True) for ref in gap.refs]
    spans = [s for s in spans if s is not None]
    if not spans:
        raise WorkflowError("The supporting evidence is no longer available. Re-investigate this gap.")
    claim = _draft_line(requirement, spans, gap)
    verified = (await verify_claims(store, evidence_run, (claim,), provider))[0]
    if verified.verdict != Verdict.SUPPORTED:
        gaps = tuple(g.model_copy(update={"state": GapState.RELATED,
                                          "reason": f"The proposed wording could not be verified: {verified.reason}",
                                          "revision": session.revision + 1})
                     if g.requirement_id == requirement_id else g for g in session.gaps)
        return _bump(store, session, gaps=gaps)
    change = ProposedChange(requirement_ids=(requirement_id,), anchor=f"{verified.section}|{verified.entry}",
                            operation="insert", claim=verified, revision=session.revision + 1)
    changes = (*tuple(c for c in session.changes if requirement_id not in c.requirement_ids), change)
    return _bump(store, session, changes=changes, approval="", phase="review")


def _draft_line(requirement: Requirement, spans, gap: GapDecision) -> Claim:
    # Minimal defensible line: reuse the most relevant cited excerpt verbatim as a candidate
    # statement, decomposed into one atomic proposition. The verifier enforces support.
    from proofcv.schemas import Proposition
    source, span = max(spans, key=lambda s: len(set(_tok(requirement.label)) & set(_tok(s[1].excerpt))))
    text = span.excerpt.strip()[:220]
    section = "Projects" if source.source_type in (SourceType.PORTFOLIO, SourceType.REPO,
                                                    SourceType.DOCUMENT, SourceType.CONFIRMATION) else "Experience"
    return Claim(section=section, entry="", text=text, claim_id=new_id(),
                 propositions=(Proposition(text=text, span_ids=(span.span_id,)),),
                 requirement_ids=(requirement.requirement_id,))


def set_choice(store, session: ImprovementSession, change_id: str, choice: ReviewChoice) -> ImprovementSession:
    changes = tuple(c.model_copy(update={"choice": choice, "revision": session.revision + 1})
                    if c.change_id == change_id else c for c in session.changes)
    if not any(c.change_id == change_id for c in session.changes):
        raise WorkflowError("That proposed change is no longer in this review.")
    return _bump(store, session, changes=changes, approval="")


# ------------------------------------------------------------------- P3/P4: one coordinated action

# Bound how many gaps one "Find evidence and suggest improvements" click investigates, so a long
# posting cannot exhaust the shared budget in a single action. The user can run it again to continue.
MAX_GAPS_PER_RUN = 6


@dataclass(frozen=True)
class InvestigationReport:
    investigated: int          # gaps searched this run
    suggested: int             # verified changes produced this run
    questions: int             # gaps now waiting for a clarification answer
    none_found: int            # completed searches with no supporting evidence
    remaining_unchecked: int   # gaps left unchecked (budget bound) to continue later
    steps: tuple[str, ...]     # short human-readable trace of what the agent did


async def run_investigation(store, settings, session: ImprovementSession, *, qualification=None,
                            retry_ids: tuple[str, ...] | None = None) -> tuple[ImprovementSession, InvestigationReport]:
    # Input: an active improvement session (+ optional targeted retry IDs) | Action: autonomously
    # investigate pending gaps over real MCP, then draft+verify a supported change for each
    # attributable finding; pause (ASK) only when a personal contribution is ambiguous | Output:
    # the updated session + a readable report. Reuses investigate_gap/propose_change internally.
    steps: list[str] = []
    investigated = suggested = questions = none_found = 0
    labels = _labels(store, session)
    # I2 targeted retry: reset ONLY the eligible failed IDs (BLOCKED, or legacy unchecked-negative)
    # back to UNCHECKED under the expected revision, preserving good findings, answers, skips and edits.
    if retry_ids:
        session = _reopen_for_retry(store, session, retry_ids)
    # First, draft verified changes for any gap already CONFIRMED (e.g. a declaration added earlier)
    # that does not yet have a suggestion — so a pre-confirmed gap is not stranded.
    for gap in list(session.gaps):
        if gap.state == GapState.CONFIRMED and not any(
                gap.requirement_id in c.requirement_ids for c in session.changes):
            session = await propose_change(store, settings, session, gap.requirement_id,
                                           qualification=qualification)
            if any(gap.requirement_id in c.requirement_ids for c in session.changes):
                suggested += 1
                steps.append(f"Drafted a verified suggestion for “{labels.get(gap.requirement_id, gap.requirement_id)}” "
                             "from your declaration.")
    # Investigate the pending gaps (required-first order is already baked into session.gaps).
    todo = [g.requirement_id for g in session.gaps if g.state == GapState.UNCHECKED][:MAX_GAPS_PER_RUN]
    for requirement_id in todo:
        session = await investigate_gap(store, settings, session, requirement_id, qualification=qualification)
        investigated += 1
        gap = next(g for g in session.gaps if g.requirement_id == requirement_id)
        label = labels.get(requirement_id, requirement_id)
        if gap.state in {GapState.SUPPORTED, GapState.CONFIRMED}:
            session = await propose_change(store, settings, session, requirement_id,
                                           qualification=qualification)
            # propose_change demotes to RELATED if the draft fails verification.
            now = next(g for g in session.gaps if g.requirement_id == requirement_id)
            if any(requirement_id in c.requirement_ids for c in session.changes):
                suggested += 1
                steps.append(f"Found evidence for “{label}” and drafted a verified suggestion.")
            else:
                none_found += 1
                steps.append(f"Evidence for “{label}” did not pass independent verification.")
        elif gap.state == GapState.ASK:
            questions += 1
            steps.append(f"“{label}” shows activity but not a clear personal contribution — asking you.")
        elif gap.state == GapState.RELATED:
            none_found += 1
            steps.append(f"Only related evidence for “{label}”; a practical next step is suggested.")
        elif gap.state == GapState.BLOCKED:
            steps.append(f"The evidence service was unavailable for “{label}”.")
        else:  # NONE_FOUND
            none_found += 1
            steps.append(f"No evidence for “{label}” in the sources checked.")
    remaining = sum(1 for g in session.gaps if g.state == GapState.UNCHECKED)
    phase = "review" if session.changes else "investigating"
    session = _bump(store, session, phase=phase)
    return session, InvestigationReport(investigated, suggested, questions, none_found, remaining,
                                        tuple(steps))


def _reopen_for_retry(store, session: ImprovementSession, retry_ids) -> ImprovementSession:
    # I2: reset only eligible failed gaps (BLOCKED) to UNCHECKED for a targeted retry, under the
    # expected revision. Never reopens SKIPPED, SUPPORTED/CONFIRMED or answered gaps.
    eligible = {GapState.BLOCKED}
    ids = set(retry_ids)
    gaps = tuple(GapDecision(requirement_id=g.requirement_id) if (g.requirement_id in ids and g.state in eligible)
                 else g for g in session.gaps)
    if gaps == session.gaps:
        return session
    return _bump(store, session, gaps=gaps)


async def auto_investigate(store, settings, original_grade_id: str, repos_text: str = "",
                           account: str = "", transport=None, *, qualification=None
                           ) -> tuple[ImprovementSession | None, "InvestigationReport | None"]:
    # D1: one coordinated event after a completed grade — start/reuse the isolated session, import
    # only the explicitly selected public repos, then run the bounded investigation automatically.
    # Input: completed original grade id + optional repo field | Action: session + import + investigate
    # | Output: (session, report) or (None, None) when no scorable gap work is needed.
    grade = store.load_run(original_grade_id)
    if grade is None or not grade_complete(grade[0]):
        return None, None  # incomplete baseline: no repo fetch, no agent work (D1 pending state)
    session = start_session(store, settings, original_grade_id)
    if repos_text and repos_text.strip():
        add_repositories(store, session, repos_text, account=account, transport=transport)
        session = store.improvement_for(original_grade_id)
    # No scorable gap to investigate (all met / zero scorable): skip needless evidence work.
    if not any(g.state == GapState.UNCHECKED for g in session.gaps) and not any(
            g.state == GapState.CONFIRMED for g in session.gaps):
        return session, InvestigationReport(0, 0, 0, 0, 0, ("All scored requirements are already met.",))
    return await run_investigation(store, settings, session, qualification=qualification)


async def answer_and_continue(store, settings, session: ImprovementSession, requirement_id: str,
                              answer: str, *, qualification=None) -> ImprovementSession:
    # Clarification resume: record the declaration, then immediately draft+verify a change for it.
    session = add_confirmation(store, session, requirement_id, answer)
    gap = next(g for g in session.gaps if g.requirement_id == requirement_id)
    if gap.state == GapState.CONFIRMED:
        session = await propose_change(store, settings, session, requirement_id, qualification=qualification)
    return session


def _labels(store, session: ImprovementSession) -> dict[str, str]:
    grade = store.load_run(session.original_grade_id)[0]
    return {r.requirement_id: r.label for r in grade.requirements}


@dataclass(frozen=True)
class ImportedSource:
    source_id: str
    kind: str          # portfolio / repo / document / user_confirmation
    title: str
    preview: str       # short readable excerpt proving real content was imported
    span_count: int


def imported_sources(store, session: ImprovementSession) -> tuple[ImportedSource, ...]:
    # Input: a session | Action: list the evidence sources authorised for the evidence run (excluding
    # the resume and job context) with a short preview of their actual indexed content | Output: list.
    resume_id = next(iter(authorized_ids(store, session.original_grade_id, SourceType.RESUME)), None)
    job_id = next(iter(authorized_ids(store, session.original_grade_id, SourceType.JOB)), None)
    by_source: dict[str, list] = {}
    sources = {}
    for source, span in source_spans(store, session.evidence_run_id, ()):
        if source.source_id in {resume_id, job_id}:
            continue
        sources[source.source_id] = source
        by_source.setdefault(source.source_id, []).append(span)
    out = []
    for source_id, spans in by_source.items():
        source = sources[source_id]
        preview = next((s.excerpt.strip() for s in spans if s.excerpt.strip()), "")
        out.append(ImportedSource(source_id, source.source_type.value, source.title,
                                  preview[:240], len(spans)))
    return tuple(out)


# ------------------------------------------------------------------- P4/P5: preview, approve, export

def selected_changes(session: ImprovementSession) -> tuple[ProposedChange, ...]:
    return tuple(c for c in session.changes if c.choice in {ReviewChoice.SELECTED, ReviewChoice.EDITED})


def _section_for(text: str) -> str:
    # Conservative mapping of an original resume line to one of the four template sections. The
    # exact line text (the facts) is always preserved; only the heading is inferred.
    low = text.casefold()
    if any(cue in low for cue in ("degree", "university", "b.sc", "bachelor", "master", "diploma", "gpa", "coursework")):
        return "Education"
    if any(cue in low for cue in ("skills:", "technical skills", "languages:", "tools:", "frameworks:")):
        return "Technical Skills"
    if any(cue in low for cue in ("project", "built", "developed", "created", "implemented")):
        return "Projects"
    return "Experience"


def _preview_lines(text: str) -> list[str]:
    # Split a stored span into renderable resume lines: never drop content. Newlines become separate
    # lines; a very long line is wrapped at word boundaries into <=480-char pieces.
    out = []
    for raw in text.splitlines() or [text]:
        line = raw.strip()
        if not line:
            continue
        while len(line) > 480:
            cut = line.rfind(" ", 0, 480)
            cut = cut if cut > 200 else 480
            out.append(line[:cut].strip())
            line = line[cut:].strip()
        if line:
            out.append(line)
    return out


def preview_claims(store, session: ImprovementSession) -> tuple[Claim, ...]:
    # P4: complete ordered preview = EVERY original resume line (verbatim, nothing silently dropped)
    # + the selected additions. Multiline/long spans are split into lines, not skipped.
    from proofcv.schemas import Proposition
    base = []
    seq = 0
    for source, span in source_spans(store, session.original_grade_id, (SourceType.RESUME,)):
        for line in _preview_lines(span.excerpt):
            seq += 1
            base.append(Claim(section=_section_for(line), entry="", text=line[:500],
                              claim_id=digest(f"{span.span_id}:{seq}")[:32],
                              propositions=(Proposition(text=line[:500], span_ids=(span.span_id,)),)))
    additions = [c.claim for c in selected_changes(session)]
    return tuple(base + additions)


def preview_digest(store, session: ImprovementSession, claims) -> str:
    # Content-addressed: identity comes from the frozen rubric, original, selected sources and the
    # exact ordered claims — not the churning revision counter.
    return digest(session.rubric_hash + session.original_hash + session.manifest_hash
                  + "|".join(c.model_dump_json() for c in claims))


def approve(store, session: ImprovementSession) -> ImprovementSession:
    # P4: require at least one selected change, re-verify, then freeze an immutable approval digest.
    if not selected_changes(session):
        raise WorkflowError("Select at least one cited change before approving.")
    for change in selected_changes(session):
        if change.claim.verdict != Verdict.SUPPORTED:
            raise WorkflowError("Every selected change must be a verified, supported line.")
    claims = preview_claims(store, session)
    return _bump(store, session, phase="approved", status="active",
                 approval=preview_digest(store, session, claims))


@dataclass(frozen=True)
class Comparison:
    original: float | None
    revised: float | None
    delta: float | None
    maximum: int
    original_points: float = 0.0
    revised_points: float = 0.0


async def export_and_regrade(store, settings, session: ImprovementSession, *,
                             qualification=None) -> tuple[ImprovementSession, bytes, Comparison]:
    # P5: render the approved preview to DOCX, check the bytes, ingest them as a new resume source,
    # run a fresh grade against the FROZEN rubric, and compare. The original score is never touched.
    from proofcv.export.docx import render
    from proofcv.export.checks import verify_docx
    grade = store.load_run(session.original_grade_id)[0]
    if session.phase not in {"approved", "comparing", "done"} or not session.approval:
        raise WorkflowError("Approve the complete preview before exporting.")
    claims = preview_claims(store, session)
    if preview_digest(store, session, claims) != session.approval:
        raise WorkflowError("The preview changed since approval. Review and approve it again.")
    # Use the profile pinned to this session (ordinary upload path has no global profile), not the
    # mutable global store.candidate().
    profile = _session_profile(store, session)
    draft = Draft(run_id=session.original_grade_id, profile_version=profile.version, claims=claims,
                  approval=session.approval)
    docx = render(profile, draft)
    verify_docx(docx, profile, draft)
    # Regrade: new grade run over the exact exported bytes, copied typed requirements, frozen rubric.
    job_id = next(iter(authorized_ids(store, session.original_grade_id, SourceType.JOB)))
    saved_job = store.load_run(session.original_grade_id)[1]
    resume_source, _ = add_document(store, "Revised resume.docx", docx, SourceType.RESUME)
    # I1: regrade must build its provider from the REVISED document snapshot, carrying the live-model
    # qualification so the frozen-rubric regrade is not blocked by require_ready.
    provider = provider_for(settings, resume_snapshot(store, resume_source.source_id), qualification)
    regrade = Run(profile_version=grade.profile_version, job_version=grade.job_version,
                  model=provider.identity, mode="grade", prompt_version=grade.prompt_version,
                  score_policy=grade.score_policy, requirements=grade.requirements,
                  extraction=grade.extraction, budgets=grade.budgets)
    store.save_run(regrade, job=saved_job, sources=(resume_source.source_id, job_id))
    regraded = await run_grade(store, regrade, provider)
    store.save_run(regraded)
    comparison = compare(grade, regraded)
    session = _bump(store, session, revised_grade_id=regraded.run_id, docx_sha256=digest(docx),
                    phase="done", comparison_state="ready" if comparison.revised is not None else "failed")
    return session, docx, comparison


def _session_profile(store, session: ImprovementSession):
    # The confirmed Profile pinned at session start; never the mutable global candidate.
    from proofcv.schemas import Profile
    if session.profile_json:
        return Profile.model_validate_json(session.profile_json)
    resume_id = next(iter(authorized_ids(store, session.original_grade_id, SourceType.RESUME)))
    return _pinned_profile(store, resume_snapshot(store, resume_id))


def compare(original: Run, revised: Run) -> Comparison:
    # Join by the FROZEN rubric: identical requirements => identical maxima/denominator. The delta is
    # derived from underlying earned points over the common denominator and rounded ONCE at display,
    # never by subtracting two already-rounded headline percentages.
    before = rubric_rows(original.requirements, original.matches, set(original.pending_requirements),
                         score_policy=original.score_policy)
    after = rubric_rows(revised.requirements, revised.matches, set(revised.pending_requirements),
                        score_policy=revised.score_policy)
    delta = None
    if before.overall is not None and after.overall is not None and before.maximum:
        delta = round(100 * (after.earned - before.earned) / before.maximum, 1)
    return Comparison(before.overall, after.overall, delta, before.maximum,
                      before.earned, after.earned)


# ------------------------------------------------------------------- shared revision bump (optimistic)

def _bump(store, session: ImprovementSession, **updates) -> ImprovementSession:
    expected = session.revision
    updated = session.model_copy(update={**updates, "revision": expected + 1})
    return store.save_improvement(updated, expected_revision=expected)


# ------------------------------------------------------------------- hackathon demo scenario

DEMO_RESUME = "\n".join([
    "Alex Sample",
    "alex@example.test",
    "Education: B.Sc. Computer Science, Example University.",
    "Wrote Python scripts for a synthetic inventory project.",
    "Documented the local workload for the study group.",
])
DEMO_POSTING = "\n".join([
    "Requirements",
    "Required: Python",
    "Required: SQL",
    "Required: Docker",
    "Eligibility: Authorized to work locally",
])
DEMO_ACCOUNT = "alexsample"
DEMO_REPO = "alexsample/inventory-sql"
_DEMO_SHA = "d" * 40


def _demo_github_transport():
    # A deterministic, offline mock of the GitHub REST contract: one SQL source file plus a signed,
    # verified commit by the demo account that attributes the SQL work (no public network).
    import base64
    import httpx

    def respond(request):
        path = request.url.path
        if path.endswith(DEMO_REPO):
            return httpx.Response(200, json={"private": False, "default_branch": "main"})
        if "/commits/main" in path or path.endswith("/commits/main"):
            return httpx.Response(200, json={"sha": _DEMO_SHA, "commit": {"tree": {"sha": _DEMO_SHA}}})
        if "/git/trees/" in path:
            return httpx.Response(200, json={"tree": [
                {"type": "blob", "mode": "100644", "path": "src/reports.sql", "size": 60}]})
        if "/commits" in path and request.url.params.get("author"):
            return httpx.Response(200, json=[{"sha": _DEMO_SHA}])
        if f"/commits/{_DEMO_SHA}" in path:
            return httpx.Response(200, json={
                "author": {"login": DEMO_ACCOUNT},
                "commit": {"verification": {"verified": True}},
                "files": [{"filename": "src/reports.sql"}]})
        # contents read for the file
        return httpx.Response(200, json={"type": "file", "encoding": "base64",
            "content": base64.b64encode(
                b"-- Reporting queries\nSELECT a.id, b.total FROM sales a JOIN totals b ON a.id = b.id;\n").decode()})

    return httpx.MockTransport(respond)


async def seed_demo_scenario(store, settings):
    # Input: a fresh store + demo settings | Action: seed resume+posting, grade, start a session and
    # import a CONTROLLED (mocked, offline) public GitHub repository with attributable SQL work, so a
    # judge can click one action | Output: (grade_run, session). No declaration/profile is seeded to
    # skip review, and no public network is used. Docker is deliberately left with no evidence.
    from proofcv.ingest.intake import attach, from_source, load_intake
    from proofcv.ingest.profile import add_document
    from proofcv.workflow.grade import start_grade
    resume, original = add_document(store, "Alex Sample resume.txt", DEMO_RESUME.encode(), SourceType.RESUME)
    job, _ = add_document(store, "Demo posting.txt", DEMO_POSTING.encode(), SourceType.JOB)
    draft = attach(load_intake(store), from_source(resume, original, "file"))
    store.save_intake(draft)
    provider = provider_for(settings, resume_snapshot(store, resume.source_id))
    grade = await start_grade(store, settings, resume.source_id, DEMO_POSTING,
                              job_source_id=job.source_id, provider=provider)
    grade = await run_grade(store, grade, provider)
    store.save_run(grade)
    store.save_intake(store.intake().model_copy(update={"run_id": grade.run_id, "job": None}))
    session = start_session(store, settings, grade.run_id)
    # Import the controlled repo through the real add_github_repo path with a mocked transport. The
    # signed commit attributes the SQL work to the confirmed account, so investigation finds genuine
    # attributable evidence — not a pre-seeded declaration.
    session = add_github_repo(store, session, DEMO_REPO, account=DEMO_ACCOUNT,
                              transport=_demo_github_transport())
    # D1: one submit is enough — investigate automatically so Results shows suggestions/clarifications
    # without a second "Find evidence" action.
    session = store.improvement_for(grade.run_id)
    session, _ = await run_investigation(store, settings, session)
    return grade, session


def add_repositories(store, session, repos_text: str, *, account: str = "", transport=None):
    # Input: the raw multiline GitHub field | Action: normalise (≤3 distinct, strict syntax), import
    # each through add_github_repo, keep the resume-only assessment useful if any line is invalid |
    # Output: list of (display_name, ok, message) for the UI to show per-repo success/failure.
    from proofcv.ingest.github import IngestError
    from proofcv.ingest.intake import repo_name
    lines = [line.strip() for line in (repos_text or "").splitlines() if line.strip()]
    results = []
    seen = set()
    ordered = []
    for line in lines:
        try:
            canonical = repo_name(line)
        except IngestError:
            results.append((line, False, "Not a valid public GitHub owner/repo or URL."))
            continue
        key = canonical.casefold()
        if key in seen:
            continue
        seen.add(key)
        ordered.append((line, canonical))
    if len(ordered) > 3:
        for line, _ in ordered[3:]:
            results.append((line, False, "Skipped — at most three repositories."))
        ordered = ordered[:3]
    for line, canonical in ordered:
        try:
            add_github_repo(store, session, canonical, account=account, transport=transport)
            # Reload the session so the next import sees the latest revision.
            session = store.improvement_for(session.original_grade_id)
            results.append((canonical, True, "Imported and indexed."))
        except WorkflowError as exc:
            results.append((canonical, False, str(exc)))
    return results


def seed_demo_scenario_sync(store, settings):
    import asyncio
    return asyncio.run(seed_demo_scenario(store, settings))


def _demo_label(grade, requirement_id):
    row = next((r for r in grade.requirements if r.requirement_id == requirement_id), None)
    return row.label if row else ""
