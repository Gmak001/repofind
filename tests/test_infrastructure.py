import pytest

from repofind import (
    AuthenticationError,
    AuthenticationRequiredError,
    GitHubAPIError,
    InvalidQueryError,
    InvalidTokenError,
    RateLimitError,
    SearchKind,
    SearchQuery,
)
from repofind.infrastructure.credentials import Token, resolve_token
from repofind.infrastructure.github_gateway import GitHubSearchGateway, build_search_qualifiers
from repofind.infrastructure.http import GitHubClient, HttpResponse, UrllibTransport

from conftest import FakeTransport, json_response, page_json, repo_json

TOKEN = "ghp_secretvalue123"


def make_client(responses, token=TOKEN, **kwargs):
    transport = FakeTransport(responses)
    sleeps = []
    client = GitHubClient(
        Token(token) if token else None,
        transport=transport,
        sleep=sleeps.append,
        clock=lambda: 1000.0,
        **kwargs,
    )
    return client, transport, sleeps




def test_token_is_masked():
    token = Token(TOKEN)
    assert TOKEN not in repr(token) and TOKEN not in str(token)
    assert token.reveal() == TOKEN


@pytest.mark.parametrize("value", ["", "abc\r\nX-Evil: 1", "has space", "x" * 513, "t\u00f6k"])
def test_token_rejects_malformed(value):
    with pytest.raises(InvalidTokenError):
        Token(value)


def test_resolve_token_order(monkeypatch):
    assert resolve_token() is None
    monkeypatch.setenv("GH_TOKEN", "gh")
    assert resolve_token().reveal() == "gh"
    monkeypatch.setenv("GITHUB_TOKEN", "github")
    assert resolve_token().reveal() == "github"
    assert resolve_token("explicit").reveal() == "explicit"
    assert resolve_token(use_env=False) is None




def test_token_sent_in_header_not_url():
    client, transport, _ = make_client([json_response(200, page_json([], 0))])
    client.get_json("/search/repositories", {"q": "x y&z=1"})
    request = transport.requests[0]
    assert request["headers"]["Authorization"] == f"Bearer {TOKEN}"
    assert TOKEN not in request["url"]
    assert request["url"] == "https://api.github.com/search/repositories?q=x+y%26z%3D1"


def test_no_auth_header_without_token():
    client, transport, _ = make_client([json_response(200, {})], token=None)
    client.get_json("/search/repositories", {"q": "x"})
    assert "Authorization" not in transport.requests[0]["headers"]


def test_transport_refuses_foreign_hosts():
    with pytest.raises(ValueError):
        UrllibTransport().get("https://evil.example/x", {}, 1)


def test_waits_on_rate_limit_then_succeeds():
    limited = json_response(403, {"message": "rate limit"}, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "1010"})
    client, _, sleeps = make_client([limited, json_response(200, {"ok": True})])
    assert client.get_json("/search/repositories", {}) == {"ok": True}
    assert sleeps == [11.0]


def test_retry_after_header():
    limited = json_response(429, {}, {"retry-after": "5"})
    client, _, sleeps = make_client([limited, json_response(200, {})])
    client.get_json("/search/repositories", {})
    assert sleeps == [5.0]


def test_rate_limit_error_when_wait_too_long():
    limited = json_response(403, {}, {"x-ratelimit-remaining": "0", "x-ratelimit-reset": "5000"})
    client, _, sleeps = make_client([limited], max_wait=60)
    with pytest.raises(RateLimitError) as exc:
        client.get_json("/search/repositories", {})
    assert sleeps == [] and exc.value.retry_after == 4001.0


def test_retries_server_errors_with_backoff():
    client, _, sleeps = make_client([json_response(502, {}), json_response(503, {}), json_response(200, {})])
    client.get_json("/search/repositories", {})
    assert sleeps == [1, 2]


@pytest.mark.parametrize(
    "status, error",
    [(401, AuthenticationError), (403, GitHubAPIError), (422, InvalidQueryError), (404, GitHubAPIError)],
)
def test_maps_http_errors(status, error):
    client, _, _ = make_client([json_response(status, {"message": "nope"})])
    with pytest.raises(error):
        client.get_json("/search/repositories", {})


def test_error_message_never_contains_token():
    client, _, _ = make_client([json_response(401, {"message": "Bad credentials"})])
    with pytest.raises(AuthenticationError) as exc:
        client.get_json("/search/repositories", {})
    assert TOKEN not in str(exc.value)


def test_invalid_json():
    client, _, _ = make_client([HttpResponse(200, {}, b"<html>")])
    with pytest.raises(GitHubAPIError):
        client.get_json("/search/repositories", {})




def test_qualifiers():
    assert build_search_qualifiers(SearchQuery("cli tool", language="Python")) == "cli tool language:Python"
    assert (
        build_search_qualifiers(SearchQuery("nb", language="Jupyter Notebook"))
        == 'nb language:"Jupyter Notebook"'
    )


def test_gateway_maps_repositories_and_skips_malformed():
    items = [
        repo_json(1),
        {"full_name": "evil/x", "html_url": "https://evil.example/x"},
        {"html_url": "https://github.com/no/name"},
        "not a dict",
    ]
    client, _, _ = make_client([json_response(200, page_json(items, 4))])
    page = GitHubSearchGateway(client).search_page(SearchQuery("x"), 1, 10)
    assert [r.full_name for r in page.items] == ["owner/repo1"]
    assert page.items[0].stars == 1 and page.total_count == 4
    assert page.received_count == 4


def test_gateway_maps_code_matches():
    item = {"path": "src/a.py", "html_url": "https://github.com/owner/repo1/blob/main/src/a.py", "repository": repo_json(1)}
    client, _, _ = make_client([json_response(200, page_json([item], 1))])
    page = GitHubSearchGateway(client).search_page(SearchQuery("x", kind=SearchKind.CODE), 1, 10)
    assert page.items[0].path == "src/a.py"
    assert page.items[0].repository.full_name == "owner/repo1"


def test_code_search_requires_token():
    client, transport, _ = make_client([], token=None)
    with pytest.raises(AuthenticationRequiredError):
        GitHubSearchGateway(client).search_page(SearchQuery("x", kind=SearchKind.CODE), 1, 10)
    assert transport.requests == []


def test_gateway_rejects_missing_items():
    client, _, _ = make_client([json_response(200, {"total_count": 1})])
    with pytest.raises(GitHubAPIError):
        GitHubSearchGateway(client).search_page(SearchQuery("x"), 1, 10)
