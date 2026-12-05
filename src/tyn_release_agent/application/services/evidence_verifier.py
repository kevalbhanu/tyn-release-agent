"""Checks every finding against what Jira actually returned before it can influence a decision.

- The cited issue must have been fetched through the scope guard (so it is in scope).
- The cited comment index must exist on that issue.
- Scope, actor, role, run ID, supersession and defects are re-read from the comment text;
  the model's claims about them are ignored.
"""
from __future__ import annotations

from ...domain.entities.models import EvaluatedEvidence, Finding
from ...domain.parsing.evidence_parser import parse_comment, prompt_from_siblings
from ...tools.jira.scope import JiraScope


def verify_findings(findings: list[Finding], scope: JiraScope, base_url: str) -> tuple[list[EvaluatedEvidence], list[str]]:
    accepted, rejected, seen = [], [], set()
    for f in findings:
        key = f.issue_key.strip().upper()
        comments = scope.comments.get(key)
        if comments is None:
            rejected.append(f"{key}[{f.comment_index}]: issue was never inspected through tools")
            continue
        if not 0 <= f.comment_index < len(comments):
            rejected.append(f"{key}[{f.comment_index}]: no such comment")
            continue
        if (key, f.comment_index) in seen:
            continue
        seen.add((key, f.comment_index))
        c = comments[f.comment_index]
        parsed = parse_comment(c["body"])
        siblings = [parse_comment(x["body"]) for x in comments]
        parsed.prompt = prompt_from_siblings(parsed, siblings)
        ref = f"{key} comment {c['comment_id']}"
        url = f"{base_url.rstrip('/')}/browse/{key}?focusedCommentId={c['comment_id']}"
        accepted.append(EvaluatedEvidence(finding=f.model_copy(update={"issue_key": key}), parsed=parsed,
                                          jira_ref=f"[{ref}]({url})"))
    return accepted, rejected
