import asyncio
import json
import sys
from contextlib import asynccontextmanager
from datetime import timedelta

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from proofcv.storage import Storage


@asynccontextmanager
async def connect(store: Storage, run_id: str):
    params = StdioServerParameters(
        command=sys.executable, args=["-m", "proofcv.evidence.mcp_server", str(store.path), run_id], env={},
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
