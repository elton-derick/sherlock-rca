"""Neo4j-backed GraphRAG retriever for past incidents.

Falls back to an in-memory store if the Neo4j driver cannot connect, so the
orchestrator and tests still work offline.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any

from sherlock.config import get_settings
from sherlock.memory.embeddings import embed
from sherlock.orchestrator.state import SimilarIncident


@dataclass
class IncidentRecord:
    id: str
    summary: str
    services: list[str]
    cause: str
    opened_at: str
    postmortem_url: str = ""
    embedding: list[float] | None = None
    deps: dict[str, list[str]] | None = None  # service -> [depends_on]


WEIGHTS = {"alpha": 0.55, "beta": 0.20, "gamma": 0.15, "delta": 0.10}


def _cos(a: list[float], b: list[float]) -> float:
    n = min(len(a), len(b))
    if n == 0:
        return 0.0
    num = sum(a[i] * b[i] for i in range(n))
    da = math.sqrt(sum(x * x for x in a[:n])) or 1.0
    db = math.sqrt(sum(x * x for x in b[:n])) or 1.0
    return num / (da * db)


def _recency_decay(opened_at: str, half_life_days: float = 90.0) -> float:
    try:
        ts = datetime.fromisoformat(opened_at.replace("Z", "+00:00"))
    except Exception:
        return 0.0
    age_days = max((datetime.now(timezone.utc) - ts).days, 0)
    return math.exp(-math.log(2) * age_days / half_life_days)


class _InMemoryStore:
    def __init__(self) -> None:
        self._items: list[IncidentRecord] = []

    def upsert(self, rec: IncidentRecord) -> None:
        self._items = [r for r in self._items if r.id != rec.id]
        if rec.embedding is None:
            rec.embedding = embed(rec.summary)
        self._items.append(rec)

    def all(self) -> list[IncidentRecord]:
        return list(self._items)


_MEM = _InMemoryStore()


class GraphRAG:
    def __init__(self) -> None:
        self._driver = self._connect()

    @staticmethod
    def _connect():
        try:
            from neo4j import GraphDatabase  # type: ignore
            s = get_settings()
            d = GraphDatabase.driver(s.neo4j_uri, auth=(s.neo4j_user, s.neo4j_password))
            d.verify_connectivity()
            return d
        except Exception:
            return None

    # --- ingestion --------------------------------------------------------
    def upsert(self, rec: IncidentRecord) -> None:
        if rec.embedding is None:
            rec.embedding = embed(rec.summary)
        if self._driver is None:
            _MEM.upsert(rec); return
        with self._driver.session() as ses:
            ses.run(
                """
                MERGE (i:Incident {id: $id})
                SET i.summary = $summary, i.opened_at = $opened_at,
                    i.embedding = $embedding, i.postmortem_url = $url
                WITH i
                UNWIND $services AS svc
                MERGE (s:Service {name: svc})
                MERGE (i)-[:AFFECTED]->(s)
                WITH i
                MERGE (c:Cause {text: $cause})
                MERGE (i)-[:CAUSED_BY]->(c)
                """,
                id=rec.id, summary=rec.summary, opened_at=rec.opened_at,
                embedding=rec.embedding, url=rec.postmortem_url,
                services=rec.services, cause=rec.cause,
            )
            for svc, deps in (rec.deps or {}).items():
                for d in deps:
                    ses.run(
                        "MERGE (a:Service {name:$a}) MERGE (b:Service {name:$b}) "
                        "MERGE (a)-[:DEPENDS_ON]->(b)",
                        a=svc, b=d,
                    )

    # --- retrieval --------------------------------------------------------
    async def search_similar(
        self, query: str, service: str, top_k: int | None = None,
    ) -> list[SimilarIncident]:
        s = get_settings()
        k = top_k or s.graphrag_top_k
        q_vec = embed(query)

        candidates = self._candidates_in_memory() if self._driver is None \
            else self._candidates_neo4j(q_vec)

        # graph-side features
        deps_of_service = self._neighbours(service)

        scored: list[tuple[float, SimilarIncident]] = []
        for rec, vec_sim in candidates:
            shared = sorted(set(rec.services) & {service})
            shared_dep = sorted(set(rec.services) & deps_of_service)
            score = (
                WEIGHTS["alpha"] * vec_sim
                + WEIGHTS["beta"] * (1.0 if shared else 0.0)
                + WEIGHTS["gamma"] * (1.0 if shared_dep else 0.0)
                + WEIGHTS["delta"] * _recency_decay(rec.opened_at)
            )
            scored.append((score, SimilarIncident(
                id=rec.id, similarity=round(score, 4),
                shared_services=shared or shared_dep,
                cause=rec.cause, postmortem_url=rec.postmortem_url,
            )))
        scored.sort(key=lambda t: t[0], reverse=True)
        return [si for _, si in scored[:k]]

    # --- helpers ----------------------------------------------------------
    def _candidates_in_memory(self) -> list[tuple[IncidentRecord, float]]:
        items = _MEM.all()
        q = items[0].embedding if items else None
        return [(r, _cos(r.embedding or [], q or [])) for r in items]

    def _candidates_neo4j(self, q_vec: list[float]) -> list[tuple[IncidentRecord, float]]:
        # cosine via Cypher (Neo4j 5.18+ has vector index; fall back to Python).
        out: list[tuple[IncidentRecord, float]] = []
        with self._driver.session() as ses:  # type: ignore[union-attr]
            res = ses.run(
                """
                MATCH (i:Incident)-[:AFFECTED]->(s:Service)
                WITH i, collect(s.name) AS services
                OPTIONAL MATCH (i)-[:CAUSED_BY]->(c:Cause)
                RETURN i.id AS id, i.summary AS summary, i.opened_at AS opened_at,
                       i.embedding AS embedding, i.postmortem_url AS url,
                       services, coalesce(c.text, '') AS cause
                LIMIT 200
                """
            )
            for row in res:
                rec = IncidentRecord(
                    id=row["id"], summary=row["summary"],
                    services=list(row["services"]),
                    cause=row["cause"], opened_at=str(row["opened_at"]),
                    postmortem_url=row.get("url") or "",
                    embedding=list(row["embedding"]) if row["embedding"] else None,
                )
                sim = _cos(rec.embedding or [], q_vec)
                out.append((rec, sim))
        out.sort(key=lambda t: t[1], reverse=True)
        return out[:20]

    def _neighbours(self, service: str) -> set[str]:
        if self._driver is None:
            return set()
        with self._driver.session() as ses:
            res = ses.run(
                "MATCH (:Service {name:$n})-[:DEPENDS_ON]-(o:Service) RETURN o.name AS n",
                n=service,
            )
            return {r["n"] for r in res}


def to_dict(r: IncidentRecord) -> dict[str, Any]:
    return asdict(r)
