# ML upgrade • 16 December 2026

## Current branch and scope

Work resumed on `codex/grouped-recall-20261216` from `cf61671`. The original
branch `codex-ml-upgrade-wip` at `73f2f6e` and all four historical bundles are
preserved. The React dashboard is the sole UI. The user's current instruction
is local work only, with no merge or push. The primary question is whether
recall and accuracy both reach 90% on the original seed-42 test. Also report
the number and proportion of false alarms. Keep the five research objectives
below as selection constraints.

## Starting point and protocol

- [x] Inspected the new release on GitHub and disk at 67f8dde110682ed1960f4ce1f39b41e485c51baf. A verified standalone Git bundle in .checkpoints/before-ml-67f8dde.bundle protects the full history. The prior local ZIP (SHA-256 8844758baf810895e28140aac9bd205e890e1f91488307c62b75b32a78894428) remains untouched. Its reference build uses Windows line endings. The local working copy has different line endings, so direct byte verification against this checkout stopped at .gitattributes. CRC checks passed.
- [x] Rechecked dependencies, Stage 3 (22/22), Stage 6 (27/27) and dashboard export (38/38). Historical evaluation comes from KDDTrain+ only. Preserve all four original bundles and their evaluations.
- [x] Inspected the raw 41-column schema and compared training bytes to the existing mirror. Two versioned mirrors of KDDTest+ agree on SHA-256 fa46b0935342616aa83b7c2578db355b6a7aaabbc492248172c7a1e8b7ab8f84. The independent records are reserved. Only integrity checks precede the freeze.
- [x] Kept 100,778 rows for development and the original 25,195 for retrospective comparison. The all-zero group contains 45,449 attacks and 3,183 normal connections. Dropped only the always-zero outbound command field. The compact schema is a prespecified 16-field subset across volume, connection status, content and history windows.
- [x] Recovered 24 fitted scikit-learn comparisons. Checked source digests, file
  hashes, all row labels and group membership, all 99 thresholds, every fold,
  means and sample standard deviations. The training-only ranking chose
  c23 (16 fields, 0.20) and c24 (40 fields, 0.17), recommending c23.
- [x] XGBoost, LightGBM and CatBoost completed as benchmarks only. Verified
  all 27 grouped runs and a second partition (seed 2027) without reselecting.
  Compact recall 99.925%, accuracy 99.270% and false-positive rate 1.587%
  on the second partition. The fixed choices passed training-only CLI preflight
  for all six bundles and 7 protocol plus 8 inference tests.
- [x] Model freeze before test scoring. SHA-256 of `artifacts/ml_v1/freeze.json`
  is `582a7eb6a2e9fe5f7fdf99a5b8178698b0e3f0e3c3e97b047ab3cb472008db5c`.
  The manifest pins both bundles, trial records, all validation scores, the
  original four hashes, training sources and evaluation cohorts.
- [x] 17 December, step 1. Added `pre_evaluation.json` beside the untouched freeze.
  The evaluator now checks the scoring and partition source hashes before loading
  models. Python hashes normalize CRLF to LF. Evidence and model hashes use raw bytes.
  Added `verify_ml.py` so saved results can be checked without repeating inference.
  It checks the archive digest, rows, labels, rules, original matrices and any
  exported metrics. Pin the new archive hash immediately after the single run.
- [ ] Next action is one final scoring pass with the frozen manifest. Use the
  resulting score cache for reporting, never to select another trial or cutoff.
- [ ] Explain, verify, integrate, document, review and package.

## Selection rules fixed before experiments

Use common grouped folds on the original duration and two byte counts for every primary candidate. Attempt stratification without breaking the 48,632-row group. Compare a second grouping or seed on development rows as a sensitivity check. Fit every encoder, scaler, family and class weight using fold training rows only. Measure the pooled out-of-fold performance, fold metrics and variation. The same validation data selects and describes the threshold, so it is optimistic. No evaluation rows may be used to change the model or threshold.

Use a finite prespecified batch with fixed seeds, including a randomized sample of hyperparameters. Check 0.01 through 0.99 on training-only predictions and compare 0.50. Satisfying all five requirements comes first, then maximize recall, F2 and fewer false positives. If none qualify, minimize total shortfall in accuracy, precision, recall and F1 plus five times excess false-positive rate. These are explicit research preferences. No accuracy-only selection. Select a compact and an expanded CPU model from the scikit-learn options compatible with the existing laptop runtime. External boosters are research comparisons, with separate optional dependencies. Stop after this batch and sensitivity checks. Score the one recommended frozen package on KDDTest+ once, together with the four fixed historical references. Use the original grouped holdout only after freeze for retrospective comparison of both new pipelines. Never search the independent test data.

The original application's unfinished checks, including separate four-role application sign-off and browser verification of a new extraction, remain tracked in PROJECT_PROGRESS.md.
