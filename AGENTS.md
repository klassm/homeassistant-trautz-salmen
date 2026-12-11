# Agent rules

- Follow the conventions of the existing code: `custom_components/<domain>/`
  layout, ruff line-length 88, lint select E,F,I,N,W,UP.
- Before committing run `ruff check --fix` and `ruff format` on everything
  you touched (use `uv run ruff ...`).
- All tests must pass: `uv run pytest tests/`.
- Fixtures in `tests/fixtures/` are real page snapshots from the live site;
  do not hand-edit them — replace them with fresh snapshots instead.
- Never run `git push` — the repository owner pushes from the host.
