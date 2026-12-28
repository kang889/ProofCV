"""D3/D4 curated public learning-resource catalog.

Each entry is a reviewed canonical public URL with its publisher, kind and generic skill tags. The
catalog holds NO copied educational content — only links and our own short descriptions. "Searching"
the catalog is retrieval over these reviewed entries, not a general web search. Extend only by adding
reviewed references here, never by generating URL patterns.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class CatalogEntry:
    resource_id: str
    kind: str          # "project" | "simulation" | "documentation"
    publisher: str
    title: str
    url: str
    tags: tuple[str, ...]      # generic skill/domain nouns this resource develops
    access_note: str = ""      # license / terms caveat
    duration: str = ""         # provider-published duration where known, else ""


# Reviewed public sources (see docs/R11_SOURCES.md). roadmap.sh content is link-only (no mirroring);
# Forage simulations link to the provider (not employment); official docs are canonical references.
CATALOG: tuple[CatalogEntry, ...] = (
    CatalogEntry("cat-sql-python", "project", "roadmap.sh",
                 "Querying SQL with Python project",
                 "https://roadmap.sh/projects/querying-sql-python",
                 ("sql", "python", "database", "query"),
                 "Link only; roadmap.sh disallows redistribution of its content."),
    CatalogEntry("cat-sql-docs", "documentation", "SQLite",
                 "SQLite SQL language reference",
                 "https://www.sqlite.org/lang.html",
                 ("sql", "database", "query"),
                 "Public documentation."),
    CatalogEntry("cat-docker-docs", "documentation", "Docker",
                 "Docker get-started guide",
                 "https://docs.docker.com/get-started/",
                 ("docker", "container", "containerisation", "devops"),
                 "Public documentation."),
    CatalogEntry("cat-mcp-docs", "documentation", "Model Context Protocol",
                 "MCP server tools specification",
                 "https://modelcontextprotocol.io/specification/2025-11-25/server/tools",
                 ("mcp", "protocol", "tool", "agent"),
                 "Public specification."),
    CatalogEntry("cat-api-testing", "documentation", "Postman",
                 "Postman API testing learning center",
                 "https://learning.postman.com/docs/tests-and-scripts/write-scripts/test-scripts/",
                 ("api", "testing", "http", "rest"),
                 "Public documentation."),
    CatalogEntry("cat-pandas-merge", "documentation", "pandas",
                 "pandas.merge reference (joins, indicator, validate)",
                 "https://pandas.pydata.org/pandas-docs/stable/reference/api/pandas.merge.html",
                 ("data", "python", "reconciliation", "pandas", "analysis"),
                 "Public documentation."),
    CatalogEntry("cat-forage-ops", "simulation", "Forage",
                 "Goldman Sachs Operations job simulation",
                 "https://www.theforage.com/simulations/goldman-sachs/operations-9vyc",
                 ("operations", "finance", "reconciliation", "settlement", "professional"),
                 "Free simulation; not employment. Follow the provider's own instructions.",
                 duration="1-2 hours"),
    CatalogEntry("cat-dtcc-settlement", "documentation", "DTCC",
                 "DTCC securities settlement explanation (US market concepts)",
                 "https://www.dtcc.com/products-and-services/clearing-settlement-services/equities-settlement/securities-settlement",
                 ("settlement", "operations", "finance", "reconciliation"),
                 "US-market concepts; not Singapore or any specific jurisdiction's law."),
)


def match_catalog(term_set: frozenset[str], kind: str, limit: int = 5) -> list[CatalogEntry]:
    # Input: generic term set + a kind filter | Action: rank catalog entries by tag overlap |
    # Output: up to `limit` relevant reviewed entries (retrieval, not a general web search).
    scored = []
    for entry in CATALOG:
        if kind not in {"any", entry.kind}:
            continue
        overlap = len(term_set & set(entry.tags))
        if overlap:
            scored.append((overlap, entry))
    scored.sort(key=lambda item: (-item[0], item[1].resource_id))
    return [entry for _, entry in scored[:limit]]


def catalog_entry(resource_id: str) -> CatalogEntry | None:
    return next((e for e in CATALOG if e.resource_id == resource_id), None)
