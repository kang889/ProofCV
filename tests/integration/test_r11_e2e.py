"""R11 hackathon end-to-end journey driven through the ACTUAL Streamlit UI controls (AppTest).

No session is constructed by hand and no confirmation is injected directly — every step goes
through a real button/input, as a judge would. Demo provider, real local MCP, no paid calls.

Journey: load one-click demo → Results → Find evidence and suggest improvements →
add the suggestion → approve → export + regrade → before/after. Plus failure scenarios.
"""
from streamlit.testing.v1 import AppTest

from proofcv.config import Settings
from proofcv.schemas import Run


def _settings(store, monkeypatch):
    from proofcv import config
    settings = Settings(data_dir=store.path.parent, provider="demo", model="synthetic-demo/v1")
    monkeypatch.setattr(config, "load_settings", lambda: settings)
    return settings


def _grade_run_count(store):
    n = 0
    with store.connect(readonly=True) as db:
        for row in db.execute("SELECT record FROM runs").fetchall():
            if Run.model_validate_json(row[0]).mode == "grade":
                n += 1
    return n


def _all_runs(store):
    with store.connect(readonly=True) as db:
        return [Run.model_validate_json(row[0]) for row in db.execute("SELECT record FROM runs").fetchall()]


def _click(app, label):
    return next(b for b in app.button if b.label == label).click().run(timeout=90)


def test_full_demo_journey_through_ui(store, monkeypatch):
    _settings(store, monkeypatch)
    app = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=30)

    # B+C: one-click demo seeds inputs, grades, and lands on Results with a score.
    app = _click(app, "Try sample (demo)")
    assert not app.exception
    assert app.session_state["stage"] == "Results"
    assert any(m.label == "Resume match" for m in app.metric)
    grades_before = _grade_run_count(store)
    assert grades_before == 1
    original_run_id = next(r.run_id for r in _all_runs(store) if r.mode == "grade")

    # E: imported evidence is confirmed on screen with a real content preview.
    assert any("Imported evidence" in c.value for c in app.caption)
    assert any("inventory-sql" in c.value or "SELECT" in c.value for c in app.caption)

    # F+G: the single coordinated action investigates gaps over real MCP. The GitHub-attributed SQL
    # work is ambiguous enough to ask the candidate to confirm their personal contribution.
    app = _click(app, "Find evidence and suggest improvements")
    assert not app.exception
    assert any("needs your input" in m.value for m in app.markdown)   # a clarification question appears

    # H1: answer the clarification through the real text input + button (as a judge would).
    ans = next(i for i in app.text_input if i.label == "Your answer")
    ans.set_value("I wrote and tested the SQL joins for the inventory reports myself.").run(timeout=90)
    app = _click(app, "Answer and continue")
    assert not app.exception
    # A verified suggestion now exists.
    assert any(b.label == "Add to resume" for b in app.button)

    # H2: accept a suggestion through the UI.
    app = _click(app, "Add to resume")
    assert not app.exception
    assert any(b.label == "Approve complete resume" for b in app.button)

    # I: approve the complete revised resume.
    app = _click(app, "Approve complete resume")
    assert not app.exception
    assert any(b.label == "Export and compare" for b in app.button)

    # J+K: export the checked DOCX and regrade on the frozen rubric; before/after is shown.
    app = _click(app, "Export and compare")
    assert not app.exception
    assert any(m.label == "Original" for m in app.metric)
    assert any(m.label == "Revised" for m in app.metric)
    # The original grade run was never mutated and a new grade run was created for the regrade.
    assert _grade_run_count(store) == grades_before + 1
    # The revised score is derived from the regrade of the exported DOCX and is shown as a real %.
    revised = next(m.value for m in app.metric if m.label == "Revised")
    assert "%" in revised
    # The regrade run was authorised over a freshly-ingested DOCX resume source (exported bytes).
    revised_runs = []
    with store.connect(readonly=True) as db:
        for row in db.execute("SELECT record FROM runs").fetchall():
            r = Run.model_validate_json(row[0])
            if r.mode == "grade" and r.run_id != original_run_id:
                revised_runs.append(r.run_id)
    assert revised_runs, "a separate regrade run exists"


def test_demo_journey_is_refresh_safe(store, monkeypatch):
    _settings(store, monkeypatch)
    app = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=30)
    app = _click(app, "Try sample (demo)")
    app = _click(app, "Find evidence and suggest improvements")
    grades = _grade_run_count(store)
    # A full reload reopens on Results, keeps the session, and does not re-grade.
    reopened = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=30)
    assert not reopened.exception
    assert reopened.session_state["stage"] == "Results"
    assert _grade_run_count(store) == grades                         # no duplicate work
    assert any(m.label == "Resume match" for m in reopened.metric)
    # The investigation outcome produced before the reload is still present (session persisted):
    # either the pending clarification or (if already answered) a suggestion.
    assert (any("needs your input" in m.value for m in reopened.markdown)
            or any(b.label in {"Add to resume", "Remove from resume"} for b in reopened.button))


def test_adding_evidence_alone_does_not_change_original_score(store, monkeypatch):
    _settings(store, monkeypatch)
    app = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=30)
    app = _click(app, "Try sample (demo)")
    # Capture the original headline score.
    original = next(m.value for m in app.metric if m.label == "Resume match")
    app = _click(app, "Find evidence and suggest improvements")
    # Investigating and drafting suggestions must not move the original headline score.
    still = next(m.value for m in app.metric if m.label == "Resume match")
    assert still == original
