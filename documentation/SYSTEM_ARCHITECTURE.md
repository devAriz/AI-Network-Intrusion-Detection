# System architecture

This document explains how the parts of the AI-Based Network Intrusion Detection System
fit together. It has two halves:

- **Offline (done once):** turn the public NSL-KDD file into training data, train and
  compare the models, and save the results the dashboard shows.
- **Live (every time someone uses the dashboard):** a CSV file goes from the browser to a
  small Python server on the same computer, a saved model labels each row, and the answer
  comes back to the page.

The **About the Model** page in the dashboard has an interactive version of the same
diagram: click any box to see what it does, which files hold it and what it never does.

## 1. The big picture

The left side shows the original four models. The 16-input forest uses the same
prediction path on the right. Section 2 explains how their results reach
the dashboard without running the final evaluation again.

```
 OFFLINE (run once, from PowerShell)                       LIVE (each time the dashboard is used)

 NSL-KDD KDDTrain+.txt                                      Your CSV file
 125,973 records, 43 fields                                 (or one of the five examples)
        |                                                          |
        v                                                          v
 prepare_data.py / prepare_extended.py                      Web page (React, in the browser)
 keep 3 or 9 fields, label Normal/Suspicious                reads nothing itself; sends the file
        |                                                          |  POST /api/predict?model=<id>
        v                                                          v
 train_model.py / train_compare.py                          serve_dashboard.py (127.0.0.1:8765)
 grouped split (seed 42), 5-fold CV,                        size, host and origin checks;
 decision trees and random forests                          at most two analyses at a time
        |                                                          |
        v                                                          v
 artifacts/stage3, artifacts/stage6                         predict_csv.py
 model files (.joblib) + evaluation.json  ------------->    same checks and labels as the CLI
        |                                  trusted models          |
        v                                                          v
 export_overview_data.py                                    Saved model (.joblib)
 -> frontend/src/data/overview.json                         one label per row
 (retrospective scores, demo results,                              |
  attack statistics, feature importance)                           v
                                                            JSON answer -> tables, alerts,
                                                            charts, downloads (CLI's format)
```

## 2. The offline pipeline

| Step | Script | What it does | Output |
|------|--------|--------------|--------|
| Check a training CSV | `check_csv.py` | Checker for *labelled* files: confirms the four required columns (`duration_seconds`, `bytes_sent`, `bytes_received`, `label`), previews rows, counts them. Standard library only. Files to be *predicted* are checked by `predict_csv.py` instead: they need only the model's input columns (three for the original model) and no `label`. | Messages; exit code 0 or 1 |
| Prepare (3 inputs) | `prepare_data.py` | Reads `KDDTrain+.txt`, keeps duration, source bytes and destination bytes, maps `normal` to Normal and every attack to Suspicious. Counts any excluded row by reason (none were excluded). | `data/prepared/nsl_kdd_train.csv` |
| Prepare (9 inputs) | `prepare_extended.py` | Adds protocol type, service, flag, land, wrong fragment and urgent. | `data/prepared/nsl_kdd_train_extended.csv` |
| Train the original model | `train_model.py` | Grouped split, then a decision tree (`max_depth` 6, `min_samples_leaf` 20) and a majority baseline. | `artifacts/stage3/` |
| Compare models | `train_compare.py` | Same held-out set; 5-fold grouped cross-validation on the training part chooses the random forests' settings and names a winner by validation F1. | `artifacts/stage6/` |
| Re-check | `verify_stage3.py`, `verify_stage6.py` | Recompute every saved number from the saved files. | 22 of 22 and 27 of 27 checks |
| Export for the page | `export_overview_data.py` | Runs the same prediction code as the CLI on the demo files for all four models and copies the held-out results. | `frontend/src/data/overview.json` |
| Re-check the export | `verify_overview_data.py` | Recounts the export from the saved models and predictions. | 38 of 38 checks |
| Check the final evaluation | `verify_ml.py` | Checks the fingerprints, source labels and saved score arrays, then independently recomputes all metrics. | Five results on KDDTest+ and six retrospective results |
| Publish saved results locally | `ml_export.py` | Reads `artifacts/ml_v1/scores.npz` at the fixed thresholds. The browser receives aggregate results only. | `artifacts/ml_v1/evaluation.json`, `MODEL_COMPARISON.csv` and `frontend/src/data/ml.json` |
| Check the model descriptions | `export_ml_catalog.py --check` | Compares the catalogue with the saved choices. | `frontend/src/data/ml_models.json` |

KDDTest+ (22,544 records) is the only clean test. The evaluation plan included
the four original models and the 16-input forest. The 25,195 records reserved from
KDDTrain+ are **retrospective** because we studied errors on them before choosing the
16 inputs. The one-time scoring
step is complete. Neither the server nor the dashboard runs it.

### The grouped split (why the held-out set is unusual)

Many NSL-KDD records share exactly the same three inputs (for example, tens of thousands
of attack records have duration 0, 0 bytes sent and 0 bytes received). If copies of one
triple were in both training and testing, the test would partly measure memory, not
learning. So `train_model.py` keeps every copy of a triple together:

1. List the distinct (duration, sent, received) triples in sorted order.
2. Shuffle the list with `random.Random(42)`.
3. Move whole groups into the held-out set until it holds at least 20% of the records.

Result: **100,778 training records** (57,098 Suspicious, 56.7%) and **25,195 held-out
records** (1,532 attacks, 6.1%). The very large attack groups happened to land in
training, so the held-out set has far fewer attacks than the training set, and four attack
types (neptune, smurf, teardrop, land) do not appear in it at all. The held-out scores
therefore describe this particular set, not real networks. We use them to show why accuracy
can mislead.

The 5-fold cross-validation inside the training part (`assign_folds`) also keeps triples
together: whole groups go to whichever fold has the fewest rows so far.

### The models

| ID | Model | Inputs | Settings | Chosen how |
|----|-------|--------|----------|------------|
| `baseline` | Always "Suspicious" (the training majority) | none | none | Reference point only |
| `dt_3` | Decision tree (the original model, the default) | 3 | depth 6, leaf 20 | Fixed when the first model was built |
| `rf_3` | Random forest | 3 | 100 trees, depth 16, leaf 10 | Best of 6 settings by validation F1 |
| `dt_ext` | Decision tree | 9 | depth 6, leaf 20 | Same settings as `dt_3` |
| `rf_ext` | Random forest | 9 | 100 trees, depth 16, leaf 1 | Highest validation F1 among the original four (0.921) |
| `ml_compact` | Compact random forest (recommended) | 16 | 64 trees, threshold 0.20 | Training validation with four grouped folds |
| `ml_full` | Experimental random forest, kept in the code but not presented | 40 | 96 trees, threshold 0.17 | No clean test result |

The baseline is a reference calculation. The six selectable models use settings
fixed before the final evaluation. The original models flag scores above 0.50.
The 16-input forest flags scores at or above 0.20.
See the [project report](PROJECT_REPORT.md) for the training-only selection rule.

## 3. The live path, step by step

1. **The page** (`frontend/src/`, built into `frontend/dist/`) lets you pick a CSV file or an
   example and a model. The browser reads the file only to send it; the page itself never
   runs a model.
2. **The request.** `POST /api/predict?model=dt_3` with the file as `text/csv`.
3. **The server** (`serve_dashboard.py`, Python standard library only) checks, in order:
   - the `Host` header is `127.0.0.1` or `localhost` on an expected port (this blocks
     *DNS rebinding*, where another website pretends to be your computer);
   - the `Origin` header, if any, is this page;
   - the content type is `text/csv` and the model ID is one of the six in `model_catalog.py`;
   - there is exactly one size header, and the file is at most **20 MiB**, arrives within
     **60 seconds** and has at most **100,000 lines**;
   - no more than **two** analyses run at once (a third waits up to 60 seconds, then gets a
     "busy" message).
4. **Prediction** (`predict_csv.py`, the same code the command line uses):
   `decode_upload` checks the bytes are UTF-8 text, `read_rows` finds the model's columns and
   checks every value (for example, bytes must be whole numbers, not negative), and
   `predict` labels each row with the saved model.
5. **The answer** is JSON: the rows, the labels, counts and shares, the inputs the model read,
   and two ready-made CSV files (all rows, and only the flagged rows) in exactly the command
   line's format.
6. **The page** shows the answer on Analyze CSV, Alerts and Attack Statistics, and offers the
   downloads.

**Explaining an alert.** When someone selects a row in the Alerts table, the page sends that one row to
`POST /api/explain?model=dt_3`. The server makes the same checks as above and also refuses any other
model or more than one row. `explain_tree.py` reads the row's path from the saved tree with
scikit-learn's `decision_path` and returns the questions, the leaf's label and its training counts.

The file is held in memory for one request and is **never written to disk**. The server log
prints only the path (`/api/predict`), never the file name or contents.

### API reference

| Method and path | Answer |
|-----------------|--------|
| `GET /api/health` | `{"ok": true}` |
| `GET /api/examples` | The five examples with their IDs, titles, descriptions and filenames |
| `GET /api/examples/<id>` | One example's CSV (only IDs from the list; never a path) |
| `POST /api/predict?model=<id>` | Predictions for the uploaded CSV (see above) |
| `POST /api/explain?model=dt_3` | The default tree's path for one row, with the leaf's label and training counts |
| `GET /api/radar/info`, `GET /api/radar/state`, `POST /api/radar/control` | Attack Radar replay: details, progress and start, pause, reset or speed (full project only) |
| `GET /api/game/info`, `GET /api/game/leaderboard`, `POST /api/game/submit`, `POST /api/game/reset` | The classroom game (full project only) |
| `GET /` and page files | The built dashboard from `frontend/dist` (no folder listings) |

The API's answers are JSON, except `GET /api/examples/<id>`, which sends the CSV file itself.
Every API error has an `error` message written for a person. The page files are ordinary
HTML, JavaScript and CSS; a missing page file, or a method the server doesn't support (such
as `PUT`), gets Python's standard HTML error page instead (404 or 501).

- **A file Python rejects** (for example a missing column or `-20` bytes) is an ordinary,
  expected outcome, so it comes back with status **200** and `"ok": false`, plus
  `predict_csv.py`'s message naming the row and column. The page checks `ok` before showing
  results. Nothing is labelled.
- **Problems with the request itself** use error statuses: 400 (unknown model ID, a repeated
  size header or a chunked upload, or an upload that was cut off), 403 (not from this computer),
  404 (unknown address), 408 (the upload took longer than 60 seconds), 411 (no size header, or one that
  is not a whole number), 413 (over 20 MiB), 415 (not `text/csv`), 503 (two analyses already running for 60 seconds,
  an example file is unavailable, the frontend hasn't been built yet, or a model file is unavailable) and 500 (an unexpected server error, with a general
  message that never repeats the error's details).
- **When the server is busy** it still reads the whole upload (and throws it away) before
  answering 503, so the browser receives the message instead of a dropped connection. Similarly,
  for early POST error replies (`408`, `413`, and 4xx), the server half-closes and briefly
  drains unread upload bytes (`lingering_close`) so Windows does not reset the connection before
  the client reads the JSON error.
- **If the browser tab closes** while an API answer is being sent, the server writes one
  short line in its window and carries on; no error report is printed. (For the example CSV
  and the page files, Python's standard error report may still appear; it is harmless.)

## 4. The web page

React 19 and Vite 8. The address after `#` chooses the view, so Back and Forward work.

| View | Main files | Data it uses |
|------|-----------|--------------|
| Overview | `OverviewPage.jsx`, `PredictionCube.jsx` (3-D), `PredictionField.jsx` (flat), `fieldLayout3d.js` | `overview.json` (saved results; runs no model) |
| Analyze CSV | `AnalyzePage.jsx`, `useAnalyzeState.js`, `download.js` | The live API |
| Alerts | `AlertsPage.jsx`, `WhyFlagged.jsx`, `alerts.js`, `useAlertsState.js` | The current Analyze CSV results. For the default tree, `POST /api/explain` returns the selected row's path (`explain_tree.py`) |
| Attack Statistics | `AttacksPage.jsx`, `attacks.js`, `TrafficStats.jsx` | `attack_stats` in `overview.json`, plus the current file |
| Model Performance | `PerformancePage.jsx`, `importance.js` | Clean and retrospective scores in `ml.json` plus original model details in `overview.json` |
| About the Model | `AboutPage.jsx`, `ArchitectureDiagram.jsx`, `architecture.js` | Fixed text, checked against the code |
| Attack Radar (optional) | `AttackRadarPage.jsx`, `useRadarState.js` | The radar API |
| Sneak Past AI (optional) | `SneakGamePage.jsx`, `useGameState.js` | The game API |

Each page's choices live in a small *hook* (a reusable piece of React state) kept in
`App.jsx`, so moving between pages never loses a result.

The submission ZIP and the Git repository contain the built page in `frontend/dist`, so it runs without Node.js. `dist/build.json`
records fingerprints of the source and built files, and packaging refuses a build that is out of date.

### Optional Attack Radar and game

Attack Radar uses a separate random forest (48 trees, threshold 0.25) trained on corrected CIC-IDS2017
recordings. `radar_live.py` replays 2,283 recorded connections in time order and scores each one as it
arrives. It detects **port scans only**. It never listens to a real network. `radar_game.py` uses the same
model for the classroom game.

The model and recordings are in `artifacts/radar_v1/` and `data/prepared/cicids2017/` in our full project.
They are not in the ZIP or the public repository because we found no clear permission to share them. Without them the server reports
that radar is unavailable and the page hides both tabs. See the [radar data notes](RADAR_DATA.md).

### Why a 3-D view?

The Overview's "Prediction field" places each record by **bytes sent** (across), **bytes
received** (up) and **duration** (depth): exactly the three inputs the original model reads.
Seeing the records where the model sees them makes its decisions easier to discuss. The
3-D view is drawn as plain SVG (no 3-D library), can be turned with the mouse, the keyboard
or buttons, and has a flat two-input alternative. If the 3-D view fails, the flat view
appears automatically.

## 5. Safety and privacy by design

| Rule | How it is enforced |
|------|-------------------|
| Only this computer can connect | The server listens on `127.0.0.1` only, and checks `Host` and `Origin`. The optional `--classroom` mode opens a second server that offers only the game to the local network. It is off by default |
| Uploads are never stored | The bytes stay in memory for one request; nothing writes them to disk; logs omit file names |
| Only trusted models are loaded | Model files come from `model_catalog.py`; the API takes an ID, never a path or a file. Uploaded files are never unpickled. `validate_model` checks each bundle's format, inputs and labels |
| No invented facts about uploads | The page never assigns attack names, severity, confidence, addresses or locations to your rows. Attack names appear only for the labelled held-out set |
| Bounded work | 20 MiB, 100,000 lines, 60-second upload deadline, two analyses at a time |
| No path tricks | Paths containing `..` or backslashes are refused; examples are looked up by ID |

## 6. Testing at each layer

| Layer | Tests | Count |
|-------|-------|-------|
| Python: preparation, prediction, API, packaging | `tests/test_*.py` (`unittest`) | see [TEST_SUMMARY.md](TEST_SUMMARY.md) |
| Saved results | `verify_stage3.py`, `verify_stage6.py`, `verify_overview_data.py` | 22, 27, 38 checks |
| Final evaluation | `verify_ml.py` | 11 model results on two datasets |
| Page logic | `frontend/tests/*.test.js` (Node's test runner) | see the test summary |
| Whole dashboard in Edge | `frontend/browser/*.spec.js` (Playwright), including an accessibility audit | see the test summary |
| Animations, with motion allowed and with reduced motion | `frontend/browser/motion-check.mjs` | see the test summary |
