"""Validate the dataset BEFORE any Jira write, so a bad file never half-imports."""
from collections import Counter

from ..core.exceptions import DatasetValidationError

REQUIRED_KEYS = {"source_id", "kind", "summary", "release", "recorded_status", "description", "comments", "links"}
ALLOWED_KINDS = {"manifest", "requirement", "evidence", "work"}


def validate_dataset(data: dict) -> dict:
    """Return summary counts; raise DatasetValidationError listing every problem found."""
    problems: list[str] = []
    if not data.get("dataset_label"):
        problems.append("missing dataset_label")
    records = data.get("records") or []
    ids = [r.get("source_id") for r in records]
    dupes = [i for i, n in Counter(ids).items() if n > 1]
    if dupes:
        problems.append(f"duplicate source_ids: {dupes[:5]}")
    known = set(ids)
    link_count = 0
    for r in records:
        missing = REQUIRED_KEYS - r.keys()
        if missing:
            problems.append(f"{r.get('source_id')}: missing keys {sorted(missing)}")
            continue
        if r["kind"] not in ALLOWED_KINDS:
            problems.append(f"{r['source_id']}: unknown kind {r['kind']}")
        for target in r["links"]:
            link_count += 1
            if target not in known:
                problems.append(f"{r['source_id']}: link to unknown record {target}")
    kinds = Counter(r.get("kind") for r in records)
    if kinds.get("manifest") != 1:
        problems.append(f"expected exactly one manifest, found {kinds.get('manifest', 0)}")
    if problems:
        raise DatasetValidationError("; ".join(problems))
    return {"records": len(records), "kinds": dict(kinds), "links": link_count,
            "comments": sum(len(r["comments"]) for r in records)}
