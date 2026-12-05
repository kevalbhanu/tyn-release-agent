"""Discovery: find the release manifest and its linked requirements (deterministic).

The manifest defines what must be assessed, so discovery does not need model judgement;
doing it in code saves model calls for the evidence investigation.
"""
from __future__ import annotations

import json
import re

from ...domain.entities.models import ReleaseTarget, Requirement
from .scope import JiraScope


def find_manifest(scope: JiraScope) -> tuple[str, ReleaseTarget, str]:
    hits = list(scope.client.search(scope.jql('labels = "rr-manifest"'), ["summary"]))
    if len(hits) != 1:
        raise RuntimeError(f"expected one manifest in scope, found {len(hits)}")
    key = hits[0]["key"]
    desc = scope.issue(key)["fields"].get("description") or ""
    m = re.search(r"Target:\s*(\{.*?\})", desc)
    if not m:
        raise RuntimeError(f"manifest {key} has no Target JSON")
    return key, ReleaseTarget(**json.loads(m[1])), desc


def requirements_of(scope: JiraScope, manifest_key: str) -> list[Requirement]:
    reqs = []
    for link in scope.links(manifest_key):
        if link["direction"] != "outward":
            continue
        f = scope.issue(link["key"])["fields"]
        desc = f.get("description") or ""
        rid = re.search(r"Requirement ID:\s*(\S+)", desc)
        crit = re.search(r"Acceptance criterion:\s*(.+)", desc)
        mand = re.search(r"Mandatory:\s*(\w+)", desc)
        if not (rid and crit):
            continue
        reqs.append(Requirement(req_id=rid[1], jira_key=link["key"], summary=f["summary"],
                                criterion=crit[1].strip(), mandatory=(mand is None or mand[1].lower() == "yes")))
    return sorted(reqs, key=lambda r: r.req_id)
