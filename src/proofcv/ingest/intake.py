"""Local intake and evidence selection, independent of Streamlit and inference."""
import json
import re
from pathlib import PurePath
from urllib.parse import urlsplit

from proofcv.ingest.documents import IngestError
from proofcv.ingest.github import REPO, snapshot
from proofcv.ingest.profile import add_document
from proofcv.ingest.web import WebImportError, download, parse_page, safe_url
from proofcv.schemas import IntakeDraft, IntakeItem, Profile, SourceType, new_id

KINDS = {
    "master_resume": SourceType.RESUME, "job": SourceType.JOB, "portfolio": SourceType.PORTFOLIO,
    "repo": SourceType.REPO, "support": SourceType.DOCUMENT, "reference": SourceType.REFERENCE,
    "declaration": SourceType.CONFIRMATION,
}
ROLES = {kind: role for role, kind in KINDS.items()}
MAX_JOB = 20_000
MAX_EVIDENCE = 29
EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
PHONE = re.compile(r"(?<!\w)\+?\d[\d ().-]{7,}\d(?!\w)")
LINK = re.compile(r"https://[^\s<>]+")


def is_url(text: str) -> bool:
    value = text.strip()
    if re.fullmatch(r"https?://[^\s]+", value, re.I) is None:
        return False
    try:
        return bool(urlsplit(value).hostname)
    except ValueError:
        return False


def repo_name(value: str) -> str:
    value = value.strip()
    if is_url(value):
        parts = urlsplit(safe_url(value))
        if parts.hostname != "github.com" or parts.query:
            raise IngestError("Use a GitHub repository URL or owner/repo.")
        value = parts.path.strip("/")
    if not REPO.fullmatch(value) or value.split("/")[-1] in {".", ".."}:
        raise IngestError("Use a GitHub repository URL or owner/repo.")
    return value


def identity_suggestions(resume: str) -> dict:
    lines = [line.strip() for line in resume.splitlines() if line.strip()][:6]
    name = lines[0] if lines and re.fullmatch(r"[^\W\d_]+(?:[ .’'\-]+[^\W\d_]+){1,4}", lines[0]) else ""
    if name.casefold() in {"curriculum vitae", "master resume", "professional resume", "professional summary"}:
        name = ""
    header = "\n".join(lines)
    contacts = [*dict.fromkeys([*EMAIL.findall(header), *PHONE.findall(header)])]
    links = [link.rstrip(".,);") for link in dict.fromkeys(LINK.findall(header))][:4]
    return {"name": name, "contact": " · ".join(contacts)[:180], "links": tuple(links)}


def from_source(source, preview="", method=None):
    return IntakeItem(
        role=ROLES[source.source_type], method=method or ("url" if source.locator else "file"),
        title=source.title, locator=source.locator, source_id=source.source_id,
        version=source.version, sha256=source.sha256, preview=preview,
        status={"ok": "ready", "unsupported": "unsupported", "unavailable": "unavailable"}[source.access_state],
        notice=source.notice, error_code=source.access_state if source.access_state != "ok" else "",
    )


def load_intake(store) -> IntakeDraft:
    if (saved := store.intake()) is not None:
        return saved
    profile = store.profile()
    if profile is None:
        return IntakeDraft()
    sources = store.sources(profile.sources)
    master = next((from_source(source, profile.original) for source in sources
                   if source.source_type == SourceType.RESUME and source.access_state == "ok"), None)
    evidence = tuple(from_source(source) for source in sources
                     if source.source_type not in {SourceType.RESUME, SourceType.JOB})
    last = store.load_run()
    return IntakeDraft(version=profile.version, master=master, evidence=evidence,
                       run_id=last[0].run_id if last and last[0].profile_version == profile.version else "")


def failure(role, method, title, message, *, locator="", code="invalid_source"):
    return IntakeItem(role=role, method=method, title=title, locator=locator,
                      status="unavailable" if method == "url" else "unsupported",
                      error_code=code, notice=message)


def import_input(store, role, method, value, *, name="", locator="", token="", account="") -> IntakeItem:
    title = PurePath(name.replace("\\", "/")).name[:160] if name else role.replace("_", " ").capitalize()
    link = ""
    try:
        if role == "repo":
            link = repo_name(value)
            source = snapshot(store, link, token, account=account)
            raw = store.raw_source(source.source_id)
            preview = ""
            if raw and source.access_state == "ok":
                files = json.loads(raw).get("files", {})
                preview = "\n".join(list(files)[:12])
            return from_source(source, preview, "url").model_copy(update={"ownership_account": account})
        if locator:
            link = safe_url(locator)
        snapshot_bytes = None
        if method == "url":
            link = safe_url(value)
            snapshot_bytes, content_type = download(link)
            title, value = parse_page(snapshot_bytes, content_type, link, job=role == "job")
        if method == "file":
            if role in {"master_resume", "job", "reference"} and PurePath(title).suffix.lower() not in {
                ".pdf", ".docx", ".txt",
            }:
                raise IngestError("Use a PDF, DOCX or TXT file for this input.")
            data = value
        else:
            if role == "job" and len(value) > MAX_JOB:
                raise IngestError("The posting exceeds 20,000 characters. Paste the relevant sections.")
            data = value.encode()
            title = title if title.lower().endswith(".txt") else title + ".txt"
        source, preview = add_document(store, title, data, KINDS[role], locator=link,
                                       public=bool(snapshot_bytes), snapshot=snapshot_bytes)
        if role == "job" and len(preview) > MAX_JOB:
            store.discard_unused_source(source.source_id)
            raise IngestError("The posting exceeds 20,000 characters. Paste the relevant sections.")
        item = from_source(source, preview, method)
        if method == "url" and item.status == "ready":
            item = item.model_copy(update={"status": "needs_review"})
        return item
    except WebImportError as exc:
        return failure(role, method, title, str(exc), locator=link, code=exc.code)
    except IngestError as exc:
        return failure(role, method, title, str(exc), locator=link)


def attach(draft: IntakeDraft, item: IntakeItem, *, retry_id: str = "") -> IntakeDraft:
    failures = tuple(f for f in draft.failures if f.item_id != retry_id and
                     (f.role, f.method, f.title, f.locator) != (item.role, item.method, item.title, item.locator))
    if item.status not in {"ready", "needs_review"}:
        return draft.model_copy(update={"failures": (*failures[-28:], item)})
    if item.role == "job":
        return draft.model_copy(update={"job": item, "failures": failures, "job_input": ""})
    if item.role == "master_resume":
        changed = not draft.master or draft.master.source_id != item.source_id
        return draft.model_copy(update={"master": item, "resume_input": "", "failures": failures,
                                        "version": new_id() if changed else draft.version})
    items = list(draft.evidence)
    replace_at = next((index for index, old in enumerate(items)
                       if old.source_id == item.source_id or retry_id and old.item_id == retry_id
                       or item.locator and (old.role, old.locator) == (item.role, item.locator)), None)
    if replace_at is None and any((old.role, old.sha256, old.version, old.locator) ==
                                  (item.role, item.sha256, item.version, item.locator) for old in items):
        return draft.model_copy(update={"failures": failures})
    if replace_at is not None:
        changed = items[replace_at].source_id != item.source_id
        items[replace_at] = item
    else:
        if len(items) >= MAX_EVIDENCE or (item.role in {"repo", "support"} and
                sum(old.role == item.role for old in items) >= {"repo": 5, "support": 12}[item.role]):
            blocked = failure(item.role, item.method, item.title, "Remove an old source to stay within the library limits.")
            return draft.model_copy(update={"failures": (*failures[-28:], blocked)})
        items.append(item)
        changed = True
    return draft.model_copy(update={"evidence": tuple(items), "failures": failures,
                                    "version": new_id() if changed else draft.version})


def remove(draft: IntakeDraft, item: IntakeItem) -> IntakeDraft:
    if item in draft.failures:
        return draft.model_copy(update={"failures": tuple(f for f in draft.failures if f != item)})
    if item == draft.job:
        return draft.model_copy(update={"job": None, "job_input": ""})
    if item == draft.master:
        return draft.model_copy(update={"master": None, "version": new_id(), "resume_input": ""})
    return draft.model_copy(update={"evidence": tuple(s for s in draft.evidence if s != item), "version": new_id()})


def confirmed_profile(candidate, name, contact, links, *, font="Calibri", account=""):
    return Profile(**candidate.model_dump(), name=name.strip(), contact=contact.strip(),
                   links=tuple(safe_url(link) for link in links), resume_font=font, github_account=account.strip())
