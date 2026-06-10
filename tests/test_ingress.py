import base64
import hashlib
import hmac

from sherlock.ingress.alertmanager import parse_alertmanager
from sherlock.ingress.pagerduty import parse_pagerduty, verify_pagerduty


def test_alertmanager_extracts_service():
    payload = {
        "status": "firing",
        "commonLabels": {"service": "checkout-api", "severity": "critical"},
        "commonAnnotations": {"summary": "High 5xx"},
        "alerts": [{"labels": {}, "annotations": {}, "startsAt": "2024-01-01T00:00:00Z"}],
    }
    out = parse_alertmanager(payload)
    assert out["service"] == "checkout-api"
    assert out["severity"] == "critical"
    assert "5xx" in out["summary"]


def test_pagerduty_parse_minimal():
    out = parse_pagerduty({"event": {"event_type": "incident.triggered",
                                     "data": {"service": {"summary": "payments-api"},
                                              "severity": "error", "title": "down"}}})
    assert out["service"] == "payments-api"
    assert out["summary"] == "down"


def test_pagerduty_verify_hmac():
    secret = "shh"
    body = b'{"hello":"world"}'
    mac = base64.b64encode(hmac.new(secret.encode(), body, hashlib.sha256).digest()).decode()
    assert verify_pagerduty(body, f"v1={mac}", secret)
    assert not verify_pagerduty(body, "v1=wrong", secret)
    assert not verify_pagerduty(body, "", secret)
