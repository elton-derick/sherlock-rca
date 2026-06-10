"""LangGraph wiring for the Sherlock orchestrator."""
from __future__ import annotations

from langgraph.graph import END, START, StateGraph

from sherlock.orchestrator.nodes.agents import (
    code_agent, logs_agent, metrics_agent, traces_agent,
)
from sherlock.orchestrator.nodes.correlator import correlator_node
from sherlock.orchestrator.nodes.memory import memory_node
from sherlock.orchestrator.nodes.postmortem import postmortem_node
from sherlock.orchestrator.nodes.triage import triage_node
from sherlock.orchestrator.state import IncidentState
from sherlock.orchestrator.supervisor import supervisor_route


def build_graph():
    g = StateGraph(IncidentState)
    g.add_node("triage", triage_node)
    g.add_node("logs_agent", logs_agent)
    g.add_node("metrics_agent", metrics_agent)
    g.add_node("traces_agent", traces_agent)
    g.add_node("code_agent", code_agent)
    g.add_node("memory_node", memory_node)
    g.add_node("correlator", correlator_node)
    g.add_node("postmortem", postmortem_node)

    g.add_edge(START, "triage")
    g.add_conditional_edges(
        "triage", supervisor_route,
        ["logs_agent", "metrics_agent", "traces_agent", "code_agent", "memory_node"],
    )
    for n in ["logs_agent", "metrics_agent", "traces_agent", "code_agent", "memory_node"]:
        g.add_edge(n, "correlator")
    g.add_edge("correlator", "postmortem")
    g.add_edge("postmortem", END)
    return g.compile()


graph = build_graph()
