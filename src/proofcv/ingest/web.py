"""Bounded fetch and extraction for a user-selected public HTTPS page."""
import http.client
import ipaddress
import json
import re
import socket
import ssl
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from threading import BoundedSemaphore, Timer
from time import monotonic
from urllib.parse import parse_qsl, unquote, urljoin, urlsplit
from urllib.robotparser import RobotFileParser

from proofcv.ingest.documents import IngestError

MAX_BYTES = 750_000
DEADLINE = 15
AGENT = "ProofCV"
SENSITIVE = re.compile(r"token|secret|pass(?:word)?|auth|credential|session|signature|api.?key|^key$|"
                       r"^code$|^sig$|^jwt$|^ticket$|^sso$|^otp$|^access$|^state$|^email$|^x-amz", re.I)
DNS = ThreadPoolExecutor(max_workers=4, thread_name_prefix="proofcv-dns")
DNS_SLOTS = BoundedSemaphore(4)


class WebImportError(IngestError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def safe_url(url: str) -> str:
    try:
        parts = urlsplit(url)
        host = parts.hostname
        if (len(url) > 1500 or any(c.isspace() or ord(c) < 32 for c in url) or "\\" in url
                or parts.scheme != "https" or not host or parts.port not in {None, 443}
                or parts.username is not None or parts.password is not None):
            raise ValueError
        host = host.rstrip(".")
        if "." not in host or re.fullmatch(r"[\d.]+", host) or ":" in host:
            raise ValueError
        if not re.fullmatch(r"[A-Za-z0-9.-]+", host):
            raise ValueError
        if any(SENSITIVE.search(unquote(key)) for key, _ in parse_qsl(parts.query, keep_blank_values=True)):
            raise WebImportError("credential_url", "Remove credential or session parameters from the public link.")
        return parts._replace(fragment="").geturl()
    except WebImportError:
        raise
    except ValueError as exc:
        raise WebImportError("invalid_url", "Use a public HTTPS link without embedded credentials.") from exc


def public_address(host, deadline):
    if not DNS_SLOTS.acquire(blocking=False):
        raise WebImportError("dns_busy", "URL lookup is busy. Try again or paste text.")
    future = DNS.submit(socket.getaddrinfo, host, 443, 0, socket.SOCK_STREAM)
    future.add_done_callback(lambda _: DNS_SLOTS.release())
    addresses = {item[4][0] for item in future.result(timeout=max(0, deadline - monotonic()))}
    resolved = [ipaddress.ip_address(address) for address in addresses]
    if not resolved or any(not ip.is_global or ip.is_multicast or ip.is_reserved for ip in resolved):
        raise WebImportError("private_address", "The link must resolve only to public addresses.")
    return sorted(addresses, key=lambda address: (":" in address, address))[0]


class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, address, deadline):
        super().__init__(host, timeout=max(0.01, min(5, deadline - monotonic())))
        self.address, self.deadline = address, deadline
        self.timer = None

    def connect(self):
        raw = socket.create_connection((self.address, 443), self.timeout)
        try:
            self.sock = ssl.create_default_context().wrap_socket(raw, server_hostname=self.host)
            connection = self.sock
            def expire():
                try:
                    connection.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
            self.timer = Timer(max(0, self.deadline - monotonic()), expire)
            self.timer.daemon = True
            self.timer.start()
        except Exception:
            raw.close()
            raise


def request(host, address, path, deadline, limit):
    if monotonic() >= deadline:
        raise TimeoutError
    connection = PinnedHTTPS(host, address, deadline)
    try:
        connection.request("GET", path, headers={"Accept": "text/html, text/plain", "User-Agent": AGENT})
        with connection.getresponse() as response:
            content_type = response.headers.get_content_type()
            if response.status != 200:
                return response.status, content_type, b""
            if content_type not in {"text/html", "text/plain", "application/xhtml+xml"}:
                raise WebImportError("content_type", "This link is not a readable web page. Upload or paste the text.")
            body = bytearray()
            while chunk := response.read1(16_384):
                body.extend(chunk)
                if len(body) > limit:
                    raise WebImportError("page_limit", "This page exceeds the import size limit. Paste the relevant text.")
                if monotonic() >= deadline:
                    raise TimeoutError
            return response.status, content_type, bytes(body)
    finally:
        if connection.timer:
            connection.timer.cancel()
        connection.close()


def download(url: str) -> tuple[bytes, str]:
    parts = urlsplit(safe_url(url))
    deadline = monotonic() + DEADLINE
    try:
        address = public_address(parts.hostname, deadline)
        status, _, raw = request(parts.hostname, address, "/robots.txt", deadline, 64_000)
        if status == 200:
            robots = RobotFileParser()
            robots.parse(raw.decode("utf-8", errors="replace").splitlines())
            if not robots.can_fetch(AGENT, parts.geturl()):
                raise WebImportError("robots", "This site disallows this import. Paste the text you can access.")
        elif status not in {404, 410}:
            raise WebImportError("robots", "This site's access rules could not be verified. Paste the text instead.")
        path = (parts.path or "/") + (f"?{parts.query}" if parts.query else "")
        status, content_type, raw = request(parts.hostname, address, path, deadline, MAX_BYTES)
        if status != 200:
            reason = "This link redirects. Use its direct public HTTPS URL or paste the text." if 300 <= status < 400 else (
                f"The site returned HTTP {status}. Open the posting yourself and paste or upload its text."
            )
            raise WebImportError("page_unavailable", reason)
        return raw, content_type
    except (OSError, http.client.HTTPException, TimeoutError) as exc:
        raise WebImportError("network", "The page could not be reached in time. Retry it or paste the text.") from exc


class Page(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []
        self.jsonld = []
        self.script = None
        self.hidden = 0

    def handle_starttag(self, tag, attrs):
        if tag == "script" and (dict(attrs).get("type") or "").split(";")[0].strip() == "application/ld+json":
            self.script = []
        if tag in {"script", "style", "template", "noscript"}:
            self.hidden += 1
        if not self.hidden and tag in {"p", "div", "li", "br", "h1", "h2", "h3", "h4", "section"}:
            self.parts.append("\n- " if tag == "li" else "\n")

    def handle_endtag(self, tag):
        if tag == "script" and self.script is not None:
            try:
                self.jsonld.append(json.loads("".join(self.script)))
            except (ValueError, RecursionError):
                pass
            self.script = None
        if tag in {"script", "style", "template", "noscript"} and self.hidden:
            self.hidden -= 1
        if not self.hidden and tag in {"p", "div", "li", "h1", "h2", "h3", "h4", "section"}:
            self.parts.append("\n")

    def handle_data(self, data):
        if self.script is not None:
            self.script.append(data)
        if not self.hidden:
            self.parts.append(data)

    def text(self):
        return "\n".join(line.strip() for line in "".join(self.parts).splitlines() if line.strip())


def html_text(value):
    parser = Page()
    parser.feed(value)
    return parser.text()


def job_objects(values):
    pending = list(values)
    while pending:
        value = pending.pop()
        if isinstance(value, list):
            pending.extend(value)
        elif isinstance(value, dict):
            types = value.get("@type", ())
            if isinstance(types, str):
                types = (types,)
            if isinstance(types, (tuple, list)) and any(str(t).rstrip("/").split("/")[-1] == "JobPosting" for t in types):
                yield value
            pending.append(value.get("@graph"))


def selects_job(url, locator):
    candidate = urlsplit(urljoin(url, locator))
    selected = urlsplit(url)
    if selected.hostname != candidate.hostname or candidate.scheme != "https":
        return False
    ids = dict((key.lower(), val) for key, val in parse_qsl(selected.query))
    other_ids = dict((key.lower(), val) for key, val in parse_qsl(candidate.query))
    if ids.get("jobid"):
        return (other_ids.get("jobid") == ids["jobid"]
                or candidate.path.rstrip("/").rsplit("/", 1)[-1] == ids["jobid"])
    return selected.path.rstrip("/") == candidate.path.rstrip("/")


def job_text(page: Page, url: str) -> tuple[str, str] | None:
    jobs = list(job_objects(page.jsonld))
    matches = [job for job in jobs if isinstance(job.get("url"), str) and selects_job(url, job["url"])]
    if len(matches) == 1:
        job = matches[0]
    elif len(jobs) == 1 and not isinstance(jobs[0].get("url"), str):
        job = jobs[0]
    elif jobs:
        raise WebImportError("multiple_jobs", "Open one specific job posting and import its direct URL or paste its text.")
    else:
        return None
    title = html_text(str(job.get("title") or "")) or "Job posting"
    company = job.get("hiringOrganization")
    company = company.get("name", "") if isinstance(company, dict) else ""
    description = html_text(job["description"]) if isinstance(job.get("description"), str) else ""
    sections = [description] if description else []
    for field, heading in (("responsibilities", "Responsibilities"), ("qualifications", "Requirements")):
        value = job.get(field)
        if isinstance(value, str):
            text = html_text(value)
        elif isinstance(value, list):
            text = "\n".join(f"- {html_text(item)}" for item in value if isinstance(item, str) and item.strip())
        else:
            text = ""
        if text and text not in description:
            sections.append(f"{heading}\n{text}")
    if len(" ".join(sections).strip()) < 20:
        return None
    return title, "\n\n".join([title, *([str(company)] if company else []), *sections])


def parse_page(raw: bytes, content_type: str, url: str, *, job: bool) -> tuple[str, str]:
    html = raw.decode("utf-8-sig", errors="replace")
    page = Page()
    if content_type == "text/plain":
        main = html.strip()
    else:
        page.feed(html)
        if job and (structured := job_text(page, url)):
            return structured
        from trafilatura import extract
        main = extract(html, url=url, output_format="markdown", include_comments=False, include_links=False,
                       favor_precision=True) or ""
    folded = main.lower()
    if len(main) < 40 or re.search(r"verify you are human|checking your browser|access denied|"
                                   r"enable javascript to continue|sign in to view|captcha", folded):
        raise WebImportError("unreadable_page", "This page needs browser access. Paste or upload the text you can see.")
    if job:
        sections = re.findall(r"(?mi)^\s*#*\s*((?:key\s+)?responsibilities|requirements|qualifications|"
                              r"what you.ll do|about the (?:role|job)|job description)\s*[:#]*\s*$", main)
        if not sections or len(sections) != len(set(sections)):
            raise WebImportError("not_job", "Could not identify one job posting. Open its direct page or paste the listing.")
    return urlsplit(url).hostname, main
