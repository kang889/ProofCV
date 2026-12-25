from time import monotonic

from pydantic import Field

from proofcv.evidence.index import read_span, search
from proofcv.schemas import Claim, Draft, Proposition, Record, ResumeLine, Run, SourceType, Status, Verdict, new_id
from proofcv.workflow.state import WorkflowError
from proofcv.workflow.verify import review_event, verify_claim, verify_claims


class Proposal(Record):
    lines: tuple[ResumeLine, ...] = Field(max_length=12)


def draft_context(store, run):
    selected = {}
    for requirement in run.requirements:
        match = next((item for item in run.matches if item.requirement_id == requirement.requirement_id), None)
        if match and match.status in {Status.DIRECT, Status.TRANSFERABLE}:
            for key in match.span_ids:
                if item := read_span(store, run.run_id, key):
                    selected[key] = item
    near = search(store, run.run_id, "education degree experience employment university project skills",
                  source_types=(SourceType.RESUME, SourceType.CONFIRMATION))
    for item in near:
        selected.setdefault(item[1].span_id, item)
    return dict(list(selected.items())[:24])


def demo_proposal(context, provider) -> Proposal:
    lines = []
    for key, (source, span) in context.items():
        text = span.excerpt.strip()
        if (source.source_type in {SourceType.RESUME, SourceType.CONFIRMATION} and provider.clean(text) == text
                and 18 <= len(text) <= 220 and "\n" not in text):
            section = "Education" if "degree" in text.casefold() else "Projects"
            lines.append(ResumeLine(section=section, text=text, propositions=(Proposition(text=text,
                                                                                         span_ids=(key,)),)))
        if len(lines) == 3:
            break
    return Proposal(lines=tuple(lines))


async def generate(store, run: Run, provider) -> tuple[Run, Draft]:
    profile = store.candidate()
    if run.status != "investigated" or profile is None or profile.version != run.profile_version:
        raise WorkflowError("Investigate this job using the current profile before drafting.")
    if run.model != provider.identity:
        raise WorkflowError("The provider changed. Analyse the job again.")
    provider.require_ready()
    if provider.settings.provider == "openai" and not any(
        item.status in {Status.DIRECT, Status.TRANSFERABLE} for item in run.matches
    ):
        raise WorkflowError("Find at least one supported requirement before generating a live resume draft.")
    started = monotonic()
    context = draft_context(store, run)
    clean = {key: {"text": provider.clean(span.excerpt[:1400]), "kind": span.evidence_kind,
                   "source_type": source.source_type} for key, (source, span) in context.items()}
    data = {"requirements": {row.requirement_id: provider.clean(row.label) for row in run.requirements},
            "sources": clean}
    instructions = (
        "Write a concise early-career resume with no more than three lines in each standard section. "
        "Each line needs a full atomic decomposition and exact supplied citation IDs. Cite relevant "
        "ownership evidence. Do not infer personal contribution from a repo, include private URLs, "
        "invent role or degree names, or generalize local metrics. Leave unsupported facts out."
    )
    if provider.settings.provider == "openai":
        provider.attach_budget(store, run.run_id, "drafting")
        proposed = await provider.structured(Proposal, instructions, data) if clean else Proposal(lines=())
    else:
        proposed = demo_proposal(context, provider)
    claims = []
    per_section = {}
    for line in proposed.lines:
        used = per_section.get(line.section, 0)
        if used < 3 and line.text not in {item.text for item in claims}:
            per_section[line.section] = used + 1
            claims.append(Claim(**line.model_dump(), claim_id=new_id()))
    claims = list(await verify_claims(store, run, claims, provider))

    if provider.client:
        repairs = 0
        for position, failed in enumerate(claims):
            if repairs >= 2:
                break
            if failed.verdict in {Verdict.PARTIAL, Verdict.REJECTED}:
                repairs += 1
                try:
                    provider.attach_budget(store, run.run_id, "repair")
                    repair = await provider.structured(ResumeLine, instructions + " Repair this one line.",
                                                       {**data, "line": provider.clean(failed.text),
                                                        "reason": provider.clean(failed.reason)})
                except Exception:
                    continue
                repair = repair.model_copy(update={"section": failed.section})
                revised = await verify_claim(store, run, Claim(**repair.model_dump(), claim_id=failed.claim_id), provider)
                if revised.verdict == Verdict.SUPPORTED:
                    claims[position] = revised
    draft = Draft(run_id=run.run_id, profile_version=run.profile_version, claims=tuple(claims))
    draft = draft.model_copy(update={"history": review_event(draft, "draft_verified")})
    return run.model_copy(update={"status": "review", "usage": {**run.usage, "drafting": {
        **provider.usage(), "seconds": round(monotonic() - started, 3),
    }}}), draft


async def revise(store, run, draft, claim_id, text: str | None, provider) -> Draft:
    if provider.identity != run.model:
        raise WorkflowError("The provider changed. Analyse the job again.")
    claims = list(draft.claims)
    position = next((i for i, item in enumerate(claims) if item.claim_id == claim_id), None)
    if position is None:
        raise WorkflowError("This line is no longer in the draft.")
    claim = claims[position]
    if text is None:
        del claims[position]
        action = "removed"
    else:
        ids = tuple(dict.fromkeys(key for prop in claim.propositions for key in prop.span_ids))[:8]
        ownership = tuple(dict.fromkeys(key for prop in claim.propositions for key in prop.ownership_ids))[:4]
        if provider.settings.provider == "openai":
            try:
                provider.attach_budget(store, run.run_id, "editing")
                revised = await provider.structured(
                    ResumeLine,
                    "Decompose the exact edited resume line into atomic propositions without rewriting it. "
                    "Use only supplied citation IDs, preserve metric value, unit, scope and timeframe.",
                    {"text": provider.clean(text), "section": claim.section, "sources": [
                        {"span_id": key, "text": provider.clean(span.excerpt), "kind": span.evidence_kind}
                        for key in (*ids, *ownership) if (item := read_span(store, run.run_id, key))
                        for span in (item[1],)
                    ]},
                )
                propositions = revised.propositions
            except Exception:
                claims[position] = claim.model_copy(update={
                    "text": text, "verdict": Verdict.UNKNOWN, "verifier": "", "candidate_confirmed": False,
                    "verified_requirements": (), "reason": "Live re-verification is unavailable.",
                })
                return draft.model_copy(update={"claims": tuple(claims), "approval": "",
                                                "history": review_event(draft, "edit_unverified", claim_id)})
        else:
            propositions = (Proposition(text=text, span_ids=ids, ownership_ids=ownership),)
        candidate = Claim(claim_id=claim_id, section=claim.section, text=text, propositions=propositions)
        claims[position] = await verify_claim(store, run, candidate, provider)
        action = "edited_and_reverified"
    return draft.model_copy(update={"claims": tuple(claims), "approval": "",
                                    "history": review_event(draft, action, claim_id)})


def attest(draft: Draft, claim_id: str) -> Draft:
    if not any(claim.claim_id == claim_id and claim.verdict == Verdict.SUPPORTED
               and claim.attestation_required for claim in draft.claims):
        raise WorkflowError("Only supported candidate statements can be confirmed.")
    claims = tuple(claim.model_copy(update={"candidate_confirmed": True})
                   if claim.claim_id == claim_id else claim for claim in draft.claims)
    return draft.model_copy(update={"claims": claims, "approval": "",
                                    "history": review_event(draft, "candidate_confirmed", claim_id)})
