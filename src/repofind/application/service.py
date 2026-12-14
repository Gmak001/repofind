from __future__ import annotations

from typing import Any, List

from ..domain.models import SearchQuery, SearchResult
from .ports import SearchGateway


class SearchService:
    def __init__(self, gateway: SearchGateway) -> None:
        self._gateway = gateway

    def search(self, query: SearchQuery) -> SearchResult[Any]:
        limit = min(query.limit, self._gateway.max_results)
        per_page = min(limit, self._gateway.max_per_page)
        items: List[Any] = []
        total_count = 0
        incomplete = False
        page = 1

        while len(items) < limit:
            result = self._gateway.search_page(query, page, per_page)
            total_count = result.total_count
            incomplete = incomplete or result.incomplete
            items.extend(result.items)

            # Count what GitHub sent, not what survived filtering: a page with a
            # malformed item dropped is still a full page and more may follow.
            if result.received_count < per_page or page * per_page >= self._gateway.max_results:
                break
            page += 1

        return SearchResult(query, tuple(items[:limit]), total_count, incomplete)
