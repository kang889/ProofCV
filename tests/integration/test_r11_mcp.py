"""R11 P3 real local MCP (improve mode): the --improve server exposes only the scoped read-only
investigation tools, never the resume bulk-read grade tools, and enforces run/source isolation."""
import asyncio

from proofcv.evidence import mcp_client
from proofcv.ingest.profile import add_document
from proofcv.schemas import Run, SourceType, digest
from proofcv.storage import Storage

IMPROVE_TOOLS = {"list_sources", "search_evidence", "read_span", "inspect_repo_file",
                 "get_contribution_evidence", "get_measurement_evidence"}
GRADE_TOOLS = {"get_resume_evidence", "read_resume_spans"}


def _runs(tmp_path):
    store = Storage(tmp_path / "r11mcp.sqlite3")
    store.initialize()
    resume, _ = add_document(store, "resume.txt", b"Wrote Python for a synthetic project.", SourceType.RESUME)
    portfolio, _ = add_document(store, "port.txt", b"Built a SQL dashboard for synthetic data.", SourceType.PORTFOLIO)
    grade = Run(profile_version="v", job_version=digest("j"), model="synthetic-demo/v1", mode="grade")
    store.save_run(grade, job="j", sources=(resume.source_id,))            # grade: resume only
    evidence = Run(profile_version="v", job_version=digest("j"), model="synthetic-demo/v1", mode="improve")
    store.save_run(evidence, job="j", sources=(resume.source_id, portfolio.source_id))
    return store, grade, evidence, portfolio


def test_improve_server_exposes_only_scoped_investigation_tools(tmp_path):
    store, grade, evidence, portfolio = _runs(tmp_path)

    async def check():
        async with mcp_client.connect(store, evidence.run_id, improve=True) as (session, schemas):
            names = {s["function"]["name"] for s in schemas}
            assert names == IMPROVE_TOOLS                 # scoped investigation set
            assert not (names & GRADE_TOOLS)              # never the bulk resume-read tools
            hits = await mcp_client.call(session, "search_evidence", {"query": "SQL dashboard", "top_k": 5})
            found = [h for h in hits if "span_id" in h]
            assert found and any(h.get("type") == "portfolio" for h in found)   # sees the selected portfolio
    asyncio.run(check())


def test_improve_server_cannot_reach_unauthorised_sources(tmp_path):
    store, grade, evidence, portfolio = _runs(tmp_path)
    # The portfolio is NOT authorised for the grade run; an improve server bound to the grade run
    # must not surface it.

    async def check():
        async with mcp_client.connect(store, grade.run_id, improve=True) as (session, schemas):
            hits = await mcp_client.call(session, "search_evidence", {"query": "SQL dashboard", "top_k": 5})
            assert not any(h.get("type") == "portfolio" for h in hits if "span_id" in h)
    asyncio.run(check())
