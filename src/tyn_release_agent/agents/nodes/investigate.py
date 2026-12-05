"""Node 'agent': one model call. Enforces the per-requirement turn budget."""
from langchain_core.messages import HumanMessage


def make_agent_node(model, max_turns: int, trace, req_id: str):
    def agent(state):
        turns = state["turns"]
        messages = list(state["messages"])
        if turns == max_turns - 1:  # last allowed turn: ask the model to finish
            messages.append(HumanMessage("Turn budget nearly used. Call submit_findings now with what you have."))
        try:
            reply = model.invoke(messages)
        except Exception as exc:  # report honestly; never guess
            trace.event(req_id, "llm_error", {"error": repr(exc)[:300]})
            return {"error": f"model call failed: {exc!r}"[:300], "turns": turns + 1}
        trace.event(req_id, "llm_call", {"turn": turns + 1,
                                         "tool_calls": [{"name": c["name"], "args": c["args"]} for c in reply.tool_calls],
                                         "text": (reply.content or "")[:200] if isinstance(reply.content, str) else ""})
        return {"messages": [reply], "turns": turns + 1}
    return agent
