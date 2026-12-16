# CLAUDE.md — Project Guide for Claude Code

## Project goal

This is a first-semester group project: an **AI-Based Network Intrusion Detection System**.
It reads records of network connections (duration, bytes sent, bytes received) and
eventually classifies each one as `Normal` or `Suspicious`.

## Planned stages

Build one stage at a time. Do not start a later stage early.

1. **Stage 1 (done): CSV reading and validation.** `check_csv.py` checks the
   required headers, prints a preview and counts the rows. Standard library only.
2. **Stage 2 (done, Codex PASS): public dataset.** `prepare_data.py` converts
   NSL-KDD `KDDTrain+.txt` (in `data/raw/`) into `data/prepared/nsl_kdd_train.csv`.
   README.md records the source, terms and field mapping; documentation/DEVELOPMENT_HISTORY.md the stage notes. Standard library only.
3. **Stage 3 (done, 22/22 checks): training and evaluation.** `train_model.py`
   does a grouped split by predictor triple (seed 42), trains a decision tree and compares
   it with a training-majority baseline, saving to `artifacts/stage3/`. `verify_stage3.py`
   re-checks everything. Uses scikit-learn in `.venv` (`requirements.txt`).
4. **Stage 4 (done): CSV prediction.** `predict_csv.py` loads
   `artifacts/stage3/model.joblib` and appends a `prediction` column to an unlabeled CSV
   (example: `data/example_unlabeled.csv`). See STAGE_4_HANDOFF.md for its checks.
5. **Stage 5 (done, retired): local Streamlit dashboard.** The user had it removed on
   16 December 2026 so the project has one dashboard (the React one); it is in the Git
   history (`git show 67f8dde:app_stage5_baseline.py`). Do not restore it. Invalid demo file:
   `data/example_invalid.csv`.
6. **Stage 6 (awaiting review): model comparison + presentation dashboard.**
   `prepare_extended.py` adds the six other documented basic fields;
   `train_compare.py` compares baseline / decision tree / random forest with 3 and 9 features
   (same held-out set as Stage 3; grouped 5-fold CV on training for selection) into
   `artifacts/stage6/`; `verify_stage6.py` re-checks it. `predict_csv.py --model` accepts
   Stage 6 bundles; the default model and 3-column behaviour are unchanged. Its six-view
   Streamlit dashboard (`app.py`) was replaced by the React dashboard and removed with
   Stage 5 (16 December 2026).
7. **Overview redesign (approved by the user):** a React/Vite Overview in
   `frontend/` ("Prediction field" by bytes sent/received, breakdown, inspector, record
   explorer, held-out test scores; the other five views first linked to Streamlit). It shows data from
   `frontend/src/data/overview.json`, written by `export_overview_data.py` (same code as
   `predict_csv.py`; all 12 dataset/model pairs, with the CLI's message for the 2 that can't
   work) and checked by `verify_overview_data.py`. The Overview itself runs no model.
8. **Analyze CSV milestone (approved by the user):** `serve_dashboard.py`
   (Python standard library) serves the built React page and a local API on 127.0.0.1:8765;
   `POST /api/predict?model=<id>` runs `predict_csv.read_rows` + `predict` on the uploaded bytes
   in memory (never written to disk) and returns the CLI's exact output CSV. `model_catalog.py`
   is the shared model/example list. The React page is `frontend/src/components/AnalyzePage.jsx`
   with `useAnalyzeState.js`.
9. **Alerts milestone (approved by the user):** the React Alerts page
   (`frontend/src/components/AlertsPage.jsx`, `alerts.js`, `useAlertsState.js`) lists the
   Suspicious rows of the Analyze CSV results (same file and model): cards, grouping by
   identical model inputs, ordering, paging, a held-out "how far to trust an alert" note, and
   a download of only the flagged rows (`alerts_csv` from the API, the CLI's format).
10. **Attack Statistics milestone (awaiting the user's review):** the React Attack
   Statistics page (`frontend/src/components/AttacksPage.jsx`, `attacks.js`,
   `useAttackState.js`) shows, per model, caught and missed attacks by known attack type and
   by KDD Cup 99 category on the labelled held-out set. Its numbers are `attack_stats` in
   `overview.json`, copied by `export_overview_data.py` from evaluation.json and recounted by
   `verify_overview_data.py` from `artifacts/stage6/heldout_predictions.csv`. Model
   Performance and About the Model are now React views too (December 2026, Claude Opus 5.5
   session: 3-D Overview, Alerts table and filters, feature importance, architecture diagram;
   see PROJECT_PROGRESS.md).
11. **Later stages:** The main session plans the next stage from the reviewed handoff.

## Roles

- **Main session:** plan the work, coordinate handoffs and decide when to consult Astra.
- **Haiku:** inspect files and logs read-only, and trace the cause of failures.
- **Sonnet:** implement the agreed stage or repair and run its acceptance checks.
- **Opus:** independently review major changes, inspect the evidence and return findings to Sonnet.
- **GPT-6.2 Astra:** advise on complex architecture, high-stakes trade-offs and debugging deadlocks, including two failed fixes. Ask for critique, edge cases and a repair plan. Sonnet implements the plan.
- **The user:** run the classroom exercise and choose when to start another interactive stage.

## Working with the user (beginner)

- Use plain language. Explain any new term the first time it appears.
- Give exact Windows PowerShell commands to run from the project folder, for example
  `python check_csv.py data\practice_traffic.csv`.
- Keep the code readable: simple structure, clear names, short comments that explain *why*.
  Avoid clever tricks.
- Preserve existing work. Inspect the folder before creating or changing files.
- Only add dependencies when a stage explicitly calls for them.

## Every stage must end with

1. **Running the current stage's checks** (for Stage 1, both demo commands in README.md).
2. **Reporting the actual output**, copied from the real run. Never report output that
   was only predicted. If something fails, say so.
3. Listing the files the user should see in the VS Code Explorer.
4. One small exercise for the user to try.
5. A short handoff with the evidence for review.
6. **Waiting.** In interactive sessions, wait until the user asks for the next stage. When the user starts the full build runner, it advances after each passing review.

## Stage 1 checks

```powershell
python check_csv.py data\practice_traffic.csv          # expect OK, 7 rows, exit code 0
python check_csv.py data\practice_missing_column.csv   # expect error naming bytes_received, exit code 1
```

## Stage 2 checks

Run the padded-header regression in STAGE_2_HANDOFF.md (expect 320, 850, 60; 7 rows; exit 0). Then run:

```powershell
python prepare_data.py data\raw\KDDTrain+.txt data\prepared\nsl_kdd_train.csv  # 125973 considered, 0 excluded, 67343 Normal, 58630 Suspicious
python check_csv.py data\prepared\nsl_kdd_train.csv                           # 125973 rows, exit 0
```

## Stage 3 checks (activate `.venv312` first; see documentation/INSTALLATION_GUIDE.md)

```powershell
python train_model.py data\prepared\nsl_kdd_train.csv artifacts\stage3 --seed 42         # 100778 train / 25195 held-out
python verify_stage3.py data\prepared\nsl_kdd_train.csv artifacts\stage3                 # 22 of 22 checks passed, exit 0
python train_model.py data\prepared\nsl_kdd_train.csv artifacts\stage3_repeat --seed 42  # then Get-FileHash both heldout_predictions.csv: identical
```

## Stage 4 checks

```powershell
.\.venv312\Scripts\python.exe predict_csv.py data\example_unlabeled.csv predictions.csv   # 7 records: Normal 3, Suspicious 4, exit 0
```

Plus the held-out comparison and error tests in STAGE_4_HANDOFF.md (expect 0 mismatches,
24388 Normal / 807 Suspicious), then re-run the Stage 3 verifier (22 of 22).

## Stage 6 checks

```powershell
.\.venv312\Scripts\python.exe verify_stage6.py                   # 27 of 27 checks passed, exit 0
.\start_dashboard.cmd                                              # Overview opens on the demo: 4 of 7 Suspicious (57.1%)
```

## Overview prototype checks

```powershell
.\.venv312\Scripts\python.exe verify_overview_data.py   # 38 of 38 checks passed, exit 0
cd frontend; npm run dev                              # http://127.0.0.1:5173 ; opens on the demo: 4 of 7 Suspicious (57.1%)
.\.venv312\Scripts\python.exe serve_dashboard.py      # page + API at http://127.0.0.1:8765 ; Analyze CSV: example_unlabeled.csv -> 4 of 7 (tree), 3 of 7 (3-feature forest)
                                                      # Alerts > Show alerts for the classroom demo -> 4 of 7, rows 2, 4, 6, 7; Group by inputs -> c02 + c06 together
                                                      # Attack Statistics (original tree) -> caught 670 of 1,532; portsweep 450 of 451; nmap 0 of 245
```

Windows Application Control sometimes blocks a compiled library file (DLL) the first time it
loads (seen with scikit-learn and rpds). Retry once before treating it as a blocker.

The project's Python is `.venv312`, built from Python 3.12.10 from python.org (16 December
2026; the earlier one used a Python inside Codex's runtime folder and is kept as
`.venv312-codex-backup`). The old `.venv` (Python 3.15) is the one Application Control blocked.
The stage-by-stage notes moved from README.md to documentation/DEVELOPMENT_HISTORY.md.
