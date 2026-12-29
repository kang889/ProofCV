"""D3/D4 unit tests: term sanitisation, catalog retrieval, GitHub search filters and the
read_resource boundary — all offline with injected httpx transports. No candidate data leaves
the service; no arbitrary URL/path reaches the network."""
import httpx
import pytest

from proofcv.workflow import research
from proofcv.workflow.research_catalog import CATALOG, match_catalog


def test_sanitize_terms_rejects_pii_and_paths_and_caps_to_five():
    raw = ["SQL", "python", "jane@example.com", "https://x.test/a", "../etc/passwd",
           "docker", '"quoted"', "experience", "mcp", "api", "data"]
    terms = research.sanitize_terms(raw)
    assert "sql" in terms and "python" in terms and "docker" in terms
    # PII, URL, path, quoted phrase and the generic stopword are all dropped.
    assert not any("@" in t or "/" in t or "http" in t or '"' in t for t in terms)
    assert "experience" not in terms
    assert len(terms) <= 5


def test_match_catalog_is_retrieval_over_reviewed_entries():
    entries = match_catalog(frozenset({"sql", "python"}), "any")
    assert entries and all(e.url.startswith("https://") for e in entries)
    # roadmap.sh entry is link-only (no copied content) — its access note says so.
    sqlpy = next((e for e in entries if e.resource_id == "cat-sql-python"), None)
    assert sqlpy is not None and "redistribution" in sqlpy.access_note.lower()


def test_github_repo_search_filters_unsuitable_repos():
    def respond(request):
        assert request.url.path == "/search/repositories"
        assert "q" in request.url.params
        return httpx.Response(200, json={"incomplete_results": False, "items": [
            {"full_name": "owner/good-example", "private": False, "archived": False,
             "disabled": False, "fork": False, "description": "A clean example",
             "license": {"spdx_id": "MIT"}},
            {"full_name": "owner/archived", "private": False, "archived": True, "fork": False},
            {"full_name": "owner/forked", "private": False, "fork": True},
            {"full_name": "owner/private", "private": True},
        ]})
    results = research.github_repo_search(["sql", "python"], "example",
                                          transport=httpx.MockTransport(respond))
    names = [r.get("full_name") for r in results if "full_name" in r]
    assert names == ["owner/good-example"]  # archived/fork/private all filtered out


def test_github_repo_search_handles_rate_limit():
    def respond(request):
        return httpx.Response(429, json={"message": "rate limited"})
    results = research.github_repo_search(["sql"], "example", transport=httpx.MockTransport(respond))
    assert results == [{"error": "search_unavailable"}]


def test_read_resource_rejects_unknown_and_foreign_ids(store):
    # A resource id that never originated from the catalog or a gh: result is refused.
    out = research.read_resource(store, "grade-x", "arbitrary-id", transport=None)
    assert out.get("error") == "unknown_resource_id"
    # Catalog ids read without any network.
    cat = research.read_resource(store, "grade-x", CATALOG[0].resource_id, transport=None)
    assert cat["access"] == "catalog_only" and cat["url"].startswith("https://")


def test_read_github_readme_pins_commit_and_bounds_content():
    import base64
    readme = base64.b64encode(b"# Example\nA small public example.\n").decode()
    def respond(request):
        if request.url.path == "/repos/owner/repo":
            return httpx.Response(200, json={"private": False, "license": {"spdx_id": "MIT"}})
        if request.url.path == "/repos/owner/repo/readme":
            return httpx.Response(200, json={"encoding": "base64", "content": readme, "sha": "a" * 40})
        return httpx.Response(404)
    out = research._read_github_readme("owner/repo", transport=httpx.MockTransport(respond))
    assert out["access"] == "read" and out["version"] == "a" * 40 and out["content_hash"]
    assert "small public example" in out["summary"]


def test_sanitize_terms_keeps_meaningful_tokens_from_long_labels():
    # The old terms_for_targets pooled labels and truncated to five tokens, dropping concepts. The
    # corrected sanitiser drops stopwords so meaningful domain nouns survive from a long label.
    label = "Basic knowledge of operational best practices and regulatory requirements".split()
    terms = research.sanitize_terms(label)
    assert "basic" not in terms and "knowledge" not in terms and "of" not in terms and "and" not in terms
    assert "operational" in terms or "regulatory" in terms or "practices" in terms


def test_sanitize_terms_validates_multiword_phrases_token_by_token():
    terms = research.sanitize_terms(["trade reconciliation", "securities settlement", "drop/this",
                                     "user@host", "custody operations"])
    assert "trade reconciliation" in terms and "securities settlement" in terms
    assert "custody operations" in terms
    assert not any("/" in t or "@" in t for t in terms)


def test_validate_draft_rejects_foreign_target_ids():
    from proofcv.schemas import PlanActivityWire, PlanDraftWire
    from proofcv.workflow.research import SkillTarget, validate_draft
    targets = (SkillTarget("req-real", "SQL querying", "required", "none_found"),)
    foreign = PlanActivityWire(target_ids=("req-foreign",), type="new_practice_project",
                               title="Build a synthetic SQL reporting exercise",
                               why_relevant="Builds SQL evidence from a focused query exercise.",
                               difficulty="beginner",
                               tasks=("Create two synthetic tables with overlapping ids.",
                                      "Write JOIN and GROUP BY queries returning totals.",
                                      "Add a test asserting the expected rows."),
                               artifact="A .sql file and expected-output fixture.",
                               acceptance_checks=("Query returns expected rows.", "Test passes."),
                               limitation="SQL basics only; not professional experience.")
    assert validate_draft(PlanDraftWire(activities=(foreign,)), targets) == []
