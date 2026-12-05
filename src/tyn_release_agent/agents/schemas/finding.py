"""Schema the model must return (re-exported so agents/ owns its contract)."""
from ...domain.entities.models import Finding
from ...tools.jira.submit_findings import SubmitFindings

__all__ = ["Finding", "SubmitFindings"]
