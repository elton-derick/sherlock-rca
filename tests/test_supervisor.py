from langgraph.constants import Send

from sherlock.orchestrator.state import TriageInfo
from sherlock.orchestrator.supervisor import supervisor_route


def test_routes_to_default_when_no_triage():
    sends = supervisor_route({})
    assert all(isinstance(s, Send) for s in sends)
    names = [s.node for s in sends]
    assert "logs_agent" in names and "metrics_agent" in names and "memory_node" in names


def test_routes_only_requested_signals():
    triage = TriageInfo(service="checkout-api", needed_signals=["logs", "code"])
    sends = supervisor_route({"triage": triage})
    names = [s.node for s in sends]
    assert names == ["logs_agent", "code_agent"]


def test_dedupes_and_filters_unknown():
    triage = TriageInfo(service="x", needed_signals=["logs", "logs", "bogus", "memory"])  # type: ignore[list-item]
    sends = supervisor_route({"triage": triage})
    assert [s.node for s in sends] == ["logs_agent", "memory_node"]
