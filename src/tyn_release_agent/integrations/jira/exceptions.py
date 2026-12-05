from ...core.exceptions import TynError


class JiraError(TynError):
    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class JiraAuthError(JiraError):
    pass


class JiraNotFound(JiraError):
    pass
