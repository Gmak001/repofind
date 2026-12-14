import pytest

from repofind import CodeMatch, InvalidQueryError, Repository, SearchKind, SearchQuery, SearchResult
from repofind.domain.text import sanitize


def test_query_strips_keyword():
    assert SearchQuery("  flask  ").keyword == "flask"


@pytest.mark.parametrize("keyword", ["", "   ", "a" * 257, "bad\x1b[31m", "x\u202ey", 42])
def test_query_rejects_bad_keyword(keyword):
    with pytest.raises(InvalidQueryError):
        SearchQuery(keyword)


@pytest.mark.parametrize("language", ["python", "C++", "C#", "Objective-C", "Jupyter Notebook"])
def test_query_accepts_real_languages(language):
    assert SearchQuery("x", language=language).language == language


@pytest.mark.parametrize("language", ['py" OR x', "", "a" * 51, "py:thon"])
def test_query_rejects_bad_language(language):
    with pytest.raises(InvalidQueryError):
        SearchQuery("x", language=language)


@pytest.mark.parametrize("limit", [0, 1001, True, "10"])
def test_query_rejects_bad_limit(limit):
    with pytest.raises(InvalidQueryError):
        SearchQuery("x", limit=limit)


def test_repositories_deduplicates_code_matches():
    repo = Repository("o/r", "https://github.com/o/r")
    other = Repository("o/s", "https://github.com/o/s")
    items = (
        CodeMatch(repo, "a.py", "https://github.com/o/r/a.py"),
        CodeMatch(repo, "b.py", "https://github.com/o/r/b.py"),
        CodeMatch(other, "c.py", "https://github.com/o/s/c.py"),
    )
    result = SearchResult(SearchQuery("x", kind=SearchKind.CODE), items, 3)
    assert [r.full_name for r in result.repositories] == ["o/r", "o/s"]


def test_sanitize_removes_terminal_escapes_and_bidi():
    assert sanitize("ok\x1b[2J\u202egone\nline") == "ok[2Jgone line"


def test_sanitize_truncates():
    assert sanitize("abcdefghij", max_length=6) == "abc..."
