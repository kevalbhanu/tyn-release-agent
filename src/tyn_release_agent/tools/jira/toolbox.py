"""Builds the LangChain tool definitions the model sees, bound to one JiraScope."""
from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from .inspect_issue import inspect_issue
from .scope import JiraScope
from .search_issues import search_issues
from .submit_findings import SubmitFindings


class InspectArgs(BaseModel):
    issue_key: str = Field(description="Jira issue key, e.g. TYN-12")


class SearchArgs(BaseModel):
    text: str = Field(description="words to search for in in-scope issues")


def build_tools(scope: JiraScope) -> dict[str, StructuredTool]:
    def _submit(**kwargs):  # executed by the tools node, which validates the args
        return "submitted"

    tools = [
        StructuredTool.from_function(lambda issue_key: inspect_issue(scope, issue_key), name="inspect_issue",
                                     description="Read one Jira issue: summary, status, description, directed links and all comments.",
                                     args_schema=InspectArgs),
        StructuredTool.from_function(lambda text: search_issues(scope, text), name="search_issues",
                                     description="Fallback only: text search within the dataset scope.",
                                     args_schema=SearchArgs),
        StructuredTool.from_function(_submit, name="submit_findings",
                                     description="Finish the investigation by submitting structured findings.",
                                     args_schema=SubmitFindings),
    ]
    return {t.name: t for t in tools}
