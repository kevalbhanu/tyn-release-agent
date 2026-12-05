"""Rule 1: evidence must be for the exact target. A missing value is 'not established'."""
from ..entities.models import ParsedComment, ReleaseTarget, Requirement


def needs_prompt(req: Requirement) -> bool:
    return "prompt" in req.criterion.lower()


def check_applicability(p: ParsedComment, target: ReleaseTarget, req: Requirement) -> list[str]:
    """Return the list of mismatches; empty list means applicable."""
    problems = []
    for field in ("release", "commit", "service", "environment"):
        expected, actual = getattr(target, field), getattr(p, field)
        if actual is None:
            problems.append(f"{field} not stated")
        elif actual != expected:
            problems.append(f"{field} {actual} != {expected}")
    if needs_prompt(req):
        if p.prompt is None:
            problems.append("prompt not stated")
        elif p.prompt != target.prompt:
            problems.append(f"prompt {p.prompt} != {target.prompt}")
    return problems
