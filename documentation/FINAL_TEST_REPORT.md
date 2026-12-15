# Final test report

**Date:** 16 December 2026 · **Computer:** Windows 11 Pro · **Python** 3.12.14
(scikit-learn 1.9.1, pandas 3.1.1, Streamlit 1.67.0) · **Node.js** 26.12.1 with npm 12.2.1
(installed separately; Node's bundled npm is 11.20.0) · **Browser** Microsoft Edge through
Playwright 1.66.0

Every result below was observed on this computer. The outputs are copied from the real runs,
not predicted. When a run failed, the failure is reported here too. Local copies of the logs
are in the ignored `.verification/` folder, which is not part of the Git repository.

## Summary

| Suite | Command | Result |
|-------|---------|--------|
| Python unit and integration tests | `.\.venv312\Scripts\python.exe -m unittest discover -s tests` | `Ran 39 tests in 36.149s` · `OK` |
| Stage 1 checks | `check_csv.py` on the two practice files | 7 rows, exit 0; missing `bytes_received`, exit 1 |
| Stage 2 check | `check_csv.py data\prepared\nsl_kdd_train.csv` | `Number of data rows: 125973`, exit 0 |
| Stage 3 verifier | `verify_stage3.py data\prepared\nsl_kdd_train.csv artifacts\stage3` | `22 of 22 checks passed.` |
| Stage 4 check | `predict_csv.py data\example_unlabeled.csv <output>` | `Records: 7`, `Normal: 3`, `Suspicious: 4` |
| Stage 6 verifier | `verify_stage6.py` | `27 of 27 checks passed.` |
| Dashboard data verifier | `verify_overview_data.py` | `38 of 38 checks passed.` |
| Page-logic tests | `npm test` (in `frontend`) | `tests 39`, `pass 39`, `fail 0` |
| Browser tests, incl. accessibility | `npm run test:browser` (in `frontend`, dashboard running) | 54 tests; see [section 3](#3-browser-tests-playwright-microsoft-edge-reduced-motion) for every full run |
| Motion check | `node browser/motion-check.mjs` | 19 PASS, exit 0 |
| Screenshots, 8 page states × 6 sizes | `node browser/capture.mjs opus1` | `No console errors or horizontal overflow.` |
| Fresh clone from GitHub, training repeated | [INSTALLATION_GUIDE.md](INSTALLATION_GUIDE.md) steps 5–6 | Four regenerated files byte-identical; 22, 27, 38 checks and 39 tests pass in the clone |
| Slide deck | rendered in PowerPoint, text compared before and after | 14 slides inspected, 15 intended text changes and no others |

## 1. Python (backend, data and models)

`Ran 39 tests in 36.149s` · `OK`. What they cover:

| File | Tests | Covers |
|------|------:|--------|
| `tests/test_preparation.py` | 8 | Conversion of NSL-KDD rows, exclusion reasons, exact integers, refusing to overwrite inputs, restoring the old files when a write fails, bad headers and missing fields |
| `tests/test_prediction.py` | 10 | Reordered and extra columns, invalid CSVs (empty, duplicate headers, wrong field counts, null characters), encodings, negative and invalid numbers, unknown categories, bad model metadata, output protection, the classroom demo, the reordered held-out set, the Stage 3 verifier |
| `tests/test_api.py` | 8 | Health, examples and unknown routes; Host/Origin/type/size rejections; no partial results on input errors; line limit and upload deadline; model errors vs CSV errors; downloads; all four models equal the CLI; **a second server on the same port is refused** |
| `tests/test_streamlit.py` | 6 | All Streamlit views and the demo, upload removal, navigation, every model equals the shared predictor, unavailable models and missing files |
| `tests/test_packaging.py` | 7 | The ZIP holds only the named files with exact hashes; unrelated output is kept; a missing or changed input never produces an archive; unsafe or duplicate paths are refused; verification rejects extra entries, links and changed bytes; **every file in the repository is either packaged or listed as development-only** |

Stage checks (observed output):

```text
check_csv.py data/practice_traffic.csv            -> Number of data rows: 7            (exit 0)
check_csv.py data/practice_missing_column.csv     -> ERROR: Required column 'bytes_received' is missing ... (exit 1)
check_csv.py data/prepared/nsl_kdd_train.csv      -> Number of data rows: 125973       (exit 0)
verify_stage3.py ...                              -> 22 of 22 checks passed.
predict_csv.py data/example_unlabeled.csv ...     -> Records: 7 / Normal: 3 / Suspicious: 4
predict_csv.py data/example_invalid.csv ...       -> ERROR: data row 2, column 'bytes_sent' has '-20'. ... No predictions were written. (exit 1)
verify_stage6.py                                  -> 27 of 27 checks passed.
verify_overview_data.py                           -> 38 of 38 checks passed.
```

### Repeating the training from a fresh clone

The repository was cloned again from GitHub into a new folder (commit `8d9f8c4`). The clone's
saved `evaluation.json` files and default model had the expected SHA-256 hashes. Following
the installation guide, the NSL-KDD file was downloaded and its checksum checked. Then the
data was prepared and all models were trained again in a separate folder (about 6 minutes).
The two prepared CSVs and both `heldout_predictions.csv` files came out **byte-identical** to
the ones used for this report (Stage 3 `5E079F10…1C43`, Stage 6 `739E424A…031B`). Training
changed no tracked file (`git status` was empty). In the clone, the verifiers reported 22, 27
and 38 passed checks, and `Ran 39 tests` … `OK`.

## 2. Page logic (Node)

`npm test`: `tests 39`, `pass 39`, `fail 0`.

| File | Tests | Covers |
|------|------:|--------|
| `analyze.test.js` | 14 | Alert grouping, ordering, paging and search; traffic filters; CSV parsing and escaping; download files; templates |
| `fieldLayout3d.test.js` | 11 | The 3-D layout: axes, labels, identical-record groups, 345 distinct points in the 400-record sample, zoom keeping the focus fixed, the cube fitting its box, crowded axis labels thinned so none overlap |
| `stats.test.js` | 7 | Traffic ranges (zero stands alone); distributions that add up to the file size; which analysis the statistics use, never a pending, stale or failed one; the classroom demo (4 of 7, then 3 of 7) and the 400-record sample for every model |
| `motion.test.js` | 5 | The shared animation timer: progress from 0 to 1 that never goes backwards, an early frame time, a long pause, a count of 4 showing in-between numbers, stopping |
| `importance.test.js` | 2 | Plain input names, and every model's saved importances ordered and adding up to about one |

## 3. Browser tests (Playwright, Microsoft Edge, reduced motion)

54 tests run against the production build served by `serve_dashboard.py`, one at a time.

| File | Tests | What is checked |
|------|------:|-----------------|
| `routes.spec.js` | 1 | Six views, Back/Forward, model comparison, project guide |
| `journey.spec.js` | 6 | Upload → switch model → compare → alerts → clear; **every example with every model equals the CLI's file byte for byte**; rejected files show Python's message and a good file recovers; unreachable server and **Try again**; a slow answer for an older model never replaces a newer one; every model's template is accepted by Python and the preview equals the download |
| `interaction.spec.js` | 6 | Drop a CSV, page and search its records, and export all or only matching rows equal to the CLI; the file chooser, and results that are pending or refreshed cannot be exported; the Overview explains inputs a model cannot read; historical attack counts and every metric equal the saved evaluation; touchscreen taps |
| `overview.spec.js` | 6 | 3-D keyboard selection and view keys; click vs drag; identical records 2 and 6; model change relabels in place and the flat view keeps the selection; crowded spots in the 400-record sample; forced 3-D failure falls back to the flat view |
| `alerts.spec.js` | 3 | Table, details, filters, search, order and downloads equal to the CLI; 400-record sample counts and paging; a file with no alerts |
| `pages.spec.js` | 3 | Feature importance values; About page and keyboard-friendly architecture diagram; short model names |
| `demo-script.spec.js` | 1 | Every step of [DEMO_SCRIPT.md](DEMO_SCRIPT.md) shows what the script promises |
| `a11y.spec.js` | 28 | axe-core WCAG 2.0–2.2 A/AA audit of 14 page states at 1366×768 and 390×844 |

**Full runs in this session.** Two full runs each had one test that timed out after 180
seconds. Each time a different test was affected, and neither failure came back when the
test was run again on its own:

| Run | Result | The test that failed | Run again on its own |
|-----|--------|----------------------|----------------------|
| `browser-full-m1` | 53 passed, 1 failed (25.3 min) | `journey.spec.js` "rejected files show Python's message…" | Passed. This run overlapped heavy model work started in the same session; a quiet run took 8.2 min |
| `browser-full-m2` | 53 passed, 1 failed (13.8 min) | `interaction.spec.js` "the file chooser works…": the browser's file-chooser event never arrived after **Upload a CSV** was clicked, though the page had loaded normally | Passed 3 of 3, then 20 of 20 (`--repeat-each=20`) |

We did not find the cause. The tests were not given automatic retries, because a retry could
hide a real fault. Treat these two tests as possibly unreliable on a busy computer. If one
fails, run it again on its own before deciding that the dashboard is broken.

**Accessibility.** The first audit found 2 problems (3 failing states), both fixed: the
selected row button in the Overview's record table had too little contrast, and the download
preview could scroll but could not be reached with the keyboard. After the fixes all 28
audits passed. Keyboard use was also checked by the tests above (arrow keys in the 3-D field
and the architecture diagram, one Tab stop per toolbar, Escape closing the overlap list and
returning focus). Automated rules cannot prove full accessibility; screen-reader testing with
a real user was not done.

## 4. Motion (animations allowed)

`node browser/motion-check.mjs` records **every** number the Overview count shows, starting
before the page's own scripts run. 19 checks, all PASS (`motion-m2.log`):

```text
PASS  Overview count runs up from 0 and ends at 4 (shown: 0 → 2 → 3 → 4)
PASS  the count was seen moving: it passed through numbers between 0 and 4
PASS  every number shown lay between 0 and 4 and never went down
PASS  the 3-D field turns into place when it opens / the opening turn stops
PASS  a model change pulses the mark whose label changed
PASS  after the model change the count ends at 3 without passing it (shown: 4 → 3)
PASS  a new selection plays the halo animation; changing page plays the fade-in
PASS  feature importance bars grow in
PASS  a loading bar shows while Python is analyzing, moves, and goes away with the results
PASS  the Analyze count ends at the exact value (1 of 2)
PASS  with reduced motion the count shows 4 at once (shown: 4)
PASS  with reduced motion the 3-D field does not turn; a model change shows 3 at once
PASS  with reduced motion pages and bars appear without animation
PASS  no console errors
```

(Some lines above combine two PASS lines from the log.) All other browser tests run with
reduced motion.

## 5. Visual checks

All six pages at 1920×1080, 1536×864, 1366×768, 1280×720, 768×1024 and 390×844 (folder
`opus1`, 8 page states each, plus full-page captures) reported `No console errors or
horizontal overflow.` Earlier passes (`m3`, `m4`) found and fixed an axis title clipped on
phones, ID labels overlapping marks, a misaligned model menu, a too-large cube, a crowded phone
first screen and an awkward sentence on Model Performance. This session compared the new
captures with the previous ones and confirmed the fixes in the table below.

## 6. Bugs found during final testing

| Bug | How it was found | Fix | Evidence |
|-----|------------------|-----|----------|
| While the Overview loaded, its Suspicious count could briefly show **negative numbers** such as "-2" | A diagnostic recorded every number the count displayed; one run showed values below 0 | The animation now measures time from its first drawn frame and limits how far one frame can jump. The count and the 3-D view share this code (`motion.js`) | Recorded sequence `0 → 2 → 3 → 4`; 5 new Node tests; motion check passed 19 of 19 in three runs |
| The old motion check sampled the count once and could miss a wrong value | Reading the check while investigating the bug above | It now records the full sequence and adds four reduced-motion checks | `motion-check.mjs` |
| In the 3-D view, axis labels such as "0" and "100 B" printed on top of each other, and phone duration labels overlapped | Comparing screenshots | Crowded labels are thinned so no two overlap; axis titles keep their place | Screenshots `opus1`; new Node test |
| On phones, "of 400 records" wrapped differently under the two breakdown numbers | Phone screenshot | Long counts put that text on its own line under both numbers | `overview-sample-390x844` |
| A new project file could be left out of the ZIP without anyone noticing | Reviewing `package_submission.py` | A test fails unless every repository file is packaged or listed as development-only | `test_packaging.py`; proven to fail on a temporary unlisted file |
| Several document statements did not match the code (forests "vote", a causal claim about missed attacks, HTTP status codes, the npm version) | Checking each claim against code and saved results | Wording corrected in the README, report, architecture guide, installation guide and slides | Commit `8d9f8c4` and the slide deck |
| On Windows, a second copy of the server could listen on port 8765 at the same time as the first, silently (Python's "address reuse" option behaves differently on Windows) | Testing `start_dashboard.cmd` while the dashboard was running: two listeners | `LocalServer` asks Windows for exclusive use of the port | Second launcher printed `ERROR: port 8765 is already in use…`, exit 1; regression test in `test_api.py` |
| Low contrast on the selected record button; unreachable scroll area | Accessibility audit | Dark text on mint; focusable, named region | 28 of 28 audits pass |

## 7. Not tested, or tested only partly

- **Another computer.** Everything ran on one Windows 11 computer. The fresh-clone test above
  used a new folder on the same computer and the existing Python environment, not a new
  installation of Python. The submission ZIP is checked separately (see PROJECT_PROGRESS.md).
- **Other browsers.** Only Microsoft Edge was automated. The page uses standard features, but
  Firefox and Safari were not tested.
- **Screen readers.** Roles and names are checked automatically; no session with NVDA or
  Narrator was recorded.
- **Real touch devices.** Phone sizes and touch taps were tested in Edge's emulation, not on
  a phone.
- **Very large files.** The limits (20 MB, 100,000 lines) are tested, but speed was measured
  only on the provided files.
- **The two intermittent browser timeouts** in section 3 were not explained.
