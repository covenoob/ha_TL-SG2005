#!/usr/bin/env python3
"""Minimal helper to query a ProxyPin MCP server during API discovery.

Set PROXYPIN_URL and PROXYPIN_TOKEN in your environment (do NOT commit tokens).
"""

from __future__ import annotations

import json
import os
import sys
import urllib.request


def call_mcp(method: str, params: dict | None = None, req_id: int = 1) -> dict:
    url = os.environ["PROXYPIN_URL"]
    token = os.environ["PROXYPIN_TOKEN"]
    payload = {"jsonrpc": "2.0", "id": req_id, "method": method, "params": params or {}}
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        return json.loads(resp.read().decode("utf-8"))


def call_tool(name: str, arguments: dict | None = None) -> str:
    res = call_mcp("tools/call", {"name": name, "arguments": arguments or {}})
    content = res.get("result", {}).get("content", [])
    return content[0]["text"] if content else json.dumps(res, ensure_ascii=False)


if __name__ == "__main__":
    tool = sys.argv[1] if len(sys.argv) > 1 else "get_proxy_status"
    args = json.loads(sys.argv[2]) if len(sys.argv) > 2 else {}
    print(call_tool(tool, args))
