from repofind.application.service import SearchService
from repofind.domain.models import Repository, SearchPage, SearchQuery


class FakeGateway:
    max_per_page = 100
    max_results = 1000

    def __init__(self, total: int) -> None:
        self.total = total
        self.calls = []

    def search_page(self, query, page, per_page):
        self.calls.append((page, per_page))
        start = (page - 1) * per_page
        count = max(0, min(per_page, self.total - start))
        items = tuple(Repository(f"o/r{start + i}", "https://github.com/o") for i in range(count))
        return SearchPage(items, self.total)


def test_stops_at_limit():
    gateway = FakeGateway(total=500)
    result = SearchService(gateway).search(SearchQuery("x", limit=250))
    assert len(result.items) == 250
    assert gateway.calls == [(1, 100), (2, 100), (3, 100)]


def test_stops_on_short_page():
    gateway = FakeGateway(total=42)
    result = SearchService(gateway).search(SearchQuery("x", limit=1000))
    assert len(result.items) == 42
    assert len(gateway.calls) == 1


class DroppingGateway(FakeGateway):
    """Like FakeGateway, but drops one malformed item from every page."""

    def search_page(self, query, page, per_page):
        full = super().search_page(query, page, per_page)
        return SearchPage(full.items[1:], full.total_count, received=len(full.items))


def test_dropped_items_do_not_stop_paging():
    gateway = DroppingGateway(total=500)
    result = SearchService(gateway).search(SearchQuery("x", limit=250))
    assert len(result.items) == 250
    assert [page for page, _ in gateway.calls] == [1, 2, 3]


def test_small_limit_uses_small_page():
    gateway = FakeGateway(total=500)
    SearchService(gateway).search(SearchQuery("x", limit=5))
    assert gateway.calls == [(1, 5)]
