# Status: honest state

Updated: 2026-12-23 (IST): backend modernization (Python 3.14, dependency
refresh, Gradio demo removed, optional API-key auth, NumPy metrics) plus a
real CPU training run of the DistilBERT model, end-to-end model
verification, and release-asset packaging. GitHub Actions stays enabled;
repository recreated from the cleaned history.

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
| `uv run pytest --cov=src --cov-report=term-missing` | **97 passed, 2 warnings** in 4.04s (both upstream-internal: starlette's anyio alias via its testclient, SpeechRecognition's aifc notice; offline, no model downloads) |
| Coverage gate (predict, backend, dataset_setup, db, config ≥ 90%) | **100% (362/362 statements)**; full `--cov=src` matrix TOTAL 98% (448/457); `train.py` 91% (95 stmts, 9 missed) and excluded from the gate by recorded decision (untested lines need a real model download/training run) |

## Real training and model verification, 2026-12-23 (IST)

Command: `uv --directory L:\projects\ScamShield run python src/train.py`
(equivalent to `uv run python src/train.py` from the repo root), with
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

Caveat: one unstratified 125-record eval split from a small synthetic-style
dataset and one seed; the metrics have wide uncertainty and are not a
real-world generalization claim. Weights are not committed, so a fresh
clone still falls back to the untrained base model until the release asset
is extracted into `model/` or training is run.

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

- **Weights stay out of git; eval split is small.** A real fine-tuned
  model was trained and verified locally on 2026-12-23 (metrics above and
  in EVALUATION.md), but `model/` is gitignored, so a fresh clone still
  falls back to the untrained base model until the
  `scamshield-distilbert-scam-detector-v1.0.zip` release asset is extracted
  into `model/` or `uv run python src/train.py` is run. The 125-record
  unstratified eval split comes from a small synthetic-style dataset with
  one seed; treat the metrics as a smoke-test baseline, not real-world
  accuracy.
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
