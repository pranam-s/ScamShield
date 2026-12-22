# Status: honest state

Updated: 2026-12-23 (IST), covering backend modernization (Python 3.14,
dependency refresh, Gradio demo removed, optional API-key auth, NumPy
metrics), the Expo frontend upgrade to SDK 58 on Node 26, a real CPU
training run of the DistilBERT model, end-to-end model verification and
release-asset packaging. GitHub Actions stays enabled, and the repository
was recreated from the cleaned history.

Last full local gate records: 2026-12-23 (IST). All commands below were
executed on this repository, and nothing is projected. The frontend record
comes from the merged Expo SDK 58 / Node 26 tree.

## Final backend gate, 2026-12-23 (real output, clean tree)

Backend (Windows, Python 3.14.8, uv 0.14.0, uv-managed venv):

| Gate | Result |
|---|---|
| `uv run ruff check src tests` | 0 diagnostics |
| `uv run ruff format --check src tests` | clean |
| `uv run mypy src` | 0 diagnostics (6 files) |
| `uv run deptry .` | no issues (pydantic/numpy declared; DEP002 ignores audioop-lts and accelerate, both required at runtime) |
| `uv run vulture src --min-confidence 80` | clean |
| `uv run pytest --cov=src --cov-report=term-missing` | **97 passed, 2 warnings** in 4.04s (both upstream-internal: starlette's anyio alias via its testclient, SpeechRecognition's aifc notice; offline, no model downloads) |
| Coverage gate (predict, backend, dataset_setup, db, config ≥ 90%) | **100% (362/362 statements)**; full `--cov=src` matrix TOTAL 98% (448/457); `train.py` 91% (95 stmts, 9 missed) and excluded from the gate by recorded decision (untested lines need a real model download/training run) |

## Real training and model verification, 2026-12-23 (IST)

Command (from the repo root): `uv run python src/train.py`, with
`HF_HUB_DISABLE_TELEMETRY=1` and `TOKENIZERS_PARALLELISM=false`. Log:
`logs/train-2026-12-23.log` (gitignored).

| Item | Result |
|---|---|
| Machine / stack | Windows, Intel Core Ultra 9 285H (16 logical cores), 32 GB RAM, CPU-only; Python 3.14.8, uv 0.14.0, torch 2.16.0+cpu, transformers 5.27.1, datasets 5.2.0, accelerate 1.16.0 |
| Wall-clock | **402.5 s (6 min 42.5 s)** including model download/load; Trainer `train_runtime` 374 s |
| Data / schedule | 1,245 records → 1,120 train / 125 eval (unstratified 90/10 split, seed 42; eval 60 scam / 65 normal); 3 epochs, batch 16, LR 2e-5, dynamic padding |
| Loss (log) | epoch-3 `eval_loss` 0.04397; Trainer summary `train_loss` 0.1094; final logged step loss 0.01483 at step 210 |
| Eval metrics (`metrics.json`) | accuracy **0.992**, precision **0.9836065573770492**, recall **1.0**, F1 **0.9917355371900827**, macro-F1 **0.9919917996027933**, eval_examples 125 |
| Confusion counts (`metrics.json`) | tn **64**, fp **1**, fn **0**, tp **60** |
| Model load | `backend.load_model()` returned the fine-tuned model from `model/scam_detector/` (fine-tuned path, not base fallback; DistilBertForSequenceClassification, 2 labels; DistilBertTokenizer, vocab 30522) |
| `predict_scam()` | scam-like bank/OTP sample → 0.995699 (`Scam`, red); family-dinner sample → 0.006734 (`Safe`, green) |
| `/model-info/` (TestClient lifespan) | 200: `{"model_name":"distilbert-base-uncased","training_date":"2026-12-22 18:50:57","dataset_version":"1.0","accuracy":0.992,"training_epochs":3,"number_labels":2}` (SQLite UTC timestamp; row in gitignored `scam_calls.db`) |
| Release asset | `model/scam_detector/` (weights, tokenizer/config, `metrics.json`) zipped as `scamshield-distilbert-scam-detector-v1.0.zip`, 246,914,783 bytes, SHA256 `84c8ef00b91ac967549ba86d904cfa1926928d08233d20c10e9ceab4fff6824d`; stored outside git, not committed |

Caveat: this is one unstratified 125-record eval split from a small
synthetic-style dataset with one seed. The metrics have wide uncertainty
and are not a real-world generalization claim. Weights are not committed,
so a fresh clone still falls back to the untrained base model until the
release asset is extracted into `model/` or training is run.

Frontend record (2026-12-23, Expo SDK 58 tree: expo 58.1.4, expo-router
58.1.1, react-native 0.88.2, react 19.3.0, jest-expo 58.0.17, jest 30.5.2,
@testing-library/react-native 14.1.1, typescript 6.0.3, on Node 26.15.1 /
npm 11.10.1):

| Gate | Result |
|---|---|
| `npm ci` | 1,077 packages added, 1,078 audited from the fresh lockfile; exit 0 |
| `npx expo-doctor@latest` | 20/20 checks passed |
| `npx expo install --check` | dependencies are up to date |
| `npx tsc --noEmit` | 0 errors |
| `npx jest --ci` | 1 suite passed, 1 test passed (2.159 s) |
| `npx knip --no-progress` | clean (no issues; config in frontend/knip.json) |
| `npx expo export --platform web --clear` | exported `dist`: 16 web bundles, 15 static routes |
| `npm audit --omit=dev` | 0 vulnerabilities |
| `npm audit` (full) | 4 high severity entries, all dev-only `parse5` 7.x via `jest-environment-jsdom` → `jsdom`/`@types/jsdom`; documented in ADR-0002 |

CI (`.github/workflows/ci.yml`) runs the Python matrix `["3.14"]` with the
gates above plus the coverage floor, alongside the frontend job on Node 26
(`Frontend (Expo SDK 58): type-check, tests, dead-code`, running npm ci,
tsc, jest and knip). GitHub Actions is enabled and runs on pushes to `main`
and pull requests.

## Feature run (2026-09-18, historical real evidence)

Recorded before the 2026-12-23 API-key change, when `SCAMSHIELD_API_KEY`
was unset and endpoints were open. With the key set, every application
endpoint except `/health/` requires `X-API-Key`.

Backend (`uv run uvicorn backend:app --app-dir src`, fresh database):

- `/health/` → 200 `{"status":"ok",...}`.
- `/model-info/` → 200 `"No model metadata found"`. No trained weights
  existed in the repo, and none were claimed anywhere.
- `/education/` → 200, HTML education module.
- `/abandoned-calls/` → 200, `{"message":"Removed 0 abandoned calls."}`.
- `/detect-scam/` with a synthetic 440 Hz tone WAV → 422
  `"Speech recognition could not understand the audio"` (correct behavior
  for non-speech input, and the STT leg genuinely ran).
- `/detect-scam/` with a real speech WAV (a narrated passage) → 200 with
  `scam_probability: 0.5353`, `status: "Suspicious"`, and an accurate
  transcription of the passage, so the full decode → WAV → STT → DistilBERT
  pipeline executed for real. The mid-range score is the documented
  base-model fallback behavior (no fine-tuned weights exist).
- `/save-call/` with an unknown call id → 404 `"Call ID not found."`
  (saving completes a call the app tracked, by design).

Frontend: the SDK 57 web export was served and driven in headless Chromium.
Screenshots of the home, recording, call, study, landing, history and
settings screens in docs/screenshots/ are from that run. The call screen
shot also exposed and verified the fix for an unstyled action image that
rendered at full intrinsic size.

## Known residuals (deliberate, documented)

- Weights stay out of git, and the eval split is small. A real fine-tuned
  model was trained and verified locally on 2026-12-23 (metrics above and
  in EVALUATION.md), but `model/` is gitignored. A fresh clone still falls
  back to the untrained base model until the
  `scamshield-distilbert-scam-detector-v1.0.zip` release asset is extracted
  into `model/` or `uv run python src/train.py` is run. The 125-record
  unstratified eval split comes from a small synthetic-style dataset with
  one seed. Treat the metrics as a smoke-test baseline, not real-world
  accuracy.
- 2 upstream warnings remain (starlette/anyio, SpeechRecognition/aifc).
  They are not suppressible at this repo without hiding upstream defects.
- Optional API-key auth is not sent by the frontend. Setting
  `SCAMSHIELD_API_KEY` protects every application endpoint except
  `/health/`. The current frontend does not send `X-API-Key`, so leave it
  unset until the app adds the header (AUDIT #20, fixed 2026-12-23).
- npm audit: production clean, 4 high dev-only parse5 entries.
  `npm audit --omit=dev` reports 0 vulnerabilities. Full `npm audit` reports
  4 high severity entries for `parse5` 7.x via `jest-environment-jsdom` →
  `jsdom`/`@types/jsdom` (test-only). ADR-0002 records why it is not forced:
  the patched parse5 8.1.1 is outside jsdom's `^7.3.0` range, and a major
  override is untested outside the production surface.
- Dependabot alerts: the 34 alerts recorded on 2026-09-18 predated the SDK
  57 lockfile. The 2026-12-23 SDK 58 upgrade resolves a fresh lockfile with
  scoped `plist`/`minimatch`/`glob` overrides (semver and
  decode-uri-component clear in the fresh lock) and a clean production
  audit. Dependabot re-scans after push, so see the Security tab for the
  live list.

## License audit (2026-09-18, pre-2026-12 lock)

Backend: 95 installed distributions scanned on 2026-09-18, covering MIT,
BSD, Apache-2.0 and PSF, plus certifi, orjson, pathspec and tqdm under
MPL-2.0 (file-level copyleft, no conflict with the repository MIT license).
The 2026-12-23 lock removes gradio/evaluate/orjson/pillow/multidict and
adds accelerate and psutil. A fresh full license scan has not been re-run.

Frontend: the Expo SDK and its key libraries (React, React Native, Jest,
testing library) are MIT. LICENSE (MIT) was verified intact, and the
warranty disclaimer is present.
