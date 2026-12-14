"""Search public GitHub repositories and code for a keyword."""

from ._version import __version__
from .domain.errors import (
    AuthenticationError,
    AuthenticationRequiredError,
    GitHubAPIError,
    RepoFindError,
    InvalidQueryError,
    InvalidTokenError,
    NetworkError,
    RateLimitError,
)
from .domain.models import CodeMatch, Repository, SearchKind, SearchQuery, SearchResult
from .presentation.api import RepoFinder

__all__ = [
    "__version__",
    "RepoFinder",
    "Repository",
    "CodeMatch",
    "SearchKind",
    "SearchQuery",
    "SearchResult",
    "RepoFindError",
    "InvalidQueryError",
    "InvalidTokenError",
    "AuthenticationError",
    "AuthenticationRequiredError",
    "RateLimitError",
    "GitHubAPIError",
    "NetworkError",
]
