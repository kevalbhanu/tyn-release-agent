"""Create or complete the Jira issues and comments for every record (idempotent).

Rerun strategy: existing issues are found by their src-<ID> label, so a rerun only
creates what is missing, appends only missing comments, and fixes statuses.
"""
from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor

from ..core.config import Settings
from ..integrations.jira.client import JiraClient
from ..integrations.jira.mapper import source_id_from_labels
from .transformer import issue_fields

log = logging.getLogger(__name__)
FIELDS = ["labels", "status", "comment", "issuelinks", "summary"]


def existing_issues(client: JiraClient, s: Settings) -> dict[str, dict]:
    """source_id -> {key, status, comment_total, issuelinks}"""
    jql = f'project = "{s.jira_project_key}" AND labels = "{s.dataset_label}"'
    out = {}
    for issue in client.search(jql, FIELDS):
        sid = source_id_from_labels(issue["fields"].get("labels", []))
        if sid:
            f = issue["fields"]
            out[sid] = {"key": issue["key"], "status": f["status"]["name"],
                        "comment_total": (f.get("comment") or {}).get("total", 0),
                        "issuelinks": f.get("issuelinks", [])}
    return out


def create_missing(client: JiraClient, s: Settings, records: list[dict], existing: dict) -> int:
    todo = [r for r in records if r["source_id"] not in existing]
    for i in range(0, len(todo), 50):  # bulk endpoint accepts up to 50
        batch = todo[i:i + 50]
        created = client.create_issues_bulk(
            [issue_fields(r, s.jira_project_key, s.jira_issue_type, s.dataset_label) for r in batch])
        for r, c in zip(batch, created):
            existing[r["source_id"]] = {"key": c["key"], "status": "To Do", "comment_total": 0, "issuelinks": []}
        log.info("created %d/%d issues", min(i + 50, len(todo)), len(todo))
    return len(todo)


def add_missing_comments(client: JiraClient, records: list[dict], existing: dict, workers: int = 6) -> int:
    def work(r: dict) -> int:
        info = existing[r["source_id"]]
        missing = r["comments"][info["comment_total"]:]  # keep source order; only append the tail
        for body in missing:
            client.add_comment(info["key"], body)
        return len(missing)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        added = sum(pool.map(work, records))
    log.info("added %d comments", added)
    return added


def sync_statuses(client: JiraClient, records: list[dict], existing: dict) -> dict:
    """Move each issue to its recorded status using the workflow's transitions."""
    moved, unavailable = 0, set()
    for r in records:
        info = existing[r["source_id"]]
        if info["status"].lower() == r["recorded_status"].lower():
            continue
        options = {t["to"]["name"].lower(): t["id"] for t in client.get_transitions(info["key"])}
        tid = options.get(r["recorded_status"].lower())
        if tid is None:
            unavailable.add(r["recorded_status"])
            continue
        client.transition(info["key"], tid)
        info["status"] = r["recorded_status"]
        moved += 1
    if unavailable:
        log.warning("workflow has no transition to %s; recorded status is kept in the description", unavailable)
    log.info("transitioned %d issues", moved)
    return {"transitioned": moved, "unavailable_statuses": sorted(unavailable)}
