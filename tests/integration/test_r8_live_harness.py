"""R8.6 offline: drive the exact r8_run harness fixture through extraction, investigation and
scoring with a deterministic scripted provider over real local MCP. Proves the 24-criterion
journey and its gates without any paid call (the generation/export block is official-only)."""
import asyncio

from eval.compare_batches import scripted_provider
from proofcv.config import Settings
from proofcv.live_check import r8_posting, r8_run
from proofcv.schemas import Status
from proofcv.workflow.requirements import local_report

from tests.integration.test_scale_reliability import ScaleModel


def test_r8_posting_has_24_mixed_criteria():
    job, _ = r8_posting()
    rows = local_report(job).rows
    assert len(rows) == 24
    assert any(r.operator == "OR" for r in rows)
    assert any(r.operator == "AND" for r in rows)
    assert any(r.category.value == "eligibility" for r in rows)
    assert any(r.category.value == "responsibility" for r in rows)


def test_r8_run_completes_investigation_offline():
    settings = Settings(provider="openai", model="r8-harness", openai_key="offline",
                        openai_base_url="http://127.0.0.1:9/v1")
    provider = scripted_provider(settings)
    provider.client = ScaleModel()
    metrics = {}
    asyncio.run(r8_run(settings, provider, metrics))
    assert metrics["criteria"] == 24
    assert metrics["pending"] == []            # every criterion assessed (R8.1)
    assert metrics["scores"].get("direct", 0) >= 10
    # The scale model credits each matched alternative; absent and team-only stay unsupported.
    assert "not_found" in metrics["scores"]
