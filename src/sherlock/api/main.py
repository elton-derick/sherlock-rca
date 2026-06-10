"""FastAPI surface: /investigate (sync), /ingress/* (webhooks), /healthz."""
from __future__ import annotations

import hashlib
import hmac
import uuid
from typing import Any

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel

from sherlock.config import get_settings
from sherlock.ingress.alertmanager import parse_alertmanager
from sherlock.ingress.pagerduty import parse_pagerduty, verify_pagerduty
from sherlock.orchestrator.graph import graph

app = FastAPI(title="Sherlock", version="0.1.0")


class InvestigateRequest(BaseModel):
    alert: dict[str, Any]
    incident_id: str | None = None


class InvestigateResponse(BaseModel):
    incident_id: str
    postmortem_md: str
    root_causes: list[dict[str, Any]]
    evidence_count: int
    similar_incidents: list[dict[str, Any]]


@app.get("/healthz")
async def healthz() -> dict[str, str]:
    return {"status": "ok"}


async def _run(alert: dict[str, Any], incident_id: str | None) -> InvestigateResponse:
    inc_id = incident_id or f"INC-{uuid.uuid4().hex[:8].upper()}"
    final = await graph.ainvoke({"incident_id": inc_id, "alert": alert})
    return InvestigateResponse(
        incident_id=inc_id,
        postmortem_md=final.get("postmortem_md", ""),
        root_causes=[h.__dict__ for h in final.get("root_causes", [])],
        evidence_count=len(final.get("evidence", [])),
        similar_incidents=[s.__dict__ for s in final.get("similar_incidents", [])],
    )


@app.post("/investigate", response_model=InvestigateResponse)
async def investigate(req: InvestigateRequest) -> InvestigateResponse:
    return await _run(req.alert, req.incident_id)


@app.post("/ingress/alertmanager", response_model=InvestigateResponse)
async def alertmanager_webhook(request: Request) -> InvestigateResponse:
    s = get_settings()
    token = request.headers.get("authorization", "").removeprefix("Bearer ").strip()
    if s.alertmanager_webhook_token and not hmac.compare_digest(
        token, s.alertmanager_webhook_token,
    ):
        raise HTTPException(401, "bad token")
    payload = await request.json()
    alert = parse_alertmanager(payload)
    return await _run(alert, None)


@app.post("/ingress/pagerduty", response_model=InvestigateResponse)
async def pagerduty_webhook(request: Request) -> InvestigateResponse:
    raw = await request.body()
    sig = request.headers.get("x-pagerduty-signature", "")
    s = get_settings()
    if s.pagerduty_webhook_secret and not verify_pagerduty(
        raw, sig, s.pagerduty_webhook_secret,
    ):
        raise HTTPException(401, "bad signature")
    alert = parse_pagerduty(await request.json())
    return await _run(alert, None)


def run() -> None:
    import uvicorn
    uvicorn.run("sherlock.api.main:app", host="0.0.0.0", port=8090, reload=False)


# kept for `from sherlock.api.main import _hash_body` tests later
def _hash_body(body: bytes) -> str:
    return hashlib.sha256(body).hexdigest()
