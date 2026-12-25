from dataclasses import replace
from time import monotonic

from proofcv.evidence.index import authorized_sources
from proofcv.ingest.documents import document_blocks
from proofcv.ingest.profile import add_document, document_text
from proofcv.ingest.intake import from_source, identity_suggestions
from proofcv.schemas import CandidateSnapshot, IntakeDraft, Profile, Run, SourceType, digest
from proofcv.workflow.provider import Provider
from proofcv.workflow.requirements import extract_report, local_report, normalize
from proofcv.workflow.state import WorkflowError


def provider_for(settings, profile: CandidateSnapshot, qualification=None) -> Provider:
    suggested = identity_suggestions(profile.original)
    private = (suggested["name"], suggested["contact"], *suggested["links"])
    if isinstance(profile, Profile):
        private += (profile.name, profile.contact, *map(str, profile.links))
    provider = Provider(settings, private)
    provider.qualified = qualification
    return provider


async def start_run(store, profile, job, settings, *, url="", job_source_id="") -> Run:
    started = monotonic()
    if not job.strip() or len(job) > 20_000:
        raise WorkflowError("Paste a job posting of 1–20,000 characters.")
    provider = provider_for(settings, profile)
    if job_source_id:
        sources = store.sources((job_source_id,))
        if not sources or sources[0].source_type != SourceType.JOB or sources[0].access_state != "ok":
            raise WorkflowError("Reimport the job posting before starting analysis.")
        source = sources[0]
        raw = store.raw_source(source.source_id)
        if raw is None or digest(raw) != source.sha256 or not source.owner_selected:
            raise WorkflowError("The saved job source changed. Reimport it before starting analysis.")
        blocks = document_blocks(source.title, raw, SourceType.JOB)
        if job != document_text(source.title, raw, blocks):
            raise WorkflowError("Save the edited job text before starting analysis.")
    else:
        source, _ = add_document(store, "Job posting.txt", job.encode(), SourceType.JOB, locator=url)
    run = Run(profile_version=profile.version, job_version=digest(job), model=provider.identity,
              budgets={"model_calls": settings.model_calls, "investigation_calls": settings.investigation_calls})
    run = with_extraction(run, local_report(job)).model_copy(update={
        "usage": {"extraction": {**provider.usage(), "seconds": round(monotonic() - started, 3)}}
    })
    store.save_run(run, job=job, sources=(*profile.sources, source.source_id))
    return run


def with_extraction(run, report):
    return run.model_copy(update={"requirements": report.rows, "extraction": {
        **run.extraction, "method": report.method, "unresolved": report.unresolved,
        "pending": [[item.start, item.end] for item in report.pending], "excluded": report.excluded,
        "error": report.error, "notice": report.notice,
    }})


def saved_requirements(store, run_id):
    saved = store.load_run(run_id)
    profile = store.candidate()
    if (not saved or not profile or profile.version != saved[0].profile_version
            or digest(saved[1]) != saved[0].job_version):
        raise WorkflowError("The saved profile or posting changed. Start a new analysis from Inputs.")
    for source in authorized_sources(store, run_id):
        if source.source_type == SourceType.JOB:
            raw = store.raw_source(source.source_id)
            if source.access_state != "ok" or raw is None or digest(raw) != source.sha256:
                raise WorkflowError("The original posting source changed. Reimport it from Inputs.")
    return saved, profile


def pending_report(run, job):
    local = local_report(job)
    resolved = {tuple(span) for row in run.requirements for span in row.source_ranges}
    resolved.update(map(tuple, run.extraction.get("ignored", [])))
    return replace(local, rows=run.requirements, method=run.extraction.get("method", local.method),
                   pending=tuple(s for s in local.pending if (s.start, s.end) not in resolved))


async def retry_extraction(store, run_id, settings, qualification=None):
    (run, job, _), profile = saved_requirements(store, run_id)
    if run.status != "extracted":
        raise WorkflowError("Save changes to the reviewed requirements before retrying extraction.")
    started = monotonic()
    provider = provider_for(settings, profile, qualification)
    if provider.identity != run.model:
        raise WorkflowError("This application uses a different model. Start a new analysis to change models.")
    provider.attach_budget(store, run_id, "extraction")
    report = await extract_report(job, provider, saved=pending_report(run, job))
    run = with_extraction(run, report).model_copy(update={"usage": {**run.usage,
        "extraction": {**provider.usage(), "attempts": store.model_attempts(run_id).get("extraction", 0),
                       "seconds": round(monotonic() - started, 3)},
    }})
    store.save_run(run)
    return run


def reextract(store, run_id):
    (run, job, _), _ = saved_requirements(store, run_id)
    if run.status != "extracted":
        raise WorkflowError("Save requirement changes before re-extracting this posting.")
    report = local_report(job)
    covered = {span for row in run.requirements for span in row.source_ranges}
    additions = tuple(row for row in report.rows if not covered.intersection(row.source_ranges))
    rows = tuple(sorted((*run.requirements, *additions), key=lambda row: row.source_ranges))
    run = with_extraction(run, replace(report, rows=rows))
    run = with_extraction(run, pending_report(run, job))
    store.save_run(run)
    return run


def save_requirements(store, run, criteria, offsets, scored, acknowledged):
    (saved, job, draft), _ = saved_requirements(store, run.run_id)
    if run != saved:
        raise WorkflowError("This application changed in another session. Reopen it and review the latest requirements.")
    if not 1 <= len(criteria) <= 24:
        raise WorkflowError("Select between 1 and 24 requirements before saving your review.")
    rows = tuple(row.model_copy(update={"user_reviewed": True, "score_responsibility": score})
                 for row, score in zip(normalize(job, criteria, offsets=offsets), scored, strict=True))
    unchanged = rows == run.requirements
    updated = run if unchanged else run.model_copy(update={
        "requirements": rows, "status": "extracted", "matches": (), "trace": (), "pending_requirements": (),
        "investigation_resumes": 0, "usage": {key: usage for key, usage in run.usage.items() if key == "extraction"},
    })
    updated = with_extraction(updated, pending_report(updated, job))
    updated.extraction.update(acknowledged=acknowledged)
    updated = updated.model_copy(update={"extraction": {**updated.extraction, "error": run.extraction.get("error", ""),
                                                        "notice": run.extraction.get("notice", "")}})
    store.save_run(updated, draft=draft if unchanged else None)
    return updated


async def demo_run(store, settings):
    original = ("Built a Python experiment runner for synthetic data.\n"
                "Benchmarked inference at 24 ms on 100 local synthetic requests.\n"
                "Degree coursework includes data structures.")
    source, _ = add_document(store, "Synthetic master resume.txt", original.encode(), SourceType.RESUME)
    team, _ = add_document(store, "Team project note.md",
                           b"The team tested an MCP integration. The candidate's contribution is unknown.",
                           SourceType.DOCUMENT)
    profile = Profile(name="Alex Sample", contact="alex@example.test", links=("https://example.test/",),
                      original=original, sources=(source.source_id, team.source_id))
    store.save_profile(profile)
    job = "Required: Python or C++\nRequired: MCP\nPreferred: PyTorch\nEligibility: Work authorization"
    run = await start_run(store, profile, job, settings)
    store.save_intake(IntakeDraft(version=profile.version, master=from_source(source, original, "text"),
                                  evidence=(from_source(team),), run_id=run.run_id))
    return run, job
