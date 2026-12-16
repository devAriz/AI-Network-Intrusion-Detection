# ML upgrade • 16 December 2026

## Current branch and scope

Work resumed on `codex/grouped-recall-20261216` from `cf61671`. The original
branch `codex-ml-upgrade-wip` at `73f2f6e` and all four historical bundles are
preserved. The React dashboard is the sole UI. The user's current instruction
is local work only, with no merge or push. The primary question is whether
recall and accuracy both reach 90% on KDDTest+, the only clean test. Also report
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
- [x] 17 December, step 2. All six bundles agreed with the training preflight.
  Ran the final evaluation once after `f2a4c30`. Saved and pinned `scores.npz`
  in `2f7333b`. Report from that cache only. Keep all fitted models, the choice of
  `ml_compact` and both thresholds unchanged.
- [x] Step 3. Independently verified the score archive, both cohorts, row and
  label alignment and original confusion matrices with `verify_ml.py`.
- [x] Step 4. Exported results from the single saved archive, displayed the two
  datasets separately in Model Performance and completed the report and viva
  guide. The dashboard and initial regression results are recorded in `29e0c48`.
- [x] Step 5. Documented the final checks, independent reviews, follow-up fixes
  and local package in [the test report](documentation/FINAL_TEST_REPORT.md).

## Final results

**No model achieved both 90% recall and 90% accuracy on either set where it
was evaluated.** The frozen plan admits only the four originals and
`ml_compact` to the clean test. There is no KDDTest+ result for `ml_full`.
These scores describe labelled NSL-KDD records. An alert is an estimate.

Recall measures the fraction of attacks caught. False alarms are normal rows
flagged as suspicious, and the rate uses all actual normal rows as its denominator.
Precision measures the fraction of alerts that correspond to attacks.
TP and FN count attacks caught and missed. TN counts correctly cleared normal rows.
The original trees (`dt`) and forests (`rf`) use 3 or 9 (`ext`) inputs.

### KDDTest+ · only clean test

22,544 rows include 12,833 attacks (56.92%) and 9,711 normal records.
Always answering Normal gives 43.08% accuracy, zero recall and zero false alarms.

| Model | Recall | Accuracy | Both ≥90%? | False alarms / 9,711 | Precision | F1 | TP | FN | TN |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ml_compact | 80.54% | 84.66% | No | 962 (9.91%) | 91.49% | 85.67% | 10,336 | 2,497 | 8,749 |
| ml_full | — | — | Not evaluated | — | — | — | — | — | — |
| dt_3 | 69.91% | 81.52% | No | 305 (3.14%) | 96.71% | 81.16% | 8,972 | 3,861 | 9,406 |
| rf_3 | 70.74% | 82.10% | No | 281 (2.89%) | 97.00% | 81.81% | 9,078 | 3,755 | 9,430 |
| dt_ext | 71.70% | 82.58% | No | 296 (3.05%) | 96.88% | 82.41% | 9,201 | 3,632 | 9,415 |
| rf_ext | 71.58% | 79.93% | No | 878 (9.04%) | 91.28% | 80.24% | 9,186 | 3,647 | 8,833 |

At the fixed 0.20 cutoff, the compact model caught 1,364 more attacks than
the original three-input tree and raised 657 more false alarms. Its 9.91%
false-alarm rate exceeded the 2% target. None of the five met all five goals.

### KDDTrain+ · retrospective comparison

The 25,195 seed-42 rows include 1,532 attacks (6.08%) and 23,663 normal records.
Always answering Normal gives 93.92% accuracy, zero recall and zero false alarms.
Earlier errors on these rows were studied before the compact fields were fixed.
The 400-row held-out example also draws from these rows.

| Model | Recall | Accuracy | Both ≥90%? | False alarms / 23,663 | Precision | F1 | TP | FN | TN |
| --- | ---: | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| ml_compact | 63.45% | 93.90% | No | 977 (4.13%) | 49.87% | 55.85% | 972 | 560 | 22,686 |
| ml_full | 88.64% | 94.19% | No | 1,289 (5.45%) | 51.30% | 64.99% | 1,358 | 174 | 22,374 |
| dt_3 | 43.73% | 96.03% | No | 137 (0.58%) | 83.02% | 57.29% | 670 | 862 | 23,526 |
| rf_3 | 43.73% | 96.20% | No | 96 (0.41%) | 87.47% | 58.31% | 670 | 862 | 23,567 |
| dt_ext | 43.54% | 94.41% | No | 543 (2.29%) | 55.12% | 48.65% | 667 | 865 | 23,120 |
| rf_ext | 47.32% | 94.11% | No | 678 (2.87%) | 51.67% | 49.40% | 725 | 807 | 22,985 |

## Selection rules fixed before experiments

Use common grouped folds on the original duration and two byte counts for every primary candidate. Attempt stratification without breaking the 48,632-row group. Compare a second grouping or seed on development rows as a sensitivity check. Fit every encoder, scaler, family and class weight using fold training rows only. Measure the pooled out-of-fold performance, fold metrics and variation. The same validation data selects and describes the threshold, so it is optimistic. No evaluation rows may be used to change the model or threshold.

Use a finite prespecified batch with fixed seeds, including a randomized sample of hyperparameters. Check 0.01 through 0.99 on training-only predictions and compare 0.50. Satisfying all five requirements comes first, then maximize recall, F2 and fewer false positives. If none qualify, minimize total shortfall in accuracy, precision, recall and F1 plus five times excess false-positive rate. These are explicit research preferences. No accuracy-only selection. Select a compact and an expanded CPU model from the scikit-learn options compatible with the existing laptop runtime. External boosters are research comparisons, with separate optional dependencies. Stop after this batch and sensitivity checks. Score the one recommended frozen package on KDDTest+ once, together with the four fixed historical references. Use the original grouped holdout only after freeze for retrospective comparison of both new pipelines. Never search the independent test data.

See [project progress](PROJECT_PROGRESS.md) for the current handoff. The protocol
above records decisions made before scoring. Use `verify_ml.py` to check the
archive. The final evaluation is complete.
