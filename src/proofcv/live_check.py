"""Run bounded live acceptance checks on synthetic data with the configured free route."""
import argparse
import asyncio
import json
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import httpx

from proofcv.config import Settings, load_settings
from proofcv.evidence.index import read_span
from proofcv.export.audit import export
from proofcv.export.pdf import executable
from proofcv.ingest.profile import add_document
from proofcv.schemas import Claim, Profile, Proposition, SourceType, Status, Verdict, digest
from proofcv.storage import Storage
from proofcv.workflow.drafting import attest, generate, revise
from proofcv.workflow.graph import STOP_REASONS, investigate
from proofcv.workflow.provider import Provider, ProviderError, STATUS_ERRORS
from proofcv.workflow.scoring import score_run
from proofcv.workflow.service import start_run
from proofcv.workflow.state import WorkflowError
from proofcv.workflow.verify import approve, verify_claims


SCHEMA_VERSION = "proofcv-r4/v2"
OPENROUTER = "https://openrouter.ai/api/v1"
PYTHON = "Built a Python inventory application for a synthetic class project."
CONTAINERS = "Packaged the application in containers for local practice."
INFLATED = "Led the entire Python inventory project and managed the project team."
JOB = "Requirements\n- Python\n- Docker\n"


def fingerprint(settings):
    key = settings.openai_key.get_secret_value() if settings.openai_key else ""
    return digest(f"{SCHEMA_VERSION}\n{settings.model}\n{settings.openai_base_url}\n{settings.request_seconds}\n{key}")


@dataclass(frozen=True)
class Qualification:
    record: dict
    fingerprint: str = field(repr=False)

    def ready(self, settings):
        return (self.record["code"] == "ready" and self.fingerprint == fingerprint(settings)
                and datetime.now(UTC) - datetime.fromisoformat(self.record["checked_at"]) < timedelta(hours=1))


def passed(condition, code, message):
    if not condition:
        raise ProviderError(code, message)


def zero_price(pricing):
    try:
        return (
            all(key in pricing and float(pricing[key]) == 0 for key in ("prompt", "completion"))
            and all(float(price) == 0 for price in pricing.values())
        )
    except (ValueError, TypeError):
        return False


async def screen(settings):
    if settings.provider_error:
        raise ProviderError("configuration", settings.provider_error)
    if settings.provider != "openai":
        raise ProviderError("configuration", "Configure the live model before running this synthetic check.")
    if not settings.is_openrouter:
        return
    passed(settings.openai_base_url.rstrip("/") == OPENROUTER, "configuration",
           "Use the official OpenRouter API base URL ending in /api/v1.")
    passed(settings.model.endswith(":free") and not settings.model.startswith("~"), "model_unavailable",
           "Set PROOFCV_MODEL to an exact free model ID from OpenRouter.")
    try:
        async with httpx.AsyncClient(base_url=OPENROUTER, timeout=12) as client:
            catalog = await client.get("models")
            account = await client.get("key", headers={"Authorization": f"Bearer {settings.openai_key.get_secret_value()}"})
            for response in (catalog, account):
                if not response.is_success:
                    raise ProviderError(*STATUS_ERRORS.get(response.status_code, (
                        "connection", "OpenRouter's model or quota check is unavailable.",
                    )))
            model = next((item for item in catalog.json()["data"] if item["id"] == settings.model), {})
            passed(model and zero_price(model.get("pricing", {})), "model_unavailable",
                   "OpenRouter does not currently advertise zero pricing for this exact model.")
            passed({"tools", "tool_choice"} <= set(model.get("supported_parameters", []))
                   and model.get("context_length", 0) >= 8192, "incompatible",
                   "OpenRouter does not advertise the required tool parameters and context for this model.")
            quota = account.json()["data"]
            passed(quota.get("limit_remaining") is None or quota["limit_remaining"] > 0, "rate_limit",
                   "The OpenRouter key has no remaining quota.")
            route = await client.get(f"models/{settings.model}/endpoints")
            endpoints = route.json()["data"]["endpoints"] if route.is_success else []
            passed(any(zero_price(item.get("pricing", {})) and {"tools", "tool_choice"} <= set(
                item.get("supported_parameters", [])
            ) for item in endpoints), "model_unavailable",
                "OpenRouter currently lists no zero-cost endpoint for this model with the required tool parameters.")
    except httpx.TimeoutException as exc:
        raise ProviderError("timeout", "OpenRouter's model or quota check timed out.") from exc
    except (httpx.RequestError, KeyError, TypeError, ValueError) as exc:
        if isinstance(exc, ProviderError):
            raise
        raise ProviderError("connection", "OpenRouter's model or quota check failed.") from exc


def require_rejection(callback):
    try:
        callback()
    except WorkflowError:
        return
    raise ProviderError("verification_gate", "An unsupported draft unexpectedly passed human approval checks.")


async def synthetic_run(settings: Settings, provider: Provider, metrics: dict, *, full):
    with TemporaryDirectory(prefix="proofcv-live-") as folder:
        store = Storage(Path(folder) / "proofcv.sqlite3")
        store.initialize()
        resume = f"{PYTHON}\n{CONTAINERS}"
        master, _ = add_document(store, "Synthetic master.txt", resume.encode(), SourceType.RESUME)
        notes, _ = add_document(store, "Synthetic team.txt",
                                b"The class team tried Docker. Candidate leadership and personal Docker use are unconfirmed.",
                                SourceType.DOCUMENT)
        profile = Profile(name="Alex Sample", contact="alex@example.test", original=resume,
                          sources=(master.source_id, notes.source_id))
        store.save_profile(profile)
        metrics["stage"] = "extraction"
        run = await start_run(store, profile, JOB, settings)
        passed([row.label for row in run.requirements] == ["Python", "Docker"] and all(
            JOB[start:end] == row.excerpt for row in run.requirements for start, end in row.source_ranges),
            "extraction_gate", "Synthetic requirement extraction did not preserve both criteria and exact posting ranges.")
        run = run.model_copy(update={"requirements": tuple(
            row.model_copy(update={"user_reviewed": True}) for row in run.requirements
        )})
        store.save_run(run)
        try:
            metrics["stage"] = "investigation"
            run = await investigate(store, run, provider)
            store.save_run(run)
            metrics["mcp"] = [{k: event[k] for k in ("action", "call_id", "query", "span_ids", "error") if k in event}
                              for event in run.trace if "action" in event]
            metrics["stops"] = [event["stop"] for event in run.trace if "stop" in event]
            metrics["corrections"] = [event["correction"] for event in run.trace if "correction" in event]
            metrics["scores"] = score_run(store, run).counts
            metrics["fit"] = score_run(store, run).fit
            stopped = next((reason for reason in metrics["stops"] if reason != "assessed"), "agent_gate")
            passed(not run.pending_requirements, stopped,
                   STOP_REASONS.get(stopped, "The synthetic investigation stopped before completing the assessment."))
            passed(any(item.get("span_ids") and not item.get("error") for item in metrics["mcp"]),
                   "mcp_gate", "The model returned no successful evidence action with real MCP results.")
            python, docker = run.matches
            passed(python.status == Status.DIRECT and python.span_ids and docker.status != Status.DIRECT,
                   "scoring_gate", "The investigation did not support Python or overstated the team-only Docker evidence.")
            span_id = next((key for key in python.span_ids
                           if (found := read_span(store, run.run_id, key, exact=True)) and PYTHON in found[1].excerpt), "")
            passed(span_id, "citation_gate", "The Python assessment did not cite the exact candidate statement.")
            good, bad = (Claim(claim_id=key, text=text, section="Projects",
                               propositions=(Proposition(text=text, span_ids=(span_id,)),))
                         for key, text in (("synthetic-supported", PYTHON), ("synthetic-inflated", INFLATED)))
            provider.deadline = None
            metrics["stage"] = "independent verification"
            good, bad = await verify_claims(store, run, (good, bad), provider)
            metrics["verdicts"] = [f"{claim.verifier or 'local'}:{claim.verdict}" for claim in (good, bad)]
            if provider.last_error:
                metrics["verification_error"] = provider.last_error
            passed(good.verifier == bad.verifier == "live" and good.verdict == Verdict.SUPPORTED
                   and bad.verdict == Verdict.REJECTED, "verification_gate",
                   "The independent live verifier did not support the exact statement and reject the inflated statement.")
            if not full:
                return
            observed = set()
            adaptive = False
            for item in metrics["mcp"]:
                ids = set(item.get("span_ids", ()))
                adaptive |= bool(observed and item.get("query") and ids - observed)
                adaptive |= bool(item["action"] == "read_span" and ids & observed)
                observed.update(ids)
            passed(adaptive or bool(docker.span_ids and set(docker.span_ids) & observed),
                   "adaptation_gate", "The run did not demonstrate follow-up using observed evidence.")
            metrics["stage"] = "generation"
            run, draft = await generate(store, run, provider)
            kept = tuple(claim for claim in draft.claims if claim.verifier == "live" and claim.verdict == Verdict.SUPPORTED)
            passed(kept, "draft_gate", "Generation did not produce any independently verified live lines.")
            metrics["stage"] = "inflated edit"
            victim = next((claim for claim in kept if "python" in claim.text.casefold()), kept[0])
            edited = await revise(store, run, draft, victim.claim_id, INFLATED, provider)
            edit = next(claim for claim in edited.claims if claim.claim_id == victim.claim_id)
            metrics["edit_verdict"] = f"{edit.verifier or 'local'}:{edit.verdict}"
            passed(edit.verdict == Verdict.REJECTED, "edit_gate", "The inflated edit did not receive a rejection.")
            require_rejection(lambda: approve(store, profile, run, edited))
            metrics["stage"] = "confirmation and export"
            draft = draft.model_copy(update={"claims": kept})
            for claim in kept:
                if claim.attestation_required:
                    draft = attest(draft, claim.claim_id)
            require_rejection(lambda: export(store, profile, run, draft, settings))
            draft = approve(store, profile, run, draft)
            store.save_run(run.model_copy(update={"status": "approved"}), draft=draft)
            result = export(store, profile, run, draft, settings)
            passed(result.docx and (result.pdf or not executable(settings)), "export_gate",
                   "Export did not return a validated DOCX and the expected PDF.")
            metrics.update(approved_claims=len(kept), docx_bytes=len(result.docx), pdf_bytes=len(result.pdf or b""),
                           fit=score_run(store, run, draft).fit, coverage=score_run(store, run, draft).coverage)
        finally:
            metrics["attempts"] = store.model_attempts(run.run_id)


async def check(settings, *, attempts=12, full=False):
    started = monotonic()
    provider = Provider(settings)
    provider.synthetic_check = True
    provider.attempt_limit = attempts
    result = {"model": settings.model, "endpoint": settings.openai_base_url or "OpenAI default",
              "schema": SCHEMA_VERSION, "stage": "screening"}
    try:
        await screen(settings)
        await synthetic_run(settings, provider, result, full=full)
        result.update(code="ready", message="Synthetic evidence tools and independent verification passed.")
    except ProviderError as exc:
        result.update(code=exc.code, message=str(exc))
    except WorkflowError:
        result.update(code="application_gate", message="A production application safety or export check failed.")
    result.update(checked_at=datetime.now(UTC).isoformat(timespec="seconds"),
                  seconds=round(monotonic() - started, 2), **provider.usage())
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    with (settings.data_dir / "provider-checks.jsonl").open("a", encoding="utf-8") as log:
        log.write(json.dumps(result) + "\n")
    return Qualification(result, fingerprint(settings))


async def cli(args):
    settings = load_settings()
    remaining = 20
    models = args.model or [settings.model]
    for model in models:
        config = settings.model_copy(update={"model": model})
        qualified = await check(config, attempts=min(8, remaining))
        print(json.dumps(qualified.record), flush=True)
        remaining -= qualified.record["model_calls"]
        if qualified.ready(config):
            if not args.full:
                return 0
            for _ in range(args.repeat):
                outcome = await check(config, attempts=config.model_calls, full=True)
                print(json.dumps(outcome.record), flush=True)
                if not outcome.ready(config):
                    return 1
            return 0
        if remaining <= 0 or qualified.record["code"] == "authentication":
            break
    return 1


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", action="append", help="Exact free model ID, up to three candidates")
    parser.add_argument("--full", action="store_true", help="Also run the full generation, edit and export smoke")
    parser.add_argument("--repeat", type=int, choices=(1, 2), default=1)
    args = parser.parse_args()
    if len(args.model or ()) > 3:
        parser.error("Test at most three candidate models.")
    if not load_settings().is_openrouter:
        parser.error("This CLI requires the configured OpenRouter endpoint and uses free routing only.")
    raise SystemExit(asyncio.run(cli(args)))


if __name__ == "__main__":
    main()
