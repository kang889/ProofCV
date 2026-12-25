import json
from time import monotonic

import pytest

from proofcv.ingest import web

URL = "https://jobs.example.test/jobs?jobId=42&type=standard"


@pytest.mark.parametrize("url", [
    "http://example.test/a", "https://127.0.0.1/a", "https://user@public.example/a",
    "https://public.example:444/a", "https://public.example/a?access%5Ftoken=secret",
    "https://[::1]/a", "file:///private.txt",
])
def test_rejects_unsafe_urls(url):
    with pytest.raises(web.WebImportError):
        web.safe_url(url)


def test_rejects_mixed_dns_and_never_follows_redirects(monkeypatch):
    monkeypatch.setattr(web.socket, "getaddrinfo", lambda *args: [
        (None, None, None, None, ("8.8.8.8", 443)), (None, None, None, None, ("127.0.0.1", 443)),
    ])
    with pytest.raises(web.WebImportError, match="public addresses"):
        web.public_address("jobs.example.test", monotonic() + 3)
    monkeypatch.setattr(web, "public_address", lambda *args: "8.8.8.8")
    requests = []

    def request(host, address, path, deadline, limit):
        requests.append((host, address, path))
        return (404 if path == "/robots.txt" else 302), "text/plain", b""

    monkeypatch.setattr(web, "request", request)
    with pytest.raises(web.WebImportError, match="redirects"):
        web.download(URL)
    assert requests == [("jobs.example.test", "8.8.8.8", "/robots.txt"),
                        ("jobs.example.test", "8.8.8.8", "/jobs?jobId=42&type=standard")]


def test_jsonld_matches_selected_job_and_preserves_bullets():
    job = {"@type": "JobPosting", "title": "Fixture Analyst",
           "url": "https://jobs.example.test/job/42",
           "description": "<h2>Responsibilities</h2><ul><li>Prepare a weekly report.</li></ul>",
           "qualifications": ["Use spreadsheets for reporting."], "hiringOrganization": {"name": "Synthetic Co"}}
    page = {"@graph": [job, {**job, "url": "https://jobs.example.test/job/99", "title": "Wrong job"}]}
    data = f'<script type="application/ld+json">{json.dumps(page)}</script>'.encode()
    title, body = web.parse_page(data, "text/html", URL, job=True)
    assert title == "Fixture Analyst"
    assert "Synthetic Co" in body and "- Prepare a weekly report." in body
    assert "Requirements\n- Use spreadsheets for reporting." in body and "Wrong job" not in body


def test_static_main_content_extraction():
    data = b"""<html><body><nav>Home Login Share Menu</nav><article>
    <h1>Reporting analyst</h1><h2>Responsibilities</h2>
    <ul><li>Prepare the weekly financial reports and check the source data for completeness.</li></ul>
    <h2>Requirements</h2><ul><li>Review spreadsheet audit logs on monthly reporting projects.</li></ul>
    </article></body></html>"""
    _, body = web.parse_page(data, "text/html", URL, job=True)
    assert "Requirements" in body and "spreadsheet audit logs" in body and "Share Menu" not in body
    _, portfolio = web.parse_page(data, "text/html", URL, job=False)
    assert "source data for completeness" in portfolio
    with pytest.raises(web.WebImportError, match="Paste|paste"):
        web.parse_page(b"<script>initialize()</script>", "text/html", URL, job=True)
