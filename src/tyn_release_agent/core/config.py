"""Application settings, loaded from environment variables or a local .env file.

Secrets are typed as SecretStr so they are never printed by accident
(str(settings.jira_api_token) shows '**********').
"""
from functools import lru_cache

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Jira
    jira_base_url: str
    jira_email: str
    jira_api_token: SecretStr
    jira_project_key: str = "TYN"
    dataset_label: str = "tyn-release-assessment-v2"
    jira_issue_type: str = "Task"
    jira_link_type: str = "Relates"

    # Model
    llm_base_url: str = "https://openrouter.ai/api/v1"
    llm_api_key: SecretStr | None = None
    llm_model: str | None = None

    # Limits
    max_turns_per_requirement: int = 4
    min_seconds_between_llm_calls: float = 3.2
    http_timeout_seconds: float = 30.0


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
