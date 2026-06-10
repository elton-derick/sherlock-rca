from __future__ import annotations

from sherlock.orchestrator.state import IncidentState
from sherlock.reports.renderer import render_postmortem


async def postmortem_node(state: IncidentState) -> IncidentState:
    return {"postmortem_md": render_postmortem(state)}
