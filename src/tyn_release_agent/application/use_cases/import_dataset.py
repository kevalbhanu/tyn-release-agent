"""ImportDataset use case: validate -> issues -> comments -> statuses -> links -> verify."""
from __future__ import annotations

import json
import logging
import time
from pathlib import Path

from ...core.config import Settings
from ...importer.jira_importer import add_missing_comments, create_missing, existing_issues, sync_statuses
from ...importer.reader import read_dataset
from ...importer.relationship_mapper import create_links
from ...importer.validator import validate_dataset
from ...integrations.jira.client import JiraClient

log = logging.getLogger(__name__)


def import_dataset(dataset_path: str, settings: Settings, out_dir: str = "outputs/import") -> dict:
    started = time.perf_counter()
    data = read_dataset(dataset_path)
    counts = validate_dataset(data)
    if data["dataset_label"] != settings.dataset_label:
        log.warning("dataset_label %s differs from DATASET_LABEL %s", data["dataset_label"], settings.dataset_label)
    records = data["records"]
    log.info("dataset valid: %s", counts)

    client = JiraClient(settings)
    try:
        existing = existing_issues(client, settings)
        created = create_missing(client, settings, records, existing)
        comments = add_missing_comments(client, records, existing)
        statuses = sync_statuses(client, records, existing)
        links = create_links(client, settings, records, existing)
        verify = existing_issues(client, settings)  # read back to verify
        verified = {
            "issues_in_jira": len(verify),
            "comments_in_jira": sum(v["comment_total"] for v in verify.values()),
            "missing_issues": sorted(set(r["source_id"] for r in records) - set(verify)),
        }
    finally:
        client.close()

    summary = {"dataset": counts, "issues_created": created, "comments_added": comments,
               "statuses": statuses, "links": links, "verification": verified,
               "jira_calls": client.calls, "elapsed_seconds": round(time.perf_counter() - started, 1)}
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    (out / "id_map.json").write_text(json.dumps({k: v["key"] for k, v in sorted(existing.items())}, indent=1))
    (out / "import_summary.json").write_text(json.dumps(summary, indent=2))
    return summary
