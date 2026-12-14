# repofind

Search public GitHub repositories, or the code inside them, for a keyword. It uses the GitHub Search API and has no third-party dependencies.

## Install

```bash
pip install repofind
```

Requires Python 3.9+.

## Token

The package contains no credentials. Each user supplies their own GitHub token:

1. Create one at https://github.com/settings/tokens. A fine-grained token with no permissions is enough.
2. Set it in your environment:

   ```bash
   export GITHUB_TOKEN=your_token          # macOS / Linux
   $env:GITHUB_TOKEN = "your_token"        # Windows PowerShell
   ```

Without a token, repository search works at about 10 requests per minute. With a token, repository search allows about 30 per minute, and code search allows about 10 per minute. GitHub returns at most 1000 results per query.

## Command line

```bash
repofind "face recognition"
repofind "face recognition" -l python -n 100
repofind "def detect_faces" --code      # needs a token
repofind "fastapi" --json > results.json
repofind "fastapi" --ask-token          # enter the token at a hidden prompt
```

There is no `--token` option, because command-line arguments are saved in shell history.

## Python

```python
from repofind import RepoFinder

finder = RepoFinder()  # reads GITHUB_TOKEN or GH_TOKEN

for repo in finder.search_repositories("face recognition", language="python", limit=50).items:
    print(repo.full_name, repo.url, repo.stars)

for repo in finder.search_code("def detect_faces", limit=20).repositories:
    print(repo.full_name, repo.url)
```

All errors subclass `repofind.RepoFindError`.

## Layout

```
src/repofind/
  domain/          models, validation, errors
  application/     SearchService and the SearchGateway interface
  infrastructure/  GitHub HTTP client, gateway, token handling
  presentation/    RepoFinder API, CLI, output formatting
```

Dependencies point inward. To support another host, add a new `SearchGateway`.

## Security notes

- The token is read at run time. It is masked in `repr`/`str` and is only sent in the `Authorization` header.
- Requests go only to `https://api.github.com`, with TLS verification, and redirects are not followed.
- Requests have timeouts, responses have a size cap, and retries and rate-limit waits are bounded.
- Search input is validated. Terminal output has escape sequences and bidi characters removed. Result links must point to `https://github.com/`.

Use within [GitHub's Terms of Service](https://docs.github.com/en/site-policy/github-terms/github-terms-of-service). Don't use it to collect secrets or personal data from other people's repositories.

## Development

```bash
pip install -e ".[dev]"
pytest
```

## License

MIT. See [LICENSE](https://github.com/Gmak001/repofind/blob/main/LICENSE).
