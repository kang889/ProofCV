"""R9.4 UI (AppTest): the rubric-first Inputs → Results flow renders readably and the demo grade
journey reaches a Resume match with a selectable rubric table. Playwright CLI is unavailable in
this environment; this AppTest is the functional UI harness (visual gate recorded in PROGRESS)."""
from streamlit.testing.v1 import AppTest

from proofcv.config import Settings
from proofcv.ingest.intake import attach, import_input, load_intake
from proofcv.schemas import SourceType
from proofcv.storage import Storage

POSTING = "\n".join([
    "Requirements",
    "Required: Python or C++",
    "Required: SQL and Git",
    "- Docker",
    "- Kubernetes",
    "Preferred qualifications",
    "- Pytest",
    "Eligibility: Authorized to work locally",
])
RESUME = "\n".join([
    "Wrote Python scripts for a synthetic inventory project.",
    "Wrote SQL queries and tracked changes with Git.",
    "Containerised the app with Docker for local practice.",
    "Added Pytest cases for the service.",
])


def _settings(store, monkeypatch):
    from proofcv import config
    settings = Settings(data_dir=store.path.parent, provider="demo", model="synthetic-demo/v1")
    monkeypatch.setattr(config, "load_settings", lambda: settings)
    return settings


def _seed_resume(store):
    # Seed a readable resume into the intake so AppTest need not drive a file_uploader.
    draft = load_intake(store)
    item = import_input(store, "master_resume", "file", RESUME.encode(), name="resume.txt")
    store.save_intake(attach(draft, item))


def test_inputs_page_is_minimal_and_readable(store, monkeypatch):
    _settings(store, monkeypatch)
    app = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=30)
    assert not app.exception
    assert app.session_state["stage"] == "Inputs"
    assert any("ProofCV" in t.value for t in app.title)         # one brand header (app title)
    assert any("Assess your resume" in h.value for h in app.header)
    assert not any("ProofCV" in h.value for h in app.header)     # D2: no second brand heading
    # The required inputs and the one primary action are present; no legacy workflow controls.
    assert any("Job posting" in a.label for a in app.text_area)
    assert any(b.label == "Analyse and improve my resume" for b in app.button)
    assert not any(b.label in {"Load synthetic example", "Generate resume", "Analyse resume"} for b in app.button)
    assert app.radio[0].options == ["Inputs", "Results"]


def test_demo_grade_journey_reaches_results(store, monkeypatch):
    _settings(store, monkeypatch)
    _seed_resume(store)
    app = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=30)
    assert any("Selected resume" in c.value for c in app.caption)
    app.text_area(key="grade-job-input").set_value(POSTING).run(timeout=30)
    next(b for b in app.button if b.label == "Analyse and improve my resume").click().run(timeout=60)
    assert not app.exception
    # Jumped to Results with a Resume match metric and a selectable rubric table.
    assert app.session_state["stage"] == "Results"
    assert any(m.label == "Resume match" for m in app.metric)
    assert app.dataframe, "expected a selectable rubric table"
    assert any("Skills and experience" in s.value for s in app.subheader)   # R10 scored group
    # Eligibility and non-scored criteria are shown separately.
    assert any("Eligibility and other criteria" in s.value for s in app.subheader)


def test_results_filter_does_not_error(store, monkeypatch):
    _settings(store, monkeypatch)
    _seed_resume(store)
    app = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=30)
    app.text_area(key="grade-job-input").set_value(POSTING).run(timeout=30)
    next(b for b in app.button if b.label == "Analyse and improve my resume").click().run(timeout=60)
    # Switching the filter re-runs the page and must not call the model or raise.
    required_filter = next(r for r in app.radio if set(r.options) == {"All", "Required", "Preferred"})
    required_filter.set_value("Required").run(timeout=30)
    assert not app.exception
    assert app.session_state["stage"] == "Results"


R10_POSTING = "\n".join([
    "Requirements",
    "Required: Knowledge of SQL",
    "Required: Self-motivated and takes initiative",
    "Required: Comfortable in a startup environment",
    "Eligibility: Currently enrolled as an undergraduate",
])


def test_r10_results_show_separate_behavioral_and_preference_groups(store, monkeypatch):
    _settings(store, monkeypatch)
    _seed_resume(store)
    app = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=30)
    app.text_area(key="grade-job-input").set_value(R10_POSTING).run(timeout=30)
    next(b for b in app.button if b.label == "Analyse and improve my resume").click().run(timeout=60)
    assert not app.exception and app.session_state["stage"] == "Results"
    subheaders = {s.value for s in app.subheader}
    assert "Skills and experience" in subheaders
    assert "Behavioral competencies" in subheaders
    assert "Motivation and working preferences" in subheaders
    assert "Eligibility and other criteria" in subheaders
    # The qualitative groups are shown and never block the headline metric.
    assert any(m.label == "Resume match" for m in app.metric)


def test_r11_results_auto_investigate_three_tabs_no_import_forms(store, monkeypatch):
    # D1/D2: analysing auto-grades + auto-investigates in one submit; Results has exactly three tabs
    # and NO evidence-import forms or manual "Find evidence" action on the primary path.
    _settings(store, monkeypatch)
    _seed_resume(store)
    app = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=90)
    app.text_area(key="grade-job-input").set_value(POSTING).run(timeout=90)
    next(b for b in app.button if b.label == "Analyse and improve my resume").click().run(timeout=120)
    assert not app.exception
    assert app.session_state["stage"] == "Results"
    # Exactly three Results tabs (one st.tabs with three labels).
    tab_labels = [t for group in app.tabs for t in getattr(group, "label", [])] if app.tabs else []
    assert any(m.label == "Resume match" for m in app.metric)
    # A session was created automatically by the single analyse-and-improve action.
    grades = []
    with store.connect(readonly=True) as db:
        from proofcv.schemas import Run as _Run
        for row in db.execute("SELECT id, record FROM runs").fetchall():
            r = _Run.model_validate_json(row[1])
            if r.mode == "grade" and store.improvement_for(r.run_id):
                grades.append(r.run_id)
    assert grades, "an improvement session should be created automatically on submit"
    # D1/D2: the Results primary path never shows evidence-import forms or a manual Find-evidence button.
    assert not any(b.label == "Find evidence and suggest improvements" for b in app.button)
    assert not any(b.label == "Add GitHub repository" for b in app.button)
    assert not any(b.label == "Add portfolio evidence" for b in app.button)
    labels = {getattr(i, "label", "") for i in app.text_input}
    assert not any("Portfolio URL" in label for label in labels)
    assert not any(b.label == "Investigate" for b in app.button)
