# Stage 2 handoff for Claude Code

Read `CLAUDE.md` and the two demos in `README.md`. Complete the preview fix first. Once its checks pass, select and prepare a documented public network-traffic dataset. Stage 2 ends with a checked, labeled CSV. Model training and evaluation belong to Stage 3.

## 1. Fix the blank preview cell

In `check_csv.py`, validation strips whitespace from a copy of the header names. The CSV reader still uses the original names as keys. A header with a space on either side of `bytes_sent` passes validation, but its preview cell is blank. Make the reader use the same trimmed names that validation uses before it reads the data rows.

Run this regression check in PowerShell from the project folder. It copies the practice data to a temporary file and pads just the header. Run it before and after the fix.

```powershell
$fixture = New-TemporaryFile
try {
    (Get-Content data\practice_traffic.csv) -replace 'bytes_sent', ' bytes_sent ' |
        Set-Content -LiteralPath $fixture.FullName -Encoding ascii
    python check_csv.py $fixture.FullName
    $LASTEXITCODE
} finally {
    Remove-Item -LiteralPath $fixture.FullName
}
```

After the fix, verify the second preview field shows **320, 850, and 60** in that order. A successful exit alone misses this bug. Verify the row count is 7 and the exit code is 0. Then run both original README demos. The plain `bytes_sent` header must show the same three values. The missing-column demo must still name `bytes_received` and exit with 1.

## 2. Select and prepare the data

1. Choose a manageable public dataset with labeled connection records. Check the publisher's field definitions before choosing it. Each record must supply duration, bytes in both directions, and a label with a documented meaning. Use a reproducible subset if the full release is large.
2. In the README, record the publisher, dataset name and release, source and field-definition links, usage terms, exact input file or split, and any subset rule. Give PowerShell steps a beginner can follow to obtain that input. Keep the practice files intact and the raw input separate from the prepared CSV.
3. Write a small preparation script using Python's standard library. Output the columns `duration_seconds,bytes_sent,bytes_received,label` in that order. Document the source field for each column, the duration unit conversion, and which endpoint counts as the sender. Map documented benign and attack labels to `Normal` and `Suspicious`. Count and explain exclusions, including unknown labels or missing or invalid measurements. Preserve legitimate zero values.
4. Run the script and record the exact command and output path. Report how many source records were considered, how many were excluded by reason, how many were written, and how many have each output label. Verify that the counts reconcile and that the prepared file contains both classes. Run `check_csv.py` on it and confirm its row count agrees. Trace one preview row back to its source to check the byte directions, duration and label.

## 3. Return the handoff for review

Report the actual output from the preview checks, both README demos and the dataset checks. List the files the user should see in VS Code, give one small exercise using the prepared CSV, and finish with a short summary the user can paste into Codex. If a download or check fails, report the exact blocker and which results remain unverified. Stop after Stage 2 and wait for review.
