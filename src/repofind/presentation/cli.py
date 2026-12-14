from __future__ import annotations

import argparse
import getpass
import sys
from typing import List, Optional

from .._version import __version__
from ..domain.errors import RepoFindError
from ..domain.models import DEFAULT_LIMIT, MAX_RESULTS
from .api import RepoFinder
from .formatters import summary, to_json, to_text


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="repofind",
        description="Search public GitHub repositories for a keyword.",
        epilog="Set GITHUB_TOKEN (or GH_TOKEN) to authenticate, or use --ask-token.",
    )
    parser.add_argument("keyword", help="text to search for; GitHub search syntax is allowed")
    parser.add_argument("-c", "--code", action="store_true", help="search inside files (needs a token)")
    parser.add_argument("-l", "--language", help='only this language, e.g. python or "C++"')
    parser.add_argument(
        "-n", "--limit", type=int, default=DEFAULT_LIMIT,
        help=f"maximum results, 1-{MAX_RESULTS} (default {DEFAULT_LIMIT})",
    )
    parser.add_argument("--json", action="store_true", help="print JSON")
    parser.add_argument("--ask-token", action="store_true", help="prompt for a token without echoing it")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    return parser


def main(argv: Optional[List[str]] = None) -> int:
    # Repository descriptions can contain characters a Windows console can't encode.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    args = build_parser().parse_args(argv)
    try:
        token = getpass.getpass("GitHub token: ") if args.ask_token else None
        finder = RepoFinder(token=token)
        if not finder.authenticated and not args.code:
            print("No GITHUB_TOKEN set; using the lower anonymous rate limit.", file=sys.stderr)
        search = finder.search_code if args.code else finder.search_repositories
        result = search(args.keyword, language=args.language, limit=args.limit)
    except RepoFindError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130

    if args.json:
        print(to_json(result))
    else:
        if result.items:
            print(to_text(result))
        print(summary(result), file=sys.stderr)
    return 0
