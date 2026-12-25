"""Compare one-at-a-time and batched scheduling using the same deterministic synthetic model."""
import argparse
import asyncio
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from langchain_core.messages import AIMessage, HumanMessage, ToolMessage

from proofcv.config import Settings
from proofcv.evidence.index import read_span, tokens
from proofcv.ingest.profile import add_document
from proofcv.schemas import Profile, SourceType, Status
from proofcv.storage import Storage
from proofcv.workflow.graph import investigate
from proofcv.workflow.provider import Provider
from proofcv.workflow.service import start_run


class ScriptedEvidenceModel:
    def bind_tools(self, tools, **kwargs):
        assert kwargs["tool_choice"] == "required"
        self.can_finish = any(tool["function"]["name"] == "finish_assessment" for tool in tools)
        return self

    async def ainvoke(self, messages):
        group = json.loads(next(message.content for message in messages if isinstance(message, HumanMessage)))["criteria"]
        observations = {row["id"]: list(row["local_hits"]) for row in group}
        searched = set()
        queries = set()
        for request, result in zip(messages, messages[1:]):
            if not isinstance(request, AIMessage) or not isinstance(result, ToolMessage):
                continue
            action = request.tool_calls[0]["args"]
            queries.add(action.get("query"))
            for key in action["requirement_ids"]:
                searched.add(key)
                observations[key].extend(json.loads(result.content))
        supported = {}
        for row in group:
            words = set(tokens(row["labels"][0]))
            spans = observations[row["id"]]
            hit = next((hit for hit in spans if hit.get("span_id") and words <= set(tokens(hit["text"]))), None)
            if hit:
                supported[row["id"]] = (Status.DIRECT, hit["span_id"])
            elif row["labels"] == ["Docker"]:
                hit = next((hit for hit in spans if hit.get("span_id") and "containers" in tokens(hit["text"])), None)
                if hit:
                    supported[row["id"]] = (Status.TRANSFERABLE, hit["span_id"])
        gaps = [row for row in group if row["id"] not in supported and row["id"] not in searched]
        docker = [row for row in group if row["labels"] == ["Docker"] and row["id"] not in supported]
        if gaps:
            name = "search_evidence"
            args = {"query": " ".join(row["labels"][0] for row in gaps), "requirement_ids": [row["id"] for row in gaps]}
        elif docker and "containers" not in queries:
            name = "search_evidence"
            args = {"query": "containers", "requirement_ids": [row["id"] for row in docker]}
        elif not self.can_finish:
            first = group[0]
            name = "search_evidence"
            args = {"query": first["labels"][0], "requirement_ids": [first["id"]]}
        else:
            name = "finish_assessment"
            args = {"criteria": []}
            for row in group:
                key = row["id"]
                status, span = supported.get(key, (Status.NOT_FOUND, None))
                args["criteria"].append({"item": row["item"], "findings": [{
                    "status": status.value, "span_ids": [span] if span else [],
                    "rationale": "Synthetic structured assessment.",
                }]})
        return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": f"action-{len(messages)}"}])


def scripted_provider(settings):
    provider = Provider(settings)
    provider.synthetic_check = True
    provider.client = ScriptedEvidenceModel()
    return provider


SMALL = ("Python", "Docker", "Kubernetes", "SQL")
LARGE = (*SMALL, "Excel", "Git", "Streamlit", "Linux", "SQLite", "Pandas", "Grafana", "Figma",
         "PostgreSQL", "Bash", "Go", "Redis", "Snowflake")
DIRECT = {"Python", "SQL", "Excel", "Git", "Streamlit", "Linux", "SQLite", "Pandas", "Bash"}


async def compare(path: Path, labels, group_size: int):
    store = Storage(path / "proofcv.sqlite3")
    store.initialize()
    resume = "\n".join([*(f"Used {label} in a class project." for label in sorted(set(labels) & DIRECT)),
                        "Built containers for a class deployment project."])
    source, _ = add_document(store, "Synthetic resume.txt", resume.encode(), SourceType.RESUME)
    profile = Profile(name="Synthetic benchmark", sources=(source.source_id,), original=resume)
    store.save_profile(profile)
    settings = Settings(provider="openai", model="synthetic-script", openai_key="offline-fixture",
                        openai_base_url="http://127.0.0.1:9/v1")
    posting = "\n".join(f"Required: {label}" for label in labels)
    run = await start_run(store, profile, posting, settings)
    run = run.model_copy(update={"requirements": tuple(row.model_copy(update={"user_reviewed": True})
                                                       for row in run.requirements)})
    start = monotonic()
    run = await investigate(store, run, scripted_provider(settings), group_size=group_size)
    attempts = store.model_attempts(run.run_id).get("investigation", 0)
    correct = 0
    cited = correct_citations = 0
    chosen = []
    for row, match in zip(run.requirements, run.matches, strict=True):
        expectation = Status.DIRECT if row.label in DIRECT else (
            Status.TRANSFERABLE if row.label == "Docker" else Status.NOT_FOUND
        )
        correct += match.status == expectation
        for key in match.span_ids:
            cited += 1
            result = read_span(store, run.run_id, key, exact=True)
            sought = "containers" if row.label == "Docker" else row.label.lower()
            correct_citations += bool(result and sought in tokens(result[1].excerpt))
        chosen.append(str(match.status))
    return {
        "criteria": len(labels), "correct": correct, "unknown": chosen.count(Status.UNKNOWN),
        "exact_citations": correct_citations, "citations": cited, "model_attempts": attempts,
        "tool_attempts": run.usage["investigation"]["tool_calls"], "elapsed_seconds": round(monotonic() - start, 3),
        "input_tokens": None, "output_tokens": None, "model_cost": None,
        "stop_reasons": sorted({event["stop"] for event in run.trace if "stop" in event}),
    }, run


async def execute(output):
    root = Path(".private").resolve()
    root.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="batch-comparison-", dir=root) as folder:
        results = {}
        for case, labels in (("small", SMALL), ("17_criteria", LARGE)):
            results[case] = {}
            for mode, size in (("per_criterion", 1), ("batched", 4)):
                results[case][mode], _ = await compare(Path(folder) / case / mode, labels, size)
    report = {"model": "offline structured stub with real local MCP", "attempt_limit": 12, "cases": results}
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    asyncio.run(execute(parser.parse_args().output))
