"""Jira Cloud uses HTTP Basic auth with the account email and an API token."""
import httpx

from ...core.config import Settings


def build_auth(settings: Settings) -> httpx.BasicAuth:
    return httpx.BasicAuth(settings.jira_email, settings.jira_api_token.get_secret_value())
