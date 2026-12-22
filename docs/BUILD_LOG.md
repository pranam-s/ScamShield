# Build log

Engineering history: what was built, what was tested, what was rejected and
why. Newest last. Point-in-time findings live in docs/AUDIT.md, and measured
numbers are in docs/EVALUATION.md and docs/STATUS.md.

## Phase 1: hackathon build (original team)

The product was built end to end in a hackathon sprint: FastAPI backend,
DistilBERT classifier, SQLite storage, browser demo UI, Expo app. The sprint
left behind debt the audit would later catalogue: an ngrok tunnel URL
hardcoded in the recording screen, a venv committed to git, plaintext caller
numbers, no migration story, and frontend dependencies pinned to whatever
the SDK 52 scaffold resolved on day one.

## Phase 2: audit and privacy remediation (2026-09, AUDIT #1–#29)

A line-by-line audit (docs/AUDIT.md) drove a series of fixes, the largest
being #21. Caller numbers are now stored only as keyed HMAC-SHA256 hashes
(missing key → hard 503, never plaintext fallback), legacy plaintext values
are scrubbed on init, and a 30-day retention purge deletes aged call
records. Two alternatives were weighed at the time: reversible encryption
of numbers, rejected as YAGNI on recoverability nobody asked for, and
dropping numbers entirely, rejected because dedup stays useful under a keyed
hash.

## Phase 3: Dependabot triage and the SDK question (2026-09-17)

The GitHub triage reduced 164 alerts to 34 by re-locking inside the SDK 52
ranges. It also showed that the remaining 34 could only clear by crossing
the Expo SDK major: the scaffold pins transitive versions, so hand-bumping
fights the SDK. The upgrade itself was left as recorded planned work.

## Phase 4: production completion (2026-09-18)

### Python backend

- Datetime adapter warnings fixed at the boundary. The sqlite3 "default
  datetime adapter is deprecated" warnings (12 in tests) came from passing
  raw datetimes in `save_call`. Timestamps now cross the boundary as
  `YYYY-MM-DD HH:MM:SS` strings through one helper,
  `db.to_sqlite_timestamp`, shared with the retention purge. Text ordering
  equals time ordering, so the purge comparison is unchanged. Two
  alternative shapes were rejected: registering sqlite3 adapters globally
  (mutates process-wide state for one call site) and storing epoch floats
  (a silent format change for any existing rows).
- The remaining 2 warnings are upstream-internal (starlette's anyio alias,
  SpeechRecognition's aifc notice). They are documented, not suppressed. One
  was fixable for real: starlette's testclient wanted the `httpx2` package,
  so the dev dependency moved from `httpx` to `httpx2`.
- deptry and vulture adopted with justified configuration. The scan exposed
  two imports riding transitively (pydantic, numpy), and both are now
  declared.
- Real-run verification (recorded in docs/STATUS.md): the server came up on
  a fresh database, `/health/`, `/model-info/`, `/education/` and
  `/abandoned-calls/` answered, and `/detect-scam/` was exercised with a
  synthetic tone (which correctly returned 422, "could not understand the
  audio") and with a real speech WAV, which came back 200 with a correct
  transcription and a base-model score. The full production pipeline ran,
  with no stubs.
- A `/save-call/` request for an unknown call id correctly returns 404.
  Saving completes a call the app itself tracked in its in-memory registry;
  it is not a free-form insert endpoint.

### Expo frontend: SDK 52 → 57 (docs/adr/0001)

The recorded decision was executed in one jump: `npm install expo@^57`,
`npx expo install --fix` and `expo-doctor` (21/21 after installing the
`expo-asset` and `react-native-worklets` peers, removing `newArchEnabled`
since New Architecture is the only mode in SDK 57, and fixing a
template-placeholder slug that failed the schema). Typecheck and reading the
installed package code turned up what the jump actually required:

- expo-av → expo-audio. The chunked recording screen was rewritten on
  `useAudioRecorder` + `AudioModule` permissions. The chunk read moved from
  expo-file-system's legacy `readAsStringAsync` (which now throws at
  runtime, deprecated stubs in the root export) to `File.arrayBuffer()` plus
  a small `btoa` encoder over 32 KB slices.
- Standalone React Navigation removed. expo-router 57 vendors the stack and
  no longer declares the packages as peers, so the tab-bar helpers import
  from the vendored modules. The type conflicts that motivated this showed
  up as `BottomTabBarButtonProps` mismatches.
- React 19 template fallout fixed at the root: the RN `ColorSchemeName` union
  gained `'unspecified'` (theme hooks resolve it explicitly), an Ionicons
  glyph was renamed, a latent `Colors[...].secondary` lookup referenced a key
  that never existed, and the deprecated react-test-renderer snapshot test
  was replaced with an async @testing-library/react-native test (v14's
  `render` returns a promise).
- Knip dead-code pass: seven unused template components deleted, eight
  unused dependencies dropped, and the platform-file reality (`.ios.tsx`,
  `.web.ts` overrides) encoded in `knip.json`.
- Real-run verification: `expo export --platform web` builds all routes. The
  exported bundle was served and driven in headless Chromium, and the
  screenshots in docs/screenshots/ come from that run. The run also caught a
  real bug: the call screen's action image rendered at full intrinsic size
  because its style was never applied, and it was fixed and re-verified in
  the same run.
- Dependabot: the aligned SDK 57 lockfile is what the remaining 34 alerts
  were gated on. Dependabot re-scans after the push.

### Deliberately not done

- NativeTabs migration (the new SDK 57 template default): rejected because
  it changes product UX for no correctness gain.
- Training a real model: this needs a training run the repo documents but
  does not fabricate. `/model-info/` stays empty until then.
- Incremental 52→53→…→57: rejected in ADR-0001 for a CNG app with no native
  directories.

## Phase 5: backend modernization and frontend upgrade (2026-12-23)

- Python 3.14 target. `.python-version`, `requires-python >=3.14`,
  classifiers, ruff/mypy targets and the CI matrix now target Python 3.14
  only. Python 3.15 was attempted first and deferred because `pyyaml` and
  `pyarrow` needed MSVC source builds on this Windows machine, so 3.14 was
  the latest workable version.
- Dependency refresh. Floor versions moved to the current lock: pandas
  3.1.2, datasets 5.2.0, transformers 5.27.1, torch 2.16.0+cpu, fastapi
  0.168.4, uvicorn 0.58.0, pydantic 2.14.4, numpy 2.5.5, SpeechRecognition
  3.18.0, audioop-lts 0.3.1 and filetype 1.2.0. Dev tools: pytest 9.2.0,
  pytest-cov 7.1.0, ruff 0.17.8, mypy 2.5.0, httpx2 2.18.1. Added
  `accelerate>=1.16.0` because transformers 5.x's `Trainer` requires it at
  runtime (deptry DEP002 ignores the indirect runtime import).
- Gradio demo removed. `src/gradio_interface.py` and the `gradio` +
  `evaluate` dependencies are gone, and the lock also drops transitive
  `orjson`, `pillow` and `multidict`. The education content stays at
  `/education/` (expanded HTML). The package version is 0.2.0.
- Training metrics without `evaluate`. `src/train.py` computes accuracy,
  precision, recall, F1 and macro-F1 in NumPy, writes
  `model/scam_detector/metrics.json`, uses `DataCollatorWithPadding` for
  dynamic padding and loads the tokenizer from `MODEL_DIR` when weights
  exist. `logging_dir` was removed for transformers 5.x. Tests mock the
  training loop offline (no model download in CI).
- Optional API-key auth (AUDIT #20). When `SCAMSHIELD_API_KEY` is set, every
  application endpoint except `/health/` requires `X-API-Key`, compared in
  constant time, and missing or wrong values return 401. Unset or blank
  keeps the prototype open. The frontend does not send a key yet, and
  `tests/test_auth.py` covers it.
- CI and docs. The CI Python matrix is `["3.14"]`, and the frontend job runs
  on Node 26 with the Expo SDK 58 job name (`actions/setup-node@v7`).
  README/PRD/design/AGENTS/STATUS/AUDIT/EVALUATION/CHANGELOG were updated
  from the verified local run: 97 tests passed, 100% core coverage (362/362
  statements), 98% total (448/457), ruff/mypy/deptry/vulture clean.

### Real training run and model verification (2026-12-23)

- Trained the classifier on CPU. `uv run python src/train.py` ran 3 epochs
  on 1,120 training records and evaluated on 125 held-out records
  (unstratified 90/10 split, seed 42) in 402.5 s wall-clock (6 min 42.5 s;
  Trainer runtime 374 s). The machine was Windows, Intel Core Ultra 9 285H
  (16 logical cores), CPU-only, with Python 3.14.8, torch 2.16.0+cpu,
  transformers 5.27.1, datasets 5.2.0 and accelerate 1.16.0. Log:
  `logs/train-2026-12-23.log` (gitignored).
- Recorded the metrics in `model/scam_detector/metrics.json`: accuracy
  0.992, precision 0.9836065573770492, recall 1.0, F1 0.9917355371900827,
  macro-F1 0.9919917996027933, eval examples 125, confusion tn=64, fp=1,
  fn=0, tp=60. Losses from the log: epoch-3 eval_loss 0.04397, Trainer
  train_loss 0.1094, and final logged step loss 0.01483 at step 210.
- Added confusion counts to `metrics.json`. `_confusion_counts` in
  `src/train.py` computes tn/fp/fn/tp, while `compute_metrics` still returns
  only the five Trainer metrics. Tests cover the counts and exact metric
  keys.
- Verified end to end. `backend.load_model()` loaded the fine-tuned weights
  and tokenizer from `model/scam_detector/`. `predict_scam()` scored a
  bank/OTP scam-like sample at 0.995699 (Scam, red) and a family-dinner
  sample at 0.006734 (Safe, green). `GET /model-info/` returned the SQLite
  metadata: accuracy 0.992, 3 epochs, 2 labels, dataset version 1.0,
  training_date 2026-12-22 18:50:57 UTC. `scam_calls.db` is gitignored.
- Packaged weights outside git. `model/` stays gitignored. The trained
  `model/scam_detector/` folder (weights, tokenizer/config, `metrics.json`)
  was zipped as `scamshield-distilbert-scam-detector-v1.0.zip` (246,914,783
  bytes, SHA256
  `84c8ef00b91ac967549ba86d904cfa1926928d08233d20c10e9ceab4fff6824d`) for
  a GitHub release asset. The 125-record unstratified eval split from a
  synthetic-style dataset with one seed has wide uncertainty. These are
  smoke-test numbers, not proof of real-world generalization.

### Expo frontend: SDK 57 → 58 on Node 26 (docs/adr/0002)

- Upgraded in one pass: `expo` 58.1.4, `expo-router` 58.1.1, React Native
  0.88.2, React 19.3.0, `jest-expo` 58.0.17, Jest 30.5.2,
  `@testing-library/react-native` 14.1.1 and TypeScript 6.0.3, with a fresh
  lockfile installed by `npm ci` on Node 26.15.1 / npm 11.10.1. Node 26 is
  the project LTS toolchain, and `expo` 58.1.4 accepts Node ^26.
- Code migrations (no UX change). `components/HapticTab.tsx` imports
  `PlatformPressable` from the supported `expo-router/react-navigation`
  subpath and types props with
  `React.ComponentProps<typeof PlatformPressable>`, replacing the removed
  SDK 57 `expo-router/build/react-navigation/{bottom-tabs,elements}` deep
  imports. `app/(tabs)/_layout.tsx` casts the `tabBarIcon` callback's
  `color` to `string` at the three Ionicons call sites because RN 0.88
  types it as `ColorValue` (including `number | null`).
- Transitive advisories. Scoped overrides in `frontend/package.json` pin
  `plist` `^5.0.1` and vulnerable ranges of `minimatch` (`^11.0.21`) and
  `glob` (`^14.0.9`). The fresh lock resolves plist 5.2.2, minimatch 11.0.21
  and glob 14.0.9, and clears semver/decode-uri-component.
  `npm audit --omit=dev` is 0, while full `npm audit` leaves 4 high dev-only
  `parse5` entries via `jest-environment-jsdom`/`jsdom`/`@types/jsdom`.
  Alternatives and the parse5 override rejection are in ADR-0002.
- Verification (2026-12-23). `npm ci` (1,077 packages; 4 dev-only audit
  warnings), `npx expo-doctor@latest` 20/20, `npx expo install --check` up
  to date, `npx tsc --noEmit` 0 errors, `npx jest --ci` 1/1,
  `npx knip --no-progress` clean, and
  `npx expo export --platform web --clear` produced 16 web bundles / 15
  static routes. Native iOS/Android
  smoke (Liquid Glass tab bar, haptics, microphone permissions, chunked
  recording) and an iOS prebuild/EAS build with the plist override remain
  unverified on Windows.
