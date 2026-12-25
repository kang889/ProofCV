import asyncio
from io import BytesIO

from docx import Document

from proofcv.config import Settings
from proofcv.ingest import intake
from proofcv.schemas import Profile, SourceType
from proofcv.workflow.service import start_run


def test_partial_import_and_saved_reuse(store, monkeypatch):
    draft = intake.load_intake(store)
    doc = Document()
    doc.add_paragraph("Synthetic Candidate")
    doc.add_paragraph("Built a Python course project.")
    data = BytesIO()
    doc.save(data)
    master = intake.import_input(store, "master_resume", "file", data.getvalue(), name="master.docx")
    ready = intake.attach(draft, master)
    assert ready.candidate().sources == (master.source_id,)
    broken = intake.import_input(store, "master_resume", "file", b"not a PDF", name="scan.pdf")
    unsupported = intake.attach(ready, broken)
    assert unsupported.master == master and unsupported.version == ready.version
    assert unsupported.failures[0].status == "unsupported"
    support = intake.import_input(store, "support", "text", "Local toy benchmark notes.")
    workbench = intake.attach(unsupported, support)
    store.save_intake(workbench)
    revived = intake.load_intake(store)
    assert revived.master == master and revived.evidence == (support,)
    assert store.profile() is None
    job = intake.import_input(store, "job", "file", b"Required: Python\n", name="job.txt")
    run = asyncio.run(start_run(store, store.candidate(), job.preview, Settings(), job_source_id=job.source_id))
    assert run.requirements[0].label == "Python"
    assert store.sources((job.source_id,))[0].source_type == SourceType.JOB


def test_url_content_and_legacy_profile(store, monkeypatch):
    profile = Profile(name="Confirmed Fixture", original="Confirmed Fixture\nfixture@example.test")
    store.save_profile(profile)
    assert intake.load_intake(store).version == profile.version
    monkeypatch.setattr(intake, "download", lambda _: (b"public response snapshot", "text/html"))
    monkeypatch.setattr(intake, "parse_page", lambda *args, **kwargs: ("Public job", "Requirements\n- Learn Python."))
    url = "https://jobs.example.test/jobs?jobId=42&type=standard"
    item = intake.import_input(store, "job", "url", url)
    source = store.sources((item.source_id,))[0]
    assert item.locator == url and item.preview.endswith("Learn Python.") and item.status == "needs_review"
    assert source.snapshot_sha256 and source.sha256 != source.snapshot_sha256
    assert intake.is_url(url) and not intake.is_url(f"{url}\nResponsibilities")
    assert intake.repo_name("https://github.com/owner/project") == "owner/project"
    too_long = intake.import_input(store, "job", "text", "x" * 20_001)
    assert too_long.status == "unsupported" and "20,000" in too_long.notice


def test_remove_keeps_referenced_historical_snapshots(store):
    item = intake.import_input(store, "master_resume", "text", "Used Python for a class project.")
    draft = intake.attach(intake.load_intake(store), item)
    store.save_intake(draft)
    unused = intake.import_input(store, "support", "text", "Unused example material.")
    draft = intake.attach(draft, unused)
    store.save_intake(draft)
    draft = intake.remove(draft, unused)
    store.save_intake(draft)
    assert not store.sources((unused.source_id,))
    run = asyncio.run(start_run(store, draft.candidate(), "Required: Python", Settings()))
    store.save_intake(intake.remove(draft, item))
    assert store.sources((item.source_id,)) and store.load_run(run.run_id)
