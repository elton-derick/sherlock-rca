"""Prometheus MCP server: golden-signal anomaly tools."""
from __future__ import annotations

import asyncio
import statistics
import time
from typing import Any

import httpx

from sherlock.config import get_settings


async def serve() -> None:
    while True:
        await asyncio.sleep(3600)


def _golden_queries(service: str) -> dict[str, str]:
    s = service.replace('"', "")
    return {
        "error_rate":
            f'sum(rate(http_requests_total{{service="{s}",status=~"5.."}}[5m])) '
            f'/ clamp_min(sum(rate(http_requests_total{{service="{s}"}}[5m])), 1e-9)',
        "p95_latency_ms":
            f'1000 * histogram_quantile(0.95, sum by (le) '
            f'(rate(http_request_duration_seconds_bucket{{service="{s}"}}[5m])))',
        "saturation_cpu":
            f'avg(rate(container_cpu_usage_seconds_total{{container="{s}"}}[5m]))',
    }


async def _query_range(query: str, window_minutes: int, step: int = 30) -> list[float]:
    s = get_settings()
    end = int(time.time())
    start = end - window_minutes * 60
    url = f"{s.prometheus_url.rstrip('/')}/api/v1/query_range"
    async with httpx.AsyncClient(timeout=10) as c:
        r = await c.get(url, params={
            "query": query, "start": str(start), "end": str(end), "step": str(step),
        })
        r.raise_for_status()
        data = r.json().get("data", {}).get("result", [])
    if not data:
        return []
    values: list[float] = []
    for series in data:
        for _, v in series.get("values", []):
            try:
                values.append(float(v))
            except ValueError:
                pass
    return values


def _summary(name: str, query: str, vals: list[float], service: str) -> dict[str, Any]:
    if not vals:
        return {"source": f"prom:{service}/{name}", "query": query,
                "summary": f"{name}: no data", "raw_excerpt": "", "ts": ""}
    mid = len(vals) // 2
    baseline = vals[:mid] or vals
    recent = vals[mid:] or vals
    b_med = statistics.median(baseline)
    r_med = statistics.median(recent)
    delta = (r_med - b_med) / (b_med if b_med else 1.0)
    flag = "ANOMALY" if abs(delta) >= 0.5 else "ok"
    return {
        "source": f"prom:{service}/{name}",
        "query": query,
        "summary": f"{name}: baseline={b_med:.4g} recent={r_med:.4g} "
                   f"Δ={delta:+.1%} ({flag})",
        "raw_excerpt": "",
        "ts": "",
    }


async def tool_anomalies(service: str, window_minutes: int) -> list[dict]:
    queries = _golden_queries(service)
    out: list[dict] = []
    for name, q in queries.items():
        try:
            vals = await _query_range(q, window_minutes)
            out.append(_summary(name, q, vals, service))
        except Exception as e:
            out.append({"source": f"prom:{service}/{name}", "query": q,
                        "summary": f"prometheus error: {e}",
                        "raw_excerpt": "", "ts": ""})
    return out
