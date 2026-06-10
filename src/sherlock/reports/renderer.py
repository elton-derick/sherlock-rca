from __future__ import annotations

import pathlib
from datetime import datetime, timezone

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from sherlock.orchestrator.state import IncidentState


_TEMPLATE_DIR = pathlib.Path(__file__).parent
_env = Environment(
    loader=FileSystemLoader(str(_TEMPLATE_DIR)),
    undefined=StrictUndefined, autoescape=False, trim_blocks=True, lstrip_blocks=True,
)


def render_postmortem(state: IncidentState) -> str:
    tpl = _env.get_template("postmortem_template.md")
    triage = state.get("triage")
    return tpl.render(
        incident_id=state.get("incident_id", "INC-?"),
        triage=triage.model_dump() if triage else {
            "service": "unknown", "severity": "sev?", "window_minutes": 0, "hypothesis": ""},
        evidence=state.get("evidence", []),
        similar_incidents=state.get("similar_incidents", []),
        root_causes=state.get("root_causes", []),
        timeline=state.get("timeline", []),
        generated_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
    )
