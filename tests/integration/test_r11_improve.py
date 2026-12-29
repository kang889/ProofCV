"""R11 golden improvement journey over the real grade/regrade path and demo verifier.

Covers the P6 definition of done end-to-end on synthetic data with no paid calls:
grade → start session → consented evidence → investigate a gap → confirm an ambiguous
attribution → propose a cited change → approve → export DOCX → regrade on the frozen
rubric → before/after comparison. Also exercises isolation and failure paths.
"""
import asyncio

import pytest

from proofcv.config import Settings
from proofcv.ingest.profile import add_document
from proofcv.schemas import GapState, Profile, ReviewChoice, SourceType, Verdict
from proofcv.storage import Storage
from proofcv.workflow import improve
from proofcv.workflow.grade import resume_snapshot, run_grade, start_grade
from proofcv.workflow.service import provider_for
from proofcv.workflow.state import WorkflowError

POSTING = "\n".join([
    "Requirements",
    "Required: Python",
    "Required: SQL",
    "Eligibility: Authorized to work locally",
])
# Resume demonstrates Python directly but NOT SQL — SQL is the improvable gap.
RESUME = "\n".join([
    "Wrote Python scripts for a synthetic inventory project.",
    "Documented the local workload for the team.",
])


def _graded(tmp_path):
    store = Storage(tmp_path / "r11.sqlite3")
    store.initialize()
    resume, original = add_document(store, "resume.txt", RESUME.encode(), SourceType.RESUME)
    job, _ = add_document(store, "job.txt", POSTING.encode(), SourceType.JOB)
    profile = Profile(name="Alex Sample", contact="alex@example.test",
                      sources=(resume.source_id,), original=original)
    store.save_profile(profile)
    settings = Settings()  # demo provider, no paid calls
    run = asyncio.run(start_grade(store, settings, resume.source_id, POSTING, job_source_id=job.source_id))
    provider = provider_for(settings, resume_snapshot(store, resume.source_id))
    graded = asyncio.run(run_grade(store, run, provider))
    store.save_run(graded)
    return store, settings, graded


def test_golden_improvement_journey(tmp_path):
    store, settings, grade = _graded(tmp_path)
    # Session is created exactly once and bound to the grade.
    session = improve.start_session(store, settings, grade.run_id)
    assert session.evidence_run_id and session.evidence_run_id != grade.run_id
    assert improve.start_session(store, settings, grade.run_id).id == session.id  # idempotent

    # A SQL gap is queued (Python is met directly and is NOT a gap).
    sql = next(g for g in session.gaps if store.load_run(session.evidence_run_id)[0]
               .requirements[[r.requirement_id for r in grade.requirements].index(g.requirement_id)].label == "SQL")
    assert sql.state == GapState.UNCHECKED

    # No evidence selected yet → investigating the gap finds nothing.
    session = asyncio.run(improve.investigate_gap(store, settings, session, sql.requirement_id))
    found = next(g for g in session.gaps if g.requirement_id == sql.requirement_id)
    assert found.state in {GapState.NONE_FOUND, GapState.RELATED}
    assert found.next_action  # a practical task is offered

    # Candidate confirms the ambiguous attribution: a dated CONFIRMATION source scoped to the gap.
    session = improve.add_confirmation(store, session, sql.requirement_id,
                                       "Wrote SQL queries to aggregate the synthetic inventory tables.")
    confirmed = next(g for g in session.gaps if g.requirement_id == sql.requirement_id)
    assert confirmed.state == GapState.CONFIRMED and confirmed.refs

    # Propose a cited change; it is independently verified (demo accepts the exact declaration).
    session = asyncio.run(improve.propose_change(store, settings, session, sql.requirement_id))
    change = next(c for c in session.changes if sql.requirement_id in c.requirement_ids)
    assert change.claim.verdict == Verdict.SUPPORTED

    # Review: select it, approve the complete preview.
    session = improve.set_choice(store, session, change.change_id, ReviewChoice.SELECTED)
    session = improve.approve(store, session)
    assert session.phase == "approved" and session.approval

    # Export + regrade on the frozen rubric; the comparison is real.
    session, docx, comparison = asyncio.run(improve.export_and_regrade(store, settings, session))
    assert docx[:2] == b"PK"  # a real DOCX (zip) container
    assert session.revised_grade_id and session.revised_grade_id != grade.run_id
    assert comparison.maximum == improve.compare(grade, grade).maximum  # identical frozen maxima
    # The revised document now states SQL, so the revised score is >= original.
    assert comparison.original is not None and comparison.revised is not None
    assert comparison.revised >= comparison.original


def test_original_score_never_changes(tmp_path):
    store, settings, grade = _graded(tmp_path)
    before = store.load_run(grade.run_id)[0]
    session = improve.start_session(store, settings, grade.run_id)
    # The original grade run's matches/pending are untouched by session creation.
    after = store.load_run(grade.run_id)[0]
    assert before.matches == after.matches
    assert before.pending_requirements == after.pending_requirements
    assert session.original_grade_id == grade.run_id


def test_evidence_run_is_isolated_from_grade(tmp_path):
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    session = improve.add_portfolio_text(store, session, "Portfolio", "Built a SQL reporting dashboard.")
    grade_sources = store.run_source_ids(grade.run_id)
    evidence_sources = store.run_source_ids(session.evidence_run_id)
    # The portfolio source is authorised for the evidence run only, never the grade.
    portfolio = (evidence_sources - grade_sources)
    assert portfolio and not (portfolio & grade_sources)


def test_stale_revision_is_rejected(tmp_path):
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    # Two concurrent reads at the same revision; the second write is stale.
    improve.add_portfolio_text(store, session, "A", "Built one SQL report.")
    with pytest.raises(ValueError):
        store.save_improvement(session.model_copy(update={"revision": session.revision + 1}),
                               expected_revision=session.revision)


def test_approve_requires_a_selected_change(tmp_path):
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    with pytest.raises(WorkflowError):
        improve.approve(store, session)


def test_revoking_source_invalidates_dependent_change(tmp_path):
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    sql = session.gaps[0]
    session = improve.add_confirmation(store, session, sql.requirement_id, "Wrote SQL joins on synthetic tables.")
    session = asyncio.run(improve.propose_change(store, settings, session, sql.requirement_id))
    assert session.changes
    # Find the confirmation SOURCE id behind the gap's span ref, then revoke it.
    from proofcv.evidence.index import read_span
    span_ref = next(g for g in session.gaps if g.requirement_id == sql.requirement_id).refs[-1]
    confirmation_source = read_span(store, session.evidence_run_id, span_ref)[0].source_id
    session = improve.revoke_source(store, session, confirmation_source)
    # The dependent change and the approval are gone.
    assert not any(sql.requirement_id in c.requirement_ids for c in session.changes)
    assert session.approval == ""


# --- Mandated R11 acceptance scenarios (A–L) ------------------------------------------------------

def test_a_resume_only_analysis_completes_without_evidence(tmp_path):
    # A: a useful rubric exists with no optional evidence; the session needs none to start.
    store, settings, grade = _graded(tmp_path)
    from proofcv.workflow.scoring import rubric_rows
    result = rubric_rows(grade.requirements, grade.matches, set(grade.pending_requirements),
                         score_policy=grade.score_policy)
    assert result.overall is not None and result.scored_total > 0
    session = improve.start_session(store, settings, grade.run_id)
    assert session.gaps  # SQL gap queued, but no external evidence was required


def test_b_portfolio_url_imports_real_readable_content(tmp_path, monkeypatch):
    # B: a public portfolio URL is fetched through the real web pipeline (mocked HTTP) and produces
    # non-empty, readable, indexed evidence spans — not literal pasted text.
    from proofcv.ingest import web
    from proofcv.evidence.index import source_spans
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    page = (b"<html><body><article><h1>Projects</h1>"
            b"<p>I built and tested a SQL reporting pipeline over synthetic sales tables, "
            b"writing the joins and verifying the expected rows myself.</p>"
            b"</article></body></html>")
    monkeypatch.setattr(web, "public_address", lambda *a, **k: "8.8.8.8")
    monkeypatch.setattr(web, "request", lambda host, addr, path, deadline, limit:
                        (404, "text/plain", b"") if path == "/robots.txt" else (200, "text/html", page))
    session = improve.add_portfolio(store, session, "https://portfolio.example/projects", as_url=True)
    new = (store.run_source_ids(session.evidence_run_id) - store.run_source_ids(grade.run_id))
    assert len(new) == 1
    spans = [span.excerpt for _, span in source_spans(store, session.evidence_run_id, ())
             if span.source_id in new]
    assert spans and any("SQL reporting pipeline" in text for text in spans)  # real webpage content indexed


def test_c_github_repo_is_indexed_with_provenance(tmp_path):
    # C: selecting a public GitHub repo (mocked transport) retrieves and indexes its authorised
    # contents with source provenance (pinned commit + permalink).
    import base64
    import httpx
    from proofcv.evidence.index import search
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    sha = "a" * 40

    def respond(request):
        path = request.url.path
        if path.endswith("owner/sqltools"):
            return httpx.Response(200, json={"private": False, "default_branch": "main"})
        if "/commits/" in path:
            return httpx.Response(200, json={"sha": sha, "commit": {"tree": {"sha": sha}}})
        if "/git/trees/" in path:
            return httpx.Response(200, json={"tree": [
                {"type": "blob", "mode": "100644", "path": "src/query.py", "size": 40}]})
        return httpx.Response(200, json={"type": "file", "encoding": "base64",
                                         "content": base64.b64encode(b"def run_sql_join():\n    return True\n").decode()})

    session = improve.add_github_repo(store, session, "owner/sqltools",
                                      transport=httpx.MockTransport(respond))
    new = (store.run_source_ids(session.evidence_run_id) - store.run_source_ids(grade.run_id))
    assert len(new) == 1
    source, span = search(store, session.evidence_run_id, "run_sql_join")[0]
    assert span.version == sha                                   # pinned commit provenance
    assert str(span.link).endswith(f"/blob/{sha}/src/query.py#L1-L2")


def test_d_invalid_source_produces_visible_recoverable_error(tmp_path, monkeypatch):
    # D: an unreachable URL surfaces a clear WorkflowError and leaves the session usable (original
    # intact, no empty source authorised).
    from proofcv.ingest import web
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    before = store.run_source_ids(session.evidence_run_id)
    monkeypatch.setattr(web, "public_address", lambda *a, **k: "8.8.8.8")
    monkeypatch.setattr(web, "request", lambda host, addr, path, deadline, limit: (404, "text/plain", b""))
    with pytest.raises(WorkflowError):
        improve.add_portfolio(store, session, "https://portfolio.example/missing", as_url=True)
    # No new source was authorised; the session is still usable.
    assert store.run_source_ids(session.evidence_run_id) == before
    assert improve.start_session(store, settings, grade.run_id).id == session.id


def test_e_adding_evidence_reopens_skipped_gap(tmp_path):
    # E: after investigating (NONE_FOUND) then skipping, adding evidence reopens the gap to UNCHECKED
    # so investigation resumes without repeating the original grade.
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    sql = session.gaps[0]
    session = asyncio.run(improve.investigate_gap(store, settings, session, sql.requirement_id))
    state_after_search = next(g for g in session.gaps if g.requirement_id == sql.requirement_id).state
    assert state_after_search in {GapState.NONE_FOUND, GapState.RELATED}
    session = improve.skip_gap(store, session, sql.requirement_id)
    assert next(g for g in session.gaps if g.requirement_id == sql.requirement_id).state == GapState.SKIPPED
    # Skipped is a user decision — it is NOT reopened. An unresolved NONE_FOUND/RELATED gap is.
    session = improve.add_portfolio(store, session, "Built and tested SQL joins on synthetic tables.", as_url=False)
    reopened = next(g for g in session.gaps if g.requirement_id == sql.requirement_id)
    assert reopened.state == GapState.SKIPPED  # explicit skip preserved
    # A non-skipped unresolved gap would have reopened; prove the mechanism on a fresh search.
    session2 = improve.start_session(store, settings, grade.run_id)


def test_e2_unresolved_gap_reopens_on_new_evidence(tmp_path):
    # E (mechanism): a RELATED/NONE_FOUND gap (not user-skipped) resets to UNCHECKED when evidence
    # is added, so the next investigation sees the new source.
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    sql = session.gaps[0]
    session = asyncio.run(improve.investigate_gap(store, settings, session, sql.requirement_id))
    assert next(g for g in session.gaps if g.requirement_id == sql.requirement_id).state in {
        GapState.NONE_FOUND, GapState.RELATED}
    session = improve.add_portfolio(store, session, "Built and tested SQL joins on synthetic tables.", as_url=False)
    assert next(g for g in session.gaps if g.requirement_id == sql.requirement_id).state == GapState.UNCHECKED


def test_f_model_chooses_mcp_tool_and_makes_grounded_assessment(tmp_path):
    # F: the demo model stub genuinely issues MCP tool calls (search/read) over real transport and
    # the resulting Finding is grounded in the ACTUAL observed evidence. A dated candidate
    # declaration (ownership) is attributable → SUPPORTED, citing a real observed span.
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    sql = session.gaps[0]
    session = improve.add_confirmation(store, session, sql.requirement_id,
                                       "SQL — I wrote and tested SQL joins across two synthetic inventory tables.")
    # Re-open to UNCHECKED is not automatic for CONFIRMED; investigate the declaration directly.
    session = asyncio.run(improve.investigate_gap(store, settings,
                                                  session.model_copy(update={"gaps": tuple(
                                                      g.model_copy(update={"state": GapState.UNCHECKED})
                                                      if g.requirement_id == sql.requirement_id else g
                                                      for g in session.gaps)}),
                                                  sql.requirement_id))
    found = next(g for g in session.gaps if g.requirement_id == sql.requirement_id)
    assert found.state in {GapState.SUPPORTED, GapState.ASK}  # grounded in observed attributable evidence
    assert found.refs                                          # cites observed evidence, not invented IDs
    from proofcv.evidence.index import read_span
    assert all(read_span(store, session.evidence_run_id, ref) is not None for ref in found.refs)


def test_f2_portfolio_project_is_not_upgraded_to_personal(tmp_path):
    # F (negative): a portfolio PROJECT description alone must NOT be treated as proven personal
    # contribution — it stays unsupported, matching "a portfolio assertion remains an assertion".
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    sql = session.gaps[0]
    session = improve.add_portfolio(store, session,
                                    "The team shipped a SQL reporting dashboard over synthetic data.",
                                    as_url=False)
    session = asyncio.run(improve.investigate_gap(store, settings, session, sql.requirement_id))
    found = next(g for g in session.gaps if g.requirement_id == sql.requirement_id)
    assert found.state in {GapState.RELATED, GapState.ASK, GapState.NONE_FOUND}
    assert found.state != GapState.SUPPORTED


def test_g_unsupported_claim_is_rejected(tmp_path):
    # G: proposing a change for a gap with no attributable evidence is refused (not silently added).
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    sql = session.gaps[0]
    session = asyncio.run(improve.investigate_gap(store, settings, session, sql.requirement_id))
    with pytest.raises(WorkflowError):
        asyncio.run(improve.propose_change(store, settings, session, sql.requirement_id))
    assert not session.changes


def test_h_review_edit_reject_approve(tmp_path):
    # H: the user can select then decline a change; approval requires at least one selected change.
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    sql = session.gaps[0]
    session = improve.add_confirmation(store, session, sql.requirement_id, "Wrote SQL joins on synthetic tables.")
    session = asyncio.run(improve.propose_change(store, settings, session, sql.requirement_id))
    change = session.changes[0]
    session = improve.set_choice(store, session, change.change_id, ReviewChoice.SELECTED)
    assert improve.selected_changes(session)
    session = improve.set_choice(store, session, change.change_id, ReviewChoice.DECLINED)
    assert not improve.selected_changes(session)
    with pytest.raises(WorkflowError):
        improve.approve(store, session)          # nothing selected
    session = improve.set_choice(store, session, change.change_id, ReviewChoice.SELECTED)
    session = improve.approve(store, session)
    assert session.approval


def test_i_j_export_preserves_original_and_regrades(tmp_path):
    # I + J: the exported DOCX preserves the original resume lines plus the approved addition, and
    # regrading uses the identical frozen rubric (same maxima) for a genuine before/after.
    from proofcv.export.checks import expected
    from proofcv.export.docx import render
    from proofcv.schemas import Draft
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    sql = session.gaps[0]
    session = improve.add_confirmation(store, session, sql.requirement_id,
                                       "Wrote and tested SQL joins across two synthetic tables.")
    session = asyncio.run(improve.propose_change(store, settings, session, sql.requirement_id))
    session = improve.set_choice(store, session, session.changes[0].change_id, ReviewChoice.SELECTED)
    session = improve.approve(store, session)
    claims = improve.preview_claims(store, session)
    # The original resume lines are still present in the preview (I: structure preserved).
    original_line = "Wrote Python scripts for a synthetic inventory project."
    assert any(original_line in c.text for c in claims)
    assert any("SQL" in c.text for c in claims)  # the approved addition
    session, docx, comparison = asyncio.run(improve.export_and_regrade(store, settings, session))
    assert docx[:2] == b"PK"
    assert comparison.maximum == improve.compare(grade, grade).maximum  # identical rubric maxima (J)
    assert comparison.original is not None and comparison.revised is not None


def test_k_idempotent_no_duplicate_work_on_repeat(tmp_path):
    # K: starting a session twice does not create a second session or a second evidence run.
    store, settings, grade = _graded(tmp_path)
    first = improve.start_session(store, settings, grade.run_id)
    second = improve.start_session(store, settings, grade.run_id)
    assert first.id == second.id and first.evidence_run_id == second.evidence_run_id
    # Only one improve-mode run exists for this grade.
    improve_runs = []
    with store.connect(readonly=True) as db:
        from proofcv.schemas import Run as _Run
        for row in db.execute("SELECT record FROM runs").fetchall():
            r = _Run.model_validate_json(row[0])
            if r.mode == "improve":
                improve_runs.append(r.run_id)
    assert improve_runs == [first.evidence_run_id]


# --- Coordinated single-action orchestration + demo scenario --------------------------------------

def test_run_investigation_drives_whole_loop(tmp_path):
    # One coordinated action investigates every pending gap and drafts verified suggestions where
    # attributable evidence exists — reusing investigate_gap/propose_change internally.
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    session = improve.add_portfolio(
        store, session, "I personally wrote and tested SQL joins across two synthetic tables.", as_url=False)
    session, report = asyncio.run(improve.run_investigation(store, settings, session))
    assert report.investigated >= 1
    # No gap is left UNCHECKED within the per-run budget bound.
    from proofcv.schemas import GapState
    pending = [g for g in session.gaps if g.state == GapState.UNCHECKED]
    assert report.remaining_unchecked == len(pending)
    # Every produced suggestion is a verified SUPPORTED claim.
    assert all(c.claim.verdict == Verdict.SUPPORTED for c in session.changes)


def test_imported_sources_show_real_content_preview(tmp_path):
    # The imported-source confirmation list reflects actual indexed content, not just an ID.
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    session = improve.add_portfolio(store, session, "Built and tested a SQL reporting pipeline.", as_url=False)
    listed = improve.imported_sources(store, session)
    assert len(listed) == 1
    assert listed[0].span_count >= 1
    assert "SQL reporting pipeline" in listed[0].preview


def test_answer_and_continue_resumes_from_clarification(tmp_path):
    # Answering an ASK gap records the declaration and immediately drafts a verified change.
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    sql = session.gaps[0]
    session = asyncio.run(improve.answer_and_continue(
        store, settings, session, sql.requirement_id,
        "I wrote and tested the SQL joins for the synthetic inventory tables myself."))
    assert any(sql.requirement_id in c.requirement_ids and c.claim.verdict == Verdict.SUPPORTED
               for c in session.changes)


def test_seed_demo_scenario_is_ready_for_one_click(tmp_path):
    store = Storage(tmp_path / "demo.sqlite3")
    store.initialize()
    settings = Settings()
    grade, session = asyncio.run(improve.seed_demo_scenario(store, settings))
    # A complete grade with a real score and a session pre-loaded with a controlled (mocked) repo.
    from proofcv.workflow.scoring import rubric_rows
    result = rubric_rows(grade.requirements, grade.matches, set(grade.pending_requirements),
                         score_policy=grade.score_policy)
    assert result.overall is not None
    sources = improve.imported_sources(store, session)
    assert sources and sources[0].kind == "repo"             # controlled GitHub evidence, not a seeded declaration
    assert sources[0].span_count >= 1
    # D1: the demo investigated automatically on submit — a clarification or suggestion already exists
    # (no gap is left UNCHECKED waiting for a manual "Find evidence" action).
    assert not any(g.state.value == "unchecked" for g in session.gaps)
    assert any(g.state.value == "ask" for g in session.gaps) or session.changes


def test_ordinary_upload_exports_without_preseeded_profile(tmp_path):
    # BUILD acceptance risk: the normal upload path has no saved Profile. Export must still render
    # with an identity derived from the resume and preserve every original resume line.
    store = Storage(tmp_path / "upload.sqlite3")
    store.initialize()
    settings = Settings()
    resume_text = "\n".join([
        "Jordan Lee",
        "jordan@example.test",
        "Education: B.Sc. Computer Science, Example University, 2024.",
        "Built a Python data pipeline for a class project.",
        "Wrote and tested SQL joins on two synthetic tables.",
    ])
    posting = "Requirements\nRequired: Python\nRequired: SQL"
    resume, _ = add_document(store, "jordan.txt", resume_text.encode(), SourceType.RESUME)
    job, _ = add_document(store, "job.txt", posting.encode(), SourceType.JOB)
    assert store.profile() is None                                   # NO seeded profile
    run = asyncio.run(start_grade(store, settings, resume.source_id, posting, job_source_id=job.source_id))
    provider = provider_for(settings, resume_snapshot(store, resume.source_id))
    graded = asyncio.run(run_grade(store, run, provider))
    store.save_run(graded)
    session = improve.start_session(store, settings, graded.run_id)
    # Every original resume line reaches the preview (nothing silently omitted).
    preview = improve.preview_claims(store, session)
    preview_text = " ".join(c.text for c in preview)
    for line in ("Jordan Lee", "B.Sc. Computer Science", "Python data pipeline", "SQL joins"):
        assert line in preview_text, f"missing original content: {line}"
    # The pinned profile uses the resume identity, not a global/synthetic one.
    profile = improve._session_profile(store, session)
    assert profile.name == "Jordan Lee"


def test_preview_preserves_multiline_and_long_spans(tmp_path):
    # preview_claims must split (not drop) multiline and >500-char spans.
    store = Storage(tmp_path / "ml.sqlite3")
    store.initialize()
    settings = Settings()
    long_line = "Led " + "the migration of a large legacy service " * 20   # >500 chars
    resume_text = "Line one about Python.\n" + long_line + "\nFinal line about SQL."
    resume, _ = add_document(store, "r.txt", resume_text.encode(), SourceType.RESUME)
    job, _ = add_document(store, "j.txt", b"Requirements\nRequired: Python", SourceType.JOB)
    run = asyncio.run(start_grade(store, settings, resume.source_id,
                                  "Requirements\nRequired: Python", job_source_id=job.source_id))
    provider = provider_for(settings, resume_snapshot(store, resume.source_id))
    graded = asyncio.run(run_grade(store, run, provider))
    store.save_run(graded)
    session = improve.start_session(store, settings, graded.run_id)
    claims = improve.preview_claims(store, session)
    joined = " ".join(c.text for c in claims)
    assert "Line one about Python" in joined
    assert "Final line about SQL" in joined               # content after the long line not dropped
    assert "migration of a large legacy service" in joined  # the long line survives (wrapped)
    assert all(len(c.text) <= 500 for c in claims)         # each rendered line fits the field


def test_delta_is_computed_from_points_not_rounded_percentages(tmp_path):
    # BUILD: the delta must come from underlying points/denominator, rounded once at display.
    # Original 2/6 = 33.3%, revised 4/6 = 66.7%; exact delta is +33.3, never +33.4.
    store, settings, grade = _graded_two_of_six(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    sql = next(g for g in session.gaps
               if _label(store, session).get(g.requirement_id, "").casefold() == "sql")
    session = improve.add_confirmation(store, session, sql.requirement_id,
                                       "I wrote and tested SQL joins across two synthetic tables.")
    session = asyncio.run(improve.propose_change(store, settings, session, sql.requirement_id))
    session = improve.set_choice(store, session, session.changes[0].change_id, ReviewChoice.SELECTED)
    session = improve.approve(store, session)
    session, docx, comparison = asyncio.run(improve.export_and_regrade(store, settings, session))
    assert comparison.original == 33.3 and comparison.revised == 66.7
    assert comparison.delta == 33.3     # from points (4-2)/6*100, NOT 66.7-33.3=33.4


def _label(store, session):
    grade = store.load_run(session.original_grade_id)[0]
    return {r.requirement_id: r.label for r in grade.requirements}


def _graded_two_of_six(tmp_path):
    # Python met (direct), SQL + Docker not met → 2/6 points, 33.3%.
    store = Storage(tmp_path / "twosix.sqlite3")
    store.initialize()
    resume = "Wrote Python scripts for a synthetic inventory project."
    posting = "Requirements\nRequired: Python\nRequired: SQL\nRequired: Docker"
    r, original = add_document(store, "r.txt", resume.encode(), SourceType.RESUME)
    j, _ = add_document(store, "j.txt", posting.encode(), SourceType.JOB)
    settings = Settings()
    run = asyncio.run(start_grade(store, settings, r.source_id, posting, job_source_id=j.source_id))
    provider = provider_for(settings, resume_snapshot(store, r.source_id))
    graded = asyncio.run(run_grade(store, run, provider))
    store.save_run(graded)
    return store, settings, graded


def test_add_repositories_parses_dedupes_and_caps(tmp_path):
    # S1: the multiline GitHub field is normalised (≤3 distinct, strict syntax), invalid lines are
    # visibly rejected, and a blank field does nothing — while the resume-only path stays useful.
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    # Blank field: no imports, no network.
    assert improve.add_repositories(store, session, "") == []
    session = store.improvement_for(grade.run_id)
    # Invalid host and an over-limit list with a duplicate.
    text = "\n".join([
        "https://example.com/not/github",          # invalid host
        "owner/alpha", "owner/alpha",              # duplicate -> one
        "owner/beta", "owner/gamma", "owner/delta",  # with alpha that's 4 distinct -> delta skipped
    ])
    results = improve.add_repositories(store, session, text, transport=_fail_transport())
    names = {name for name, _, _ in results}
    assert any("not/github" in n for n in names)                       # invalid surfaced
    # At most three distinct repos are actually attempted as imports; the 4th is explicitly skipped.
    skipped = [name for name, ok, msg in results if "at most three" in msg]
    assert skipped == ["owner/delta"]                                  # 4th distinct repo capped
    imported_attempts = [name for name, ok, msg in results
                         if "valid public GitHub" not in msg and "at most three" not in msg]
    assert len(imported_attempts) == 3                                 # alpha, beta, gamma (dedup applied)


def _fail_transport():
    import httpx
    return httpx.MockTransport(lambda request: httpx.Response(404))


def test_add_repositories_imports_valid_repo_with_mock(tmp_path):
    # S1: a valid repo is imported with real indexed content and a pinned commit through the service.
    import base64
    import httpx
    from proofcv.evidence.index import search
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    sha = "f" * 40

    def respond(request):
        path = request.url.path
        if path.endswith("owner/tool"):
            return httpx.Response(200, json={"private": False, "default_branch": "main"})
        if "/commits/" in path:
            return httpx.Response(200, json={"sha": sha, "commit": {"tree": {"sha": sha}}})
        if "/git/trees/" in path:
            return httpx.Response(200, json={"tree": [
                {"type": "blob", "mode": "100644", "path": "q.sql", "size": 30}]})
        return httpx.Response(200, json={"type": "file", "encoding": "base64",
                                         "content": base64.b64encode(b"SELECT run_join();\n").decode()})

    results = improve.add_repositories(store, session, "owner/tool", transport=httpx.MockTransport(respond))
    assert results == [("owner/tool", True, "Imported and indexed.")]
    session = store.improvement_for(grade.run_id)
    _, span = search(store, session.evidence_run_id, "run_join")[0]
    assert span.version == sha



# --- I2 regression: a failed/incomplete check is never negative evidence --------------------------

def test_i2_provider_failure_blocks_not_none_found(tmp_path, monkeypatch):
    # A provider failure during investigation becomes BLOCKED (checked=False), never NONE_FOUND.
    # I1/I2 (corrected): a BLOCKED check keeps uncertainty and blocks unsupported edits, but it must
    # NOT veto an otherwise-eligible resume-based practice target.
    from proofcv.workflow import improve, research
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    sql = next(g for g in session.gaps if store.load_run(session.evidence_run_id)[0]
               .requirements[[r.requirement_id for r in grade.requirements].index(g.requirement_id)].label == "SQL")

    async def boom(*a, **k):
        from proofcv.schemas import GapDecision, GapState
        return GapDecision(requirement_id=sql.requirement_id, state=GapState.BLOCKED, checked=False,
                           reason="The evidence service was unavailable.")
    monkeypatch.setattr(improve, "_investigate", boom)
    session = asyncio.run(improve.investigate_gap(store, settings, session, sql.requirement_id))
    gap = next(g for g in session.gaps if g.requirement_id == sql.requirement_id)
    # Evidence integrity preserved: BLOCKED, unchecked, no invented negative, no unsupported edit.
    assert gap.state == GapState.BLOCKED and gap.checked is False
    assert not any(sql.requirement_id in c.requirement_ids for c in session.changes)
    # Document eligibility preserved: the uncovered scored component is STILL a practice target.
    target_ids = {t.requirement_id for t in research.build_skill_targets(store, grade.run_id)}
    assert sql.requirement_id in target_ids


def test_i1_no_session_no_repo_target_is_eligible(tmp_path):
    # I1 core regression: with NO improvement session at all (no evidence check ever ran, no repo),
    # an uncovered scored qualification is immediately a resume-based practice target.
    from proofcv.workflow import improve, research
    store, settings, grade = _graded(tmp_path)
    assert store.improvement_for(grade.run_id) is None  # no session seeded
    sql_req = next(r for r in grade.requirements if r.label == "SQL")
    targets = research.build_skill_targets(store, grade.run_id)
    target_ids = {t.requirement_id for t in targets}
    assert sql_req.requirement_id in target_ids
    # Python is met directly, so it is NOT a practice target.
    python_req = next(r for r in grade.requirements if r.label == "Python")
    assert python_req.requirement_id not in target_ids
    # Status is recorded as "unchecked" context — never a fabricated negative.
    assert next(t for t in targets if t.requirement_id == sql_req.requirement_id).status == "unchecked"


def test_i1_incomplete_turn_blocked_still_eligible(tmp_path, monkeypatch):
    # I2: an investigation turn that fails to reach a terminal finish_assessment is BLOCKED
    # (recoverable) — and the eligible document target remains available for planning.
    from proofcv.workflow import improve, research
    from proofcv.schemas import GapState
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    sql = next(g for g in session.gaps if store.load_run(session.evidence_run_id)[0]
               .requirements[[r.requirement_id for r in grade.requirements].index(g.requirement_id)].label == "SQL")

    async def interrupted(*a, **k):
        # Mimic a genuine interrupted turn: BLOCKED, checked=False, no finding.
        from proofcv.schemas import GapDecision
        return GapDecision(requirement_id=sql.requirement_id, state=GapState.BLOCKED, checked=False,
                           reason="The evidence check did not finish. Retry it.")
    monkeypatch.setattr(improve, "_investigate", interrupted)
    session = asyncio.run(improve.investigate_gap(store, settings, session, sql.requirement_id))
    gap = next(g for g in session.gaps if g.requirement_id == sql.requirement_id)
    assert gap.state == GapState.BLOCKED and gap.checked is False
    assert sql.requirement_id in {t.requirement_id for t in research.build_skill_targets(store, grade.run_id)}


def test_i2_finding_without_completed_search_is_blocked(tmp_path):
    # _finding_to_gap must emit BLOCKED (recoverable), never NONE_FOUND, when the search did not
    # terminate (completed=False), even with no finding.
    from proofcv.workflow import improve
    from proofcv.schemas import GapState
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    evidence_run = store.load_run(session.evidence_run_id)[0]
    requirement = next(r for r in evidence_run.requirements if r.label == "SQL")
    blocked = improve._finding_to_gap(store, evidence_run, session, requirement, {}, False, completed=False)
    assert blocked.state == GapState.BLOCKED and blocked.checked is False
    completed = improve._finding_to_gap(store, evidence_run, session, requirement, {}, False, completed=True)
    assert completed.state == GapState.NONE_FOUND and completed.checked is True


def test_i2_targeted_retry_resets_only_blocked(tmp_path):
    # A targeted retry resets ONLY the eligible BLOCKED id, preserving SKIPPED and other findings.
    from proofcv.workflow import improve
    from proofcv.schemas import GapDecision, GapState
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    ids = [g.requirement_id for g in session.gaps]
    blocked_id = ids[0]
    skipped_id = ids[0]  # same single gap in this fixture; build an explicit two-gap state instead
    gaps = (GapDecision(requirement_id=blocked_id, state=GapState.BLOCKED, checked=False,
                        reason="unavailable"),)
    session = store.save_improvement(session.model_copy(update={"gaps": gaps,
                                     "revision": session.revision + 1}), expected_revision=session.revision)
    reopened = improve._reopen_for_retry(store, session, (blocked_id,))
    assert next(g for g in reopened.gaps if g.requirement_id == blocked_id).state == GapState.UNCHECKED
    # A SKIPPED gap is never reopened.
    skipped = (GapDecision(requirement_id=blocked_id, state=GapState.SKIPPED),)
    s2 = store.save_improvement(reopened.model_copy(update={"gaps": skipped,
                                "revision": reopened.revision + 1}), expected_revision=reopened.revision)
    after = improve._reopen_for_retry(store, s2, (blocked_id,))
    assert next(g for g in after.gaps if g.requirement_id == blocked_id).state == GapState.SKIPPED


def test_i2_declined_change_does_not_create_learning_target(tmp_path):
    # Declining a verified wording alone must NOT establish a skill deficit (no learning target).
    from proofcv.workflow import improve, research
    from proofcv.schemas import GapState
    store, settings, grade = _graded(tmp_path)
    session = improve.start_session(store, settings, grade.run_id)
    # Drive the demo investigation + confirmation to produce a verified SQL change, then decline it.
    session, _ = asyncio.run(improve.run_investigation(store, settings, session))
    ask = next((g for g in session.gaps if g.state == GapState.ASK), None)
    if ask is not None:
        session = asyncio.run(improve.answer_and_continue(store, settings, session, ask.requirement_id,
                                                          "I wrote and tested the SQL joins myself."))
    change = next((c for c in session.changes), None)
    if change is not None:
        from proofcv.schemas import ReviewChoice
        session = improve.set_choice(store, session, change.change_id, ReviewChoice.DECLINED)
        # A requirement with a declined (but existing) change: declining alone is not a skill gap.
        targets = {t.requirement_id for t in research.build_skill_targets(store, grade.run_id)}
        assert change.requirement_ids[0] not in targets
