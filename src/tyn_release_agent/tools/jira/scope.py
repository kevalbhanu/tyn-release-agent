"""The scope guard: the only way tools touch Jira.

- Every JQL query is built HERE from project + dataset label; the model never writes JQL.
- Any issue without the dataset label is refused, even if a link points to it.
- Fetched issues and comments are cached so the verifier checks citations against
  exactly what Jira returned, and repeat visits cost no extra Jira calls.
"""
from __future__ import annotations

from ...core.config import Settings
from ...integrations.jira.client import JiraClient
from ...integrations.jira.exceptions import JiraNotFound
from ...integrations.jira.mapper import comment_view, links_of

ISSUE_FIELDS = ["summary", "status", "description", "labels", "issuelinks"]


class OutOfScope(Exception):
    pass


class JiraScope:
    def __init__(self, client: JiraClient, settings: Settings):
        self.client = client
        self.s = settings
        self.issues: dict[str, dict] = {}
        self.comments: dict[str, list[dict]] = {}

    def jql(self, extra: str = "") -> str:
        base = f'project = "{self.s.jira_project_key}" AND labels = "{self.s.dataset_label}"'
        return f"{base} AND {extra}" if extra else base

    def issue(self, key: str) -> dict:
        key = key.strip().upper()
        if key not in self.issues:
            try:
                raw = self.client.get_issue(key, ISSUE_FIELDS)
            except JiraNotFound:
                raise OutOfScope(f"{key} does not exist") from None
            if self.s.dataset_label not in raw["fields"].get("labels", []):
                raise OutOfScope(f"{key} is outside the dataset scope")
            if not key.startswith(self.s.jira_project_key + "-"):
                raise OutOfScope(f"{key} is outside project {self.s.jira_project_key}")
            self.issues[key] = raw
        return self.issues[key]

    def issue_comments(self, key: str) -> list[dict]:
        key = key.strip().upper()
        self.issue(key)  # scope check first
        if key not in self.comments:
            self.comments[key] = [comment_view(i, c) for i, c in enumerate(self.client.get_comments(key))]
        return self.comments[key]

    def links(self, key: str) -> list[dict]:
        return links_of(self.issue(key))

    def search(self, text: str, limit: int = 10) -> list[dict]:
        safe = text.replace('"', " ").replace("\\", " ")[:100]
        found = []
        for issue in self.client.search(self.jql(f'text ~ "{safe}"'), ["summary"], page_size=limit):
            found.append({"key": issue["key"], "summary": issue["fields"]["summary"]})
            if len(found) >= limit:
                break
        return found
