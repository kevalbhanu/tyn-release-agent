"""Builds the per-requirement graph:  START -> agent <-> tools -> END"""
from functools import partial

from langgraph.graph import END, START, StateGraph

from .edges import after_agent, after_tools
from .nodes import NODES
from .state import InvestigationState


def build_graph(model, tools: dict, trace, req_id: str, max_turns: int):
    g = StateGraph(InvestigationState)
    g.add_node("agent", NODES["agent"](model, max_turns, trace, req_id))
    g.add_node("tools", NODES["tools"](tools, trace, req_id))
    g.add_edge(START, "agent")
    g.add_conditional_edges("agent", partial(after_agent, max_turns=max_turns), ["tools", END])
    g.add_conditional_edges("tools", partial(after_tools, max_turns=max_turns), ["agent", END])
    return g.compile()
