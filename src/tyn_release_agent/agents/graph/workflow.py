"""Clean entry point: investigate one requirement and return its findings."""
from langchain_core.messages import HumanMessage, SystemMessage

from ..prompts.investigator import SYSTEM_PROMPT, requirement_brief
from .builder import build_graph


def investigate_requirement(req, target, linked, model, tools, trace, max_turns: int) -> dict:
    graph = build_graph(model, tools, trace, req.req_id, max_turns)
    state = graph.invoke({
        "messages": [SystemMessage(SYSTEM_PROMPT), HumanMessage(requirement_brief(req, target, linked))],
        "turns": 0, "findings": None, "error": None,
    }, {"recursion_limit": 4 * max_turns + 4})
    complete = state.get("findings") is not None
    reason = state.get("error") or (None if complete else "budget exhausted or model stopped without submitting findings")
    return {"findings": state.get("findings") or [], "complete": complete, "reason": reason, "turns": state["turns"]}
