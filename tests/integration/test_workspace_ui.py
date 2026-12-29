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


def test_r11_results_two_tabs_no_import_forms(store, monkeypatch):
    # I3: analysing auto-grades + auto-investigates in one submit; Results has EXACTLY two tabs,
    # Assessment and Improvements, and NO evidence-import forms or manual Find-evidence action.
    _settings(store, monkeypatch)
    _seed_resume(store)
    app = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=90)
    app.text_area(key="grade-job-input").set_value(POSTING).run(timeout=90)
    next(b for b in app.button if b.label == "Analyse and improve my resume").click().run(timeout=120)
    assert not app.exception
    assert app.session_state["stage"] == "Results"
    # Exactly two Results tabs with the exact ordered labels (I3).
    tab_labels = [getattr(t, "label", None) for t in app.tabs]
    assert tab_labels == ["Assessment", "Improvements"]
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
    # I3: no evidence-import forms, no manual Find-evidence button, no obsolete three-tab labels.
    assert not any(b.label == "Find evidence and suggest improvements" for b in app.button)
    assert not any(b.label == "Add GitHub repository" for b in app.button)
    assert not any(b.label == "Add portfolio evidence" for b in app.button)
    assert "Improve resume" not in tab_labels and "Build skills" not in tab_labels
    labels = {getattr(i, "label", "") for i in app.text_input}
    assert not any("Portfolio URL" in label for label in labels)
    assert not any(b.label == "Investigate" for b in app.button)



# --- I1 regression: the live-model qualification must reach the plan action (headline bug) --------

import json
from datetime import UTC, datetime

import httpx
import pytest

from proofcv.config import OPENAI_ENDPOINT, TERRA_MODEL
from proofcv.ingest.profile import add_document
from proofcv.live_check import Qualification, fingerprint
from proofcv.schemas import (Category, GapDecision, GapState, ImprovementSession, Match, Ownership,
                             Requirement, Run, SourceType, Status, digest)


def _official(store):
    from proofcv.config import Settings
    return Settings(provider="openai", openai_key="fixture-not-secret", allow_paid=True,
                    model=TERRA_MODEL, openai_base_url=OPENAI_ENDPOINT, data_dir=store.path.parent)


def _plan_draft_response(activities=None):
    # A valid PlanDraftWire activity for the SQL gap, returned by the mocked Responses API.
    activity = {"target_ids": ["req-sql"], "type": "new_practice_project",
                "title": "Build a synthetic SQL reporting exercise",
                "why_relevant": "Your resume shows Python but not SQL; a focused query exercise builds evidence.",
                "difficulty": "intermediate", "estimated_hours": "3-5h", "prerequisites": [],
                "tasks": ["Create two synthetic tables sales and totals sharing an id.",
                          "Write JOIN and GROUP BY queries returning per-id totals.",
                          "Add a test asserting the expected aggregated rows."],
                "artifact": "A .sql file with queries, an expected-output fixture and a test.",
                "acceptance_checks": ["The query returns the expected aggregated rows.",
                                      "The test passes on the synthetic fixture."],
                "limitation": "Demonstrates SQL basics only; not professional experience, adds no points until verified.",
                "candidate_project_ref": ""}
    value = {"activities": [{**activity, **project} for project in (activities or [{}])],
             "research_intents": []}
    return httpx.Response(200, json={
        "id": "resp_plan", "object": "response", "created_at": 1, "status": "completed",
        "model": TERRA_MODEL, "error": None, "incomplete_details": None,
        "parallel_tool_calls": False, "tool_choice": "auto", "tools": [],
        "output": [{"type": "message", "id": "msg1", "role": "assistant", "status": "completed",
                    "content": [{"type": "output_text", "text": json.dumps(value), "annotations": []}]}],
        "usage": {"input_tokens": 120, "output_tokens": 40, "total_tokens": 160,
                  "input_tokens_details": {"cached_tokens": 0},
                  "output_tokens_details": {"reasoning_tokens": 10}}})


def _live_transport(requests, activities):
    # Record every outbound Responses request and serve a PlanDraftWire reply; fail any other HTTP.
    def handler(request):
        body = json.loads(request.content)
        requests.append(body)
        name = body.get("text", {}).get("format", {}).get("name")
        if name == "PlanDraftWire":
            return _plan_draft_response(activities)
        return httpx.Response(500, json={"error": {"message": f"unexpected request {name}"}})
    return handler


def _patch_live_http(monkeypatch, requests, activities=None):
    # Inject a MockTransport into EVERY ChatOpenAI the production factory builds (app actions have no
    # paid_budget, so we attach our own async client). No provider_for/require_ready/structured stub.
    from proofcv.workflow import provider as provider_module
    original = provider_module.ChatOpenAI

    def offline(**kwargs):
        kwargs.setdefault("http_async_client",
                          httpx.AsyncClient(transport=httpx.MockTransport(_live_transport(requests, activities))))
        client = kwargs["http_async_client"]
        client._transport = httpx.MockTransport(_live_transport(requests, activities))
        client._mounts = {}
        return original(**kwargs)

    monkeypatch.setattr(provider_module, "ChatOpenAI", offline)


def _seed_live_grade_with_sql_gap(store, settings, *, extra_gaps=False,
                                 evidence_state=GapState.NONE_FOUND, all_met=False):
    # Build a completed live-identity grade (Python met, SQL not) plus an improvement session whose
    # SQL gap is a COMPLETED NONE_FOUND check — the exact state where the plan action should run.
    from proofcv.workflow.provider import Provider
    identity = Provider(settings).identity
    resume, original = add_document(store, "resume.txt",
                                    b"Wrote Python scripts for a synthetic project.", SourceType.RESUME)
    reqs = [
        Requirement(requirement_id="req-py", excerpt="Required: Python", label="Python",
                    category=Category.REQUIRED, assessment_type="qualification"),
        Requirement(requirement_id="req-sql", excerpt="Required: SQL", label="SQL",
                    category=Category.REQUIRED, assessment_type="qualification"),
    ]
    if extra_gaps:
        reqs.extend((
            Requirement(requirement_id="req-linux", excerpt="Required: Linux", label="Linux",
                        category=Category.REQUIRED, assessment_type="qualification"),
            Requirement(requirement_id="req-tests", excerpt="Preferred: Automated testing", label="Automated testing",
                        category=Category.PREFERRED, assessment_type="qualification"),
        ))
    posting = "Requirements\n" + "\n".join(req.excerpt for req in reqs)
    job, _ = add_document(store, "job.txt", posting.encode(), SourceType.JOB)
    matches = tuple(Match(requirement_id=req.requirement_id,
                          status=Status.DIRECT if i == 0 or all_met else Status.NOT_FOUND,
                          rationale=f"Resume assessment for {req.label}.") for i, req in enumerate(reqs))
    grade = Run(profile_version=digest("p"), job_version=digest("j"), model=identity, mode="grade",
                prompt_version="r11", score_policy="resume-evidence-v2", requirements=tuple(reqs),
                matches=matches, status="investigated")
    store.save_run(grade, job=posting, sources=(resume.source_id, job.source_id))
    if evidence_state is not None and not all_met:
        blocked = evidence_state == GapState.BLOCKED
        session = ImprovementSession(
            original_grade_id=grade.run_id, evidence_run_id=grade.run_id, rubric_hash="r",
            original_hash=digest(original), manifest_hash="", model=identity,
            gaps=tuple(GapDecision(requirement_id=req.requirement_id, state=evidence_state,
                                   checked=not blocked, reason=("The evidence check did not finish." if blocked
                                                                else "Not shown in the sources checked."))
                       for req in reqs[1:]),
        )
        store.create_improvement(session)
    from proofcv.ingest.intake import attach, from_source, load_intake
    store.save_intake(attach(load_intake(store), from_source(resume, original, "file")).model_copy(
        update={"run_id": grade.run_id}))
    return grade


def _ready_qualification(settings):
    return Qualification(record={"code": "ready", "checked_at": datetime.now(UTC).isoformat()},
                         fingerprint=fingerprint(settings))


def test_i1_plan_action_sends_one_live_planner_request_when_ready(store, monkeypatch):
    # Red→green: the sidebar shows Ready but before the fix the plan button dropped the qualification
    # and sent ZERO planner requests. After the fix exactly one strict PlanDraftWire request is sent.
    from proofcv import config
    settings = _official(store)
    monkeypatch.setattr(config, "load_settings", lambda: settings)
    requests = []
    _patch_live_http(monkeypatch, requests)
    _seed_live_grade_with_sql_gap(store, settings)

    app = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=60)
    app.session_state["live_qualification"] = _ready_qualification(settings)
    app = app.run(timeout=60)
    assert app.session_state["stage"] == "Results"
    # The real plan button is present and enabled (qualification is Ready).
    plan_btn = next(b for b in app.button if b.label == "Generate my improvement plan")
    assert not plan_btn.disabled
    app = plan_btn.click().run(timeout=90)
    assert not app.exception
    planner = [r for r in requests if r.get("text", {}).get("format", {}).get("name") == "PlanDraftWire"]
    assert len(planner) == 1, f"expected exactly one PlanDraftWire request, got {len(planner)}"
    # The validated activity is saved and shown with a ready model status.
    plan = store.research_for(next(r.run_id for r in _all_live_runs(store) if r.mode == "grade"))
    assert plan is not None and plan.plan_status == "ready_model" and plan.recommendations
    assert plan.recommendations[0].title.startswith("Build a synthetic SQL")


def test_i1_expired_qualification_sends_no_live_request(store, monkeypatch):
    # An expired/absent qualification must send ZERO live requests and surface a recovery action.
    from datetime import timedelta
    from proofcv import config
    settings = _official(store)
    monkeypatch.setattr(config, "load_settings", lambda: settings)
    requests = []
    _patch_live_http(monkeypatch, requests)
    _seed_live_grade_with_sql_gap(store, settings)
    app = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=60)
    # Expired (over one hour old) qualification.
    expired = Qualification(record={"code": "ready",
                                    "checked_at": (datetime.now(UTC) - timedelta(hours=2)).isoformat()},
                            fingerprint=fingerprint(settings))
    app.session_state["live_qualification"] = expired
    app = app.run(timeout=60)
    # No ready plan button; a "Check model settings" recovery is offered instead.
    assert not any(getattr(b, "label", "") == "Generate my improvement plan" and not b.disabled
                   for b in app.button) or any("Check model settings" in getattr(b, "label", "")
                                               for b in app.button)
    assert not requests, "an expired qualification must not send any live request"


def _seed_blocked_5of7(store, settings):
    # The reported screenshot: 5/7 (71.4%), three requirements met, one uncovered operations/
    # regulatory requirement, NO GitHub repository and an incomplete (BLOCKED) evidence check.
    from proofcv.workflow.provider import Provider
    identity = Provider(settings).identity
    resume, original = add_document(store, "resume.txt",
        b"Built a trading simulator in Python that records simulated fills.", SourceType.RESUME)
    job, _ = add_document(store, "job.txt",
        b"Requirements\nRequired: Python\nRequired: SQL\nRequired: Testing\n"
        b"Required: Operational best practices and regulatory requirements", SourceType.JOB)
    def req(rid, label, cat=Category.REQUIRED):
        return Requirement(requirement_id=rid, excerpt=f"{cat.value}: {label}", label=label,
                           category=cat, assessment_type="qualification")
    # 5/7: Python(2)+SQL(2)+Testing preferred(1) met = 5 earned; +Operations required(2) uncovered = 7 max.
    reqs = (req("req-py", "Python"), req("req-sql", "SQL"),
            req("req-test", "Testing", Category.PREFERRED),
            req("req-ops", "Operational best practices and regulatory requirements"))
    met = lambda rid: Match(requirement_id=rid, status=Status.DIRECT, rationale="Shown.",
                            ownership=Ownership.SELF_REPORTED)
    matches = (met("req-py"), met("req-sql"), met("req-test"),
               Match(requirement_id="req-ops", status=Status.NOT_FOUND,
                     rationale="Your resume describes a trading simulator.",
                     gap="It doesn't show how you reconcile trades or apply regulatory requirements."))
    grade = Run(profile_version=digest("p"), job_version=digest("j"), model=identity, mode="grade",
                prompt_version="r11", score_policy="resume-evidence-v2", requirements=reqs,
                matches=matches, status="investigated")
    store.save_run(grade, job="posting", sources=(resume.source_id, job.source_id))
    # A legacy BLOCKED gap with zero imports — exactly the retry-only screenshot state.
    session = ImprovementSession(
        original_grade_id=grade.run_id, evidence_run_id=grade.run_id, rubric_hash="r",
        original_hash=digest(original), manifest_hash="", model=identity,
        gaps=(GapDecision(requirement_id="req-ops", state=GapState.BLOCKED, checked=False,
                          reason="The evidence check did not finish."),))
    store.create_improvement(session)
    from proofcv.ingest.intake import attach, from_source, load_intake
    store.save_intake(attach(load_intake(store), from_source(resume, original, "file")).model_copy(
        update={"run_id": grade.run_id}))
    return grade


def test_blocked_5of7_shows_plan_action_not_retry_only(store, monkeypatch):
    # BLOCKING REGRESSION (EVALUATION §Improvements): reproduce the 5/7 retry-only screen and prove
    # the eligible document target now leads with Generate my improvement plan, WITHOUT retrying or
    # adding GitHub. Retry evidence check is present only as a secondary action. Evidence stays
    # BLOCKED/checked=false and no unsupported edit is created.
    from proofcv import config
    from proofcv.workflow import research
    from streamlit.testing.v1 import AppTest
    settings = _settings(store, monkeypatch)
    grade = _seed_blocked_5of7(store, settings)
    # The BLOCKED/checked=false evidence integrity is preserved and the component is still eligible.
    gap = store.improvement_for(grade.run_id).gaps[0]
    assert gap.state == GapState.BLOCKED and gap.checked is False
    assert "req-ops" in {t.requirement_id for t in research.build_skill_targets(store, grade.run_id)}

    app = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=60)
    assert app.session_state["stage"] == "Results"
    # The headline is 5/7 (71.4%): four required rows, three met, one uncovered.
    assert any("71.4" in str(getattr(m, "value", "")) for m in app.metric)
    # The primary plan action is present without any prior retry or GitHub import.
    plan_buttons = [b for b in app.button if b.label == "Generate my improvement plan"]
    assert plan_buttons, "an eligible document target must show the plan action immediately"
    # Retry is secondary, never the only action.
    retry_buttons = [b for b in app.button if "Retry evidence check" in getattr(b, "label", "")]
    assert len(plan_buttons) >= len(retry_buttons)
    # No unsupported edit was fabricated from the blocked check.
    assert not store.improvement_for(grade.run_id).changes

    # Click the plan action once (demo provider) and confirm the recommendation renders inline with
    # the required fields: a concrete title, steps, deliverable, two checks and a limitation.
    app = plan_buttons[0].click().run(timeout=90)
    assert not app.exception
    plan = store.research_for(grade.run_id)
    assert plan is not None and plan.plan_status == "ready_model" and plan.recommendations
    rec = plan.recommendations[0]
    assert len(rec.tasks) >= 3 and len(rec.acceptance_checks) >= 2 and rec.artifact and rec.limitation
    assert "req-ops" in rec.target_requirement_ids
    # The score is never touched by planning.
    assert store.load_run(grade.run_id)[0].matches == grade.matches


@pytest.mark.parametrize("shape", ("shared", "complementary", "uncovered"))
def test_multi_gap_plan_groups_projects_and_validates_coverage(store, monkeypatch, shape):
    from proofcv import config

    settings = _official(store)
    monkeypatch.setattr(config, "load_settings", lambda: settings)
    has_failed_evidence = shape != "complementary"
    grade = _seed_live_grade_with_sql_gap(
        store, settings, extra_gaps=True, evidence_state=GapState.BLOCKED if has_failed_evidence else None)
    title = "Audit inventory records in a local reporting pipeline"
    target_ids = ("req-sql", "req-linux", "req-tests")

    if shape == "shared":
        activities = [{"title": title, "target_ids": list(target_ids)}]
    elif shape == "complementary":
        activities = [
            {"title": title, "target_ids": list(target_ids[:2])},
            {"title": title, "target_ids": [target_ids[2]], "artifact": "A scheduled data-quality test suite."},
            {"title": "Compare inventory totals in a spreadsheet", "target_ids": [target_ids[0]]},
        ]
    else:
        activities = [
            {"title": title, "target_ids": [target_ids[0]], "estimated_hours": ""},
            {"title": title, "target_ids": [target_ids[2], "req-foreign"], "estimated_hours": ""},
            {"title": "Unrelated exercise for a different posting", "target_ids": ["req-foreign"]},
        ]

    requests = []
    _patch_live_http(monkeypatch, requests, activities)
    app = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=60)
    app.session_state["live_qualification"] = _ready_qualification(settings)
    app.run(timeout=60)
    assert not app.exception and not requests
    assert [tab.label for tab in app.tabs] == ["Assessment", "Improvements"]
    score = next(metric.value for metric in app.metric if metric.label == "Resume match")
    buttons = [button for button in app.button if button.label == "Generate my improvement plan"]
    assert len(buttons) == 1
    assert [heading.value for heading in app.subheader].count("3 requirements to improve") == 1
    assert sum("Live planning uses AI credits" in caption.value for caption in app.caption) == 1
    evidence = next(section for section in app.expander if section.label == "Sources and evidence details")
    retries = [button for button in evidence.button if button.label.startswith("Retry evidence check")]
    assert len(retries) == (3 if has_failed_evidence else 0)
    assert len({button.key for button in retries}) == len(retries)
    assert sum(caption.value == "The evidence check did not finish." for caption in evidence.caption) == (
        1 if has_failed_evidence else 0)

    app = buttons[0].click().run(timeout=90)
    assert not app.exception
    assert len(requests) == 1
    plan = store.research_for(grade.run_id)
    assert plan.plan_status == "ready_model"
    assert [section.label for section in app.expander].count("Plan details") == 1
    assert sum("Live planning uses AI credits" in caption.value for caption in app.caption) == 1
    assert not any(button.label == "Generate my improvement plan" for button in app.button)
    regenerate = [button for button in app.button if button.label == "Regenerate plan"]
    assert len(regenerate) == 1
    assert [m.value for m in app.markdown].count(f"#### {title}") == (2 if shape == "complementary" else 1)
    captions = [caption.value for caption in app.caption]
    if shape == "shared":
        assert [rec.target_requirement_ids for rec in plan.recommendations] == [target_ids]
        assert any(caption.startswith("Addresses 3 requirements") for caption in captions)
    elif shape == "complementary":
        alternatives = next(section for section in app.expander if section.label == "Alternative projects")
        assert any("Compare inventory totals" in m.value for m in alternatives.markdown)
        assert len(plan.recommendations) == 3
        assert any("Addresses 2 requirements · SQL, Linux" in caption for caption in captions)
        assert any("Addresses 1 requirement · Automated testing" in caption for caption in captions)
    else:
        assert [rec.target_requirement_ids for rec in plan.recommendations] == [("req-sql", "req-tests")]
        assert [warning.value for warning in app.warning if warning.value.startswith("Still to address")] == [
            "Still to address · Linux"]
        assert not any("Unrelated exercise" in m.value for m in app.markdown)
        assert not any("unknown" in caption.lower() for caption in captions)
    assert next(metric.value for metric in app.metric if metric.label == "Resume match") == score
    assert store.load_run(grade.run_id)[0] == grade
    if has_failed_evidence:
        session = store.improvement_for(grade.run_id)
        assert not session.changes and all(g.state == GapState.BLOCKED and not g.checked for g in session.gaps)
    else:
        assert store.improvement_for(grade.run_id) is None
    app.run(timeout=60)
    assert not app.exception and len(requests) == 1
    if shape == "shared":
        regenerate[0].click().run(timeout=90)
        assert not app.exception and len(requests) == 2
        assert sum(button.label == "Regenerate plan" for button in app.button) == 1


def test_all_met_has_no_planning_actions(store, monkeypatch):
    settings = _settings(store, monkeypatch)
    grade = _seed_live_grade_with_sql_gap(store, settings, all_met=True)
    app = AppTest.from_file("src/proofcv/ui/app.py").run(timeout=60)
    assert not app.exception
    assert any(message.value == "Your resume covers all scored requirements." for message in app.success)
    assert not any(button.label in {"Generate my improvement plan", "Regenerate plan"} for button in app.button)
    assert store.research_for(grade.run_id) is None


def _all_live_runs(store):
    from proofcv.schemas import Run as _Run
    with store.connect(readonly=True) as db:
        return [_Run.model_validate_json(row[0]) for row in db.execute("SELECT record FROM runs").fetchall()]
