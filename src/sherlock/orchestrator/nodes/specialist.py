"""Specialist sub-agents. Each returns Evidence and never calls another agent."""
from __future__ import annotations

import uuid
from typing import Awaitable, Callable

from sherlock.orchestrator.state import Evidence, IncidentState


def _eid(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:8]}"


def make_specialist(
    signal: str,
    fetch: Callable[[IncidentState], Awaitable[list[dict]]],
):
    """Build a specialist node from a `fetch(state) -> list[summary_dict]` coroutine.

    Each summary dict has keys: source, query, summary, raw_excerpt, ts.
    """
    async def _node(state: IncidentState) -> IncidentState:
        try:
            findings = await fetch(state)
        except Exception as e:
            findings = [{
                "source": signal, "query": "",
                "summary": f"{signal} agent failed: {e}",
                "raw_excerpt": "", "ts": "",
            }]
        ev = [
            Evidence(
                signal=signal,  # type: ignore[arg-type]
                source=f["source"], query=f.get("query", ""),
                summary=f["summary"], raw_excerpt=f.get("raw_excerpt", ""),
                ts=f.get("ts", ""), evidence_id=_eid(signal[:3]),
            )
            for f in findings
        ]
        return {"evidence": ev}
    _node.__name__ = f"{signal}_agent"
    return _node
