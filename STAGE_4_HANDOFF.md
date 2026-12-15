# Stage 4 handoff for Claude Code

Build a local command that reads a new, unlabeled CSV of recorded connections and writes one prediction per row. Stage 3 passed all 22 checks. Use the existing project environment and the fitted decision tree in `artifacts/stage3/model.joblib`. Load this trusted project artifact once per invocation. Stage 5 covers the Streamlit demo.

## Prediction command

Create `predict_csv.py` and document this invocation from the project folder. Supply a small unlabeled example at the input path shown below.

```powershell
.\.venv\Scripts\python.exe predict_csv.py data\example_unlabeled.csv predictions.csv
```

- Read the headers by name and trim surrounding whitespace. Accept columns in any order. For each record, pass the three numeric values to the tree in its training order: `duration_seconds`, `bytes_sent`, `bytes_received`. Duration is in seconds and may be fractional. Byte counts are whole numbers. All three values must be finite and nonnegative.
- Preserve input records, order and extra columns. Append a single `prediction` column containing `Normal` or `Suspicious`. Repeated records each get their own output row. Print the output path, record count and count per predicted class.
- Give a clear error and nonzero exit for missing or ambiguous required headers, a pre-existing `prediction` column, or invalid values. Identify the data row and field for a bad value. Protect the input from being used as the output. A failed prediction must leave any previous output intact.
- Reuse existing dependencies. Keep prediction separate from training and from the Stage 1 checker, which requires a label. The README should explain the input units, the meaning of a predicted label, and the limits of this historical model.

## Acceptance checks

1. Run the example command above. Include at least one zero, a fractional duration and a repeated row. Verify output columns, row order, duplicate preservation and both counts against the output CSV.
2. Use the saved held-out predictions as a reference. In a temporary folder, create an unlabeled input from all 25,195 held-out rows using only the three feature columns. Reorder the headers and pad the `bytes_sent` header with spaces. Run the new CLI. Compare each output prediction in order to `model_prediction` from the reference. Expect zero mismatches, 24,388 Normal and 807 Suspicious. Compare to the saved **predictions** here; `true_label` serves a different purpose.
3. Test a missing feature and a bad numeric value after a valid row. Confirm a useful message, nonzero exit, and no partial or overwritten result. Test that supplying the input path as output leaves the input intact.
4. Rerun `.\.venv\Scripts\python.exe verify_stage3.py data\prepared\nsl_kdd_train.csv artifacts\stage3`. Expect 22 of 22 checks and exit 0.

Report actual commands, results, exit codes, changed files and one short exercise for the user. Stop after CSV prediction and return the results for review.
