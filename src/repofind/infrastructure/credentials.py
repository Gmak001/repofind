from __future__ import annotations

import os
from typing import Optional

from ..domain.errors import InvalidTokenError

TOKEN_ENV_VARS = ("GITHUB_TOKEN", "GH_TOKEN")
_MAX_TOKEN_LENGTH = 512


class Token:
    """Holds a secret and masks it in repr() and str(), so it never shows up in logs."""

    __slots__ = ("_value",)

    def __init__(self, value: str) -> None:
        value = value.strip() if isinstance(value, str) else ""
        if not value:
            raise InvalidTokenError("Token is empty.")
        if len(value) > _MAX_TOKEN_LENGTH:
            raise InvalidTokenError("Token is too long.")
        # Printable ASCII only. This also rules out CR/LF header injection.
        if not all(33 <= ord(ch) <= 126 for ch in value):
            raise InvalidTokenError("Token contains invalid characters.")
        self._value = value

    def reveal(self) -> str:
        return self._value

    def __repr__(self) -> str:
        return "Token('********')"

    __str__ = __repr__


def resolve_token(explicit: Optional[str] = None, *, use_env: bool = True) -> Optional[Token]:
    if explicit is not None:
        return Token(explicit)
    if use_env:
        for name in TOKEN_ENV_VARS:
            value = os.environ.get(name, "").strip()
            if value:
                return Token(value)
    return None
