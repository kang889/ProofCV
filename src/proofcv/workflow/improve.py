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
    Claim, Draft, GapDecision, GapState, ImprovementSession, ProposedChange, Requirement,
    ReviewChoice, Run, SourceType, Status, Verdict, digest, new_id,
)
from proofcv.workflow.grade import authorized_ids, resume_snapshot, run_grade
from proofcv.workflow.investigate import alternatives
from proofcv.workflow.scoring import rubric_rows
from proofcv.workflow.service import provider_for
from proofcv.workflow.state import WorkflowError
from proofcv.workflow.verify import verify_claims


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
        gaps=initial_gaps(store, grade),
    )
    return store.create_improvement(session)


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

def add_portfolio_text(store, session: ImprovementSession, title: str, text: str) -> ImprovementSession:
    # Input: a pasted portfolio/evidence text | Action: ingest it as a local evidence source and
    # authorise it for the evidence run only | Output: session with a bumped manifest + revision.
    if not text.strip() or len(text) > 40_000:
        raise WorkflowError("Paste between 1 and 40,000 characters of evidence text.")
    source, _ = add_document(store, title or "Portfolio.txt", text.encode(), SourceType.PORTFOLIO)
    _authorise_evidence(store, session.evidence_run_id, source.source_id)
    ids = tuple(store.run_source_ids(session.evidence_run_id))
    return _bump(store, session, manifest_hash=manifest_hash(ids))


def add_confirmation(store, session: ImprovementSession, requirement_id: str, answer: str) -> ImprovementSession:
    # P3: store a candidate answer as a dated CONFIRMATION source scoped to that gap, then record it.
    if not answer.strip() or len(answer) > 2_000:
        raise WorkflowError("Enter a short, specific answer (1–2,000 characters).")
    source, _ = add_document(store, f"Confirmation {requirement_id[:8]}.txt",
                             answer.encode(), SourceType.CONFIRMATION)
    _authorise_evidence(store, session.evidence_run_id, source.source_id)
    span_ids = tuple(span.span_id for _, span in
                     source_spans(store, session.evidence_run_id, (SourceType.CONFIRMATION,))
                     if span.source_id == source.source_id)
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


async def investigate_gap(store, settings, session: ImprovementSession, requirement_id: str) -> ImprovementSession:
    # Input: session + the requirement to investigate | Action: run a scoped MCP-backed search over
    # the pinned evidence, classify the outcome, and record a GapDecision | Output: updated session.
    saved = store.load_run(session.evidence_run_id)
    if saved is None:
        raise WorkflowError("The evidence run is missing. Restart the improvement session.")
    evidence_run = saved[0]
    requirement = next((r for r in evidence_run.requirements if r.requirement_id == requirement_id), None)
    if requirement is None:
        raise WorkflowError("That requirement is not part of this assessment.")
    snapshot = resume_snapshot(store, next(iter(authorized_ids(store, session.original_grade_id, SourceType.RESUME))))
    provider = provider_for(settings, snapshot)
    if provider.identity != session.model:
        raise WorkflowError("The configured model changed. Start a new improvement session.")
    decision = await _search_gap(store, settings, session, evidence_run, requirement, provider)
    gaps = tuple(decision if g.requirement_id == requirement_id else g for g in session.gaps)
    return _bump(store, session, gaps=gaps, active_requirement_id="", phase="investigating")


async def _search_gap(store, settings, session, evidence_run, requirement, provider) -> GapDecision:
    # Deterministic shortlist first (the real index); optionally one model-directed MCP call.
    observed: list[dict] = []
    checked = True
    # The pinned evidence sources, resume excluded from "new evidence" (resume can only strengthen wording).
    terms = " ".join(alternatives(requirement))
    try:
        async with mcp_client.connect(store, evidence_run.run_id, improve=True) as (session_mcp, _):
            hits = await mcp_client.call(session_mcp, "search_evidence",
                                         {"query": terms[:200], "top_k": 6})
            observed = [h for h in hits if "span_id" in h]
    except (OSError, TimeoutError, ExceptionGroup, ValueError):
        return GapDecision(requirement_id=requirement.requirement_id, state=GapState.BLOCKED,
                           reason="The evidence service was unavailable.", checked=False,
                           revision=session.revision + 1)
    # Classify evidence against the gap. Portfolio/support/repo = candidate-attributable context;
    # confirmation = declaration; a bare dependency never proves implementation.
    attributable = [h for h in observed
                    if h.get("kind") in ("project", "ownership", "measurement", "user_assertion")
                    and h.get("type") in ("portfolio", "document", "repo", "user_confirmation", "resume")]
    labels = set(_tok(terms))
    strong = [h for h in attributable if labels and labels <= set(_tok(h.get("text", "")))]
    related = [h for h in attributable if h not in strong]
    if strong:
        state, reason = GapState.SUPPORTED, "Evidence in the selected sources supports this requirement."
        refs = tuple(h["span_id"] for h in strong)[:8]
        return GapDecision(requirement_id=requirement.requirement_id, state=state, refs=refs,
                           reason=reason, checked=checked, revision=session.revision + 1)
    if related:
        team = any(h.get("type") == "repo" and h.get("kind") != "ownership" for h in related)
        if team:
            return GapDecision(requirement_id=requirement.requirement_id, state=GapState.ASK,
                               refs=tuple(h["span_id"] for h in related)[:8], checked=checked,
                               reason="The selected evidence shows team activity, not a personal contribution.",
                               question=f"Which part of “{requirement.label}” did you personally build or test?",
                               revision=session.revision + 1)
        return GapDecision(requirement_id=requirement.requirement_id, state=GapState.RELATED,
                           refs=tuple(h["span_id"] for h in related)[:8], checked=checked,
                           reason="Only related evidence was found. It does not fully demonstrate this requirement.",
                           next_action=practice_task(requirement), revision=session.revision + 1)
    return GapDecision(requirement_id=requirement.requirement_id, state=GapState.NONE_FOUND,
                       reason="Not shown in the sources checked.", checked=checked,
                       next_action=practice_task(requirement), revision=session.revision + 1)


def _tok(text: str) -> list[str]:
    from proofcv.evidence.index import tokens
    return tokens(text)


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

async def propose_change(store, settings, session: ImprovementSession, requirement_id: str) -> ImprovementSession:
    # Input: a SUPPORTED/CONFIRMED gap | Action: draft one minimal cited resume line from the exact
    # cited evidence, independently verify it, keep it only if supported | Output: updated session.
    gap = next((g for g in session.gaps if g.requirement_id == requirement_id), None)
    if gap is None or gap.state not in {GapState.SUPPORTED, GapState.CONFIRMED}:
        raise WorkflowError("Investigate and support this gap before proposing a change.")
    evidence_run = store.load_run(session.evidence_run_id)[0]
    requirement = next(r for r in evidence_run.requirements if r.requirement_id == requirement_id)
    provider = provider_for(settings, resume_snapshot(
        store, next(iter(authorized_ids(store, session.original_grade_id, SourceType.RESUME)))))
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


# ------------------------------------------------------------------- P4/P5: preview, approve, export

def selected_changes(session: ImprovementSession) -> tuple[ProposedChange, ...]:
    return tuple(c for c in session.changes if c.choice in {ReviewChoice.SELECTED, ReviewChoice.EDITED})


def preview_claims(store, session: ImprovementSession) -> tuple[Claim, ...]:
    # P4: complete ordered preview = original resume blocks (as claims) + selected additions.
    resume_id = next(iter(authorized_ids(store, session.original_grade_id, SourceType.RESUME)))
    from proofcv.schemas import Proposition
    base = []
    for source, span in source_spans(store, session.original_grade_id, (SourceType.RESUME,)):
        text = span.excerpt.strip()
        if not text or "\n" in text or len(text) > 500:
            continue
        section = "Education" if "degree" in text.casefold() or "university" in text.casefold() else "Experience"
        base.append(Claim(section=section, entry="", text=text[:500], claim_id=digest(span.span_id)[:32],
                          propositions=(Proposition(text=text[:500], span_ids=(span.span_id,)),)))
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


async def export_and_regrade(store, settings, session: ImprovementSession) -> tuple[ImprovementSession, bytes, Comparison]:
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
    profile = store.candidate()
    if profile is None:
        raise WorkflowError("Confirm your profile before exporting.")
    draft = Draft(run_id=session.original_grade_id, profile_version=profile.version, claims=claims,
                  approval=session.approval)
    docx = render(profile, draft)
    verify_docx(docx, profile, draft)
    # Regrade: new grade run over the exact exported bytes, copied typed requirements, frozen rubric.
    job_id = next(iter(authorized_ids(store, session.original_grade_id, SourceType.JOB)))
    saved_job = store.load_run(session.original_grade_id)[1]
    resume_source, _ = add_document(store, "Revised resume.docx", docx, SourceType.RESUME)
    provider = provider_for(settings, resume_snapshot(store, resume_source.source_id))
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


def compare(original: Run, revised: Run) -> Comparison:
    # Join by frozen rubric: identical requirements, so identical maxima and denominator.
    before = rubric_rows(original.requirements, original.matches, set(original.pending_requirements),
                         score_policy=original.score_policy)
    after = rubric_rows(revised.requirements, revised.matches, set(revised.pending_requirements),
                        score_policy=revised.score_policy)
    delta = (round(after.overall - before.overall, 1)
             if before.overall is not None and after.overall is not None else None)
    return Comparison(before.overall, after.overall, delta, before.maximum)


# ------------------------------------------------------------------- shared revision bump (optimistic)

def _bump(store, session: ImprovementSession, **updates) -> ImprovementSession:
    expected = session.revision
    updated = session.model_copy(update={**updates, "revision": expected + 1})
    return store.save_improvement(updated, expected_revision=expected)
