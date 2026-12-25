from time import monotonic

from proofcv.ingest.documents import document_blocks
from proofcv.ingest.profile import add_document, document_text
from proofcv.ingest.intake import from_source, identity_suggestions
from proofcv.schemas import CandidateSnapshot, IntakeDraft, Profile, Run, SourceType, digest
from proofcv.workflow.provider import Provider
from proofcv.workflow.requirements import extract_report
from proofcv.workflow.state import WorkflowError


def provider_for(settings, profile: CandidateSnapshot) -> Provider:
    suggested = identity_suggestions(profile.original)
    private = (suggested["name"], suggested["contact"], *suggested["links"])
    if isinstance(profile, Profile):
        private += (profile.name, profile.contact, *map(str, profile.links))
    return Provider(settings, private)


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
    store.save_run(run, job=job, sources=(*profile.sources, source.source_id))
    provider.attach_budget(store, run.run_id, "extraction")
    result = await extract_report(job, provider)
    run = run.model_copy(update={
        "requirements": result.rows,
        "extraction": {"method": result.method, "unresolved": result.unresolved,
                       "error": result.error, "notice": result.notice},
        "usage": {"extraction": {**provider.usage(), "seconds": round(monotonic() - started, 3)}},
    })
    store.save_run(run)
    return run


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
