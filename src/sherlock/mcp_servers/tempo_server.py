"""Tempo MCP server: TraceQL slow-span tool."""
from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx

from sherlock.config import get_settings


async def serve() -> None:
    while True:
        await asyncio.sleep(3600)


def _traceql(service: str) -> str:
    s = service.replace('"', "")
    return f'{{ resource.service.name = "{s}" && duration > 500ms }} | select(status)'


async def tool_slow_spans(service: str, window_minutes: int) -> list[dict]:
    s = get_settings()
    end = int(time.time())
    start = end - window_minutes * 60
    url = f"{s.tempo_url.rstrip('/')}/api/search"
    try:
        async with httpx.AsyncClient(timeout=10) as c:
            r = await c.get(url, params={
                "q": _traceql(service), "start": str(start), "end": str(end),
                "limit": "20",
            })
            r.raise_for_status()
            data: dict[str, Any] = r.json()
    except Exception as e:
        return [{"source": f"tempo:{service}", "query": _traceql(service),
                 "summary": f"tempo search failed: {e}", "raw_excerpt": "", "ts": ""}]
    traces = data.get("traces", []) or []
    if not traces:
        return [{"source": f"tempo:{service}", "query": _traceql(service),
                 "summary": "no slow spans in window", "raw_excerpt": "", "ts": ""}]
    top = sorted(traces, key=lambda t: t.get("durationMs", 0), reverse=True)[:5]
    excerpt = "\n".join(
        f"trace={t.get('traceID','?')[:16]} op={t.get('rootServiceName','?')}.{t.get('rootTraceName','?')} dur={t.get('durationMs',0)}ms"
        for t in top
    )
    return [{
        "source": f"tempo:{service}",
        "query": _traceql(service),
        "summary": f"{len(traces)} slow spans, top {len(top)} above 500ms.",
        "raw_excerpt": excerpt,
        "ts": "",
    }]
