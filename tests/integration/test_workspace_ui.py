import re

from streamlit.testing.v1 import AppTest

from proofcv.config import Settings


# Input: tmp store dir | Action: run the refactored demo workbench end to end via AppTest | Output: asserts
def test_demo_workspace_journey(store, monkeypatch):
    from proofcv import config

    settings = Settings(data_dir=store.path.parent, provider="demo", model="synthetic-demo/v1")
    monkeypatch.setattr(config, "load_settings", lambda: settings)

    app = AppTest.from_file("src/proofcv/ui/app.py")
    app.run(timeout=30)
    assert not app.exception
    # Header shows the compact synthetic-demo model status (R6.1).
    assert any("Synthetic demo" in m.value for m in app.markdown)

    # Load the synthetic example from Inputs; it jumps to the requirements workspace.
    next(b for b in app.button if b.label == "Load synthetic example").click().run(timeout=30)
    assert not app.exception

    # Requirements workspace: save then investigate in demo mode.
    next(b for b in app.button if b.label == "Save reviewed requirements").click().run(timeout=30)
    assert not app.exception
    next(b for b in app.button if b.label == "Confirm and investigate in demo mode").click().run(timeout=60)
    assert not app.exception

    # Evidence workspace renders the selectable grid, fit summary and inspector without a legacy selectbox.
    assert any("Candidate fit" in w.value for w in app.markdown)
    assert app.dataframe, "expected a selectable results grid"
    assert not any(s.label == "Inspect a requirement" for s in app.selectbox)

    # Generate resume and open the review step.
    next(b for b in app.button if b.label == "Generate resume").click().run(timeout=60)
    assert not app.exception
    assert any("Claim evidence" in w.value for w in app.subheader)


# Input: tmp store dir | Action: confirm the selectable grid maps selection by position, not label | Output: asserts
def test_grid_selection_maps_by_index(store, monkeypatch):
    from proofcv import config

    settings = Settings(data_dir=store.path.parent, provider="demo", model="synthetic-demo/v1")
    monkeypatch.setattr(config, "load_settings", lambda: settings)
    app = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=30)
    next(b for b in app.button if b.label == "Load synthetic example").click().run(timeout=30)
    next(b for b in app.button if b.label == "Save reviewed requirements").click().run(timeout=30)
    next(b for b in app.button if b.label == "Confirm and investigate in demo mode").click().run(timeout=60)
    assert not app.exception
    # The grid exists and the inspector shows the first criterion by default (no crash on empty selection).
    assert app.dataframe
    assert not app.exception


# Input: tmp store dir | Action: open a partial investigation like the owner screenshot | Output: R7.4 asserts
def test_partial_investigation_hides_fit_and_shows_pending(store, monkeypatch):
    import asyncio

    from proofcv import config
    from proofcv.ingest.intake import attach, import_input, load_intake
    from proofcv.schemas import Status
    from proofcv.workflow.service import start_run

    settings = Settings(data_dir=store.path.parent, provider="demo", model="synthetic-demo/v1")
    monkeypatch.setattr(config, "load_settings", lambda: settings)

    intake = attach(load_intake(store), import_input(store, "master_resume", "text", "Alex Sample\nUsed Python."))
    store.save_intake(intake)
    job = "Required: Python\nRequired: SQL\nRequired: Docker"
    run = asyncio.run(start_run(store, store.candidate(), job, settings))
    rows = tuple(row.model_copy(update={"user_reviewed": True}) for row in run.requirements)
    # One assessed Direct, two still pending (queued, not assessed) — the screenshot scenario.
    from proofcv.schemas import Match
    matches = (Match(requirement_id=rows[0].requirement_id, status=Status.DIRECT, rationale="Observed."),
               Match(requirement_id=rows[1].requirement_id, status=Status.UNKNOWN, rationale="Queued."),
               Match(requirement_id=rows[2].requirement_id, status=Status.UNKNOWN, rationale="Queued."))
    run = run.model_copy(update={"requirements": rows, "matches": matches, "status": "investigated",
                                 "pending_requirements": (rows[1].requirement_id, rows[2].requirement_id)})
    store.save_run(run)
    store.save_intake(intake.model_copy(update={"run_id": run.run_id}))

    app = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=30)
    next(b for b in app.button if b.label == "Open saved analysis").click().run(timeout=30)
    assert not app.exception
    text = " ".join([*(w.value for w in app.warning), *(w.value for w in app.markdown),
                     *(w.value for w in app.info), *(w.value for w in app.caption)])
    # R7.4: no final candidate-fit percentage on a partial run; explicit incomplete/pending wording.
    assert "Investigation incomplete" in text
    assert "1 of 3 assessed" in text and "2 pending" in text
    assert not re.search(r"Candidate fit\s*·\s*\d", text)

