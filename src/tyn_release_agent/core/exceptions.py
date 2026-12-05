class TynError(Exception):
    """Base error for this application."""


class DatasetValidationError(TynError):
    """The input dataset is malformed; nothing was written to Jira."""


class InvestigationError(TynError):
    """An investigation could not complete (model or tool failure)."""
