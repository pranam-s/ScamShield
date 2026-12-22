# ScamShield: real-time scam call detection

ScamShield listens to a live phone call, checks the transcript for known
scam tactics, and warns the user before they hand over money or an OTP. It
is a hackathon prototype built for the people scammers target most: elderly
family members and anyone new to smartphones.

## The problem

Spam filters act on the caller's number, so they do nothing against a scam
that arrives from a fresh number. Scammers fill that gap with social
engineering: manufactured urgency, fake bank and government identities, and
demands for OTPs or remote access. Our pre-hackathon survey of 13
respondents (charts in [docs/survey-charts.jpg](docs/survey-charts.jpg),
comments in [docs/survey-responses.jpg](docs/survey-responses.jpg)) found
frequent scam attempts against the family members of elderly and
non-tech-savvy users. See [PRD.md](PRD.md) for the full problem statement.

## What ScamShield does

* Scam detection: a fine-tuned DistilBERT model scores the live
  conversation transcript for scam indicators (OTP requests, urgency and
  pressure tactics, remote-access demands, suspicious offers).
* Colour-coded verdicts: Green (Safe) / Yellow (Suspicious) / Red (Scam),
  each with a suggested action such as hanging up.
* Privacy: audio chunks are processed per call, and transcription data is
  only stored with user consent. Caller numbers are never stored in
  plaintext (keyed-hash at rest), and saved call records are purged after a
  30-day retention window.
* Feedback loop: user corrections ("correct" / "incorrect") are stored and
  folded back into retraining via `train_model(retrain=True)`.
* Education module: the warning signs of scam calls, in the mobile app and
  the `/education/` API (HTML).

## Architecture

```
Phone call audio (Expo/React Native app)
        │  base64 audio chunk
        ▼
FastAPI backend (src/backend.py)  ──►  SQLite (src/db.py, scam_calls.db)
        │                              - call records + user feedback
        ▼                              - model training metadata
pydub (ffmpeg) → WAV
        ▼
SpeechRecognition (Google STT) → transcript
        ▼
DistilBERT scam classifier (src/predict.py, trained by src/train.py)
        ▼
{scam_probability, status, transcription}
```

The backend runs on Python 3.14+ with FastAPI, Transformers (DistilBERT),
SpeechRecognition, pydub and SQLite, managed with uv. The frontend
(`frontend/`) uses React Native 0.88.2, React 19.3.0 and Expo SDK 58
(expo 58.1.4) on Node 26.

## Screenshots

Captured from a real run of this repository: the backend was started with
`uv run uvicorn backend:app --app-dir src` and exercised with real audio
over HTTP, and the frontend below is the SDK 57 web export
(`npx expo export --platform web`) served and driven in a browser. The
screenshots were captured before the 2026-12-23 SDK 58 upgrade and are
still from the SDK 57 tree.

| Home | Record a call | Calls |
|---|---|---|
| ![Home screen with ScamShield logo and Detect Scam Calls button](docs/screenshots/01-home.png) | ![Recording screen with Start button](docs/screenshots/02-recordscam.png) | ![Calls screen with dial pad and Flagged status](docs/screenshots/03-call.png) |
| **Education** | **Tab: landing** | **Tab: settings** |
| ![Education module about scam tactics](docs/screenshots/04-studyscam.png) | ![Landing tab](docs/screenshots/05-landing.png) | ![Settings tab with model toggles](docs/screenshots/07-setting.png) |

In the web export the status bar shows the route name. On a device, the
navigation chrome comes from Expo Router's native tabs.

## Getting started

### Prerequisites

* [uv](https://docs.astral.sh/uv/) for Python 3.14 and dependency management
  (see `.python-version`)
* Node 26 and npm for the Expo frontend (`frontend/`)
* ffmpeg on your system PATH. pydub needs it to decode MP3/3GP/M4A/OGG
  audio. WAV works without it.
* An internet connection that can reach Google Speech Recognition, since
  transcription is cloud-based

### Install

```bash
uv sync              # creates .venv and installs the locked dependencies
uv run pytest        # optional: run the test suite (offline, no model needed)
```

### Model weights (required before first run)

No trained weights are committed to the repository. Without them, the
backend falls back to the *untrained* base model and logs a loud warning.
Its scores are not meaningful and must not be demoed. You can get real
weights in one of two ways:

```bash
uv run python src/train.py            # trains on src/dataset.csv (1,245 labelled records)
```

Training saves the model and tokenizer to `model/scam_detector/` and writes
`metrics.json` there with accuracy, precision, recall, F1, macro-F1,
confusion counts (`tn`/`fp`/`fn`/`tp`) and the eval example count. It also
records accuracy and metadata in SQLite (`model_metadata`, served by
`/model-info/`). Another option is to download the
`scamshield-distilbert-scam-detector-v1.0.zip` release asset from the GitHub
release and extract it into `model/`. The archive's top-level
`scam_detector/` folder creates `model/scam_detector/` and includes
`metrics.json`. To fold in user feedback later, run `PYTHONPATH=src uv run python -c "from train import train_model; train_model(retrain=True)"`.

Measured on the real 2026-12-23 CPU run (3 epochs, 1,120 training records,
125 held-out eval records, wall-clock 402.5 s including download/load):

| Metric | Value |
|---|---|
| Accuracy | 0.992 |
| Precision (scam) | 0.9836 |
| Recall (scam) | 1.0 |
| F1 (scam) | 0.9917 |
| Macro-F1 | 0.9920 |

Confusion matrix: TN = 64, FP = 1, FN = 0, TP = 60 (true normal 65, true
scam 60). The eval split is one unstratified 125-record sample from a
small synthetic-style dataset, so the numbers carry wide uncertainty and
are not a real-world generalization claim. See
[EVALUATION.md](EVALUATION.md) for full precision and caveats.

### Run the backend API

```bash
# Required before saving calls that include a caller number (PII is stored
# only as a keyed hash — a missing key makes /save-call return 503):
export SCAMSHIELD_CALLER_KEY="a-long-random-secret"   # Windows: setx SCAMSHIELD_CALLER_KEY "a-long-random-secret"
# Optional shared API key (AUDIT #20). When set, every application
# endpoint except /health/ requires X-API-Key; unset or blank keeps the
# prototype open. The mobile frontend does not send a key yet.
export SCAMSHIELD_API_KEY="another-long-random-secret"   # Windows: setx SCAMSHIELD_API_KEY "another-long-random-secret"
uv run python src/backend.py          # http://0.0.0.0:8000
```

When `SCAMSHIELD_API_KEY` is set, clients must send
`-H "X-API-Key: $SCAMSHIELD_API_KEY"` on `/detect-scam/`, `/save-call/`,
`/abandoned-calls/`, `/education/` and `/model-info/`. `/health/` stays
open. Keys are compared in constant time. Leave the variable unset while
using the current frontend, which does not yet send the header.

Saved call records are purged automatically once they are older than
`CALL_RECORD_RETENTION_DAYS` (30 days, `src/config.py`). The purge runs at
every backend startup.

Key endpoints:

| Endpoint | Method | Purpose |
|---|---|---|
| `/health/` | GET | Liveness check |
| `/detect-scam/` | POST | `{call_id, base64}` audio chunk → `{scam_probability, status, transcription}` |
| `/save-call/` | POST | Persist a finished call (+ optional user feedback) |
| `/abandoned-calls/` | GET | Drop stale call sessions |
| `/model-info/` | GET | Latest training metadata |
| `/education/` | GET | Scam-education HTML module |

All application endpoints except `/health/` require `X-API-Key` when
`SCAMSHIELD_API_KEY` is set.

### Run the Expo frontend (Node 26; Expo SDK 58)

```bash
cd frontend
npm ci
npx expo start            # press a for Android, i for iOS, w for web
```

The app records against the backend address in
`frontend/constants/Api.ts` (default `http://localhost:8000`). Change it
there when the backend runs on another machine on your LAN.

Frontend quality gates:

```bash
cd frontend
npx tsc --noEmit          # type check
npx jest                  # tests (offline)
npx knip --no-progress    # dead code / dependency audit
npx expo-doctor           # SDK health check
```

## Development

```bash
uv run ruff check src tests        # lint
uv run ruff format src tests       # format
uv run mypy src                    # type-check
uv run pytest --cov=src            # tests + coverage
uv run deptry .                    # dependency hygiene (config in pyproject)
uv run vulture src --min-confidence 80   # dead code
```

CI (`.github/workflows/ci.yml`) runs on GitHub-hosted runners for pushes to
`main` and pull requests. On Python 3.14 it runs lint, format check,
type-check, pytest and the ≥90 % core coverage floor. The frontend job runs
on Node 26 with Expo SDK 58 (npm ci, tsc, jest, knip). Local gate commands
and measured numbers are recorded in [docs/STATUS.md](docs/STATUS.md).

See [docs/AUDIT.md](docs/AUDIT.md) for the codebase audit,
[docs/design.md](docs/design.md) for the HLD/LLD,
[docs/BUILD_LOG.md](docs/BUILD_LOG.md) for the engineering history,
[docs/STATUS.md](docs/STATUS.md) for the current measured state,
[EVALUATION.md](EVALUATION.md) for model evaluation and limitations,
[docs/adr/](docs/adr/) for decision records, [PRD.md](PRD.md) for the
product requirements, and [docs/style-guides/](docs/style-guides/) for the
coding conventions.

## Roadmap

* Publish the trained weights as a GitHub release asset. The weights stay
  out of git, and the model trained on 2026-12-23 and its metrics are
  recorded in [EVALUATION.md](EVALUATION.md).
* On-device inference so audio never leaves the phone.
* A user toggle for contributing feedback data to retraining.
* Multilingual training data (the STT language is already configurable).
* Emergency contacts and in-app reporting.

## License

See [LICENSE](LICENSE).

## CI

The workflow is in `.github/workflows/ci.yml` and runs on every push to
`main` and on pull requests. On GitHub-hosted runners the Python gates run
on 3.14 (ruff check, ruff format --check, mypy, pytest, core coverage floor
≥90 %) and the frontend job runs on Node 26 with Expo SDK 58 (npm ci, tsc,
jest, knip).
