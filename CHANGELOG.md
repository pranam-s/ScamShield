# Changelog

All notable changes to ScamShield, newest first. Dates come from the commit
history. The prototype was built in 2025-02 and hardened in 2026-09.

## 2026-12-23 (backend modernization, v0.2.0)

### Added

- Optional API-key authentication (AUDIT #20). When `SCAMSHIELD_API_KEY` is
  set, every application endpoint except `/health/` requires the `X-API-Key`
  header, compared in constant time, with 401 on missing or wrong values.
  Unset or blank keeps the prototype open. `tests/test_auth.py` covers it.
  The frontend does not send a key yet.
- `accelerate>=1.16.0` dependency. transformers 5.x `Trainer` requires it at
  runtime, and deptry DEP002 documents the indirect runtime import.
- Expo frontend upgraded to SDK 58 on Node 26 (docs/adr/0002, supersedes
  ADR-0001): expo 58.1.4, expo-router 58.1.1, React Native 0.88.2, React
  19.3.0, jest-expo 58.0.17, Jest 30.5.2,
  `@testing-library/react-native` 14.1.1 and TypeScript 6.0.3, on a fresh
  lockfile with Node 26.15.1 / npm 11.10.1. `components/HapticTab.tsx` now
  imports `PlatformPressable` from the supported
  `expo-router/react-navigation` subpath, replacing removed SDK 57 deep
  imports. `app/(tabs)/_layout.tsx` casts the `tabBarIcon` callback's
  `color` to `string` at the three Ionicons call sites for RN 0.88
  `ColorValue` types.
- Scoped `frontend/package.json` overrides for `plist` (`^5.0.1`),
  version-scoped `minimatch` (`^11.0.21` for `>=7.0.0 <=11.0.7`) and `glob`
  (`^14.0.9` for `>=9.0.0 <=14.0.5`). Fresh resolution clears the `semver`
  and `decode-uri-component` targets. `npm audit --omit=dev` reports 0
  vulnerabilities. Full `npm audit` leaves 4 high dev-only `parse5` entries
  via `jest-environment-jsdom`/`jsdom`/`@types/jsdom` (documented in
  ADR-0002).
- Training writes `model/scam_detector/metrics.json` with accuracy,
  precision, recall, F1, macro-F1, eval example count and confusion counts
  (`tn`/`fp`/`fn`/`tp`). `compute_metrics` still returns only the five
  Trainer metrics, while `_confusion_counts` computes the counts separately.
- Real CPU training run (2026-12-23, 3 epochs, 1,120 train / 125 eval
  records, 402.5 s wall-clock on Windows/Python 3.14.8/torch 2.16.0+cpu):
  accuracy 0.992, precision 0.9836065573770492, recall 1.0, F1
  0.9917355371900827, macro-F1 0.9919917996027933, with tn 64, fp 1, fn 0
  and tp 60. `backend.load_model()`, `predict_scam()` and
  `GET /model-info/` were verified against the fine-tuned weights.
- Release asset packaging: `model/scam_detector/` (weights, tokenizer/config
  and `metrics.json`) is distributed as
  `scamshield-distilbert-scam-detector-v1.0.zip`. Weights stay out of git.

### Changed

- Target Python 3.14 (`.python-version`, `requires-python >=3.14`, only the
  3.14 classifier, ruff/mypy `py314`/`3.14`, CI matrix `["3.14"]`) and
  bumped the package version from 0.1.0 to 0.2.0. Python 3.15 was tried
  first and deferred because pyyaml/pyarrow needed MSVC source builds on
  Windows.
- Dependency floors refreshed: pandas 3.1.2, datasets 5.2.0, transformers
  5.27.1, torch 2.16.0 (CPU index), fastapi 0.168.4, uvicorn 0.58.0,
  pydantic 2.14.4, numpy 2.5.5, SpeechRecognition 3.18.0, audioop-lts 0.3.1,
  filetype 1.2.0. Dev floors: pytest 9.2.0, pytest-cov 7.1.0, ruff 0.17.8,
  mypy 2.5.0, httpx2 2.18.1.
- `src/train.py`: removed `logging_dir` and the `evaluate` dependency.
  `compute_metrics`/`_classification_stats` compute accuracy, precision,
  recall, F1 and macro-F1 in NumPy. The tokenizer loads from `MODEL_DIR` when
  present, `DataCollatorWithPadding` replaces fixed padding in tokenization,
  and retrain feedback frames drop the pandas index column.
- `src/backend.py`, `src/predict.py` and `src/dataset_setup.py` updated for
  the fine-tuned tokenizer source and dynamic padding.
- CI frontend job runs on Node 26 under the Expo SDK 58 job name (renamed
  job, setup-node v7). The Python job runs 3.14 only.
- README/PRD/design/AGENTS/EVALUATION/STATUS/AUDIT/BUILD_LOG updated for
  3.14, API-key auth, model metrics, the merged SDK 58/Node 26 frontend, and
  the verified local gates (97 tests, 100% core coverage, 98% total, train.py
  91%). EVALUATION/README/STATUS/BUILD_LOG also record the real training
  run, metrics and eval caveats.
- Frontend gate record (2026-12-23, Node 26.15.1 / npm 11.10.1): `npm ci`,
  `expo-doctor` 20/20, `expo install --check` up to date, `tsc` clean, Jest
  1/1, Knip clean and `expo export --platform web` with 16 bundles / 15
  routes. README/STATUS/AGENTS/design/PRD/style guide/BUILD_LOG were updated
  from SDK 57/target wording to the merged state. Screenshots remain
  documented SDK 57 captures.

### Removed

- The Gradio demo UI (`src/gradio_interface.py`), `gradio`, `evaluate` and
  transitive lock packages `orjson`, `pillow` and `multidict`. Education
  content remains served by `/education/` (expanded HTML).

## 2026-12-22 (repository recreation)

### Changed

- Repository recreated from the cleaned history. GitHub Actions enabled on
  GitHub-hosted runners for pushes to `main` and pull requests (Python
  3.12/3.13 and Expo frontend jobs).
- README and STATUS CI wording updated to match the enabled workflow.
  SECURITY.md added for private vulnerability reporting.

## 2026-09-18 (SDK 57 upgrade and hardening)

### Added

- Expo SDK 52 → 57 (docs/adr/0001): expo 57.0.24, React Native 0.86.3, React
  19.2.3, jest-expo 57.0.5, aligned via `expo install --fix`. `expo-asset`
  and `react-native-worklets` peers installed, and `expo-doctor` 21/21. This
  clears the dependency tree the 34 remaining Dependabot alerts were gated
  on (re-scan happens post-push).
- Recording migrated from expo-av to expo-audio (`useAudioRecorder`,
  `AudioModule` permissions). Chunk reading moved to expo-file-system's
  `File.arrayBuffer()` plus a Hermes `btoa` encoder; the legacy
  `readAsStringAsync` now throws at runtime in the SDK 57 root export.
- Frontend CI job (npm ci → tsc → jest → knip) alongside the Python matrix.
  All commands ran locally and were green. Actions stay disabled on GitHub
  (zero-spend policy).
- Documentation: docs/design.md (HLD + LLD), docs/BUILD_LOG.md,
  docs/style-guides/typescript-react-native.md, docs/STATUS.md and ADR-0001,
  plus real screenshots from the SDK 57 web export in docs/screenshots/.

### Fixed

- The 12 sqlite3 "default datetime adapter is deprecated" warnings.
  Timestamps now cross the boundary as `YYYY-MM-DD HH:MM:SS` strings via
  `db.to_sqlite_timestamp`, shared with the retention purge. The suite went
  from 15 warnings to 2 (both upstream-internal, documented in
  docs/STATUS.md), and the dev `httpx` dependency became `httpx2` per
  starlette's testclient migration.
- Accessibility: call status is conveyed by text as well as colour, dial-pad
  keys expose `keyboardkey` role with labels, icon-only buttons and settings
  switches carry labels, and colour-only emoji bullets were removed from the
  education screen.
- The call screen's action image rendered unstyled at full intrinsic size.
  The style was applied and verified in a browser run.
- Frontend dead code: 7 unused template components deleted and 8 unused
  dependencies removed (@react-navigation/*, axios, expo-linear-gradient,
  expo-status-bar, expo-symbols, expo-web-browser, expo-system-ui). Knip is
  configured (`frontend/knip.json`) and clean. On the backend, deptry and
  vulture were adopted, and the directly-imported pydantic/numpy are now
  declared instead of riding transitively.
- `app.json` renamed from the template placeholder ("expo@latest" failed SDK
  57's slug schema) to ScamShield. `newArchEnabled` was removed, since New
  Architecture is the only mode in SDK 57.
- The frontend detection endpoint no longer points at a dead ngrok URL
  (AUDIT #19): the backend address lives in `frontend/constants/Api.ts`.

## Unreleased (2026-09-16)

### Security

- Dependabot triage (docs/AUDIT.md): 164 open alerts enumerated live, all
  npm and all against `frontend/package-lock.json`. Of those, 130 are stale:
  no locked version falls inside the vulnerable range, and Dependabot's scan
  predates the current lock, so they should auto-close on its next scan. The
  34 real ones (tar ×12, @xmldom/xmldom ×15, postcss ×4, uuid ×1, image-size
  ×2 no-fix) all sit in Expo 52 / RN 0.76 build-tooling paths whose fix is
  the Expo SDK 57 / React Native 0.87 upgrade, recorded as planned work.
  Safe set applied: `npm update` (expo 52.0.49 tree, ~2.7k lock lines
  refreshed; axios 1.7.9 → 1.20.0, uuid 11.0.5 → 11.1.1) and non-breaking
  `npm audit fix` (expo-router 4.0.17 → 4.0.20, @expo/plist 0.2.1 → 0.2.2).
  `npm audit` findings went 60 → 26, with 26 re-verified on a clean
  `npm ci`. Gates: backend pytest 74/74 plus ruff clean, frontend jest 1/1.
  Numbers independently re-verified 2026-09-17 (docs/AUDIT.md).

### Changed

- Survey screenshots moved under `docs/` with clean names,
  `docs/survey-charts.jpg` and `docs/survey-responses.jpg`, because the space
  in the old `form 1.jpg` filename kept breaking tooling. README, PRD and
  AUDIT references updated.
- README prose rewritten in plainer language, with no claim changed.
- Added this changelog.
- GitHub Actions disabled on this repository (no paid Actions). Quality
  gates run locally, and a CI note in the README records how to re-enable
  with a self-hosted runner.

## 2026-09-14

### Added

- Caller-number privacy (AUDIT #21): `caller_number` is stored only as a
  keyed HMAC-SHA256 hash, keyed by the `SCAMSHIELD_CALLER_KEY` environment
  variable. A missing or blank key fails the save with HTTP 503 and keeps
  the call session for retry. There is no plaintext fallback.
- Legacy plaintext caller numbers are scrubbed to NULL when the schema
  initializes.
- Retention: call records older than `CALL_RECORD_RETENTION_DAYS` (30 days)
  are purged at every backend startup.

### Changed

- Test suite grew from 61 to 74 offline tests, with core modules remaining
  at 100 % line coverage.

## 2026-09-09

### Added

- Offline pytest suite (61 tests, 100 % line coverage on `predict`,
  `backend`, `dataset_setup`, `db`, `config`) and a GitHub Actions workflow
  (uv, ruff, mypy, pytest with a >=90 % core-coverage gate).
- Project documentation: README rewrite, PRD, EVALUATION, AUDIT, AGENTS and
  a Python style guide.

### Fixed

- Prototype-blocking runtime bugs: undefined `call_id` in `detect_scam`,
  CWD-relative dataset paths, `evaluation_strategy` renamed to
  `eval_strategy` for transformers 5.x, invalid `language="auto"` STT call,
  import-time model loads, raw exception text in 500 responses, unbounded
  audio payloads (now capped at 10 MB), event-loop-blocking handlers, Gradio
  6 CSS migration.
- README no longer publishes live Expo credentials (AUDIT #14).

### Removed

- A committed virtualenv (`Scripts/`, `share/`, `pyvenv.cfg`,
  `CACHEDIR.TAG`) and the unpinned `requirements.txt`, superseded by
  `pyproject.toml` + `uv.lock`.

## 2025-02-03 to 2025-02-08

- Initial prototype: FastAPI backend, DistilBERT training pipeline on a
  1,245-record dataset, Gradio interface, Expo frontend scaffold.
