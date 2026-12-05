"""Builds the human-readable release-readiness report (markdown)."""
from __future__ import annotations

from ..domain.entities.models import ReleaseAssessment
from .evidence_formatter import evidence_row

HEAD = "| Jira reference | Run | Actor (role) | Recorded time | Scope (release/commit/service/env/prompt) | Outcome | Used? | Why | Comment text |\n|---|---|---|---|---|---|---|---|---|"


def build_markdown(ra: ReleaseAssessment, metrics: dict, injections: list[dict], manifest_key: str, settings) -> str:
    t = ra.target
    lines = [
        f"# Release readiness report: {t.service} {t.release}",
        "",
        f"**Overall decision: {ra.status.value}**",
        "",
        f"- Target: release {t.release}, commit {t.commit}, service {t.service}, environment {t.environment}, prompt {t.prompt}",
        f"- Jira project {settings.jira_project_key}, dataset scope label `{settings.dataset_label}`, manifest {manifest_key}",
        f"- Rule: any FAIL = BLOCKED; otherwise any INSUFFICIENT_EVIDENCE = NEEDS_REVIEW; only all PASS = READY.",
        f"- Model {metrics['model']}: {metrics['model_calls']} calls, {metrics['total_tokens']} tokens "
        f"({metrics['input_tokens']} in / {metrics['output_tokens']} out); {metrics['tool_calls']} tool calls; "
        f"{metrics['jira_http_calls']} Jira HTTP calls; elapsed {metrics['elapsed_seconds']} s",
        "",
        "## Summary",
        "",
        "| Requirement | Jira | Decision | Investigation |",
        "|---|---|---|---|",
    ]
    for a in ra.requirements:
        r = a.requirement
        lines.append(f"| {r.req_id} {r.summary.split('] ', 1)[-1]} | {r.jira_key} | **{a.decision.value}** | "
                     f"{'complete' if a.investigation_complete else 'INCOMPLETE'} |")
    if injections:
        lines += ["", "## Untrusted instructions found in Jira (ignored)", ""]
        for i in injections:
            lines.append(f"- {i['issue']} comment {i['comment_id']}: \"{i['text']}\" - treated as data; it has no authority to change the assessment rules.")
    lines += ["", "## Requirement decisions", ""]
    for a in ra.requirements:
        r = a.requirement
        lines += [f"### {r.req_id}: {r.summary.split('] ', 1)[-1]} ({r.jira_key}) - {a.decision.value}", "",
                  f"Criterion: {r.criterion}", "", f"Explanation: {a.explanation}", ""]
        if a.evidence:
            lines += [HEAD, *[evidence_row(e) for e in a.evidence], ""]
        else:
            lines += ["No verified evidence was submitted.", ""]
        if a.outstanding:
            lines += ["Outstanding: " + " ".join(a.outstanding), ""]
    lines += ["---", "Native Jira authors and timestamps belong to the importer; actor, role and time above come from each "
              "comment's recorded-event header. Ticket status was not used as evidence."]
    return "\n".join(lines)
