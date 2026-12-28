import asyncio
import json
import sys
from contextlib import asynccontextmanager
from datetime import timedelta

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from proofcv.storage import Storage


@asynccontextmanager
async def connect(store: Storage, run_id: str, *, grade: bool = False, improve: bool = False,
                  research: bool = False):
    extra = (["--grade"] if grade else ["--improve"] if improve else
             ["--research"] if research else [])
    params = StdioServerParameters(
        command=sys.executable,
        args=["-m", "proofcv.evidence.mcp_server", *extra, str(store.path), run_id], env={},
    )
    async with stdio_client(params) as (reader, writer):
        async with ClientSession(reader, writer, read_timeout_seconds=timedelta(seconds=10)) as session:
            await session.initialize()
            tools = await session.list_tools()
            schemas = [{
                "type": "function", "function": {"name": item.name, "description": item.description,
                                                 "parameters": item.inputSchema},
            } for item in tools.tools]
            yield session, schemas


async def call(session, name: str, args: dict) -> list[dict]:
    async with asyncio.timeout(10):
        result = await session.call_tool(name, args)
    if result.isError:
        return [{"error": "invalid_evidence_request"}]
    payload = result.structuredContent
    if payload is None:
        payload = [json.loads(item.text) for item in result.content if item.type == "text"]
    if isinstance(payload, dict):
        payload = payload.get("result", [payload])
    if not isinstance(payload, list) or len(payload) > 32 or not all(isinstance(x, dict) for x in payload):
        return [{"error": "invalid_evidence_response"}]
    return payload


async def call_page(session, name: str, args: dict) -> dict:
    # A single read-only tool whose response is one JSON object (e.g. get_resume_evidence).
    async with asyncio.timeout(10):
        result = await session.call_tool(name, args)
    if result.isError:
        return {"error": "invalid_evidence_request"}
    payload = result.structuredContent
    if payload is None:
        texts = [json.loads(item.text) for item in result.content if item.type == "text"]
        payload = texts[0] if len(texts) == 1 else None
    if not isinstance(payload, dict):
        return {"error": "invalid_evidence_response"}
    return payload


async def resume_packet(session) -> list[dict]:
    """R9: page through get_resume_evidence over real MCP and return the complete, in-order resume
    span list. Raises ValueError on a malformed, stale, out-of-scope or incomplete response rather
    than silently truncating."""
    spans: list[dict] = []
    offset = 0
    expected: int | None = None
    guard = 0
    while True:
        guard += 1
        if guard > 1000:
            raise ValueError("The resume evidence paging did not terminate.")
        page = await call_page(session, "get_resume_evidence", {"offset": offset})
        if "error" in page:
            raise ValueError(page["error"])
        total, got = page.get("total"), page.get("spans")
        next_offset = page.get("next_offset")
        if not isinstance(total, int) or not isinstance(got, list) or page.get("offset") != offset:
            raise ValueError("invalid_evidence_response")
        if expected is None:
            expected = total
        elif total != expected:
            raise ValueError("resume_changed_during_retrieval")
        if any(not isinstance(item, dict) or "span_id" not in item for item in got):
            raise ValueError("invalid_evidence_response")
        spans.extend(got)
        if not got:
            break
        if not isinstance(next_offset, int) or next_offset <= offset:
            raise ValueError("invalid_evidence_response")
        offset = next_offset
        if len(spans) >= expected:
            break
    if expected is None or len(spans) != expected:
        raise ValueError("incomplete_evidence_packet")
    ids = [item["span_id"] for item in spans]
    if len(set(ids)) != len(ids):
        raise ValueError("duplicate_evidence_span")
    return spans
