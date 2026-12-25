import asyncio
import re
from contextlib import AsyncExitStack
from time import monotonic

from langchain_core.messages import HumanMessage, ToolMessage
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context

from proofcv.evidence import mcp_client
from proofcv.evidence.index import authorized_sources
from proofcv.schemas import Match, Run, SourceType, Status
from proofcv.workflow import budget
from proofcv.workflow.investigate import (
    AssessmentWire, BatchAssessment, alternatives, clean_result, demo_turn, finish_schema, groups_for,
    model_messages, native_assessment, shortlist, targeted_schema, unknown, validate_assessment,
)
from proofcv.workflow.provider import ProviderError
from proofcv.workflow.state import Investigation, WorkflowError

FACTORS = {Status.DIRECT: 1, Status.TRANSFERABLE: 0.5, Status.UNKNOWN: 0, Status.NOT_FOUND: 0}

# Max model turns spent exploring one group before a final assessment is forced (R7.2):
# the first tool decision plus up to two adaptive follow-ups, keeping one slot for the final.
EXPLORATION_QUOTA = 3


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


STOP_REASONS = {
    "timeout": "The model provider timed out.",
    "connection": "The model provider was unreachable.",
    "rate_limit": "The model provider rate-limited this request.",
    "authentication": "The model provider rejected the API key.",
    "model_unavailable": "The configured model is unavailable.",
    "model_budget": "The run reached its model-call budget.",
    "tool_budget": "The run reached an evidence tool limit.",
    "transport_unavailable": "The local evidence service was unavailable.",
    "wall_time_limit": "The investigation reached its time limit.",
    "invalid_assessment": "The model did not return an assessment for this criterion.",
    "invalid_model_action": "The model returned an invalid evidence action.",
    "routing_mismatch": "OpenRouter returned a different model. Test the configured model again.",
    "access": "The model provider denied access to this request.",
    "paid_budget": "The next request would exceed the approved synthetic test allowance.",
    "output_limit": "The model reached the output-token limit.",
    "incomplete_output": "The provider returned an incomplete response.",
    "invalid_schema": "The provider rejected the strict response or tool schema.",
    "invalid_request": "The provider rejected the configured Responses API request.",
    "refusal": "The provider declined to complete the requested response.",
    "quota": "The OpenAI project has insufficient quota for this request.",
    "interrupted": "This criterion was saved before its investigation finished.",
}
RECOVERABLE = {"timeout", "connection", "rate_limit", "transport_unavailable", "wall_time_limit",
               "invalid_assessment", "invalid_model_action", "invalid_output", "model_unavailable", "model_budget",
               "routing_mismatch", "access", "authentication", "unqualified", "paid_budget", "output_limit",
               "incomplete_output", "invalid_schema", "invalid_request", "refusal", "quota"}


def investigation_graph(store, run, provider, session, schemas, deadline, incomplete, on_progress, started):
    settings = provider.settings
    demo = settings.provider == "demo"
    native = not demo and settings.is_official_openai
    allowed = {item["function"]["name"] for item in schemas}
    # R8.1: the investigation model-call cap, used to give each group a fair exploration share and
    # reserve one final-assessment slot for the current group and each untouched future group so
    # early groups cannot starve later finals.
    investigation_cap = budget.effective(settings, run.budgets, budget.group_count(len(run.requirements))).investigation

    def fair_exploration(state):
        # Exploration calls this group may spend before it must finalize, so the sum across all
        # groups (each also needing one final) fits the cap even if an early group is inefficient.
        groups_left = len(state["groups"]) - state["position"]
        remaining = investigation_cap - store.model_attempts(run.run_id).get("investigation", 0)
        # Reserve one final per still-unfinalized group (this one included); the rest is this
        # group's share of exploration, capped by the per-group exploration quota.
        share = (remaining - groups_left) // max(groups_left, 1)
        return max(0, min(EXPLORATION_QUOTA, share))

    def current(state):
        return state["groups"][state["position"]]

    def prepare(state):
        group = current(state)
        hits = {row.requirement_id: [] for row in group} if demo or state["halt"] else shortlist(store, run.run_id, group)
        seen = {key: [item["span_id"] for item in rows] for key, rows in hits.items()}
        trace = [{"requirement_id": key, "requirement_ids": [key], "shortlist": True, "span_ids": spans}
                 for key, spans in seen.items() if spans]
        return {"messages": model_messages(group, hits, provider, incomplete), "seen": seen,
                "queries": {key: [] for key in seen}, "attempts": 0, "findings": {}, "reply": None,
                "corrected": False, "observed_tool": False, "stop_reason": "", "force": "",
                "trace": [*state["trace"], *trace]}

    def correct(state, reason):
        if demo or state["corrected"]:
            return {"stop_reason": reason}
        keys = [row.requirement_id for row in current(state)]
        contract = ("After a successful tool observation, return native structured findings with exact item and "
                    "alternative numbers or request a useful follow-up tool." if native else
                    "For finish_assessment use the criterion item numbers and provide findings in input label order.")
        return {"corrected": True, "reply": None, "stop_reason": "",
                "messages": [*state["messages"], HumanMessage(content=(
                    f"The previous response was invalid ({reason}). For an evidence action, return exactly one "
                    f"tool call with a valid call ID and use the criterion IDs {keys}. {contract} "
                    "Cite only observed evidence IDs."
                ))],
                "trace": [*state["trace"], {"requirement_id": keys[0], "requirement_ids": keys, "correction": reason}]}

    def finish(state, args):
        group = current(state)
        if demo:
            raw = {group[0].requirement_id: args}
        elif native:
            try:
                raw = native_assessment(args, group)
            except ValueError:
                return {"stop_reason": "invalid_assessment"}
        else:
            try:
                assessment = BatchAssessment.model_validate(args)
            except ValueError:
                return {"stop_reason": "invalid_assessment"}
            numbered = {result.item: result for result in assessment.criteria}
            if len(assessment.criteria) != len(group) or set(numbered) != set(range(1, len(group) + 1)):
                return {"stop_reason": "invalid_assessment"}
            raw = {}
            for number, row in enumerate(group, start=1):
                values = numbered[number].findings
                if len(values) != len(alternatives(row)):
                    return {"stop_reason": "invalid_assessment"}
                raw[row.requirement_id] = {"findings": dict(zip(alternatives(row), values, strict=True))}
        findings = {}
        for row in group:
            key = row.requirement_id
            if key not in raw:
                continue
            scope = {"seen": state["seen"][key], "queries": state["queries"][key]}
            assessed = validate_assessment(store, run, scope, row, raw[key], incomplete)
            if assessed:
                findings[key] = {label: finding.model_copy(update={
                    "rationale": provider.clean(finding.rationale), "gap": provider.clean(finding.gap),
                }) for label, finding in assessed.items()}
        return {"findings": findings, "stop_reason": "assessed" if findings else "invalid_assessment"}

    async def decide(state):
        if state["halt"]:
            return {"stop_reason": state["halt"]}
        if monotonic() >= deadline:
            return {"stop_reason": "wall_time_limit", "halt": "wall_time_limit"}
        # R8.1: before spending another model call, enforce this group's fair share of the remaining
        # investigation budget so later groups keep a slot to finalize. When the share is spent and
        # evidence has been observed, route straight to finalize — no wasted exploration turn.
        if not demo and state["observed_tool"] and state["attempts"] >= fair_exploration(state):
            return {"reply": None, "force": "exploration_quota"}
        group = current(state)
        if demo:
            reply = demo_turn(state, group[0], incomplete)
        else:
            tools = [targeted_schema(tool, group, strict=native) for tool in schemas]
            options = {}
            if native:
                options = {"assessment": AssessmentWire, "observed": state["observed_tool"]}
            elif any(event.get("action") and not event.get("error") for event in state["trace"]):
                tools.append(finish_schema())
            try:
                async with asyncio.timeout_at(deadline):
                    reply = await provider.turn(tools, state["messages"], **options)
            except ProviderError as exc:
                if exc.code == "invalid_output":
                    return correct(state, exc.code)
                return {"stop_reason": exc.code, "halt": exc.code}
            except TimeoutError:
                return {"stop_reason": "wall_time_limit", "halt": "wall_time_limit"}
        calls = reply.tool_calls
        if native:
            parsed = reply.additional_kwargs.get("parsed")
            if reply.invalid_tool_calls or (parsed is not None and calls):
                return correct(state, "invalid_model_action")
            if parsed is not None:
                if not state["observed_tool"]:
                    return correct(state, "invalid_model_action")
                result = finish(state, parsed)
                return correct(state, "invalid_assessment") if result["stop_reason"] == "invalid_assessment" else result
        if (len(calls) != 1 or not isinstance(calls[0].get("id"), str)
                or not re.fullmatch(r"[\w.:-]{1,200}", calls[0]["id"])
                or not isinstance(calls[0].get("args"), dict)):
            return correct(state, "invalid_model_action")
        action = calls[0]
        if action["name"] == "finish_assessment":
            if not demo and (native or not any(tool["function"]["name"] == "finish_assessment" for tool in tools)):
                return correct(state, "invalid_model_action")
            result = finish(state, action["args"])
            return correct(state, "invalid_assessment") if result["stop_reason"] == "invalid_assessment" else result
        if action["name"] not in allowed:
            return correct(state, "invalid_model_action")
        # R8.1: if this group has no budget left for exploration (its fair share is 0), finalize now
        # from whatever is observed — a conservative assessed Unknown — rather than spending the
        # last reserved slots and leaving later groups pending.
        if not demo and fair_exploration(state) == 0:
            return {"reply": None, "force": "exploration_quota"}
        return {"reply": reply}

    async def finalize(state):
        # Force a structured assessment from already-observed evidence, tools disabled (R7.2).
        if demo:
            reply = demo_turn(state, current(state)[0], incomplete)
            return finish(state, reply.tool_calls[0]["args"])
        group = current(state)
        instruction = ("Return the final structured assessment for every numbered criterion and alternative now, "
                       "using only the evidence already observed in this conversation. Do not request another tool. "
                       "Cite only span IDs you have already seen; use Unknown where the observed evidence is "
                       "insufficient.")
        conversation = [*state["messages"], HumanMessage(content=instruction)]
        if native:
            try:
                async with asyncio.timeout_at(deadline):
                    reply = await provider.turn([], conversation, assessment=AssessmentWire, finalize=True)
            except ProviderError as exc:
                return {"stop_reason": exc.code, "halt": exc.code if exc.code in RECOVERABLE else ""}
            except TimeoutError:
                return {"stop_reason": "wall_time_limit", "halt": "wall_time_limit"}
            parsed = reply.additional_kwargs.get("parsed")
            if parsed is None:
                return {"stop_reason": "invalid_assessment"}
            return finish(state, parsed)
        # OpenRouter and other non-native routes finalize through the finish tool only.
        try:
            async with asyncio.timeout_at(deadline):
                reply = await provider.turn([finish_schema()], conversation, finalize=True)
        except ProviderError as exc:
            return {"stop_reason": exc.code, "halt": exc.code if exc.code in RECOVERABLE else ""}
        except TimeoutError:
            return {"stop_reason": "wall_time_limit", "halt": "wall_time_limit"}
        calls = reply.tool_calls
        if len(calls) != 1 or calls[0].get("name") != "finish_assessment" or not isinstance(calls[0].get("args"), dict):
            return {"stop_reason": "invalid_assessment"}
        return finish(state, calls[0]["args"])

    async def use_tool(state):
        reply = state["reply"]
        tool = reply.tool_calls[0]
        name, args = tool["name"], dict(tool["args"])
        if native:
            original = next(schema["function"]["parameters"] for schema in schemas if schema["function"]["name"] == name)
            required = set(original.get("required", ())) | {"requirement_ids"}
            args = {key: value for key, value in args.items() if value is not None or key in required}
        group_keys = tuple(row.requirement_id for row in current(state))
        requested = list(group_keys) if demo else args.pop("requirement_ids", None)
        if not isinstance(requested, list) or not requested or any(
            not isinstance(key, str) or key not in group_keys for key in requested
        ):
            return correct(state, "invalid_model_action")
        targets = tuple(dict.fromkeys(requested))
        # R7.3: a repeated identical search over the same targets wastes a paid call and risks a
        # budget stop; redirect to a final assessment from the evidence already observed.
        query = args.get("query") if name in {"search_evidence", "get_measurement_evidence"} else None
        if (isinstance(query, str) and state["observed_tool"]
                and all(provider.clean(query)[:200] in state["queries"].get(key, []) for key in targets)):
            return {"reply": None, "force": "duplicate_search",
                    "trace": [*state["trace"], {"requirement_id": targets[0], "requirement_ids": list(targets),
                                                "reuse": name, "query": provider.clean(query)[:200]}]}
        if not store.claim_tool_attempt(run.run_id, targets, settings.per_job, settings.per_requirement):
            # R7.2: a tool-cap rejection is not executed as an action; assess observed evidence
            # if any genuine observation exists, otherwise preserve a pending tool_budget stop.
            rejection = {"requirement_id": targets[0], "requirement_ids": list(targets),
                         "tool_rejected": name, "reason": "tool_budget"}
            if state["observed_tool"]:
                return {"reply": None, "force": "tool_budget", "trace": [*state["trace"], rejection]}
            return {"stop_reason": "tool_budget", "trace": [*state["trace"], rejection]}
        started_tool = monotonic()
        seen, queries = dict(state["seen"]), dict(state["queries"])
        event = {"requirement_id": targets[0], "requirement_ids": targets, "action": name, "call_id": tool["id"]}
        try:
            async with asyncio.timeout_at(deadline):
                rows = await mcp_client.call(session, name, args)
        except Exception:
            event.update(error="transport_unavailable", seconds=round(monotonic() - started_tool, 3))
            return {"stop_reason": "transport_unavailable", "halt": "transport_unavailable",
                    "trace": [*state["trace"], event]}
        returned = [str(row["span_id"]) for row in rows if row.get("span_id")]
        failure = next((row["error"] for row in rows if "error" in row), None)
        if isinstance(query, str):
            event["query"] = provider.clean(query)[:200]
        for key in targets:
            seen[key] = list(dict.fromkeys([*seen[key], *returned]))
            if name == "search_evidence" and isinstance(query, str) and not failure:
                queries[key] = [*queries[key], provider.clean(query)[:200]]
        event.update(span_ids=returned, error=failure, seconds=round(monotonic() - started_tool, 3))
        return {"attempts": state["attempts"] + 1, "seen": seen, "queries": queries,
                "observed_tool": state["observed_tool"] or not failure,
                "messages": [*state["messages"], reply, ToolMessage(content=clean_result(rows, provider),
                                                                   tool_call_id=tool["id"])],
                "trace": [*state["trace"], event]}

    async def record(state):
        matches, pending, trace = list(state["matches"]), list(state["pending"]), list(state["trace"])
        for row in current(state):
            key = row.requirement_id
            reason = state["stop_reason"]
            findings = state["findings"].get(key)
            if not findings:
                reason = "invalid_assessment" if reason == "assessed" else reason
                explanation = STOP_REASONS.get(reason, "The investigation could not assess this requirement.")
                findings = {label: unknown(explanation) for label in alternatives(row)}
                if reason in RECOVERABLE:
                    pending.append(key)
            matches.append(combine(row, findings))
            trace.append({"requirement_id": key, "requirement_ids": [key], "stop": reason,
                          "queries_tried": len(state["queries"][key])})
        remaining = [row.requirement_id for group in state["groups"][state["position"] + 1:] for row in group]
        interrupted = [combine(row, {label: unknown(STOP_REASONS["interrupted"]) for label in alternatives(row)})
                       for row in run.requirements if row.requirement_id in remaining]
        store.save_run(result_run(run, provider, [*matches, *interrupted], trace, [*pending, *remaining], started))
        if on_progress:
            # R8.1: report genuinely assessed criteria, not placeholder/pending Match rows.
            pending_ids = set(pending)
            assessed = sum(item.requirement_id not in pending_ids for item in matches)
            on_progress(assessed, len(run.requirements))
        return {"position": state["position"] + 1, "matches": matches, "pending": pending, "trace": trace}

    return (StateGraph(Investigation)
            .add_node("prepare", prepare).add_node("decide", decide)
            .add_node("tool", use_tool).add_node("finalize", finalize).add_node("record", record)
            .add_edge(START, "prepare").add_edge("prepare", "decide")
            .add_conditional_edges("decide", lambda state: "record" if state["stop_reason"] else
                                   "finalize" if state["force"] else "tool" if state["reply"] else "decide",
                                   ["record", "finalize", "tool", "decide"])
            .add_conditional_edges("tool", lambda state: "record" if state["stop_reason"] else
                                   "finalize" if state["force"] else "decide",
                                   ["record", "finalize", "decide"])
            .add_edge("finalize", "record")
            .add_conditional_edges("record", lambda state: END if state["position"] == len(state["groups"])
                                   else "prepare", [END, "prepare"])
            .compile())


def result_run(run, provider, matches, trace, pending, started):
    settings = provider.settings
    previous = run.usage.get("investigation", {})
    usage = provider.usage()
    for key in ("model_calls", "input_tokens", "output_tokens", "model_seconds", "reasoning_tokens", "metered_calls", "cost"):
        if usage.get(key) is not None or previous.get(key) is not None:
            usage[key] = (usage.get(key) or 0) + (previous.get(key) or 0)
    usage["actual_models"] = sorted(set(usage["actual_models"]) | set(previous.get("actual_models", ())))
    usage["seconds"] = round((previous.get("seconds") or 0) + monotonic() - started, 3)
    usage["tool_calls"] = sum("action" in item for item in trace)
    matches = {item.requirement_id: item for item in matches}
    # R8.1: a run with any pending (unassessed) requirement is not finished; it stays "partial"
    # so drafting, scoring headline, approval and export are all blocked until every required
    # assessment completes. Resume continues only the pending items.
    pending = tuple(dict.fromkeys(pending))
    return run.model_copy(update={
        "matches": tuple(matches[row.requirement_id] for row in run.requirements if row.requirement_id in matches),
        "trace": tuple(trace), "status": "investigated" if not pending else "partial",
        "pending_requirements": pending,
        "budgets": {**run.budgets, "per_requirement": settings.per_requirement, "per_job": settings.per_job,
                    "wall_seconds": settings.wall_seconds, "investigation_calls": settings.investigation_calls,
                    "model_calls": settings.model_calls, "max_output_tokens_per_call": settings.max_output_tokens},
        "usage": {**run.usage, "investigation": usage},
    })


async def investigate(store, run: Run, provider, on_progress=None, *, resume=False, group_size=4) -> Run:
    profile = store.candidate()
    if profile is None or profile.version != run.profile_version:
        raise WorkflowError("The profile changed. Extract requirements again against the current sources.")
    if not run.requirements or not all(row.user_reviewed for row in run.requirements):
        raise WorkflowError("Confirm the extracted requirements before investigating.")
    if run.model != provider.identity:
        raise WorkflowError("The provider changed. Extract requirements again.")
    provider.require_ready()
    if resume and (not run.pending_requirements or run.investigation_resumes >= 1):
        raise WorkflowError("This run has no remaining retry for incomplete requirements.")
    started = monotonic()
    deadline = started + provider.settings.wall_seconds
    if not resume and run.status != "extracted":
        raise WorkflowError("Resume the incomplete investigation or save changed criteria before investigating again.")
    groups = run.requirements
    previous = []
    if resume:
        groups = tuple(row for row in groups if row.requirement_id in run.pending_requirements)
        previous = [item for item in run.matches if item.requirement_id not in run.pending_requirements]
        run = run.model_copy(update={"investigation_resumes": run.investigation_resumes + 1})
    interrupted = [combine(row, {label: unknown(STOP_REASONS["interrupted"]) for label in alternatives(row)})
                   for row in groups]
    store.save_run(result_run(run, provider, [*previous, *interrupted], list(run.trace),
                              [row.requirement_id for row in groups], started))
    provider.attach_budget(store, run.run_id, "investigation")
    sources = authorized_sources(store, run.run_id)
    incomplete = any(s.notice or s.access_state != "ok" for s in sources
                     if s.source_type not in {SourceType.JOB, SourceType.REFERENCE})
    stack = AsyncExitStack()
    try:
        session, schemas = await stack.enter_async_context(mcp_client.connect(store, run.run_id))
    except (OSError, TimeoutError, ExceptionGroup):
        unavailable = [combine(row, {
            label: unknown(STOP_REASONS["transport_unavailable"]) for label in alternatives(row)
        }) for row in groups]
        await stack.aclose()
        result = result_run(run, provider, [*previous, *unavailable], list(run.trace),
                            [row.requirement_id for row in groups], started)
        store.save_run(result)
        return result
    provider.deadline = deadline
    try:
        async with stack:
            graph = investigation_graph(store, run, provider, session, schemas, deadline, incomplete, on_progress, started)
            size = 1 if provider.settings.provider == "demo" else group_size
            with tracing_context(enabled=False):
                result = await graph.ainvoke({
                    "groups": tuple(groups_for(groups, size)), "position": 0, "matches": previous,
                    "trace": list(run.trace), "pending": [], "halt": "", "force": "",
                }, config={"recursion_limit": 400})
    finally:
        provider.deadline = None
    return result_run(run, provider, result["matches"], result["trace"], result["pending"], started)
