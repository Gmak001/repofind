import json
from typing import Any, Dict, List, Mapping

import pytest

from repofind.infrastructure.http import HttpResponse


class FakeTransport:
    def __init__(self, responses: List[HttpResponse]) -> None:
        self.responses = list(responses)
        self.requests: List[Dict[str, Any]] = []

    def get(self, url: str, headers: Mapping[str, str], timeout: float) -> HttpResponse:
        self.requests.append({"url": url, "headers": dict(headers)})
        return self.responses.pop(0)


def json_response(status: int, body: Any, headers: Mapping[str, str] = None) -> HttpResponse:
    return HttpResponse(status, dict(headers or {}), json.dumps(body).encode())


def repo_json(i: int) -> Dict[str, Any]:
    return {
        "full_name": f"owner/repo{i}",
        "html_url": f"https://github.com/owner/repo{i}",
        "description": f"Repo {i}",
        "stargazers_count": i,
        "language": "Python",
    }


def page_json(items: List[Dict[str, Any]], total: int) -> Dict[str, Any]:
    return {"total_count": total, "incomplete_results": False, "items": items}


@pytest.fixture(autouse=True)
def no_env_token(monkeypatch):
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)
    monkeypatch.delenv("GH_TOKEN", raising=False)
