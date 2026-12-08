"""
Tests for the MCP server (mcp_server/server.py), with the MemoMind API replaced by httpx.MockTransport.

Run with: python scripts/test_mcp_server.py   (needs: pip install -r mcp_server/requirements.txt)
"""
import asyncio
import json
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
    assert names == {"search_transcripts", "get_transcript", "list_tags", "organize_transcript", "transcript_history"}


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


def test_404_says_whether_the_url_or_the_id_is_wrong():
    status["code"] = 404
    try:
        for name, args, expected in [("list_tags", {}, "MEMOMIND_API_URL"), ("get_transcript", {"id": 9}, "introuvable")]:
            try:
                call(name, args)
            except Exception as e:
                assert expected in str(e), e
            else:
                raise AssertionError("no error raised")
    finally:
        status["code"] = 200


def test_organize_sends_only_given_fields():
    seen.clear()
    call("organize_transcript", {"id": 7, "tags": [], "archived": False})
    assert seen[0].method == "PATCH" and seen[0].url.path == "/v1/transcripts/7"
    assert json.loads(seen[0].content) == {"tags": [], "archived": False}


def test_only_organize_is_not_read_only():
    writers = [t.name for t in asyncio.run(server.mcp.list_tools()) if not t.annotations.read_only_hint]
    assert writers == ["organize_transcript"]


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
