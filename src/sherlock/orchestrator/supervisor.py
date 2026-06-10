"""Supervisor: decides which specialists to fan out to using the Send API."""
from __future__ import annotations

from langgraph.constants import Send

from sherlock.orchestrator.state import IncidentState


_DEFAULT = ["logs_agent", "metrics_agent", "memory_node"]
_ALLOWED = {"logs", "metrics", "traces", "code", "memory"}
_SIGNAL_TO_NODE = {
    "logs": "logs_agent",
    "metrics": "metrics_agent",
    "traces": "traces_agent",
    "code": "code_agent",
    "memory": "memory_node",
}


def supervisor_route(state: IncidentState) -> list[Send]:
    triage = state.get("triage")
    if not triage:
        targets = _DEFAULT
    else:
        wanted = [s for s in (triage.needed_signals or []) if s in _ALLOWED]
        targets = [_SIGNAL_TO_NODE[s] for s in (wanted or ["logs", "metrics", "memory"])]
    # de-dupe, preserve order
    seen, ordered = set(), []
    for t in targets:
        if t not in seen:
            seen.add(t); ordered.append(t)
    return [Send(t, state) for t in ordered]
