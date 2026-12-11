# AGENTS.md

## Linting

- Follow the conventions of the existing code: `custom_components/<domain>/`
  layout, ruff line-length 88, lint select E,F,I,N,W,UP.
- Before committing, this must exit 0:

```bash
uv sync --extra dev
.venv/bin/ruff check custom_components tests
.venv/bin/ruff format --check custom_components tests
```

(`uv run` may resolve to pyenv shims on this machine; use `.venv/bin/`.)

## Tests

- All tests must pass: `.venv/bin/python -m pytest tests/`.
- Fixtures in `tests/fixtures/` are real page snapshots from the live site;
  do not hand-edit them — replace them with fresh snapshots instead.

## Git

- Never run `git push` — the repository owner pushes from the host.
