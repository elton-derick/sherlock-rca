"""Memory node: hybrid GraphRAG retrieval against the postmortem store."""
from __future__ import annotations

from sherlock.memory.graph_rag import GraphRAG
from sherlock.orchestrator.state import IncidentState


async def memory_node(state: IncidentState) -> IncidentState:
    rag = GraphRAG()
    t = state["triage"]
    query = f"{t.service}: {t.hypothesis or 'incident'}"
    similar = await rag.search_similar(query=query, service=t.service)
    return {"similar_incidents": similar}
