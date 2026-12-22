# Contributing

Thanks for considering a contribution to ScamShield. Review may be slow,
but every change is held to the same bar as the code already here.

## Ground rules

- Tests stay offline. The suite must never download model weights or call
  external services, so ML boundaries are stubbed (see
  `tests/conftest.py`).
- Modules should have no import-time side effects. Models and the database
  load in the FastAPI lifespan, not when a module is imported.
- No hacks. Placeholders and stubs do not count as finished work, and we do
  not suppress warnings or skip tests. If a rule fires, fix the cause or
  argue openly why the rule is wrong.
- Timestamps cross the sqlite3 boundary as strings through
  `db.to_sqlite_timestamp`. The default sqlite3 adapters are deprecated.
- Caller numbers are never stored in plaintext. They go through a keyed
  HMAC, and a missing key is a hard 503 rather than a fallback.
- Frontend work follows
  `docs/style-guides/typescript-react-native.md`. Accessibility regressions
  block a release.

## Setup

```bash
uv sync --all-groups          # backend
cd frontend && npm ci         # frontend
```

## Quality gates (all required before a commit)

Backend (from the repo root):

```bash
uv run ruff check src tests && uv run ruff format --check src tests
uv run mypy src
uv run deptry . && uv run vulture src --min-confidence 80
uv run pytest --cov=src
```

Frontend (from `frontend/`):

```bash
npx tsc --noEmit
npx jest
npx knip --no-progress
npx expo-doctor
```

## Commit style

Use conventional commits (`feat:`, `fix:`, `test:`, `docs:`, `chore(deps):`,
`ci:`), with one logical change per commit.

## Security issues

Do not open a public issue. Use GitHub's private security advisory instead.
