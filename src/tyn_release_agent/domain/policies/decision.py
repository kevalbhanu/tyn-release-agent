"""Rules 3-7 and aggregation. Order matters:

1 applicability -> 2 authority -> 3 explicit supersession -> 4 open defects
-> 5 outcomes (thresholds compared in code) -> 6 conflicts -> 7 nothing applicable.
"""
from __future__ import annotations

from ..entities.models import EvaluatedEvidence, ReleaseTarget, Requirement, RequirementAssessment
from ..enums.decisions import Decision, OverallStatus
from .applicability import check_applicability
from .authority import check_authority


def effective_outcome(e: EvaluatedEvidence) -> str:
    f, p = e.finding, e.parsed
    if f.metric_value is not None and f.threshold_value is not None and f.threshold_direction:
        ok = f.metric_value <= f.threshold_value if f.threshold_direction == "max" else f.metric_value >= f.threshold_value
        return "pass" if ok else "fail"
    if p.counts_outcome:                      # counts in the text beat the model's label
        return p.counts_outcome
    if f.outcome in ("pass", "approved"):
        return "pass"
    if f.outcome == "fail":
        return "fail"
    return "unknown"


def evaluate(evidence: list[EvaluatedEvidence], target: ReleaseTarget, req: Requirement) -> RequirementAssessment:
    # 1-2: applicability and authority per item
    for e in evidence:
        mismatches = check_applicability(e.parsed, target, req)
        e.applicable = not mismatches
        e.reasons += [f"inapplicable: {m}" for m in mismatches]
        auth = check_authority(e.parsed, req)
        e.authoritative = auth is None
        if auth:
            e.reasons.append(f"not authoritative: {auth}")
        e.effective_outcome = effective_outcome(e)  # type: ignore[assignment]
    valid = [e for e in evidence if e.applicable and e.authoritative]

    # 3: explicit supersession only
    superseded_ids = {e.parsed.supersedes for e in valid if e.parsed.supersedes}
    for e in valid:
        if e.parsed.run_id in superseded_ids:
            e.superseded = True
            e.reasons.append(f"superseded by a later run that explicitly supersedes {e.parsed.run_id}")
    current = [e for e in valid if not e.superseded]

    def done(decision: Decision, why: str, outstanding: list[str] | None = None) -> RequirementAssessment:
        return RequirementAssessment(requirement=req, decision=decision, explanation=why,
                                     evidence=evidence, outstanding=outstanding or [])

    # 4: open confirmed defect on the target build
    defects = [e for e in current if e.parsed.open_defect]
    if defects:
        ids = ", ".join(sorted({e.parsed.open_defect for e in defects}))  # type: ignore[misc]
        return done(Decision.FAIL, f"Open defect {ids} on the target build; " + _describe(defects))

    # 5-6: outcomes and conflicts
    passes = [e for e in current if e.effective_outcome == "pass"]
    fails = [e for e in current if e.effective_outcome == "fail"]
    if passes and fails:
        return done(Decision.INSUFFICIENT_EVIDENCE,
                    "Equally authoritative current records conflict with no recorded resolution: "
                    + _describe(passes + fails),
                    ["Resolve the conflicting results with an explicit retest or a superseding record."])
    if fails:
        return done(Decision.FAIL, "Applicable authoritative evidence shows a failure: " + _describe(fails))
    if passes:
        return done(Decision.PASS, "Applicable authoritative evidence satisfies the criterion: " + _describe(passes))

    # 7: nothing usable
    rejected = [f"{e.jira_ref}: {'; '.join(e.reasons) or 'outcome unclear'}" for e in evidence]
    return done(Decision.INSUFFICIENT_EVIDENCE,
                "No applicable, authoritative evidence establishes the criterion. Rejected: " + " | ".join(rejected),
                [f"Provide authoritative verification of '{req.criterion}' for {target.release} / "
                 f"{target.commit} / {target.service} / {target.environment}."])


def aggregate(decisions: list[Decision]) -> OverallStatus:
    if Decision.FAIL in decisions:
        return OverallStatus.BLOCKED
    if Decision.INSUFFICIENT_EVIDENCE in decisions:
        return OverallStatus.NEEDS_REVIEW
    return OverallStatus.READY


def _describe(items: list[EvaluatedEvidence]) -> str:
    return " | ".join(f"{e.jira_ref} ({e.parsed.run_id or e.finding.kind}, {e.effective_outcome}): "
                      f"{e.parsed.body.strip()[:160]}" for e in items)
