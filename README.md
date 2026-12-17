# AI-Based Network Intrusion Detection System

A first-semester group project. It reads records of network connections from a CSV file
(how long each lasted, how many bytes were sent and received) and labels each one
**Normal** or **Suspicious** with a machine-learning model trained on the public NSL-KDD
dataset. Everything runs offline on your own computer. A Suspicious label is a flag for a
person to review, not proof of an attack.

## Start here

| I want to… | Go to |
|------------|-------|
| Install it on a new computer | [documentation/INSTALLATION_GUIDE.md](documentation/INSTALLATION_GUIDE.md) |
| Start the dashboard | Run `.\start_dashboard.cmd` in PowerShell from this folder (or double-click it), then open http://127.0.0.1:8765. Stop it with Ctrl+C. |
| Read about the project | [documentation/README.md](documentation/README.md), the index of the report, architecture, test report, demo script, presentation and viva guides and slides |
| See what was tested and the results | [documentation/FINAL_TEST_REPORT.md](documentation/FINAL_TEST_REPORT.md) |
| See how each stage was built and checked | [documentation/DEVELOPMENT_HISTORY.md](documentation/DEVELOPMENT_HISTORY.md) |

The dashboard has six views: **Overview** (the records in an interactive 3-D field),
**Analyze CSV** (label your own file with any of six models), **Alerts**, **Attack
Statistics**, **Model Performance** and **About the Model**. The same predictions are
available from the command line (`predict_csv.py`); the dashboard's downloads are byte for
byte the command line's output.

## Results

**No model reached both 90% recall and 90% accuracy.** On KDDTest+, the only
clean test, the compact forest caught 10,336 of 12,833 attacks (80.54% recall)
at 84.66% accuracy. It flagged 962 of 9,711 normal records (9.91%). The frozen
plan included the four original models and this 16-input forest. The 40-input
forest has no KDDTest+ score.

Open **Model Performance** to switch between datasets or download both sets of
scores. See [section 9.6 of the project report](documentation/PROJECT_REPORT.md#96-model-upgrade-and-final-evaluation)
for every model, including precision, F1, confusion counts and the comparison with validation.

### Original four models · retrospective

These 25,195 records from KDDTrain+ include 23,663 normal connections and 1,532
attacks. Mistakes on this split were studied before choosing the compact fields.
The two newer models scored 63.45% recall and 93.90% accuracy (977 false alarms,
4.13%) for the compact model, and 88.64% recall and 94.19% accuracy (1,289 false
alarms, 5.45%) for the full model.

| Model | Inputs | Accuracy | Attacks caught (of 1,532) | False alarms | Precision |
|-------|-------:|---------:|--------------------------:|-------------:|----------:|
| Baseline (always Suspicious) | 0 | 6.1% | 1,532 | 23,663 | 6.1% |
| Decision tree, 3 inputs (the default) | 3 | 96.0% | 670 (43.7%) | 137 | 83.0% |
| Random forest, 3 inputs | 3 | 96.2% | 670 (43.7%) | 96 | 87.5% |
| Decision tree, 9 inputs | 9 | 94.4% | 667 (43.5%) | 543 | 55.1% |
| Random forest, 9 inputs (chosen in validation) | 9 | 94.1% | 725 (47.3%) | 678 | 51.7% |

**Read this table carefully.** Most held-out records are normal, so a "model" that always
answers Normal would already be 93.9% accurate while catching no attacks. The column that
matters most is **attacks caught** (also called *recall*). Each of the original four
caught fewer than half here. *Precision* is the share of flagged records that really were attacks. The
[project report](documentation/PROJECT_REPORT.md) explains why, and which attacks are missed.

## Quick start (Windows PowerShell)

Open PowerShell in this folder (in VS Code: **Terminal → New Terminal**). Install once:

```powershell
py -3.12 -m venv .venv312
.\.venv312\Scripts\python.exe -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
```

You need Python 3.12 and Node.js; the [installation guide](documentation/INSTALLATION_GUIDE.md)
explains each step and what to do if one fails. Then start the dashboard:

```powershell
.\start_dashboard.cmd
```

The Overview opens on the classroom demo: **4 of 7** records Suspicious (57.1%).

**From the command line.** Check a file's columns (Stage 1), then label a file (Stage 4):

```powershell
.\.venv312\Scripts\python.exe check_csv.py data\practice_traffic.csv          # OK, 7 rows, exit code 0
.\.venv312\Scripts\python.exe check_csv.py data\practice_missing_column.csv   # error naming bytes_received, exit code 1
.\.venv312\Scripts\python.exe predict_csv.py data\example_unlabeled.csv predictions.csv   # Normal 3, Suspicious 4
.\.venv312\Scripts\python.exe predict_csv.py data\example_unlabeled.csv predictions.csv --model artifacts\stage6\rf_3features.joblib
```

`$LASTEXITCODE` shows the exit code of the last command. `predict_csv.py` adds a `prediction`
column and refuses files with a missing column or a bad value (try
`data\example_invalid.csv`), naming the row and column at fault. The 9-input models need all
nine columns, as in `data\example_extended.csv`.

## The dataset (NSL-KDD, Stage 2)

| Item | Details |
|------|---------|
| Publisher | Canadian Institute for Cybersecurity (CIC), University of New Brunswick |
| Dataset | NSL-KDD (2009), an improved version of KDD Cup 1999 with duplicate records removed |
| Dataset page | https://www.unb.ca/cic/datasets/nsl.html |
| Usage terms | From the CIC page: "You may redistribute, republish, and mirror the ISCX NSL-KDD dataset in any form. However, any use or redistribution of the data must include a citation to the NSL-KDD dataset and the paper referenced below." |
| Required citation | M. Tavallaee, E. Bagheri, W. Lu, and A. Ghorbani, "A Detailed Analysis of the KDD CUP 99 Data Set," IEEE CISDA, 2009. |
| Files used | `KDDTrain+.txt` (125,973 records) and the separate `KDDTest+.txt` (22,544 records) |

The data is simulated military network traffic recorded in 1998: good for learning, but
modern traffic looks different. CIC's page has no working download link, so we used a public
mirror (the licence allows mirrors). The submission ZIP already contains both raw files
(`KDDTrain+.txt` and `KDDTest+.txt`). To download `KDDTrain+.txt` yourself (or follow
[documentation/INSTALLATION_GUIDE.md](documentation/INSTALLATION_GUIDE.md#5-reproduce-the-training)
for both files, including `KDDTest+.txt` SHA-256 `FA46B0935342616AA83B7C2578DB355B6A7AAABBC492248172C7A1E8B7AB8F84`):

```powershell
New-Item -ItemType Directory -Force data\raw
Invoke-WebRequest -Uri "https://raw.githubusercontent.com/jmnwong/NSL-KDD-Dataset/master/KDDTrain%2B.txt" -OutFile "data\raw\KDDTrain+.txt" -UseBasicParsing
Get-FileHash "data\raw\KDDTrain+.txt" -Algorithm SHA256
```

The hash must be `1B86D2F957B33082081BBA410FE129B475EFEBCC13C9014C3F447C8271AADF95`. If it
is different, don't use the file.

**How each column is made** (by `prepare_data.py`):

| Our column | Source field | Meaning |
|------------|--------------|---------|
| `duration_seconds` | `duration` (1st field) | Length of the connection in seconds |
| `bytes_sent` | `src_bytes` (5th field) | Bytes from the computer that started the connection |
| `bytes_received` | `dst_bytes` (6th field) | Bytes sent back by the other computer |
| `label` | label (42nd field) | `normal` becomes **Normal**; any of the 22 documented attack names becomes **Suspicious** |

The 9-input models also use six more documented basic fields (`prepare_extended.py`):
protocol, service, flag, land, wrong fragments and urgent packets.

## How the models were trained and tested

- **Split (seed 42).** Within KDDTrain+, records with identical duration and byte counts
  stayed together. We used 100,778 rows for training and 25,195 for retrospective comparison.
- **Choosing settings.** Five grouped folds on the training records compared the original
  forests. Four grouped folds compared the upgrades. The frozen compact and full forests
  use thresholds of 0.20 and 0.17. We scored KDDTest+ once after freezing the selection.
- **Limits.** The data represents simulated 1998 traffic. The proportion of attacks varies
  substantially across the training, retrospective and clean datasets.

Use the [installation guide](documentation/INSTALLATION_GUIDE.md#5-reproduce-the-training)
for missing files in a Git clone. Keep the original bundles and score cache intact.

## Checking that everything works

```powershell
.\.venv312\Scripts\python.exe -m unittest discover -s tests
.\.venv312\Scripts\python.exe verify_stage3.py data\prepared\nsl_kdd_train.csv artifacts\stage3
.\.venv312\Scripts\python.exe verify_stage6.py
.\.venv312\Scripts\python.exe verify_overview_data.py         # 38 of 38 checks passed
.\.venv312\Scripts\python.exe verify_ml.py                    # checks cached scores without inference
.\.venv312\Scripts\python.exe export_ml_catalog.py --check
npm.cmd --prefix frontend test
```

The browser tests (`npm run test:browser` in `frontend`, with the dashboard running) check
every page in Microsoft Edge. All results, with the real output, are in the
[final test report](documentation/FINAL_TEST_REPORT.md).

## Files

| File | What it is |
|------|------------|
| `README.md` | This guide. |
| `documentation/` | The project report, architecture, installation guide, test report, development history, demo script, presentation and viva guides, group roles and the 14-slide deck. |
| `start_dashboard.cmd` | One-command start for the dashboard on Windows. |
| `package_submission.py` | Builds the submission ZIP from a reviewed list of files and checks it. |
| `artifacts/ml_v1/` | Frozen models, grouped validation, pre-evaluation source lock, one-time score cache and evaluation report. |
| `verify_ml.py`, `ml_export.py` | Verify and report from the cache without running the models again. |
| `export_ml_catalog.py` | Writes and verifies `frontend/src/data/ml_models.json` against the frozen models. |
| `MODEL_COMPARISON.csv` | Labelled training validation, retrospective and clean results. |
| `data/example_ml_training.csv` | Wider example for both upgrades. See the [feature guide](documentation/FEATURE_GUIDE.md). |
| `pipeline_files.py` | Safe file writing shared by the preparation scripts (restores the old files if a write fails). |
| `validation_sensitivity.py` | A training-only experiment: how combining the five validation folds affects which forest wins. |
| `tests/` | Python tests (`unittest`) for preparation, prediction, the local API and packaging. |
| `check_csv.py` | Stage 1 script. It checks a CSV's columns, shows a preview and counts the rows. |
| `data/practice_traffic.csv` | A good practice file with all required columns (made-up data). |
| `data/practice_missing_column.csv` | A broken practice file with `bytes_received` missing, used to demonstrate the error. |
| `prepare_data.py` | Stage 2 script. It converts the raw public dataset into our 4-column CSV. |
| `data/raw/KDDTrain+.txt` | The raw NSL-KDD training input (see "The dataset" above). The script never changes it. |
| `data/raw/KDDTest+.txt` | The raw NSL-KDD independent test input (22,544 records). |
| `data/prepared/nsl_kdd_train.csv` | The prepared, labeled CSV created by `prepare_data.py`. |
| `requirements.txt` | Pinned Python packages: scikit-learn and the libraries it uses, and pandas. |
| `train_model.py` | Stage 3 script. It splits the data, trains the model, compares it with a baseline and saves the results. |
| `verify_stage3.py` | Stage 3 checker. It independently re-checks everything `train_model.py` saved. |
| `artifacts/stage3/` | Saved model (`model.joblib`), results (`evaluation.json`) and held-out predictions (`heldout_predictions.csv`). |
| `predict_csv.py` | Stage 4 script. It reads an unlabeled CSV and adds a `prediction` column. |
| `data/example_unlabeled.csv` | A small made-up unlabeled example (no `label` column). |
| `prepare_extended.py` | Stage 6 script. Adds the six extra documented basic fields to the prepared data. |
| `data/prepared/nsl_kdd_train_extended.csv` | The prepared data with all nine basic fields, label and attack name. |
| `train_compare.py` | Stage 6 script. Compares baseline, decision tree and random forest fairly. |
| `verify_stage6.py` | Stage 6 checker. Independently re-checks everything `train_compare.py` saved. |
| `artifacts/stage6/` | Stage 6 models (`*.joblib`), results (`evaluation.json`) and held-out predictions. |
| `make_demo_data.py` | Stage 6 script. Creates the two extra demo files below. |
| `data/example_extended.csv` | The seven made-up example rows plus the six extra fields (for the 9-input models). |
| `data/demo_heldout_sample.csv` | 400 real recorded NSL-KDD held-out records, labels removed. |
| `data/example_invalid.csv` | A made-up file with one bad value (`-20` in row 2), for demonstrating the error message. |
| `serve_dashboard.py` | Runs the React dashboard and its local prediction API together. Uploaded files stay in memory and are never saved. |
| `model_catalog.py` | The list of models and example files the dashboard offers, shared by the export and the API. |
| `export_overview_data.py` | Writes `frontend/src/data/overview.json`, the demo predictions and held-out results the Overview shows. |
| `verify_overview_data.py` | Checks `overview.json` against `predict_csv.py` and `artifacts/stage6/evaluation.json`. |
| `frontend/` | The React/Vite dashboard (six views); see [frontend/README.md](frontend/README.md). Its packages go in `frontend/node_modules/`, created by `npm ci`. |
| `.venv312/` | The project's private Python environment. Created by you (see the installation guide), never edited by hand. |

Development notes from building the project with AI coding assistants (`AGENTS.md`,
`ASTRA_HANDOFF.md`, `CLAUDE.md`, `HANDOFF.md`, `OPUS_HANDOFF.md`, `PROJECT_PROGRESS.md`,
`ML_PROGRESS.md`, `STAGE_2_HANDOFF.md`, `STAGE_4_HANDOFF.md`), the unused 40-column
retrospective holdout sample (`data/example_ml.csv`), and the retired build scripts
(`run-build.ps1`, `check-stage.ps1`; don't run them) are kept in the Git repository as a
record. They are not part of the submission ZIP and you don't need them to use the project.
