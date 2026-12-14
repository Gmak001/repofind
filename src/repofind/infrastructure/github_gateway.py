from __future__ import annotations

import logging
from typing import Any, Callable, Dict, Optional

from ..domain.errors import AuthenticationRequiredError, GitHubAPIError
from ..domain.models import (
    MAX_RESULTS,
    CodeMatch,
    Repository,
    SearchKind,
    SearchPage,
    SearchQuery,
)
from .http import GitHubClient

logger = logging.getLogger(__name__)

_GITHUB_WEB = "https://github.com/"
_ENDPOINTS = {
    SearchKind.REPOSITORIES: "/search/repositories",
    SearchKind.CODE: "/search/code",
}


class GitHubSearchGateway:
    max_per_page = 100
    max_results = MAX_RESULTS

    def __init__(self, client: GitHubClient) -> None:
        self._client = client

    def search_page(self, query: SearchQuery, page: int, per_page: int) -> SearchPage[Any]:
        if query.kind is SearchKind.CODE and not self._client.authenticated:
            raise AuthenticationRequiredError(
                "Code search needs a GitHub token. Set the GITHUB_TOKEN environment variable."
            )
        params = {"q": build_search_qualifiers(query), "per_page": per_page, "page": page}
        data = self._client.get_json(_ENDPOINTS[query.kind], params)

        raw_items = data.get("items")
        if not isinstance(raw_items, list):
            raise GitHubAPIError("GitHub response is missing the result list.")
        mapper = _MAPPERS[query.kind]
        items = tuple(item for item in map(mapper, raw_items) if item is not None)
        if len(items) < len(raw_items):
            logger.debug("Skipped %d malformed result(s).", len(raw_items) - len(items))

        return SearchPage(
            items=items,
            total_count=_int(data.get("total_count")) or 0,
            incomplete=bool(data.get("incomplete_results", False)),
            received=len(raw_items),
        )


def build_search_qualifiers(query: SearchQuery) -> str:
    if not query.language:
        return query.keyword
    language = query.language
    qualifier = f'language:"{language}"' if " " in language else f"language:{language}"
    return f"{query.keyword} {qualifier}"


# Mappers return None for items that are malformed or link outside github.com.


def map_repository(data: Any) -> Optional[Repository]:
    if not isinstance(data, dict):
        return None
    full_name = _str(data, "full_name")
    url = _github_url(data, "html_url")
    if not full_name or not url:
        return None
    return Repository(
        full_name=full_name,
        url=url,
        description=_str(data, "description"),
        stars=_int(data.get("stargazers_count")),
        language=_str(data, "language"),
    )


def map_code_match(data: Any) -> Optional[CodeMatch]:
    if not isinstance(data, dict):
        return None
    repository = map_repository(data.get("repository"))
    path = _str(data, "path")
    url = _github_url(data, "html_url")
    if not repository or not path or not url:
        return None
    return CodeMatch(repository=repository, path=path, url=url)


_MAPPERS: Dict[SearchKind, Callable[[Any], Any]] = {
    SearchKind.REPOSITORIES: map_repository,
    SearchKind.CODE: map_code_match,
}


def _str(data: Dict[str, Any], key: str) -> Optional[str]:
    value = data.get(key)
    return value if isinstance(value, str) and value else None


def _github_url(data: Dict[str, Any], key: str) -> Optional[str]:
    url = _str(data, key)
    return url if url and url.startswith(_GITHUB_WEB) else None


def _int(value: Any) -> Optional[int]:
    return value if isinstance(value, int) and not isinstance(value, bool) else None
