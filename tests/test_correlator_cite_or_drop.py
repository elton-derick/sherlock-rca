import asyncio

from sherlock.orchestrator.nodes.correlator import correlator_node
from sherlock.orchestrator.state import Evidence, TriageInfo


def test_drops_hypotheses_without_evidence(monkeypatch):
    ev = [Evidence(signal="logs", source="loki:x", query="", summary="500 spike", evidence_id="log-1")]

    class FakeLLM:
        async def ainvoke(self, *_a, **_kw):
            class M:
                content = '{"hypotheses":[{"summary":"hallucinated","confidence":0.9,"supporting_evidence_ids":["nope"]},{"summary":"good","confidence":0.7,"supporting_evidence_ids":["log-1"],"suggested_action":"rollback"}],"timeline":[]}'
            return M()

    monkeypatch.setattr("sherlock.orchestrator.nodes.correlator.chat_model",
                        lambda **kw: FakeLLM())
    out = asyncio.run(correlator_node({
        "alert": {}, "triage": TriageInfo(service="x"),
        "evidence": ev, "similar_incidents": [],
    }))
    assert len(out["root_causes"]) == 1
    assert out["root_causes"][0].summary == "good"
    assert out["root_causes"][0].supporting_evidence_ids == ["log-1"]
