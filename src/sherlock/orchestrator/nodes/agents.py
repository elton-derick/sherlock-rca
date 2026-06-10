"""Concrete specialist fetchers that drive the MCP clients."""
from __future__ import annotations

from sherlock.mcp_clients import code_client, logs_client, metrics_client, traces_client
from sherlock.orchestrator.nodes.specialist import make_specialist
from sherlock.orchestrator.state import IncidentState


async def _logs_fetch(state: IncidentState):
    t = state["triage"]
    return await logs_client.search_errors(
        service=t.service, window_minutes=t.window_minutes,
    )


async def _metrics_fetch(state: IncidentState):
    t = state["triage"]
    return await metrics_client.anomalies(
        service=t.service, window_minutes=t.window_minutes,
    )


async def _traces_fetch(state: IncidentState):
    t = state["triage"]
    return await traces_client.slow_spans(
        service=t.service, window_minutes=t.window_minutes,
    )


async def _code_fetch(state: IncidentState):
    t = state["triage"]
    return await code_client.recent_changes(
        service=t.service, window_minutes=max(t.window_minutes, 240),
    )


logs_agent = make_specialist("logs", _logs_fetch)
metrics_agent = make_specialist("metrics", _metrics_fetch)
traces_agent = make_specialist("traces", _traces_fetch)
code_agent = make_specialist("code", _code_fetch)
