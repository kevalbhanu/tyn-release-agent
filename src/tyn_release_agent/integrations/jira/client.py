"""Low-level Jira Cloud REST client.

Responsibilities: base URL, auth, timeouts, retry on 429/5xx, pagination,
and turning HTTP errors into typed exceptions. No business rules live here.

API notes:
- Search uses /rest/api/3/search/jql with nextPageToken (the old /search was removed).
- Writes use API v2 so descriptions and comments can be plain text (v3 needs ADF JSON).
"""
from __future__ import annotations

import logging
import time
from typing import Any, Iterator

import httpx

from ...core.config import Settings
from .auth import build_auth
from .exceptions import JiraAuthError, JiraError, JiraNotFound

log = logging.getLogger(__name__)
RETRY_STATUSES = {429, 500, 502, 503, 504}


class JiraClient:
    def __init__(self, settings: Settings, max_retries: int = 5):
        self.settings = settings
        self.max_retries = max_retries
        self.calls = 0  # counted for metrics
        self._http = httpx.Client(
            base_url=settings.jira_base_url.rstrip("/"),
            auth=build_auth(settings),
            timeout=settings.http_timeout_seconds,
            headers={"Accept": "application/json"},
        )

    def close(self) -> None:
        self._http.close()

    # ---- core request with retry -------------------------------------------------
    def request(self, method: str, path: str, **kwargs: Any) -> Any:
        for attempt in range(self.max_retries + 1):
            self.calls += 1
            try:
                resp = self._http.request(method, path, **kwargs)
            except httpx.TransportError as exc:  # network error or timeout
                if attempt == self.max_retries:
                    raise JiraError(f"{method} {path}: network error {exc!r}") from None
                time.sleep(2 ** attempt)
                continue
            if resp.status_code in RETRY_STATUSES and attempt < self.max_retries:
                wait = float(resp.headers.get("Retry-After", 2 ** attempt))
                log.warning("Jira %s on %s %s; retrying in %.1fs", resp.status_code, method, path, wait)
                time.sleep(wait)
                continue
            return self._handle(resp, method, path)
        raise JiraError(f"{method} {path}: retries exhausted")

    @staticmethod
    def _handle(resp: httpx.Response, method: str, path: str) -> Any:
        if resp.status_code in (401, 403):
            raise JiraAuthError(f"{method} {path}: not authorised ({resp.status_code})", resp.status_code)
        if resp.status_code == 404:
            raise JiraNotFound(f"{method} {path}: not found", 404)
        if resp.status_code >= 400:
            raise JiraError(f"{method} {path}: HTTP {resp.status_code}: {resp.text[:300]}", resp.status_code)
        if resp.status_code == 204 or not resp.content:
            return None
        return resp.json()

    # ---- reads -----------------------------------------------------------------------
    def search(self, jql: str, fields: list[str], page_size: int = 100) -> Iterator[dict]:
        """Yield every issue matching the JQL, following nextPageToken."""
        token: str | None = None
        while True:
            body: dict[str, Any] = {"jql": jql, "fields": fields, "maxResults": page_size}
            if token:
                body["nextPageToken"] = token
            data = self.request("POST", "/rest/api/3/search/jql", json=body)
            yield from data.get("issues", [])
            token = data.get("nextPageToken")
            if not token or data.get("isLast", False):
                return

    def get_issue(self, key: str, fields: list[str]) -> dict:
        return self.request("GET", f"/rest/api/2/issue/{key}", params={"fields": ",".join(fields)})

    def get_comments(self, key: str, page_size: int = 100) -> list[dict]:
        """Return ALL comments of an issue (startAt pagination), oldest first."""
        out: list[dict] = []
        start = 0
        while True:
            data = self.request("GET", f"/rest/api/2/issue/{key}/comment",
                                params={"startAt": start, "maxResults": page_size, "orderBy": "created"})
            batch = data.get("comments", [])
            out.extend(batch)
            start += len(batch)
            if not batch or start >= data.get("total", start):
                return out

    def get_transitions(self, key: str) -> list[dict]:
        return self.request("GET", f"/rest/api/2/issue/{key}/transitions").get("transitions", [])

    # ---- writes (API v2, plain text) ---------------------------------------------------
    def create_issues_bulk(self, issue_updates: list[dict]) -> list[dict]:
        data = self.request("POST", "/rest/api/2/issue/bulk", json={"issueUpdates": issue_updates})
        if data.get("errors"):
            raise JiraError(f"bulk create errors: {data['errors'][:3]}")
        return data["issues"]

    def add_comment(self, key: str, body: str) -> dict:
        return self.request("POST", f"/rest/api/2/issue/{key}/comment", json={"body": body})

    def transition(self, key: str, transition_id: str) -> None:
        self.request("POST", f"/rest/api/2/issue/{key}/transitions", json={"transition": {"id": transition_id}})

    def create_link(self, link_type: str, inward_key: str, outward_key: str) -> None:
        self.request("POST", "/rest/api/2/issueLink", json={
            "type": {"name": link_type},
            "inwardIssue": {"key": inward_key},
            "outwardIssue": {"key": outward_key},
        })
