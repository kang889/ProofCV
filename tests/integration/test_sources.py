import base64

import httpx

from proofcv.evidence.index import search
from proofcv.evidence.tools import EvidenceTools
from proofcv.ingest.github import snapshot
from proofcv.schemas import Run, digest


def test_github_pins_files_and_excludes_secrets(store):
    sha = "1" * 40
    seen = []

    def respond(request):
        path = request.url.path
        seen.append(path)
        if path.endswith("owner/project"):
            result = {"private": False, "default_branch": "main"}
        elif "/commits/" in path:
            result = {"sha": sha, "commit": {"tree": {"sha": sha}}}
        elif "/git/trees/" in path:
            assert path.endswith(sha)
            result = {"tree": [{"type": "blob", "mode": "100644", "path": f, "size": 40}
                               for f in ("src/app.py", ".env", "secrets/config.py")]}
        else:
            assert path.endswith("src/app.py") and request.url.params["ref"] == sha
            result = {"type": "file", "encoding": "base64",
                      "content": base64.b64encode(b"def train_python():\n    return True\n").decode()}
        return httpx.Response(200, json=result)

    transport = httpx.MockTransport(respond)
    repo = snapshot(store, "owner/project", transport=transport)
    assert snapshot(store, "owner/project", transport=transport).source_id == repo.source_id
    run = Run(profile_version="fixture", job_version=digest("job"), model="fixture")
    store.save_run(run, job="job", sources=(repo.source_id,))
    _, span = search(store, run.run_id, "train_python")[0]
    assert span.version == sha and span.start == 1 and span.end == 2
    assert str(span.link).endswith(f"/blob/{sha}/src/app.py#L1-L2")
    assert not any(".env" in path or "secrets" in path for path in seen)
    denied = snapshot(store, "owner/denied", transport=httpx.MockTransport(
        lambda request: httpx.Response(404),
    ))
    assert denied.access_state == "unavailable"


def test_signed_ownership_requires_selected_account_and_verified_commit(store):
    sha = "e" * 40

    def respond(request):
        path = request.url.path
        if path.endswith("owner/signed"):
            result = {"private": True, "default_branch": "main"}
        elif path.endswith("/commits/main"):
            result = {"sha": sha, "commit": {"tree": {"sha": sha}}}
        elif "/git/trees/" in path:
            result = {"tree": []}
        elif path.endswith("/commits"):
            assert request.url.params["author"] == "fixture-user"
            result = [{"sha": sha}]
        else:
            result = {"author": {"login": "fixture-user"}, "commit": {"verification": {"verified": True}},
                      "files": [{"filename": "src/train.py"}, {"filename": "secrets/.env"}]}
        return httpx.Response(200, json=result)

    source = snapshot(store, "owner/signed", account="fixture-user", transport=httpx.MockTransport(respond))
    run = Run(profile_version="fixture", job_version="fixture", model="fixture")
    store.save_run(run, job="Fixture", sources=(source.source_id,))
    record = EvidenceTools(store, run.run_id).get_contribution_evidence(source.source_id, "training")[0]
    assert record["kind"] == "ownership" and sha in record["text"]
    assert "src/train.py" in record["text"] and ".env" not in record["text"]
    assert "fixture-user" not in record["text"]
