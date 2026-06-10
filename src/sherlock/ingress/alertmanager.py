"""Alertmanager v4 webhook payload normalizer."""
from __future__ import annotations

from typing import Any


def parse_alertmanager(payload: dict[str, Any]) -> dict[str, Any]:
    alerts = payload.get("alerts") or []
    if not alerts:
        return payload
    first = alerts[0]
    labels = {**payload.get("commonLabels", {}), **first.get("labels", {})}
    ann = {**payload.get("commonAnnotations", {}), **first.get("annotations", {})}
    return {
        "source": "alertmanager",
        "status": payload.get("status"),
        "service": labels.get("service") or labels.get("job") or labels.get("app"),
        "severity": labels.get("severity"),
        "summary": ann.get("summary") or ann.get("description") or payload.get("groupKey", ""),
        "labels": labels,
        "annotations": ann,
        "startsAt": first.get("startsAt"),
    }
