from __future__ import annotations

import json
from typing import Any, Dict, List

from ..domain.models import CodeMatch, Repository, SearchKind, SearchResult
from ..domain.text import sanitize

_DESCRIPTION_WIDTH = 100


def to_json(result: SearchResult) -> str:
    items = [
        {"repository": _repo_dict(item.repository), "path": item.path, "url": item.url}
        if isinstance(item, CodeMatch)
        else _repo_dict(item)
        for item in result.items
    ]
    payload = {
        "query": result.query.keyword,
        "kind": result.query.kind.value,
        "total_count": result.total_count,
        "incomplete": result.incomplete,
        "items": items,
    }
    return json.dumps(payload, indent=2)


def to_text(result: SearchResult) -> str:
    files_by_repo: Dict[str, List[CodeMatch]] = {}
    for item in result.items:
        if isinstance(item, CodeMatch):
            files_by_repo.setdefault(item.repository.full_name, []).append(item)

    lines: List[str] = []
    for repo in result.repositories:
        lines.append(_repo_line(repo))
        lines.append(f"    {sanitize(repo.url)}")
        if repo.description:
            lines.append(f"    {sanitize(repo.description, _DESCRIPTION_WIDTH)}")
        for match in files_by_repo.get(repo.full_name, []):
            lines.append(f"    - {sanitize(match.path)}  {sanitize(match.url)}")
    return "\n".join(lines)


def summary(result: SearchResult) -> str:
    noun = "files" if result.query.kind is SearchKind.CODE else "repositories"
    text = f"Showing {len(result.items)} of {result.total_count} matching {noun}."
    if result.incomplete:
        text += " GitHub timed out, so results may be incomplete."
    return text


def _repo_dict(repo: Repository) -> Dict[str, Any]:
    return {
        "name": repo.full_name,
        "url": repo.url,
        "description": repo.description,
        "stars": repo.stars,
        "language": repo.language,
    }


def _repo_line(repo: Repository) -> str:
    line = sanitize(repo.full_name)
    if repo.stars is not None:
        line += f"  {repo.stars} stars"
    if repo.language:
        line += f"  [{sanitize(repo.language)}]"
    return line
