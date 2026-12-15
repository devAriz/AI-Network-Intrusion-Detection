# Overview (React + Vite)

The React dashboard for the intrusion detection project: the Overview, the Analyze CSV page,
the Alerts page and the Attack Statistics page. The project's main README.md explains them.
See "Overview prototype (React)", which includes a 30-second classroom walkthrough, "Analyze
CSV page and the local API", "Alerts page (React)" and "Attack Statistics page (React)".

## Run it (Windows PowerShell, from the project folder)

```powershell
.\.venv\Scripts\python.exe serve_dashboard.py
```

That one command runs the dashboard and the prediction API it needs. It builds the page
first if needed, which uses Node.js and npm. It then opens http://127.0.0.1:8765. Stop it
with Ctrl+C.

For development with instant reloads, run `npm run dev` in this folder
(http://127.0.0.1:5173). Keep `serve_dashboard.py` running in a second terminal, because
Analyze CSV and Alerts need it; the Overview and Attack Statistics work without it.

## Where the numbers come from

The Overview and Attack Statistics pages do not run a model. `src/data/overview.json` is written by
`export_overview_data.py`, one folder up, and checked by `verify_overview_data.py`. Don't
edit it by hand; run the export again instead.

## Files

| File | What it does |
|------|--------------|
| `src/App.jsx` | Picks the view from the address (`#/overview`, ...) and holds the Overview's state. |
| `src/useOverviewState.js` | Dataset, model, selected record, filter and table page, plus what a model switch changed. |
| `src/overview.js` | Reads `overview.json`: files, records, predictions, compatibility and labels. |
| `src/fieldLayout.js` | Places each record in the Prediction field by bytes sent and received (log scale, zero lanes). |
| `src/views.js` | The six views. Overview, Analyze CSV, Alerts and Attack Statistics are built; the other two point to Streamlit. |
| `src/components/Masthead.jsx` | Title, the page tabs and the "Views in Streamlit" menu. |
| `src/components/Settings.jsx` | The Dataset and Model menus. |
| `src/components/PredictionField.jsx` | The field: marks, selection, keyboard and touch, the crowded-spot picker. |
| `src/components/Breakdown.jsx` | The "4 of 7 records" summary (also the legend) and the model-switch note. |
| `src/components/Inspector.jsx` | The selected record's row, prediction and values. |
| `src/components/RecordExplorer.jsx` | The record table, "Show suspicious only" and pages. |
| `src/components/Incompatible.jsx` | The explanation when a model can't read the chosen file. |
| `src/components/TestScores.jsx` | Held-out test scores for the chosen model. |
| `src/components/AnalyzePage.jsx` | The Analyze CSV page: model and column guide, upload and examples, results, errors. |
| `src/useAnalyzeState.js` | The Analyze page's file, model and results. It drops answers that arrive after a newer choice. |
| `src/api.js` | Talks to the local Python server (`serve_dashboard.py`, one folder up). |
| `src/explainError.js` | Adds a plain-English "where to look" line to `predict_csv.py`'s error messages. |
| `src/download.js` | Saves a CSV the server already sent (the predictions file, or the alerts file). |
| `src/components/AlertsPage.jsx` | The Alerts page: start buttons, alert cards or groups, order, pages, download, trust note. |
| `src/alerts.js` | Which rows are alerts, their order, and groups of identical model inputs. |
| `src/useAlertsState.js` | The Alerts page's view (each alert or grouped), order and page. |
| `src/components/AttacksPage.jsx` | The Attack Statistics page: model menu, counts, the table by kind and type, the selected-type panel, notes. |
| `src/attacks.js` | Attack categories and plain-language descriptions, and per-model totals from `attack_stats` in `overview.json`. |
| `src/useAttackState.js` | The Attack Statistics page's model and selected attack type. |
| `src/components/NotBuiltYet.jsx` | The page shown for the two views that are still only in Streamlit. |
| `src/styles.css` | All styles. The colours and sizes are defined once at the top. |

## Design tokens

| Role | Value |
|------|-------|
| Ink: page, surface, raised | `#0b1119`, `#111a27`, `#192435` |
| Off-white text: main, secondary, muted | `#f2f4ef`, `#c2c9d4`, `#9aa4b6` |
| Normal / Suspicious (data colours only) | `#5b8fd0` (blue ring) / `#c98500` (amber diamond) |
| Typefaces | STIX Two Text (title, headings); Atkinson Hyperlegible Next (everything else). Both are bundled through npm. |
