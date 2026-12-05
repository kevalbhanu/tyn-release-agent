"""Create Jira links AFTER all issues exist, preserving direction.

The record that lists a link is the source; from its point of view the target must
appear as an 'outward' link. Jira's POST naming of inward/outward is easy to get
backwards, so the first created link is read back and the argument order is
calibrated before the rest are created.
"""
from __future__ import annotations

import logging

from ..core.config import Settings
from ..integrations.jira.client import JiraClient
from ..integrations.jira.mapper import links_of

log = logging.getLogger(__name__)


def _already_linked(info: dict, target_key: str) -> bool:
    return any(link["key"] == target_key for link in links_of({"fields": {"issuelinks": info["issuelinks"]}}))


def create_links(client: JiraClient, s: Settings, records: list[dict], existing: dict) -> dict:
    pairs = [(existing[r["source_id"]], existing[t]["key"]) for r in records for t in r["links"]]
    todo = [(src, tgt) for src, tgt in pairs if not _already_linked(src, tgt)]
    swap: bool | None = None
    for src, tgt in todo:
        if swap is None:  # calibrate on the first link
            client.create_link(s.jira_link_type, inward_key=src["key"], outward_key=tgt)
            issue = client.get_issue(src["key"], ["issuelinks"])
            seen = {l["key"]: l["direction"] for l in links_of(issue)}
            swap = seen.get(tgt) != "outward"
            if swap:  # fix the calibration link: delete is not needed for Relates, but recreate correctly
                log.info("link direction calibrated: swapping inward/outward arguments")
                for link in issue["fields"]["issuelinks"]:
                    if link.get("inwardIssue", {}).get("key") == tgt:
                        client.request("DELETE", f"/rest/api/2/issueLink/{link['id']}")
                client.create_link(s.jira_link_type, inward_key=tgt, outward_key=src["key"])
            continue
        if swap:
            client.create_link(s.jira_link_type, inward_key=tgt, outward_key=src["key"])
        else:
            client.create_link(s.jira_link_type, inward_key=src["key"], outward_key=tgt)
    log.info("links: %d in dataset, %d created this run", len(pairs), len(todo))
    return {"links_in_dataset": len(pairs), "links_created": len(todo), "swapped_arguments": bool(swap)}
