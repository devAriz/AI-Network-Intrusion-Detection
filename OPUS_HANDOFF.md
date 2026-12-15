# Handoff for Claude Opus 5.5

**15 December 2026 · Work stopped by request.** This checkpoint restores a working six-page React build and preserves unfinished code. It does not represent final completion. Start with [PROJECT_PROGRESS.md](PROJECT_PROGRESS.md) for observed results, limitations and recovery hashes. Use the working tree as the source of truth. No Claude process was started by Codex.

## First action after the user transfers control

Inspect Git status and the two handoff files. Confirm that the local working tree has no newer changes to preserve. Start the dashboard with the commands below and rerun the existing route smoke test. **The next development task is to add the active dataset section to Attack Statistics.**

1. Read `frontend/src/stats.js`, `alerts.js`, `App.jsx`, `overview.js`, both analysis state hooks and `components/AttacksPage.jsx`. The helper module is saved work in progress. It has no imports from a page yet. It passed a syntax check only.
2. In `App.jsx`, pass `overview={overview}` and `analyze={analyze}` alongside the existing `state={attacks}` to `AttacksPage`. Preserve the historical attack model selector. Use `trafficSource` to identify the current source and `trafficDistributions` for duration, bytes sent and bytes received. Test these helpers before relying on them. Never use an incompatible Overview result or a pending, stale, failed or cleared upload.
3. Show the source filename and actual model, counts, percentages, accessible distribution charts and a choice of Overview or current successful analysis. Show only genuine comparison data. A matching filename alone proves nothing. Compare every header and record before reusing saved demo data. Otherwise request predictions from Python for other compatible models or state which results are available.
4. Retain the historical NSL-KDD ground-truth section separately. The classifier has only two labels. Do not assign attack names, confidence, severity, IPs, geography or relationships to uploaded connections.
5. Add Node tests for bin boundaries, preserved row numbers, source changes, incompatible pairs and stale data. Include a Playwright upload → model switch → statistics → alerts → reset test. Check that every distribution sums to the file size. The tree/forest demo should change from 4/7 to 3/7 flagged. Test the 400-row sample and export against Python too.
6. Rebuild, inspect desktop and phone screenshots, run the relevant regressions, update progress and review only intended staged changes. Commit and push each verified milestone to the configured GitHub repository. Never force-push.

## Working agreements

- Keep this a first-semester defensive prototype for offline CSV analysis. No capture, scanning, simulated attacks, external monitoring, paid service or fabricated data. Use plain language for students. Keep all uploads in memory on loopback.
- The initial project guide, audit notes and the old CLAUDE.md describe different stages. Do not run `run-build.ps1`, launch another coding workflow or follow its old pauses. Preserve the technical checks. Work only after the user transfers control. The original Phase 10 instruction in AGENTS.md specifically requires four independent GPT-6.3 Astra reviewers. The pre-existing Opus continuation brief proposed Opus reviewers. A handoff alone does not certify or replace the required reviews. Keep the gate pending unless the user explicitly changes it.
- Use one implementation lead. Inspect before editing. Preserve existing datasets, original model files, student material, uncommitted work and checkpoint archives. Keep credentials, uploads, scratch files and installed environments out of Git. Do not reset, clean, overwrite checkpoints or change Windows security settings.
- Training, inference and validation are separate. Uploads must use the existing `predict_csv.py` implementation. Never unpickle models from an upload. Use only trusted project bundles. Do not optimize on the held-out set. New experiments belong in separate folders.
- The remote is `https://github.com/devAriz/AI-Network-Intrusion-Detection.git`. Its main branch was verified at `5386bcb` before this handoff. Use `git log -1` and `git ls-remote origin refs/heads/main` to identify and compare the new checkpoint. Historical read-only audits do not count as final sign-off.

## Resume commands

Run PowerShell from the root of **AI-Based Network Intrusion Detection System**. Use the existing .venv312 on this computer. No activation is required.

```powershell
git status --short --branch
git log -3 --oneline --decorate
git diff --stat
git diff --cached --stat
git remote -v
git ls-remote --symref origin HEAD
$py = ".\.venv312\Scripts\python.exe"
& $py --version
& $py -m pip check
& $py -c "import sklearn.tree, sklearn.ensemble, pandas, streamlit, predict_csv, model_catalog; print([predict_csv.load_model(m['model_path']).name for m in model_catalog.MODELS])"
npm.cmd --prefix frontend run build
& $py serve_dashboard.py --no-browser
```

Open http://127.0.0.1:8765/ manually. The server stays in this terminal until Ctrl+C. To launch with an automatic browser instead, run `.\.venv312\Scripts\python.exe serve_dashboard.py`. No separate .cmd launcher exists. The server can rebuild stale assets. Restart it after Python or model changes. It loads each model when first needed, so health alone cannot prove inference works.

Use a second PowerShell terminal from the root while the server runs.

```powershell
Invoke-RestMethod http://127.0.0.1:8765/api/health
node --test frontend/tests/analyze.test.js
Push-Location frontend
try {
    .\node_modules\.bin\playwright.cmd test routes.spec.js
} finally {
    Pop-Location
}
```

The Playwright config uses installed Microsoft Edge and assumes the server is already running. It does not start a second copy. The first smoke run passed with a harmless Node colour-environment warning. The accessibility library is installed but no full axe audit has run. Optional development server with API proxy in another terminal is `npm.cmd --prefix frontend run dev`. Streamlit can be run separately with `.\.venv312\Scripts\python.exe -m streamlit run app.py`.

### Recheck data, inference and training without overwriting the originals

These commands assume the existing local dataset and artifacts. The scratch folder is unique per run. Stop if a command fails unexpectedly. The missing-column practice check intentionally exits 1.

```powershell
$py = ".\.venv312\Scripts\python.exe"
$work = ".verification\resume-" + (Get-Date -Format "yyyyMMdd-HHmmss")
New-Item -ItemType Directory -Path $work -Force | Out-Null
& $py check_csv.py data\practice_traffic.csv
& $py check_csv.py data\practice_missing_column.csv
$LASTEXITCODE
(Get-Content data\practice_traffic.csv) -replace 'bytes_sent', ' bytes_sent ' | Set-Content -LiteralPath "$work\padded.csv" -Encoding ascii
& $py check_csv.py "$work\padded.csv"
& $py prepare_data.py data\raw\KDDTrain+.txt "$work\basic.csv"
& $py check_csv.py "$work\basic.csv"
& $py prepare_extended.py data\raw\KDDTrain+.txt "$work\basic.csv" "$work\extended.csv"
Get-FileHash "$work\basic.csv","$work\extended.csv",data\prepared\*.csv
& $py train_model.py "$work\basic.csv" "$work\tree1" --seed 42
& $py train_model.py "$work\basic.csv" "$work\tree2" --seed 42
Get-FileHash "$work\tree1\heldout_predictions.csv","$work\tree2\heldout_predictions.csv",artifacts\stage3\heldout_predictions.csv
& $py verify_stage3.py data\prepared\nsl_kdd_train.csv artifacts\stage3
& $py predict_csv.py data\example_unlabeled.csv "$work\tree.csv"
& $py predict_csv.py data\example_unlabeled.csv "$work\forest.csv" --model artifacts\stage6\rf_3features.joblib
& $py -m unittest discover -s tests -v
& $py verify_stage6.py
& $py verify_overview_data.py
& $py train_compare.py data\prepared\nsl_kdd_train_extended.csv "$work\comparison"
& $py verify_stage6.py "$work\comparison"
Get-FileHash "$work\comparison\heldout_predictions.csv",artifacts\stage6\heldout_predictions.csv
& $py validation_sensitivity.py data\prepared\nsl_kdd_train_extended.csv
```

The full comparison and cold native imports may take several minutes. The saved test count and SHA checks are in PROJECT_PROGRESS.md. Only regenerate `frontend/src/data/overview.json` with `& $py export_overview_data.py` when inputs change, then rerun its verifier, inspect the diff and rebuild. Never hand-edit the JSON to match expected scores.

### Another computer or a clean clone

The installed environment references a local base Python and cannot be copied. Use Python 3.12 with pip, a current Node.js compatible with the locked Vite build, npm and Microsoft Edge for browser tests. Local versions tested here were Python 3.12.14, scikit-learn 1.9.1, pandas 3.1.1, Streamlit 1.67.0, Node 26.12.1 and npm 11.20.0. In a **new** clone only, run:

```powershell
py -3.12 -m venv .venv312
$py = ".\.venv312\Scripts\python.exe"
& $py -m pip install -r requirements.txt
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
& $py serve_dashboard.py --no-browser
```

For a full verifier run in a new clone, the Git ignore rules omit raw/prepared data and held-out CSVs. Obtain KDDTrain+.txt using README Stage 2 and verify SHA-256 `1B86D2F957B33082081BBA410FE129B475EFEBCC13C9014C3F447C8271AADF95`. Generate the two prepared CSVs under the paths in README. Train Stage 3 in a scratch folder and verify its held-out CSV hash before copying **only the missing CSV** to `artifacts/stage3/heldout_predictions.csv`. Repeat for Stage 6 after Stage 3 is available. The expected hashes are below. Do not replace saved bundles or evaluations. This clean-clone procedure still needs its own end-to-end test.

| Prediction CSV | SHA-256 of both original and rerun |
|---|---|
| Stage 3 | `5E079F10F6401765A22FFA5BA9CC90DD4E24D1C6414BB769629076D657FF1C43` |
| Stage 6 | `739E424A225DD91BF8DCC710A36EC69B1C925049E86518FDF1BF1EA216B4031B` |

## Source map and changes

The original archive predates Git. Most backend work is already in the interrupted commit `5386bcb`. The new checkpoint contains the two missing page implementations, stylesheet, browser test and config, unfinished statistics helpers, suggested group roles and the two handoff documents. Files are grouped here to distinguish code already in use from work in progress.

| Area | Created or changed | Purpose and state |
|---|---|---|
| Workflow | `AGENTS.md`, `.gitignore`, `PROJECT_PROGRESS.md`, `OPUS_HANDOFF.md` | Current guidance, exclusions, evidence and handoff. Git and the interrupted checkpoint were supplied during recovery. The earlier handoff draft has a local backup. |
| Data | `prepare_data.py`, `prepare_extended.py`, new `pipeline_files.py` | Strict input checks, no input/output aliasing and staged writes with rollback. Original raw and prepared data preserved. |
| Training | `train_model.py`, `train_compare.py`, new `validation_sensitivity.py` | Validate data, protect output sets, fit categories using training data, preserve grouped seed-42 comparison, and diagnose fold weighting without changing winners. |
| Verification | `verify_stage3.py`, `verify_stage6.py` | Recompute split membership, counts, input hashes, source rows, model settings, feature order, predictions, baseline and metrics. Stage 6 accepts an optional comparison directory. |
| Inference | `predict_csv.py`, `serve_dashboard.py`, `app.py` | Validate model metadata, share CSV parsing and writing, isolate missing model/example errors, handle cleared uploads and missing saved results. The original Stage 5 app remains unchanged. |
| React data | `export_overview_data.py`, `verify_overview_data.py`, `frontend/src/data/overview.json`, `frontend/src/overview.js` | Export real demo predictions, attack summaries, baseline, training totals, folds, settings, top inputs and error breakdowns. Verify the exported values. |
| Dependencies | `frontend/package.json`, `frontend/package-lock.json` | Added Playwright and axe as development tools. Python requirements unchanged. |
| App shell | `frontend/public/favicon.svg`, `frontend/src/main.jsx`, `App.jsx`, `views.js`, `components/Masthead.jsx`, new `dashboard.css` | Real six-page navigation, page focus and skip link, active route, local processing cue, responsive dark layout. Paths here and below are relative to frontend/src unless otherwise specified. |
| Overview | `components/OverviewPage.jsx`, `Breakdown.jsx`, `PredictionField.jsx` | Dashboard intro, direct Analyze access, proportion bar, chart picker focus and keyboard changes. Existing SVG log plot remains. |
| Analysis | `components/AnalyzePage.jsx`, `components/AlertsPage.jsx`, `useAnalyzeState.js`, `useAlertsState.js`, `alerts.js`, `api.js`, `download.js`, new `analyze.css` | Search, coherent selected row after filtering, clear and retry, consistent server column positions, full and filtered exports and status handling. |
| New pages | `components/PerformancePage.jsx`, `components/AboutPage.jsx` | Baseline and model comparison, metric highlighting, confusion matrix, false alarms, missed cases, scores download, method and input guide, top inputs and limits. |
| Draft | New `frontend/src/stats.js` | Unconnected helpers for traffic sources, input filters and distributions. No corresponding new page or tests yet. |
| Tests | New `tests/test_api.py`, `test_prediction.py`, `test_preparation.py`, `test_streamlit.py` under tests, `frontend/tests/analyze.test.js`, `frontend/playwright.config.js`, `frontend/browser/routes.spec.js` | See the evidence table in PROJECT_PROGRESS.md. |
| Student material | New `documentation/GROUP_RESPONSIBILITIES.md` | Suggested roles only. Its references to the report and viva guide are pending. No names or actual contributions were invented. |

### Architecture and design decisions

- CLI, Streamlit and HTTP inference share `predict_csv.py`. React sends CSV bytes to the local `POST /api/predict?model=<id>`. The model ID resolves via `model_catalog.py`. The server does not accept model uploads. Full prediction and alert CSVs come from Python. Subset downloads use the server's rows and labels with CSV escaping.
- The React Overview uses precomputed predictions for bundled examples. Analyze CSV and Alerts share the current inference state. Request identifiers guard against late responses. Refresh clears in-memory files and restores initial page state while keeping the hash route. Attack Statistics currently reads the saved historical benchmark only. Model Performance and About read exported evaluation data.
- Blue circles mean Normal, amber diamonds mean Suspicious. Mint marks controls and focus against midnight surfaces. The UI uses the locally bundled Atkinson Hyperlegible Next font. The SVG uses true byte coordinates with logarithmic decades and dedicated zero lanes. Preserve this quantitative option even after adding depth. No made-up live feed, locations or connections.
- The original 3-input tree remains the default for the classroom demo. The 9-input forest won validation. The 3-input forest achieved the highest held-out F1. Keep the distinctions visible. The baseline always flags Suspicious because that was the training majority. The test rows come from KDDTrain+, not KDDTest+. Feature importance is global, not an explanation for one prediction.
- The README's earlier single-split history matters. Report the original comparison honestly. Keep future experimental evaluation separate from the historical test data.

## Remaining master requirements

1. **Visual design and motion.** Finish a distinctive scientific analytics interface with readable laptop/projector typography, restrained depth, consistent icons, controls, tooltips and responsive navigation. The first Overview screenshot shows a dense mobile header, wrapped navigation and a truncated model name. Keep labels legible, shorten the first-screen controls and bring the data forward. Add meaningful counter, chart, page, selection, model-change and loading feedback. Respect reduced motion and lower-powered devices.
2. **Signature Overview.** Build a genuine dimensional prediction view from the selected records. Keep the accurate 2D alternative and a graceful fallback. Provide hover/focus and touch details, keyboard movement, reset, useful zoom, duplicate/overlap selection and visible changed labels. Keep counts, dataset/model choices, provenance, linked inspector, demo labels and direct Analyze access. Recheck existing picker focus on dense samples.
3. **Finish all six views.** Analyze needs a downloadable template matching the chosen inputs and clear preview behavior. Verify drag/drop, browsing, required-column guidance, loaders, invalid-file recovery, search, filters, pagination, model switching, clear and downloads. Alerts still needs a searchable table with selectable details and traffic filters alongside existing cards, grouping, ordering, source and exports. Attack Statistics needs the current-file work described above. Show feature importance on Performance as well as About. Expand About with the problem, objectives, interactive architecture diagram, future work and source details. Remove obsolete placeholder code only after confirming it has no consumers. Update stale README and package wording.
4. **Integration.** Verify on every transition that model, file, results, alerts, statistics and download contents agree. Never relabel an old result as a new model. Preserve the analysis when changing pages, handle cleared state and explain refresh. Make missing APIs and optional resources recoverable. Keep Python authoritative.
5. **QA.** The single browser smoke run is limited. Add real CSV upload and export comparisons to the CLI for every compatible model and all demos. Include empty files, duplicate/missing headers, negatives, invalid numbers, unsupported categories, incorrect model/file combinations, unavailable backend, retry, rapid changes, zero alerts, chart selection, grouping, paging, search, keyboard, reduced motion and browser errors. Test every control and dropdown. Run axe and manual contrast/focus checks. Inspect all pages at 1920×1080, 1536×864, 1366×768, 1280×720, 768×1024 and 390×844 in at least two improvement passes. Retest production assets. Earlier screenshots cover only Overview at two sizes.
6. **University materials.** In `documentation/`, finish `PROJECT_REPORT.md` with abstract, introduction, problem, objectives, scope, technologies, dataset, methodology, implementation, results, limitations, future work, conclusion and references. Write `VIVA_GUIDE.md`, `PRESENTATION_GUIDE.md`, `DEMO_SCRIPT.md`, `SYSTEM_ARCHITECTURE.md`, `INSTALLATION_GUIDE.md` and `FINAL_TEST_REPORT.md`. Recheck the existing group plan. Cover key files/functions, a 30-second introduction, 3-minute demo and 7-minute talk. Supply 60+ accurate viva Q&As across beginner programming, Python, ML, defensive cybersecurity, data preparation, trees, forests, metrics, frontend, backend, integration, project choices and difficult examiner questions. Include upload flow, model disagreements, missing data, misleading accuracy and offline limits.
7. **Presentation and packaging.** The planned 13-slide `documentation/AI_Network_Intrusion_Detection.pptx` was not authored. Create 12–15 editable slides and inspect the render. Verify a one-command Windows start from the root, document another-computer setup, package source, manifests, trusted models, allowed samples, required evidence, tests, docs and deck. Include NSL-KDD attribution and the Tavallaee et al. 2009 paper. Exclude secrets, private traffic, installed dependencies, environments, logs and local config. Test the extracted ZIP separately. The recovery ZIPs are not submission packages.
8. **Final review.** Before sign-off, follow the four independent review roles and model requirement in AGENTS.md. Give reviewers the same candidate and test evidence. Record each verdict, severity, evidence, fixes and untested areas, then repair, rerun and obtain affected re-reviews. All four final reviews remain pending. Do not declare completion based on the production build alone.
9. **Final delivery.** Report the launch command, URL, implemented features, actual results, limitations, review verdicts, ZIP and documentation paths, plain-language architecture and first viva practice exercise. Keep each claim tied to verified evidence.

## Recovery details

The original pre-handoff draft of this file and the earlier progress notes are retained locally in `.checkpoints/`. The ignored `.venv312/`, `.verification/`, existing data and model files remain intact. The temporary Edge session and the Python test server were closed. No background development or review is running.
