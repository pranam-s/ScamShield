# Python style guide: ScamShield

Conventions in this guide are enforced by the toolchain. Anything marked
"enforced" is checked by ruff or mypy in CI (`.github/workflows/ci.yml`).

## Tooling

| Concern | Tool | Config |
|---|---|---|
| Lint | `ruff check` | `pyproject.toml → [tool.ruff.lint]` |
| Format | `ruff format` | line length 100 |
| Types | `mypy src` | `[tool.mypy]`, third-party ML libs ignored |
| Tests | `pytest` | `pythonpath = ["src"]`, tests in `tests/` |
| Deps | `uv` | locked in `uv.lock`, committed |

## Formatting

* 100-character lines (ruff format decides final wrapping, and E501 is
  ignored in favour of the formatter's judgement).
* Double quotes, trailing commas, LF endings.
* Two blank lines between top-level definitions, one between methods.

## Naming

* `snake_case` for functions, variables and modules, `PascalCase` for
  classes, and `UPPER_SNAKE_CASE` for module constants.
* Booleans read as predicates: `is_loaded`, `has_feedback`.
* Put constants shared across modules in `src/config.py` instead of
  re-declaring them locally. That duplication has caused bugs here before.

## Imports

* Order (ruff isort enforced): `__future__` → stdlib → third-party →
  first-party (`config`, `db`, `predict`, …) → local `from` imports.
* No wildcard imports, and no unused imports (F401 enforced).
* Lazy imports are allowed only to keep ML frameworks out of import time
  (e.g. `from transformers import …` inside `load_model()` or
  `get_tokenizer()`). Add a comment when the reason is not obvious.

## Typing

* Every new or edited function gets full annotations (`-> None` included).
  Put `from __future__ import annotations` at the top of every module.
* Use `X | None` rather than `Optional[X]`, and `list[str]` rather than
  `List[str]` (UP rules).
* mypy must stay clean without blanket `# type: ignore` comments. Prefer
  precise stubs in tests over silencing errors.

## Error handling

* Define and raise specific exceptions (`TranscriptionError`,
  `PredictionError`) instead of bare `Exception`.
* Always use `raise … from exc` when wrapping (bugbear B904-style hygiene).
* Validate inputs early. Map user errors to 4xx and dependency failures to
  502/503. Never include internal exception text in HTTP responses: log the
  detail and return a generic message.
* No silent `except: pass`.

## Logging vs printing

* Library modules in `src/` use `logging`
  (`logger = logging.getLogger(__name__)`). `print` is reserved for CLI
  entry points. Log levels: DEBUG for per-request probabilities, INFO for
  lifecycle events, WARNING for fallbacks such as the untrained base model.

## FastAPI conventions

* Endpoints doing blocking work (inference, STT, DB) are `def`, not
  `async def`. FastAPI runs them in the threadpool, which keeps the event
  loop responsive.
* Request/response shapes use pydantic models or typed `Body()` params.
* Shared mutable state is guarded by a lock and owned by the module that
  created it.

## Testing

* Tests are offline. Stub every network and ML boundary
  (`tests/conftest.py` fakes, plus a `sys.modules` stub for transformers
  5.x).
* One behaviour per test, named `test_<unit>_<scenario>`.
* Use `tmp_path` for filesystem work and `monkeypatch` for config overrides.
  Never write into the repo during tests.
* Coverage gate: core modules (`predict`, `backend`, `dataset_setup`, `db`,
  `config`) need at least 90 % lines. Exemptions require written
  justification in `EVALUATION.md` (see the train.py entry).

## Git

* Conventional commits: `feat:`, `fix:`, `test:`, `ci:`, `docs:`,
  `chore:`. Use imperative mood, and let the body explain why.
* One logical change per commit. The repo must be green at every commit.
* Never commit `.venv`/venv dirs, model weights, `*.db`, or caches (all
  gitignored, and this repo has been burned before, see docs/AUDIT.md).
