import json

from langchain_core.messages import AIMessage, ToolMessage
from pydantic import Field, ValidationError

from proofcv.evidence.index import read_span, tokens
from proofcv.schemas import Category, Finding, Kind, Ownership, Record, Requirement, SourceType, Status
from proofcv.workflow.measurements import conflicting_durations
from proofcv.workflow.provider import messages
from proofcv.workflow.state import Investigation


class Assessment(Record):
    findings: dict[str, Finding] = Field(description="Map each exact alternative label to its finding.")


def alternatives(requirement: Requirement) -> tuple[str, ...]:
    return requirement.alternatives if requirement.operator != "single" else (requirement.label,)


def unknown(reason: str, *, conflict: bool = False) -> Finding:
    return Finding(status=Status.UNKNOWN, rationale=reason, gap="Review the source or confirm the fact.",
                   ownership=Ownership.CONFLICT if conflict else Ownership.UNKNOWN)


def model_messages(requirement, provider, incomplete):
    return messages(
        "Use a read-only tool or finish_assessment. Prefer exact implemented behavior and candidate "
        "contribution over keyword mentions. Use search variants, inspect snippets, and check ownership "
        "or measurement when relevant. Cite only observed IDs. Assess each alternative independently. "
        "Unknown if evidence is inaccessible, ambiguous or contradictory. Reserve not_found for "
        "completed searches. No eligibility inference from missing evidence.",
        {"requirement": {**requirement.model_dump(mode="json"), "excerpt": provider.clean(requirement.excerpt),
                         "label": provider.clean(requirement.label), "minimum": provider.clean(requirement.minimum),
                         "alternatives": [provider.clean(label) for label in requirement.alternatives]},
         "labels": [provider.clean(label) for label in alternatives(requirement)],
         "incomplete_sources": incomplete},
    )


def demo_turn(state: Investigation, requirement: Requirement, incomplete: bool) -> AIMessage:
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
            elif rows or incomplete or requirement.category == Category.ELIGIBILITY:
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
        if ((positive and not (personal and implementation))
                or (finding.status == Status.NOT_FOUND and (incomplete or not state["queries"]))):
            status = unknown("The source does not establish candidate contribution, or the search was incomplete.")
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
        "name": "finish_assessment", "description": "Record one structured finding per criterion alternative.",
        "parameters": Assessment.model_json_schema(),
    }}


def clean_result(rows: list[dict], provider) -> str:
    keep = {"source_id", "type", "access", "incomplete", "privacy", "span_id", "text", "kind",
            "file_id", "start", "end", "error"}
    return json.dumps([
        {key: provider.clean(value) if key == "text" else value
         for key, value in row.items() if key in keep}
        for row in rows
    ], ensure_ascii=False)
