# Final test report

## 17 December 2026 · Final ML evaluation and dashboard

**No model reached both 90% recall and 90% accuracy.** The compact forest
caught 10,336 of 12,833 attacks on KDDTest+, the only clean test. Recall was
80.54% and accuracy was 84.66%. It flagged 962 of 9,711 normal rows (9.91%).
The full model was outside the clean test plan. Earlier inspection of errors
makes the 25,195-row KDDTrain+ comparison retrospective. Section 9.6 of the
[project report](PROJECT_REPORT.md) gives all 11 results, baselines, false-alarm
denominators, input overlap, confusion counts and limitations.

### Evidence and safeguards

1. Before scoring, commit `f2a4c30` added a separate `pre_evaluation.json`.
   It locks `predict_csv.py`, `model_catalog.py`, `ml_evaluate.py` and their
   split and preparation dependencies. Both sets of Python hashes treat CRLF
   and LF as equivalent. The original `freeze.json` remains byte-for-byte intact.
2. The training preflight reported “All six bundles agree with the CLI on the
   training preflight.” One locked scoring run wrote `artifacts/ml_v1/scores.npz`.
   Its SHA-256 is `a7fb7a7318e5bb229fd44b3a0e370dfa6b6201d7faa3b37c853f92994f48e765`.
   Commit `2f7333b` saved it. No one changed the selected models or thresholds.
   The compact and full thresholds remain 0.20 and 0.17 respectively.
3. We implemented `verify_ml.py` so someone can independently check the fixed
   evidence. It checks archive identity, model lists, row order, labels, the
   four historical confusion matrices and all 16 metrics for each result
   against the report. The verifier and exporter read saved scores without
   repeating the final evaluation.
4. The comparison in `c5734db` and dashboard in `29e0c48` use the two populations
   separately. Model Performance opens on the clean test. Its CSV download covers
   both populations. The original model details remain retrospective.

### Release-candidate update and Phase 10 final reviews

After the `d080504` checkpoint recorded below, follow-up hardening (`9cdfbc7`, `24176aa`,
and documentation reconciliation) updated `serve_dashboard.py` (preventing a Winsock TCP
reset on early POST replies with unread upload bytes via `lingering_close()`, guarding
`log_message()` on idle timeouts, and catching mid-upload client disconnects cleanly), added
UI accessibility fixes (`Recommended` text tag on `ml_compact`, keyboard-focusable
`RecordExplorer` table wrapper, left-clamped 3-D tooltip), and reconciled the student
documentation. All frozen ML bundles, manifests, thresholds, and `scores.npz`
(`a7fb7a7318e5bb229fd44b3a0e370dfa6b6201d7faa3b37c853f92994f48e765`) remained byte-identical.

Four independent read-only Gemini / Antigravity Phase 10 reviewers (Senior Software Engineer,
Machine Learning Engineer, Professional UI/UX Designer, and University Examiner) audited the
`e4d2d6b` release candidate and all returned **PASS WITH MINOR ISSUES**
([FINAL_REVIEW.md](FINAL_REVIEW.md)). Following the Task 4 server/UI fixes (`24176aa`),
`unittest discover -s tests` passed **72/72** (`84.284s`), `npm test` passed **47/47**,
`npm run build` passed (`5.48s`), and the Playwright Microsoft Edge suite passed **60/60**
(`4.7m`, including all 28 axe-core WCAG 2.0–2.2 A/AA checks). The final submission ZIP was
rebuilt and verified with `package_submission.py --verify`.

### Recorded results after review fixes

The following checks ran locally with Python 3.12.10, Node and Edge. Run the
commands in PowerShell from the project folder. Use the [installation guide](INSTALLATION_GUIDE.md)
to restore missing datasets or install the pinned dependencies first.

| Check | Observed result |
| --- | --- |
| `python -m unittest discover -s tests` with the project interpreter | 72 tests in 77.336 seconds, OK. The first pass had 70 before two regression tests were added. |
| Practice CSVs, prepared training CSV | 7 valid rows, missing `bytes_received` rejected with exit 1, 125,973 prepared rows |
| `verify_stage3.py`, `verify_stage6.py`, `verify_overview_data.py` | 22/22, 27/27 and 38/38. All four original models reproduced all 25,195 saved labels. |
| `predict_csv.py` | 3 Normal and 4 Suspicious out of 7. The invalid example failed on row 2 with negative `bytes_sent` and no output. |
| `verify_ml.py`, `export_ml_catalog.py --check` | Frozen scores, historical matrices and catalogue matched. The 400-row training example and both input templates also verified. |
| `npm.cmd --prefix frontend test` | 47 passed, 0 failed, 0 skipped |
| `npm.cmd --prefix frontend run build` | Production build succeeded in 13.25 seconds |
| `npm.cmd --prefix frontend run test:browser` | 60 passed in 6.5 minutes, including 28 automated accessibility checks, keyboard flows, downloads, error handling and both score tables |
| `node browser/motion-check.mjs` from `frontend` | 19 checks passed, including reduced motion |
| Visual review | Six viewport sizes from 390 × 844 to 1920 × 1080. Captures covered all six pages and two additional states. The Performance page was captured again after the mobile changes. No console errors or page overflow were reported. |
| Presentation | PowerPoint 16.0 opened and rendered all 14 slides without text overflow. Structural checks confirmed two native charts, the editable table, layout and reimport. Slide 7 has no totals row, so the arithmetic checker skipped it. The examiner compared the table with the saved results manually. |

The initial comparison CSV used trial sizes and timings for the upgraded models.
Two scratch comparisons stopped before writing because one split quoted fields
incorrectly and the next compared different row orders. We used a CSV parser and
the frozen model order to confirm exactly 15 metadata fields changed across
three rows. No metrics changed. The slides needed their embedded chart sheets
preserved through export. The final deck retains both editable charts.

```powershell
$python = '.\.venv312\Scripts\python.exe'
& $python verify_ml.py
& $python export_ml_catalog.py --check
& $python verify_stage3.py data\prepared\nsl_kdd_train.csv artifacts\stage3
& $python verify_stage6.py
& $python verify_overview_data.py
& $python -m unittest discover -s tests
npm.cmd --prefix frontend test
npm.cmd --prefix frontend run build
& $python serve_dashboard.py --no-browser
```

With the server running on 127.0.0.1 port 8765, use a second PowerShell window.

```powershell
npm.cmd --prefix frontend run test:browser
Set-Location frontend
node browser/motion-check.mjs
```

### Independent reviews

Four GPT-6.3 Astra reviewers examined the same candidate, `29e0c48`, with
the original test logs. The session allowed three reviewers alongside the lead,
so the fourth started as soon as a slot opened. Each review was read-only.

| Role | Initial verdict and evidence | Action |
| --- | --- | --- |
| Senior software engineer | Pass with a medium packaging issue. Source, API and regression checks passed, but the archive builder could accept changed copies of two upgraded bundles and the training sample. | Pin all three SHA-256 values and test rejection of replacements. |
| Machine learning engineer | Pass with low-severity reporting issues. The split, labels, thresholds and scores agreed. Trial metadata could be mistaken for measured final performance. Some test inputs also occur in training. | Report the actual frozen file sizes and omit trial timings on final rows. Document overlap and attack-type counts from the fixed predictions. |
| UI/UX designer | Pass with low-severity usability findings. Narrow screens did not signal additional columns clearly. The historical detail panel needed a dataset label. | Add a scroll hint, wrap the unavailable result and label the original model details. Cover the mobile case in Playwright. |
| University examiner | Changes required. High severity for stale slides and speaker notes, medium for missing KDDTest+ setup instructions. The report and viva scores agreed with the cache. | Correct the deck, notes, demo, presentation and installation guides. Verify both raw hashes and explain how to check scores from a Git checkout. |

All four reviewers **passed** the re-review of Git tree
`1795c333cd1c7308ac05b6dbf8ef123f02510d92`. The same test logs and isolated
source were available to each. These were independent evidence reviews.
The lead ran the tests and rendered the application and presentation.

| Reviewer | Re-review evidence and limits |
| --- | --- |
| Senior software engineer | **Pass.** The three file pins and rejection tests cover the original finding. The reviewer used manifests and recorded tests. The lead checked the actual files in a fresh archive. |
| Machine learning engineer | **Pass.** All 11 result rows, overlap counts and frozen file sizes agreed. No retraining or new scoring. The report also clarifies which trials supplied the sensitivity timing fields and gives the training-majority baseline on the clean test. |
| UI/UX designer | **Pass.** All three findings were resolved in the captures and keyboard tests. The reviewer inspected the six views, including Performance at six sizes. Physical phones and screen readers were outside this review. |
| University examiner | **Pass.** All 14 slides and exported speaker notes, both source hashes, demo fallback, report section 9.6 and viva 67–71 matched. The reviewer used local evidence and did not download either dataset. |

### Fresh ZIP extraction

The isolated checkout initially lacked the two ignored historical prediction
CSVs. Packaging stopped as intended. We restored the original copies after
checking their SHA-256 values. The local candidate contained 164 project files,
one checksum manifest and zero development-only files. We checked the package
against the isolated source before extracting it.

- With the project interpreter, `verify_ml.py` and the catalogue check passed.
  The three original verifiers passed 22, 27 and 38 checks again.
- The extraction ran 72 Python tests in 122.212 seconds. 71 passed. The one
  skipped check needs the project's Git index and passed in the repository.
- An offline npm install used the local cache. All 47 Node tests passed. The
  build took 2.47 seconds and produced the same application asset names.
- The server running from the extraction passed 14 targeted Edge tests in
  2.6 minutes. They exercised the six views, both upgraded models, keyboard
  navigation, narrow screens, invalid files, the demo and CSV downloads.

The final review notes and baseline clarifications only change the two Markdown
reports. The dashboard code, tests, deck, models and saved results are the same
as in the tested candidate.

### Files changed

- Scoring and evidence include `ml_evaluate.py`, `verify_ml.py`, `ml_export.py`,
  `export_ml_catalog.py`, `MODEL_COMPARISON.csv` and `artifacts/ml_v1/` files
  `pre_evaluation.json`, `scores.npz` and `evaluation.json`.
- The dashboard changes cover `frontend/src/data/ml.json` and `ml_models.json`,
  the six views, score labels, dataset selection, exports, model descriptions,
  mobile styles and their tests.
- Packaging and tests cover `package_submission.py`, `tests/test_ml_protocol.py`,
  `tests/test_verify_ml.py`, `tests/test_packaging.py` and the browser and Node
  checks in `frontend/`.
- The handoff and progress files, READMEs, report, viva, guides, architecture,
  slides and this test report describe the completed run. The original model
  bundles, raw data, historical predictions and `freeze.json` were preserved.

### Scope and limitations

The recorded application tests ran on this Windows machine with Edge. Automated
accessibility checks cannot establish full screen-reader support. This exercise
does not establish performance on modern traffic, other machines or other
browsers. The group must supply its real names and attest to contributions.
The logs under `.verification/final-ml-20261217/` are local working evidence.
The original submission ZIP was left in place.

---

## Historical runs from 16 December 2026

The remaining sections record the earlier four-model application. Their test
counts, environment details and packaging results describe that earlier build.

**Date:** 16 December 2026 · **Computer:** Windows 11 Pro · **Python** 3.12.14
(scikit-learn 1.9.1 with NumPy 2.5.5 and SciPy 1.18.1, pandas 3.1.1) · **Node.js** 26.12.1 with npm 12.2.1
(installed separately; Node's bundled npm is 11.20.0) · **Browser** Microsoft Edge through
Playwright 1.66.0. The Python checks were later repeated with Python 3.12.10 from python.org
([section 11](#11-a-new-python-environment-and-a-shorter-readme)).

Every result below was observed on this computer. The outputs are copied from the real runs,
not predicted. When a run failed, the failure is reported here too. Local copies of the logs
are in the ignored `.verification/` folder, which is not part of the Git repository.

## Summary

| Suite | Command | Result |
|-------|---------|--------|
| Python unit and integration tests | `.\.venv312\Scripts\python.exe -m unittest discover -s tests` | `Ran 38 tests in 126.389s` · `OK` (after the Streamlit dashboard and its 6 tests were removed; see [section 10](#10-one-dashboard-removing-streamlit)) |
| Stage 1 checks | `check_csv.py` on the two practice files | 7 rows, exit 0; missing `bytes_received`, exit 1 |
| Stage 2 check | `check_csv.py data\prepared\nsl_kdd_train.csv` | `Number of data rows: 125973`, exit 0 |
| Stage 3 verifier | `verify_stage3.py data\prepared\nsl_kdd_train.csv artifacts\stage3` | `22 of 22 checks passed.` |
| Stage 4 check | `predict_csv.py data\example_unlabeled.csv <output>` | `Records: 7`, `Normal: 3`, `Suspicious: 4` |
| Stage 6 verifier | `verify_stage6.py` | `27 of 27 checks passed.` |
| Dashboard data verifier | `verify_overview_data.py` | `38 of 38 checks passed.` |
| Page-logic tests | `npm test` (in `frontend`) | `tests 40`, `pass 40`, `fail 0` |
| Browser tests, incl. accessibility | `npm run test:browser` (in `frontend`, dashboard running) | Final build: `54 passed (10.6m)` on the current code ([section 10](#10-one-dashboard-removing-streamlit)); see [section 3](#3-browser-tests-playwright-microsoft-edge-reduced-motion) for the earlier full runs |
| Motion check | `node browser/motion-check.mjs` | 19 PASS, exit 0 (final build) |
| Screenshots, 8 page states × 6 sizes | `node browser/capture.mjs opus2` | `No console errors or horizontal overflow.` (final build) |
| Fresh clone from GitHub, training repeated | [INSTALLATION_GUIDE.md](INSTALLATION_GUIDE.md) steps 5–6 (commit `8d9f8c4`) | Four regenerated files byte-identical; 22, 27, 38 checks and 39 tests pass in the clone |
| Slide deck | rendered in PowerPoint after each round of edits | 14 slides inspected each time; 31 intended text changes, 7 new screenshots, and on slide 8 a new number colour and dashed borders for the two mistake cells; no other changes |
| Submission ZIP | `package_submission.py`, then extracted and installed in a new folder | 126 files verified, 0 unwanted; clean install; 38 tests, 87 checks and 40 page-logic tests pass ([section 8](#8-the-submission-zip)) |

## 1. Python (backend, data and models)

`Ran 38 tests in 126.389s` · `OK` (before the Streamlit dashboard was removed: `Ran 44 tests in 31.818s` · `OK`). What they cover:

| File | Tests | Covers |
|------|------:|--------|
| `tests/test_preparation.py` | 8 | Conversion of NSL-KDD rows, exclusion reasons, exact integers, refusing to overwrite inputs, restoring the old files when a write fails, bad headers and missing fields |
| `tests/test_prediction.py` | 10 | Reordered and extra columns, invalid CSVs (empty, duplicate headers, wrong field counts, null characters), encodings, negative and invalid numbers, unknown categories, bad model metadata, output protection, the classroom demo, the reordered held-out set, the Stage 3 verifier |
| `tests/test_api.py` | 12 | Health, examples and unknown routes; Host/Origin/type/size rejections; no partial results on input errors; line limit and upload deadline; model errors vs CSV errors; downloads; all four models equal the CLI; **a second server on the same port is refused**; a busy server still answers 503 after reading a 1 MB upload; two `Content-Length` headers are refused; an unexpected error gives a general 500 that hides its details; a browser that closes during the reply causes no traceback and no second reply |
| `tests/test_packaging.py` | 8 | The ZIP holds only the named files with exact hashes; unrelated output is kept; a missing or changed input never produces an archive; unsafe or duplicate paths are refused; verification rejects extra entries, links and changed bytes; **every file tracked by Git is either packaged or listed as development-only**; **the project's own reference files still match the hashes the packager expects** |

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

`npm test`: `tests 40`, `pass 40`, `fail 0`.

| File | Tests | Covers |
|------|------:|--------|
| `analyze.test.js` | 14 | Alert grouping, ordering, paging and search; traffic filters; CSV parsing and escaping; download files; templates |
| `fieldLayout3d.test.js` | 11 | The 3-D layout: axes, labels, identical-record groups, 345 distinct points in the 400-record sample, zoom keeping the focus fixed, the cube fitting its box, zero labels with units, crowded axis labels thinned with one regular step per axis so none overlap |
| `stats.test.js` | 7 | Traffic ranges (zero stands alone); distributions that add up to the file size; which analysis the statistics use, never a pending, stale or failed one; the classroom demo (4 of 7, then 3 of 7) and the 400-record sample for every model |
| `motion.test.js` | 6 | The shared animation timer: progress from 0 to 1 that never goes backwards, an animation of zero length, an early frame time, a long pause, a count of 4 showing in-between numbers, stopping |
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

**Full runs in this session.** Five full runs. One had a real failure, two had a test that
timed out after 180 seconds, and the last two passed completely:

| Run | Result | What failed | What happened next |
|-----|--------|-------------|--------------------|
| `browser-full-1` | 53 passed, 1 failed (8.2 min) | `overview.spec.js` "if the 3-D view fails to draw, the flat view is shown instead": a **real failure**. A first version of the count-up fix (section 6) stopped the page from switching to the flat view, so the 3-D view's label was still shown | That change was undone and the fix was redone inside `motion.js` only. The test passed in all four later runs |
| `browser-full-m1` | 53 passed, 1 failed (25.3 min) | `journey.spec.js` "rejected files show Python's message…" timed out | Passed when run alone. This run overlapped heavy model work started in the same session. The test, which makes eight real uploads, now has a 10-minute limit; no check was loosened |
| `browser-full-m2` | 53 passed, 1 failed (13.8 min) | `interaction.spec.js` "the file chooser works…": the browser's file-chooser event never arrived after **Upload a CSV** was clicked, though the page had loaded normally | Passed 3 of 3, then 20 of 20 (`--repeat-each=20`). The test now waits 15 seconds and, if no event came, clicks once more and writes a `retry` note on the report |
| `browser-final1` | **54 passed (5.7 min)** | – | After the fixes from the independent reviews (section 9), before the last spacing change |
| `browser-final2` | **54 passed (5.2 min)** | – | The final build. The JSON report shows 54 expected, 0 unexpected, 0 flaky and no `retry` notes |

We did not find the cause of the two timeouts. The suite has no automatic retries of a whole
test, because that could hide a real fault; the one second click is reported when it happens.
If a test fails on a busy computer, run it again on its own before deciding that the
dashboard is broken.

**Accessibility.** The first audit found 2 problems (3 failing states), both fixed: the
selected row button in the Overview's record table had too little contrast, and the download
preview could scroll but could not be reached with the keyboard. After the fixes all 28
audits passed. Keyboard use was also checked by the tests above (arrow keys in the 3-D field
and the architecture diagram, one Tab stop per toolbar, Escape closing the overlap list and
returning focus). Automated rules cannot prove full accessibility; screen-reader testing with
a real user was not done.

## 4. Motion (animations allowed)

`node browser/motion-check.mjs` records **every** number the Overview count shows, starting
before the page's own scripts run. 19 checks, all PASS on the final build
(`motion-final.log`):

```text
PASS  Overview count runs up from 0 and ends at 4 (shown: 0 → 1 → 2 → 3 → 4)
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

All six pages at 1920×1080, 1536×864, 1366×768, 1280×720, 768×1024 and 390×844 (folders
`opus1` and, for the final build, `opus2`; 8 page states each, plus full-page captures)
reported `No console errors or horizontal overflow.` The `opus2` pictures were inspected for
the review fixes: axis labels with units and no overlaps (also in the dense 400-record sample
on a phone), the phone comparison table showing a test score beside the model names, and the
relabelled confusion matrix. Earlier passes (`m3`, `m4`) found and fixed an axis title clipped on
phones, ID labels overlapping marks, a misaligned model menu, a too-large cube, a crowded phone
first screen and an awkward sentence on Model Performance. This session compared the new
captures with the previous ones and confirmed the fixes in the table below.

## 6. Bugs found during final testing

| Bug | How it was found | Fix | Evidence |
|-----|------------------|-----|----------|
| While the Overview loaded, its Suspicious count could briefly show **negative numbers** such as "-2" | A diagnostic recorded every number the count displayed; one run showed values below 0 | The animation now measures time from its first drawn frame and limits how far one frame can jump. The count and the 3-D view share this code (`motion.js`) | Recorded sequence `0 → 2 → 3 → 4`; 5 new Node tests; motion check passed 19 of 19 in three runs |
| The old motion check sampled the count once and could miss a wrong value | Reading the check while investigating the bug above | It now records the full sequence and adds four reduced-motion checks | `motion-check.mjs` |
| My first fix for the negative count also stopped the 3-D view from falling back to the flat view | Full browser run `browser-full-1` (a real assertion failure) | That change was undone; the fix now lives only in `motion.js` | The fallback test passed in the four later full runs |
| In the 3-D view, axis labels such as "0" and "100 B" printed on top of each other, and phone duration labels overlapped | Comparing screenshots | Crowded labels are thinned so no two overlap; after review, each axis keeps an evenly spaced set and "0" shows its unit | Screenshots `opus1`, `opus2`; Node tests |
| On phones, "of 400 records" wrapped differently under the two breakdown numbers | Phone screenshot | Long counts put that text on its own line under both numbers | `overview-sample-390x844` |
| A new project file could be left out of the ZIP without anyone noticing | Reviewing `package_submission.py` | A test fails unless every repository file is packaged or listed as development-only | `test_packaging.py`; proven to fail on a temporary unlisted file |
| Several document statements did not match the code (forests "vote", a causal claim about missed attacks, HTTP status codes, the npm version) | Checking each claim against code and saved results | Wording corrected in the README, report, architecture guide, installation guide and slides | Commit `8d9f8c4` and the slide deck |
| On Windows, a second copy of the server could listen on port 8765 at the same time as the first, silently (Python's "address reuse" option behaves differently on Windows) | Testing `start_dashboard.cmd` while the dashboard was running: two listeners | `LocalServer` asks Windows for exclusive use of the port | Second launcher printed `ERROR: port 8765 is already in use…`, exit 1; regression test in `test_api.py` |
| Low contrast on the selected record button; unreachable scroll area | Accessibility audit | Dark text on mint; focusable, named region | 28 of 28 audits pass |
| The ZIP could not be built after the reviewed 20 MB Streamlit limit was added: the packager keeps a fingerprint (SHA-256) of `.streamlit/config.toml`, and it had not been updated. No test noticed, because the packaging tests use a small temporary project | Building the ZIP from a clean clone: `ERROR: Changed reference file: .streamlit/config.toml` | Fingerprint updated; a new test checks every reference file in the real project folder | The new test fails with the old fingerprint and passes with the new one; the ZIP then built and verified |

## 7. Not tested, or tested only partly

- **Another computer.** Everything ran on one Windows 11 computer. The fresh-clone test above
  used a new folder on the same computer and the existing Python environment, not a new
  installation of Python. The submission ZIP was checked in its own folder (section 8).
- **Other browsers.** Only Microsoft Edge was automated. The page uses standard features, but
  Firefox and Safari were not tested.
- **Screen readers.** Roles and names are checked automatically; no session with NVDA or
  Narrator was recorded.
- **Real touch devices.** Phone sizes and touch taps were tested in Edge's emulation, not on
  a phone.
- **Very large files.** The limits (20 MB, 100,000 lines) are tested, but speed was measured
  only on the provided files.
- **The two intermittent browser timeouts** in section 3 were not explained.
- **Known limitations left after review.** A newer upload or model choice ignores the older
  answer but does not cancel its request, so on a very large file the server may still
  analyse superseded requests (at most two at a time). On phones, the wide tables other than
  Model Performance scroll sideways without a visible hint and do not keep their first
  column fixed.
- **Small visual points left after review.** Some empty space beside the Alerts details
  panel and under the Overview's selected record; on a phone the selected record's tag can
  cover one 3-D axis label; a crowded axis can show only two labels (its grid lines still
  mark every step); in Model Performance the hovered row's fixed model cell is a slightly
  different shade from the rest of the row.

## 8. The submission ZIP

Command: `.\.venv312\Scripts\python.exe package_submission.py` (and `--verify`). The ZIP was
built from a **clean clone of commit `2e7237a`** (after the Streamlit dashboard was removed),
plus the five large data files that Git does not track (the raw and prepared NSL-KDD files and
both `heldout_predictions.csv`), whose SHA-256 fingerprints the packager checks. Then it was
extracted into a new, empty folder and installed by following
[INSTALLATION_GUIDE.md](INSTALLATION_GUIDE.md) steps 2, 4 and 6:

| Check | Observed |
|-------|----------|
| Build and verify | `Verified 126 project files and NIDS/SHA256SUMS.txt`; 7,211,994 bytes |
| Contents | Top level `NIDS` only; 127 files, 33.2 MB; **0 unwanted files** (no environments, `node_modules`, Git data, logs, development notes or old automation); every source and text file has Windows line endings |
| Python setup | New environment from Python 3.12.14; `pip install` exit 0; `No broken requirements found.`; installed exactly scikit-learn 1.9.1, NumPy 2.5.5, SciPy 1.18.1, joblib 1.6.0, threadpoolctl 3.8.0 and pandas 3.1.1 (Streamlit and Altair are no longer installed) |
| Web page | `npm ci` added 27 packages; build succeeded; all 9 JavaScript and CSS files are byte-identical to the build tested in sections 3 and 10 (`index.html` differs only by line-ending bytes) |
| Command line | 7 practice rows; decision tree 3 Normal / 4 Suspicious (c02, c04, c06, c07); 3-feature forest 4 / 3 (c04 becomes Normal); the invalid demo stops with the `-20` message, exit 1, and writes no file |
| Tests | `Ran 38 tests in 39.697s` … `OK (skipped=1)` (the Git coverage test skips, because the ZIP has no Git data); 125,973 rows; 22, 27 and 38 checks passed; Node `tests 40`, `pass 40` |

**Not run from the extracted folder:** the launcher (`start_dashboard.cmd`) and the browser
suite. Both need a running dashboard server, and Claude Code (the development tool) had stopped
the server because the computer was low on memory. The browser suite passed on the same page
build and the same code in the project folder (section 10).

An earlier check of the ZIP at commit `08d43cb`, before the Streamlit removal, also passed
(130 files; 44 tests). The ZIP handed in was rebuilt the same way after this section was
written, so it also contains these results.

## 9. Independent reviews

Four separate AI reviewers (Claude Opus 5.5 agents, not people) reviewed the project at commit
`ff10059`. Each gave findings with file and line references; the fixes were then made and the
same four reviewers checked them again on the final working tree.

| Reviewer | First verdict | Main findings | After the fixes |
|----------|---------------|---------------|-----------------|
| Senior software engineer | PASS WITH MINOR ISSUES | A busy server replied without reading the upload; a closed tab printed two tracebacks; superseded requests not cancelled; two browser tests sensitive to timing; `npm install` vs `npm ci`; no Streamlit upload limit; untested server paths; three document statements that didn't match the code | **PASS WITH MINOR ISSUES.** Ten of twelve fixed. Superseded requests are deferred (section 7). The ff10059 commit message keeps an invisible byte-order mark, because removing it would need a force-push |
| Machine learning engineer | PASS WITH MINOR ISSUES | The held-out results rest on few distinct inputs (570 attack triples; 7 triples hold 769 of the 862 misses); the dashboard and README claimed causes for missed attacks that were never tested; the validation summary hid uneven folds; the baseline was framed as a meaningful bar | **PASS WITH MINOR ISSUES.** Every causal claim is now stated as an observed fact plus "we did not test why"; every new number was recounted by the reviewer. Its last wording points (ping traffic, nmap, "real-world", the nine-input forest's 90 columns) were then corrected |
| UI/UX designer | PASS WITH MINOR ISSUES | 3-D axis labels running together; far diamonds looking "less suspicious"; no test scores visible on a phone; confusion-matrix colours and wording; the title jumping between views; stale slide screenshots | **PASS WITH MINOR ISSUES.** All checked in the `opus2` screenshots. The phone-table scroll hint and some spacing nits remain (section 7). The slide 8 colours were then matched to the dashboard |
| University examiner | PASS WITH MINOR ISSUES | No statement of AI use or contributions; the seven-minute timing; contradictory causes; two runs left out of this report; evidence outside the ZIP; README length; baseline footnote; citations; unpinned NumPy and SciPy | **PASS WITH MINOR ISSUES.** All eleven closed or accepted. The group must still add its names, the contribution table and its own AI-use statement. Its last points (test counts on slide 12 and in the report, disclosing the second click, a one-seed claim) were then corrected |

The reviewers did not run the test suites or a browser: their tools blocked Python for some of
them, and all were asked not to while the final runs were in progress. They checked the code,
documents, screenshots and the logs of the runs reported here, and recounted numbers from the
saved data where they could.

## 10. One dashboard: removing Streamlit

On 16 December 2026 the older Streamlit dashboard (`app.py`, `app_stage5_baseline.py`, its
settings and its 6 tests) was removed, so the project has one dashboard to run, test and
explain: the React one. Both always used the same `predict_csv.py` and saved models, so no
prediction or score changed. `verify_overview_data.py` check 2 now compares the model names
with `model_catalog.py` (the list the server uses) instead of `app.py`, so it still has 38
checks. The four reviewers in section 9 saw the project before this change.

Results after the change, on the current code:

| Suite | Result |
|-------|--------|
| Python tests | `Ran 38 tests in 126.389s` · `OK` (44 minus the 6 Streamlit tests) |
| Verifiers | `22 of 22`, `27 of 27`, `38 of 38 checks passed.`, including `[PASS] model names and ids match MODELS in model_catalog.py (the list the server uses)` |
| Page-logic tests | `tests 40`, `pass 40`, `fail 0` |
| Web page build | Rebuilt; **0 of the built files changed** (only code comments were edited), so the page is byte-identical to the one in sections 3–5 |
| Browser tests | Server restarted on the current code: `54 passed (10.6m)`; the JSON report shows 0 unexpected, 0 flaky, 0 skipped and no second click |
| Slides | Slides 10 and 12 and their notes changed (no Streamlit app; 38 Python tests); rendered and checked |

The Python and browser runs took longer than before (126 s instead of about 32 s; 10.6 instead
of 5.2 minutes) because a separate model-training program, not part of the submission, was
using the processor at the same time. It had stopped before the ZIP in section 8 was checked.

## 11. A new Python environment and a shorter README

On 16 December 2026 the project's Python environment, `.venv312`, was rebuilt. The earlier
one was made from a copy of Python 3.12.14 inside another program's folder (the Codex
runtime), so it could stop working if that program changed. The new one uses Python 3.12.10
from python.org (installed with `winget install Python.Python.3.12`), exactly as the
[installation guide](INSTALLATION_GUIDE.md) describes: `py -3.12 -m venv .venv312`, then
`pip install -r requirements.txt`. The old environment was kept as a backup until these
checks passed, then deleted.

The same day the README was shortened to a front page (results, quick start, the dataset,
how to check everything, the files). Its stage-by-stage notes moved unchanged to
[DEVELOPMENT_HISTORY.md](DEVELOPMENT_HISTORY.md), and the ZIP now includes that file. Usage
hints and messages in the code that pointed to `.venv` or to old README section names were
updated, and the packager lists the new file; nothing else in the code changed.

Results with the new environment:

| Check | Result |
|-------|--------|
| Packages | `pip check`: `No broken requirements found.`; scikit-learn 1.9.1, NumPy 2.5.5, SciPy 1.18.1, pandas 3.1.1, joblib 1.6.0, threadpoolctl 3.8.0 |
| Stage 1 | 7 rows, exit 0; missing `bytes_received`, exit 1 |
| Stage 4 and the invalid demo | `Normal: 3`, `Suspicious: 4`; the invalid file stops at `data row 2, column 'bytes_sent' has '-20'`, exit 1, and writes no file |
| Verifiers | `22 of 22`, `27 of 27`, `38 of 38 checks passed.` |
| Training repeated (Stage 3, seed 42) | Same confusion matrix `[[23526, 137], [862, 670]]`; `heldout_predictions.csv` byte-identical to the saved one (SHA-256 `5E079F10…1C43`) |
| Python tests | `Ran 38 tests in 37.253s` · `OK` (after the README change) |
| Page-logic tests | `tests 40`, `pass 40`, `fail 0` |
| Links | All 87 relative links in the Markdown files lead to an existing file and heading |
| Trial ZIP | `Verified 127 project files` (126 plus the development history) |

Not repeated: the browser tests, because the dashboard server was not running; the page,
models and API code did not change.
