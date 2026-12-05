"""Typed business objects. Independent of Jira, the LLM and the entry point."""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from ..enums.decisions import Decision, OverallStatus


class ReleaseTarget(BaseModel):
    release: str
    commit: str
    service: str
    environment: str
    prompt: str | None = None


class Requirement(BaseModel):
    req_id: str           # e.g. REQ-03
    jira_key: str         # e.g. TYN-57
    summary: str
    criterion: str        # the acceptance criterion text
    mandatory: bool = True


class Finding(BaseModel):
    """One evidence claim selected by the model. Scope, actor and role are NOT trusted
    from the model: the parser re-derives them from the cited Jira comment."""
    issue_key: str
    comment_index: int = Field(description="index shown by inspect_issue")
    kind: Literal["qa_result", "approval", "implementation_claim", "other"]
    outcome: Literal["pass", "fail", "approved", "unknown"]
    metric_value: float | None = None
    threshold_value: float | None = None
    threshold_direction: Literal["max", "min"] | None = None
    note: str = ""


class ParsedComment(BaseModel):
    """Facts read deterministically from a Jira comment's text."""
    recorded_at: datetime | None = None
    actor: str | None = None
    role: str | None = None
    body: str = ""
    run_id: str | None = None
    release: str | None = None
    commit: str | None = None
    service: str | None = None
    environment: str | None = None
    prompt: str | None = None
    supersedes: str | None = None
    open_defect: str | None = None
    counts_outcome: Literal["pass", "fail"] | None = None


class EvaluatedEvidence(BaseModel):
    finding: Finding
    parsed: ParsedComment
    jira_ref: str                      # e.g. TYN-57 comment 10234
    applicable: bool = False
    authoritative: bool = False
    superseded: bool = False
    effective_outcome: Literal["pass", "fail", "unknown"] = "unknown"
    reasons: list[str] = Field(default_factory=list)


class RequirementAssessment(BaseModel):
    requirement: Requirement
    decision: Decision
    explanation: str
    evidence: list[EvaluatedEvidence] = Field(default_factory=list)
    outstanding: list[str] = Field(default_factory=list)
    investigation_complete: bool = True


class ReleaseAssessment(BaseModel):
    target: ReleaseTarget
    status: OverallStatus
    requirements: list[RequirementAssessment]
