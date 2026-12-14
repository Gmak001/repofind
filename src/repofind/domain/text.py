from __future__ import annotations

import unicodedata

# Cc: control characters such as ESC (terminal escape sequences).
# Cf: format characters such as bidi overrides and zero-width spaces.
_UNSAFE_CATEGORIES = frozenset({"Cc", "Cf"})


def _is_unsafe(ch: str) -> bool:
    return unicodedata.category(ch) in _UNSAFE_CATEGORIES


def contains_unsafe_chars(text: str) -> bool:
    return any(_is_unsafe(ch) for ch in text)


def sanitize(text: str, max_length: int = 0) -> str:
    """Strip unsafe characters, collapse whitespace and optionally truncate."""
    kept = "".join(ch for ch in text if ch.isspace() or not _is_unsafe(ch))
    cleaned = " ".join(kept.split())
    if max_length and len(cleaned) > max_length:
        cleaned = cleaned[: max_length - 3].rstrip() + "..."
    return cleaned
