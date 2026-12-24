import asyncio

import httpx
import pytest
from openai import APIStatusError

from proofcv.config import Settings
from proofcv.schemas import Category
from proofcv.workflow import requirements
from proofcv.workflow.provider import Provider
from proofcv.workflow.requirements import extract
from proofcv.workflow.state import WorkflowError


@pytest.mark.parametrize(("status", "message"), [(404, "model is unavailable"), (429, "rate-limiting")])
def test_extraction_explains_provider_errors(monkeypatch, status, message):
    provider = Provider(Settings())
    monkeypatch.setattr(provider, "client", object())

    async def structured(*args):
        response = httpx.Response(status, request=httpx.Request("POST", "https://example.test"))
        raise APIStatusError("Sensitive upstream error detail", response=response, body=None)

    monkeypatch.setattr(provider, "structured", structured)
    with pytest.raises(WorkflowError, match=message) as error:
        asyncio.run(extract("Diploma in Business required.", provider))
    assert "Sensitive upstream" not in str(error.value)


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
    with pytest.raises(WorkflowError, match="did not respond"):
        asyncio.run(extract("Diploma in Business required.", provider))
    assert cancelled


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
