import pytest

from proofcv.ingest.profile import add_document
from proofcv.schemas import Profile, Run, SourceType, digest
from proofcv.storage import Storage


@pytest.fixture
def store(tmp_path):
    db = Storage(tmp_path / "proofcv.sqlite3")
    db.initialize()
    return db


@pytest.fixture
def sample(store):
    original = "Built a Python experiment runner.\nDocumented local workloads."
    source, _ = add_document(store, "resume.txt", original.encode(), SourceType.RESUME)
    profile = Profile(name="Synthetic Candidate", contact="candidate@example.test",
                      sources=(source.source_id,), original=original)
    store.save_profile(profile)
    job = "Required: Python or C++\nPreferred: PyTorch"
    run = Run(profile_version=profile.version, job_version=digest(job), model="synthetic-demo/v1")
    store.save_run(run, job=job, sources=profile.sources)
    return profile, run, job
