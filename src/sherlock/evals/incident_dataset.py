"""Load incident eval fixtures from data/incidents/*.json."""
from __future__ import annotations

import json
import pathlib
from dataclasses import dataclass


@dataclass
class IncidentCase:
    id: str
    alert: dict
    gold_root_cause_keywords: list[str]   # any match counts as a hit
    gold_timeline_keywords: list[str]


def load_dataset(path: str | pathlib.Path) -> list[IncidentCase]:
    p = pathlib.Path(path)
    out: list[IncidentCase] = []
    for f in sorted(p.glob("*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        out.append(IncidentCase(
            id=d.get("id", f.stem),
            alert=d["alert"],
            gold_root_cause_keywords=[k.lower() for k in d.get("gold_root_cause_keywords", [])],
            gold_timeline_keywords=[k.lower() for k in d.get("gold_timeline_keywords", [])],
        ))
    return out
