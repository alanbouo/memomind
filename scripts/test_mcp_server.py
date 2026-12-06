"""
Tests for the MCP server (mcp_server/server.py), with the MemoMind API replaced by httpx.MockTransport.

Run with: python scripts/test_mcp_server.py   (needs: pip install -r mcp_server/requirements.txt)
"""
import asyncio
import os
import sys
from pathlib import Path

import httpx

sys.path.append(str(Path(__file__).resolve().parents[1] / "mcp_server"))
import server

seen = []
status = {"code": 200}


def handler(request: httpx.Request) -> httpx.Response:
    seen.append(request)
    if status["code"] != 200:
        return httpx.Response(status["code"], json={"detail": "x"})
    return httpx.Response(200, json=[] if request.url.path == "/v1/tags" else {"path": request.url.path})


server._client = httpx.Client(
    base_url="http://api.test", headers={"Authorization": "Bearer mm_key"}, transport=httpx.MockTransport(handler)
)


def call(name, args):
    return asyncio.run(server.mcp.call_tool(name, args))


def test_tools_are_exposed():
    names = {t.name for t in asyncio.run(server.mcp.list_tools())}
    assert names == {"search_transcripts", "get_transcript", "list_tags"}


def test_search_sends_only_given_params_with_the_key():
    seen.clear()
    call("search_transcripts", {"query": "budget", "tag": "travail", "limit": 5})
    req = seen[0]
    assert req.url.path == "/v1/transcripts" and req.headers["Authorization"] == "Bearer mm_key"
    assert dict(req.url.params) == {"q": "budget", "tag": "travail", "limit": "5", "offset": "0"}


def test_get_transcript():
    seen.clear()
    call("get_transcript", {"id": 7, "timestamps": True, "max_chars": 500})
    assert seen[0].url.path == "/v1/transcripts/7"
    assert dict(seen[0].url.params) == {"timestamps": "true", "max_chars": "500"}


def test_api_errors_become_readable_tool_errors():
    status["code"] = 401
    try:
        try:
            call("list_tags", {})
        except Exception as e:
            assert "refusée" in str(e), e
        else:
            raise AssertionError("no error raised")
    finally:
        status["code"] = 200


if __name__ == "__main__":
    failed = 0
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            try:
                fn()
                print(f"ok   {name}")
            except Exception as e:
                failed += 1
                print(f"FAIL {name}: {type(e).__name__}: {e}")
    sys.exit(1 if failed else 0)
