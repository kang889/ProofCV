import asyncio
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
