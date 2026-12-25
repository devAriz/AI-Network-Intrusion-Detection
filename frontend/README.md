# Dashboard (React + Vite)

The web dashboard for the intrusion detection project. The full project has eight views: **Overview**,
**Analyze CSV**, **Alerts**, **Attack Statistics**, **Model Performance**, **About the
Model**, **Attack Radar** and **Sneak Past AI**. The last two are hidden when the radar model is missing, as in
the submission ZIP and the Git clone. The page never runs a model itself. Labels for your files come from the local Python
server (`serve_dashboard.py`, one folder up), which uses the same code as the command-line
program `predict_csv.py`. The score tables read saved results.

## Run it (Windows PowerShell, from the project folder)

```powershell
.\.venv312\Scripts\python.exe serve_dashboard.py
```

That one command runs the dashboard and the prediction API it needs. The submission ZIP and the
Git clone already contain the built page. Node.js and npm are needed only if you change the website.
It then opens http://127.0.0.1:8765. Stop it with Ctrl+C.
If your virtual environment is called `.venv`, use `.\.venv\Scripts\python.exe` instead.

For development with instant reloads, run `npm run dev` in this folder
(http://127.0.0.1:5173). Keep `serve_dashboard.py` running in a second terminal, because
Analyze CSV, Alerts and the file statistics need it.

## Tests (from this folder)

```powershell
npm test                 # Node unit tests of the page's own logic (tests\*.test.js)
npm run test:browser     # Playwright: real browser, real server, downloads compared with the CLI
node browser\motion-check.mjs     # animations with motion allowed, then with reduced motion
node browser\capture.mjs latest   # screenshots of every view at six screen sizes
```

The browser tests and screenshots need `serve_dashboard.py` running on port 8765 and use
Microsoft Edge. They write only into `..\.verification\`.

## Where the numbers come from

- **Your files** (Analyze CSV, Alerts, the first part of Attack Statistics): the local server
  runs `predict_csv.read_rows` and `predict` on the uploaded bytes in memory and sends back the
  exact CSV the command line would write.
- **Original models** use `src/data/overview.json`, written by `export_overview_data.py`
  and checked by `verify_overview_data.py`.
- **Model Performance** reads `src/data/ml.json`, which `ml_export.py` produces from
  the saved scores. It separates the clean KDDTest+ test from the retrospective
  KDDTrain+ comparison. Only the latter includes `ml_full`.
- **Training templates** for the wider models come from `src/data/ml_models.json`.
  Use `export_ml_catalog.py --check` to compare them with the training example and models.

## Files

| File | What it does |
|------|--------------|
| `src/App.jsx` | Picks the view from the address (`#/overview`, ...) and holds each view's state. |
| `src/views.js` | The eight views, their icons and their short labels for phone screens. |
| `src/components/Masthead.jsx` | Title, "Offline analysis" and the page tabs (with the alert count). |
| `src/overview.js` | Reads `overview.json`: files, records, predictions, compatibility, labels and short model names. |
| `src/mlCatalog.js` | Reads `ml_models.json` and `ml.json`: saved upgrade models, templates, and aggregate evaluation results. |
| **Overview** | |
| `src/useOverviewState.js` | Dataset, model, selected record, filter, table page, 3-D or flat view, and what a model switch changed. |
| `src/components/OverviewPage.jsx` | Puts the Overview together; switches between the 3-D and flat field. |
| `src/components/Settings.jsx` | The Dataset and Model menus. |
| `src/fieldLayout3d.js` | The 3-D field's maths: log-scale axes with a zero band, rotation, perspective and zoom. |
| `src/components/PredictionCube.jsx` + `src/cube.css` | The 3-D field: drag, buttons and keys to turn and zoom, hover details, ID labels that don't overlap. |
| `src/fieldLayout.js` | Places each record in the flat field by bytes sent and received. |
| `src/components/PredictionField.jsx` | The flat field: marks, selection, keyboard and touch. |
| `src/components/MarkPicker.jsx` | The list that opens where several records share one spot (both fields). |
| `src/components/FallbackBoundary.jsx` | Shows the flat field if the 3-D field can't be drawn. |
| `src/useWidth.js` | Keeps a chart as wide as its box. |
| `src/components/Breakdown.jsx` | The "4 of 7 records" summary (also the legend) and the model-switch note. |
| `src/components/Inspector.jsx` | The selected record's row, prediction and values. |
| `src/components/RecordExplorer.jsx` | The record table, "Show suspicious only" and pages. |
| `src/components/Incompatible.jsx` | The explanation when a model can't read the chosen file. |
| `src/components/TestScores.jsx` | Held-out test scores for the chosen model. |
| **Analyze CSV** | |
| `src/components/AnalyzePage.jsx` + `src/analyze.css` | Model and column guide, template download, upload and examples, results, preview of the download, errors. |
| `src/useAnalyzeState.js` | The file, model and results. It drops answers that arrive after a newer choice. |
| `src/api.js` | Talks to the local Python server. |
| `src/explainError.js` | Adds a plain-English "where to look" line to `predict_csv.py`'s error messages. |
| `src/download.js` | Saves CSVs the server already sent, filtered rows, the template, and download previews. |
| **Alerts** | |
| `src/components/AlertsPage.jsx` | Cards, groups or a table with a details panel; traffic filters, search, order, pages, downloads, trust note. |
| `src/alerts.js` | Which rows are alerts, their order, groups of identical inputs and the traffic filters. |
| `src/useAlertsState.js` | The layout, order, filters, search, page and selected alert. |
| **Attack Statistics** | |
| `src/components/AttacksPage.jsx` | The page: your data first, then known attack types in the labelled test data. |
| `src/components/TrafficStats.jsx` + `src/stats.css` | Counts, value ranges and comparisons of up to six models. |
| `src/stats.js` | Which data to describe, the value ranges and model agreement. |
| `src/useFileComparison.js` | Asks the server for the other models' labels for the same file, on request. |
| `src/attacks.js` + `src/useAttackState.js` | Attack categories, descriptions, per-model totals, and the page's choices. |
| **Model Performance and About** | |
| `src/components/PerformancePage.jsx` | Comparison table, confusion matrix, score explanations, feature importance, split notes. |
| `src/importance.js` | Feature importance rows with readable input names (`service_http` becomes "Service = http"). |
| `src/components/AboutPage.jsx` + `src/about.css` | Problem, objectives, process, future work, model details and the data source. |
| `src/components/ArchitectureDiagram.jsx` + `src/architecture.js` | The interactive diagram of how the system's parts connect. |
| `src/components/CopyCommand.jsx` | A command with a copy button (kept for guides; not used by a view yet). |
| **Attack Radar and Sneak Past AI** | |
| `src/components/AttackRadarPage.jsx` + `src/useRadarState.js` | The port-scan replay page and its controls, counters and live rows. |
| `src/components/SneakGamePage.jsx`, `src/components/PhonePlayPage.jsx`, `src/components/FlowComposer.jsx` + `src/useGameState.js` | The classroom game on the laptop and on a phone. |
| `src/radarApi.js`, `src/qrSvg.js`, `src/radar.css`, `src/components/reactbits/` | Requests to the local server, the join QR code, and the styles and effects for these pages. |
| **Motion** | |
| `src/motion.js` | Whether the computer asks for reduced motion, and `animate`, the one frame loop used by the count-ups and the 3-D turns. It counts time from the first frame and limits how far one slow frame can jump, so a busy moment never shows a wrong number or skips the movement. |
| `src/components/CountUp.jsx`, `src/components/BusyBar.jsx` | Totals that count up to their exact value; the moving bar shown while Python works. |
| **Styles** | |
| `src/styles.css`, `src/dashboard.css` | Base styles, then the dashboard theme and layout that override them. |

## Design tokens (dashboard.css)

| Role | Value |
|------|-------|
| Ink: page, surface, raised, lines | `#0a111b`, `#101d2a`, `#192938`, `#2b3f51` |
| Text: main, secondary, muted | `#f2f6fc`, `#c3d0dd`, `#a3b5c6` |
| Normal / Suspicious (data colours only) | `#78b7ff` (blue ring) / `#f4b44f` (amber diamond) |
| Actions and highlights | `#79e4cf` (mint) on `#15313a` |
| Typeface | Atkinson Hyperlegible Next, bundled through npm. |

Animations are short and skipped when the computer asks for reduced motion.
