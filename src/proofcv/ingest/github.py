import base64
import json
import re
from pathlib import PurePosixPath
from time import monotonic
from urllib.parse import quote

import httpx

from proofcv.evidence.index import ingest
from proofcv.ingest.documents import Block, IngestError
from proofcv.schemas import Kind, Source, SourceType, digest
from proofcv.storage import Storage

REPO = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}/[A-Za-z0-9_.-]{1,100}")
SHA = re.compile(r"[0-9a-f]{40}")
ACCOUNT = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}")
EXCLUDED = {"vendor", "node_modules", "build", "dist", "target", "secrets", "credentials",
            "config", "configs", "generated", "fixtures", "third_party", "__pycache__"}
SUFFIXES = {".md", ".txt", ".py", ".cpp", ".cc", ".cxx", ".h", ".hpp",
            # R11 P2 reviewed text-only fixture extensions for code evidence.
            ".sql", ".js", ".jsx", ".ts", ".tsx"}
MANIFESTS = {"pyproject.toml", "requirements.txt", "cmakelists.txt", "package.json"}
SECRET = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY|gh[pousr]_[A-Za-z0-9]{20,}|"
                    r"github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9_-]{20,}|"
                    r"\b(?:password|secret|token|api[_-]?key)\s*[:=]\s*['\"][^'\"]{5,}", re.I)


def allowed_path(path: str) -> bool:
    parts = path.split("/")
    if "\\" in path or any(
        not part or part.startswith(".") or part.lower() in EXCLUDED
        or re.search(r"secret|credential|(^|[_.-])(?:config|settings|token|key)([_.-]|$)", part, re.I)
        for part in parts
    ):
        return False
    file = PurePosixPath(path)
    return file.suffix.lower() in SUFFIXES or file.name.lower() in MANIFESTS


def repo_blocks(repo: str, commit: str, files: dict[str, str], public: bool) -> list[Block]:
    blocks = []
    for path, content in files.items():
        kind = Kind.DEPENDENCY if PurePosixPath(path).name.lower() in MANIFESTS else Kind.PROJECT
        lines = content.splitlines(keepends=True)
        for start in range(0, len(lines), 8):
            excerpt = "".join(lines[start:start + 8])
            if not excerpt.strip():
                continue
            end = min(start + 8, len(lines))
            link = f"https://github.com/{repo}/blob/{commit}/{quote(path)}#L{start + 1}-L{end}" if public else None
            for offset in range(0, len(excerpt), 1800):
                part = excerpt[offset:offset + 1800]
                if part.strip():
                    locator = f"{path}:{start + 1}–{end}"
                    if len(excerpt) > 1800:
                        locator += f", characters {offset + 1}–{offset + len(part)}"
                    blocks.append(Block(part, locator, kind, path, start + 1, end, link))
    return blocks


def get_json(client: httpx.Client, path: str, deadline: float, **params):
    remaining = deadline - monotonic()
    if remaining <= 0:
        raise TimeoutError
    with client.stream("GET", path, params=params, timeout=min(remaining, 8)) as response:
        response.raise_for_status()
        payload = bytearray()
        for chunk in response.iter_bytes():
            payload.extend(chunk)
            if len(payload) > 12_000_000 or monotonic() >= deadline:
                raise IngestError("GitHub response exceeded the import budget.")
    return json.loads(payload)


def contribution_blocks(client, repo, commit, account, deadline, public) -> list[Block]:
    if not account:
        return []
    base = f"/repos/{repo}/commits"
    commits = get_json(client, base, deadline, sha=commit, author=account, per_page=3)
    blocks = []
    for item in commits[:3]:
        key = item["sha"]
        if not SHA.fullmatch(key):
            continue
        detail = get_json(client, f"{base}/{key}", deadline, per_page=30)
        if ((detail.get("author") or {}).get("login", "").casefold() != account.casefold()
                or not detail["commit"]["verification"]["verified"]):
            continue
        paths = ", ".join(row["filename"] for row in detail.get("files", []) if allowed_path(row["filename"]))
        if paths:
            text = f"GitHub attributes signed commit {key} to the candidate-confirmed account. Changed files: {paths}"
            link = f"https://github.com/{repo}/commit/{key}" if public else None
            blocks.append(Block(text[:1500], f"GitHub signed commit {key}", Kind.OWNERSHIP, link=link))
    return blocks


def snapshot(store: Storage, repo: str, token: str = "", *, account: str = "",
             transport: httpx.BaseTransport | None = None) -> Source:
    if not REPO.fullmatch(repo) or repo.split("/")[-1] in {".", ".."}:
        raise IngestError("Use a selected GitHub repository in owner/repo format.")
    if account and not ACCOUNT.fullmatch(account):
        raise IngestError("Enter a valid candidate-confirmed GitHub account.")
    headers = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    base = f"/repos/{repo}"
    deadline = monotonic() + 25
    commit = "unavailable"
    public = False
    notice = ""
    files = {}
    ownership = []
    selection_key = digest(account.casefold())
    try:
        with httpx.Client(base_url="https://api.github.com", headers=headers,
                          follow_redirects=False, transport=transport) as client:
            metadata = get_json(client, base, deadline)
            public = metadata["private"] is False
            resolved = get_json(client, f"{base}/commits/{quote(metadata['default_branch'], safe='')}", deadline)
            commit = resolved["sha"]
            tree_sha = resolved["commit"]["tree"]["sha"]
            if not SHA.fullmatch(commit) or not SHA.fullmatch(tree_sha):
                raise IngestError("GitHub returned an invalid commit identifier.")
            with store.connect(readonly=True) as db:
                rows = db.execute("""SELECT record FROM sources WHERE json_extract(record,'$.locator')=?
                    AND json_extract(record,'$.version')=?""", (repo, commit)).fetchall()
            for row in rows:
                cached = Source.model_validate_json(row[0])
                if (cached.access_state == "ok" and not cached.notice and cached.selection_key == selection_key
                        and (cached.privacy == "public") == public):
                    return cached
            tree = get_json(client, f"{base}/git/trees/{tree_sha}", deadline, recursive="1")
            eligible = [item for item in tree["tree"] if item.get("type") == "blob"
                        and item.get("mode") in {"100644", "100755"} and item.get("size", 0) <= 200_000
                        and allowed_path(item["path"])]
            eligible.sort(key=lambda item: (not item["path"].lower().startswith(("readme", "docs/", "tests/")),
                                            item["path"]))
            if tree.get("truncated") or len(eligible) > 200:
                notice = "Only part of this repository was indexed."
            total = 0
            for entry in eligible[:200]:
                path = entry["path"]
                result = get_json(client, f"{base}/contents/{quote(path)}", deadline, ref=commit)
                if result.get("type") != "file" or result.get("encoding") != "base64":
                    continue
                data = base64.b64decode(result["content"])
                if len(data) > 200_000 or b"\0" in data:
                    continue
                total += len(data)
                if total > 20_000_000:
                    notice = "Repository size limit reached."
                    break
                decoded = data.decode("utf-8", errors="replace")
                if not SECRET.search(decoded):
                    files[path] = decoded
            ownership = contribution_blocks(client, repo, commit, account, deadline, public)
    except (httpx.HTTPError, KeyError, TypeError, ValueError, TimeoutError):
        notice = "GitHub access was unavailable or the indexing budget was reached."
    raw = json.dumps({"files": files, "contributions": [item.excerpt for item in ownership]},
                     ensure_ascii=False, sort_keys=True).encode()
    access = "ok" if files or not notice else "unavailable"
    source = Source(source_type=SourceType.REPO, title=repo, locator=repo, sha256=digest(raw),
                    version=commit, privacy="public" if public else "private", access_state=access,
                    notice=notice, selection_key=selection_key)
    return ingest(store, source, raw, [*repo_blocks(repo, commit, files, public), *ownership])
