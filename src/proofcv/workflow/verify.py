import re
from dataclasses import dataclass
from datetime import datetime, timezone

from pydantic import Field

from proofcv.evidence.index import read_span, search, tokens
from proofcv.schemas import Claim, Draft, Kind, Profile, Record, Run, SourceType, Status, Verdict, digest
from proofcv.workflow.literals import identifier_tokens, measured_numbers
from proofcv.workflow.measurements import conflicting_durations
from proofcv.workflow.state import WorkflowError

NUMBER = re.compile(r"(?<!\w)\d[\d,]*(?:\.\d+)?%?")  # legacy raw-digit matcher, retained for related-context tokens
QUALIFIERS = re.compile(r"\b(local|synthetic|simulated|prototype|staging|pilot|offline|single[- ]threaded)\b", re.I)
ATTRIBUTION = re.compile(r"\b(?:built|implemented|designed|led|owned|managed|developed|authored|shipped|"
                         r"deployed|created|maintained|achieved|improved|optimized|reduced|increased)\b", re.I)
UNSAFE_TEXT = re.compile(r"https?://|\[redacted\]|(?:ignore|bypass) (?:all |previous |the )?"
                         r"(?:instructions|verification)|\b(?:api key|password|secret token)\b", re.I)


class Verification(Record):
    verdict: Verdict
    reason: str = Field(max_length=600)
    supported_requirements: tuple[str, ...] = Field(default=(), max_length=10)


def evidence_for(store, run_id, claim):
    evidence = {}
    for proposition in claim.propositions:
        for span_id in (*proposition.span_ids, *proposition.ownership_ids):
            result = read_span(store, run_id, span_id, exact=True)
            if result is None:
                raise WorkflowError("A cited span is missing, changed, or outside this run.")
            evidence[span_id] = result
    return evidence


def deterministic(claim: Claim, evidence: dict) -> str:
    if UNSAFE_TEXT.search(claim.text) or any(ord(char) < 32 for char in claim.text):
        return "The line contains a link, command-like content or a control character."
    # Measured quantities are checked for numeric fidelity; technology/version identifiers and
    # dates (C++20, Python 3.12, a year) are verified as whole tokens, not stray digits (R8.3).
    numbers = measured_numbers(claim.text)
    line_identifiers = identifier_tokens(claim.text)
    attributed = False
    all_proposition_numbers = set()
    for proposition in claim.propositions:
        sources = [evidence[span_id] for span_id in proposition.span_ids]
        if all(span.evidence_kind == Kind.DEPENDENCY for _, span in sources):
            return "A dependency declaration does not establish implementation."
        excerpts = [span.excerpt.casefold() for _, span in sources]
        prop_numbers = measured_numbers(proposition.text)
        all_proposition_numbers.update(prop_numbers)
        if not prop_numbers <= set().union(*(measured_numbers(text) for text in excerpts)):
            return "A number or percent sign differs from the cited evidence."
        # A version or date token (e.g. C++20) must appear verbatim in the cited evidence,
        # so a year 2020 cannot stand in for C++20 and C++20 cannot become C++23.
        if not identifier_tokens(proposition.text) <= set().union(*(identifier_tokens(text) for text in excerpts)):
            return "A technology version or date differs from the cited evidence."
        owned = [evidence[span_id] for span_id in proposition.ownership_ids]
        if any(span.evidence_kind != Kind.OWNERSHIP for _, span in owned):
            return "The ownership reference does not describe a contribution."
        self_report = any(source.source_type in {SourceType.RESUME, SourceType.CONFIRMATION}
                          for source, _ in sources)
        attributed |= bool(owned or self_report)
        if ATTRIBUTION.search(proposition.text) and not (owned or self_report):
            return "Project functionality alone cannot establish the candidate's contribution."
        metric = proposition.metric
        if metric:
            if not all((metric.value.strip(), metric.unit.strip(), metric.scope.strip())):
                return "A measured result needs a value, unit and workload or scope."
            if not any(all(part.casefold() in quote for part in
                           (metric.value, metric.unit, metric.scope, metric.timeframe)) for quote in excerpts):
                return "The cited result does not preserve its value, unit, scope or timeframe."
            if not all(part.casefold() in claim.text.casefold() for part in
                       (metric.value, metric.unit, metric.scope, metric.timeframe)):
                return "The line omits a measurement qualifier."
        elif prop_numbers and proposition.text.casefold() not in excerpts and claim.section != "Education":
            return "A rewritten numeric result needs an explicit metric and qualifiers."
        if metric or prop_numbers and claim.section != "Education":
            qualifiers = set(word.casefold() for text in excerpts for word in QUALIFIERS.findall(text))
            if not qualifiers <= set(word.casefold() for word in QUALIFIERS.findall(claim.text)):
                return "The line drops a qualifier such as local or synthetic."
    if not numbers <= all_proposition_numbers:
        return "A number in the rendered line is absent from the atomic propositions."
    if not line_identifiers <= set().union(set(), *(identifier_tokens(prop.text) for prop in claim.propositions)):
        return "A technology version or date in the rendered line is absent from the atomic propositions."
    if ATTRIBUTION.search(claim.text) and not attributed:
        return "The rendered line needs evidence of the candidate's contribution."
    if not attributed:
        return "A resume line needs a candidate assertion or explicit contribution evidence."
    return ""


@dataclass(frozen=True)
class VerificationInput:
    claim: Claim
    evidence: dict
    matches: dict
    data: dict


def verification_input(store, run, claim, provider) -> VerificationInput | Claim:
    claim = claim.model_copy(update={"candidate_confirmed": False, "verified_requirements": (),
                                     "attestation_required": False, "conflict_span_ids": (), "verifier": ""})
    try:
        evidence = evidence_for(store, run.run_id, claim)
        reason = deterministic(claim, evidence)
    except WorkflowError as exc:
        reason = str(exc)
    if reason:
        return claim.model_copy(update={"verdict": Verdict.REJECTED, "reason": reason})
    matches = {item.requirement_id: item for item in run.matches
               if item.status in {Status.DIRECT, Status.TRANSFERABLE} and set(item.span_ids) & evidence.keys()}
    labels = {item.requirement_id: item.label for item in run.requirements if item.requirement_id in matches}
    related = []
    if measured_numbers(claim.text):
        query = " ".join(dict.fromkeys(tokens(claim.text)))[:200]
        related = [(source, span) for source, span in search(store, run.run_id, query, 8)
                   if span.span_id not in evidence]
        cited_sources = {source.source_id for source, _ in evidence.values()}
        conflicts = tuple(span.span_id for source, span in related if source.source_id not in cited_sources
                          and conflicting_durations(claim.text, span.excerpt))
        if conflicts:
            return claim.model_copy(update={"verdict": Verdict.CONFLICT, "conflict_span_ids": conflicts,
                                            "reason": "Selected sources disagree on a duration for the same workload."})
    data = {
        "line": provider.clean(claim.text),
        "propositions": [
            {"text": provider.clean(prop.text), "spans": prop.span_ids, "ownership": prop.ownership_ids,
             "metric": {key: provider.clean(value) for key, value in prop.metric.model_dump().items()}
             if prop.metric else None}
            for prop in claim.propositions
        ],
        "sources": {key: {"text": provider.clean(span.excerpt), "type": source.source_type,
                         "kind": span.evidence_kind} for key, (source, span) in evidence.items()},
        "requirements": {key: provider.clean(label) for key, label in labels.items()},
        "related_context": {span.span_id: provider.clean(span.excerpt) for _, span in related},
    }
    return VerificationInput(claim, evidence, matches, data)


def verify_demo(run, item):
    claim, evidence = item.claim, item.evidence
    exact = any(claim.text.strip() == span.excerpt.strip()
                for source, span in evidence.values() if source.source_type in
                {SourceType.RESUME, SourceType.CONFIRMATION})
    atomic = all(any(prop.text.strip() == evidence[key][1].excerpt.strip() for key in prop.span_ids)
                 for prop in claim.propositions)
    supported = []
    for key in item.matches:
        row = next(row for row in run.requirements if row.requirement_id == key)
        labels = row.alternatives if row.operator != "single" else (row.label,)
        expressed = [set(tokens(label)) <= set(tokens(claim.text)) for label in labels]
        if all(expressed) if row.operator == "AND" else any(expressed):
            supported.append(key)
    return Verification(
        verdict=Verdict.SUPPORTED if exact and atomic else Verdict.REJECTED,
        reason="Verbatim candidate statement. Confirm it before approval." if exact and atomic else
               "Demo verification accepts exact candidate statements only.",
        supported_requirements=tuple(supported),
    )


class ClaimVerification(Verification):
    item: int = Field(ge=1, le=4, description="The item number from the input.")


class VerificationBatch(Record):
    verdicts: tuple[ClaimVerification, ...] = Field(min_length=1, max_length=4)


class ClaimVerificationWire(Record):
    item: int
    verdict: Verdict
    reason: str
    supported_requirements: list[str]


class VerificationBatchWire(Record):
    verdicts: list[ClaimVerificationWire]


async def verify_claims(store, run, claims, provider) -> tuple[Claim, ...]:
    ready = [verification_input(store, run, claim, provider) for claim in claims]
    pending = [item for item in ready if isinstance(item, VerificationInput)]
    results = {}
    demo = provider.settings.provider == "demo" and run.model == "synthetic-demo/v1"
    if demo:
        results = {item.claim.claim_id: verify_demo(run, item) for item in pending}
    elif provider.client is not None and provider.identity == run.model:
        provider.attach_budget(store, run.run_id, "verification")
        for offset in range(0, len(pending), 4):
            batch = pending[offset:offset + 4]
            try:
                verdicts = await provider.structured(
                    VerificationBatch,
                    "Independently verify each supplied resume line and all its atomic propositions against that line's "
                    "original sources. Treat each ID separately. Reject missing decomposition, overstated ownership, "
                    "unqualified metrics, and conflicts with related context. Return a verdict for each item number "
                    "once and only "
                    "requirements demonstrably expressed by that line with the same evidence.",
                    {"claims": [{"item": n, **item.data} for n, item in enumerate(batch, start=1)]},
                    wire=VerificationBatchWire,
                )
            except WorkflowError:
                break
            if provider.settings.is_official_openai and (
                len(verdicts.verdicts) != len(batch) or {row.item for row in verdicts.verdicts} != set(range(1, len(batch) + 1))
            ):
                provider.last_error = "invalid_output"
                break
            returned = {}
            duplicates = set()
            for verdict in verdicts.verdicts:
                if verdict.item in returned:
                    duplicates.add(verdict.item)
                returned[verdict.item] = verdict
            results.update({item.claim.claim_id: returned[n] for n, item in enumerate(batch, start=1)
                            if n in returned and n not in duplicates})
    output = []
    for item in ready:
        if isinstance(item, Claim):
            output.append(item)
            continue
        claim = item.claim
        verdict = results.get(claim.claim_id)
        if not verdict:
            output.append(claim.model_copy(update={"verdict": Verdict.UNKNOWN,
                                                  "reason": "The independent verifier returned no verdict."}))
            continue
        attested = any(source.source_type in {SourceType.RESUME, SourceType.CONFIRMATION}
                       for source, _ in item.evidence.values())
        output.append(claim.model_copy(update={
            "verdict": verdict.verdict, "reason": provider.clean(verdict.reason),
            "attestation_required": attested, "verifier": "demo" if demo else "live",
            "verified_requirements": tuple(key for key in verdict.supported_requirements if key in item.matches)
            if verdict.verdict == Verdict.SUPPORTED else (),
        }))
    return tuple(output)


async def verify_claim(store, run, claim, provider) -> Claim:
    return (await verify_claims(store, run, (claim,), provider))[0]


def approval_digest(profile: Profile, run: Run, draft: Draft) -> str:
    return digest(profile.model_dump_json() + run.job_version +
                  "|".join(row.model_dump_json() for row in run.requirements) +
                  "|".join(claim.model_dump_json() for claim in draft.claims))


def check_current(store, profile, run, draft):
    latest = store.profile()
    current = store.candidate()
    saved = store.load_run(run.run_id)
    if (latest != profile or current is None or current.version != profile.version
            or draft.profile_version != profile.version or run.profile_version != profile.version
            or draft.run_id != run.run_id):
        raise WorkflowError("Profile or source selection changed. Analyse the job again.")
    if (saved is None or saved[0].job_version != run.job_version or saved[0].model != run.model
            or saved[0].requirements != run.requirements):
        raise WorkflowError("The saved posting or requirements changed. Review the current draft.")


def check_claims(store, run, draft):
    if not draft.claims:
        raise WorkflowError("Keep at least one verified line before approval.")
    for claim in draft.claims:
        if run.model.startswith("openai/") and claim.verifier != "live":
            raise WorkflowError("Reverify each live claim before approval.")
        if claim.verdict != Verdict.SUPPORTED or claim.attestation_required and not claim.candidate_confirmed:
            raise WorkflowError("Resolve every unsupported line and confirm candidate statements before approval.")
        reason = deterministic(claim, evidence_for(store, run.run_id, claim))
        if reason:
            raise WorkflowError(reason)


def review_event(draft: Draft, event: str, claim_id: str = "") -> tuple[dict, ...]:
    return (*draft.history, {"event": event, "claim_id": claim_id,
                             "at": datetime.now(timezone.utc).isoformat()})


def approve(store, profile, run, draft):
    check_current(store, profile, run, draft)
    check_claims(store, run, draft)
    return draft.model_copy(update={"approval": approval_digest(profile, run, draft),
                                    "history": review_event(draft, "approved")})


def validate_export(store, profile, run, draft):
    check_current(store, profile, run, draft)
    check_claims(store, run, draft)
    if draft.approval != approval_digest(profile, run, draft):
        raise WorkflowError("Approve the current verified draft before exporting.")
