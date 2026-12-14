from __future__ import annotations

from typing import Any, Protocol

from ..domain.models import SearchPage, SearchQuery


class SearchGateway(Protocol):
    max_per_page: int
    max_results: int

    def search_page(self, query: SearchQuery, page: int, per_page: int) -> SearchPage[Any]:
        ...
