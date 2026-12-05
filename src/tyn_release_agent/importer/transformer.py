"""Turn one source record into Jira create-issue fields.

Fidelity rules:
- The source ID is kept in the summary prefix AND as a searchable label src-<ID>.
- Description and comment text are copied unchanged. Each comment already starts with
  'Recorded event <time> | actor <name> | role <role>', so the fictional actor, role and
  time survive even though Jira's native author/time will be the importer account.
"""
from ..core.constants import KIND_LABEL_PREFIX, SOURCE_LABEL_PREFIX


def labels_for(record: dict, dataset_label: str) -> list[str]:
    return [dataset_label, f"{SOURCE_LABEL_PREFIX}{record['source_id']}", f"{KIND_LABEL_PREFIX}{record['kind']}"]


def description_for(record: dict) -> str:
    links = ", ".join(record["links"]) or "none"
    return (
        f"{record['description'].rstrip()}\n\n"
        "----\n"
        f"Imported source record: {record['source_id']} | kind: {record['kind']} | "
        f"recorded status: {record['recorded_status']} | release field: {record['release']}\n"
        f"Source links (outward): {links}\n"
        "Note: the Jira author and created time of this issue and its comments belong to the importer; "
        "the scenario actor, role and time are in each comment's 'Recorded event' header."
    )


def issue_fields(record: dict, project_key: str, issue_type: str, dataset_label: str) -> dict:
    return {
        "fields": {
            "project": {"key": project_key},
            "issuetype": {"name": issue_type},
            "summary": f"[{record['source_id']}] {record['summary']}"[:250],
            "description": description_for(record),
            "labels": labels_for(record, dataset_label),
        }
    }
