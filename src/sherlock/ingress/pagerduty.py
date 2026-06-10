"""PagerDuty v3 webhook payload normalizer + HMAC verifier."""
from __future__ import annotations

import base64
import hashlib
import hmac
from typing import Any


def verify_pagerduty(body: bytes, header: str, secret: str) -> bool:
    if not header or not secret:
        return False
    # PagerDuty sends "v1=<b64hmac>,v1=<b64hmac>"
    candidates = [p.split("=", 1)[1] for p in header.split(",") if p.startswith("v1=")]
    mac = hmac.new(secret.encode(), body, hashlib.sha256).digest()
    expected = base64.b64encode(mac).decode()
    return any(hmac.compare_digest(c, expected) for c in candidates)


def parse_pagerduty(payload: dict[str, Any]) -> dict[str, Any]:
    event = (payload.get("event") or {})
    data = (event.get("data") or {})
    return {
        "source": "pagerduty",
        "event_type": event.get("event_type"),
        "service": (data.get("service") or {}).get("summary") or data.get("service"),
        "severity": data.get("severity"),
        "summary": data.get("title") or data.get("summary"),
        "incident_key": data.get("incident_key"),
        "labels": {
            "service": (data.get("service") or {}).get("summary"),
            "severity": data.get("severity"),
        },
    }
