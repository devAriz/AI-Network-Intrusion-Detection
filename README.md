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

The dashboard has six views: **Overview** (the records in an interactive 3-D field),
**Analyze CSV** (label your own file with any of four models), **Alerts**, **Attack
Statistics**, **Model Performance** and **About the Model**. The same predictions are
available from the command line (`predict_csv.py`); the dashboard's downloads are byte for
byte the command line's output.

**Headline result.** On 25,195 held-out records (1,532 of them attacks), the original
three-input decision tree is 96.0% accurate but catches only 670 of the 1,532 attacks. Most
held-out records are normal, so accuracy alone is misleading; see the project report.

## How the project was built (stage notes)

The project was built in small stages, each checked before the next. The notes below are
kept as a record of each stage: they describe how it worked and was tested *at that
stage*, so a test count there may be lower than today's (see the test report for current
results). Commands in the notes use `.\.venv\Scripts\python.exe`; if you followed the
installation guide, your environment is `.venv312`, so use `.\.venv312\Scripts\python.exe`.

**Stage 1 (complete):** read a CSV file of traffic records and check that it has the
columns we need. There is no AI yet. Stage 1 makes sure the data is in good shape first.

**Stage 2 (complete):** download a documented public dataset (NSL-KDD) and convert
it into the same 4-column CSV format. See "Stage 2: the public dataset" below.

**Stage 3 (complete):** train a simple classifier (a decision tree) and measure it on
records it never saw during training. See "Stage 3: training and evaluation" below.

**Stage 4 (complete):** use the saved tree to label every row of a new, *unlabeled*
CSV as Normal or Suspicious. See "Stage 4: predicting on a new CSV" below.

**Stage 5 (complete):** a local web dashboard (built with Streamlit) where you upload
a CSV and see each row's prediction and the totals. It is kept unchanged as
`app_stage5_baseline.py`. See "Stage 5: the first dashboard" below.

**Stage 6 (complete):** a fair comparison of the decision tree with a random forest
and a baseline (with and without six extra documented fields), plus a six-view
presentation dashboard. See "Stage 6: model comparison and presentation dashboard" below.

**React Overview (approved):** a redesigned Overview page built with React and Vite in the
`frontend` folder: a "Prediction field" of every record, a breakdown, a record inspector
and explorer, and the held-out test scores. See "Overview prototype (React)" below.

**Analyze CSV in React (approved):** upload your own CSV (or try an example) and
label every row with any of the four trained models, through a local Python API that runs
`predict_csv.py`. See "Analyze CSV page and the local API" below. The Streamlit app still
works as before.

**Alerts in React (approved):** every record the model flagged Suspicious in the
analyzed file, as cards you can order, group by identical values, and download. See
"Alerts page (React)" below.

**Attack Statistics in React:** first, what a model flagged in the data you are looking at
(value ranges, and all four models compared on the same file); then which kinds of attack
each model catches and misses on the labelled held-out test set. See "Attack Statistics page
(React)" below.

**The finished React dashboard (December 2026):** all six views are now built in React. The
Overview's Prediction field is an interactive 3-D view (bytes sent, bytes received and
duration) with the flat chart as an alternative; Alerts adds a table with a details panel and
traffic filters; Analyze CSV offers a template and a preview of the download; Model
Performance shows feature importance; About the Model explains the problem, objectives and
architecture. See "The finished dashboard" below and the `documentation` folder.

## Files

| File | What it is |
|------|------------|
| `README.md` | This guide. |
| `documentation/` | The project report, architecture, installation guide, test report, demo script, presentation and viva guides, group roles and the 14-slide deck. |
| `start_dashboard.cmd` | One-command start for the dashboard on Windows. |
| `package_submission.py` | Builds the submission ZIP from a reviewed list of files and checks it. |
| `pipeline_files.py` | Safe file writing shared by the preparation scripts (restores the old files if a write fails). |
| `validation_sensitivity.py` | A training-only experiment: how combining the five validation folds affects which forest wins. |
| `tests/` | Python tests (`unittest`) for preparation, prediction, the local API, Streamlit and packaging. |
| `check_csv.py` | Stage 1 script. It checks a CSV's columns, shows a preview and counts the rows. |
| `data/practice_traffic.csv` | A good practice file with all required columns. |
| `data/practice_missing_column.csv` | A broken practice file with `bytes_received` missing, used to demonstrate the error. |
| `prepare_data.py` | Stage 2 script. It converts the raw public dataset into our 4-column CSV. |
| `data/raw/KDDTrain+.txt` | The raw NSL-KDD input. You download it yourself (see below), and the script never changes it. |
| `data/prepared/nsl_kdd_train.csv` | The prepared, labeled CSV created by `prepare_data.py`. |
| `requirements.txt` | Pinned dependency list (scikit-learn from Stage 3, Streamlit from Stage 5, pandas and altair from Stage 6). |
| `train_model.py` | Stage 3 script. It splits the data, trains the model, compares it with a baseline and saves the results. |
| `verify_stage3.py` | Stage 3 checker. It independently re-checks everything `train_model.py` saved. |
| `artifacts/stage3/` | Saved model (`model.joblib`), results (`evaluation.json`) and held-out predictions (`heldout_predictions.csv`). |
| `artifacts/stage3_repeat/` | A second run with the same seed, used to show the results repeat. Kept in the working folder only, not in the submission ZIP (re-create it with the Stage 3 commands). |
| `predict_csv.py` | Stage 4 script. It reads an unlabeled CSV and adds a `prediction` column. |
| `data/example_unlabeled.csv` | A small made-up unlabeled example for Stage 4 (no `label` column). |
| `predictions.csv` | The output of the Stage 4 example command (re-created each time you run it; not in the submission ZIP). |
| `app.py` | Stage 6 presentation dashboard (six views). It reuses `predict_csv.py` and the saved models. |
| `app_stage5_baseline.py` | The working Stage 5 dashboard, frozen unchanged as a baseline. |
| `.streamlit/config.toml` | Dashboard settings: local-only access, no usage statistics, dark theme. |
| `prepare_extended.py` | Stage 6 script. Adds the six extra documented basic fields to the prepared data. |
| `data/prepared/nsl_kdd_train_extended.csv` | The prepared data with all nine basic fields, label and attack name. |
| `train_compare.py` | Stage 6 script. Compares baseline, decision tree and random forest fairly. |
| `verify_stage6.py` | Stage 6 checker. Independently re-checks everything `train_compare.py` saved. |
| `artifacts/stage6/` | Stage 6 models (`*.joblib`), results (`evaluation.json`) and held-out predictions. |
| `make_demo_data.py` | Stage 6 script. Creates the two extra demo files below. |
| `data/example_extended.csv` | The seven made-up example rows plus the six extra fields (for the 9-feature models). |
| `data/demo_heldout_sample.csv` | 400 real recorded NSL-KDD held-out records, labels removed. |
| `data/example_invalid.csv` | A made-up file with one bad value (`-20` in row 2), for demonstrating the error message. |
| `serve_dashboard.py` | Runs the React dashboard and its local prediction API together (see "Analyze CSV page and the local API" and "Alerts page (React)"). |
| `model_catalog.py` | The list of models and example files the React dashboard offers, shared by the export and the API. |
| `export_overview_data.py` | Writes `frontend/src/data/overview.json`, the demo predictions and held-out results the React prototype shows. |
| `verify_overview_data.py` | Checks `overview.json` against `predict_csv.py` and `artifacts/stage6/evaluation.json`. |
| `frontend/` | The React/Vite dashboard (six views); see [frontend/README.md](frontend/README.md). Its packages go in `frontend/node_modules/`, created by `npm ci`. |
| `.venv312/` (or `.venv/`) | The project's private Python environment. Created by you (see the installation guide), never edited by hand. |

Development notes from building the project with AI coding assistants (`CLAUDE.md`,
`AGENTS.md`, `PROJECT_PROGRESS.md`, `OPUS_HANDOFF.md`, `STAGE_2_HANDOFF.md`,
`STAGE_4_HANDOFF.md`) and the retired build scripts (`run-build.ps1`, `check-stage.ps1`)
are kept in the Git repository as a record. They are not part of the submission ZIP and you
don't need them to use the project.

### About the practice data

The two `data/practice_*.csv` files contain **made-up practice data**. They do not come
from real network traffic. The files in `data/raw/` and `data/prepared/` are the public
NSL-KDD dataset (see Stage 2). Each row is one network connection:

- `duration_seconds`: how long the connection lasted
- `bytes_sent`: how much data was sent out
- `bytes_received`: how much data came back
- `label`: `Normal` or `Suspicious` (example labels only)

## Requirements

Python 3 is required. Stage 1 uses only Python's built-in modules, so you don't need
to install anything.

## How to run (Windows PowerShell)

Open a PowerShell terminal in the project folder. In VS Code, use **Terminal → New Terminal**.

### Demo 1: a good file

```powershell
python check_csv.py data\practice_traffic.csv
```

Expected output:

```
OK: All required columns found in data\practice_traffic.csv
Columns: duration_seconds, bytes_sent, bytes_received, label

Preview (first 3 rows):
  0.5 | 320 | 1200 | Normal
  1.2 | 850 | 4300 | Normal
  0.1 | 60 | 0 | Suspicious

Number of data rows: 7
```

### Demo 2: a file with a missing column

```powershell
python check_csv.py data\practice_missing_column.csv
```

Expected output:

```
ERROR: Required column 'bytes_received' is missing from data\practice_missing_column.csv
Columns found: duration_seconds, bytes_sent, label
```

The script stops with a nonzero exit status (1) to signal failure. To see it, run:

```powershell
$LASTEXITCODE
```

It prints `1` after Demo 2 and `0` after Demo 1.

### If the file can't be found

```powershell
python check_csv.py data\nope.csv
```

```
ERROR: Could not find the file 'data\nope.csv'. Check the path and spelling.
```

If `python` is not recognized, try `py` instead, for example `py check_csv.py data\practice_traffic.csv`.

## Stage 2: the public dataset (NSL-KDD)

### What it is

| Item | Details |
|------|---------|
| Publisher | Canadian Institute for Cybersecurity (CIC), University of New Brunswick |
| Dataset and release | NSL-KDD (released 2009), an improved version of KDD Cup 1999 with duplicate records removed |
| Dataset page | https://www.unb.ca/cic/datasets/nsl.html |
| Field definitions | KDD Cup 1999 task description: http://kdd.ics.uci.edu/databases/kddcup99/task.html and the label list in http://kdd.ics.uci.edu/databases/kddcup99/kddcup.names |
| Usage terms | From the CIC page: "You may redistribute, republish, and mirror the ISCX NSL-KDD dataset in any form. However, any use or redistribution of the data must include a citation to the NSL-KDD dataset and the paper referenced below." |
| Required citation | M. Tavallaee, E. Bagheri, W. Lu, and A. Ghorbani, "A Detailed Analysis of the KDD CUP 99 Data Set," IEEE CISDA, 2009. |
| Exact input file | `KDDTrain+.txt`, the full NSL-KDD training set: 125,973 records, 43 fields per row, no header row |
| Subset rule | None. We use the whole file because it is small enough (about 19 MB). |
| Where we got it | CIC's page no longer has a working download link (checked 2026-11-21). The license allows mirrors, so we downloaded the file from a public GitHub mirror. Two independent mirrors gave byte-identical files, and the record count matches the 125,973 that the paper reports. |

The data is simulated military network traffic recorded in 1998. It is good for
learning, but modern network traffic looks different.

### Getting the dataset (PowerShell)

Run these commands from the project folder:

```powershell
New-Item -ItemType Directory -Force data\raw
Invoke-WebRequest -Uri "https://raw.githubusercontent.com/jmnwong/NSL-KDD-Dataset/master/KDDTrain%2B.txt" -OutFile "data\raw\KDDTrain+.txt" -UseBasicParsing
Get-FileHash "data\raw\KDDTrain+.txt" -Algorithm SHA256
```

The hash must be:
`1B86D2F957B33082081BBA410FE129B475EFEBCC13C9014C3F447C8271AADF95`.
If it is different, the file is not the one we checked, so don't use it.

### How each column is made

| Our column | Source field (position in row) | Notes |
|------------|------------------------------|-------|
| `duration_seconds` | `duration` (1st field) | The publisher defines it as "length (number of seconds) of the connection". It is already in seconds, so no conversion is needed. |
| `bytes_sent` | `src_bytes` (5th field) | "data bytes from source to destination". The **sender is the source**, meaning the computer that started the connection. |
| `bytes_received` | `dst_bytes` (6th field) | "data bytes from destination to source", meaning the replies that came back. |
| `label` | label (42nd field) | `normal` becomes **Normal**. Any of the 22 documented attack names (for example `neptune`, `smurf`, `satan`) becomes **Suspicious**. |

The 43rd field (the "difficulty level") and all the other features are not used yet.

**Accepted measurement format:** `duration`, `src_bytes` and `dst_bytes` must each be a
non-negative whole number written with the digits 0–9 only, such as `0`, `491` or
`9007199254740993`. Spaces around the value are ignored. The script reads the digits
directly as an exact whole number and never converts through a decimal (floating-point)
number, so large values are never rounded. Anything else counts as invalid: a minus sign
(`-3`), a decimal point (`1.5`, `1.0`, `1.00000000000000001`), exponent notation (`1e3`),
`inf`, `nan` or letters.

**Rows that get excluded:** rows with the wrong number of fields, labels not on the
documented list, missing (empty) measurements, or invalid measurements (anything outside
the format above). The script prints how many rows each reason removed. Zero is a real
value (for example, no reply bytes), so rows with zeros are **kept**.

### Run the preparation

```powershell
python prepare_data.py data\raw\KDDTrain+.txt data\prepared\nsl_kdd_train.csv
```

Expected output:

```
Input:  data\raw\KDDTrain+.txt
Output: data\prepared\nsl_kdd_train.csv

Source records considered: 125973
Records excluded:          0
  - wrong number of fields: 0
  - unknown label: 0
  - missing measurement: 0
  - invalid measurement: 0
Records written:           125973
  - Normal:     67343
  - Suspicious: 58630

Check: 125973 written + 0 excluded = 125973 considered (OK)
Check: both Normal and Suspicious rows are present (OK)
```

Then check the prepared file:

```powershell
python check_csv.py data\prepared\nsl_kdd_train.csv
```

```
OK: All required columns found in data\prepared\nsl_kdd_train.csv
Columns: duration_seconds, bytes_sent, bytes_received, label

Preview (first 3 rows):
  0 | 491 | 0 | Normal
  0 | 146 | 0 | Normal
  0 | 0 | 0 | Suspicious

Number of data rows: 125973
```

## Stage 3: training and evaluation

### One-time setup (dependencies)

Stage 3 needs **scikit-learn 1.9.1**, which also installs numpy, scipy, joblib and
threadpoolctl. We install it into a *virtual environment*: a private copy of Python
inside the project folder (`.venv`). That way your main Python stays untouched.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

At the start of each new terminal, *activate* the environment. Afterwards, `python` means
the project's Python and your prompt starts with `(.venv)`:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
.\.venv\Scripts\Activate.ps1
```

The first line lets PowerShell run the activation script. It only affects this one
terminal window and resets when you close it.

### What the model sees

- **Inputs:** `duration_seconds`, `bytes_sent` and `bytes_received`. Nothing else.
- **Target:** `label` (`Normal` or `Suspicious`). `Suspicious` is the *positive* class,
  meaning the thing we are trying to detect.
- **Model:** a decision tree (`max_depth=6`, `min_samples_leaf=20`). It learns a flowchart
  of yes/no questions such as "is bytes_sent above 300?". The limits keep it small.
- **Baseline:** a "model" that always guesses the most common training label. A real
  model has to beat this to be worth anything.

### How the data is split (seed 42)

We hold back about 20% of the records as a **held-out** set. The model never trains on
them, so they show how it does on records it has not seen.

Many records are exact copies of each other's three inputs. If one copy were in training
and another in the held-out set, the test would be partly a memory test. So all records
with the same `(duration_seconds, bytes_sent, bytes_received)` stay on the same side:

1. List the 42,355 distinct triples in sorted order.
2. Shuffle them with Python's `random.Random(42)`.
3. Move whole triples into the held-out set until it holds at least 20% of the records.

| Partition | Records | Normal | Suspicious |
|-----------|--------:|-------:|-----------:|
| Training | 100,778 | 43,680 | 57,098 |
| Held-out | 25,195 (20.00%) | 23,663 | 1,532 |

**Why the held-out set is 94% Normal:** one triple, `(0, 0, 0)` (zero seconds and zero
bytes either way), covers 48,632 records, or 38.6% of the file. It contains 45,449 of the
58,630 Suspicious records, mostly `neptune` SYN-flood attempts. With seed 42 the split
reached its 20% target before it reached this group, so all 48,632 rows stayed in training.
The split keeps groups whole and can exceed 20% if another seed selects a large group
earlier. The groups selected for this run contain mostly Normal records. **The held-out results therefore
measure a hard question: can the model recognise attacks whose exact byte pattern it has
never seen?** They don't measure how well it handles the common, repeated attacks.

### Run it

With the environment active:

```powershell
python train_model.py data\prepared\nsl_kdd_train.csv artifacts\stage3 --seed 42
python verify_stage3.py data\prepared\nsl_kdd_train.csv artifacts\stage3
```

Actual training output:

```
Input: data\prepared\nsl_kdd_train.csv  (125973 records, 42355 distinct triples)
Seed:  42
Training records: 100778  (Normal 43680, Suspicious 57098)
Held-out records: 25195  (Normal 23663, Suspicious 1532)  = 20.00% of all

Decision tree (held-out):
                      predicted Normal  predicted Suspicious
  true Normal                    23526                   137
  true Suspicious                  862                   670
  accuracy 0.9603  precision 0.8302  recall 0.4373  F1 0.5729

Baseline: always 'Suspicious' (held-out):
                      predicted Normal  predicted Suspicious
  true Normal                        0                 23663
  true Suspicious                    0                  1532
  accuracy 0.0608  precision 0.0608  recall 1.0000  F1 0.1146
```

`verify_stage3.py` should end with `22 of 22 checks passed.`

**How to read the numbers:**

- **Precision 0.83:** when the tree says Suspicious, it is right 83% of the time.
- **Recall 0.44:** it catches 44% of the held-out attacks and misses the rest.
- **The baseline:** training is mostly Suspicious, so the baseline always says Suspicious.
  On this mostly-Normal held-out set, that gives only 6% accuracy.
- **Accuracy is misleading here.** A model that always said *Normal* would score 94%
  accuracy on this held-out set and catch zero attacks. Precision, recall and F1 tell you more.

### An error the model makes (false negative)

Held-out row 14 is `0, 334, 0`: a 0-second connection that sent 334 bytes and got nothing
back. Its true label is **Suspicious**, but the model predicted **Normal**. In the raw file
(line 14) it is a `warezclient` attack over `ftp_data`. That means someone downloading
illegally shared files from an FTP server.

A **false negative** is an attack the detector let through. All 425 `warezclient` records
with exactly these values (0 s, 334 bytes sent, 0 received) went to the held-out set, so the
model never trained on this pattern. We have not tested why the tree labels it Normal.
`warezclient` makes up 501 of the 862 missed attacks.

(For comparison, a **false positive** is a false alarm. Row 1041, `4, 0, 15`, is a normal
telnet connection the model wrongly called Suspicious.)

### Limits of these results

- **Old, simulated data:** NSL-KDD comes from a 1998 simulated military network. Today's
  traffic, applications and attacks are very different, and most traffic is now encrypted.
  A score here says nothing reliable about a real network today.
- **Only three inputs:** the model ignores protocol, service, flags and the other NSL-KDD
  features, so some attacks are impossible for it to tell apart from normal traffic.
- **One split, one dataset:** these numbers come from a single seed on the training file.
  We have not tested on NSL-KDD's separate test file (`KDDTest+.txt`), which contains attack
  types not in training.

**Safety note:** a `.joblib` file can run code when it is loaded. Only load model files you
created yourself.

## Stage 4: predicting on a new CSV

Stage 3 *measured* the model. Stage 4 *uses* it. `predict_csv.py` loads the saved tree
(`artifacts/stage3/model.joblib`) once and gives every row of a new CSV a label. It never
retrains the model, and it does not need a `label` column. (`check_csv.py` still requires
one, so don't use the Stage 1 checker on unlabeled files.)

### Run it

From the project folder (activating `.venv` is not needed with this exact command):

```powershell
.\.venv\Scripts\python.exe predict_csv.py data\example_unlabeled.csv predictions.csv
```

Actual output:

```
Output: predictions.csv
Records: 7
  - Normal: 3
  - Suspicious: 4
```

`predictions.csv` then contains:

```
connection_id,bytes_received,duration_seconds,bytes_sent,note,prediction
c01,1200,0.5,320,web page,Normal
c02,0,0,0,no data either way,Suspicious
c03,0,0,491,small upload,Normal
c04,15,4,0,short reply,Suspicious
c05,147,2.5,105,fractional duration,Normal
c06,0,0,0,no data either way,Suspicious
c07,0,0,1032,larger upload,Suspicious
```

The example data is made up. Its columns are deliberately out of order and include two
extra ones (`connection_id`, `note`). Rows c02 and c06 are the same record repeated, and
each gets its own output row.

### What the input must look like

| Column | Unit | Accepted values |
|--------|------|-----------------|
| `duration_seconds` | seconds | a nonnegative number, whole or decimal: `0`, `2`, `0.5` |
| `bytes_sent` | bytes from the computer that started the connection | a nonnegative whole number: `0`, `491` |
| `bytes_received` | bytes that came back | a nonnegative whole number |

- Column names are matched after trimming spaces, so `" bytes_sent "` works. Columns may
  be in any order, and other columns are allowed. They are copied to the output unchanged.
- Not accepted: minus signs, `1e3`, `inf`, `nan`, empty cells, or decimals in byte counts.
- The output keeps every input row in its original order and adds one column, `prediction`.
  Completely blank lines are not records, so they are skipped and not counted.

### When it refuses to run

The script prints `ERROR: ...` with the reason and exits with code 1 (check with
`$LASTEXITCODE`) when:

- a required column is missing, appears twice, or the input already has a `prediction` column;
- a value is invalid. The message names the data row (counting from 1 after the header)
  and the column, for example `data row 2, column 'bytes_sent' has 'abc'`;
- the output path is the input file or the model file, so neither can be overwritten;
- the model file can't be loaded.

It checks every row *before* writing anything, and it writes to a temporary file that
only replaces the output at the very end. So a failed run never leaves a half-written
file and never damages a `predictions.csv` from an earlier run.

### What a prediction means (and doesn't)

- **Suspicious** means the record's duration and byte counts look like the attack records
  the tree saw in training. **Normal** means they look like the normal ones. It is a
  pattern match, not proof. Nothing was checked against real attack signatures.
- The tree is the Stage 3 model, so all of Stage 3's limits apply. It learned from 1998
  simulated military traffic (NSL-KDD) using only three numbers. On held-out data it
  caught only 44% of attacks (recall 0.44), and about 1 in 6 of its Suspicious calls were
  false alarms (precision 0.83).
- In training, durations were always whole seconds. A fractional value such as `2.5` is
  accepted and simply compared with the tree's thresholds. The model never saw one.
- Don't use it to make decisions about a real network. It is a learning exercise.

## Stage 5: the first dashboard

> **Note:** Stage 6 replaced `app.py` with the six-view dashboard. This section describes the
> Stage 5 version, which is kept unchanged as `app_stage5_baseline.py`. To run it, use
> `.\.venv\Scripts\python.exe -m streamlit run app_stage5_baseline.py`.

A *dashboard* is a web page that shows results at a glance. We build it with
**Streamlit**, a Python library that turns a script into a page in your browser. The settings
file `.streamlit/config.toml` makes the app reachable only from your own computer
(`localhost`) and turns off Streamlit's usage statistics, so your CSV stays on your machine.
All the checking and predicting
is done by the same code as Stage 4 (`predict_csv.py`), so the dashboard and the command line
always give the same answers and the same error messages.

### One-time setup

Streamlit (version 1.67.0) is listed in `requirements.txt`. If you set up `.venv` before
Stage 5, install it once:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Launch the app

From the project folder:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

Always launch it from the project folder. Streamlit reads `.streamlit\config.toml` from the
folder you are in, and that file keeps the app local-only.

Your browser opens at `http://localhost:8501`. If it doesn't, copy that address into
the browser yourself. The terminal keeps running while the app is open. To stop the app,
click in the terminal and press **Ctrl+C**.

The first time, Streamlit may ask for an email address. Just press **Enter** to skip it.

### What you see

- An upload box for a CSV file, and a tick box that loads `data/example_unlabeled.csv` for you.
- **Totals:** Records, Normal and Suspicious.
- **A table** of every row in the original order, with a `prediction` column. Suspicious rows
  are shaded red (for files up to 5,000 rows). The row numbers on the left (`data row`) count from 1 after the header,
  the same way the error messages do.
- A **Show only Suspicious rows** tick box, and a **Download predictions as CSV** button
  (the same format as `predictions.csv` from Stage 4).
- If a file is invalid, a red error box names the problem. For a bad value it names the row
  and column, and no totals or table are shown.

### Classroom demo (about 5 minutes)

1. **Start:** run the launch command above and show the empty page in the browser.
2. **Upload good data:** drag `data\example_unlabeled.csv` onto the upload box, or click
   **Browse files**. Point out the totals: **7 records, 3 Normal, 4 Suspicious**.
3. **Explain one row:** row 2 (`c02`) is 0 seconds with 0 bytes either way, which the model
   calls Suspicious. In the training data that pattern was mostly SYN-flood attempts. Row 6 is
   the same record repeated and gets the same answer.
4. **Filter:** tick **Show only Suspicious rows**. Four rows remain: c02, c04, c06, c07.
5. **Show an error:** remove the file (click the **×** next to its name), then upload
   `data\example_invalid.csv`. The red box says
   `data row 2, column 'bytes_sent' has '-20'`, so the app refuses to guess.
6. **Be honest about limits:** read out the note at the bottom of the page. The model is a
   learning exercise trained on 1998 simulated data and catches only 44% of held-out attacks.
7. **Stop:** press **Ctrl+C** in the terminal.

### How it was tested

Streamlit's built-in tester (`AppTest`) ran the app without a browser. It uploaded
`data/example_unlabeled.csv` and confirmed the page showed Records 7, Normal 3, Suspicious 4,
with the same predictions as the Stage 4 command. It then uploaded invalid files (a text
value, a negative value, a missing column, a non-UTF-8 file) and confirmed that each one
showed an error naming the problem and showed no totals. The real server was also started
and answered its health check.

## Stage 6: model comparison and presentation dashboard

### What changed in the backend

**New inputs tested.** The NSL-KDD documentation (KDD Cup 1999 task description) lists nine
*basic features of an individual connection*. Stages 2–5 used three. Stage 6 also tests the
other six:

| Column | Meaning | Values |
|--------|---------|--------|
| `duration_seconds`, `bytes_sent`, `bytes_received` | as before | numbers |
| `protocol_type` | network protocol | `tcp`, `udp`, `icmp` |
| `service` | service on the destination | 70 names, e.g. `http`, `ftp_data`, `private`, `eco_i` (an ICMP echo service, as used by ping) |
| `flag` | connection status | 11 codes, e.g. `SF` (normal), `S0` (no reply), `REJ` (refused) |
| `land` | same host and port at both ends | `0` or `1` |
| `wrong_fragment` | "wrong" packet fragments | whole number |
| `urgent` | urgent packets | whole number |

The text columns are *one-hot encoded*: each value (for example `tcp`) becomes its own 0/1
column that the trees can use. In a CSV, a text value must be one that appears in the NSL-KDD
data, or the tools stop with an error naming the row and column.

**Models compared.**

- **Baseline:** always predicts the most common training label.
- **Decision tree:** the Stage 3 settings (`max_depth=6`, `min_samples_leaf=20`).
- **Random forest:** many decision trees, each trained on a random sample of the data. Each
  tree estimates the probability of Suspicious, and the forest averages these estimates
  (scikit-learn averages probabilities rather than counting votes). We tried 6 settings (`max_depth` 8, 16 or unlimited;
  `min_samples_leaf` 1 or 10; 100 trees).

Each tree and forest was tested with 3 features and with all 9.

**How the models were chosen (no peeking at the test).**

1. *Held-out set:* exactly the Stage 3 split. The same 25,195 records are never used for choosing.
2. *Validation:* **grouped 5-fold cross-validation** inside the 100,778 training records.
   Training is cut into 5 parts, with every copy of a triple in the same part. Each setting is
   trained on 4 parts and scored on the 5th, five times, and the F1 scores are averaged.
3. In each family the setting with the best mean F1 wins. The family with the best mean F1 is
   the **selected model**. Only then is each winner retrained on all training records and
   scored once on the held-out set.

*Honesty note:* the first run used a single validation split. Its scores jumped from 0.94
to 0.54 between almost identical settings, because a few large groups decided everything.
That run also printed held-out scores. We changed to 5 folds because of the unstable
validation scores, not because of the held-out results. Both methods selected the same
family (random forest, 9 features). The first run's files were overwritten, so that point
comes from its console output, not from a saved file.

### Results

Reproduce with:

```powershell
.\.venv\Scripts\python.exe prepare_extended.py data\raw\KDDTrain+.txt data\prepared\nsl_kdd_train.csv data\prepared\nsl_kdd_train_extended.csv
.\.venv\Scripts\python.exe train_compare.py data\prepared\nsl_kdd_train_extended.csv artifacts\stage6
.\.venv\Scripts\python.exe make_demo_data.py
.\.venv\Scripts\python.exe verify_stage6.py
```

`train_compare.py` takes about 3 minutes. `verify_stage6.py` ends with `27 of 27 checks passed.`

Held-out set: 25,195 records, 1,532 of them attacks.

| Model | Inputs | Validation F1 (mean of 5) | Precision | Recall | F1 | False alarms | Missed attacks |
|-------|-------:|------:|------:|------:|------:|------:|------:|
| Baseline (always Suspicious) | 0 | 0.277\* | 0.061 | 1.000 | 0.115 | 23,663 | 0 |
| Decision tree, 3 features (Stage 3) | 3 | 0.521 | 0.830 | 0.437 | **0.573** | 137 | 862 |
| Random forest, 3 features | 3 | 0.703 | **0.875** | 0.437 | **0.583** | **96** | 862 |
| Decision tree, 9 features | 9 | 0.866 | 0.551 | 0.435 | 0.487 | 543 | 865 |
| **Random forest, 9 features (selected)** | 9 | **0.921** | 0.517 | **0.473** | 0.494 | 678 | **807** |

\* The baseline's validation score is for its cross-validation version, which predicts each fold's
training majority (Normal in one fold). On the held-out set it always predicts Suspicious.

- *Precision:* of the records flagged Suspicious, how many really were attacks.
- *Recall:* of the real attacks, how many were caught.
- *F1:* one score that combines precision and recall.
- *False alarm:* a Normal record flagged Suspicious.
- *Missed attack:* an attack labelled Normal.

**What this means:**

- **Did the extra fields help?** Recall improved a little: the selected model caught 55 more
  attacks (recall 0.473 vs 0.437). But **F1 did not improve**, because false alarms rose from
  137 to 678. 661 of those false alarms are *ping* traffic (`eco_i`/`ecr_i`). In the whole
  `KDDTrain+` file only about 9% of ping records are normal (687 of 7,663), and the split put
  686 of those 687 in the held-out set, so training had just 1 normal ping among 6,977. We
  did not test whether that is why the model flagged them.
- **Validation and held-out disagree.** The 9-feature models scored much better in
  cross-validation than on the held-out set. The held-out set is unusual: 94% Normal, with
  rarer attack patterns. The extra fields scored better in our uneven cross-validation,
  but that did not carry over to this harder held-out set. We report it as it is and did not
  re-pick a model using the held-out scores.
- **The random forest with 3 features** has the fewest false alarms (96) at the same recall as
  the tree. It is the most precise model on the held-out set.
- **What every model misses:** `warezclient` (illegal FTP downloads: about 500 of 634 missed),
  `nmap` (network scans) and `guess_passwd` (password guessing: all 50 missed). We did not
  test why. The grouped split sent some of these attack variants almost entirely to the
  held-out set: only 3 of the 53 `guess_passwd` records were left for training.

**Limits:** 1998 simulated military traffic. One dataset and one held-out split. The forest
models were tuned on a small grid. Category values outside NSL-KDD are refused rather than
guessed. This is a learning project, not a security product.

**Using a Stage 6 model from the command line.** The Stage 4 command now accepts `--model`:

```powershell
.\.venv\Scripts\python.exe predict_csv.py data\example_unlabeled.csv predictions.csv --model artifacts\stage6\rf_3features.joblib
.\.venv\Scripts\python.exe predict_csv.py data\example_extended.csv predictions.csv --model artifacts\stage6\rf_extended.joblib
```

Without `--model`, it uses the original Stage 3 tree exactly as before.

### The presentation dashboard

Launch it from the project folder:

```powershell
.\.venv\Scripts\python.exe -m streamlit run app.py
```

It opens at `http://localhost:8501`. Stop it with **Ctrl+C** in the terminal.

Use the sidebar to switch between the six **views** and to pick the **model**. The default is
the original Stage 3 tree. The 9-feature models need a file with all nine columns, such as
`data/example_extended.csv` or `data/demo_heldout_sample.csv`.

- **Overview:** held-out benchmark cards and, after loading data, analyzed records, flagged records, flagged share and a Normal vs Suspicious
  chart. **Load Demo Data** loads the seven-row example that fits the chosen model. The
  second button loads 400 real held-out records.
- **Analyze CSV:** the expected columns for the chosen model, file upload and checking (errors
  name the row and column), a results table with a Show filter and a search box, and CSV export.
- **Alerts:** a card for each flagged row with its measurements, then a full table and an export.
- **Model Performance:** the comparison table above, read from
  `artifacts/stage6/evaluation.json`, a precision/recall/F1 chart, a confusion matrix for any
  model, and what that model missed in plain language.
- **Attack Statistics:** detected and missed records by known attack type in the labeled
  held-out set. The models still predict only Normal or Suspicious.
- **About the Model:** project workflow, inputs for the selected model, dataset source and limits.

### Two-minute classroom demo

| Time | Do | Say |
|------|----|-----|
| 0:00 | Launch the app and show **Overview**. Click **Load Demo Data**. | "Seven made-up connections: 7 analyzed, **4 flagged**, 57.1%." |
| 0:20 | Open **Alerts**. | "Row 2 is zero seconds and zero bytes. In training, that pattern was mostly SYN-flood attacks." |
| 0:40 | Open **Analyze CSV** and upload `data\example_invalid.csv`. | "The app refuses bad data and names the cell: data row 2, column `bytes_sent`, value `-20`." |
| 1:00 | Back on **Overview**, click **Load real held-out sample**. | "400 real records the model never trained on. Only a few are flagged." |
| 1:20 | Open **Model Performance**. | "The forest with nine fields looked best in validation and catches more attacks, but it raised 678 false alarms, mostly ping traffic. Better validation scores don't guarantee better results on our held-out test." |
| 1:45 | Point at **What the model missed**. | "Attacks like illegal FTP downloads were mostly missed. We did not test why. This is a learning project on 1998 data." |

### How it was tested

- **Dashboard tests (Streamlit AppTest):**
  - All six views render without a user-uploaded CSV.
  - **Load Demo Data** with the original model shows 7 / 4 / 57.1% / 3.
  - The table, filters, search, alert cards and exports work.
  - For **every** model, the dashboard's predictions on its seven-row demo and on the 400 real
    records equal `predict_csv.py --model ...` output row by row.
  - `data\example_invalid.csv` shows the row 2 / `bytes_sent` error with no totals.
  - A three-column file with a 9-feature model, and a misspelled `service`, both give clear
    errors.
  - Every number on Model Performance matches `evaluation.json`.
- **Other checks:**
  - `verify_stage6.py` passes 27 of 27. That includes checks that no triple is in both training
  and held-out, and that each validation fold keeps triples whole.
  - The Stage 3, 4 and 5 checks still pass.
  - The Stage 5 baseline app passes its original checks.
  - The real server answers its health check and listens only on `127.0.0.1`.

## Overview prototype (React)

This is the redesigned **Overview** page, built as a separate web app in the `frontend` folder.

- **React** is a JavaScript library that builds a web page from small reusable pieces
  called *components*.
- **Vite** is the tool that serves the page to your browser while you work on it.
- **npm** comes with Node.js. It downloads JavaScript packages, much like `pip` does for
  Python.

*Update, December 2026:* all six views are now built in React; see "The finished dashboard"
below. The test records in this section describe the page as it was at this milestone.

The page **does not run a model**. `export_overview_data.py` runs the same code as
`predict_csv.py`:
- It tries every model on each of the three demo files. Ten pairs work.
- The two pairs that can't work are a 9-feature model with the 3-column demo. For those it
  saves `predict_csv.py`'s own error message.
- It copies each model's held-out results from `artifacts/stage6/evaluation.json`.

Everything goes into one file, `frontend/src/data/overview.json`, and the page reads that
file.

### One-time setup

You need Node.js 20.19 (or a later 20.x) or 22.12 or newer. Node 21 and 22.0 to 22.11 don't
work with this version of Vite. `node -v` prints the installed version; this computer has
v26.12.1. From the project folder, run:

```powershell
cd frontend
npm ci
```

That creates `frontend\node_modules`: 22 packages, about 100 MB. `npm ci` installs exactly the
versions recorded in `package-lock.json` and never changes that file (`npm install` may update
it). `serve_dashboard.py` runs the same command the first time it builds the page.

### Launch

From the project folder, one command starts the whole React dashboard: the Overview, the
Analyze CSV page and the local prediction API it uses.

```powershell
.\.venv\Scripts\python.exe serve_dashboard.py
```

It opens **http://127.0.0.1:8765**. Stop it with **Ctrl+C** in the terminal.
- **First run, or after a change to the page:** it builds the page first. That needs Node.js
  and npm (see the setup above).
- **Who can reach it:** like the Streamlit app, it only accepts connections from this
  computer.

For development with instant reloads, `cd frontend; npm run dev` serves the page at
http://127.0.0.1:5173. Keep `serve_dashboard.py` running in a second terminal, because the
Analyze CSV page needs it.

### What you see

The page opens on the seven-record classroom demo with the original decision tree, so there
is something to look at straight away.

- **Dataset and Model:** two menus under the title, each with one line saying what it is.
  - The demos say **Made-up demo data**.
  - The 400-record sample says **Real recorded data** from the held-out test set, with its
    true labels hidden.
- **Prediction field:** the large picture on the left. It now opens in **3-D** (see "The
  finished dashboard"); the **Flat** button shows the original chart described here.
  - **What a mark is.** Each mark is one record, placed by the bytes it sent (left to
    right) and received (bottom to top).
  - **The scale.** Each step on a scale is ten times more bytes. Zero has its own lane,
    because zero can't go on that kind of scale.
  - **Shapes.** Normal is a blue ring. Suspicious is an amber diamond with a deeper shadow,
    as if raised. The shape itself always sits exactly on its measured point.
  - **Identical records.** Records with identical byte counts in the demo (rows 2 and 6)
    sit side by side, and the caption says so.
  - **The 400-record sample.** Marks can overlap, and the caption says how many distinct
    positions there are. Amber flags are drawn on top. Clicking a crowded spot lists the
    records there.
- **Prediction breakdown:** "4 of 7 records" flagged Suspicious and "3 of 7" Normal, each
  with its percentage. The shapes double as the field's legend.
- **Selected record:** row number, ID, prediction and every value.
  - It says which columns the model reads and which it ignores.
  - Click a mark, tap it, or click a row number in the table. In the field, the arrow
    keys, Home and End also move between records.
- **Changing the model** keeps the same file, the same positions and the same selected
  record.
  - Marks whose prediction changed turn smoothly into the other shape, with one pulse.
  - A note under the field names them. For example, the random forest changes only c04 on
    the demo. When many records change, the note gives the count and a list you can open.
- **An incompatible choice** keeps your file and explains the problem in plain words. An
  example is a 9-feature model with the 3-column demo.
  - The explanation includes `predict_csv.py`'s own message.
  - It offers three ways out: use the 9-column demo, load the held-out sample, or go back
    to the last model that could read the file.
- **Records:** the record explorer. **Show suspicious only** filters the table, and
  **Show all N records** brings the rest back. Every count says "of N".
- **How this model scored on test data:** precision, recall, F1, false alarms and missed
  attacks for the chosen model, on 25,195 labeled records it never trained on.
  - These sit apart from the breakdown on purpose. They describe the model, not the file
    you are looking at.

### 30-second classroom walkthrough

| Time | Do | Say |
|------|----|-----|
| 0:00 | Open the page. | "Seven made-up connections. Each mark is one, placed by bytes sent and received. The model flagged 4 of 7." |
| 0:10 | Click the amber diamond **c04**. | "Row 4: 4 seconds, 0 bytes sent, 15 received. The model calls it Suspicious, which is a flag, not a proven attack." |
| 0:18 | Change **Model** to **Random forest, 3 features**. | "Same records, same places. Only c04 changes; it's Normal now, and the note says so." |
| 0:25 | Click **Show suspicious only**, then point at the test scores below. | "Three flags left. The scores underneath come from 25,195 real test records, not from this file." |

### Design choices

- **Typefaces.** There are two:
  - **STIX Two Text**, the typeface of scientific journals, for the title and section
    headings.
  - **Atkinson Hyperlegible Next**, designed to be easy to read, for numbers, tables and
    controls.
  - Both are installed with npm, so the page works offline.
- **Colours:** deep ink background, off-white type and two data colours.
  - Cool blue `#5B8FD0` means Normal and warm amber `#C98500` means Suspicious.
  - A colour-blindness checker confirmed the pair is easy to tell apart on the ink
    background.
  - Every text colour meets the WCAG AA contrast guideline for readable text: 4.5:1 for
    small text.
- **Motion:** only when you change something.
  - On a model switch, changed marks take 0.42 s to change shape, with one pulse.
  - Flags on the large sample grow in when they appear.
  - With your computer's reduce-motion setting on, everything changes instantly.

### If a model, a demo file or `evaluation.json` changes

Re-create and re-check the page's data from the project folder. If `npm run dev` is running,
use a second PowerShell terminal:

```powershell
.\.venv\Scripts\python.exe export_overview_data.py
.\.venv\Scripts\python.exe verify_overview_data.py     # expect: 38 of 38 checks passed (35 at this stage)
```

The open page updates by itself.

### How it was tested

- **`verify_overview_data.py` passes 35 of 35 checks:**
  - It runs `predict_csv.py --model ...` on every file and model pair, and compares every
    row and every percentage.
  - The two pairs that can't work must give `predict_csv.py`'s own message.
  - It compares every held-out number with `evaluation.json`.
  - It checks that each file is described correctly: made-up demo or real held-out records.
  - It checks that the model names match `app.py`.
  - Since the Attack Statistics page, it also recounts every held-out attack by type from
    `artifacts/stage6/heldout_predictions.csv` (5 more checks; see "Attack Statistics page
    (React)").
- **Browser test in Microsoft Edge (74 of 74 checks).** The expected answers come from
  fresh command-line runs, not from the page's own data. It covers:
  - **First visit:** seven distinct marks; 4 of 7 (57.1%) Suspicious and 3 of 7 Normal;
    title, menus, breakdown and the first table row all on the first 1366×768 screen.
  - **Model switch:** clicking c04 shows 4 s, 0 sent and 15 received. Switching to the
    random forest keeps every position and changes only c04.
  - **Filter:** "Show suspicious only" lists rows 2, 6 and 7, and "Show all 7 records"
    brings them back.
  - **All pairs:** the counts and marks match the CLI for all ten pairs that work: 4, 3, 4
    and 4 of 7 on the 9-column demo, and 17, 17, 23 and 25 of 400 (4.2%, 4.2%, 5.8% and
    6.2%) on the sample. On the sample, rows 165 and 222 swap between the two 3-feature
    models.
  - **Incompatible choices:** both are explained, and all three ways out work.
  - **Fixes from an AI-assisted design review (Astra, an OpenAI model):**
    - Shapes sit exactly on their measured points.
    - The selection label stays inside the plot, clear of other marks.
    - Switching dataset with the record picker open doesn't crash.
  - **Test scores** match `evaluation.json`.
  - **Input and navigation:** keyboard, touch, reduced motion, Back and Forward, and all
    five other views.
  - **Layout:** no sideways scrolling at 1280, 1366, 1440 and 1536 pixels wide or at phone
    width, and no browser errors.

## Analyze CSV page and the local API

The React dashboard can label **your own CSV file**:
1. Open **Analyze CSV** in the page header.
2. Choose one of the four trained models.
3. Click **Upload a CSV**, or **Try an example CSV**.

### Start the dashboard (one command)

From the project folder, in PowerShell:

```powershell
.\.venv\Scripts\python.exe serve_dashboard.py
```

It opens **http://127.0.0.1:8765** in your browser. Stop it with **Ctrl+C**.

- **What it starts:** the web page and the prediction API together. If the page's source
  files changed since the last build, it rebuilds them first; that needs Node.js (see
  "Overview prototype (React)").
- **Options:** add `--no-browser` to skip opening a browser window.
- **For development:** `cd frontend; npm run dev` still works at http://127.0.0.1:5173.
  Keep `serve_dashboard.py` running in a second terminal so Analyze CSV can reach the API.
- **If it says port 8765 is in use:** the dashboard is probably already running. Open
  http://127.0.0.1:8765, or press Ctrl+C in the other window and start it again.
- **Limits:** files up to 20 MB and 100,000 lines. At most two files are analyzed at the same
  time; others wait their turn.

### What the page does

- **Step 1, Choose a model.** The page lists the columns that model needs, what each
  means, and what values are allowed. Column order doesn't matter, and extra columns (an
  ID, a note) are kept.
- **Step 2, Choose a file.** You have three ways:
  - **Upload a CSV**;
  - drop a file on the box;
  - **Try an example CSV**: the 3-column or 9-column classroom demo, the 400-record
    held-out sample, or a file with a mistake.
- **Step 3, Results:**
  - **Which model.** "Labelled by *model* from *file*" names the model that produced what
    you see.
  - **Counts.** Total records, then Suspicious and Normal, each as "N of total" with a
    percentage.
  - **The table.** Click a row number to inspect that record. **Show suspicious only**
    filters the table, and **Show all N records** brings the rest back.
  - **Download CSV with predictions.** It saves your file with a `prediction` column
    added. It is byte-for-byte what `predict_csv.py` writes.
- **Changing the model** re-runs the same file. While it runs, the old results are dimmed.
  A note then says what changed. For example, "Re-run with Random forest, 3 features
  (before: Decision tree…). 1 of 7 predictions changed: row 4 is now Normal."
- **A file that can't be used** gets a plain-English panel with three parts:
  - `predict_csv.py`'s own message, for example "Data row 2, column 'bytes_sent' has '-20'".
  - Where to look, for example "line 3, because line 1 holds the column names".
  - What to do next.

  Nothing is labelled until the file is fixed.

### How it works (and why the data stays on this computer)

```text
Browser (React page)  --CSV bytes-->  serve_dashboard.py  -->  predict_csv.read_rows  (validation)
  127.0.0.1:8765      <--JSON------   (Python, this PC)   -->  predict_csv.predict    (saved model)
```

- **Where it listens.** `serve_dashboard.py` listens only on `127.0.0.1`, so no other
  computer can reach it.
- **Where your file goes.** The file goes from your browser to that local server and
  nowhere else. The server checks and labels it in memory and never saves it to disk.
- **Same code as the CLI.** It uses `predict_csv.py`'s own checks and the same saved model
  files. That's why the page, the command line and the Streamlit app give identical
  answers and error messages.
- **Pages from other websites can't use the API.** The server answers only requests
  addressed to `127.0.0.1` or `localhost` that come from this dashboard. It accepts a file
  only as `text/csv` and refuses files over 20 MB.
- **The Streamlit app has the same 20 MB limit**, set in `.streamlit/config.toml` (Streamlit's
  own default is 200 MB). It keeps only the last two analysed files in memory.

### How it was tested

- **API safety checks (25 of 25, including one added with the Alerts page), plus an
  upload-deadline test (2 of 2).** The API refuses:
  - other host names and other websites' pages;
  - plain web-form uploads;
  - unknown models;
  - files over 20 MB, or over 100,000 lines (any line-ending style), before reading them in
    full;
  - attempts to read project files through the address, such as `..` and encoded
    backslashes.

  The checks also confirm three more things:
  - The server listens only on 127.0.0.1.
  - An upload that trickles in too slowly is stopped at the deadline, so it can't block
    other files.
- **Browser test in Microsoft Edge (41 of 41).** It runs both through `serve_dashboard.py`
  and through `npm run dev`, and uploads through the page's real upload control:
  - **Demo file:** `example_unlabeled.csv` gives **4 of 7** Suspicious with the decision
    tree and **3 of 7** with the 3-feature random forest. The note says row 4 changed.
  - **A new 60-row test file**, never seen before (shuffled columns, an ID, notes with
    commas and quotes). For all four models, the downloaded file is **byte-for-byte
    identical** to `predict_csv.py`'s output.
  - **An Excel-style file** with a hidden BOM mark and a quoted note over two lines also
    downloads byte-for-byte as the CLI writes it.
  - **Problems:** a missing column, an invalid value (`-20`), recovery with a valid file,
    a model that can't read the file and back, a stopped server, and an example file that
    fails to arrive or stops arriving halfway (then works when tried again).
  - **Quick clicking.** Choosing a new file or model while an older one is still loading
    never shows the older answer. The download stays off until the results match what is
    selected. These checks failed on an earlier version and pass now.
  - **Elsewhere:** at phone width both file buttons are on the first screen; requests go
    only to 127.0.0.1; and the console shows no errors.
- **The Overview checks (72 of 72)** pass both through `serve_dashboard.py` and through
  `npm run dev`. (There were 74 at first. Each view moved to React takes one check off the
  "still points to Streamlit" list.)

### For the viva: what to say

> "The dashboard is a React page, but it does not do any machine learning itself. When I
> upload a CSV, the browser sends the file to a small Python server running on my own
> laptop, at 127.0.0.1. That server calls the same `predict_csv.py` code as our command-line
> tool. That code checks every row, explains any mistake by row and column, and runs the
> saved scikit-learn model I chose. The page then shows how many records were flagged and
> lets me inspect each one and download the labelled file. We tested that the download is
> byte-for-byte the same as the command-line output, for all four models. The file never
> leaves the computer and is never saved by the server. 'Suspicious' is the model's flag,
> not proof of an attack: on our held-out test data, the original tree caught 670 of 1,532
> attacks and raised 137 false alarms among 23,663 normal connections."

## Alerts page (React)

Open **Alerts** in the page header. It lists every record the model labelled
**Suspicious** in the file analyzed on the Analyze CSV page. Both pages use the same file
and model, so they always agree. Start the dashboard as above
(`.\.venv\Scripts\python.exe serve_dashboard.py`).

### What the page shows

- **No file yet?** Two buttons start one for you:
  - **Show alerts for the classroom demo**: the 7-record demo that fits the selected model.
  - **Show alerts for the held-out sample**: 400 real NSL-KDD records.

  Or analyze your own file on Analyze CSV and come back.
- **Which model and file.** "Labelled by *model* from *file*", with a link to change
  either one on Analyze CSV.
- **Counts, each with its denominator:**
  - **Alerts**, as "N of total".
  - **Not flagged**, as "N of total".
  - **Distinct patterns:** how many different combinations of the model's input values the
    alerts have.
- **Each alert** gets a card showing:
  - its row number (counted as in `predict_csv.py`'s messages);
  - its ID, if the file has an ID column;
  - the values the model read;
  - the file's other columns, dimmed.

  There are 18 cards per page. You can order them by file order, longest duration, most
  bytes sent or most bytes received.
- **Group by inputs.** Alerts with exactly the same values in the columns the model reads
  share one card, such as "2 alerts with these inputs", largest group first, with their
  row numbers and IDs. The model always gives the same inputs the same label, so each card
  is one pattern it flags. Other columns, such as an ID or a note, can differ.
  Example: on the held-out sample, the 9-feature random forest raises 25 alerts but only 16
  patterns, and 9 of them are the same 30-byte ping (`icmp`, `eco_i`).
- **Download alerts CSV.** It saves only the flagged rows, in exactly the format
  `predict_csv.py` writes (your columns plus `prediction`).
- **How far to trust an alert.** A separate note gives the model's results on the 25,195
  held-out test records. For the original tree, 670 of the 807 records it flagged were real
  attacks, so there were 137 false alarms. It also missed 862 of 1,532 attacks. The note
  stays apart from the counts because it describes the model, not your file.
- **When something is wrong:**
  - **The last file couldn't be analyzed.** Alerts says so, repeats `predict_csv.py`'s
    message, and links to Analyze CSV.
  - **No record was flagged.** Alerts says so plainly, and the note reminds you that
    attacks can still be missed.
  - **A newer file is still loading.** The old alerts are dimmed and can't be downloaded.

### How it works

- **No new model code.** Alerts reuses the Analyze CSV results already in the page, which
  came from `serve_dashboard.py` and `predict_csv.py`.
- **New fields in the server's answer:**
  - `alerts_csv`: the CLI's output file with only its Suspicious rows.
  - `input_columns`: where each input column is, found by `predict_csv.py` itself.
  - `patterns`: one number per row. Rows with the same number gave the model exactly the
    same inputs, as `predict_csv.py` read them. So `0`, `0.0`, `00` and ` 0 ` count as the
    same value, and spaces are removed exactly as Python removes them.
- **Why the server does the grouping.** An earlier version compared values in the browser.
  An architect review found that JavaScript and Python disagree about a few rare
  "invisible" characters. A column name ending in one of them made the Alerts page crash.
  The server now decides, so the page can't disagree with the model.

### How it was tested

- **Browser test in Microsoft Edge (55 of 55).** Files went in through Analyze CSV's
  real upload control or the example buttons. Every list and every downloaded alerts file
  was compared with `predict_csv.py`'s own output:
  - **Classroom demo:** **4 of 7** alerts with the decision tree (rows 2, 4, 6, 7) and
    **3 of 7** with the 3-feature random forest. c02 and c06 group together.
  - **New 60-row test file, all four models.** The alert rows and the groups match the CLI,
    and every downloaded alerts file is **byte-for-byte identical** to the CLI output's
    Suspicious rows.
  - **Held-out sample, 9-feature forest:** 25 of 400 alerts over two pages, and 16
    patterns, the largest a group of 9. All three orders match the CLI's values, and
    changing the order goes back to page 1.
  - **An Excel-style file** (BOM mark, a note over two lines) downloads byte-for-byte.
  - **The same values written different ways** (`0`, `0.0`, `00`, ` 0 `, `.0`), and an
    invisible character after two numbers and in a column name, are grouped exactly as
    `predict_csv.py` read them. The page doesn't break. (Before the fix, this file made the
    page crash.)
  - **Problems:** a file with no alerts, a missing column, then recovery; a stopped server.
  - **Paging:** a new analysis, even back to the same model, starts again at page 1.
  - **A newer file loading:** the older alerts are dimmed and can't be downloaded.
  - **Elsewhere:**
    - the choices survive a visit to the Overview;
    - at phone width the page tabs sit in tidy rows with no sideways scrolling, and the
      "Views in Streamlit" menu opens fully on screen;
    - requests go only to 127.0.0.1, and the console shows no errors.
- **Existing checks still pass:**
  - Analyze CSV: 41 of 41;
  - Overview: 72 of 72;
  - API: 25 of 25, plus the deadline test;
  - `verify_overview_data.py`: 35 of 35;
  - the production build.

### One-minute classroom demo

1. Click **Alerts**, then **Show alerts for the classroom demo**. It shows **4 of 7**
   alerts: rows 2, 4, 6 and 7.
2. Click **Group by inputs**. c02 and c06 have the same values (0 s, 0 bytes sent, 0 bytes
   received), so they share one card.
3. Open **Analyze CSV**, choose **Random forest, 3 features**, then come back to Alerts.
   Now there are **3 of 7**, because row 4 is no longer flagged.
4. Read the trust note aloud. It shows that a flag is a lead to check, not a verdict.

### For the viva: what to say

> "The Alerts page is the list an analyst would work through. It shows only the records the
> model flagged, with the values the model actually read, so each alert can be checked by
> hand. Alerts with the same inputs can be grouped: on the 400 real held-out records, the 9-feature
> forest raised 25 alerts but only 16 different patterns, and 9 were the same ping. The page
> also says how far to trust an alert. On our test data, 670 of the 807 records the original
> tree flagged were real attacks, but it missed 862 of 1,532 attacks. So an empty alert list
> doesn't mean the network is safe."

## Attack Statistics page (React)

Open **Attack Statistics** in the page header. It answers one question: **which kinds of
attack does each model catch, and which does it miss?** The page works from the 25,195
labelled held-out records (1,532 attacks) that no model trained on. Its numbers describe
the models, not a file you upload, so it needs no server and works with `npm run dev` too.

### What the page shows

- **Model menu.** Choose any of the four models. The page remembers your choice when you
  visit another page.
- **Three counts, each with its denominator:**
  - **Caught:** attacks the model labelled Suspicious, for example 670 of 1,532 for the
    original tree.
  - **Missed:** attacks it labelled Normal (862 of 1,532).
  - **False alarms:** normal records it labelled Suspicious (137 of 23,663). They show what
    catching attacks costs.
- **A one-line summary,** such as "It caught at least one record of 7 of the 18 attack
  types… It caught nothing of the other 11, among them nmap (245 records)…".
- **The table, by kind and type of attack.** Types are grouped into the four standard
  NSL-KDD kinds (from the KDD Cup 1999 attack list), largest first:
  - Probe: scanning;
  - R2L: an outsider getting in;
  - DoS: denial of service;
  - U2R: becoming administrator.

  Each row has the number of records, a bar and "caught N of M". The bar's colours follow
  the rest of the dashboard: **amber** is the part the model labelled Suspicious (caught),
  **blue** the part it labelled Normal (missed). Types with fewer than 10 records are
  faded, because one record more or less changes their share a lot.
- **Select a type** to see what that attack is in plain words, how big it is, and how **all
  four models** did on it. For example, nmap: 0 of 245 for the three other models, and 39
  of 245 for the 9-feature random forest.
- **Not in the test set.** neptune (41,214 records), smurf (2,646), teardrop (892) and land
  (18) never appear in the held-out records. The split kept every record with the same
  duration and byte counts on one side (see "How the data is split"), and all of their
  records went to training. So the page can't say how the models handle them. The DoS row
  itself says so, because "24 of 29 caught" would otherwise look like strong DoS handling
  while 44,770 DoS records are not measured at all.
- **Why were many attacks missed?** The project did not test the cause. One visible factor:
  - The split keeps identical records together, so some kinds of attack went almost entirely
    to the test set. Only 3 of the 53 password-guessing records were left for training. The
    test's nmap scans (UDP probes of 100–215 bytes) barely appear in training, where nmap is
    mostly 8-byte pings.
  - These are few distinct examples: the 245 held-out nmap records have 3 different sets of
    values, and the 50 password guesses 3.
  - The test is hard on purpose. No test record has the same duration and byte counts as
    any training record, so every test record is a pattern the models have never seen.

### What the numbers say

| Model | Caught | False alarms | Types never caught |
|---|---:|---:|---:|
| Decision tree, 3 features (original) | 670 of 1,532 | 137 of 23,663 | 11 of 18 |
| Random forest, 3 features | 670 of 1,532 | 96 of 23,663 | 11 of 18 |
| Decision tree, 9 basic features | 667 of 1,532 | 543 of 23,663 | 11 of 18 |
| Random forest, 9 basic features | 725 of 1,532 | 678 of 23,663 | 9 of 18 |

- **Port scans** (portsweep) are almost always caught: 448 to 450 of 451, depending on
  the model.
- **nmap scans** are never caught by the 3-feature models (0 of 245).
- **Password guessing** (guess_passwd) is never caught by any model (0 of 50).
- **The 9-feature forest** catches the most attacks, but with about five times the original
  tree's false alarms.

### How it works

- **Export.** `export_overview_data.py` copies each model's caught attacks by type from
  `artifacts/stage6/evaluation.json` into `overview.json` (as `attack_stats`). It also
  adds the category of every attack type and the types that never reach the test set. No
  model runs in the browser.
- **Checks.** `verify_overview_data.py` recounts every held-out attack from
  `artifacts/stage6/heldout_predictions.csv` (one row per test record, with each model's
  prediction) and checks:
  - that the counts match;
  - that each model's total equals its true positives in `evaluation.json`;
  - every category, against a second copy of the list;
  - the missing types, against `data/prepared/nsl_kdd_train_extended.csv`.

### How it was tested

- **`verify_overview_data.py`: 35 of 35** (5 new checks for this page, including the order
  of the missing types).
- **Architect review** (an AI reviewer, not a person). No blockers. It re-checked every number
  against the saved files. It found
  three fixes, all made and tested:
  - a menu that opened off-screen on tablet widths;
  - phone counts hidden from screen readers;
  - a "why missed" note that called port scans easy to spot, although nmap is mostly missed.
- **Browser test in Microsoft Edge (30 of 30).** Every number is compared with a fresh
  recount of `heldout_predictions.csv`, not with `overview.json`. For each of the four
  models it checks:
  - the three counts;
  - all 22 table rows (4 kinds and 18 types) in size order, with matching bars;
  - the faded rows;
  - the summary sentence.

  It also checks:
  - the selected-type panel, for nmap (the four models' counts) and for a 1-record type;
  - the "not in the test set" note, and the DoS row's own "not measured" line;
  - that the choices survive a visit to the Overview;
  - at 1366×768, that the tabs stay beside the title and the first table rows are on the
    first screen; at 1280×720, that the tabs still fit beside the title on the Overview;
  - at 11 widths from 390 to 1366 px, that the "Views in Streamlit" menu opens fully on
    screen and neither the page nor the table scrolls sideways;
  - at phone width, that the four tabs sit in two rows. Each bar has its count under it,
    and screen readers get it too. Each type's name is its row's header;
  - no console errors, and only local requests.
- **All earlier checks still pass, through both `serve_dashboard.py` and `npm run dev`:**
  - Overview: 72 of 72;
  - Analyze CSV: 41 of 41;
  - Alerts: 55 of 55;
  - API: 25 of 25, plus the deadline test;
  - the production build.

### One-minute classroom demo

1. Open **Attack Statistics**. With the original tree it caught 670 of 1,532 attacks.
2. Look at **Probe**. portsweep is caught 450 of 451 times, but nmap 0 of 245.
3. Click **nmap**. Only the 9-feature random forest catches any (39 of 245).
4. Choose **Random forest, 9 basic features**. It catches more attacks (725), but its false
   alarms rise from 137 to 678.

### For the viva: what to say

> "This page breaks the test results down by attack type. With only a connection's basic
> numbers, our models caught almost every port sweep (450 of 451) but none of the 245 nmap
> scans (only the 9-field forest caught any, 39). They are poor at some other attacks: no model
> caught any of the 50 password-guessing attempts. We did not test why, but only 3 such
> records were left for training, because the split keeps identical records together. With six more fields, the random forest
> caught a few more attacks (725 instead of 670), but it raised about five times as many
> false alarms, and the 9-field decision tree didn't catch more at all (667). The test set
> also has no neptune or smurf floods, because the split kept records with identical
> duration and byte counts together. So these numbers measure one thing honestly: how well
> a model recognises attacks whose exact pattern it never saw in training."

## The finished dashboard

Double-click **`start_dashboard.cmd`** in the project folder, or run it from PowerShell. It
finds the project's Python (`.venv312`, then `.venv`, then Python 3.12), builds the page if
needed and opens http://127.0.0.1:8765. First-time setup is in
[documentation/INSTALLATION_GUIDE.md](documentation/INSTALLATION_GUIDE.md).

```powershell
.\start_dashboard.cmd
# the same without the helper:
.\.venv312\Scripts\python.exe serve_dashboard.py
```

(Use `.\.venv\Scripts\python.exe` if your virtual environment is called `.venv`.) If the
dashboard is already running, a second copy now stops with a clear message instead of
sharing the port.

| View | What it adds now |
|------|------------------|
| Overview | The Prediction field in **3-D**: left to right bytes sent, bottom to top bytes received, front to back duration (each grid step is ten times the last; zero sits in a shaded band). Drag or use the buttons to turn it, + and − to zoom towards the selected record, 0 or **Reset view** to go back. Arrow keys still move between records, and Shift + arrows turn the view. **Flat** shows the 2-D chart. If 3-D can't be drawn, the flat chart appears. |
| Analyze CSV | **Download a template** with the chosen model's columns and one demo row (Python accepts it as it is). **Preview the downloaded file** shows its first lines exactly. |
| Alerts | A **Table** layout next to cards and groups; select a row to see all its values, which traffic filters it matches and which other alerts have the same inputs. **Traffic filters** (no bytes either way, nothing received, zero duration, 10,000+ bytes) describe values only, never causes. |
| Attack Statistics | Starts with **Predictions in your data**: counts, value ranges, and all four models compared on the same file. The labelled test-data section follows. |
| Model Performance | **What the model relied on**: feature importance saved at training time, with readable names. It describes the model, not one prediction. |
| About the Model | The problem, objectives, an interactive **architecture diagram** (select a part to see its files and what it never does), future work and the data source. |

Phones get short tab labels and a shorter top of the Overview. Totals count up when they
change, bars grow in, a thin bar moves while Python is working and each page fades in. All of
this is skipped when Windows asks for reduced motion (Settings > Accessibility > Visual
effects > Animation effects).

**Tests** (from the `frontend` folder, with the server running): `npm test` runs the Node unit
tests and `npm run test:browser` runs the Playwright browser tests, which compare every
download and error with the command-line program. `node browser\motion-check.mjs` checks
the animations with motion allowed and with reduced motion. Results are recorded in
[documentation/FINAL_TEST_REPORT.md](documentation/FINAL_TEST_REPORT.md).

## The retired build runner

`run-build.ps1` and `check-stage.ps1` automated Stages 2 to 5 with AI coding assistants
early in the project. They are kept in the Git repository as a record only. Don't run them:
they would try to rebuild finished stages. To check the project today, use the commands in
the installation guide and the test report.
