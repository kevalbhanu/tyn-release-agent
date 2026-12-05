from typing import Annotated, TypedDict

from langgraph.graph.message import add_messages


class InvestigationState(TypedDict):
    messages: Annotated[list, add_messages]  # conversation for ONE requirement
    turns: int                               # model calls used so far
    findings: list | None                    # set when submit_findings succeeds
    error: str | None                        # set when the model or a tool fails
