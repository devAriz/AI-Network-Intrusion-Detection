# Unified Multi-Agent Project Guide (`AGENTS.md`)

> **Loaded automatically by:** Google Antigravity (`Gemini 4 Neon / Carbon / Hydrogen`), OpenAI Codex CLI (`GPT-6.3 Astra`), and Claude Code (`Claude Opus 5.5`, via `@AGENTS.md` in `CLAUDE.md`).

This is a first-semester **AI-Based Network Intrusion Detection System (NIDS)** for defensive, offline analysis of recorded CSV files. Keep the system local. It classifies network connection records as `Normal` or `Suspicious`. Predictions are statistical estimates, never proof of an intrusion.

---

## 1. Live Status & Source of Truth

1. **Always start by reading [`HANDOFF.md`](HANDOFF.md)** for the active branch, uncommitted files in flight, latest test evidence, and exact next task.
2. Consult [`ML_PROGRESS.md`](ML_PROGRESS.md) for the frozen ML upgrade (`artifacts/ml_v1/`) and [`PROJECT_PROGRESS.md`](PROJECT_PROGRESS.md) for full application milestones and Phase 10 review logs.
3. Older stage handoffs (`STAGE_2_HANDOFF.md`, `STAGE_4_HANDOFF.md`, `OPUS_HANDOFF.md`, `ASTRA_HANDOFF.md`) are historical evidence—do not re-run one-shot locked evaluations described in them.
4. **Single UI:** The React/Vite dashboard (`frontend/`) served by `serve_dashboard.py` (`http://127.0.0.1:8765`) is the sole UI. The retired Streamlit app (Stages 5–6) was removed on 16 December 2026—**do not restore it**.

---

## 2. Multi-Agent "Brothers" Protocol (Zero File Collisions)

Three subscriptions share this repository across independent 5-hour/weekly quota windows: **Google AI Pro (Antigravity)**, **Claude Pro (Claude Code)**, and **ChatGPT Plus (Codex CLI)**. Follow these rules strictly so agents never overwrite each other's work:

### Rule A — Never Run Two Agents Concurrently in the Same Working Folder
- Before editing **any** file, run `git status -sb` and check [`HANDOFF.md`](HANDOFF.md).
- If uncommitted edits exist from another agent session, **inspect `git diff` first and preserve them**—never run `git checkout --`, `git reset --hard`, or overwrite dirty files without explicit user approval.
- Only **one** agent edits the main working directory at a time.

### Rule B — Parallel Work Uses Separate `git worktree` Folders + Disjoint Paths
When the user wants 2–3 agents working simultaneously, isolate each agent in its own physical folder on its own branch:
```powershell
git worktree add ..\nids-antigravity -b agy/<topic>-YYYYMMDD
git worktree add ..\nids-codex       -b codex/<topic>-YYYYMMDD
```
Keep parallel branches on **disjoint file sets** (e.g., `frontend/` vs. `documentation/` vs. `tests/`) and merge only after passing tests.

### Rule C — Division of Labor Across Subscriptions
- **Google AI Pro — Antigravity (`Gemini 4 Neon`, `Carbon`, `Hydrogen`, `Orchestrator`):**
  - **1M-Context & Security/ML Audits (`Carbon` / `Neon`):** Audit diffs (`git diff`) for train/test leakage, metric mismatches, CSV parser edge cases, and security issues; ingest full docs/logs at once; run Phase 10 four-role independent reviews via parallel read-only subagents.
  - **Dashboard Visual & Browser QA:** Inspect and test the live React UI on `http://127.0.0.1:8765` via Antigravity's Browser subagent.
  - **Quota Failover & Orchestrator:** Take over feature or test work whenever Claude or Codex hits a 5-hour cap. Use **Orchestrator** (`Neon`/`Carbon` planner + `Hydrogen` executor) or **Hydrogen** directly for routine tests/scripts to conserve Pro quota.
- **Claude Pro — Claude Code (`Claude Opus 5.5`):**
  - Multi-file React (`frontend/src/`) and Python (`serve_dashboard.py`, `tests/`) implementation, UI accessibility/layout polish, and report/viva/slide alignment (`documentation/`).
  - Keep effort at `Medium` (default) to conserve the 5-hour Pro limit; reserve `Fable 5.2` strictly for multi-attempt deadlocks.
- **ChatGPT Plus — Codex CLI (`GPT-6.3 Astra`):**
  - Low-level ML verification, Windows/PowerShell/packaging edge cases, tricky CLI/test debugging, and architectural trade-offs. Avoid leaving Persistent Mode (`∞`) on unnecessarily on Plus.

### Rule D — Mandatory Handoff Update Before Stopping
Whenever you finish a milestone, pause for user input, or approach a usage limit:
1. Run the relevant verification commands and record **actual observed output** (never predicted output).
2. Update [`HANDOFF.md`](HANDOFF.md) (5–10 concise lines: branch, dirty/committed files, observed checks, next step).

---

## 3. Immutable Files & SHA-256 Hash Locks (DO NOT BREAK)

Several files are cryptographically pinned by `artifacts/ml_v1/freeze.json`, `artifacts/ml_v1/pre_evaluation.json`, and `package_submission.py`. **Never modify, reformat, or change line endings on these without explicit user authorization:**

1. **Frozen ML Pipeline & Scoring Code (SHA-256 pinned in `freeze.json` & `pre_evaluation.json`):**
   - `ml_features.py`, `ml_freeze.py`, `ml_metrics.py`, `ml_train.py`
   - `ml_evaluate.py`, `model_catalog.py`, `pipeline_files.py`, `predict_csv.py`, `prepare_data.py`, `train_model.py`
   *(Even changing a comment or docstring changes their SHA-256 and trips pre-evaluation/freeze locks.)*
2. **Pinned Models, Score Archives & Reference Data (`REFERENCE_BYTES` & `REFERENCE_TEXT` in `package_submission.py`):**
   - `artifacts/ml_v1/`: `compact.joblib`, `full.joblib`, `freeze.json`, `pre_evaluation.json`, `history.json`, `scores.npz`
   - `artifacts/stage3/` & `artifacts/stage6/`: all `.joblib` models, `evaluation.json`, and `heldout_predictions.csv`
   - `data/`: `raw/KDDTrain+.txt`, `raw/KDDTest+.txt`, `prepared/nsl_kdd_train*.csv`, `example_ml_training.csv`, and all 6 classroom/demo CSVs.
   - **Line-ending guard:** Respect `.gitattributes` (`artifacts/ml_v1/*.json`, `MODEL_COMPARISON.csv`, `frontend/src/data/ml*.json`, and `data/example_ml*.csv` must stay **LF**; `artifacts/stage3/evaluation.json` and `artifacts/stage6/evaluation.json` must stay **CRLF**).
3. **Submission Packaging Guard (`tests/test_packaging.py`):**
   - Every Git-tracked file (`git ls-files --cached`) **must** appear either in `SOURCE_FILES` (shipped in student ZIP) or `DEVELOPMENT_ONLY` (AI/handoff notes excluded from student ZIP) inside `package_submission.py`, and every file in `DEVELOPMENT_ONLY` must be Git-tracked.
4. **Security & Privacy Invariants:**
   - Keep all inference local (`127.0.0.1`). `serve_dashboard.py` processes uploaded CSV bytes in memory only—never write uploads to disk and **never** load a user-uploaded model bundle.

---

## 4. ML Evaluation & Reporting Rules

- **Locked Final Evaluation:** The single clean test pass on `KDDTest+` has **already been executed and locked** in `artifacts/ml_v1/scores.npz` (`SHA-256: a7fb7a7318e5bb229fd44b3a0e370dfa6b6201d7faa3b37c853f92994f48e765`). **Never re-run `ml_evaluate.py` to overwrite `scores.npz`, and never tune models or thresholds against `KDDTest+` or held-out scores.** Use `verify_ml.py` and `ml_export.py` on the cached archive only.
- **Clean vs. Retrospective Separation:**
  - **`KDDTest+` (22,544 rows: 12,833 attacks / 9,711 normal)** is the **only clean independent test** and covers the 4 original models (`dt_3`, `rf_3`, `dt_ext`, `rf_ext`) plus `ml_compact` (80.54% recall, 84.66% accuracy, 962 / 9,711 false alarms = 9.91%). `ml_full` is intentionally excluded from `KDDTest+`.
  - **`KDDTrain+` seed-42 holdout (25,195 rows: 1,532 attacks / 23,663 normal)** is **retrospective only** (earlier errors were studied before fixing the 16-feature compact schema, and `data/example_ml.csv` drew from it).
- **Honest Metrics:** Always report **recall** and **false alarms (count and rate)** alongside accuracy, precision, F1, confusion matrix counts, class balance, majority baseline, and limitations. Note clearly that no tested model met both ≥90% recall and ≥90% accuracy simultaneously.

---

## 5. Coding Style & Environment

- **Python Runtime:** Always use `.\.venv312\Scripts\python.exe` (Python 3.12 from python.org). Do not create new virtual environments or add unapproved dependencies.
- **Windows Application Control Note:** Windows Application Control occasionally blocks a native DLL (`scikit-learn`, `rpds`) on first load; retry once before treating it as a blocker.
- **Code & Commands:** Keep code clear and readable with brief comments explaining *why*. Give exact Windows PowerShell commands run from the project root. Never weaken a test or assertion to get a pass.

---

## 6. Verification & Acceptance Commands

Run from the project root using `.\.venv312\Scripts\python.exe` (keep scratch outputs inside `.verification\`):

### Core Stage & ML Verifiers
```powershell
# Stage 1 — CSV checker (expect 7 rows exit 0; then missing bytes_received exit 1)
.\.venv312\Scripts\python.exe check_csv.py data\practice_traffic.csv
.\.venv312\Scripts\python.exe check_csv.py data\practice_missing_column.csv

# Stage 3, Stage 6 & Overview data verifiers (expect 22/22, 27/27, 38/38, all exit 0)
.\.venv312\Scripts\python.exe verify_stage3.py data\prepared\nsl_kdd_train.csv artifacts\stage3
.\.venv312\Scripts\python.exe verify_stage6.py
.\.venv312\Scripts\python.exe verify_overview_data.py

# Stage 4 — CLI prediction parity (expect 3 Normal, 4 Suspicious on default tree)
.\.venv312\Scripts\python.exe predict_csv.py data\example_unlabeled.csv .verification\demo.csv

# ML Upgrade — frozen catalog & cached score verification (expect OK / exit 0)
.\.venv312\Scripts\python.exe export_ml_catalog.py --check
.\.venv312\Scripts\python.exe verify_ml.py
```

### Automated Test Suites, Build & Packaging
```powershell
# Python unit & packaging coverage suite
.\.venv312\Scripts\python.exe -m unittest discover -s tests

# Frontend unit tests & production Vite build
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build

# Reproducible submission ZIP check (writes to scratch path, never overwrites unrelated files)
.\.venv312\Scripts\python.exe package_submission.py --output .verification\candidate_check.zip

# Local dashboard + loopback API (http://127.0.0.1:8765) & Playwright browser suite
.\.venv312\Scripts\python.exe serve_dashboard.py --no-browser
npx --prefix frontend playwright test
```

### Phase 10 — Four Independent Read-Only Reviewers (Before Final Release Sign-Off)
Launch four independent read-only review subagents in parallel on the exact same candidate revision and test evidence:
1. **Senior Software Engineer** — startup, loopback API status codes/disconnects, CSV error handling, downloads, packaging coverage, regressions.
2. **Machine Learning Engineer** — grouped splits, leakage boundaries, clean `KDDTest+` vs. retrospective `KDDTrain+` reporting, hashes, metrics, limitations.
3. **Professional UI/UX Designer** — desktop & phone viewports, 3-D/flat fallback, reduced motion, keyboard accessibility, visual consistency across all six views.
4. **University Examiner** — reproducibility from extracted ZIP, `PROJECT_REPORT.md`, slides (`.pptx`), `DEMO_SCRIPT.md`, and `VIVA_GUIDE.md` consistency with real observed numbers.
