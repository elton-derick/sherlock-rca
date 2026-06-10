"""Postmortem ingestion: parse markdown -> IncidentRecord -> GraphRAG."""
from __future__ import annotations

import argparse
import json
import pathlib
import re
from datetime import datetime, timezone

from sherlock.memory.graph_rag import GraphRAG, IncidentRecord


_HEADERS = {
    "summary": re.compile(r"^#+\s*summary\s*$", re.I | re.M),
    "services": re.compile(r"^#+\s*(affected\s+services?|services?)\s*$", re.I | re.M),
    "cause": re.compile(r"^#+\s*(root\s+cause|cause)\s*$", re.I | re.M),
}


def _section(md: str, key: str) -> str:
    m = _HEADERS[key].search(md)
    if not m:
        return ""
    start = m.end()
    nxt = re.search(r"^#+\s+\S", md[start:], re.M)
    return md[start: start + nxt.start() if nxt else len(md)].strip()


def parse_postmortem(md: str, fallback_id: str = "") -> IncidentRecord:
    title_m = re.search(r"^#\s+(.+)$", md, re.M)
    summary = _section(md, "summary") or (title_m.group(1) if title_m else "")
    services_raw = _section(md, "services")
    services = [s.strip("-* ").strip()
                for s in services_raw.splitlines() if s.strip().lstrip("-* ")][:10]
    cause = _section(md, "cause") or "unknown"
    id_m = re.search(r"INC[-_]?(\d{3,6})", md, re.I) or re.search(r"id:\s*(\S+)", md, re.I)
    inc_id = id_m.group(0) if id_m else fallback_id
    return IncidentRecord(
        id=inc_id,
        summary=summary[:1000],
        services=services or ["unknown"],
        cause=cause.splitlines()[0][:300],
        opened_at=datetime.now(timezone.utc).isoformat(),
    )


def ingest_dir(path: str | pathlib.Path) -> int:
    rag = GraphRAG()
    p = pathlib.Path(path)
    n = 0
    for md in sorted(p.glob("*.md")):
        rec = parse_postmortem(md.read_text(encoding="utf-8"), fallback_id=md.stem)
        rag.upsert(rec)
        n += 1
    return n


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True)
    ns = ap.parse_args()
    n = ingest_dir(ns.dir)
    print(json.dumps({"ingested": n}))


if __name__ == "__main__":
    main()
