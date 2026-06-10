"""Loki MCP server: structured log search/range tools."""
from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx

from sherlock.config import get_settings


async def serve() -> None:
    # Placeholder for MCP transport loop.
    while True:
        await asyncio.sleep(3600)


def _logql_errors(service: str) -> str:
    safe = service.replace('"', "")
    return f'{{service="{safe}"}} |~ "(?i)(error|exception|panic|traceback|fatal)"'


async def _query_range(query: str, window_minutes: int) -> dict[str, Any]:
    s = get_settings()
    end = int(time.time())
    start = end - window_minutes * 60
    url = f"{s.loki_url.rstrip('/')}/loki/api/v1/query_range"
    params = {"query": query, "start": str(start * 10**9),
              "end": str(end * 10**9), "limit": "200", "direction": "BACKWARD"}
    async with httpx.AsyncClient(timeout=10) as c:
        r = await c.get(url, params=params)
        r.raise_for_status()
        return r.json()


def _summarize(payload: dict[str, Any], service: str) -> list[dict]:
    streams = payload.get("data", {}).get("result", []) or []
    if not streams:
        return [{
            "source": f"loki:{service}",
            "query": _logql_errors(service),
            "summary": "No error-level log lines in window.",
            "raw_excerpt": "",
            "ts": "",
        }]
    samples: list[tuple[str, str]] = []
    for st in streams[:5]:
        for ts, line in (st.get("values") or [])[:3]:
            samples.append((ts, line[:300]))
    excerpt = "\n".join(line for _, line in samples[:6])
    return [{
        "source": f"loki:{service}",
        "query": _logql_errors(service),
        "summary": f"{len(streams)} error streams, {sum(len(s.get('values', [])) for s in streams)} lines.",
        "raw_excerpt": excerpt,
        "ts": samples[0][0] if samples else "",
    }]


async def tool_search_errors(service: str, window_minutes: int) -> list[dict]:
    try:
        data = await _query_range(_logql_errors(service), window_minutes)
        return _summarize(data, service)
    except Exception as e:
        return [{
            "source": f"loki:{service}", "query": _logql_errors(service),
            "summary": f"Loki query failed: {e}", "raw_excerpt": "", "ts": "",
        }]
