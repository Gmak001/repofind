from __future__ import annotations

from typing import Optional

from ..application.service import SearchService
from ..domain.models import (
    DEFAULT_LIMIT,
    CodeMatch,
    Repository,
    SearchKind,
    SearchQuery,
    SearchResult,
)
from ..infrastructure.credentials import resolve_token
from ..infrastructure.github_gateway import GitHubSearchGateway
from ..infrastructure.http import GitHubClient, Transport


class RepoFinder:
    """Search public GitHub repositories and code.

    The token comes from ``token`` or the GITHUB_TOKEN / GH_TOKEN environment
    variables. Repository search works without one; code search does not.
    """

    def __init__(
        self,
        token: Optional[str] = None,
        *,
        use_env: bool = True,
        timeout: float = 15.0,
        max_wait: float = 60.0,
        transport: Optional[Transport] = None,
    ) -> None:
        self._client = GitHubClient(
            resolve_token(token, use_env=use_env),
            transport=transport,
            timeout=timeout,
            max_wait=max_wait,
        )
        self._service = SearchService(GitHubSearchGateway(self._client))

    @property
    def authenticated(self) -> bool:
        return self._client.authenticated

    def search_repositories(
        self, keyword: str, *, language: Optional[str] = None, limit: int = DEFAULT_LIMIT
    ) -> SearchResult[Repository]:
        return self._search(keyword, SearchKind.REPOSITORIES, language, limit)

    def search_code(
        self, keyword: str, *, language: Optional[str] = None, limit: int = DEFAULT_LIMIT
    ) -> SearchResult[CodeMatch]:
        return self._search(keyword, SearchKind.CODE, language, limit)

    def _search(
        self, keyword: str, kind: SearchKind, language: Optional[str], limit: int
    ) -> SearchResult:
        query = SearchQuery(keyword=keyword, kind=kind, language=language, limit=limit)
        return self._service.search(query)
