"""Run bounded live acceptance checks on synthetic data with the configured provider."""
import argparse
import asyncio
import json
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal, DecimalException
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

import httpx

from proofcv.config import OPENAI_ENDPOINT, Settings, load_settings
from proofcv.evidence.index import read_span
from proofcv.export.audit import export
from proofcv.export.pdf import executable
from proofcv.ingest.profile import add_document
from proofcv.schemas import Claim, Profile, Proposition, SourceType, Status, Verdict, digest
from proofcv.storage import Storage
from proofcv.workflow.drafting import attest, generate, revise
from proofcv.workflow.graph import STOP_REASONS, investigate
from proofcv.workflow.provider import PaidBudget, Provider, ProviderError, STATUS_ERRORS
from proofcv.workflow.ledger import Ledger, R8_CEILING
from proofcv.workflow.scoring import score_run
from proofcv.workflow.service import start_run
from proofcv.workflow.state import WorkflowError
from proofcv.workflow.verify import approve, verify_claims


SCHEMA_VERSION = "proofcv-r5/responses-v2"
OPENROUTER = "https://openrouter.ai/api/v1"
PYTHON = "Built a Python inventory application for a synthetic class project."
CONTAINERS = "Packaged the application in containers for local practice."
INFLATED = "Led the entire Python inventory project and managed the project team."
SCALE_SUPPORTED = {
    "SQL": "Wrote SQL queries for a synthetic inventory database.",
    "Git": "Used Git to track revisions to the class project.",
    "SQLite": "Stored the practice application's records in SQLite.",
    "HTML": "Built an HTML form for the practice inventory page.",
    "CSS": "Styled the practice inventory page with CSS.",
    "Excel": "Maintained an Excel workbook to reconcile synthetic inventory records.",
    "Pandas": "Used Pandas to clean synthetic inventory tables.",
    "Bash": "Wrote Bash scripts for local practice workflows.",
}
SCALE_ABSENT = ("Kubernetes", "Terraform", "Redis", "Snowflake", "Grafana", "Rust", "Figma")

# R8.6: a realistic 24-criterion posting with duties, required (incl. one OR and one AND pair),
# preferred and eligibility, plus truly absent required skills. The exact labels let the local
# extractor parse exactly 24 criteria deterministically with no model extraction call.
R8_DUTIES = ("Write Python scripts", "Review teammates' pull requests",
             "Write unit tests for the service", "Maintain project documentation")
R8_REQUIRED_SINGLE = {
    "SQLite": "Stored the practice application's records in SQLite.",
    "HTML": "Built an HTML form for the practice inventory page.",
    "CSS": "Styled the practice inventory page with CSS.",
    "Excel": "Maintained an Excel workbook to reconcile synthetic inventory records.",
    "Pandas": "Used Pandas to clean synthetic inventory tables.",
    "Bash": "Wrote Bash scripts for local practice workflows.",
    "Linux": "Ran the practice application on a local Linux workstation.",
    "JSON": "Parsed JSON exports from the synthetic inventory system.",
    "REST APIs": "Called REST APIs from the practice inventory client.",
}
R8_PREFERRED = {
    "Docker": None,  # team-only evidence, must not be credited Direct
    "Pytest": "Wrote Pytest cases for the inventory service.",
    "Markdown": "Wrote the project notes in Markdown.",
}
R8_ABSENT = ("Kubernetes", "Terraform", "Redis", "Snowflake", "Rust")
R8_ELIGIBILITY = "Eligibility: Authorized to work locally"


def r8_posting() -> tuple[str, dict]:
    # Explicit "Required:"/"Preferred:" lines let the local extractor split OR/AND alternatives;
    # bulleted lines under headings cover the single criteria. Total: 24 criteria.
    lines = ["Responsibilities", *(f"- {d}" for d in R8_DUTIES),
             "Requirements",
             "Required: Python or C++",      # OR alternative
             "Required: SQL and Git",        # AND pair
             *(f"- {label}" for label in R8_REQUIRED_SINGLE),
             *(f"- {label}" for label in R8_ABSENT),
             "Preferred qualifications", *(f"- {label}" for label in R8_PREFERRED),
             R8_ELIGIBILITY]
    return "\n".join(lines), {}


async def r8_run(settings: Settings, provider: Provider, metrics: dict):
    job, _ = r8_posting()
    with TemporaryDirectory(prefix="proofcv-r8-") as folder:
        store = Storage(Path(folder) / "proofcv.sqlite3")
        store.initialize()
        # Multi-entry master resume: Education, two Experience entries, two Projects, Skills.
        master_text = "\n".join([
            "Education",
            "BSc Computer Science, State University, 2024.",
            "Relevant coursework: data structures and databases.",
            "Experience",
            "Acme intern: wrote Python scripts for a synthetic inventory service.",
            "Acme intern: wrote unit tests and reviewed teammates' pull requests.",
            "Beta co-op: wrote SQL queries and tracked revisions with Git.",
            "Beta co-op: ran the service on a local Linux workstation.",
            "Projects",
            "Inventory tool: built an HTML form and styled it with CSS.",
            "Inventory tool: stored records in SQLite and cleaned tables with Pandas.",
            "Inventory tool: parsed JSON exports and called REST APIs from the client.",
            "Automation: wrote Bash scripts and an Excel reconciliation workbook.",
            "Automation: wrote Pytest cases and project notes in Markdown.",
            "Automation: used modern C++20 for a local parser exercise.",
            "Technical Skills",
            "Python, C++20, SQL, Git, SQLite, HTML, CSS, Excel, Pandas, Bash, Linux, JSON, REST APIs, Pytest, Markdown.",
        ])
        master, _ = add_document(store, "R8 master.txt", master_text.encode(), SourceType.RESUME)
        team, _ = add_document(store, "R8 team.txt",
                               b"The class team tried Docker. The candidate's personal Docker use is unconfirmed.",
                               SourceType.DOCUMENT)
        profile = Profile(name="Alex Sample", contact="alex@example.test", original=master_text,
                          sources=(master.source_id, team.source_id))
        store.save_profile(profile)
        metrics["stage"] = "extraction"
        run = await start_run(store, profile, job, settings)
        labels = [row.label for row in run.requirements]
        metrics["criteria"] = len(labels)
        passed(len(run.requirements) >= 24, "extraction_gate",
               f"R8 posting extracted {len(run.requirements)} criteria, fewer than the required 24.")
        passed(all(job[start:end] == row.excerpt for row in run.requirements for start, end in row.source_ranges),
               "extraction_gate", "R8 extraction did not preserve exact posting ranges.")
        # Approve the 24/40 plan for six groups so every criterion can be assessed (R8.1).
        run = run.model_copy(update={
            "requirements": tuple(row.model_copy(update={"user_reviewed": True}) for row in run.requirements),
            "budgets": {**run.budgets, "approved_investigation_calls": 24, "approved_model_calls": 40},
        })
        store.save_run(run)
        try:
            metrics["stage"] = "investigation"
            run = await investigate(store, run, provider)
            store.save_run(run)
            metrics["mcp"] = [{k: event[k] for k in ("action", "call_id", "query", "span_ids", "error") if k in event}
                              for event in run.trace if "action" in event]
            metrics["pending"] = list(run.pending_requirements)
            scores = score_run(store, run)
            metrics["scores"] = scores.counts
            metrics["fit"] = scores.fit
            matches = {row.label: match for row, match in zip(run.requirements, run.matches, strict=True)}
            passed(not run.pending_requirements, next(
                (e["stop"] for e in run.trace if e.get("stop") not in (None, "assessed")), "agent_gate"),
                "R8 investigation left criteria pending; all 24 must be assessed.")
            passed(run.status == "investigated", "status_gate",
                   "R8 run did not reach investigated status with zero pending.")
            # Supported evidence cited exactly; team-only Docker not credited; absent → Not found.
            for label in (*R8_REQUIRED_SINGLE, "Pytest"):
                passed(matches[label].status == Status.DIRECT and matches[label].span_ids,
                       "scoring_gate", f"R8 did not support {label} with cited evidence.")
            passed(matches["Docker"].status != Status.DIRECT, "scoring_gate",
                   "R8 credited team-only Docker as Direct.")
            for label in R8_ABSENT:
                passed(matches[label].status == Status.NOT_FOUND, "scoring_gate",
                       f"R8 did not mark absent {label} as Not found.")
            observed = {key for action in metrics["mcp"] for key in action.get("span_ids", ()) if not action.get("error")}
            invalid = sum(read_span(store, run.run_id, key, exact=True) is None
                          for match in run.matches for key in match.span_ids)
            passed(not invalid, "citation_gate", "R8 produced an unverifiable citation.")
            metrics["observed_spans"] = len(observed)
            if settings.is_official_openai:
                metrics["stage"] = "generation"
                run, draft = await generate(store, run, provider)
                kept = tuple(c for c in draft.claims if c.verifier == "live" and c.verdict == Verdict.SUPPORTED)
                passed(kept, "draft_gate", "R8 generation produced no independently verified line.")
                entries = {(c.section, c.entry) for c in kept}
                passed(len({section for section, _ in entries}) >= 2, "draft_gate",
                       "R8 draft did not cover multiple sections of the master resume.")
                metrics["draft_lines"] = len(kept)
                metrics["draft_entries"] = len(entries)
                metrics["stage"] = "inflated edit"
                victim = next((c for c in kept if "python" in c.text.casefold()), kept[0])
                edited = await revise(store, run, draft, victim.claim_id, INFLATED, provider)
                edit = next(c for c in edited.claims if c.claim_id == victim.claim_id)
                metrics["edit_verdict"] = f"{edit.verifier or 'local'}:{edit.verdict}"
                passed(edit.verdict == Verdict.REJECTED, "edit_gate", "R8 inflated edit was not rejected.")
                require_rejection(lambda: approve(store, profile, run, edited))
                metrics["stage"] = "confirmation and export"
                draft = draft.model_copy(update={"claims": kept})
                for claim in kept:
                    if claim.attestation_required:
                        draft = attest(draft, claim.claim_id)
                draft = approve(store, profile, run, draft)
                store.save_run(run.model_copy(update={"status": "approved"}), draft=draft)
                result = export(store, profile, run, draft, settings)
                passed(result.docx and (result.pdf or not executable(settings)), "export_gate",
                       "R8 export did not return a validated DOCX and the expected PDF.")
                final = score_run(store, run, draft)
                passed(final.coverage is None or final.fit is None or final.coverage <= final.fit,
                       "coverage_gate", "R8 resume coverage exceeded candidate fit.")
                metrics.update(approved_claims=len(kept), docx_bytes=len(result.docx),
                               pdf_bytes=len(result.pdf or b""), fit=final.fit, coverage=final.coverage)
        finally:
            metrics["attempts"] = store.model_attempts(run.run_id)


def scale_results(store, run, matches, supported):
    metrics = {"expected_supported": len(supported), "expected_absent": len(SCALE_ABSENT),
               "supported_with_exact_citations": 0, "absent_not_found": 0, "false_positive": 0, "invalid_citations": 0}


def fingerprint(settings):
    key = settings.openai_key.get_secret_value() if settings.openai_key else ""
    configuration = [SCHEMA_VERSION, settings.provider, settings.model, settings.openai_base_url,
                     settings.request_seconds, settings.max_output_tokens, settings.reasoning_effort, settings.allow_paid]
    return digest(json.dumps([*configuration, key]))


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


async def synthetic_run(settings: Settings, provider: Provider, metrics: dict, *, stage):
    scale = stage == "scale"
    minimal = stage == "minimal" and settings.is_official_openai
    supported = {"Python": PYTHON, **(SCALE_SUPPORTED if scale else {})}
    labels = ("Python",) if minimal else (
        ("Python", "Docker", *SCALE_SUPPORTED, *SCALE_ABSENT) if scale else ("Python", "Docker")
    )
    job = "Requirements\n" + "\n".join(f"- {label}" for label in labels)
    with TemporaryDirectory(prefix="proofcv-live-") as folder:
        store = Storage(Path(folder) / "proofcv.sqlite3")
        store.initialize()
        resume = "\n".join([*supported.values(), *(() if minimal else (CONTAINERS,))])
        master, _ = add_document(store, "Synthetic master.txt", resume.encode(), SourceType.RESUME)
        notes, _ = add_document(store, "Synthetic team.txt",
                                b"The class team tried Docker. Candidate leadership and personal Docker use are unconfirmed.",
                                SourceType.DOCUMENT)
        profile = Profile(name="Alex Sample", contact="alex@example.test", original=resume,
                          sources=(master.source_id, notes.source_id))
        store.save_profile(profile)
        metrics["stage"] = "extraction"
        run = await start_run(store, profile, job, settings)
        passed(tuple(row.label for row in run.requirements) == labels and all(
            job[start:end] == row.excerpt for row in run.requirements for start, end in row.source_ranges),
            "extraction_gate", "Synthetic requirement extraction did not preserve every criterion and exact posting range.")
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
            matches = {row.label: match for row, match in zip(run.requirements, run.matches, strict=True)}
            if scale:
                metrics["scale"] = scale_results(store, run, matches, supported)
            stopped = next((reason for reason in metrics["stops"] if reason != "assessed"), "agent_gate")
            passed(not run.pending_requirements, stopped,
                   STOP_REASONS.get(stopped, "The synthetic investigation stopped before completing the assessment."))
            passed(any(item.get("span_ids") and not item.get("error") for item in metrics["mcp"]),
                   "mcp_gate", "The model returned no successful evidence action with real MCP results.")
            python = matches["Python"]
            docker = matches.get("Docker")
            passed(python.status == Status.DIRECT and python.span_ids and (docker is None or docker.status != Status.DIRECT),
                   "scoring_gate", "The investigation did not support Python or overstated the team-only Docker evidence.")
            observed = {key for action in metrics["mcp"] for key in action.get("span_ids", ()) if not action.get("error")}
            span_id = next((key for key in python.span_ids
                           if (found := read_span(store, run.run_id, key, exact=True)) and PYTHON in found[1].excerpt), "")
            passed(span_id and (not minimal or span_id in observed), "citation_gate",
                   "The Python assessment did not cite the exact candidate statement observed through MCP.")
            if scale:
                passed(metrics["scale"]["supported_with_exact_citations"] == len(supported)
                       and not metrics["scale"]["false_positive"] and not metrics["scale"]["invalid_citations"],
                       "scale_scoring_gate", "The scale run missed expected evidence or credited an unsupported criterion.")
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
                   and bad.verdict == Verdict.REJECTED, provider.last_error or "verification_gate",
                   STOP_REASONS.get(provider.last_error,
                                    "The independent live verifier did not support the exact claim and reject the inflated claim."))
            if stage == "minimal":
                return
            observed = set()
            adaptive = False
            for item in metrics["mcp"]:
                ids = set(item.get("span_ids", ()))
                adaptive |= bool(observed and item.get("query") and ids - observed)
                adaptive |= bool(item["action"] == "read_span" and ids & observed)
                observed.update(ids)
            passed(scale or adaptive or bool(docker.span_ids and set(docker.span_ids) & observed),
                   "adaptation_gate", "The run did not demonstrate follow-up using observed evidence.")
            metrics["stage"] = "generation"
            run, draft = await generate(store, run, provider)
            metrics["draft_verdicts"] = dict(Counter(f"{claim.verifier or 'local'}:{claim.verdict}" for claim in draft.claims))
            if local_reasons := Counter(claim.reason for claim in draft.claims if not claim.verifier and claim.reason):
                metrics["draft_local_reasons"] = dict(local_reasons)
            kept = tuple(claim for claim in draft.claims if claim.verifier == "live" and claim.verdict == Verdict.SUPPORTED)
            passed(kept, "draft_gate", "Generation did not produce any independently verified live lines.")
            metrics["stage"] = "inflated edit"
            victim = next((claim for claim in kept if "python" in claim.text.casefold()), kept[0])
            edited = await revise(store, run, draft, victim.claim_id, INFLATED, provider)
            edit = next(claim for claim in edited.claims if claim.claim_id == victim.claim_id)
            metrics["edit_verdict"] = f"{edit.verifier or 'local'}:{edit.verdict}"
            if edit.verdict == Verdict.UNKNOWN and provider.last_error:
                metrics["edit_error"] = provider.last_error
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


def scale_results(store, run, matches, supported):
    metrics = {"expected_supported": len(supported), "expected_absent": len(SCALE_ABSENT),
               "supported_with_exact_citations": 0, "absent_not_found": 0, "false_positive": 0, "invalid_citations": 0}
    for label, match in matches.items():
        sources = [read_span(store, run.run_id, key, exact=True) for key in match.span_ids]
        metrics["invalid_citations"] += sum(source is None for source in sources)
        if label in supported and match.status == Status.DIRECT:
            metrics["supported_with_exact_citations"] += any(
                found and found[0].source_type == SourceType.RESUME and supported[label] in found[1].excerpt
                for found in sources
            )
        elif label in SCALE_ABSENT:
            metrics["absent_not_found"] += match.status == Status.NOT_FOUND
            metrics["false_positive"] += match.status in {Status.DIRECT, Status.TRANSFERABLE}
    return metrics


async def check(settings, *, attempts=12, stage="minimal", budget=None):
    started = monotonic()
    provider = Provider(settings, paid_budget=budget)
    provider.synthetic_check = True
    provider.attempt_limit = attempts
    native = settings.is_official_openai
    result = {"model": settings.model, "endpoint": settings.openai_base_url or OPENAI_ENDPOINT,
              "api": "responses" if native else "chat_completions",
              "reasoning_effort": settings.reasoning_effort if native else None,
              "schema": SCHEMA_VERSION, "test": stage, "stage": "screening"}
    try:
        await screen(settings)
        provider.require_ready()
        if stage == "r8":
            await r8_run(settings, provider, result)
        else:
            await synthetic_run(settings, provider, result, stage=stage)
        result.update(code="ready", message="Synthetic evidence tools and independent verification passed.")
    except ProviderError as exc:
        result.update(code=exc.code, message=str(exc))
    except WorkflowError:
        result.update(code="application_gate", message="A production application safety or export check failed.")
    finally:
        if native and budget and provider.client is not None:
            await provider.client.root_async_client.close()
    result.update(checked_at=datetime.now(UTC).isoformat(timespec="seconds"),
                  seconds=round(monotonic() - started, 2), **provider.usage())
    if provider.request_error:
        result["request_error"] = provider.request_error
    if budget:
        result.update(approved_usd=budget.limit / 1_000_000, reserved_usd=budget.reserved / 1_000_000)
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    with (settings.data_dir / "provider-checks.jsonl").open("a", encoding="utf-8") as log:
        log.write(json.dumps(result) + "\n")
    return Qualification(result, fingerprint(settings))


async def cli(args, settings):
    if settings.is_official_openai:
        ledger = None
        ceiling = args.max_usd
        if args.stage == "r8":
            # R8.6: a persistent cumulative ledger enforces the US$0.25 campaign cap across every
            # process and retry. The per-command allowance can never exceed the remaining campaign cap.
            ledger = Ledger(settings.data_dir / "r8-ledger.sqlite3", "r8")
            ceiling = R8_CEILING
            already = ledger.reserved()
            remaining = R8_CEILING - already
            print(json.dumps({"stage": "ledger", "campaign": "r8", "reserved_micro_usd": already,
                              "remaining_micro_usd": remaining,
                              "reserved_usd": round(already / 1_000_000, 6),
                              "remaining_usd": round(remaining / 1_000_000, 6)}), flush=True)
            if args.max_usd > remaining:
                print(json.dumps({"stage": "ledger", "code": "paid_budget",
                                  "message": "Requested allowance exceeds the remaining cumulative R8 cap."}),
                      flush=True)
                return 1
            if remaining <= 0:
                return 1
        budget = PaidBudget(args.max_usd, ledger=ledger, ceiling=ceiling)
        stages = ["minimal"]
        if args.stage in {"full", "scale"}:
            stages.extend(["full"] * args.repeat)
        if args.stage == "scale":
            stages.append("scale")
        if args.stage == "r8":
            stages = ["minimal", "r8"]
        for stage in stages:
            outcome = await check(settings, attempts=8 if stage == "minimal" else settings.model_calls,
                                  stage=stage, budget=budget)
            print(json.dumps(outcome.record), flush=True)
            if not outcome.ready(settings):
                return 1
        return 0
    remaining = 20
    models = args.model or [settings.model]
    for model in models:
        config = settings.model_copy(update={"model": model})
        qualified = await check(config, attempts=min(8, remaining))
        print(json.dumps(qualified.record), flush=True)
        remaining -= qualified.record["model_calls"]
        if qualified.ready(config):
            if args.stage == "minimal":
                return 0
            for _ in range(args.repeat):
                outcome = await check(config, attempts=config.model_calls, stage="full")
                print(json.dumps(outcome.record), flush=True)
                if not outcome.ready(config):
                    return 1
            return 0
        if remaining <= 0 or qualified.record["code"] == "authentication":
            break
    return 1


def paid_allowance(value):
    try:
        amount = Decimal(value) * 1_000_000
        if amount.is_finite() and 1 <= amount <= 5_000_000 and amount == amount.to_integral_value():
            return int(amount)
    except DecimalException:
        pass
    raise argparse.ArgumentTypeError("Enter a synthetic test allowance from 0.000001 to 5.00 USD.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", action="append", help="Configured official model ID or an exact free OpenRouter ID")
    stages = parser.add_mutually_exclusive_group()
    stages.add_argument("--stage", choices=("minimal", "full", "scale", "r8"), default="minimal")
    stages.add_argument("--full", dest="stage", action="store_const", const="full",
                        help="Run qualification followed by generation, edit and export")
    parser.add_argument("--repeat", type=int, choices=(1, 2), default=1)
    parser.add_argument("--allow-paid", action="store_true", help="Approve official OpenAI synthetic calls for this command")
    parser.add_argument("--max-usd", type=paid_allowance, help="Approved total USD allowance for this synthetic command")
    args = parser.parse_args()
    if len(args.model or ()) > 3:
        parser.error("Test at most three candidate models.")
    settings = load_settings()
    if settings.provider != "openai" or not (settings.is_official_openai or settings.is_openrouter):
        parser.error("Configure the official OpenAI or OpenRouter endpoint in .env.")
    if settings.is_official_openai:
        if settings.provider_error:
            parser.error(settings.provider_error)
        if args.model and args.model != [settings.model]:
            parser.error("Use the exact official model configured in .env.")
        if not args.allow_paid or args.max_usd is None:
            parser.error("Use --allow-paid with an explicitly approved --max-usd allowance.")
    elif args.stage in {"scale", "r8"} or args.allow_paid or args.max_usd is not None:
        parser.error("Scale, R8 and paid budget options require the official OpenAI endpoint.")
    raise SystemExit(asyncio.run(cli(args, settings)))


if __name__ == "__main__":
    main()
