"""AssessRelease use case: discover -> investigate (model + tools) -> verify -> decide -> report."""
from __future__ import annotations

import logging
import time
from datetime import datetime
from pathlib import Path

from ...core.config import Settings
from ...domain.entities.models import ReleaseAssessment, RequirementAssessment
from ...domain.enums.decisions import Decision
from ...domain.parsing.evidence_parser import looks_like_injection
from ...domain.policies.decision import aggregate, evaluate
from ...integrations.jira.client import JiraClient
from ...integrations.llm.client import PacedModel
from ...observability.metrics import build_metrics, write_metrics
from ...observability.tracing import Trace
from ...reporting.exporters import write_reports
from ...tools.jira.get_manifest import find_manifest, requirements_of
from ...tools.jira.scope import JiraScope
from ...tools.jira.toolbox import build_tools
from ...agents.graph.workflow import investigate_requirement
from ..services.evidence_verifier import verify_findings

log = logging.getLogger(__name__)


def assess_release(settings: Settings, release: str, out_dir: str = "outputs") -> dict:
    started = time.perf_counter()
    trace = Trace()
    client = JiraClient(settings)
    scope = JiraScope(client, settings)
    tools = build_tools(scope)
    model = PacedModel(settings, list(tools.values()))
    try:
        manifest_key, target, _ = find_manifest(scope)
        if target.release != release:
            raise RuntimeError(f"manifest target release is {target.release}, not {release}")
        reqs = requirements_of(scope, manifest_key)
        trace.event("discovery", "manifest", {"manifest": manifest_key, "target": target.model_dump(),
                                              "requirements": [f"{r.req_id}={r.jira_key}" for r in reqs]})
        log.info("manifest %s: %d requirements", manifest_key, len(reqs))

        results: list[RequirementAssessment] = []
        for req in reqs:
            linked = scope.links(req.jira_key)
            log.info("investigating %s (%s)", req.req_id, req.jira_key)
            run = investigate_requirement(req, target, linked, model, tools, trace, settings.max_turns_per_requirement)
            evidence, rejected = verify_findings(run["findings"], scope, settings.jira_base_url)
            for r in rejected:
                trace.event(req.req_id, "finding_rejected", {"reason": r})
            assessment = evaluate(evidence, target, req)
            if not run["complete"]:
                assessment.investigation_complete = False
                if assessment.decision == Decision.PASS or not evidence:
                    assessment.decision = Decision.INSUFFICIENT_EVIDENCE
                assessment.explanation = f"Investigation incomplete ({run['reason']}). " + assessment.explanation
            trace.event(req.req_id, "decision", {"decision": assessment.decision.value, "turns": run["turns"],
                                                 "findings": len(run["findings"]), "verified": len(evidence)})
            log.info("%s -> %s", req.req_id, assessment.decision.value)
            results.append(assessment)

        injections = [{"issue": k, "comment_id": c["comment_id"], "text": c["body"].split("\n", 1)[-1][:200]}
                      for k, cs in scope.comments.items() for c in cs if looks_like_injection(c["body"])]
        release_assessment = ReleaseAssessment(target=target, status=aggregate([r.decision for r in results]),
                                               requirements=results)
    finally:
        client.close()

    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    out = Path(out_dir)
    metrics = build_metrics(time.perf_counter() - started, model.model_name, model.usage, trace, client.calls)
    trace.write(out / "traces" / f"trace-{stamp}.jsonl")
    write_metrics(metrics, out / "metrics" / f"metrics-{stamp}.json")
    paths = write_reports(release_assessment, metrics, injections, manifest_key, settings, out / "reports", stamp)
    return {"status": release_assessment.status.value, "reports": paths, "metrics": metrics}
