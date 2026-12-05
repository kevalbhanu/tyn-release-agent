"""Rule 2: who may establish the fact.

- Approval requirements (the criterion uses the verb 'approve', e.g. 'Security Owner
  Asha Rao must explicitly approve ...'): the comment's role must be the role named in
  the criterion, and if the criterion names a person after the role, the actor must match.
- Every other requirement needs verification from a QA role. Developer, engineer or
  manager statements never prove acceptance.
"""
import re

from ..entities.models import ParsedComment, Requirement

APPROVE_VERB = re.compile(r"\bapprove\b", re.I)


def is_approval_requirement(req: Requirement) -> bool:
    return bool(APPROVE_VERB.search(req.criterion))


def check_authority(p: ParsedComment, req: Requirement) -> str | None:
    """Return a reason string if NOT authoritative, else None."""
    role, actor = (p.role or "").strip(), (p.actor or "").strip()
    if is_approval_requirement(req):
        if not role or role.lower() not in req.criterion.lower():
            return f"role '{role}' is not the approver role named in the criterion"
        named = re.search(re.escape(role) + r"\s+([A-Z][a-z]+(?: [A-Z][a-z]+)+)", req.criterion, re.I)
        if named and named[1].lower() != actor.lower():
            return f"approver '{actor}' is not the named approver '{named[1]}'"
        return None
    if "qa" not in role.lower().split():
        return f"role '{role}' cannot verify acceptance (QA verification required)"
    return None
