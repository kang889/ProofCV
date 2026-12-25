from time import monotonic
from typing import Literal

from pydantic import Field

from proofcv.evidence.index import read_span, source_spans
from proofcv.schemas import Claim, Draft, Proposition, Record, ResumeLine, Run, SourceType, Status, Verdict, new_id
from proofcv.workflow.state import WorkflowError
from proofcv.workflow.verify import review_event, verify_claim, verify_claims


class Proposal(Record):
    # R8.4: a complete multi-entry resume (several entries per section, <=3 bullets each) needs
    # more than 12 lines. Cap generously; the per-entry limit and one-page export check bound length.
    lines: tuple[ResumeLine, ...] = Field(max_length=40)


class MetricWire(Record):
    value: str
    unit: str
    scope: str
    timeframe: str


class PropositionWire(Record):
    text: str
    span_ids: list[str] = Field(min_length=1, description="Exact supplied source IDs relevant to this proposition.")
    ownership_ids: list[str] = Field(description="Only IDs with kind ownership. Use [] for ordinary resume statements.")
    metric: MetricWire | None = Field(description="Null unless the proposition states a measured result.")


class ResumeLineWire(Record):
    section: Literal["Education", "Experience", "Projects", "Technical Skills"]
    entry: str = Field(description="The specific entry this bullet belongs to: degree+institution, "
                                   "role+employer, or project name. Empty for a plain Technical Skills line.")
    text: str
    propositions: list[PropositionWire]


class ProposalWire(Record):
    lines: list[ResumeLineWire]


class EditDecomposition(Record):
    propositions: tuple[Proposition, ...] = Field(min_length=1, max_length=6)


class EditDecompositionWire(Record):
    propositions: list[PropositionWire] = Field(min_length=1, max_length=6)


def draft_context(store, run):
    selected = {}
    for requirement in run.requirements:
        match = next((item for item in run.matches if item.requirement_id == requirement.requirement_id), None)
        if match and match.status in {Status.DIRECT, Status.TRANSFERABLE}:
            for key in match.span_ids:
                if item := read_span(store, run.run_id, key):
                    selected[key] = item
    # R8.4: include the candidate's own resume/confirmation spans so education, experience,
    # project and skills entries all reach the draft. No arbitrary 24-span truncation of the
    # mandatory candidate structure; the master document size is the natural bound.
    for item in source_spans(store, run.run_id, (SourceType.RESUME, SourceType.CONFIRMATION)):
        selected.setdefault(item[1].span_id, item)
    return selected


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
        "Write a complete, concise early-career resume covering every section the candidate's sources "
        "support: Education, Experience, Projects and Technical Skills. Represent each distinct entry "
        "(each degree, each role or employer, each named project) and set the 'entry' field to that "
        "entry's heading so bullets group under it. Give at most three bullets per entry, chosen for "
        "relevance and verified strength; do not drop a whole entry or section to stay short. "
        "Each line needs a full atomic decomposition. Copy exact source keys into span_ids. "
        "Put candidate resume statements in span_ids. Leave ownership_ids empty unless citing a separate source "
        "with kind ownership. Do not infer personal contribution from a repo, include private URLs, "
        "invent role or degree names, dates or employers, or generalize local metrics. Leave unsupported facts out. "
        "Keep source qualifiers such as synthetic, local, class project and team. "
        "Prefer a short exact candidate statement when it already addresses a requirement. "
        "Use null for a proposition's metric when there is no measurement."
    )
    if provider.settings.provider == "openai":
        provider.attach_budget(store, run.run_id, "drafting")
        proposed = await provider.structured(Proposal, instructions, data, wire=ProposalWire) if clean else Proposal(lines=())
    else:
        proposed = demo_proposal(context, provider)
    claims = []
    # R8.4: limit bullets per ENTRY (section + entry heading), not per section, so a resume with
    # several roles/projects keeps all of them instead of losing entire entries to a per-section cap.
    per_entry = {}
    for line in proposed.lines:
        bucket = (line.section, line.entry.strip().casefold())
        used = per_entry.get(bucket, 0)
        if used < 3 and line.text not in {item.text for item in claims}:
            per_entry[bucket] = used + 1
            claims.append(Claim(**line.model_dump(), claim_id=new_id()))
    claims = list(await verify_claims(store, run, claims, provider))

    if provider.client:
        repairs = 0
        for position, failed in enumerate(claims):
            if repairs >= 2:
                break
            if failed.verdict in {Verdict.PARTIAL, Verdict.REJECTED} or (
                failed.verdict == Verdict.UNKNOWN and failed.verifier == "live"
            ):
                repairs += 1
                try:
                    provider.attach_budget(store, run.run_id, "repair")
                    repair = await provider.structured(ResumeLine, instructions + (
                        " Repair this line. If the revised wording is uncertain, copy a relevant statement "
                        "exactly from the candidate's own source."
                    ),
                                                       {**data, "line": provider.clean(failed.text),
                                                        "reason": provider.clean(failed.reason)}, wire=ResumeLineWire)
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
                    EditDecomposition,
                    "Extract every factual assertion in the edited line as an atomic proposition. "
                    "Keep unsupported assertions in the decomposition so the independent verifier can reject them. "
                    "For each proposition, cite the most relevant supplied span_id values as context for verification. "
                    "Citing context does not mean it supports the proposition. "
                    "Leave ownership_ids empty unless using a separate source with kind ownership. "
                    "Use metric null when there is no measured result. Preserve stated quantities and qualifiers.",
                    {"edited_line": provider.clean(text), "sources": [
                        {"span_id": key, "text": provider.clean(span.excerpt), "kind": span.evidence_kind}
                        for key in (*ids, *ownership) if (item := read_span(store, run.run_id, key))
                        for span in (item[1],)
                    ]}, wire=EditDecompositionWire,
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
