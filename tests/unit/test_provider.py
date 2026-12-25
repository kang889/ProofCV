import asyncio
from datetime import UTC, datetime
from types import SimpleNamespace

import httpx
import pytest
from langchain_core.messages import AIMessage
from openai import APIStatusError

from proofcv.config import Settings
from proofcv.workflow.provider import Provider, ProviderError


def test_transient_retry_counts_both_attempts(store, sample):
    _, run, _ = sample
    provider = Provider(Settings())
    provider.attach_budget(store, run.run_id, "investigation")
    request = httpx.Request("POST", "https://example.test")

    async def transient(_):
        if provider.calls == 1:
            response = httpx.Response(429, headers={"Retry-After": "0"}, request=request)
            raise APIStatusError("Untrusted response", response=response, body=None)
        return AIMessage(content="fixture", response_metadata={"model_name": "test/model"})

    asyncio.run(provider.invoke(SimpleNamespace(ainvoke=transient), []))
    assert store.model_attempts(run.run_id) == {"investigation": 2}
    assert provider.usage()["actual_models"] == ["test/model"]

    async def invalid(_):
        response = httpx.Response(401, request=request)
        raise APIStatusError("Untrusted response", response=response, body=None)

    with pytest.raises(ProviderError) as failure:
        asyncio.run(provider.invoke(SimpleNamespace(ainvoke=invalid), []))
    assert failure.value.code == "authentication"
    assert store.model_attempts(run.run_id) == {"investigation": 3}


def test_revised_budget_requires_recorded_approval(store, sample):
    _, run, _ = sample
    provider = Provider(Settings(investigation_calls=1, model_calls=1))
    provider.attach_budget(store, run.run_id, "investigation")
    assert provider.reserve() and not provider.reserve()
    store.save_run(run.model_copy(update={"budgets": {"approved_model_calls": 2, "approved_investigation_calls": 2}}))
    provider.attach_budget(store, run.run_id, "investigation")
    assert provider.reserve() and not provider.reserve()


def test_openrouter_refuses_unqualified_or_random_routes_and_keeps_price_limits():
    from proofcv.live_check import Qualification, fingerprint

    settings = Settings(provider="openai", model="fake/model:free", openai_key="offline",
                        openai_base_url="https://openrouter.ai/api/v1")
    provider = Provider(settings)
    assert provider.client.extra_body["provider"] == {
        "require_parameters": True, "allow_fallbacks": False,
        "max_price": {"prompt": 0, "completion": 0, "request": 0},
    }
    with pytest.raises(ProviderError, match="Test the configured"):
        provider.require_ready()
    random_router = Provider(settings.model_copy(update={"model": "openrouter/free"}))
    with pytest.raises(ProviderError, match="exact free"):
        random_router.require_ready()
    provider.qualified = Qualification({"code": "ready", "checked_at": datetime.now(UTC).isoformat()},
                                       fingerprint(settings))
    provider.require_ready()
    assert not provider.qualified.ready(settings.model_copy(update={"model": "different/model:free"}))

    async def wrong_route(_):
        return AIMessage(content="", response_metadata={"model_name": "different/model:free"})

    with pytest.raises(ProviderError, match="different model"):
        asyncio.run(provider.invoke(SimpleNamespace(ainvoke=wrong_route), []))
    with pytest.raises(ProviderError, match="Test the configured"):
        provider.require_ready()
