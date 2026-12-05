"""Tool: fallback text search, limited to project + dataset label (JQL built in code)."""
from .scope import JiraScope


def search_issues(scope: JiraScope, text: str) -> str:
    hits = scope.search(text)
    if not hits:
        return "No in-scope issues matched."
    return "\n".join(f"{h['key']} {h['summary']}" for h in hits)
