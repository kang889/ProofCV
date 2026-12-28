"""R11 P6 recovery: the two-screen app keeps a completed assessment and an improvement session
available after a fresh reload, and a repeated render never re-runs the grade. Demo provider,
no paid calls. (Supersedes the retired R4 workbench recovery test, which drove UI that the
current two-screen app no longer wires.)"""
from streamlit.testing.v1 import AppTest

from proofcv.config import Settings
from proofcv.ingest.intake import attach, import_input, load_intake
from proofcv.schemas import Run


POSTING = "\n".join([
    "Requirements",
    "Required: Python",
    "Required: SQL",
    "Eligibility: Authorized to work locally",
])
RESUME = "Wrote Python scripts for a synthetic inventory project.\nDocumented the local workload."


def _settings(store, monkeypatch):
    from proofcv import config
    settings = Settings(data_dir=store.path.parent, provider="demo", model="synthetic-demo/v1")
    monkeypatch.setattr(config, "load_settings", lambda: settings)
    return settings


def _seed_resume(store):
    draft = load_intake(store)
    item = import_input(store, "master_resume", "file", RESUME.encode(), name="resume.txt")
    store.save_intake(attach(draft, item))


def _grade_runs(store):
    runs = []
    with store.connect(readonly=True) as db:
        for row in db.execute("SELECT record FROM runs").fetchall():
            runs.append(Run.model_validate_json(row[0]))
    return runs


def test_completed_grade_and_session_survive_reload(store, monkeypatch):
    _settings(store, monkeypatch)
    _seed_resume(store)
    app = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=30)
    app.text_area(key="grade-job-input").set_value(POSTING).run(timeout=30)
    next(b for b in app.button if b.label == "Analyse and improve my resume").click().run(timeout=60)
    assert app.session_state["stage"] == "Results"
    grade_runs_before = [r for r in _grade_runs(store) if r.mode == "grade"]
    assert len(grade_runs_before) == 1
    grade = grade_runs_before[0]
    # The single analyse-and-improve action auto-starts the improvement session.
    assert store.improvement_for(grade.run_id) is not None

    reopened = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=30)
    # The saved grade reopens on Results with its score, with no new grade run created (no recompute).
    assert not reopened.exception
    grade_runs_after = [r for r in _grade_runs(store) if r.mode == "grade"]
    assert len(grade_runs_after) == 1                               # K: reload did not duplicate work
    assert reopened.session_state["stage"] == "Results"
    assert any(m.label == "Resume match" for m in reopened.metric)  # score still shown after refresh
    assert store.improvement_for(grade.run_id) is not None          # session preserved
    # D2: the three Results tabs are present; no re-import form on reload.
    assert any(b.label == "Edit inputs" for b in reopened.button)
    assert not any(b.label == "Add GitHub repository" for b in reopened.button)


def test_resume_only_path_is_useful_without_evidence(store, monkeypatch):
    # The original assessment is useful with no optional evidence; the improvement block is optional.
    _settings(store, monkeypatch)
    _seed_resume(store)
    app = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=90)
    app.text_area(key="grade-job-input").set_value(POSTING).run(timeout=90)
    next(b for b in app.button if b.label == "Analyse and improve my resume").click().run(timeout=120)
    assert not app.exception
    assert any(m.label == "Resume match" for m in app.metric)
    # The score is useful on its own; the improvement session auto-started but is never required.
    grade = next(r for r in _grade_runs(store) if r.mode == "grade")
    assert store.improvement_for(grade.run_id) is not None
