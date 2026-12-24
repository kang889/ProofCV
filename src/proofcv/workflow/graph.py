import asyncio
from time import monotonic

from langchain_core.messages import ToolMessage
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from proofcv.evidence import mcp_client
from proofcv.evidence.index import authorized_sources
from proofcv.schemas import Match, Run, SourceType, Status
from proofcv.workflow.investigate import (
    alternatives, clean_result, demo_turn, finish_schema, model_messages, unknown, validate_assessment,
)
from proofcv.workflow.state import Investigation, WorkflowError

FACTORS = {Status.DIRECT: 1, Status.TRANSFERABLE: 0.5, Status.UNKNOWN: 0, Status.NOT_FOUND: 0}


def combine(requirement, findings):
    group = tuple(findings.values())
    pick = min if requirement.operator == "AND" else max
    chosen = pick(group, key=lambda item: (FACTORS[item.status], item.status == Status.UNKNOWN))
    if requirement.operator == "AND" and any(item.status == Status.UNKNOWN for item in group):
        if all(item.status != Status.NOT_FOUND for item in group):
            chosen = next(item for item in group if item.status == Status.UNKNOWN)
    active = group if requirement.operator == "AND" else (chosen,)
    eligibility = chosen.eligibility
    if requirement.operator == "AND":
        eligibility = ("not met" if any(x.eligibility == "not met" for x in group) else
                       "met" if all(x.eligibility == "met" for x in group) else "unknown")
    elif requirement.operator == "OR":
        eligibility = ("met" if any(x.eligibility == "met" for x in group) else
                       "not met" if all(x.eligibility == "not met" for x in group) else "unknown")
    return Match(requirement_id=requirement.requirement_id, alternatives=findings,
                 **chosen.model_dump(exclude={"span_ids", "eligibility"}),
                 eligibility=eligibility,
                 span_ids=tuple(dict.fromkeys(s for item in active for s in item.span_ids))[:8])


def investigation_graph(store, run, provider, session, schemas, deadline, incomplete, on_progress):
    settings = provider.settings
    allowed = {item["function"]["name"] for item in schemas}

    def current(state):
        return state["requirements"][state["position"]]

    def start_requirement(state):
        return {"messages": model_messages(current(state), provider, incomplete), "seen": [], "queries": [],
                "attempts": 0, "findings": {}, "reply": None, "stop_reason": ""}

    async def decide(state):
        if monotonic() >= deadline:
            return {"stop_reason": "wall_time_limit"}
        requirement = current(state)
        if provider.client:
            try:
                async with asyncio.timeout_at(deadline):
                    reply = await provider.turn([*schemas, finish_schema()], state["messages"])
            except Exception:
                return {"stop_reason": "model_unavailable"}
        else:
            reply = demo_turn(state, requirement, incomplete)
        calls = reply.tool_calls
        if len(calls) != 1:
            return {"stop_reason": "invalid_model_action"}
        action = calls[0]
        if action["name"] == "finish_assessment":
            findings = validate_assessment(store, run, state, requirement, action["args"], incomplete)
            return {"findings": findings, "stop_reason": "assessed" if findings else "invalid_assessment"}
        if action["name"] not in allowed:
            return {"stop_reason": "unauthorized_tool"}
        if state["attempts"] >= settings.per_requirement or len(state["trace"]) - state["position"] >= settings.per_job:
            return {"stop_reason": "tool_budget"}
        return {"reply": reply}

    async def use_tool(state):
        reply = state["reply"]
        tool = reply.tool_calls[0]
        name, args = tool["name"], tool["args"]
        try:
            async with asyncio.timeout_at(deadline):
                rows = await mcp_client.call(session, name, args)
        except Exception:
            return {"stop_reason": "transport_unavailable", "trace": [*state["trace"], {
                "requirement_id": current(state).requirement_id, "action": name, "error": "transport_unavailable",
            }]}
        seen = [str(item["span_id"]) for item in rows if "span_id" in item]
        query = args.get("query") if name == "search_evidence" else None
        return {
            "attempts": state["attempts"] + 1,
            "seen": list(dict.fromkeys([*state["seen"], *seen])),
            "queries": [*state["queries"], provider.clean(query)] if isinstance(query, str) else state["queries"],
            "messages": [*state["messages"], reply, ToolMessage(content=clean_result(rows, provider),
                                                               tool_call_id=tool["id"])],
            "trace": [*state["trace"], {"requirement_id": current(state).requirement_id, "action": name,
                                       "span_ids": seen, "error": next((row["error"] for row in rows
                                                                       if "error" in row), None)}],
        }

    async def record(state):
        requirement = current(state)
        reason = state["stop_reason"]
        findings = state["findings"] or {label: unknown(reason.replace("_", " ").capitalize() + ".")
                                         for label in alternatives(requirement)}
        if on_progress:
            on_progress(state["position"] + 1, len(state["requirements"]))
        return {"position": state["position"] + 1, "matches": [*state["matches"], combine(requirement, findings)],
                "trace": [*state["trace"], {"requirement_id": requirement.requirement_id, "stop": reason,
                                           "queries_tried": len(state["queries"])}]}

    return (StateGraph(Investigation)
            .add_node("prepare", start_requirement).add_node("decide", decide)
            .add_node("tool", use_tool).add_node("record", record)
            .add_edge(START, "prepare").add_edge("prepare", "decide")
            .add_conditional_edges("decide", lambda state: "record" if state["stop_reason"] else "tool",
                                   ["record", "tool"])
            .add_conditional_edges("tool", lambda state: "record" if state["stop_reason"] else "decide",
                                   ["record", "decide"])
            .add_conditional_edges("record", lambda state: END if state["position"] == len(state["requirements"])
                                   else "prepare", [END, "prepare"])
            .compile())


async def investigate(store, run: Run, provider, on_progress=None) -> Run:
    profile = store.profile()
    if profile is None or profile.version != run.profile_version:
        raise WorkflowError("The profile changed. Extract requirements again against the current sources.")
    if not run.requirements or not all(row.user_reviewed for row in run.requirements):
        raise WorkflowError("Confirm the extracted requirements before investigating.")
    if run.model != provider.identity:
        raise WorkflowError("The provider changed. Extract requirements again.")
    started = monotonic()
    deadline = started + provider.settings.wall_seconds
    sources = authorized_sources(store, run.run_id)
    incomplete = any(s.notice or s.access_state != "ok" for s in sources
                     if s.source_type not in {SourceType.JOB, SourceType.REFERENCE})
    async with mcp_client.connect(store, run.run_id) as (session, schemas):
        graph = investigation_graph(store, run, provider, session, schemas, deadline, incomplete, on_progress)
        with tracing_context(enabled=False):
            result = await graph.ainvoke(
                {"requirements": run.requirements, "position": 0, "matches": [], "trace": []},
                config={"recursion_limit": 400},
            )
    return run.model_copy(update={
        "matches": tuple(result["matches"]), "trace": tuple(result["trace"]), "status": "investigated",
        "budgets": {"per_requirement": provider.settings.per_requirement, "per_job": provider.settings.per_job,
                    "wall_seconds": provider.settings.wall_seconds,
                    "max_output_tokens_per_call": provider.settings.max_output_tokens},
        "usage": {**run.usage, "investigation": {**provider.usage(), "seconds": round(monotonic() - started, 3),
                  "tool_calls": sum("action" in item for item in result["trace"])}},
    })
