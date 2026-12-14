from __future__ import annotations

from typing import Optional


class RepoFindError(Exception):
    """Base class for all errors raised by repofind."""


class InvalidQueryError(RepoFindError, ValueError):
    pass


class InvalidTokenError(RepoFindError, ValueError):
    pass


class AuthenticationRequiredError(RepoFindError):
    """The operation (code search) needs a token."""


class AuthenticationError(RepoFindError):
    """GitHub rejected the token."""


class RateLimitError(RepoFindError):
    def __init__(self, message: str, retry_after: Optional[float] = None) -> None:
        super().__init__(message)
        self.retry_after = retry_after


class GitHubAPIError(RepoFindError):
    def __init__(self, message: str, status: Optional[int] = None) -> None:
        super().__init__(message)
        self.status = status


class NetworkError(RepoFindError):
    pass
