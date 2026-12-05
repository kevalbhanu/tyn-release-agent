"""Node 'tools': execute the tool calls from the last model message."""
from langchain_core.messages import ToolMessage
from pydantic import ValidationError

from ...tools.jira.submit_findings import SubmitFindings


def make_tools_node(tools: dict, trace, req_id: str):
    def run_tools(state):
        last = state["messages"][-1]
        out, findings = [], None
        for call in last.tool_calls:
            name, args = call["name"], call["args"]
            if name == "submit_findings":
                try:
                    findings = SubmitFindings.model_validate(args).findings
                    result = f"accepted {len(findings)} findings"
                except ValidationError as exc:
                    result = f"INVALID findings, fix and resubmit: {str(exc)[:500]}"
            elif name in tools:
                try:
                    result = tools[name].invoke(args)
                except Exception as exc:
                    result = f"TOOL ERROR: {exc!r}"[:300]
            else:
                result = f"Unknown tool {name}"
            trace.event(req_id, "tool_call", {"tool": name, "args": args if name != "submit_findings" else
                                              {"findings": len(args.get("findings", []))},
                                              "result_chars": len(str(result)), "result_head": str(result)[:160]})
            out.append(ToolMessage(content=str(result), tool_call_id=call["id"]))
        update = {"messages": out}
        if findings is not None:
            update["findings"] = findings
        return update
    return run_tools
