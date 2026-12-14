import json

import pytest

from repofind import RepoFinder
from repofind.presentation import cli

from conftest import FakeTransport, json_response, page_json, repo_json


@pytest.fixture
def fake_github(monkeypatch):
    transport = FakeTransport([])
    original_init = RepoFinder.__init__

    def init(self, token=None, **kwargs):
        original_init(self, token, transport=transport, **kwargs)

    monkeypatch.setattr(RepoFinder, "__init__", init)
    return transport


def test_prints_repositories(fake_github, capsys):
    fake_github.responses.append(json_response(200, page_json([repo_json(1), repo_json(2)], 2)))
    assert cli.main(["flask"]) == 0
    out, err = capsys.readouterr()
    assert "owner/repo1  1 stars  [Python]" in out
    assert "https://github.com/owner/repo2" in out
    assert "Showing 2 of 2" in err
    assert "No GITHUB_TOKEN" in err


def test_json_output(fake_github, capsys):
    fake_github.responses.append(json_response(200, page_json([repo_json(1)], 1)))
    assert cli.main(["flask", "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["items"][0]["url"] == "https://github.com/owner/repo1"


def test_output_is_sanitized(fake_github, capsys):
    evil = dict(repo_json(1), description="\x1b]0;pwned\x07hello\u202e")
    fake_github.responses.append(json_response(200, page_json([evil], 1)))
    cli.main(["x"])
    out = capsys.readouterr().out
    assert "\x1b" not in out and "\u202e" not in out and "hello" in out


def test_code_without_token_fails_cleanly(fake_github, capsys):
    assert cli.main(["x", "--code"]) == 1
    assert "needs a GitHub token" in capsys.readouterr().err


def test_invalid_limit(capsys):
    assert cli.main(["x", "-n", "5000"]) == 1
    assert "Limit must be" in capsys.readouterr().err


def test_token_flag_does_not_exist():
    with pytest.raises(SystemExit):
        cli.main(["x", "--token", "abc"])
