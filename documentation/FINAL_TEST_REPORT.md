# Final test report

**Date:** 15 December 2026 · **Computer:** Windows 11 Pro · **Python** 3.12.14
(scikit-learn 1.9.1, pandas 3.1.1, Streamlit 1.67.0) · **Node.js** 26.12.1, npm 12.2.1 ·
**Browser** Microsoft Edge through Playwright 1.66.0

Every result below was observed on this computer in the final working folder; the outputs
are copied from the real runs, not predicted. Local copies of the logs are in the ignored
`.verification/` folder (they are not part of the Git repository).

## Summary

| Suite | Command | Result |
|-------|---------|--------|
| Python unit and integration tests | `.\.venv312\Scripts\python.exe -m unittest discover -s tests` | `Ran 32 tests` … `OK` |
| Stage 1 checks | `check_csv.py` on the two practice files | 7 rows, exit 0; missing `bytes_received`, exit 1 |
| Stage 2 check | `check_csv.py data\prepared\nsl_kdd_train.csv` | `Number of data rows: 125973` |
| Stage 3 verifier | `verify_stage3.py data\prepared\nsl_kdd_train.csv artifacts\stage3` | `22 of 22 checks passed.` |
| Stage 4 check | `predict_csv.py data\example_unlabeled.csv <output>` | `Records: 7`, `Normal: 3`, `Suspicious: 4` |
| Stage 6 verifier | `verify_stage6.py` | `27 of 27 checks passed.` |
| Dashboard data verifier | `verify_overview_data.py` | `38 of 38 checks passed.` |
| Page-logic tests | `npm test` (in `frontend`) | `tests 33`, `pass 33`, `fail 0` |
| Browser tests, incl. accessibility | `npm run test:browser` (in `frontend`, dashboard running) | `48 passed (5.0m)` |
| Motion check (animations allowed) | `node browser/motion-check.mjs` | 14 PASS, exit 0 |
| Screenshots, 8 page states × 6 sizes | `node browser/capture.mjs m4` | `No console errors or horizontal overflow.` |
| One-command start | `.\start_dashboard.cmd` | Starts; a second copy stops with the "already in use" message, exit 1 |
| Slide deck | skill validator + render in PowerPoint 16 | `All validations PASSED!`, 14 slides inspected |

## 1. Python (backend, data and models)

`Ran 32 tests in 63.718s` · `OK`. What they cover:

| File | Tests | Covers |
|------|------:|--------|
| `tests/test_preparation.py` | 8 | Conversion of NSL-KDD rows, exclusion reasons, exact integers, refusing to overwrite inputs, restoring the old files when a write fails, bad headers and missing fields |
| `tests/test_prediction.py` | 10 | Reordered and extra columns, invalid CSVs (empty, duplicate headers, wrong field counts, null characters), encodings, negative and invalid numbers, unknown categories, bad model metadata, output protection, the classroom demo, the reordered held-out set, the Stage 3 verifier |
| `tests/test_api.py` | 8 | Health, examples and unknown routes; Host/Origin/type/size rejections; no partial results on input errors; line limit and upload deadline; model errors vs CSV errors; downloads; all four models equal the CLI; **a second server on the same port is refused** |
| `tests/test_streamlit.py` | 6 | All Streamlit views and the demo, upload removal, navigation, every model equals the shared predictor, unavailable models and missing files |

Stage checks (observed output):

```text
check_csv.py data/practice_traffic.csv            -> Number of data rows: 7            (exit 0)
check_csv.py data/practice_missing_column.csv     -> ERROR: Required column 'bytes_received' is missing ... (exit 1)
check_csv.py data/prepared/nsl_kdd_train.csv      -> Number of data rows: 125973
verify_stage3.py ...                              -> 22 of 22 checks passed.
predict_csv.py data/example_unlabeled.csv ...     -> Records: 7 / Normal: 3 / Suspicious: 4
predict_csv.py data/example_invalid.csv ...       -> ERROR: data row 2, column 'bytes_sent' has '-20'. ... No predictions were written. (exit 1)
verify_stage6.py                                  -> 27 of 27 checks passed.
verify_overview_data.py                           -> 38 of 38 checks passed.
```

## 2. Page logic (Node)

`npm test`: `tests 33`, `pass 33`, `fail 0`. Covers the alert grouping, ordering, paging and
search; traffic filters; CSV parsing and escaping; download files; templates; the 3-D layout
(axes, labels, identical-record groups, 345 distinct points in the 400-record sample, zoom
keeping the focus fixed, the cube fitting its box); feature-importance labels.

## 3. Browser tests (Playwright, Microsoft Edge, reduced motion)

`48 passed (5.0m)`, against the production build served by `serve_dashboard.py`.

| File | Tests | What is checked |
|------|------:|-----------------|
| `routes.spec.js` | 1 | Six views, Back/Forward, model comparison, project guide |
| `journey.spec.js` | 6 | Upload → switch model → compare → alerts → clear; **every example with every model equals the CLI's file byte for byte**; rejected files show Python's message and a good file recovers; unreachable server and **Try again**; a slow answer for an older model never replaces a newer one; every model's template is accepted by Python and the preview equals the download |
| `overview.spec.js` | 6 | 3-D keyboard selection and view keys; click vs drag; identical records 2 and 6; model change relabels in place and the flat view keeps the selection; crowded spots in the 400-record sample; forced 3-D failure falls back to the flat view |
| `alerts.spec.js` | 3 | Table, details, filters, search, order and downloads equal to the CLI; 400-record sample counts and paging; a file with no alerts |
| `pages.spec.js` | 3 | Feature importance values; About page and keyboard-friendly architecture diagram; short model names |
| `demo-script.spec.js` | 1 | Every step of [DEMO_SCRIPT.md](DEMO_SCRIPT.md) shows what the script promises |
| `a11y.spec.js` | 28 | axe-core WCAG 2.0–2.2 A/AA audit of 14 page states at 1366×768 and 390×844 |

**Accessibility.** The first audit found 2 problems (3 failing states), both fixed: the
selected row button in the Overview's record table had too little contrast, and the download
preview could scroll but could not be reached with the keyboard. After the fixes all 28
passed. Keyboard use was also checked by the tests above (arrow keys in the 3-D field and the
architecture diagram, one Tab stop per toolbar, Escape closing the overlap list and returning
focus). Automated rules cannot prove full accessibility; screen-reader testing with a real
user was not done.

## 4. Motion (animations allowed)

`node browser/motion-check.mjs`, 14 checks, all PASS: the Overview count runs up and ends at
4; the 3-D field turns into place and then stops; a model change pulses the changed record
and the count ends at 3; a new selection plays the halo; page changes fade in; importance
bars grow; a loading bar shows and moves while Python works and disappears with the results;
the Analyze count ends at the exact value (1 of 2); no console errors. With reduced motion
(used by all other browser tests) these are skipped.

## 5. Visual checks

Two full passes of all six pages at 1920×1080, 1536×864, 1366×768, 1280×720, 768×1024 and
390×844 (folders `m3` and `m4`, 8 page states each, plus full-page captures). Both runs
reported `No console errors or horizontal overflow.` Problems found by looking and fixed:
an axis title clipped on phones, ID labels overlapping marks, a misaligned model menu, a
too-large cube, a crowded phone first screen, and an awkward sentence on Model Performance.

## 6. Bugs found during final testing

| Bug | How it was found | Fix | Evidence |
|-----|------------------|-----|----------|
| On Windows, a second copy of the server could listen on port 8765 at the same time as the first, silently (Python's "address reuse" option behaves differently on Windows) | Testing `start_dashboard.cmd` while the dashboard was running: two listeners (PIDs 22712 and 13144) | `LocalServer` asks Windows for exclusive use of the port | Second launcher printed `ERROR: port 8765 is already in use…`, exit 1; regression test in `test_api.py` |
| Low contrast on the selected record button; unreachable scroll area | Accessibility audit | Dark text on mint; focusable, named region | 28 of 28 audits pass |

## 7. Not tested, or tested only partly

- **Another computer.** Everything ran on one Windows 11 computer. The clean-clone steps in
  [INSTALLATION_GUIDE.md](INSTALLATION_GUIDE.md) and the submission ZIP are checked separately
  (see PROJECT_PROGRESS.md).
- **Other browsers.** Only Microsoft Edge was automated. The page uses standard features, but
  Firefox and Safari were not tested.
- **Screen readers.** Roles and names are checked automatically; no session with NVDA or
  Narrator was recorded.
- **Real touch devices.** Phone sizes were tested in Edge's emulation, not on a phone.
- **Very large files.** The limits (20 MB, 100,000 lines) are tested, but speed was measured
  only on the provided files.
