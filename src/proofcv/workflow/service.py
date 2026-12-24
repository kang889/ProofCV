from time import monotonic

from proofcv.ingest.profile import add_document
from proofcv.schemas import Profile, Run, SourceType, digest
from proofcv.workflow.provider import Provider
from proofcv.workflow.requirements import extract


def provider_for(settings, profile: Profile) -> Provider:
    return Provider(settings, (profile.name, profile.contact, *map(str, profile.links)))


async def start_run(store, profile, job, settings, *, url="") -> Run:
    started = monotonic()
    provider = provider_for(settings, profile)
    requirements = await extract(job, provider)
    source, _ = add_document(store, "Job posting.txt", job.encode(), SourceType.JOB, locator=url)
    run = Run(profile_version=profile.version, job_version=digest(job), model=provider.identity,
              requirements=requirements, usage={"extraction": {**provider.usage(),
                                                                "seconds": round(monotonic() - started, 3)}})
    store.save_run(run, job=job, sources=(*profile.sources, source.source_id))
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
    return await start_run(store, profile, job, settings), job
