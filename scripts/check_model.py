"""One-request smoke test: does LLM_MODEL return proper parallel tool calls?

Usage: python scripts/check_model.py [model-id]   (uses 1 model request)
"""
import sys

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_openai import ChatOpenAI

from tyn_release_agent.core.config import get_settings
from tyn_release_agent.tools.jira.toolbox import build_tools

s = get_settings()
model_id = sys.argv[1] if len(sys.argv) > 1 else s.llm_model
llm = ChatOpenAI(model=model_id, base_url=s.llm_base_url, api_key=s.llm_api_key.get_secret_value(),
                 temperature=0, timeout=120, max_retries=0)
tools = list(build_tools(scope=None).values())  # tools are only described, never executed here
reply = llm.bind_tools(tools).invoke([
    SystemMessage("You gather Jira evidence with tools. Request several tool calls in one turn when possible."),
    HumanMessage("Requirement REQ-01 has linked evidence issues TYN-10 and TYN-11. Inspect both now."),
])
calls = reply.tool_calls
print(f"model: {model_id}")
print(f"tool calls returned: {len(calls)} -> {[(c['name'], c['args']) for c in calls]}")
print(f"tokens: {getattr(reply, 'usage_metadata', None)}")
ok = len(calls) >= 2 and all(c["name"] == "inspect_issue" and "issue_key" in c["args"] for c in calls)
print("RESULT:", "GOOD - parallel tool calls work" if ok else
      "WEAK - single/no/invalid tool calls; it may still work but needs more turns" if calls else
      "FAIL - no tool calls; pick another model")
