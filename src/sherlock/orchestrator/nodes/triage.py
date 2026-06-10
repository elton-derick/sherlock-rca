"""Triage: turn a raw alert payload into a small structured envelope."""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone

from langchain_core.messages import SystemMessage, HumanMessage

from sherlock.llm import chat_model
from sherlock.orchestrator.state import IncidentState, TriageInfo


_SERVICE_HINTS = ("service", "app", "deployment", "job", "container", "namespace")

SYSTEM = """You are an on-call triage assistant. Given an alert, extract:
- service: the most likely affected service (string)
- severity: one of sev1|sev2|sev3|info
- window_minutes: how far back to look (default 30)
- hypothesis: one short sentence guess of what is going wrong
- needed_signals: subset of [logs, metrics, traces, code, memory] worth gathering

Return ONLY a JSON object matching that schema. No commentary."""


def _heuristic(alert: dict) -> TriageInfo:
    labels = {**alert.get("labels", {}), **alert.get("commonLabels", {})}
    service = ""
    for h in _SERVICE_HINTS:
        if labels.get(h):
            service = str(labels[h]); break
    if not service:
        service = alert.get("service") or alert.get("source") or "unknown"
    sev_raw = str(labels.get("severity") or alert.get("severity") or "sev2").lower()
    sev = "sev1" if "crit" in sev_raw or sev_raw == "sev1" else (
          "sev3" if "warn" in sev_raw or sev_raw == "sev3" else "sev2")
    return TriageInfo(
        service=service, severity=sev, window_minutes=30,
        hypothesis=alert.get("summary") or alert.get("annotations", {}).get("summary", ""),
        needed_signals=["logs", "metrics", "memory"],
    )


async def triage_node(state: IncidentState) -> IncidentState:
    alert = state["alert"]
    fallback = _heuristic(alert)
    try:
        llm = chat_model()
        msg = await llm.ainvoke([
            SystemMessage(content=SYSTEM),
            HumanMessage(content=json.dumps(alert)[:6000]),
        ])
        text = re.search(r"\{.*\}", msg.content, re.S)
        data = json.loads(text.group(0)) if text else {}
        triage = TriageInfo(**{**fallback.model_dump(), **data})
    except Exception:
        triage = fallback
    return {
        "triage": triage,
        "started_at": datetime.now(timezone.utc),
    }
