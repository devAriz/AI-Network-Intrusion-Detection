# Project progress • 15 December 2026

## Current task and handoff

**Development stopped at the user's request.** The final unit was restoring the React build and checking the six routes. This is a recovery checkpoint for Claude Opus 5.5, not a submission-ready release. Read [OPUS_HANDOFF.md](OPUS_HANDOFF.md) for the exact next task, commands, file inventory and remaining acceptance criteria. No other assistant was launched for the handoff.

- [x] Inspected the source, historical instructions, datasets, installed packages, saved metadata and application behavior. Preserved the pre-edit snapshot and the interrupted Git checkpoint.
- [x] Verified that the local and GitHub `main` both started at `5386bcbea4dcc61dc6447c1774329b807dabc98f`. The handoff commit is the next checkpoint. Use `git log -1 --oneline` for its ID.
- [x] Loaded the four original models using the pinned packages in `.venv312`. Left `.venv` and Windows policies alone.
- [x] Checked data preparation, saved models, repeat training, grouped validation, prediction parity, CSV errors, API and Streamlit. Compared all original files in `data/` and `artifacts/` against the pre-edit ZIP. All matched byte for byte.
- [x] Restored the missing dashboard stylesheet and two React pages, built production assets, launched the local Python server, inspected two Overview screenshots and passed the six-route Edge smoke test. Stopped the test server after the run.
- [x] Saved the suggested group roles. Preserved the unfinished traffic helpers separately.
- [ ] Next development unit after explicit transfer — connect dataset statistics to the active analysis, test source changes and keep historical labels separate.
- [ ] Complete the Alerts table and inspector, CSV templates and preview, dimensional visualization, remaining learning content and responsive design.
- [ ] Complete browser journeys, accessibility checks and two full visual passes across the six specified sizes.
- [ ] Finish launch/setup, project report, viva, demo, slides, test report, clean submission ZIP, extracted-package checks and independent Phase 10 review.

## Claude Opus 5.5 session log (from 15 December 2026, 19:00)

The user transferred control to Claude Opus 5.5 and authorized it to replace the Astra-only
roles and stage pauses for this run (including four Opus reviewers at Phase 10). Codex and
`run-build.ps1` are not used. Python commands below use `.\.venv312\Scripts\python.exe`.

| # | Milestone | Files | Evidence (observed) |
|---|---|---|---|
| 0 | Recovered the handoff. Codex had staged its checkpoint but not committed it; the index stayed unchanged for 10+ minutes, so it was committed unmodified as `fe0b2a8` and pushed. | (Codex files) | `pip check`: no broken requirements. All four models load. Build OK. 10/10 Node tests. Route smoke test 1 passed. |
| A | Attack Statistics now starts with **Predictions in your data**: the current analysis or the Overview example (never a pending, stale, failed, cleared or incompatible result), counts, three range charts (duration, bytes sent, bytes received) and an on-request comparison of all four models on the same file, run by Python. The labelled test-set section is kept separately and renamed. | `stats.js`, `stats.css`, `useFileComparison.js`, `components/TrafficStats.jsx`, `AttacksPage.jsx`, `useAttackState.js`, `App.jsx`, `overview.js` (JSON import attribute so Node can test it), `package.json` (test scripts, name), `tests/stats.test.js`, `browser/cli.js`, `browser/journey.spec.js`, `browser/capture.mjs` | Node: 17 passed, 0 failed. Playwright `journey.spec.js`: 5 passed (1.6 min): upload → model switch → statistics → alerts → clear; all 12 example/model pairs byte-identical to the CLI or showing the CLI's own error; 9 rejected files plus an unknown category show Python's message and recover; unreachable server + retry; held older answer never replaces newer model (interception asserted). |
| B | The Overview's **Prediction field is now 3-D** (bytes sent × bytes received × duration, log scales with a shaded zero band), with the flat chart kept as the **Flat** alternative. Drag, buttons or Shift + arrows turn it; + / − zoom towards the selected record; 0 or **Reset view** resets. Arrow keys, Home/End and Page keys select records as before; hovering shows a record's values; identical records sit side by side in small files, and a crowded spot opens a list in large ones. Marks keep their places when the model changes. A gentle opening turn plays only when motion is allowed. If the 3-D view fails to draw, the flat view appears with a note. The removed `NotBuiltYet.jsx` (no remaining users) and its CSS, and the new `CopyCommand.jsx`, were left by an earlier stopped agent; checked and kept. | `fieldLayout3d.js`, `components/PredictionCube.jsx`, `cube.css`, `components/MarkPicker.jsx` (shared with the flat view), `components/FallbackBoundary.jsx`, `useWidth.js`, `PredictionField.jsx`, `OverviewPage.jsx`, `useOverviewState.js`, `styles.css`, `tests/fieldLayout3d.test.js`, `browser/overview.spec.js`, `browser/capture.mjs` | Node: 27 passed, 0 failed. Playwright: 12 passed (routes 1, journey 5, overview 6: keyboard, click, drag, buttons, zoom, twins 2 and 6, model switch keeps positions, flat switch keeps selection, 400-sample picker + Escape, forced-failure fallback). Opening animation observed moving then settling (motion allowed). Screenshots at six sizes in `.verification/screens/m2/`: no console errors, no horizontal overflow. |
| C | **All six views finished.** Analyze CSV: template download per model (one classroom-demo row; Python accepts it unchanged) and a preview of the downloaded file. Alerts: a **Table** layout with a details panel (all values, matching traffic filters, other alerts with identical inputs), and **traffic filters** (no bytes either way, nothing received, zero duration, 10,000+ bytes; AND logic; counts on each) applied to cards, groups, table and "download matching". Model Performance: **feature importance** from `top_inputs` (already exported and verified) with readable names and an "all other inputs" share; baseline explained. About: problem, six objectives, interactive **architecture diagram** (two lanes, toolbar keyboard pattern; every file/function name checked against the code; two draft claims corrected: the server queues a third analysis, and preparation counts excluded rows), future work, data source and terms. Short model names in menus; phone tabs use short labels; shorter Overview top on phones. READMEs updated. | `alerts.js`, `useAlertsState.js`, `AlertsPage.jsx`, `analyze.css`, `download.js`, `AnalyzePage.jsx`, `importance.js`, `PerformancePage.jsx`, `stats.css`, `architecture.js`, `ArchitectureDiagram.jsx`, `AboutPage.jsx`, `about.css`, `overview.js`, `Settings.jsx`, `AttacksPage.jsx`, `views.js`, `Masthead.jsx`, `OverviewPage.jsx`, `dashboard.css`, tests (`analyze.test.js`, `importance.test.js`, `alerts.spec.js`, `pages.spec.js`, `journey.spec.js`), `capture.mjs`, `README.md`, `frontend/README.md`, `CLAUDE.md` | Node: 33 passed, 0 failed. Playwright: 19 passed (2.4 min), incl. alerts table/filters/search/order/downloads equal to the CLI rows, 400-sample filter counts and paging, zero-alert file; templates for all 4 models accepted by the CLI and the dashboard's download equals the CLI's; preview equals the download; importance values (94.7% / 5.0% / 0.4% for the tree; "about 12.0%" others for the 9-input forest); diagram keyboard (arrows, Home/End, one Tab stop per lane). Screenshots of 8 page states × 6 sizes in `.verification/screens/m3/` (+ `m3b` phone fixes): no console errors, no horizontal overflow. |

## Observed acceptance results

These are from actual runs in this working folder. The ignored `.verification/` folder holds local evidence, including `unittest.log`, `stage3.log`, `stage6.log`, `overview.log`, `retrain.log`, `verify-repeat.log`, `sensitivity.log` and `smoke.log`. GitHub clones do not contain this folder.

| Check | Observed result |
|---|---|
| Practice and padded CSV | Both 7 rows, exit 0. Preview bytes sent 320, 850, 60. Missing column named bytes_received and exited 1 as intended. |
| Raw conversion | 125,973 considered, 0 excluded, 67,343 Normal, 58,630 Suspicious. Both regenerated CSVs matched the project copies by SHA-256. |
| Seed 42 tree | 100,778 training, 25,195 held out. Two fresh prediction CSVs and the saved original had identical hashes. |
| Python dependency and regression checks | `No broken requirements found.` • `Ran 31 tests in 399.446s` • `OK`. Covers preparation/rollback, CLI, local HTTP and Streamlit AppTest. |
| Saved verifiers | Stage 3 `22 of 22 checks passed.` • Stage 6 `27 of 27 checks passed.` • Overview `38 of 38 checks passed.` The 35 original Overview checks were retained. |
| Full comparison rerun | Training exit 0 in 540 seconds. Fresh Stage 6 `27 of 27 checks passed.` All four CLI models reproduced all 25,195 saved predictions. The original and new Stage 6 prediction files matched by SHA-256. |
| Seven-row demo | Three-feature tree flagged rows 2, 4, 6, 7. Forest flagged 2, 6, 7. The two extended models correctly refused this three-feature file. All four models flagged 4, 3, 4, 4 respectively on the nine-feature demo. |
| 400-row sample | Tree 3, forest 3, tree 9, forest 9 flagged 17, 17, 23, 25 respectively. API prediction downloads matched CLI bytes for all four. Alert-only rows also matched. End-to-end browser download parity remains pending. |
| Frontend | 10 Node tests passed, 0 failed. Vite 8.3.8 built 2,113 modules. Edge smoke test `1 passed (7.4s)` at 1440×940 with reduced motion. It checked six routes, model and baseline controls, About inputs, Back, reload and console errors. |
| Visual inspection | Overview only at 1366×768 and 390×844. See local `before-1366.png` and `before-390.png` in `.verification/`. The mobile first screen leaves the chart below the fold and truncates the long selected model name. |

### Verified ML figures

The positive label is Suspicious. TN and TP mean correctly predicted Normal and Suspicious. FP counts false alarms. FN counts missed attacks. Validation F1 is the equally weighted mean of five training folds. Other metrics below come from the held-out set.

| Method | Validation F1 | Accuracy | Precision | Recall | F1 | TN | FP | FN | TP |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Training majority | 0.2768 | 0.0608 | 0.0608 | 1.0000 | 0.1146 | 0 | 23,663 | 0 | 1,532 |
| Tree 3 | 0.5211 | 0.9603 | 0.8302 | 0.4373 | 0.5729 | 23,526 | 137 | 862 | 670 |
| Forest 3 | 0.7027 | 0.9620 | 0.8747 | 0.4373 | 0.5831 | 23,567 | 96 | 862 | 670 |
| Tree 9 | 0.8663 | 0.9441 | 0.5512 | 0.4354 | 0.4865 | 23,120 | 543 | 865 | 667 |
| Forest 9 | 0.9210 | 0.9411 | 0.5167 | 0.4732 | 0.4940 | 22,985 | 678 | 807 | 725 |

There were 42,355 distinct duration/sent/received triples. Training had 43,680 Normal and 57,098 Suspicious rows. Testing had 23,663 Normal and 1,532 Suspicious rows. The tree got 96.03% correct because most test rows were Normal. It missed 862 of 1,532 attacks. No triple crossed the split. The all-zero triple accounts for 48,632 training rows. Four attack names appear only in training. Of the original tree's held-out cases it caught 450/451 portsweep and 0/245 nmap.

Forest 9 won validation. Its recall fell from 0.8801 on validation to 0.4732 on test. Folds had 11,471 / 11,471 / 11,471 / 54,895 / 11,470 rows with 34.91% / 29.55% / 20.36% / 85.51% / 3.74% Suspicious. The training-only sensitivity run compared two depth-16 forests. Minimum leaf size 1 gave mean F1 0.92100 and pooled F1 0.73676. Size 10 gave 0.92072 and 0.91316. Pooling counts each validation prediction once. Large groups can reverse the ranking. We kept the original selection and artifacts. The historical README records that an earlier single-split run had already printed held-out scores. Do not claim the test set has never been seen or tune against it.

## Known issues and blockers

- Windows Application Control blocked native imports in the original Python 3.15.1 environment. Initial Stage 3 stopped after 13 checks, Stage 6 stopped on import and Overview reported 24/35. The separate Python 3.12.14 environment resolved this for all completed checks. First imports and training can take minutes.
- The first interrupted React build lacked three files. This is resolved. The old README, frontend README, package description, unused placeholder component and historical workflow files still need reconciliation.
- A clean Git clone omits raw data, prepared data, held-out prediction CSVs, installed dependencies and compiled assets. Reproduction instructions are in the handoff. The in-progress traffic helpers have only a syntax check. The group document links to future report and viva files.
- There is no outstanding technical blocker to the next development unit. Work is paused by user direction. No release ZIP, final accessibility verdict or four-reviewer sign-off exists.

## Recovery

Before Git initialization, `.checkpoints/before-takeover.zip` captured 101 files and verified the originals byte for byte. Its SHA-256 is `3dfa8d836f18b0e4d02ac7686ba8343a59010793d34374521207848b1c9e9a83`. An additional local `.checkpoints/resume-01a27951.zip` and Git commit `5386bcb` preserve the interrupted state. Extract backups to another folder only. Never replace the current project with an older snapshot.
