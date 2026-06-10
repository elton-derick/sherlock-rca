"""Correlator: synthesize evidence + similar incidents into RCA hypotheses.

Cite-or-drop policy: any hypothesis MUST list at least one evidence_id from the
gathered evidence; unsupported hypotheses are dropped.
"""
from __future__ import annotations

import json
import re
from datetime import datetime, timezone

from langchain_core.messages import HumanMessage, SystemMessage

from sherlock.llm import chat_model
from sherlock.orchestrator.state import IncidentState, RootCauseHypothesis


SYSTEM = """You are an SRE correlating multi-signal evidence into ranked root
cause hypotheses.

Rules:
- Every hypothesis MUST cite at least one evidence_id from the provided list.
- Never invent evidence_ids. Drop hypotheses you cannot support.
- Prefer simple, falsifiable causes (deploy, config change, dependency saturation,
  schema migration, leak) over vague ones.
- Output JSON: {"hypotheses":[{"summary":..., "confidence":0..1,
  "supporting_evidence_ids":[...], "suggested_action":"..."}],
  "timeline":[{"ts":..., "event":..., "evidence_id":...}, ...]}
- Confidence must be calibrated: 0.9 = clear smoking gun, 0.5 = plausible, <0.3 = weak.
"""


def _bundle(state: IncidentState) -> str:
    ev = [
        {"id": e.evidence_id, "signal": e.signal, "source": e.source,
         "summary": e.summary, "ts": e.ts}
        for e in state.get("evidence", [])
    ]
    sim = [
        {"id": s.id, "similarity": s.similarity, "shared": s.shared_services,
         "cause": s.cause}
        for s in state.get("similar_incidents", [])
    ]
    return json.dumps({
        "alert": state.get("alert", {}),
        "triage": state["triage"].model_dump() if state.get("triage") else {},
        "evidence": ev,
        "similar_incidents": sim,
    })[:14000]


async def correlator_node(state: IncidentState) -> IncidentState:
    llm = chat_model(strong=True)
    valid_ids = {e.evidence_id for e in state.get("evidence", [])}

    try:
        msg = await llm.ainvoke([
            SystemMessage(content=SYSTEM),
            HumanMessage(content=_bundle(state)),
        ])
        m = re.search(r"\{.*\}", msg.content, re.S)
        data = json.loads(m.group(0)) if m else {}
    except Exception:
        data = {}

    hyps: list[RootCauseHypothesis] = []
    for h in data.get("hypotheses", []) or []:
        ids = [i for i in h.get("supporting_evidence_ids", []) if i in valid_ids]
        if not ids:
            continue
        hyps.append(RootCauseHypothesis(
            summary=str(h.get("summary", ""))[:400],
            confidence=float(h.get("confidence", 0.5)),
            supporting_evidence_ids=ids,
            suggested_action=str(h.get("suggested_action", ""))[:400],
        ))
    hyps.sort(key=lambda h: h.confidence, reverse=True)

    timeline = [
        t for t in data.get("timeline", []) or []
        if t.get("evidence_id") in valid_ids or not t.get("evidence_id")
    ]

    return {
        "root_causes": hyps[:5],
        "timeline": timeline,
        "finished_at": datetime.now(timezone.utc),
    }
