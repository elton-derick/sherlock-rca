"""Scoring: root-cause top-K hit, timeline F1, MTTR-to-suggestion."""
from __future__ import annotations

import argparse
import asyncio
import json
import time
from statistics import mean

from sherlock.evals.incident_dataset import IncidentCase, load_dataset
from sherlock.orchestrator.graph import graph


def _hit(hypotheses: list[dict], keywords: list[str], k: int) -> bool:
    if not keywords:
        return False
    for h in hypotheses[:k]:
        text = (h.get("summary", "") + " " + h.get("suggested_action", "")).lower()
        if any(kw in text for kw in keywords):
            return True
    return False


def _timeline_f1(timeline: list[dict], keywords: list[str]) -> float:
    if not keywords:
        return 0.0
    text = " ".join((t.get("event", "") or "").lower() for t in timeline)
    tp = sum(1 for kw in keywords if kw in text)
    fn = len(keywords) - tp
    fp = max(len(timeline) - tp, 0)
    if tp == 0:
        return 0.0
    p = tp / (tp + fp)
    r = tp / (tp + fn)
    return 2 * p * r / (p + r)


async def score_one(case: IncidentCase) -> dict:
    t0 = time.perf_counter()
    final = await graph.ainvoke({"incident_id": case.id, "alert": case.alert})
    elapsed = time.perf_counter() - t0
    hyps = [h.__dict__ for h in final.get("root_causes", [])]
    return {
        "id": case.id,
        "top1": _hit(hyps, case.gold_root_cause_keywords, 1),
        "top3": _hit(hyps, case.gold_root_cause_keywords, 3),
        "timeline_f1": _timeline_f1(final.get("timeline", []), case.gold_timeline_keywords),
        "latency_s": elapsed,
        "evidence": len(final.get("evidence", [])),
    }


async def _run(path: str) -> dict:
    cases = load_dataset(path)
    results = [await score_one(c) for c in cases]
    return {
        "n": len(results),
        "top1_hit_rate": mean(1.0 if r["top1"] else 0.0 for r in results) if results else 0.0,
        "top3_hit_rate": mean(1.0 if r["top3"] else 0.0 for r in results) if results else 0.0,
        "timeline_f1":   mean(r["timeline_f1"] for r in results) if results else 0.0,
        "p50_latency_s": sorted(r["latency_s"] for r in results)[len(results)//2] if results else 0,
        "details": results,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ns = ap.parse_args()
    print(json.dumps(asyncio.run(_run(ns.dataset)), indent=2, default=str))


if __name__ == "__main__":
    main()
