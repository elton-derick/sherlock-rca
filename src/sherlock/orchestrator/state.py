from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Annotated, Any, Literal, TypedDict

from pydantic import BaseModel


Signal = Literal["logs", "metrics", "traces", "code", "memory"]


@dataclass
class Evidence:
    signal: Signal
    source: str           # e.g. "loki:checkout-api", "prom:errors_total"
    query: str            # the LogQL/PromQL/TraceQL/path
    summary: str          # 1-3 sentence model-side summary
    raw_excerpt: str = "" # bounded snippet (<=2KB) of supporting data
    ts: str = ""          # ISO timestamp of strongest evidence
    evidence_id: str = ""

    def cite(self) -> str:
        return f"[{self.evidence_id} {self.signal}:{self.source}]"


@dataclass
class SimilarIncident:
    id: str
    similarity: float
    shared_services: list[str]
    cause: str
    postmortem_url: str = ""


@dataclass
class RootCauseHypothesis:
    summary: str
    confidence: float                      # 0..1
    supporting_evidence_ids: list[str]     # MUST be non-empty
    suggested_action: str = ""


class TriageInfo(BaseModel):
    service: str
    severity: Literal["sev1", "sev2", "sev3", "info"] = "sev2"
    window_minutes: int = 30
    hypothesis: str = ""
    needed_signals: list[Signal] = []


def _merge(a: list, b: list) -> list:        # LangGraph reducer
    return [*a, *b]


class IncidentState(TypedDict, total=False):
    incident_id: str
    alert: dict[str, Any]
    triage: TriageInfo

    evidence: Annotated[list[Evidence], _merge]
    similar_incidents: list[SimilarIncident]

    root_causes: list[RootCauseHypothesis]
    timeline: list[dict[str, Any]]

    postmortem_md: str
    started_at: datetime
    finished_at: datetime
