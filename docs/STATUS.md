# Status: honest state

Updated: 2026-12-23 (IST): backend modernization (Python 3.14, dependency
refresh, Gradio demo removed, optional API-key auth, NumPy metrics). GitHub
Actions stays enabled; repository recreated from the cleaned history.

Last full local backend gate record: 2026-12-23 (IST). All commands below
were executed on this repository; nothing is projected. Frontend numbers
are the 2026-09-18 record on the checked-in SDK 57 tree; the next frontend
target is Expo SDK 58 on Node 26 (separate upgrade).

## Final backend gate, 2026-12-23 (real output, clean tree)

Backend (Windows, Python 3.14.8, uv 0.14.0, uv-managed venv):

| Gate | Result |
|---|---|
| `uv run ruff check src tests` | 0 diagnostics |
| `uv run ruff format --check src tests` | clean |
| `uv run mypy src` | 0 diagnostics (6 files) |
| `uv run deptry .` | no issues (pydantic/numpy declared; DEP002 ignores audioop-lts and accelerate, both required at runtime) |
| `uv run vulture src --min-confidence 80` | clean |
| `uv run pytest --cov=src --cov-report=term-missing` | **97 passed, 2 warnings** in 5.56s (both upstream-internal: starlette's anyio alias via its testclient, SpeechRecognition's aifc notice; offline, no model downloads) |
| Coverage gate (predict, backend, dataset_setup, db, config ≥ 90%) | **100% (362/362 statements)**; full `--cov=src` matrix TOTAL 98% (446/455); `train.py` 90% (93 stmts, 9 missed) and excluded from the gate by recorded decision (untested lines need a real model download/training run) |

Frontend record (2026-09-18, checked-in Expo SDK 57 tree: expo 57.0.24,
react-native 0.86.3, react 19.2.3, jest-expo 57.0.5):

| Gate | Result |
|---|---|
| `npx tsc --noEmit` | 0 errors |
| `npx jest` | 1 passed / 1 total |
| `npx knip --no-progress` | no issues (config in frontend/knip.json) |
| `npx expo-doctor` | 21/21 checks passed |
| `npx expo export --platform web` | production build succeeds, all routes |

CI (`.github/workflows/ci.yml`): Python matrix `["3.14"]` with the gates
above plus the coverage floor, and the frontend job on Node 26
(`Frontend (Expo SDK 58): type-check, tests, dead-code`; npm ci, tsc, jest,
knip). GitHub Actions is enabled and runs on pushes to `main` and pull
requests.

## Feature run (2026-09-18, historical real evidence)

Recorded before the 2026-12-23 API-key change. At that time
`SCAMSHIELD_API_KEY` was unset, so endpoints were open; with the key set,
every application endpoint except `/health/` requires `X-API-Key`.

Backend (`uv run uvicorn backend:app --app-dir src`, fresh database):

- `/health/` → 200 `{"status":"ok",...}`.
- `/model-info/` → 200 `"No model metadata found"`; honest: no trained
  weights exist in the repo, none claimed anywhere.
- `/education/` → 200, HTML education module.
- `/abandoned-calls/` → 200, `{"message":"Removed 0 abandoned calls."}`.
- `/detect-scam/` with a synthetic 440 Hz tone WAV → 422 `"Speech
  recognition could not understand the audio"` (correct behavior for
  non-speech input; the STT leg genuinely ran).
- `/detect-scam/` with a real speech WAV (a narrated passage) → 200 with
  `scam_probability: 0.5353`, `status: "Suspicious"`, and an accurate
  transcription of the passage: the full decode → WAV → STT →
  DistilBERT pipeline executed for real. The mid-range score is the
  documented base-model fallback behavior (no fine-tuned weights exist).
- `/save-call/` with an unknown call id → 404 `"Call ID not found."`
  (saving completes a call the app tracked, by design).

Frontend: the SDK 57 web export was served and driven in headless
Chromium; screenshots of the home, recording, call, study, landing,
history, and settings screens in docs/screenshots/ are from that run. The
call screen shot also exposed and verified the fix for an unstyled action
image that rendered at full intrinsic size.

## Known residuals (deliberate, documented)

- **No trained model.** `/model-info/` stays empty until someone runs
  `uv run python src/train.py`; base-model scores are not meaningful and
  are labelled as such everywhere.
- **2 upstream warnings** remain (starlette/anyio, SpeechRecognition/aifc);
  not suppressible at this repo without hiding upstream defects.
- **Optional API-key auth is not sent by the frontend.** Setting
  `SCAMSHIELD_API_KEY` protects every application endpoint except `/health/`;
  the current frontend does not send `X-API-Key`, so leave it unset until
  the app adds the header (AUDIT #20, fixed 2026-12-23).
- **npm audit: 14 moderate** findings, all inside Expo's build tooling
  (`@expo/config*` chain) at the current SDK release; no fix published
  upstream, none are runtime app dependencies. `npm audit fix --force`
  would desync the SDK tree, so it was not done.
- **Dependabot alerts:** the 34 alerts recorded on 2026-09-18 were expected
  to clear with the SDK 57 lockfile. The recreated repository was rescanned
  on 2026-12-22 and currently shows open alerts; see the Security tab for
  the live list.

## License audit (2026-09-18, pre-2026-12 lock)

Backend: 95 installed distributions scanned on 2026-09-18: MIT / BSD /
Apache-2.0 / PSF plus certifi, orjson, pathspec, tqdm under MPL-2.0
(file-level copyleft, no conflict with the repository MIT license). The
2026-12-23 lock removes gradio/evaluate/orjson/pillow/multidict and adds
accelerate and psutil; a fresh full license scan has not been re-run.
Frontend: the Expo SDK and its key libraries (React, React Native, Jest,
testing library) are MIT. LICENSE (MIT) verified intact, warranty
disclaimer present.
