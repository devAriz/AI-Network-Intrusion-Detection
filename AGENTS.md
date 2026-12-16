# Project guide for Codex

This is a first-semester AI-Based Network Intrusion Detection System for defensive,
offline analysis of recorded CSV files. Keep the system local. It classifies connections
as Normal or Suspicious. Predictions are estimates, never proof of an intrusion.

## Current work

Use PROJECT_PROGRESS.md to resume, including failures, current task and next checks.
The project already includes data preparation, a seed-42 grouped split, four trained
models (trees and forests with 3 or 9 features), CSV prediction, a Python loopback API
and a React/Vite dashboard. The Streamlit app (Stages 5 and 6) was removed at the user's
request on 16 December 2026, so there is one dashboard; do not restore it.
Complete, test, review and document the entire working application autonomously.
Older stage handoffs, CLAUDE.md and build logs are historical context only.

## Model improvement (asked for by the user, 16 December 2026)

The user wants a better model and spoke of "90% accuracy". Held-out accuracy is already
96.0% (the default tree), and always answering Normal would score 93.9%, so accuracy is not
the weak point. The weak point is recall: 670 of 1,532 held-out attacks caught (43.7%; 47.3%
at best). Agree the target with the user in those terms, and report recall and false alarms
next to accuracy. Unfinished, untested earlier work is on the local branch
`codex-ml-upgrade-wip` (73f2f6e). Keep the four current models and their saved results for
comparison, and keep using training-only grouped validation (see Workflow).

## Workflow

- Use GPT-6.3 Astra exclusively, with the highest available reasoning effort. Never
  invoke Claude, Anthropic tools, other advisory models or run-build.ps1.
- Inspect before editing. Preserve uncommitted work, data, trusted model bundles,
  evaluation files and demo files. Make a recoverable checkpoint before major refactors.
  Regenerate comparisons under a separate scratch path. Do not publish uploads or save
  them on the server. Never load a user-uploaded model.
- Parallelize independent reviews or disjoint implementation tasks with GPT-6.3 Astra
  when available. Otherwise do the work directly. Recheck fixes and review major changes.
- Audit, implement, run real tests, inspect the rendered UI and keyboard behavior,
  fix failures and record actual evidence and remaining issues. Reassess after three
  unsuccessful attempts. Proceed through all requested work without waiting between
  milestones. Pause only for an external blocker or a decision requiring authorization.
- Choose settings using training-only grouped validation. Preserve the historical
  evaluation for comparison. Never optimize on held-out results. Report precision,
  recall, F1, accuracy, confusion counts, class balance, baseline and limitations.
- Keep code readable, give short reasons in comments and limit dependencies.
  Explain new terms and give exact PowerShell commands from the project folder.
  Include the important files, a short demonstration and optional practice exercise.
  Never report predicted output as observed. Never weaken checks to get a pass.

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

## Additional acceptance checks

Use the project Python, `.\.venv312\Scripts\python.exe` (Python 3.12.10 from python.org).
Keep output in a scratch folder.

```powershell
python predict_csv.py data\example_unlabeled.csv .verification\demo.csv
python verify_stage6.py
python verify_overview_data.py
python -m unittest discover -s tests
npm.cmd --prefix frontend run build
python serve_dashboard.py --no-browser
```

Stage 4 must give 3 Normal and 4 Suspicious, and reproduce every held-out prediction
with reordered padded headers (24,388 Normal and 807 Suspicious). Test invalid rows,
missing columns, existing outputs and input aliases as described in STAGE_4_HANDOFF.md.
Preserve the original 27 Stage 6 checks and 38 Overview checks. Verify the three-column
demo flags rows 2, 4, 6, 7 with the tree and 3 rows with the forest. Check identical
input grouping, both nine-feature models, the 400-record sample and rejected inputs.
For the original tree, Attack Statistics should show 670 of 1,532 detected, portsweep
450 of 451 and nmap 0 of 245.

## Phase 10 — four independent reviewers

Before final sign-off, launch four separate GPT-6.3 Astra subagents in parallel.
Give each the same candidate revision, read-only review scope and evidence from tests.
The preliminary interruption review does not count as final sign-off.

1. Senior software engineer — test startup, API, CSV errors, downloads and regressions.
2. Machine learning engineer — verify splits, leakage, predictions, metrics and limits.
3. Professional UI/UX designer — inspect rendered desktop and mobile views, accessibility,
   navigation, animation and visual consistency across all six pages.
4. University examiner — assess reproducibility, report, slides, demo and viva answers
   against the code and real evaluation results.

Collect four separate reports with verdict, severity, evidence, suggested fixes and
untested items. The lead fixes issues, reruns tests and requests re-review from affected
roles. Report each verdict and outstanding limitations in the final test report and
to the user. If agents are unavailable, keep this sign-off pending and continue other work.
