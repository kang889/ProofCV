import asyncio
from datetime import UTC, datetime

from streamlit.testing.v1 import AppTest

from proofcv.config import Settings
from proofcv.ingest.intake import attach, import_input, load_intake
from proofcv.live_check import Qualification, fingerprint
from proofcv.workflow.provider import Provider, ProviderError
from proofcv.workflow.service import start_run


def test_timeout_keeps_local_review_available_after_reload(store, monkeypatch):
    from proofcv import config
    from proofcv.workflow import service

    settings = Settings(data_dir=store.path.parent, provider="openai", model="synthetic-test", openai_key="fixture",
                        openai_base_url="http://127.0.0.1:9/v1")
    monkeypatch.setattr(config, "load_settings", lambda: settings)
    intake = attach(load_intake(store), import_input(store, "master_resume", "text", "Alex Sample\nUsed Python."))
    store.save_intake(intake)
    job = "Required: Python\nThis narrative needs review."
    run = asyncio.run(start_run(store, store.candidate(), job, settings))
    store.save_intake(intake.model_copy(update={"run_id": run.run_id}))
    provider = Provider(settings)

    async def timeout(*args, **kwargs):
        assert provider.reserve()
        raise ProviderError("timeout", "The configured provider timed out.")

    monkeypatch.setattr(provider, "structured", timeout)
    monkeypatch.setattr(service, "provider_for", lambda *args: provider)
    app = AppTest.from_file("src/proofcv/ui/app.py").run()
    app.session_state["live_qualification"] = Qualification(
        {"code": "ready", "checked_at": datetime.now(UTC).isoformat()}, fingerprint(settings),
    )
    next(button for button in app.button if button.label == "Open saved analysis").click().run()
    next(button for button in app.button if button.label == "Retry AI interpretation").click().run()
    assert not app.exception
    assert any("timed out" in item.value and "saved" in item.value for item in app.warning)
    reopened = AppTest.from_file("src/proofcv/ui/app.py").run()
    next(button for button in reopened.button if button.label == "Open saved analysis").click().run()
    assert not reopened.exception
    assert any(item.value.startswith("1 criterion found") for item in reopened.caption)
    assert any("timed out" in item.value for item in reopened.warning)
    assert store.load_run(run.run_id)[1] == job
    assert store.model_attempts(run.run_id) == {"extraction": 1}
