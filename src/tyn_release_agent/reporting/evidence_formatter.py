"""Formats one piece of evidence as a markdown table row."""
from ..domain.entities.models import EvaluatedEvidence


def evidence_row(e: EvaluatedEvidence) -> str:
    p = e.parsed
    who = f"{p.actor or '?'} ({p.role or '?'})"
    when = p.recorded_at.isoformat() if p.recorded_at else "?"
    scope = "/".join(x or "?" for x in (p.release, p.commit, p.service, p.environment)) + (f"/{p.prompt}" if p.prompt else "")
    status = ("superseded" if e.superseded else "used") if e.applicable and e.authoritative else "rejected"
    why = "; ".join(e.reasons) or "-"
    text = p.body.strip().replace("|", "/").replace("\n", " ")[:220]
    return f"| {e.jira_ref} | {p.run_id or '-'} | {who} | {when} | {scope} | {e.effective_outcome} | {status} | {why} | {text} |"
