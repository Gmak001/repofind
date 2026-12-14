from __future__ import annotations

import re
from dataclasses import dataclass
from enum import Enum
from typing import Dict, Generic, Optional, Tuple, TypeVar

from .errors import InvalidQueryError
from .text import contains_unsafe_chars

MAX_KEYWORD_LENGTH = 256  # GitHub's limit
MAX_RESULTS = 1000  # GitHub returns at most 1000 results per search
DEFAULT_LIMIT = 30

# Allows names like "C++", "C#", "Objective-C" and "Jupyter Notebook".
_LANGUAGE_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9 +#._-]{0,49}$")


class SearchKind(str, Enum):
    REPOSITORIES = "repositories"
    CODE = "code"


@dataclass(frozen=True)
class SearchQuery:
    keyword: str
    kind: SearchKind = SearchKind.REPOSITORIES
    language: Optional[str] = None
    limit: int = DEFAULT_LIMIT

    def __post_init__(self) -> None:
        object.__setattr__(self, "keyword", _validate_keyword(self.keyword))
        object.__setattr__(self, "kind", SearchKind(self.kind))
        object.__setattr__(self, "language", _validate_language(self.language))
        _validate_limit(self.limit)


def _validate_keyword(keyword: object) -> str:
    if not isinstance(keyword, str) or not keyword.strip():
        raise InvalidQueryError("Keyword must be a non-empty string.")
    keyword = keyword.strip()
    if len(keyword) > MAX_KEYWORD_LENGTH:
        raise InvalidQueryError(f"Keyword must be at most {MAX_KEYWORD_LENGTH} characters.")
    if contains_unsafe_chars(keyword):
        raise InvalidQueryError("Keyword contains control or invisible characters.")
    return keyword


def _validate_language(language: object) -> Optional[str]:
    if language is None:
        return None
    if not isinstance(language, str) or not _LANGUAGE_PATTERN.match(language.strip()):
        raise InvalidQueryError("Language must be 1-50 letters, digits, spaces or + # . _ -")
    return language.strip()


def _validate_limit(limit: object) -> None:
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= MAX_RESULTS:
        raise InvalidQueryError(f"Limit must be a whole number from 1 to {MAX_RESULTS}.")


@dataclass(frozen=True)
class Repository:
    full_name: str
    url: str
    description: Optional[str] = None
    stars: Optional[int] = None
    language: Optional[str] = None


@dataclass(frozen=True)
class CodeMatch:
    repository: Repository
    path: str
    url: str


Item = TypeVar("Item", Repository, CodeMatch)


@dataclass(frozen=True)
class SearchPage(Generic[Item]):
    items: Tuple[Item, ...]
    total_count: int
    incomplete: bool = False
    # How many items GitHub sent, before malformed ones were dropped.
    # None means nothing was dropped, so it equals len(items).
    received: Optional[int] = None

    @property
    def received_count(self) -> int:
        return len(self.items) if self.received is None else self.received


@dataclass(frozen=True)
class SearchResult(Generic[Item]):
    query: SearchQuery
    items: Tuple[Item, ...]
    total_count: int
    incomplete: bool = False

    @property
    def repositories(self) -> Tuple[Repository, ...]:
        """Unique repositories in result order. Code matches are grouped by repository."""
        unique: Dict[str, Repository] = {}
        for item in self.items:
            repo = item.repository if isinstance(item, CodeMatch) else item
            unique.setdefault(repo.full_name, repo)
        return tuple(unique.values())
