# Installation guide for Windows

For the submission ZIP, choose **Extract All**, open the extracted **NIDS** folder, then
open PowerShell there. In a Git clone, open PowerShell in the repository folder.
All commands start in the folder containing `start_dashboard.cmd` and `requirements.txt`.
Run each block in order. Stop if a command fails unexpectedly.

**To run the dashboard, complete steps 1–3.** Both the ZIP and the Git clone include
six saved models, five examples for **Analyze CSV** and the saved evaluation results.
No training or dataset download is needed to use the dashboard. The ZIP also includes
both raw NSL-KDD files, both prepared CSVs and the original held-out prediction files.
A fresh Git clone needs [step 5](#5-reproduce-the-training) for the full Python checks.

## 1. Check the tools

Use Windows 10 or 11 with [Python 3.12](https://www.python.org/downloads/windows/),
[Node.js with npm](https://nodejs.org/en/download) and a current browser. The browser
tests use Microsoft Edge. Allow at least 1 GB of free space and internet access for the
first package installation. Once built, the dashboard can run offline.

```powershell
Get-Item .\start_dashboard.cmd, .\requirements.txt
py -3.12 --version
node --version
npm.cmd --version
```

Use Node 20.19 or later in the 20.x series, or Node 22.12 or newer. The recorded setup
used Python 3.12.14, Node 26.12.1 and npm 12.2.1; the Python checks were repeated with
Python 3.12.10 from python.org (the installer that `winget install Python.Python.3.12`
downloads), with the same results. (That npm was installed separately;
Node 26.12.1 itself comes with npm 11.20.0, so `npm.cmd --version` may print either.)
If a command is missing, install the corresponding tool and open a new PowerShell window.

## 2. Install the packages and build the dashboard

A *virtual environment* keeps this project's Python packages separate. Calling its Python
directly avoids changing PowerShell's script policy. If `.venv312` already contains a
working Python 3.12 environment, skip the first line.

```powershell
py -3.12 -m venv .venv312
.\.venv312\Scripts\python.exe -m pip install -r requirements.txt
.\.venv312\Scripts\python.exe -m pip check
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
```

`pip check` should report **No broken requirements found.** The
[Python requirements](../requirements.txt) pin scikit-learn 1.9.1 and the packages it
needs (NumPy 2.5.5, SciPy 1.18.1, joblib 1.6.0, threadpoolctl 3.8.0), plus pandas 3.1.1.
The saved models were made with exactly these versions. `npm.cmd ci` reinstalls the web packages from the
[lock file](../frontend/package-lock.json). The build creates `frontend\dist`.
Keep the supplied local model files. Loading a model from an unknown source can run code.

## 3. Start and try the dashboard

```powershell
.\start_dashboard.cmd
```

The launcher checks `.venv312` first, then `.venv`, then the Python 3.12 launcher.
It opens [the local dashboard](http://127.0.0.1:8765/). The React interface and Python
server run on this computer. Python processes uploaded CSVs in memory. Only files you
choose to download are saved. Keep the terminal open.
After setup, this single command or a double-click on `start_dashboard.cmd` is enough.
Use **Ctrl+C** in the server window to stop it.

1. **Overview** opens on **Classroom demo, 3 columns** with **Decision tree · 3 features**.
   Expect **4 of 7** Suspicious (57.1%). Overview uses saved results.
2. Open **Analyze CSV**. With its own model menu on **Decision tree · 3 features**, choose
   **Try an example CSV → Classroom demo, 3 columns**. This runs Python. Expect four
   flags, on rows **2, 4, 6 and 7**.
3. In **Analyze CSV**, choose **Random forest · 3 features** and wait for the new result.
   Row 4 changes to Normal. Open **Alerts** and expect **three** alerts, rows **2, 6 and 7**.
4. Select **Group by inputs**. Rows 2 and 6 have identical input values. A flag is a
   prediction that needs review. The example has no true labels to check accuracy against.
5. Return to **Analyze CSV**. Try **Training example, 40 columns** with the 16-input
   compact or 40-input expanded model. These 400 rows came from training. Use
   **Model Performance** to see how well the models detected attacks on other records.

**Optional launch modes.** Stop the first server before trying another command on its port.
To start the same built page without opening a browser, run
`.\.venv312\Scripts\python.exe serve_dashboard.py --no-browser --no-build`.
This is the project's only dashboard. An earlier Streamlit version was removed on
16 December 2026; its code is in the Git history (see
[the development history](DEVELOPMENT_HISTORY.md#stage-5-the-first-dashboard-retired)).

## 4. Check the command line independently

Open another PowerShell window in the project folder. A new folder for each run keeps
earlier results safe. The command-line program can replace an existing output on success.

```powershell
$python = (Resolve-Path .\.venv312\Scripts\python.exe).Path
$demo = New-Item -ItemType Directory -Path (Join-Path .verification ([guid]::NewGuid().ToString('N')))
& $python check_csv.py data\practice_traffic.csv
& $python predict_csv.py data\example_unlabeled.csv "$demo\tree.csv"
& $python predict_csv.py data\example_unlabeled.csv "$demo\forest.csv" --model artifacts\stage6\rf_3features.joblib
Import-Csv "$demo\tree.csv" | Select-Object connection_id, prediction
Import-Csv "$demo\forest.csv" | Select-Object connection_id, prediction
& $python predict_csv.py data\example_invalid.csv "$demo\invalid.csv"
$LASTEXITCODE
Test-Path -LiteralPath "$demo\invalid.csv"
```

Expect seven practice rows. The two prediction files should match the tree and forest
rows in step 3. The last prediction intentionally fails on `bytes_sent` = −20 in data row 2.
Expect exit code `1` and `False` for the output check. A zero exit code means success.
`check_csv.py` expects a training `label` column. Use `predict_csv.py` for unlabelled files.

## 5. Reproduce the training

**ZIP users can go straight to [step 6](#6-run-the-tests).** In a Git clone, get both
raw files below to check the saved scores. For the full test suite, continue through
the scratch run to restore the missing CSVs. Use one PowerShell window for step 5.

The final evaluation ran once. Keep `artifacts\ml_v1` intact. Do not repeat model
selection, change thresholds or run `ml_evaluate.py` again. The training commands
below reproduce only the four original models in a separate folder.

### Get and verify both source files

The [University of New Brunswick dataset page](https://www.unb.ca/cic/datasets/nsl.html)
describes NSL-KDD and its terms. This block downloads only missing files from the
[jmnwong mirror](https://github.com/jmnwong/NSL-KDD-Dataset). It checks both files
against their recorded SHA-256 checksums, fingerprints of the exact file contents.
Stop if either differs. Keep citations to NSL-KDD and
Tavallaee et al. (2009) with any use or redistribution, as in the
[report references](PROJECT_REPORT.md#references).

```powershell
$python = (Resolve-Path .\.venv312\Scripts\python.exe).Path
$rawDir = Join-Path (Get-Location) 'data\raw'
New-Item -ItemType Directory -Force -Path $rawDir -ErrorAction Stop | Out-Null
$sources = @(
    @{
        Name = 'KDDTrain+.txt'
        Url = 'https://raw.githubusercontent.com/jmnwong/NSL-KDD-Dataset/master/KDDTrain%2B.txt'
        Hash = '1b86d2f957b33082081bba410fe129b475efebcc13c9014c3f447c8271aadf95'
    }
    @{
        Name = 'KDDTest+.txt'
        Url = 'https://raw.githubusercontent.com/jmnwong/NSL-KDD-Dataset/master/KDDTest%2B.txt'
        Hash = 'fa46b0935342616aa83b7c2578db355b6a7aaabbc492248172c7a1e8b7ab8f84'
    }
)
foreach ($source in $sources) {
    $path = Join-Path $rawDir $source.Name
    if (-not (Test-Path -LiteralPath $path)) {
        Invoke-WebRequest -Uri $source.Url -OutFile $path -UseBasicParsing -ErrorAction Stop
    }
    if ((Get-FileHash -LiteralPath $path -Algorithm SHA256 -ErrorAction Stop).Hash -ne $source.Hash) {
        throw "Unexpected checksum for $path. Stop and check the source."
    }
    Write-Output "Verified $path"
}
$raw = Join-Path $rawDir 'KDDTrain+.txt'
```

For the saved scores alone, run the first two commands in [step 6](#6-run-the-tests)
now. The original training scripts below read only `KDDTrain+.txt`.

### Train the original models in a separate folder

`train_compare.py` reads the Stage 3 model and held-out predictions under
`artifacts\stage3` in its working folder. Run a copy of the scripts in a new folder so
those paths point to the fresh tree. The comparison fits many forests and can take several
minutes. The folder name printed at the end identifies this run.

```powershell
$run = (New-Item -ItemType Directory -Path (Join-Path .verification ([guid]::NewGuid().ToString('N')))).FullName
Copy-Item -Path .\*.py -Destination $run -ErrorAction Stop
Push-Location -LiteralPath $run
try {
    $basic = 'data\prepared\nsl_kdd_train.csv'
    $extended = 'data\prepared\nsl_kdd_train_extended.csv'
    & $python prepare_data.py $raw $basic
    if ($LASTEXITCODE) { throw 'Preparation failed.' }
    & $python prepare_extended.py $raw $basic $extended
    if ($LASTEXITCODE) { throw 'Extended preparation failed.' }
    & $python train_model.py $basic artifacts\stage3 --seed 42
    if ($LASTEXITCODE) { throw 'Tree training failed.' }
    & $python verify_stage3.py $basic artifacts\stage3
    if ($LASTEXITCODE) { throw 'Tree verification failed.' }
    & $python train_compare.py $extended artifacts\stage6
    if ($LASTEXITCODE) { throw 'Model comparison failed.' }
    & $python verify_stage6.py
    if ($LASTEXITCODE) { throw 'Comparison verification failed.' }
    Get-FileHash -Algorithm SHA256 -Path artifacts\stage3\heldout_predictions.csv, artifacts\stage6\heldout_predictions.csv | Format-List
} finally {
    Pop-Location
}
$run
```

Expected counts are 125,973 rows, 0 excluded, 67,343 Normal and 58,630 Suspicious.
Seed 42 gives 100,778 training rows and 25,195 held-out rows for the retrospective
comparison. Compare the two hashes in order
with these reference values for the supplied prediction files.

| File | SHA-256 |
|---|---|
| Stage 3 | `5E079F10F6401765A22FFA5BA9CC90DD4E24D1C6414BB769629076D657FF1C43` |
| Stage 6 | `739E424A225DD91BF8DCC710A36EC69B1C925049E86518FDF1BF1EA216B4031B` |

### Fill missing CSVs in a Git clone only

After both verifiers pass and the hashes match, copy only missing CSVs into place.
This step leaves existing CSVs, the trusted `.joblib` files and both `evaluation.json` files
alone. The next checks will run against the original models.

```powershell
New-Item -ItemType Directory -Force -Path data\prepared | Out-Null
$files = @($basic, $extended, 'artifacts\stage3\heldout_predictions.csv', 'artifacts\stage6\heldout_predictions.csv')
foreach ($file in $files) {
    if (-not (Test-Path -LiteralPath $file)) {
        Copy-Item -LiteralPath (Join-Path $run $file) -Destination $file -ErrorAction Stop
    }
}
```

## 6. Run the tests

Run these from the project folder. The first command checks the locked files, row
order and labels, then recomputes metrics from `artifacts\ml_v1\scores.npz` without
running predictions. The second checks the dashboard catalogue against the compact
and expanded models. Both leave the saved results unchanged.

The remaining checks also need the prepared CSVs and original predictions from the
ZIP or step 5. Inside an extracted submission ZIP (where there is no `.git` folder),
`unittest` reports `OK (skipped=1)` because the Git-index packaging coverage check
intentionally skips. Allow several minutes and compare the output with the
[final test report](FINAL_TEST_REPORT.md).

```powershell
.\.venv312\Scripts\python.exe verify_ml.py
.\.venv312\Scripts\python.exe export_ml_catalog.py --check
.\.venv312\Scripts\python.exe verify_stage3.py data\prepared\nsl_kdd_train.csv artifacts\stage3
.\.venv312\Scripts\python.exe verify_stage6.py
.\.venv312\Scripts\python.exe verify_overview_data.py
.\.venv312\Scripts\python.exe -m unittest discover -s tests
npm.cmd --prefix frontend test
```

Expect six models in the retrospective comparison of 25,195 KDDTrain+ rows.
KDDTest+ is the only clean test. It covers 22,544 rows and five models, the four
originals and the compact model. The expanded model has no KDDTest+ score.

For the browser and motion checks keep the dashboard from step 3 running in its own
window. Use a second PowerShell window at the project folder.

```powershell
npm.cmd --prefix frontend run test:browser
node frontend\browser\motion-check.mjs
```

## Troubleshooting

| Symptom | What to do |
|---|---|
| Missing Python or packages | Repeat step 2 with Python 3.12 and check `pip check`. |
| A blocked DLL or library import | Confirm you are using `.venv312`. If Windows still blocks a file, ask the computer administrator for help. Leave Windows security settings enabled. |
| npm missing or scripts disabled | Install Node.js with npm, reopen PowerShell and use `npm.cmd`. |
| Port 8765 already in use | If this is your dashboard, reuse its window or stop it with **Ctrl+C**. Otherwise identify the program before sending a file. |
| Prediction server unreachable | Start `.\start_dashboard.cmd`, open the address printed by Python and press **Try again**. |
| A file is refused | Read the indicated column or row. Compare the file with **Download a template** on Analyze CSV. Use UTF-8 and select a model whose required inputs are present. |
| A verifier reports missing files | Check that the whole ZIP was extracted. In a Git clone, complete step 5 and confirm you are back in the project folder. |
