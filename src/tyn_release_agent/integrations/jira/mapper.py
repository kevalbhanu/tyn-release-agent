"""Map raw Jira JSON into small plain dicts the rest of the app understands."""
from __future__ import annotations

from ...core.constants import SOURCE_LABEL_PREFIX


def source_id_from_labels(labels: list[str]) -> str | None:
    for label in labels:
        if label.startswith(SOURCE_LABEL_PREFIX):
            return label[len(SOURCE_LABEL_PREFIX):]
    return None


def links_of(issue: dict) -> list[dict]:
    """Return links as {key, summary, direction} where direction is 'outward' or 'inward'
    from the point of view of this issue."""
    out = []
    for link in issue.get("fields", {}).get("issuelinks", []) or []:
        if "outwardIssue" in link:
            other, direction = link["outwardIssue"], "outward"
        else:
            other, direction = link["inwardIssue"], "inward"
        out.append({"key": other["key"], "summary": other.get("fields", {}).get("summary", ""),
                    "direction": direction})
    return out


def comment_view(index: int, comment: dict) -> dict:
    return {"index": index, "comment_id": comment["id"], "body": comment.get("body", "")}
