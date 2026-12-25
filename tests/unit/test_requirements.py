import asyncio

import httpx
import pytest
from openai import APIStatusError

from proofcv.config import Settings
from proofcv.schemas import Category
from proofcv.workflow import requirements
from proofcv.workflow.provider import Provider
from proofcv.workflow.requirements import extract, extract_report


@pytest.mark.parametrize(("status", "message"), [
    (401, "rejected"), (403, "denied"), (404, "model is unavailable"), (429, "rate-limiting"),
])
def test_extraction_explains_provider_errors(monkeypatch, status, message):
    provider = Provider(Settings())
    monkeypatch.setattr(provider, "client", object())

    async def structured(*args, **kwargs):
        response = httpx.Response(status, request=httpx.Request("POST", "https://example.test"))
        raise APIStatusError("Sensitive upstream error detail", response=response, body=None)

    monkeypatch.setattr(provider, "structured", structured)
    report = asyncio.run(extract_report("Required: Python\nOther details are in this narrative.", provider))
    assert message in report.notice and report.rows[0].label == "Python"
    assert "Sensitive upstream" not in report.notice


def test_extraction_stops_waiting_for_provider(monkeypatch):
    provider = Provider(Settings())
    monkeypatch.setattr(provider, "client", object())
    monkeypatch.setattr(requirements, "EXTRACTION_TIMEOUT_SECONDS", 0.01)
    cancelled = False

    async def structured(*args, **kwargs):
        nonlocal cancelled
        try:
            await asyncio.Event().wait()
        finally:
            cancelled = True

    monkeypatch.setattr(provider, "structured", structured)
    report = asyncio.run(extract_report("Diploma in Business required.", provider))
    assert cancelled and report.error == "timeout"


def test_demo_extracts_posting_bullets_with_exact_excerpts():
    job = (
        "Key Responsibilities\n\n"
        "- Project Suppor&#x74;**:** Maintain project records.\n\n"
        "Requirements\n\n"
        "- Comfortable with spreadsheets.\n"
        "- Familiarity with SQL will be an advantage.\n\n"
        "Other information\n"
        "- Contact the office for details."
    )
    rows = asyncio.run(extract(job, Provider(Settings())))
    assert [(row.label, row.category) for row in rows] == [
        ("Project Support", Category.RESPONSIBILITY),
        ("Comfortable with spreadsheets.", Category.REQUIRED),
        ("Familiarity with SQL will be an advantage.", Category.PREFERRED),
    ]
    assert rows[0].excerpt == "- Project Suppor&#x74;**:** Maintain project records."


def test_structured_posting_needs_no_provider_and_keeps_all_bullets(monkeypatch):
    from pathlib import Path
    job = Path("tests/fixtures/intake-posting.txt").read_text(encoding="utf-8")
    provider = Provider(Settings(provider="openai"))
    monkeypatch.setattr(provider, "client", object())

    async def unexpected(*args, **kwargs):
        raise AssertionError("Structured posting called the provider")

    monkeypatch.setattr(provider, "structured", unexpected)
    result = asyncio.run(extract_report(job, provider))
    assert result.method == "local" and not result.error and result.unresolved == 0
    assert len(result.rows) == 17
    assert [sum(row.category == category for row in result.rows)
            for category in (Category.RESPONSIBILITY, Category.REQUIRED, Category.PREFERRED)] == [6, 10, 1]
    assert all(job[start:end] == row.excerpt for row in result.rows for start, end in row.source_ranges)
    assert any(row.operator == "OR" for row in result.rows)
    assert any(row.minimum == "2 years" for row in result.rows)


@pytest.mark.parametrize("style", ["plain", "dash", "numbered", "lettered", "crlf", "wrapped"])
def test_equivalent_list_formats_keep_semantics_and_raw_offsets(monkeypatch, style):
    from pathlib import Path
    original = Path("tests/fixtures/intake-posting.txt").read_text(encoding="utf-8")
    lines = original.splitlines()
    for index, line in enumerate(lines):
        if not line.startswith("- "):
            continue
        prefix = {"plain": "", "dash": "\u2013 ", "numbered": f"({index + 1}) ",
                  "lettered": f"{chr(97 + index)}. "}.get(style, "- ")
        lines[index] = prefix + line[2:]
    job = "\n".join(lines)
    if style == "wrapped":
        job = job.replace("Prepare materials", "Prepare\n  materials", 1)
    if style == "crlf":
        job = job.replace("Key Responsibilities", "**Key\xa0Responsibilities:**").replace("\n", "\r\n")
    provider = Provider(Settings(provider="openai"))
    monkeypatch.setattr(provider, "client", object())

    async def unexpected(*args, **kwargs):
        raise AssertionError("A complete formatted posting called the provider")

    monkeypatch.setattr(provider, "structured", unexpected)
    baseline = asyncio.run(extract_report(original, provider))
    result = asyncio.run(extract_report(job, provider))
    assert result.unresolved == 0
    semantics = lambda rows: [(r.label, r.category, r.operator, r.alternatives, r.minimum) for r in rows]
    assert len(result.rows) == 17 and semantics(result.rows) == semantics(baseline.rows)
    assert all(job[start:end] == row.excerpt for row in result.rows for start, end in row.source_ranges)
    if style == "wrapped":
        assert "\n  materials" in result.rows[0].excerpt


def test_enrichment_resolves_server_owned_excerpt_ids(monkeypatch):
    provider = Provider(Settings(provider="openai"))
    monkeypatch.setattr(provider, "client", object())

    async def structured(schema, instruction, data, **kwargs):
        return schema.model_validate({"requirements": [
            {"label": "Spreadsheets", "category": "preferred", "source_id": next(iter(data["segments"]))},
        ]})

    monkeypatch.setattr(provider, "structured", structured)
    job = "We welcome applications with spreadsheet experience."
    report = asyncio.run(extract_report(job, provider))
    assert report.method == "enriched" and report.rows[0].excerpt == job

    async def invalid(schema, instruction, data, **kwargs):
        return schema.model_validate({"requirements": [
            {"label": "Fabricated", "category": "required", "source_id": "fake"},
        ]})

    monkeypatch.setattr(provider, "structured", invalid)
    report = asyncio.run(extract_report("Required: Python\nAn unlabeled narrative qualification.", provider))
    assert report.error == "invalid_output" and [row.label for row in report.rows] == ["Python"]


def test_duplicate_ranges_and_unknown_sections_survive_local_review():
    long = "Experience with " + "document handling " * 145
    job = "\n".join(["Requirements", "- Python", "- Python", long, "### Department notes",
                     "This might be a criterion.", "Benefits", "Daily lunch.", "Nice to have", "- SQL"])
    report = requirements.local_report(job)
    assert [row.label for row in report.rows[:2]] == ["Python", "Python"]
    assert len({row.requirement_id for row in report.rows}) == 4
    assert report.rows[2].excerpt == long and report.rows[-1].category == Category.PREFERRED
    assert [item.raw for item in report.pending] == ["### Department notes", "This might be a criterion."]
    assert report.excluded == 1
    assert all(job[a:b] == row.excerpt for row in report.rows for a, b in row.source_ranges)
    assert requirements.local_report(job).rows == report.rows


def test_explicit_limit_preserves_the_entire_candidate_set():
    job = "Requirements\n" + "\n".join(f"- Skill {n}" for n in range(31))
    report = requirements.local_report(job)
    assert len(report.rows) == 31 and report.notice and not report.pending


def test_failed_retry_and_partial_merge_use_saved_run(store, sample, monkeypatch):
    from proofcv.workflow import service
    from proofcv.workflow.provider import ProviderError

    profile, _, _ = sample
    settings = Settings(provider="openai", model="test-model")
    job = "Required: Python\nUnstructured spreadsheets qualification.\nPossible teamwork qualification."
    run = asyncio.run(service.start_run(store, profile, job, settings))
    first = asyncio.run(service.retry_extraction(store, run.run_id, settings))
    assert first.extraction["error"] == "configuration" and first.requirements == run.requirements

    provider = Provider(settings)
    monkeypatch.setattr(provider, "client", object())
    monkeypatch.setattr(service, "provider_for", lambda *args: provider)

    async def flaky(schema, instruction, data, **kwargs):
        assert store.load_run(run.run_id)[0].requirements == run.requirements
        assert provider.reserve()
        if store.model_attempts(run.run_id)["extraction"] == 1:
            raise ProviderError("timeout", "Synthetic timeout.")
        return schema.model_validate({"requirements": [
            {"label": "Spreadsheets", "category": "preferred", "source_id": next(iter(data["segments"]))},
            {"label": "Invalid", "category": "required", "source_id": "unknown"},
        ]})

    monkeypatch.setattr(provider, "structured", flaky)
    timed = asyncio.run(service.retry_extraction(store, run.run_id, settings))
    assert timed.requirements == run.requirements and timed.extraction["error"] == "timeout"
    merged = asyncio.run(service.retry_extraction(store, run.run_id, settings))
    assert merged.extraction["error"] == "invalid_output" and merged.extraction["unresolved"] == 1
    assert [row.label for row in merged.requirements] == ["Python", "Spreadsheets"]
    assert store.load_run(run.run_id)[1] == job and store.model_attempts(run.run_id) == {"extraction": 2}
