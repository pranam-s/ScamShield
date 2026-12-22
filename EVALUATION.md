# Evaluation: model, system, and test quality

Last updated: 2026-12-23 (see docs/STATUS.md for the current gate numbers
and the real-run evidence). This document reports only numbers that were
actually produced on this repository. Nothing here is estimated or
projected.

## 1. Model evaluation protocol

* Task: binary text classification (1 = scam, 0 = normal) on call
  transcripts.
* Model: `distilbert-base-uncased`, fine-tuned with HF `Trainer`
  (`src/train.py`) for 3 epochs with batch size 16, LR 2e-5 (linear decay,
  no warmup) and weight decay 0.01.
* Data: `src/dataset.csv` holds 1,245 labelled records before feedback
  augmentation, split 90/10 train/eval with `seed=42` for reproducibility.
* Metrics: accuracy, precision, recall, F1 and macro-F1 are computed in
  NumPy on the held-out eval split (`compute_metrics`). Confusion counts
  (tn/fp/fn/tp) are computed separately and written to `metrics.json`. The
  `evaluate` dependency was removed in 2026-12.
* Where results live: after training, accuracy, dataset version and epoch
  count go to the SQLite `model_metadata` table and are served by
  `GET /model-info/`. `model/scam_detector/metrics.json` also records all
  five metrics, the eval example count and the confusion counts.

### Trained model (real CPU run, 2026-12-23)

Trained on this machine with `uv run python src/train.py` on a CPU-only
Windows box: Intel Core Ultra 9 285H with 16 logical cores, 32 GB RAM,
Python 3.14.8, torch 2.16.0+cpu, transformers 5.27.1, datasets 5.2.0,
accelerate 1.16.0, uv 0.14.0, with `HF_HUB_DISABLE_TELEMETRY=1` and
`TOKENIZERS_PARALLELISM=false`. Wall-clock was 402.5 s (6 min 42.5 s)
including download/load, and Trainer `train_runtime` was 374 s. Log:
`logs/train-2026-12-23.log` (gitignored).

Data split: 1,245 records -> 1,120 train / 125 eval (unstratified
`train_test_split(test_size=0.1, seed=42)`, with 60 scam and 65 normal
records in eval). Training ran 3 epochs, batch 16, LR 2e-5 with linear decay
and no warmup, weight decay 0.01 and dynamic padding. Final losses from the
log: `eval_loss` 0.04397 at epoch 3, Trainer `train_loss` 0.1094, and final
logged step loss 0.01483 at step 210.

Exact values from `model/scam_detector/metrics.json`:

| Metric | Value |
|---|---|
| Accuracy | 0.992 |
| Precision (scam) | 0.9836065573770492 |
| Recall (scam) | 1.0 |
| F1 (scam) | 0.9917355371900827 |
| Macro-F1 | 0.9919917996027933 |
| Eval examples | 125 |

Confusion matrix (rows = true label, columns = predicted label):

| | Predicted normal (0) | Predicted scam (1) |
|---|---|---|
| True normal (0) | TN = 64 | FP = 1 |
| True scam (1) | FN = 0 | TP = 60 |

Weights are not committed to the repository (`model/` is gitignored).
Download the `scamshield-distilbert-scam-detector-v1.0.zip` release asset
from the GitHub release and extract it into `model/`. Its top-level
`scam_detector/` folder contains the weights, tokenizer/config files and
`metrics.json`.

Caveat: the eval split is a single unstratified 125-record sample from a
small synthetic-style dataset with one seed. One false positive is the only
error in this split, so the numbers have wide uncertainty and do not
establish real-world generalization. Re-runs may also vary with hardware and
library versions. On a fresh clone without weights, the backend still falls
back to the untrained base model and logs a warning until weights are
extracted or training is run.

## 2. System-level evaluation

Current offline suite, verified locally on 2026-12-23 with Python 3.14.8,
torch 2.16.0+cpu and transformers 5.27.1: 97 passed, with 2 upstream
warnings. The core coverage gate measures 100% (362/362 statements), full
`--cov=src` total is 98% (448/457), and `train.py` is 91% (95 stmts, 9
missed). ruff check/format, mypy, deptry and vulture are clean. See
docs/STATUS.md for details.

### Historical table (2026-09-14 run)

> Historical table from the 2026-09-14 run. Superseded by the 2026-12-23
> numbers above and docs/STATUS.md.

They come from an actual test run of this repository (Python 3.13.15, torch
2.14.0+cpu, transformers 5.16.1, last verified 2026-09-14):

| Check | Result |
|---|---|
| Test suite | **74 passed**, offline (no model downloads, no network) |
| Line coverage, `predict.py` | **100 %** (70/70 stmts) |
| Line coverage, `backend.py` | **100 %** (163/163 stmts) |
| Line coverage, `dataset_setup.py` | **100 %** (27/27) |
| Line coverage, `db.py` | **100 %** (57/57) |
| Line coverage, `config.py` | **100 %** (20/20) |
| Line coverage, `train.py` | 35 %; see exclusion note |
| Total coverage | 89 % |
| Coverage gate (core modules, ≥90 % required) | **passes at 100 %** |
| ruff check / ruff format | clean |
| mypy | clean (7 source files) |

train.py exclusion justification: the uncovered lines are
`get_tokenizer_and_model()` (requires downloading the base DistilBERT
weights) and the no-feedback retrain branch. The testable logic is now
tested: `_classification_stats`, `compute_metrics`, `build_training_args`,
plus a mocked training loop that verifies `metrics.json` and SQLite
metadata writes without downloading weights. `train.py` remains excluded
from the CI gate. `get_tokenizer_and_model()` and a real 3-epoch training
run are exercised manually per the README training step. If this project
moves past prototype stage, the right fix is a tiny dummy-model training
integration test, not a gate exemption.

## 3. Known limitations

1. Dataset scale and provenance. 1,245 short synthetic-style records is
   small for production NLP. Expect weak generalisation to real
   conversational audio, dialects and code-switching.
2. English-only. `TRANSCRIPTION_LANGUAGE` is configurable (default `en-IN`),
   but the classifier is English-only today.
3. The classifier sees text, not audio. Detection quality is capped by STT
   quality. Accents, VoIP artifacts and background noise degrade the chain
   before the model ever sees the words.
4. Latency. Each chunk does STT (network) plus one transformer pass. That is
   fine for a demo, and real-time budgets need profiling (explicitly not
   measured here).
5. Single-process state. `active_calls` is in-memory, so restarting the
   backend or running multiple workers loses or fragments call sessions.
6. Privacy. Saved-call transcripts are still stored in plaintext SQLite so
   the feedback-driven retraining loop can read them, and encrypting them at
   rest is future work. Caller numbers, however, are no longer plaintext
   (AUDIT #21, fixed 2026-09-14). They are stored as keyed HMAC-SHA256
   hashes (`SCAMSHIELD_CALLER_KEY` environment variable, where a missing key
   gives HTTP 503 and never a silent fallback), legacy plaintext values are
   scrubbed to NULL by `init_db`, and call records are purged after
   `config.CALL_RECORD_RETENTION_DAYS` (30 days) at backend startup.
7. Authentication is opt-in. Setting `SCAMSHIELD_API_KEY` requires
   `X-API-Key` on every application endpoint except `/health/` (constant-time
   compare, 401 otherwise). Unset or blank leaves the prototype open, and the
   frontend does not send a key yet (AUDIT #20, fixed 2026-12-23). `/docs`
   and the OpenAPI schema remain public.
8. Feedback-label conflicts. When feedback contradicts the base dataset for
   the same text, retraining keeps the feedback label (feedback is
   concatenated last, duplicates are dropped and the last occurrence wins).
9. Small eval split, with metrics recorded. `metrics.json` records accuracy,
   precision, recall, F1, macro-F1 and confusion counts (tn/fp/fn/tp) from
   one real CPU run on a single unstratified 125-record eval split (60 scam /
   65 normal). The dataset is small and synthetic-style, and the weights are
   not committed. Treat the numbers as a smoke-test baseline, not evidence of
   real-world generalization.

## 4. How to reproduce

```bash
uv sync
uv run pytest --cov=src --cov-report=term-missing   # tables in section 2
uv run coverage report --include='src/predict.py,src/backend.py,src/dataset_setup.py,src/db.py,src/config.py' --fail-under=90
# Option A: extract the release asset into model/ (creates model/scam_detector/):
#   unzip scamshield-distilbert-scam-detector-v1.0.zip -d .
# Option B: train locally on CPU (3 epochs; writes model/scam_detector/metrics.json):
uv run python src/train.py
uv run python src/backend.py                        # then GET /model-info/
```

The first training run downloads `distilbert-base-uncased` from Hugging Face
Hub into `hf_models/` (gitignored). The 2026-12-23 run above took 402.5 s
wall-clock on the CPU machine described in its section.
