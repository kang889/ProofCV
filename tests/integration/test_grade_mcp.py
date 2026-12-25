"""R9.1/R9.2 real local MCP (grade mode): the server exposes only resume-scoped read-only tools,
paginates the full resume packet (>32 spans) with a completeness check, and rejects foreign IDs."""
import asyncio

from proofcv.evidence import mcp_client
from proofcv.ingest.profile import add_document
from proofcv.schemas import Run, SourceType, digest
from proofcv.storage import Storage


def _grade_run(tmp_path):
    store = Storage(tmp_path / "mcp.sqlite3")
    store.initialize()
    resume = "\n".join(f"Line {i}: Python and SQL work item number {i}." for i in range(40))
    src, _ = add_document(store, "resume.txt", resume.encode(), SourceType.RESUME)
    other, _ = add_document(store, "note.txt", b"Private note about Kubernetes.", SourceType.DOCUMENT)
    run = Run(profile_version="v", job_version=digest("j"), model="synthetic-demo/v1", mode="grade")
    store.save_run(run, job="j", sources=(src.source_id,))  # authorise ONLY the resume
    return store, run, src, other


def test_grade_server_exposes_only_resume_tools_and_pages_all_spans(tmp_path):
    store, run, src, other = _grade_run(tmp_path)

    async def check():
        async with mcp_client.connect(store, run.run_id, grade=True) as (session, schemas):
            names = {s["function"]["name"] for s in schemas}
            assert names == {"get_resume_evidence", "read_resume_spans"}   # no repo/search/arbitrary tools
            packet = await mcp_client.resume_packet(session)               # pages past the 16-per-page cap
            assert len(packet) == 40 and all(item["span_id"] for item in packet)
            # read_resume_spans returns an error row for an unauthorised/foreign span id.
            foreign = await mcp_client.call(session, "read_resume_spans", {"span_ids": ["deadbeef" * 3]})
            assert foreign[0].get("error") == "span_unavailable"
    asyncio.run(check())
