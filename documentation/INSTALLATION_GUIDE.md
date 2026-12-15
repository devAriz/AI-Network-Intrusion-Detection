# Installation guide (Windows)

This guide sets up the AI-Based Network Intrusion Detection System on a Windows 10 or 11
computer and starts the dashboard. Every command is for **Windows PowerShell**, run from the
project folder (the folder that contains `README.md`).

> **New words.** A *virtual environment* is a private copy of Python inside the project
> folder, so the project's packages don't change your main Python. *npm* is the package
> installer that comes with Node.js; it does for JavaScript what `pip` does for Python.

## 1. What you need

| Tool | Version | Why | Check it with |
|------|---------|-----|---------------|
| Python | 3.12 (3.12.14 was used) | Runs the models, the checks and the local server | `py -3.12 --version` |
| Node.js with npm | 20.19+ or 22.12 or newer (26.12.1 was used) | Builds the web page (only needed once, and after page changes) | `node -v` and `npm -v` |
| Microsoft Edge | any current version | Opens the dashboard; the browser tests use it | (installed with Windows) |
| Disk space | about 1 GB | Python packages (about 560 MB) and `frontend\node_modules` (about 125 MB) | |

No internet connection is needed to *run* the dashboard. It is needed once to install the
packages, and to download the dataset if you want to train the models again.

## 2. Create the Python environment (once)

```powershell
py -3.12 -m venv .venv312
.\.venv312\Scripts\python.exe -m pip install -r requirements.txt
.\.venv312\Scripts\python.exe -m pip check
```

`pip check` should print **No broken requirements found.** The fixed versions in
`requirements.txt` are scikit-learn 1.9.1, Streamlit 1.67.0, pandas 3.1.1 and altair 6.3.0.

> If your environment is called `.venv` (as in the early stages of the README), use
> `.\.venv\Scripts\python.exe` wherever this guide says `.\.venv312\Scripts\python.exe`.

## 3. Install the web page's packages (once)

```powershell
cd frontend
npm install
cd ..
```

This creates `frontend\node_modules`. Every version is fixed in `package-lock.json`. You can
skip this step: the start command below runs `npm install` itself the first time.

## 4. Start the dashboard

Double-click **`start_dashboard.cmd`**, or run:

```powershell
.\start_dashboard.cmd
```

It finds the project's Python (`.venv312`, then `.venv`, then Python 3.12), checks that
scikit-learn is installed, builds the web page if it has changed, and opens
**http://127.0.0.1:8765** in your browser. Stop it with **Ctrl+C** in its window.

The same thing without the helper file:

```powershell
.\.venv312\Scripts\python.exe serve_dashboard.py
```

Options: `--no-browser` (don't open a browser window) and `--no-build` (never rebuild the page).

## 5. Check that it works

1. The **Overview** opens on the seven-record classroom demo: **4 of 7** records Suspicious
   (57.1%) with the original decision tree.
2. Open **Analyze CSV**, choose **Try an example CSV → Classroom demo, 3 columns**. The
   results show 4 Suspicious of 7. Switch the model to **Random forest · 3 features**: 3 of 7,
   and the page says row 4 changed to Normal.
3. Open **Alerts**: four alerts, rows 2, 4, 6 and 7.

The full list of checks is in [FINAL_TEST_REPORT.md](FINAL_TEST_REPORT.md).

## 6. Optional: get the dataset and train again

The trained models are already in `artifacts\`. To repeat the training you need the public
NSL-KDD file (about 19 MB). The dataset's terms allow mirrors but require a citation (see
[PROJECT_REPORT.md](PROJECT_REPORT.md#references)).

```powershell
New-Item -ItemType Directory -Force data\raw
Invoke-WebRequest -Uri "https://raw.githubusercontent.com/jmnwong/NSL-KDD-Dataset/master/KDDTrain%2B.txt" -OutFile "data\raw\KDDTrain+.txt" -UseBasicParsing
Get-FileHash "data\raw\KDDTrain+.txt" -Algorithm SHA256
```

The hash must be `1B86D2F957B33082081BBA410FE129B475EFEBCC13C9014C3F447C8271AADF95`. Then
follow "Stage 2" and "Stage 3" in the main [README](../README.md).

## 7. Running the tests

```powershell
# Python checks (from the project folder)
.\.venv312\Scripts\python.exe -m unittest discover -s tests
.\.venv312\Scripts\python.exe verify_stage6.py
.\.venv312\Scripts\python.exe verify_overview_data.py

# Web page checks (from the frontend folder, with the dashboard running)
cd frontend
npm test
npm run test:browser
```

## 8. Troubleshooting

| What you see | What to do |
|--------------|------------|
| `Could not find Python for this project.` | Do step 2 first. |
| `... is missing the project's packages` | Run the `pip install` line from step 2. |
| `port 8765 is already in use` | The dashboard is already running. Open http://127.0.0.1:8765, or stop the other copy with Ctrl+C in its window. |
| `npm (Node.js) was not found` | Install Node.js (step 1), open a new PowerShell window and try again. |
| A message about a blocked DLL the first time scikit-learn loads | Windows Application Control sometimes blocks a library file once. Run the command again. If it keeps happening, use the Python 3.12 environment (`.venv312`). Never change Windows security settings for this project. |
| Analyze CSV says **The prediction server isn't reachable** | The page was opened without `serve_dashboard.py` (for example through `npm run dev` alone). Start the dashboard as in step 4, then press **Try again**. |
| A file is refused | The message names the row and the column. Download the model's template on Analyze CSV and compare. |
