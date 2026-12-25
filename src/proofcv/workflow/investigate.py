import json
from typing import Literal

from langchain_core.messages import AIMessage, ToolMessage
from pydantic import Field, ValidationError

from proofcv.evidence.index import read_span, search, tokens
from proofcv.evidence.tools import span_summary
from proofcv.schemas import Category, Finding, Kind, Ownership, Record, Requirement, SourceType, Status
from proofcv.workflow.measurements import conflicting_durations
from proofcv.workflow.provider import messages


class Assessment(Record):
    findings: dict[str, Finding] = Field(description="Map each exact alternative label to its finding.")


class NumberedAssessment(Record):
    item: int = Field(ge=1, le=4, description="The criterion item number from the input.")
    findings: tuple[Finding, ...] = Field(min_length=1, max_length=8,
                                         description="One finding per alternative in the input order.")


class BatchAssessment(Record):
    criteria: tuple[NumberedAssessment, ...] = Field(min_length=1, max_length=4)


class AssessmentItemWire(Record):
    item: int = Field(description="The criterion item number from the input, starting at 1.")
    alternative: int = Field(description="The alternative's position in that criterion's labels, starting at 1.")
    status: Status
    span_ids: list[str]
    rationale: str
    gap: str
    eligibility: Literal["met", "not met", "unknown"]
    conflict: bool


class AssessmentWire(Record):
    findings: list[AssessmentItemWire]


def native_assessment(parsed, group):
    findings = AssessmentWire.model_validate(parsed).findings
    expected = {(i, j): (row.requirement_id, label)
                for i, row in enumerate(group, start=1) for j, label in enumerate(alternatives(row), start=1)}
    if len(findings) != len(expected) or {(row.item, row.alternative) for row in findings} != expected.keys():
        raise ValueError("The assessment must cover each numbered criterion and alternative exactly once.")
    raw = {row.requirement_id: {"findings": {}} for row in group}
    for entry in findings:
        key, label = expected[entry.item, entry.alternative]
        raw[key]["findings"][label] = Finding(
            **entry.model_dump(exclude={"item", "alternative", "conflict"}),
            ownership=Ownership.CONFLICT if entry.conflict else Ownership.UNKNOWN,
        )
    return raw


def alternatives(requirement: Requirement) -> tuple[str, ...]:
    return requirement.alternatives if requirement.operator != "single" else (requirement.label,)


def unknown(reason: str, *, conflict: bool = False) -> Finding:
    return Finding(status=Status.UNKNOWN, rationale=reason, gap="Review the source or confirm the fact.",
                   ownership=Ownership.CONFLICT if conflict else Ownership.UNKNOWN)


def groups_for(requirements, size=4):
    pending = list(requirements)
    while pending:
        first = pending.pop(0)
        terms = set(tokens(" ".join(alternatives(first))))
        related = sorted(pending, key=lambda row: (-len(terms & set(tokens(" ".join(alternatives(row))))),
                                                   row.category != first.category))
        group = related[:size - 1]
        for row in group:
            pending.remove(row)
        yield (first, *group)


def shortlist(store, run_id, group):
    return {row.requirement_id: [span_summary(source, span) for source, span in
            search(store, run_id, " ".join(alternatives(row)), top_k=2)] for row in group}


def model_messages(group, hits, provider, incomplete):
    outcome = (
        "After an evidence tool result, either request a useful follow-up tool or return the structured assessment. "
        "Return one finding per numbered criterion and numbered alternative, both starting at 1. "
        "Use an empty span_ids array when no evidence is cited. "
        if provider.settings.provider == "openai" and provider.settings.is_official_openai else
        "Use a read-only tool or finish_assessment. Finish with an array containing each criterion item number "
        "once. List the alternative findings in the same order as the input labels. "
    )
    return messages(
        outcome + "Prefer exact implemented behavior and candidate "
        "contribution over keyword mentions. Read exact spans before citing shortlist evidence for personal ownership. "
        "Investigate unclear results using search variants, exact spans, "
        "repo ownership or measurements. When a criterion has only team evidence, search for related candidate work "
        "using alternative terms. For each action name the relevant requirement IDs. Cite only spans "
        "seen for that requirement. "
        "Unknown if evidence is inaccessible, ambiguous or contradictory. Reserve not_found for "
        "completed searches. No eligibility inference from missing evidence.",
        {"criteria": [{"id": row.requirement_id, "item": index, "excerpt": provider.clean(row.excerpt),
                       "category": row.category, "operator": row.operator, "minimum": provider.clean(row.minimum),
                       "labels": [provider.clean(label) for label in alternatives(row)],
                       "local_hits": json.loads(clean_result(hits[row.requirement_id], provider))}
                      for index, row in enumerate(group, start=1)], "incomplete_sources": incomplete},
    )


def demo_turn(state, requirement: Requirement, incomplete: bool) -> AIMessage:
    labels = alternatives(requirement)
    results = [item for message in state["messages"] if isinstance(message, ToolMessage)
               for item in json.loads(message.content)]
    if not state["attempts"]:
        name, args = "search_evidence", {"query": " ".join(labels)[:200]}
    elif not any(item.get("span_id") for item in results) and state["attempts"] == 1:
        name, args = "list_sources", {}
    else:
        findings = {}
        for label in labels:
            words = set(tokens(label))
            rows = [item for item in results if item.get("span_id") and words
                    and words <= set(tokens(item.get("text", "")))]
            personal = [item for item in rows if item.get("kind") in ("user_assertion", "ownership")]
            conflict = next((
                (first["span_id"], second["span_id"]) for first in personal for second in rows
                if first["source_id"] != second["source_id"]
                and conflicting_durations(first["text"], second["text"])
            ), None)
            if conflict:
                findings[label] = unknown("Selected sources disagree on a duration for the same workload.",
                                          conflict=True).model_copy(update={"span_ids": conflict})
            elif personal and requirement.category != Category.ELIGIBILITY:
                findings[label] = Finding(status=Status.DIRECT, span_ids=(personal[0]["span_id"],),
                                          ownership=Ownership.SELF_REPORTED,
                                          rationale="The selected candidate source contains the criterion.",
                                          confidence="limited")
            elif incomplete and not rows:
                findings[label] = unknown("One or more selected sources are unavailable or incomplete.")
            elif rows or requirement.category == Category.ELIGIBILITY:
                findings[label] = unknown("Available evidence does not establish this criterion.")
            else:
                findings[label] = Finding(status=Status.NOT_FOUND, rationale="No matching evidence was found.",
                                          gap="Add evidence if you have it.")
        name, args = "finish_assessment", Assessment(findings=findings).model_dump(mode="json")
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"demo-{state['attempts']}"}])


def validate_assessment(store, run, state, requirement, args, incomplete):
    try:
        assessment = Assessment.model_validate(args)
    except ValidationError:
        return {}
    accepted = {}
    for label in alternatives(requirement):
        finding = assessment.findings.get(label) or unknown("The assessment did not cover this alternative.")
        cited = [read_span(store, run.run_id, span_id) for span_id in finding.span_ids if span_id in state["seen"]]
        if len(cited) != len(finding.span_ids) or any(item is None for item in cited):
            accepted[label] = unknown("The assessment cited evidence outside the observed current snapshot.")
            continue
        if finding.ownership == Ownership.CONFLICT:
            accepted[label] = unknown("Evidence conflicts. Review the original sources.", conflict=True).model_copy(
                update={"span_ids": finding.span_ids},
            )
            continue
        substantive = [item for item in cited if item[1].evidence_kind != Kind.DEPENDENCY]
        personal = [item for item in substantive if item[0].source_type in
                    {SourceType.RESUME, SourceType.CONFIRMATION} or item[1].evidence_kind == Kind.OWNERSHIP]
        positive = finding.status in {Status.DIRECT, Status.TRANSFERABLE} or finding.eligibility != "unknown"
        implementation = any(span.evidence_kind != Kind.OWNERSHIP or source.source_type == SourceType.CONFIRMATION
                             for source, span in substantive)
        if positive and not (personal and implementation):
            status = unknown("The cited source does not establish the candidate's contribution.")
        elif finding.status == Status.NOT_FOUND and incomplete:
            status = unknown("One or more selected sources are unavailable or incomplete.")
        elif finding.status == Status.NOT_FOUND and not state["queries"]:
            status = unknown("The requirement's evidence search was incomplete.")
        else:
            ownership = Ownership.UNKNOWN
            if personal:
                ownership = Ownership.SELF_REPORTED if all(
                    item[0].source_type in {SourceType.RESUME, SourceType.CONFIRMATION} for item in personal
                ) else Ownership.CONFIRMED
            status = finding.model_copy(update={"ownership": ownership})
        accepted[label] = status
    return accepted


def finish_schema():
    return {"type": "function", "function": {
        "name": "finish_assessment", "description": "Record findings for each numbered criterion and its alternatives.",
        "parameters": BatchAssessment.model_json_schema(),
    }}


def targeted_schema(schema, group, *, strict=False):
    function = schema["function"]
    params = function["parameters"]
    targets = {"type": "array", "minItems": 1, "maxItems": len(group),
               "items": {"type": "string", "enum": [row.requirement_id for row in group]}}
    properties = {**params.get("properties", {}), "requirement_ids": targets}
    required = [*params.get("required", []), "requirement_ids"]
    if strict:
        function = {**function, "strict": True}
        for key in properties.keys() - set(required):
            option = {k: v for k, v in properties[key].items() if k != "default"}
            choices = option.get("anyOf", [option])
            if not any(choice.get("type") == "null" for choice in choices):
                choices = [*choices, {"type": "null"}]
            properties[key] = {"anyOf": choices, "description": "Use null for the tool's default."}
        params = {**params, "additionalProperties": False}
        required = list(properties)
    return {**schema, "function": {**function, "parameters": {
        **params, "properties": properties, "required": required,
    }}}


def clean_result(rows: list[dict], provider) -> str:
    keep = {"source_id", "type", "access", "incomplete", "privacy", "span_id", "text", "kind",
            "file_id", "start", "end", "error"}
    return json.dumps([
        {key: provider.clean(value) if key == "text" else value
         for key, value in row.items() if key in keep}
        for row in rows
    ], ensure_ascii=False)
