# AI-Based Network Intrusion Detection System

A first-semester group project. It reads records of network connections from a CSV file
(how long each lasted, how many bytes were sent and received) and labels each one
**Normal** or **Suspicious** with a machine-learning model trained on the public NSL-KDD
dataset. This main project runs offline on your own computer. A Suspicious label is a flag for a
person to review, not proof of an attack.

The code also includes an experimental **Live Monitor** that watches live traffic. It is still
being tested. Its model is in `artifacts/live_v1/`, and it needs Windows, Npcap and one extra package. See the
[installation guide](documentation/INSTALLATION_GUIDE.md#7-optional-try-live-monitor).

## Start here

| I want to… | Go to |
|------------|-------|
| Install it on a new computer | [documentation/INSTALLATION_GUIDE.md](documentation/INSTALLATION_GUIDE.md) |
| Start the dashboard | Run `.\start_dashboard.cmd` in PowerShell from this folder (or double-click it), then open http://127.0.0.1:8765. Stop it with Ctrl+C. |
| Read about the project | [documentation/README.md](documentation/README.md), the index of the report, slides, demo script, viva sheets, architecture and test summary |
| See what was tested and the results | [documentation/TEST_SUMMARY.md](documentation/TEST_SUMMARY.md) |

The dashboard has six main views: **Overview**, **Analyze CSV**, **Alerts**, **Attack
Statistics**, **Model Performance** and **About the Model**. In Alerts, "Why was this flagged?"
shows the real path that a row took through the default decision tree. The command line
(`predict_csv.py`) gives the same labels as the dashboard.

**Optional.** Attack Radar replays recorded traffic from CIC-IDS2017 and
detects **port scans only**. Sneak Past AI is a classroom game built on the same model. This
repository includes the model and the recorded traffic they need. The submission ZIP leaves them out, so
the dashboard hides both views there. See the [radar data notes](documentation/RADAR_DATA.md) and the
[radar demo guide](documentation/RADAR_DEMO.md).

## Results

`KDDTest+` is our only clean test. We did not use it to train or choose any model. It has 22,544
records: 12,833 attacks and 9,711 normal. Of these, 580 are identical to a training record, and we did
not measure the effect.

| Model | Accuracy | Precision | Recall (attacks caught) | False alarms |
|---|---:|---:|---:|---:|
| Decision tree, 3 inputs (the default) | 81.52% | 96.71% | 69.91% (8,972) | 305 (3.14%) |
| Random forest, 3 inputs | 82.10% | 97.00% | 70.74% (9,078) | 281 (2.89%) |
| Decision tree, 9 inputs | 82.58% | 96.88% | 71.70% (9,201) | 296 (3.05%) |
| Random forest, 9 inputs | 79.93% | 91.28% | 71.58% (9,186) | 878 (9.04%) |
| **Random forest, 16 inputs (recommended)** | **84.66%** | **91.49%** | **80.54% (10,336)** | **962 (9.91%)** |

The 16-input forest caught 1,364 more attacks than the default tree and raised 657 more false
alarms. **No model reached both 90% recall and 90% accuracy.**

**Why we do not trust accuracy alone.** On 25,195 held-out training records the tree was 96.03%
accurate, but it caught only 670 of 1,532 attacks (43.73%) and raised 137 false alarms (0.58%). Most
of those records are normal, so always answering Normal would score 93.92% and catch nothing. We
studied these records before choosing the 16 inputs, so they are an example and not a clean test. The
[project report](documentation/PROJECT_REPORT.md#why-accuracy-misleads) explains this.

The code also keeps an experimental forest with 40 inputs. It has no clean test result, so we do not
present it.

## Quick start (Windows PowerShell)

Open PowerShell in this folder (in VS Code: **Terminal → New Terminal**). You need Python 3.12.
Install once:

```powershell
py -3.12 -m venv .venv312
.\.venv312\Scripts\python.exe -m pip install -r requirements.txt
```

The built web page is included, so you do not need Node.js to use the dashboard. Only if you change
the website, install Node.js 22.12 or newer and rebuild it:

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
```

The [installation guide](documentation/INSTALLATION_GUIDE.md) explains each step and what to do if
one fails. Then start the dashboard:

```powershell
.\start_dashboard.cmd
```

The Overview opens on the classroom demo: **4 of 7** records Suspicious (57.1%).

**From the command line.** Check a file's columns, then label a file:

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

## The dataset (NSL-KDD)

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
mirror (the licence allows mirrors). This repository and the submission ZIP already contain both raw files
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

## The dataset for Attack Radar and Live Monitor (CIC-IDS2017)

Both models learned from CIC-IDS2017, in the corrected version. This repository includes our prepared
files and models made from it, not the original download. Please cite:

- **CIC-IDS2017**, [Canadian Institute for Cybersecurity, University of New Brunswick](https://www.unb.ca/cic/datasets/ids-2017.html):
  I. Sharafaldin, A. Habibi Lashkari and A. A. Ghorbani, "Toward Generating a New Intrusion Detection
  Dataset and Intrusion Traffic Characterization," *ICISSP*, 2018.
- **The [corrected version](https://intrusion-detection.distrinet-research.be/CNS2022/)** from the DistriNet
  group at KU Leuven:
  - G. Engelen, V. Rimmer and W. Joosen, "Troubleshooting an Intrusion Detection Dataset: the CICIDS2017
    Case Study," *IEEE Security and Privacy Workshops*, 2021.
  - L. Liu, G. Engelen, T. Lynar, D. Essam and W. Joosen, "Error Prevalence in NIDS Datasets: A Case Study
    on CIC-IDS-2017 and CSE-CIC-IDS-2018," *IEEE CNS*, 2022.

**We will remove these files if the authors ask.** The [radar data notes](documentation/RADAR_DATA.md) list
them and explain the terms.

## How the models were trained and tested

- **Split (seed 42).** Within KDDTrain+, records with identical duration and byte counts
  stayed together. We used 100,778 rows for training and held out 25,195.
- **Choosing settings.** Five grouped folds on the training records compared the original
  forests. Four grouped folds chose the 16-input forest and its alert threshold of 0.20.
  We scored KDDTest+ once, after fixing the models and thresholds.
- **Limits.** The data represents simulated 1998 traffic. The proportion of attacks varies
  a lot between the training, held-out and clean test records.

The [installation guide](documentation/INSTALLATION_GUIDE.md#5-reproduce-the-training)
shows how to reproduce the original models in a separate folder. Do not change the saved models or scores.

## Checking that everything works

```powershell
.\.venv312\Scripts\python.exe -m unittest discover -s tests
.\.venv312\Scripts\python.exe verify_stage3.py data\prepared\nsl_kdd_train.csv artifacts\stage3
.\.venv312\Scripts\python.exe verify_stage6.py
.\.venv312\Scripts\python.exe verify_overview_data.py         # 38 of 38 checks passed
.\.venv312\Scripts\python.exe verify_ml.py                    # checks the saved scores without running a model
.\.venv312\Scripts\python.exe export_ml_catalog.py --check
npm.cmd --prefix frontend test
```

The browser tests (`npm run test:browser` in `frontend`, with the dashboard running) check
every page in Microsoft Edge. The latest results are in the
[test summary](documentation/TEST_SUMMARY.md).

## Files

| File | What it is |
|------|------------|
| `README.md` | This guide. |
| `documentation/` | The project report, 10 slides, demo script, viva sheets, presentation guide, architecture, installation guide, test summary, group roles and radar notes. |
| `start_dashboard.cmd` | One-command start for the dashboard on Windows. |
| `package_submission.py` | Builds the submission ZIP from a reviewed list of files and checks it. |
| `artifacts/ml_v1/` | The 16-input and 40-input models, their validation results, the checksums recorded before the final test, the saved test scores and the evaluation report. |
| `verify_ml.py`, `ml_export.py` | Check and report the saved scores without running the models again. |
| `export_ml_catalog.py` | Writes and verifies `frontend/src/data/ml_models.json` against the saved models. |
| `MODEL_COMPARISON.csv` | Labelled training validation, retrospective and clean results. |
| `data/example_ml_training.csv` | Wider example for both upgrades. **Analyze CSV** lists the columns each model needs. |
| `pipeline_files.py` | Safe file writing shared by the preparation scripts (restores the old files if a write fails). |
| `validation_sensitivity.py` | A training-only experiment: how combining the five validation folds affects which forest wins. |
| `tests/` | Python tests (`unittest`) for preparation, prediction, the local API and packaging. |
| `check_csv.py` | Checks a CSV's columns, shows a preview and counts the rows. |
| `data/practice_traffic.csv` | A good practice file with all required columns (made-up data). |
| `data/practice_missing_column.csv` | A broken practice file with `bytes_received` missing, used to demonstrate the error. |
| `prepare_data.py` | Converts the raw public dataset into our 4-column CSV. |
| `data/raw/KDDTrain+.txt` | The raw NSL-KDD training input (see "The dataset" above). The script never changes it. |
| `data/raw/KDDTest+.txt` | The raw NSL-KDD independent test input (22,544 records). |
| `data/prepared/nsl_kdd_train.csv` | The prepared, labeled CSV created by `prepare_data.py`. |
| `requirements.txt` | Pinned Python packages: scikit-learn and the libraries it uses, and pandas. |
| `train_model.py` | Splits the data, trains the original tree, compares it with a baseline and saves the results. |
| `verify_stage3.py` | Independently re-checks everything `train_model.py` saved. |
| `artifacts/stage3/` | Saved model (`model.joblib`), results (`evaluation.json`) and held-out predictions (`heldout_predictions.csv`). |
| `explain_tree.py` | Reads one row's path through the default decision tree for "Why was this flagged?" in **Alerts**. |
| `predict_csv.py` | Reads an unlabeled CSV and adds a `prediction` column. |
| `data/example_unlabeled.csv` | A small made-up unlabeled example (no `label` column). |
| `prepare_extended.py` | Adds the six extra documented basic fields to the prepared data. |
| `data/prepared/nsl_kdd_train_extended.csv` | The prepared data with all nine basic fields, label and attack name. |
| `train_compare.py` | Compares baseline, decision tree and random forest fairly. |
| `verify_stage6.py` | Independently re-checks everything `train_compare.py` saved. |
| `artifacts/stage6/` | The three comparison models (`*.joblib`), results (`evaluation.json`) and held-out predictions. |
| `make_demo_data.py` | Creates the two extra demo files below. |
| `data/example_extended.csv` | The seven made-up example rows plus the six extra fields (for the 9-input models). |
| `data/demo_heldout_sample.csv` | 400 real recorded NSL-KDD held-out records, labels removed. |
| `data/example_invalid.csv` | A made-up file with one bad value (`-20` in row 2), for demonstrating the error message. |
| `serve_dashboard.py` | Runs the React dashboard and its local prediction API together. Uploaded files stay in memory and are never saved. |
| `model_catalog.py` | The list of models and example files the dashboard offers, shared by the export and the API. |
| `export_overview_data.py` | Writes `frontend/src/data/overview.json`, the demo predictions and held-out results the Overview shows. |
| `verify_overview_data.py` | Checks `overview.json` against `predict_csv.py` and `artifacts/stage6/evaluation.json`. |
| `radar_live.py`, `radar_game.py` | The Attack Radar replay and the "Sneak Past the AI" game. |
| `radar_data.py`, `radar_features.py`, `radar_split.py`, `radar_train.py`, `radar_evaluate.py`, `radar_replay.py`, `radar_checks.py` | How the port-scan model was prepared, trained, tested once and checked. |
| `artifacts/radar_v1/`, `data/prepared/cicids2017/` | The Attack Radar model, its results and the recorded traffic it uses. |
| `live_detector.py`, `live_capture.py`, `live_features.py`, `live_records.py`, `start_live_demo.cmd` | The experimental Live Monitor. |
| `live_test_attacks.py`, `live_decision.py` | Safe test traffic for your own devices, and the script that scores our recordings. |
| `live_train.py`, `live_search.py`, `live_outside_test.py`, `artifacts/live_v1/` | How the live model was trained and checked on recorded data, and the saved model. |
| `requirements-live.txt` | The extra Python package for Live Monitor. |
| `frontend/` | The React/Vite dashboard; see [frontend/README.md](frontend/README.md). Its packages go in `frontend/node_modules/`, created by `npm ci`. |
| `.venv312/` | The project's private Python environment. Created by you (see the installation guide), never edited by hand. |

Our working notes and retired files are kept separately, not in this repository. Every page of the
dashboard works from a fresh clone, but Live Monitor needs its extra setup first. For how AI assistants were used, see
[Use of AI tools](documentation/PROJECT_REPORT.md#use-of-ai-tools) in the report.
