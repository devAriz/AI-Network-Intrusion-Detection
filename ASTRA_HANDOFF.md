# Handoff to Astra: final evaluation of the frozen ML upgrade

**Completed on 17 December 2026.** The original handoff below records the state
before scoring. Do not repeat the evaluation. See the [final result](#final-evaluation-result)
and the [verification report](documentation/FINAL_TEST_REPORT.md).

Branch `codex/grouped-recall-20261216`, local only (not pushed, not merged).
Written 16 December 2026 by Claude Opus 5.5 after taking over from GPT-6.3 Astra / Codex.
Everything below was run in this session unless it says otherwise. **The final evaluation has
not been run.** No new model was scored on the 25,195-row held-out set or on `KDDTest+`;
`KDDTest+` was only hashed.

## 1. Blocker: resolve before the final evaluation (finding 8)

1. `ml_evaluate.py:86` tells the user to "Run verify_ml.py to check saved results", but
   **`verify_ml.py` does not exist** in this repository. After scoring there is no
   independent checker for `scores.npz`.
2. **The freeze does not cover the scoring code.** `ml_freeze.py:235-236` hashes only
   `ml_features.py`, `ml_train.py`, `ml_freeze.py` and `ml_metrics.py`. The files the final
   pass actually runs (`ml_evaluate.py`, and `predict_csv.py` / `model_catalog.py`, which
   `ml_evaluate.py` imports for loading, inference and the cohort lists) are not pinned.
   They could change between the freeze and the test without `--lock` noticing.
   In this session `predict_csv.py` changed only in one help-text line (the example file
   name, commit `6c15c46`) and `model_catalog.py` only in `UPGRADED_EXAMPLES` (same commit);
   `MODELS` and `UPGRADED_MODELS` are unchanged. Check with
   `git diff 7497aea -- predict_csv.py model_catalog.py ml_evaluate.py`.

Decide how to pin these files (for example, record their SHA-256 values in a separate,
dated note committed *before* scoring, since `freeze.json` itself must not change) and
whether to write `verify_ml.py`, before running the command in section 6.

## 2. How to report the results (finding 1)

- **Only `KDDTest+` counts as the clean test.** It has not been read except for its SHA-256.
- **The 25,195-row held-out result must be reported as retrospective.** It is not clean:
  the earlier models' mistakes on those rows were studied (`ml_history.py:348`) before the
  compact input list (`ml_features.py:26-32`) was fixed. `data/example_ml.csv` also holds
  400 of those held-out rows; it is now kept out of the dashboard and the submission ZIP
  (section 4).

## 3. Commits (this branch)

| Commit | What |
| --- | --- |
| `7497aea` | WIP: ML upgrade checkpoint before handover (Task 1, the staged work) |
| `09818fb` | WIP: dashboard edits made after staging, unfinished (Task 1) |
| `6c15c46` | Task 4: dashboard integration with no test scores, training example, packaging |
| `2f71a05` | Task 5: report and viva sections, "[final test result pending]" |
| (this file) | Task 6: this handoff |

## 4. What Task 4 changed

- `frontend/src/mlCatalog.js` no longer imports `ml.json` (which only exists after
  `ml_export.py`). It reads `frontend/src/data/ml_models.json`, written by the new
  `export_ml_catalog.py` from `freeze.json` + `trials.json` (read only). That file holds each
  model's name, inputs, threshold and one template row: **no test or validation scores**.
  `export_ml_catalog.py --check` confirms it matches the frozen bundles.
- The two models appear in **Analyze CSV** and **Alerts** with a "Final test pending" note
  in place of scores. The Overview is back to its `main` version (three files, four models);
  the held-out "expanded" dataset was removed from it.
- New example `data/example_ml_training.csv`: 400 training records, made with
  `ml_examples.py --write` (default `--source training`) and verified with `--verify`.
  SHA-256 `bdaa8c0b6f178d6a9e68af6e3ff51f542ac87e31aef54271c02fdb03d7cb86fa`. A Python test
  checks that none of its rows is among the 25,195 held-out row numbers (observed: 0 of 400).
- `package_submission.py`: added `mlCatalog.js`, `data/ml_models.json`,
  `mlAnalyze.test.js`, `ml-analyze.spec.js`, `export_ml_catalog.py` and the training
  example; `data/example_ml.csv` moved to `DEVELOPMENT_ONLY` (stays in Git for
  `ml_export.py`, never in the ZIP).
- `.gitattributes`: `ml_models.json` and the training example are kept with LF endings.

After the final evaluation, `ml_export.py` writes `ml.json`; switching the dashboard to show
the real scores is then a separate, reviewed change.

## 5. Task 2 findings (read-only review)

All hashes match the freeze: `freeze.json` raw SHA-256
`582a7eb6a2e9fe5f7fdf99a5b8178698b0e3f0e3c3e97b047ab3cb472008db5c`; study files, both
bundles, the four original references, `KDDTrain+` and `KDDTest+` match as raw bytes.
Selection reproduces from the saved scores with 0 mismatches (c23 compact at 0.20,
c24 full at 0.17, recommended `ml_compact`). No pre-freeze code path reads `KDDTest+` or the
held-out rows; encoders sit inside the fold pipelines; 0 held-out rows in `validation.npz`.

**Line-ending risk.** The four frozen code files are stored with Windows (CRLF) line
endings in this checkout (129, 1, 87 and 269 CRLF lines; `ml_freeze.py` is mixed). They match
the freeze only because `code_hash` (`ml_freeze.py:40-41`) converts CRLF to LF first.
The study JSON files, `.npz` and `.joblib` are compared as **raw bytes**. `.gitattributes`
keeps `artifacts/ml_v1/*.json` as LF and the binaries as binary, but any editor that re-saves
a JSON file with CRLF would make `--lock` fail. Don't open them in an editor that converts
line endings; check with `Get-FileHash` before running.

| # | Severity | Finding |
| --- | --- | --- |
| 1 | High | Held-out rows in `data/example_ml.csv`; the 25,195-row result is retrospective only (section 2). Dashboard part fixed in Task 4. |
| 2 | High | `mlCatalog.js` imported post-test `ml.json`. Fixed in Task 4. |
| 3 | Medium | Validation figures are optimistic: the threshold is chosen on the same out-of-fold scores that are reported (`ml_train.py:207,215`; `ml_metrics.py:66-72`). |
| 4 | Medium | Fold 1 (56,370 rows, 80.6% attacks) has a 5.7% false-alarm rate for c23, above the 2% target; pooling hides it (`ml_freeze.py:95-107`). |
| 5 | Medium | Grouping uses only the duration/bytes triple (`ml_train.py:116`), so validation mostly measures familiar attack types. |
| 6 | Medium | Knowledge leak into the retrospective holdout (`ml_history.py:348` before `ml_features.py:26-32`). |
| 7 | Low | Second partition changes only the seed (2027), though `ML_PROGRESS.md:38` says "second grouping or seed" (`ml_freeze.py:206`). |
| 8 | **Blocker** | Missing `verify_ml.py`; scoring code not covered by the freeze (section 1). |

## 6. The one final evaluation (for Astra only; not run)

After section 1 is resolved, from the project folder:

```powershell
.\.venv312\Scripts\python.exe ml_evaluate.py --lock 582a7eb6a2e9fe5f7fdf99a5b8178698b0e3f0e3c3e97b047ab3cb472008db5c --dry-run   # training preflight only
.\.venv312\Scripts\python.exe ml_evaluate.py --lock 582a7eb6a2e9fe5f7fdf99a5b8178698b0e3f0e3c3e97b047ab3cb472008db5c             # the one scoring pass
.\.venv312\Scripts\python.exe ml_export.py                                                                                        # report + ml.json
```

`ml_evaluate.py` refuses to overwrite an existing `scores.npz`. Use the scores for reporting
only, never to choose another trial or threshold.

## 7. Test outputs

### Task 3 (before Task 4; failed, so work stopped there as rule 5 requires)

- Python: `Ran 61 tests ... FAILED (failures=1)`: the packaging coverage test listed 3
  tracked files that were not packaged (`frontend/browser/ml-analyze.spec.js`,
  `frontend/src/mlCatalog.js`, `frontend/tests/mlAnalyze.test.js`).
- `verify_stage3.py`: 22 of 22 checks passed. `verify_stage6.py`: 27 of 27.
  `verify_overview_data.py`: 38 of 38.
- `npm test`: pass 6, fail 5 (`Cannot find module ...frontend\src\data\ml.json`).
- `npm run build`: failed on the same missing file.

### Task 4 (after the changes)

All run after the changes, copied from the real runs (logs in `.verification/opus/`:
`task4-checks.log`, `task4-browser.log`):

- `verify_stage3.py`: `22 of 22 checks passed.` `verify_stage6.py`: `27 of 27 checks passed.`
  `verify_overview_data.py`: `38 of 38 checks passed.` (original four models unchanged)
- `export_ml_catalog.py --check`: `OK: frontend\src\data\ml_models.json matches the frozen models.`
- Python: `Ran 62 tests ... OK` (includes the new test that the training example has no
  held-out rows, and the packaging coverage test).
- `npm test`: `tests 46, pass 46, fail 0`.
- `npm run build`: `built in 2.03s`, exit 0.
- `npx playwright test ml-analyze.spec.js` (dashboard server running): `5 passed (2.8m)`.
  For both `ml_compact` and `ml_full`, the dashboard's predictions CSV and alerts CSV were
  byte-identical to `predict_csv.py` on the template and on the training example.
- Full browser suite: `59 passed (6.4m)`, exit 0.

## 8. Unfinished

- Section 1 blocker (Astra).
- The final evaluation, `ml_export.py`, and then showing the real scores in the dashboard
  and filling every "[final test result pending]" in `documentation/PROJECT_REPORT.md` §9.6
  and `documentation/VIVA_GUIDE.md` questions 67–71.
- `ML_PROGRESS.md` still lists "Explain, verify, integrate, document, review and package"
  as open; the integration and documentation parts are done up to the pending test.
- No independent `architect-reviewer` pass was run on the Task 4 diff.

## Final evaluation result

On 17 December 2026, after commit `f2a4c30`, all six models passed the training
preflight. The single locked scoring run saved `artifacts/ml_v1/scores.npz`
with SHA-256 `a7fb7a7318e5bb229fd44b3a0e370dfa6b6201d7faa3b37c853f92994f48e765`.
The selection, thresholds and freeze are unchanged. KDDTest+ is the only clean
test and covers the four originals and `ml_compact`. The 25,195-row comparison
is retrospective and also includes `ml_full`. Sections 6 and 8 above describe
the earlier handoff. Use `verify_ml.py` and `ml_export.py` on the cache only.

No tested model reached both 90% targets. On KDDTest+, `ml_compact` reached
80.54% recall and 84.66% accuracy, with 962 false alarms among 9,711 normal
rows (9.91%). See [all six models and both cohorts](ML_PROGRESS.md#final-results).
