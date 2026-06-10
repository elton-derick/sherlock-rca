import asyncio

from sherlock.memory.graph_rag import GraphRAG, IncidentRecord


def test_inmemory_retrieval_prefers_shared_service(monkeypatch):
    rag = GraphRAG()
    # force in-memory branch
    rag._driver = None

    rag.upsert(IncidentRecord(
        id="INC-1", summary="checkout-api OOM after deploy",
        services=["checkout-api"], cause="OOM",
        opened_at="2024-01-01T00:00:00+00:00",
    ))
    rag.upsert(IncidentRecord(
        id="INC-2", summary="payments-api timeouts",
        services=["payments-api"], cause="timeout",
        opened_at="2024-01-02T00:00:00+00:00",
    ))

    res = asyncio.run(rag.search_similar(
        query="checkout-api memory pressure", service="checkout-api",
    ))
    assert res
    assert res[0].id == "INC-1"
    assert "checkout-api" in res[0].shared_services
