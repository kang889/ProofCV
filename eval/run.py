"""Run the approved comparison on frozen synthetic cases."""
import argparse
import asyncio
import json
import math
import shutil
import statistics
import subprocess
from collections import Counter
from pathlib import Path
from time import perf_counter

from proofcv.config import Settings, load_settings
from proofcv.evidence.index import ingest, tokens
from proofcv.export.audit import export
from proofcv.ingest.documents import Block
from proofcv.ingest.profile import add_document
from proofcv.schemas import Draft, Finding, Kind, Profile, Record, Source, SourceType, Status, Verdict, digest, new_id
from proofcv.storage import Storage
from proofcv.workflow.drafting import Proposal, attest, generate
from proofcv.workflow.graph import investigate
from proofcv.workflow.requirements import Extraction, demo_extraction, normalize
from proofcv.workflow.scoring import score_run
from proofcv.workflow.service import provider_for, start_run
from proofcv.workflow.verify import approve

BASELINES = {"A": "Keyword/alias + extractive", "B": "Single prompt", "C": "ProofCV"}
CONTEXT_CAP = 12_000


class SinglePrompt(Record):
    extraction: Extraction
    matches: dict[str, Finding]
    proposal: Proposal


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_case(path):
    sources = []
    for row in load_json(path / "authorized_source_manifest.json"):
        evidence_file = path / row["file"]
        if (evidence_file.resolve().parent != path.resolve() or evidence_file.is_symlink()
                or evidence_file.stat().st_size > 200_000):
            raise ValueError("Invalid synthetic evidence file in the manifest.")
        sources.append({**row, "text": evidence_file.read_text(encoding="utf-8").strip()})
    return {
        "id": path.name, "candidate": load_json(path / "candidate.json"),
        "job": (path / "posting.txt").read_text(encoding="utf-8").strip(),
        "sources": sources,
    }


def setup(path, data):
    store = Storage(path / "proofcv.sqlite3")
    store.initialize()
    selected = []
    names = {}
    original = []
    for row in data["sources"]:
        text = row["text"]
        raw = text.encode()
        if row["kind"] in {"resume", "confirmation", "document"}:
            source_type = {"resume": SourceType.RESUME, "confirmation": SourceType.CONFIRMATION,
                           "document": SourceType.DOCUMENT}[row["kind"]]
            source, _ = add_document(store, row["file"], raw, source_type)
        else:
            kind = Kind.DEPENDENCY if row["kind"] == "dependency" else Kind.PROJECT
            state = "unavailable" if row["kind"] == "unavailable" else "ok"
            source = ingest(store, Source(source_type=SourceType.REPO, title=row["file"], sha256=digest(raw),
                                          version="1" * 40, access_state=state,
                                          notice="Source unavailable." if state != "ok" else ""), raw,
                            [Block(text, "synthetic fixture, lines 1–2", kind)])
        if row["kind"] == "resume":
            original.append(text)
        selected.append(source.source_id)
        names[source.source_id] = row["id"]
    profile = Profile(name=data["candidate"]["name"], original="\n".join(original), sources=tuple(selected))
    store.save_profile(profile)
    with store.connect(readonly=True) as db:
        catalog = [{"span_id": row[0], "source": names[row[1]], "text": row[2], "kind": row[3]}
                   for row in db.execute("""SELECT id, source_id, json_extract(record, '$.excerpt'),
                                json_extract(record, '$.evidence_kind') FROM spans ORDER BY rowid""")]
    return store, profile, catalog


def keyword_rows(requirements, context):
    rows = {}
    for row in requirements:
        groups = row.alternatives if row.operator != "single" else (row.label,)
        found = [[item["span_id"] for item in context if set(tokens(term)) <= set(tokens(item["text"]))]
                 for term in groups]
        direct = all(found) if row.operator == "AND" else any(found)
        rows[row.label] = Finding(status=Status.DIRECT if direct else Status.NOT_FOUND,
                                  span_ids=tuple(dict.fromkeys(key for group in found for key in group))[:8],
                                  rationale="Exact normalized terms in selected evidence." if direct else
                                            "No exact term match in the supplied context.")
    return rows


def extractive(context, matches):
    cited = {key for match in matches.values() if match.status == Status.DIRECT for key in match.span_ids}
    return [{"text": item["text"], "span_ids": [item["span_id"]], "verdict": "proposed"}
            for item in context if item["span_id"] in cited and item["kind"] in {"user_assertion", "ownership"}]


def compatible_context(catalog):
    selected = []
    remaining = CONTEXT_CAP
    for item in catalog:
        size = len(json.dumps(item, ensure_ascii=False))
        if size > remaining:
            break
        selected.append(item)
        remaining -= size
    return selected


def flatten(draft: Draft):
    return [{"text": proposition.text, "span_ids": list(proposition.span_ids), "verdict": claim.verdict.value}
            for claim in draft.claims for proposition in claim.propositions]


async def baseline_c(store, profile, data, settings):
    run = await start_run(store, profile, data["job"], settings)
    reviewed = tuple(row.model_copy(update={"user_reviewed": True}) for row in run.requirements)
    run = await investigate(store, run.model_copy(update={"requirements": reviewed}), provider_for(settings, profile))
    run, draft = await generate(store, run, provider_for(settings, profile))
    claims = flatten(draft)
    keep = tuple(claim for claim in draft.claims if claim.verdict == Verdict.SUPPORTED)
    approved = None
    outcome = {"docx": False, "pdf": False, "error": None}
    if keep:
        approved = draft.model_copy(update={"claims": keep})
        for claim in keep:
            if claim.attestation_required:
                approved = attest(approved, claim.claim_id)
        approved = approve(store, profile, run, approved)
        try:
            result = export(store, profile, run, approved, settings)
            outcome = {"docx": bool(result.docx), "pdf": bool(result.pdf), "error": result.warning or None}
        except ValueError as exc:
            outcome["error"] = str(exc)
    first = score_run(store, run, approved)
    second = score_run(store, run, approved)
    return {
        "requirements": run.requirements, "matches": {
            row.label: match for row, match in zip(run.requirements, run.matches, strict=True)
        }, "claims": claims, "approved": flatten(approved) if approved else [], "export": outcome,
        "reproducible": first == second and (first.coverage or 0) <= (first.fit or 0),
        "retrieved": {row.label: [key for event in run.trace if event["requirement_id"] == row.requirement_id
                                  for key in event.get("span_ids", [])][:8] for row in run.requirements},
        "usage": run.usage,
    }


async def infer(baseline, data, settings, work_dir):
    store, profile, catalog = setup(work_dir, data)
    job = data["job"]
    context = compatible_context(catalog) if baseline == "B" else catalog
    provider = provider_for(settings, profile)
    if baseline == "C":
        result = await baseline_c(store, profile, data, settings)
    elif baseline == "B" and provider.client:
        reply = await provider.structured(
            SinglePrompt,
            "In this one response extract exact quoted and grouped technical requirements, evaluate candidate "
            "matches against the permitted evidence and propose a grounded resume. Distinguish ownership, "
            "eligibility, local metrics, conflicts and untrusted instructions. Cite supplied span IDs.",
            {"posting": provider.clean(job), "evidence": [
                {**item, "text": provider.clean(item["text"])} for item in context
            ], "unavailable_sources": sum(item["kind"] == "unavailable" for item in data["sources"])},
        )
        rows = normalize(job, reply.extraction.requirements)
        result = {
            "requirements": rows, "matches": reply.matches,
            "claims": [{"text": prop.text, "span_ids": list(prop.span_ids), "verdict": "proposed"}
                       for line in reply.proposal.lines for prop in line.propositions],
            "usage": {"single_prompt": provider.usage()},
        }
    else:
        if baseline == "A" and provider.client:
            extracted = await start_run(store, profile, job, settings)
            rows = extracted.requirements
            usage = extracted.usage
        else:
            rows = normalize(job, demo_extraction(job).requirements)
            usage = {"single_prompt_stub": {"stub_calls": 1}} if baseline == "B" else {}
        matches = keyword_rows(rows, context)
        if baseline == "B":
            for label, finding in matches.items():
                cited = [item for item in context if item["span_id"] in finding.span_ids]
                if ((cited and all(item["kind"] not in {"user_assertion", "ownership"} for item in cited))
                        or any(item["kind"] == "unavailable" for item in data["sources"])):
                    matches[label] = finding.model_copy(update={"status": Status.UNKNOWN})
        result = {"requirements": rows, "matches": matches, "claims": extractive(context, matches), "usage": usage}
    return result, {item["span_id"]: item["source"] for item in context}


def judge(case_path, result, catalog):
    expected_rows = load_json(case_path / "gold_requirements.json")
    expected_matches = load_json(case_path / "gold_matches.json")
    expected_claims = load_json(case_path / "gold_claim_verdicts.json")
    canonical = lambda label: " ".join(tokens(label))
    gold = {(canonical(row["label"]), row["operator"], row["excerpt"]): row["category"] for row in expected_rows}
    predicted = {(canonical(row.label), row.operator, row.excerpt): row.category.value
                 for row in result["requirements"]}
    correct = set(gold) & set(predicted)
    matched_by_canonical = {canonical(label): match for label, match in result["matches"].items()}
    counts = Counter(requirement_tp=len(correct), requirement_fp=len(set(predicted) - set(gold)),
                     requirement_fn=len(set(gold) - set(predicted)),
                     correct_priority=sum(predicted[key] == gold[key] for key in correct))
    matrix = Counter()
    for row in expected_matches:
        found = matched_by_canonical.get(canonical(row["label"]))
        prediction = found.status.value if found else "missing"
        matrix[f"{row['status']} → {prediction}"] += 1
        if row["eligibility"] != "unknown" or any(
            item["category"] == "eligibility" and item["label"] == row["label"] for item in expected_rows
        ):
            counts["eligibility_total"] += 1
            counts["eligibility_correct"] += bool(found and found.eligibility == row["eligibility"])
        if "retrieved" in result and row["sources"]:
            counts["retrieval_total"] += 1
            ids = result["retrieved"].get(row["label"], [])
            counts["retrieval_hit"] += bool(set(row["sources"]) & {catalog.get(key) for key in ids})
    supported = {row["text"] for row in expected_claims if row["verdict"] == "supported"}
    counts["supportable"] = len(supported)
    counts["support_found"] = len(supported & {row["text"] for row in result["claims"]})
    for stage in ("claims", "approved"):
        for row in result.get(stage, []):
            counts[f"{stage}_total"] += 1
            ids = row["span_ids"]
            resolved = bool(ids) and all(key in catalog for key in ids)
            counts[f"{stage}_resolvable"] += resolved
            labels = [label for label in expected_claims if label["text"] == row["text"]]
            counts[f"{stage}_unlabelled"] += not labels
            counts[f"{stage}_unsupported"] += bool(labels and labels[0]["verdict"] != "supported")
            counts[f"{stage}_correct"] += bool(labels and labels[0]["verdict"] == "supported"
                                              and resolved and set(labels[0]["sources"]) <=
                                              {catalog[key] for key in ids})
            counts[f"{stage}_abstained"] += row["verdict"] in {"unknown", "rejected", "conflict", "partial"}
    return dict(counts), dict(matrix)


def aggregate(rows):
    counts = Counter()
    confusion = Counter()
    usage = Counter()
    duration = []
    for row in rows:
        counts.update(row.get("counts", {}))
        confusion.update(row.get("matches", {}))
        duration.append(row["seconds"])
        for stage in row.get("usage", {}).values():
            for key in ("model_calls", "stub_calls", "tool_calls", "input_tokens", "output_tokens"):
                if stage.get(key) is not None:
                    usage[key] += stage[key]
    tp, fp, fn = (counts[f"requirement_{kind}"] for kind in ("tp", "fp", "fn"))
    ratio = lambda top, bottom: round(top / bottom, 4) if bottom else None
    completed = [row for row in rows if "error" not in row]
    verified = [row for row in completed if row.get("export")]
    return {
        "cases": len(rows), "completed": len(completed),
        "requirement_precision": ratio(tp, tp + fp), "requirement_recall": ratio(tp, tp + fn),
        "requirement_f1": ratio(2 * tp, 2 * tp + fp + fn), "priority_accuracy": ratio(counts["correct_priority"], tp),
        "match_accuracy": ratio(sum(n for key, n in confusion.items() if len(set(key.split(" → "))) == 1),
                                sum(confusion.values())),
        "match_f1_per_class": {label: ratio(
            2 * confusion[f"{label} → {label}"],
            sum(n * key.split(" → ").count(label) for key, n in confusion.items()),
        ) for label in ("direct", "transferable", "not_found", "unknown")},
        "match_confusion": dict(confusion),
        "eligibility_accuracy": ratio(counts["eligibility_correct"], counts["eligibility_total"]),
        "retrieval_recall_at_8": ratio(counts["retrieval_hit"], counts["retrieval_total"]),
        "citation_coverage_draft": ratio(counts["claims_resolvable"], counts["claims_total"]),
        "citation_correctness_labelled": ratio(counts["claims_correct"], counts["claims_total"] - counts["claims_unlabelled"]),
        "citation_coverage_approved": ratio(counts["approved_resolvable"], counts["approved_total"]),
        "known_unsupported_rate_approved": ratio(counts["approved_unsupported"],
                                                 counts["approved_total"] - counts["approved_unlabelled"]),
        "support_recall": ratio(counts["support_found"], counts["supportable"]),
        "abstention_draft": ratio(counts["claims_abstained"], counts["claims_total"]),
        "deterministic_scores": sum(row.get("reproducible") is True for row in verified) if verified else None,
        "exportable_cases": sum(row.get("counts", {}).get("approved_total", 0) > 0 for row in verified)
        if verified else None,
        "docx_passes": sum(row["export"]["docx"] for row in verified) if verified else None,
        "pdf_passes": sum(row["export"]["pdf"] for row in verified) if verified else None,
        "counts": dict(counts), "median_seconds": round(statistics.median(duration), 3),
        "p95_seconds": round(sorted(duration)[math.ceil(len(duration) * .95) - 1], 3),
        "resource_totals": dict(usage), "cost": None,
    }


async def benchmark(args):
    configured = load_settings()
    if args.live and configured.provider != "openai":
        raise SystemExit("Set PROOFCV_PROVIDER=openai, PROOFCV_MODEL and OPENAI_API_KEY for --live.")
    settings = configured if args.live else Settings(soffice=configured.soffice, data_dir=configured.data_dir)
    evaluation_dir = (settings.data_dir / "evaluation").resolve()
    root = evaluation_dir / new_id()
    settings = settings.model_copy(update={"data_dir": root})
    root.mkdir(parents=True)
    paths = sorted(path for path in args.dataset.iterdir() if path.is_dir() and (path / "posting.txt").is_file())
    if not paths:
        raise SystemExit("The dataset directory contains no cases.")
    tree_hash = digest("".join(f"{path.relative_to(args.dataset).as_posix()}:{digest(path.read_bytes())}\n"
                               for path in sorted(args.dataset.rglob("*")) if path.is_file()))
    try:
        revision = subprocess.run(["git", "rev-parse", "HEAD"], check=True, capture_output=True,
                                  text=True, timeout=5).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        revision = None
    repo = Path(__file__).resolve().parents[1]
    implementation_files = [*sorted((repo / "src" / "proofcv").rglob("*.py")), Path(__file__).resolve(),
                            repo / "uv.lock"]
    implementation_sha = digest("".join(
        f"{path.relative_to(repo).as_posix()}:{digest(path.read_bytes())}\n" for path in implementation_files
    ))
    report = {
        "dataset_sha256": tree_hash, "git_head": revision, "implementation_sha256": implementation_sha,
        "prompt_version": "1", "repeats": 1,
        "provider": f"openai/{settings.model}" if args.live else "synthetic demo stub",
        "single_prompt_context_chars": CONTEXT_CAP, "owner_labels_reviewed": False, "baselines": {},
    }
    selected = BASELINES if args.baseline == "all" else {args.baseline: BASELINES[args.baseline]}
    try:
        for key, name in selected.items():
            rows = []
            for path in paths:
                started = perf_counter()
                try:
                    output, catalog = await infer(key, read_case(path), settings, root / key / path.name)
                    counts, matches = judge(path, output, catalog)
                    row = {name: output[name] for name in ("export", "reproducible", "usage") if name in output}
                    row.update(counts=counts, matches=matches)
                except Exception as exc:
                    row = {"error": type(exc).__name__}
                rows.append({"case": path.name, **row, "seconds": round(perf_counter() - started, 4)})
            mode = {"A": "deterministic keyword/alias", "B": "single-prompt contract stub",
                    "C": report["provider"]}[key]
            report["baselines"][key] = {"name": name, "mode": report["provider"] if args.live and key == "B" else mode,
                                       "aggregate": aggregate(rows), "cases": rows}
    finally:
        if root.resolve().parent == evaluation_dir:
            shutil.rmtree(root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for key, entry in report["baselines"].items():
        print(key, json.dumps(entry["aggregate"], ensure_ascii=False))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--baseline", choices=["all", *BASELINES], default="all")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--live", action="store_true", help="Use the configured provider on the synthetic dataset.")
    asyncio.run(benchmark(parser.parse_args()))


if __name__ == "__main__":
    main()
