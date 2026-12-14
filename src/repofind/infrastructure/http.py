from __future__ import annotations

import json
import logging
import socket
import ssl
import time
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any, Callable, Dict, Mapping, Optional, Protocol, Union
from urllib.parse import urlencode

from .._version import __version__
from ..domain.errors import (
    AuthenticationError,
    GitHubAPIError,
    InvalidQueryError,
    NetworkError,
    RateLimitError,
)
from .credentials import Token

logger = logging.getLogger(__name__)

API_BASE_URL = "https://api.github.com"
API_VERSION = "2022-11-28"
USER_AGENT = f"repofind/{__version__}"
DEFAULT_TIMEOUT = 15.0
MAX_RESPONSE_BYTES = 10 * 1024 * 1024
_MAX_ERROR_MESSAGE = 300


@dataclass(frozen=True)
class HttpResponse:
    status: int
    headers: Mapping[str, str]  # lower-case keys
    body: bytes


class Transport(Protocol):
    def get(self, url: str, headers: Mapping[str, str], timeout: float) -> HttpResponse:
        ...


class _RejectRedirects(urllib.request.HTTPRedirectHandler):
    # urllib keeps the Authorization header when following a redirect,
    # which could send the token to another host.
    def redirect_request(self, *args: Any, **kwargs: Any) -> None:
        return None


class UrllibTransport:
    def __init__(self) -> None:
        self._opener = urllib.request.build_opener(
            urllib.request.HTTPSHandler(context=ssl.create_default_context()),
            _RejectRedirects(),
        )

    def get(self, url: str, headers: Mapping[str, str], timeout: float) -> HttpResponse:
        if not url.startswith(API_BASE_URL + "/"):
            raise ValueError("Refusing to request a URL outside the GitHub API.")
        request = urllib.request.Request(url, headers=dict(headers), method="GET")
        try:
            with self._opener.open(request, timeout=timeout) as response:
                return HttpResponse(response.status, _lower(response.headers), _read(response))
        except urllib.error.HTTPError as error:
            try:
                return HttpResponse(error.code, _lower(error.headers), _read(error))
            finally:
                error.close()
        except (urllib.error.URLError, socket.timeout, ssl.SSLError, OSError) as error:
            reason = getattr(error, "reason", error)
            raise NetworkError(f"Could not reach GitHub: {reason}") from None


def _lower(headers: Any) -> Dict[str, str]:
    return {k.lower(): v for k, v in headers.items()} if headers else {}


def _read(stream: Any) -> bytes:
    body = stream.read(MAX_RESPONSE_BYTES + 1)
    if len(body) > MAX_RESPONSE_BYTES:
        raise GitHubAPIError("Response from GitHub exceeded the size limit.")
    return body


class GitHubClient:
    def __init__(
        self,
        token: Optional[Token] = None,
        *,
        transport: Optional[Transport] = None,
        timeout: float = DEFAULT_TIMEOUT,
        max_retries: int = 3,
        max_wait: float = 60.0,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self._token = token
        self._transport = transport or UrllibTransport()
        self._timeout = timeout
        self._max_retries = max_retries
        self._max_wait = max_wait
        self._sleep = sleep
        self._clock = clock

    @property
    def authenticated(self) -> bool:
        return self._token is not None

    def get_json(self, path: str, params: Mapping[str, Union[str, int]]) -> Dict[str, Any]:
        url = f"{API_BASE_URL}{path}?{urlencode(params)}"
        attempt = 0
        while True:
            response = self._transport.get(url, self._headers(), self._timeout)
            if response.status == 200:
                return _decode(response)

            can_retry = attempt < self._max_retries
            wait = self._rate_limit_wait(response)
            if wait is not None:
                if not can_retry or wait > self._max_wait:
                    raise RateLimitError(_rate_limit_message(self.authenticated, wait), wait)
                logger.info("GitHub rate limit hit; waiting %.0fs", wait)
            elif response.status >= 500 and can_retry:
                wait = float(2**attempt)
            else:
                raise _error_for(response)

            self._sleep(wait)
            attempt += 1

    def _headers(self) -> Dict[str, str]:
        headers = {
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": API_VERSION,
            "User-Agent": USER_AGENT,
        }
        if self._token is not None:
            headers["Authorization"] = f"Bearer {self._token.reveal()}"
        return headers

    def _rate_limit_wait(self, response: HttpResponse) -> Optional[float]:
        """Seconds to wait if this is a rate-limit response, otherwise None."""
        if response.status not in (403, 429):
            return None
        retry_after = response.headers.get("retry-after", "")
        if retry_after.isdigit():
            return float(retry_after)
        if response.headers.get("x-ratelimit-remaining") == "0":
            reset = response.headers.get("x-ratelimit-reset", "")
            if reset.isdigit():
                return max(0.0, float(reset) - self._clock()) + 1.0
            return 60.0
        return None


def _decode(response: HttpResponse) -> Dict[str, Any]:
    try:
        data = json.loads(response.body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise GitHubAPIError("GitHub returned invalid JSON.", response.status) from None
    if not isinstance(data, dict):
        raise GitHubAPIError("GitHub returned an unexpected response.", response.status)
    return data


def _api_message(response: HttpResponse) -> str:
    try:
        message = json.loads(response.body.decode("utf-8")).get("message", "")
    except (UnicodeDecodeError, ValueError, AttributeError):
        message = ""
    return str(message)[:_MAX_ERROR_MESSAGE]


def _rate_limit_message(authenticated: bool, wait: float) -> str:
    hint = "" if authenticated else " Set GITHUB_TOKEN for a higher limit."
    return f"GitHub rate limit reached; try again in about {int(wait)}s.{hint}"


def _error_for(response: HttpResponse) -> Exception:
    message = _api_message(response)
    if response.status == 401:
        return AuthenticationError("GitHub rejected the token. Check it is valid and not expired.")
    if response.status == 422:
        return InvalidQueryError(f"GitHub rejected the search query: {message}")
    return GitHubAPIError(f"GitHub API error {response.status}: {message}", response.status)
