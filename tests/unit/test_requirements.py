import asyncio

import httpx
import pytest
from openai import APIStatusError

from proofcv.config import Settings
from proofcv.schemas import Category
from proofcv.workflow import requirements
from proofcv.workflow.provider import Provider
from proofcv.workflow.requirements import extract, extract_report


@pytest.mark.parametrize(("status", "message"), [(401, "rejected"), (404, "model is unavailable"), (429, "rate-limiting")])
def test_extraction_explains_provider_errors(monkeypatch, status, message):
    provider = Provider(Settings())
    monkeypatch.setattr(provider, "client", object())

    async def structured(*args):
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

    async def structured(*args):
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

    async def unexpected(*args):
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


def test_enrichment_resolves_server_owned_excerpt_ids(monkeypatch):
    provider = Provider(Settings(provider="openai"))
    monkeypatch.setattr(provider, "client", object())

    async def structured(schema, instruction, data):
        return schema.model_validate({"requirements": [
            {"label": "Spreadsheets", "category": "preferred", "source_id": next(iter(data["segments"]))},
        ]})

    monkeypatch.setattr(provider, "structured", structured)
    job = "We welcome applications with spreadsheet experience."
    report = asyncio.run(extract_report(job, provider))
    assert report.method == "enriched" and report.rows[0].excerpt == job

    async def invalid(schema, instruction, data):
        return schema.model_validate({"requirements": [
            {"label": "Fabricated", "category": "required", "source_id": "fake"},
        ]})

    monkeypatch.setattr(provider, "structured", invalid)
    report = asyncio.run(extract_report("Required: Python\nAn unlabeled narrative qualification.", provider))
    assert report.error == "invalid_output" and [row.label for row in report.rows] == ["Python"]
