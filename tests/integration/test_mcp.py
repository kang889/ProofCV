import asyncio

from proofcv.evidence.mcp_client import call, connect


def test_real_stdio_discovery_and_call(store, sample):
    _, run, _ = sample

    async def smoke():
        async with connect(store, run.run_id) as (session, schemas):
            assert len(schemas) == 6
            result = await call(session, "search_evidence", {"query": "Python", "top_k": 2})
            assert "Python" in result[0]["text"]
            assert (await call(session, "read_span", {"span_id": result[0]["span_id"]}))[0] == result[0]
            assert (await call(session, "search_evidence", {"query": "Python", "top_k": 99}))[0]["error"]

    asyncio.run(smoke())
