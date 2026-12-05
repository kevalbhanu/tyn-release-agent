"""Routing between nodes."""
from langgraph.graph import END


def after_agent(state, max_turns: int):
    if state.get("error"):
        return END
    last = state["messages"][-1]
    if getattr(last, "tool_calls", None):
        return "tools"
    return END  # model answered in text without submitting: investigation incomplete


def after_tools(state, max_turns: int):
    if state.get("findings") is not None:
        return END
    if state["turns"] >= max_turns:
        return END  # budget exhausted
    return "agent"
