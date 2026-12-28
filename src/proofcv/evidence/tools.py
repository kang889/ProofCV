from typing import Annotated

from pydantic import Field

from proofcv.evidence.index import SELECT, authorized_sources, read_span, search, valid
from proofcv.schemas import Kind, Source, SourceType, Span, digest
from proofcv.storage import Storage

Query = Annotated[str, Field(min_length=1, max_length=200)]
Identifier = Annotated[str, Field(pattern=r"^[0-9a-f]{24,32}$")]
Limit = Annotated[int, Field(ge=1, le=8)]
Line = Annotated[int, Field(ge=1, le=200_000)]
# R9: page size for the bulk resume evidence tool; kept small so a long resume needs several pages
# and the client's stable-pagination completeness check is genuinely exercised.
RESUME_PAGE = 16


def source_summary(source: Source) -> dict:
    return {"source_id": source.source_id, "type": source.source_type, "access": source.access_state,
            "incomplete": bool(source.notice), "version": source.version, "privacy": source.privacy}


def span_summary(source: Source, span: Span) -> dict:
    return {**source_summary(source), "span_id": span.span_id, "text": span.excerpt,
            "kind": span.evidence_kind, "sha256": span.sha256, "locator": span.locator,
            "file_id": digest(span.file_id)[:24] if span.file_id else "",
            "start": span.start, "end": span.end}


class EvidenceTools:
    def __init__(self, store: Storage, run_id: str):
        self.store = store
        self.run_id = run_id

    def list_sources(self, source_type: SourceType | None = None) -> list[dict]:
        """List sources selected for this run and their availability."""
        return [source_summary(source) for source in authorized_sources(self.store, self.run_id)
                if source_type is None or source.source_type == source_type][:32]

    def search_evidence(self, query: Query, source_types: tuple[SourceType, ...] = (),
                        top_k: Limit = 5) -> list[dict]:
        """Find bounded evidence snippets with IDs, source types and locators."""
        return [span_summary(source, span) for source, span in
                search(self.store, self.run_id, query, top_k, source_types)]

    def read_span(self, span_id: Identifier) -> dict:
        """Read one exact authorized snippet and its provenance."""
        result = read_span(self.store, self.run_id, span_id)
        return span_summary(*result) if result else {"error": "span_unavailable"}

    def inspect_repo_file(self, repo_id: Identifier, file_id: Identifier,
                          start_line: Line, end_line: Line) -> list[dict]:
        """Inspect a pinned file ID from a result, over at most 24 lines."""
        if end_line < start_line or end_line - start_line >= 24:
            return [{"error": "line_range_invalid"}]
        with self.store.connect(readonly=True) as db:
            rows = db.execute(SELECT + """ WHERE r.run_id=? AND s.id=?
                AND json_extract(s.record,'$.source_type')='repo'
                AND json_extract(e.record,'$.start') >= ?
                AND json_extract(e.record,'$.end') <= ? ORDER BY json_extract(e.record,'$.start'), e.rowid""",
                (self.run_id, repo_id, start_line, end_line)).fetchall()
        results = []
        for row in rows:
            item = valid(row)
            if item and item[1].file_id and digest(item[1].file_id)[:24] == file_id:
                results.append(span_summary(*item))
        return results[:4] or [{"error": "file_range_unavailable"}]

    def get_contribution_evidence(self, repo_id: Identifier, candidate_role: Query) -> list[dict]:
        """Look for an explicit candidate declaration about a selected repository or role."""
        repos = {source.source_id: source for source in authorized_sources(self.store, self.run_id)
                 if source.source_type == SourceType.REPO}
        if repo_id not in repos:
            return [{"error": "repo_unavailable"}]
        repo = repos[repo_id]
        with self.store.connect(readonly=True) as db:
            rows = db.execute(SELECT + """ WHERE r.run_id=? AND s.id=?
                AND json_extract(e.record,'$.evidence_kind')='ownership' LIMIT 4""",
                (self.run_id, repo_id)).fetchall()
        signed = [span_summary(*item) for row in rows if (item := valid(row))]
        results = search(self.store, self.run_id, f"{repo.title} {candidate_role}", 8, (SourceType.CONFIRMATION,))
        declarations = [span_summary(*item) for item in results
                        if repo.title.casefold() in item[1].excerpt.casefold()
                        and item[1].evidence_kind == Kind.OWNERSHIP]
        return (signed + declarations)[:4] or [{"error": "ownership_unknown"}]

    def get_measurement_evidence(self, query: Query, source_id: Identifier | None = None) -> list[dict]:
        """Find exact source snippets that may record scoped benchmark measurements."""
        results = search(self.store, self.run_id, query, 8)
        return [span_summary(source, span) for source, span in results
                if (source_id is None or source_id == source.source_id)
                and (span.evidence_kind == Kind.MEASUREMENT or any(
                    label in span.excerpt.casefold() for label in ("benchmark", "measurement", "workload")
                ))][:4]

    def get_resume_evidence(self, offset: Annotated[int, Field(ge=0, le=100_000)] = 0) -> dict:
        """Return one stable page of the selected resume's exact spans for grading (R9, read-only).

        The server, not the model, enforces run and resume-source authorization. Spans are returned
        in stable document order with exact locators; the response reports the total count so the
        client can page through a resume with more than the per-response item cap.
        """
        from proofcv.evidence.index import source_spans
        spans = source_spans(self.store, self.run_id, (SourceType.RESUME,))
        page = spans[offset:offset + RESUME_PAGE]
        return {"total": len(spans), "offset": offset, "next_offset": offset + len(page),
                "spans": [span_summary(source, span) for source, span in page]}

    def read_resume_spans(self, span_ids: Annotated[list[Identifier], Field(min_length=1, max_length=8)]) -> list[dict]:
        """Read up to eight exact resume spans by ID for a justified grading follow-up (R9, read-only)."""
        results = []
        for span_id in dict.fromkeys(span_ids):
            found = read_span(self.store, self.run_id, span_id)
            if found and found[0].source_type == SourceType.RESUME:
                results.append(span_summary(*found))
            else:
                results.append({"span_id": span_id, "error": "span_unavailable"})
        return results[:8]


# --- D3/D4 research tools (isolated: no candidate resume/source/repo access) ----------------------

TermId = Annotated[int, Field(ge=0, le=4)]
ResourceId = Annotated[str, Field(pattern=r"^[A-Za-z0-9._-]{1,120}$")]


class ResearchTools:
    """Scoped read-only public-resource research tools. The vetted term allowlist comes from the
    persisted ResearchPlan (sanitized generic nouns only). No candidate resume, source, repository
    content or grade access. The model selects term IDs and a kind; Python builds every query."""

    def __init__(self, store: Storage, run_id: str, *, transport=None):
        self.store = store
        self.run_id = run_id          # here run_id is the original grade id the plan is keyed to
        self.transport = transport    # injected httpx transport for tests; None => real network

    def _terms(self, term_ids: list[int]) -> list[str]:
        plan = self.store.research_for(self.run_id)
        allow = list(plan.terms) if plan else []
        picked = [allow[i] for i in dict.fromkeys(term_ids) if 0 <= i < len(allow)]
        return picked[:5]

    def search_project_repositories(self, term_ids: list[TermId],
                                    kind: Annotated[str, Field(pattern=r"^(example|project)$")]) -> list[dict]:
        """Search public GitHub repositories by vetted generic terms (read-only, no arbitrary query)."""
        from proofcv.workflow.research import github_repo_search
        terms = self._terms(term_ids)
        if not terms:
            return [{"error": "no_valid_terms"}]
        return github_repo_search(terms, kind, transport=self.transport)

    def search_learning_resources(self, term_ids: list[TermId],
                                  kind: Annotated[str, Field(pattern=r"^(project|simulation|documentation|any)$")]
                                  ) -> list[dict]:
        """Retrieve up to five reviewed catalog resources matching vetted generic terms."""
        from proofcv.workflow.research_catalog import match_catalog
        terms = self._terms(term_ids)
        if not terms:
            return [{"error": "no_valid_terms"}]
        entries = match_catalog(frozenset(terms), kind)
        return [{"resource_id": e.resource_id, "kind": e.kind, "publisher": e.publisher,
                 "title": e.title, "url": e.url, "duration": e.duration, "access_note": e.access_note}
                for e in entries] or [{"error": "no_match"}]

    def read_public_resource(self, resource_id: ResourceId) -> dict:
        """Read one public resource whose ID came from this research event (catalog or GitHub repo)."""
        from proofcv.workflow.research import read_resource
        return read_resource(self.store, self.run_id, resource_id, transport=self.transport)
