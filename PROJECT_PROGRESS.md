# Project progress

## 17 December 2026 · Frozen evaluation completed locally

Use the local branch `codex/grouped-recall-20261216`. The earlier entries below
are historical. There was one final scoring pass after the supplementary lock
in `f2a4c30`. Its saved archive is in `2f7333b`, the six-model report in
`c5734db` and the first dashboard integration in `29e0c48`. Do not retrain,
reselect, change the thresholds or repeat the evaluation.

No model reached 90% for both recall and accuracy. On KDDTest+, the only clean
test, the compact forest caught 10,336 of 12,833 attacks (80.54% recall) at
84.66% accuracy. It raised 962 false alarms out of 9,711 normal records (9.91%).
The full forest was included only in the 25,195-row retrospective comparison.
See [all results](ML_PROGRESS.md#final-results) and the
[final test report](documentation/FINAL_TEST_REPORT.md) for checks, review
decisions and remaining limitations.

Run `.\.venv312\Scripts\python.exe verify_ml.py` to check the stored evidence.
Model Performance shows KDDTest+ first. Use the dataset selector to compare
all six models retrospectively. The group must confirm names and actual
contributions before submitting its work.

## Claude Opus 5.5 release session • from 16 December 2026

The user transferred development from GPT-6.3 Astra to Claude Opus 5.5, overrode the
Astra-only rule and the pauses between stages for this session, and asked for four
independent **Opus** reviewers at Phase 10. Codex and `run-build.ps1` are not used.
Incoming state: clean tree, local `main` = `origin/main` = `72612ad`. Python commands use
`.\.venv312\Scripts\python.exe`. Logs for this session are in `.verification/opus/`.

### Milestone 1 — the count-up check (the handoff's first task)

- [x] **Root cause found; it was a real component bug, not only a racy test.** A recorder
  installed before page scripts (MutationObserver plus per-frame sampling) showed the
  Overview's Suspicious count **painting negative numbers** ("-0", "-1", "-2") for about
  100–150 ms on load, in 10 of 10 loads (`motion-diag-1.log`). `CountUp` took its start
  time from `performance.now()` inside the effect, but a frame's timestamp is the *start*
  of the frame. After the 160–250 ms task that mounts the page, that timestamp is earlier
  than the effect's start, so progress was negative and the ease-out formula went below 0.
  The 3-D view's `animateTo` had the same pattern.
- [x] **Fix:** one shared `animate()` in `frontend/src/motion.js` counts time from the first
  frame, ignores backward timestamps, and limits one frame's step to 100 ms (a busy moment
  slows the movement instead of skipping it). `CountUp` and the cube both use it. After the
  fix, 10 of 10 loads went 0 → 1 or 2 → 3 → 4 with no negative value (`motion-diag-2-fixed.log`).
- [x] **Why the old check flickered:** it read the count once after loading. The visible
  count reaches 4 at half the animation (ease-out plus rounding), so one reading landed
  anywhere from 2 to 4 even when the animation was correct (run 6 of the fixed build read
  "4"). The check now records every number shown from before page scripts run and asserts:
  starts at 0, passes through a number between 0 and 4, never negative, never decreasing,
  ends and stays at 4; the model switch shows only 4 → 3. A new **reduced-motion** pass
  asserts the count shows 4 at once, the cube does not turn, a model switch shows 3 at once
  and pages/bars appear without animation. 19 checks; passed 3 runs in a row unchanged.
- [x] New Node tests `frontend/tests/motion.test.js` (5): exact 0 to 1, no negative progress
  from an early frame stamp, a 0.8 s stall slows rather than skips, a four-count shows
  in-between numbers even with slow frames, stop cancels.
- [x] A first attempt also switched the cube to `prefersCalm()`. That swallowed the browser
  error the forced-failure test relies on, so the flat fallback stopped appearing (1 failure
  in the first full browser run). Reverted that part with a comment explaining why.

### Milestone 2 — documents, packaging guard and phone layout (in progress)

- [x] Checked documents against code and saved models: default tree depth 6, 51 leaves,
  first split `bytes_sent <= 28.5` (nine-input tree: 34 leaves); forests use bootstrap
  samples, `max_features='sqrt'` and **average probabilities** (not hard votes); 22 attack
  types, 18 in the test set (neptune, smurf, teardrop, land absent); only the nine-input
  forest caught nmap (39/245); rejected CSV content returns **HTTP 200 with `ok: false`**,
  HTTP 400 only for request problems; `check_csv.py` requires four columns including
  `label`. Logs: `facts.log`, `facts2.log`.
- [x] npm: Node 26.12.1 bundles npm **11.20.0**; a separately installed npm **12.2.1** in
  `%AppData%\npm` takes precedence in PowerShell and Git Bash. Both earlier readings were right.
- [x] Corrected `PROJECT_REPORT.md` (forest averaging, depth/leaves, leakage wording, ICMP
  false-alarm counts, no unsupported causes for missed attacks, sensitivity evidence, npm),
  `SYSTEM_ARCHITECTURE.md` (four-column checker vs prediction schema, real status codes),
  `INSTALLATION_GUIDE.md` (npm), root `README.md` (new "Start here", current status, files
  table, forest wording, retired runner section, excluded development notes) and
  `frontend/README.md` (motion files and check).
- [x] Packaging: added `motion.test.js` to the allowlist and a `DEVELOPMENT_ONLY` list, plus
  a test that every committed or new non-ignored file is either packaged or deliberately
  development-only (skipped outside the Git repository). Proven to fail on an unlisted
  probe file, which was then deleted.
- [x] Phone layout: on screens up to 600 px with 100+ records, "of 400 records" now sits
  under the number in both breakdown columns (it used to leave "records" alone on a line).
  Crowded 3-D tick labels are thinned in axis order so they never overlap each other or an
  axis title (`spreadLabels`, with a Node test); grid lines still mark every decade.
- [x] Suites on the build with all of the above (bundle `index-D6l6PbAG.js`): Node **39/39**;
  motion **19/19** (`motion-m2.log`); Playwright **53 passed, 1 failed (13.8 min)**
  (`browser-full-m2.log`). The failure was `interaction.spec.js:111` (file chooser): the
  `filechooser` event never arrived within 180 s after clicking **Upload a CSV**. The page
  had rendered normally (failure screenshot). The same test then passed **3 of 3** when run
  alone (6–7 s each). An earlier full run on the previous build had a different timeout
  (`journey.spec.js:136`, 10 CLI subprocesses, 3.0 min) while this session ran model scripts
  at the same time; that run took 25.3 min against 8.2 min for a quiet run. Both are
  recorded as load-sensitive, not fixed. The full suite is repeated on the final candidate.
  Other software running on the computer (VS Code, a browser, OneDrive syncing the
  `.verification` output, and two Codex CLI sessions that this session did not start or use)
  was left alone.
- [x] Python on the incoming build of this session: `Ran 38 tests … OK`, Stage 3 22/22,
  Stage 6 27/27, Overview 38/38, Stage 1 7 rows exit 0 and missing `bytes_received` exit 1,
  Stage 4 tree 3 Normal / 4 Suspicious, forest 4 / 3 (`python-suite.log`). Packaging alone
  after the new test: 7 tests OK.
- [x] Screenshots `.verification/screens/opus1/` (8 states × 6 sizes): `No console errors or
  horizontal overflow.` Inspected: 390 × 844 sample (columns aligned; duration labels
  readable where "100,000 s" … "1 s" used to overlap), 1366 × 768 sample (both byte axes
  fully labelled, duration every other decade), 1280 × 720 demo ("0" and "100 B" used to
  print on top of each other; now separate).
- [x] Committed and pushed as `8d9f8c4` (remote `main` confirmed at the same commit). The
  commit used the repository's existing author identity (`devAriz`, GitHub no-reply
  address) passed on the command line; no Git setting was changed.
- [x] Fresh clone of `8d9f8c4` into a new temporary folder, following INSTALLATION_GUIDE
  steps 5–6 with the existing `.venv312` Python (`clone-check.log`): saved evaluation and
  model hashes match; KDDTrain+ checksum OK; training took about 6 minutes; both prepared
  CSVs and both `heldout_predictions.csv` files **byte-identical** to the working project's
  (`5E079F10…1C43`, `739E424A…031B`); `git status` empty after training; in the clone
  22/22, 27/27, 38/38 and `Ran 39 tests` … `OK`.
- [x] File-chooser test alone: `20 passed (2.1m)` with `--repeat-each=20`
  (`filechooser-repeat.log`). Not reproduced; no retries added.
- [x] Python and Node on this build (`python-node-final1.log`): `Ran 39 tests in 36.149s`
  `OK`; Stage 1 7 rows exit 0 / missing `bytes_received` exit 1; 125973 rows; 22/22; Stage 4
  3 Normal / 4 Suspicious; invalid demo exit 1 with the `-20` message; 27/27; 38/38;
  Node `tests 39`, `pass 39`, `fail 0`.
- [x] Slide deck: 15 run-level text edits (slides 3, 5, 6, 9, 10, 12, 14 and notes 5, 6, 9,
  12) applied to a scratch copy, text compared before and after (exactly those 15 lines
  differ), all 14 slides rendered in PowerPoint and inspected, then copied into
  `documentation/`. Slide 1 still asks the group to add their own names.
- [x] FINAL_TEST_REPORT rewritten with this session's numbers, both intermittent browser
  timeouts and the new bugs; PROJECT_REPORT §9.5 updated. Its sentence "All of them passed
  on the final build" must be re-confirmed by the last full run.
- [x] Pushed `ff10059` (deck, test report, report §9.5). Its commit subject begins with an
  invisible byte-order mark written by PowerShell's `Out-File -Encoding utf8`; cosmetic,
  left as is because fixing it would need a force-push. Later messages are written with
  the editor instead.
- [x] Candidate ZIP of `ff10059` in a scratch folder (`zip-check.log`): `Verified 130 project
  files and NIDS/SHA256SUMS.txt`, ZIP SHA-256 `067045af…b0`; extracted top level `NIDS`
  only; 131 files, 32.6 MB; **0 unwanted files** (no environments, `node_modules`,
  `.verification`, Git data, logs, development notes or old runner). Fresh venv from the
  same Python 3.12.14 (this computer's `py` launcher has no 3.12 registered, so `py -3.12`
  itself was not exercised); `pip install` exit 0; `No broken requirements found.`;
  `npm ci` added 27 packages; build produced the **same `index.html` hash** as the project
  (`4B043EA2…CD74`). From the extracted folder: 7 practice rows; tree 3 Normal / 4
  Suspicious (c02, c04, c06, c07); forest 4 / 3 (c04 becomes Normal); invalid demo exit 1
  with no output file (rechecked directly; the log's `-1` came from the script cutting the
  pipe); `Ran 39 tests` … `OK (skipped=1)` (the repository-coverage test skips outside a
  Git folder, by design); 125973 rows; 22/22, 27/27, 38/38; Node 39/39.
- [ ] Launcher, Streamlit and browser suite from an extracted ZIP: run on the final ZIP.
- [x] Phase 10: four Opus reviewers (Senior Software Engineer, Machine Learning Engineer,
  UI/UX Designer, University Examiner) reviewed `ff10059`. All four were cut off once by
  the account's usage limit and resumed after it reset. Verdicts: all four **PASS WITH
  MINOR ISSUES**. Findings and what was done with each are in Milestone 3.

### Milestone 3 — Phase 10 fixes (in progress)

Backend (a feature-builder agent, then checked here):
- [x] SE-1 a busy server reads and discards the upload before its 503, so the browser gets
  the message; SE-2 a tab closed mid-reply gives one quiet line, no traceback and no second
  reply; SE-6 the launcher builds with `npm ci`; SE-7 Streamlit upload limit 20 MB
  (`.streamlit/config.toml`) and only 2 cached analyses; SE-8 four new API tests (busy 503,
  duplicate Content-Length 400, generic 500 without details, quiet disconnect); SE-11 the
  coverage test lists tracked files only (`git ls-files -z --cached`); ML-2 the Streamlit
  attack descriptions lost their untested causes and gained a caption saying so.
- [x] `Ran 43 tests in 35.517s` `OK` (the coverage test ran, inside Git); 38/38, 27/27, 22/22.

Page (done in this session):
- [x] UX-1 zero labels carry units ("0 B", "0 s"); each axis is thinned with one regular
  step, and labels of different axes keep 8 px apart. UX-2 far marks stay at least 85%
  bright in small files; the caption says size and brightness show depth only. UX-3 the
  comparison table keeps model names fixed on phones, puts the test metrics first and
  scrolls the chosen metric into view; Validation F1 moved to the end. UX-5/UX-6 confusion
  matrix: "Really Normal / Really an attack" × "Predicted Normal / Predicted Suspicious";
  blue and amber now mean the prediction only, mistakes are dashed. UX-8 every view's title
  sits at the same height. UX-9 Alerts empty-state wording, "Alerts with these inputs",
  ArrowRight for the in-app link, "This model caught".
- [x] SE-12 `animate(0)` draws the end state once (new Node test); SE-10 BOM removed from
  `fieldLayout3d.test.js`; SE-4 the eight-upload journey test gets 10 minutes; SE-5 the
  file-chooser test waits 15 s and clicks once more if no event came, writing a `retry`
  note on the report. Node `tests 40`, `pass 40`, `fail 0`.
- [ ] Deferred, documented: SE-3 (superseded requests are not cancelled), UX-4 (scroll hint
  and fixed first column on phone tables), UX-10 (empty space and wrapping nits).

Documents and slides:
- [x] SE-9 architecture guide: which answers are not JSON, 411 for a missing size; README
  `npm ci` and the Streamlit 20 MB limit; EX-11 NumPy, SciPy, joblib and threadpoolctl
  pinned in `requirements.txt`; presentation guide slide 9 hedge.
- [x] Deck: slide 6 baseline "A low bar: it reads no inputs."; slide 14 bullets reworded
  ("…on our held-out test"); notes 9 and 14 add the split facts and the uneven folds.
  Rendered and inspected (`.verification/opus/deck-render3`).
- [x] Deck, second round: slides 1 and 11 use `opus2` 1366×768 screenshots; slide 7 says
  "features" throughout; slide 8's 862 is white with dashed borders on both mistake cells
  (amber means only "predicted Suspicious", as on the dashboard); slide 12 and its notes say
  43 Python and 40 page-logic tests. Rendered and inspected (`deck-render4`, `deck-render5`).
  Final deck SHA-256 `31ED4FF2…9557`.

Final runs on the final build (UX-8 spacing included):
- [x] `browser-final2`: `54 passed (5.2m)`; JSON report expected 54, unexpected 0, flaky 0,
  no `retry` notes. (`browser-final1`, before the spacing change: `54 passed (5.7m)`.)
- [x] Motion check 19 PASS (`motion-final.log`, count shown 0 → 1 → 2 → 3 → 4).
- [x] Screenshots `opus2`: `No console errors or horizontal overflow.` Inspected: axis labels
  (a "missing" phone label was under the selection tag, not dropped), phone comparison,
  confusion matrix.
- [x] After the last text changes (`python-node-final2.log`): `Ran 43 tests in 26.567s` `OK`;
  38/38, 27/27, 22/22; Node 40/40. `tests.test_streamlit` 6 OK after the app.py captions.

Re-review (the same four agents, resumed after a usage-limit stop):
- [x] All four **PASS WITH MINOR ISSUES**. Their last points were fixed: app.py and README
  ping text now gives the observed split (686 of 687 normal pings held out; training had 1
  normal ping in 6,977), README nmap/portsweep, "real-world" and "seem to help" wording,
  VIVA Q36 (90 encoded columns, so 9 per question; checked on the saved model), report §7.1
  one-seed wording and §9.5 counts, architecture note on closed tabs, the journey comment
  (11 uploads, 10 CLI runs), a final newline, FINAL_TEST_REPORT §9 with all verdicts.
- [x] The dashboard server was stopped by Claude Code while the session was idle, because
  the computer was low on memory (2.3 GB free of 16 GB afterwards). It was not restarted.

- [x] Committed and pushed `268c172` (`ff10059..268c172`).
- [x] **ZIP build from a clean clone of `268c172` failed:** `ERROR: Changed reference file:
  .streamlit/config.toml`. The SE-7 change had not updated the packager's fingerprint of that
  file, and the packaging tests use a temporary project, so nothing noticed. My check script
  did not stop there and ran its setup and test steps in the project folder instead of an
  extracted copy (same venv, same pinned packages, `npm ci` from the same lock, rebuild of
  unchanged source; `git status` clean afterwards). Those results are not counted as a ZIP
  check. The script now stops at the first failed step.
- [x] Fix: new fingerprint `15afdbbf…7d83`; new test `ReferenceFileTests` checks every
  reference file present in the real folder. With the old fingerprint it fails (`1`
  failure); with the new one `Ran 8 tests` `OK`; full suite `Ran 44 tests in 31.818s` `OK`
  (`python-final3.log`); the packager then printed `Verified 130 project files`. Slide 12
  now says 44 Python tests; final deck SHA-256 `7C110CEB…4785` (`deck-render6`).

- [x] Committed and pushed `08d43cb` (`268c172..08d43cb`).
- [x] ZIP from a clean clone of `08d43cb` + the five untracked data files (`zip-check3.log`):
  `Verified 130 project files`, SHA-256 `ccea6a41…107b`, 7,228,734 bytes; extracted: `NIDS`
  only, 131 files, 33.2 MB, 0 unwanted, 0 text files with bare LF; new venv, `pip install`
  exit 0, `No broken requirements found.`, exact pins installed; `npm ci` 27 packages; JS and
  CSS byte-identical to the tested build (`index.html` differs by one CR byte); CLI 3/4 and
  4/3 (c04), invalid demo exit 1 and no file; `Ran 44 tests` `OK (skipped=1)`; 125973 rows;
  22/22, 27/27, 38/38; Node 40/40. Recorded in FINAL_TEST_REPORT §8.

- [x] Pushed `e91308f` (report §8). Final ZIP built the same way from a clean clone of
  `e91308f` into `submission\AI_Network_Intrusion_Detection_System.zip` (`zip-final.log`):
  `Verified 130 project files`, SHA-256 `8844758b…4428`, 7,229,660 bytes. Its manifest
  differs from the checked candidate in exactly one file, `documentation/FINAL_TEST_REPORT.md`.

Superseded by Milestone 4 below (the Streamlit part no longer applies).

### Milestone 4 — one dashboard (16 December 2026, about 11:30 to 13:00)

The user asked for the project to be simpler: one dashboard instead of two. React stays (all
six views, the 3-D field, browser tests, the slides' screenshots); Streamlit goes.

- [x] **A Codex session was editing the folder at the same time** (from 11:40: a Git bundle
  `.checkpoints/before-ml-67f8dde.bundle`, `data/raw/KDDTest+.txt`, then 30 changed or new
  files for two new 16- and 40-feature models, nothing committed; `predict_csv.py` briefly
  imported a module that didn't exist yet). The user chose to drop that upgrade and paused
  Codex. Its work is saved unchanged on the local branch **`codex-ml-upgrade-wip`**
  (`73f2f6e`, not pushed); `main` went back to `67f8dde`, clean.
- [x] Codex's training script (`ml_train.py`, 27 planned candidates) kept running after the
  pause. Claude Code's permission check refused stopping it, so it was left alone. It writes
  only to `artifacts/ml_v1/candidates/`, which Git ignores on `main`; those files, the
  bundle and `KDDTest+.txt` stay on disk, untouched.
- [x] Removed `app.py`, `app_stage5_baseline.py`, `tests/test_streamlit.py`,
  `.streamlit/config.toml` (an empty `.streamlit` folder remains: Windows refused to delete
  it; Git and the ZIP ignore it). Streamlit and Altair left `requirements.txt`; pandas stays
  (`predict_csv.py`, `train_compare.py`). The packager's list and fingerprints, and
  `verify_overview_data.py` check 2 (now against `model_catalog.py`, the server's list) were
  updated; comments in six code files no longer point at `app.py`.
- [x] Documents: README (Stage 5 section is now a short history with `git show 67f8dde:...`),
  installation guide, report, viva guide (new follow-up under Q48), architecture,
  presentation guide, group roles, CLAUDE.md and AGENTS.md ("do not restore it"). Historical
  test records were left as they were.
- [x] Observed (`python-node-onedash.log`): `Ran 38 tests in 126.389s` `OK` (44 minus the 6
  Streamlit tests; slow because the training script shared the CPU); 22/22, 27/27, 38/38
  including `[PASS] model names and ids match MODELS in model_catalog.py`; Node 40/40. The
  rebuilt page is byte-identical to the tested build (0 of the built files changed).
- [x] Slides: slide 10 and its notes no longer list a Streamlit app; slide 12 and its notes
  say 38 Python tests. Rendered (`deck-render7`); deck SHA-256 `82EF4C67…BFE0`.
- [x] Browser suite on the current code (server restarted first): `54 passed (10.6m)`; JSON:
  54 expected, 0 unexpected, 0 flaky, 0 skipped, 0 annotations (`browser-onedash.log/.json`).
  Slow because the training script still shared the CPU; it had finished by 14:51.
- [x] While the session waited at the usage limit, Claude Code stopped the dashboard server
  for low memory (about 2 GB free afterwards). Not restarted: waiting for the user.
- [x] Test report §10 added; summary, §1 and the project report §9.5 updated.

- [x] Committed `2e7237a`. ZIP from a clean clone of it + the five untracked data files
  (`zip-check-onedash.log`): `Verified 126 project files`, 7,211,994 bytes; extracted: `NIDS`
  only, 127 files, 0 unwanted, 0 bare-LF text files; new venv with exactly the six pins
  (no Streamlit, no Altair), `No broken requirements found.`; `npm ci` 27 packages; all 9
  built JS/CSS files byte-identical to the tested build; CLI 3/4 and 4/3, invalid demo exit 1
  and no file; `Ran 38 tests in 39.697s` `OK (skipped=1)`; 22/22, 27/27, 38/38; Node 40/40.
  Recorded in test report §8.

- [x] Pushed `67f8dde..93d0a4f`. Final ZIP from a clean clone of `93d0a4f` into `submission\`
  (`zip-final-onedash.log`): `Verified 126 project files`, SHA-256 `3f523b54…6f6c`,
  7,212,014 bytes; its manifest differs from the checked one only in
  `documentation/FINAL_TEST_REPORT.md`.

### Milestone 5 — own Python and a short README (16 December 2026, evening)

The user asked for a status report, then for two of its recommendations: a Python
environment that doesn't depend on Codex, and a short README. The user also said they will
ask Codex to improve the model ("90% accuracy at least").

- [x] Installed Python 3.12.10 from python.org (`winget install Python.Python.3.12 --scope
  user`). The old `.venv312` (built on Python 3.12.14 inside Codex's runtime folder) was
  renamed `.venv312-codex-backup`, not deleted; a new `.venv312` was made with
  `py -3.12 -m venv` and `pip install -r requirements.txt` (`No broken requirements found.`).
- [x] Observed with it (`.verification\opus\newpy.log`): Stage 1 both demos; demo 3/4;
  invalid demo exit 1, no file; 22/22, 27/27, 38/38; Stage 3 retrained into
  `.verification\newpy\stage3`: `heldout_predictions.csv` byte-identical (`5E079F10…1C43`);
  `Ran 38 tests in 35.808s` `OK`.
- [x] README cut from 1,276 to about 190 lines: results table (with accuracy next to
  attacks caught), quick start, dataset, how the models were trained and tested, checks,
  files. The stage notes moved verbatim to `documentation/DEVELOPMENT_HISTORY.md` (Stage 1
  headings nested one level deeper, links adjusted); the packager lists it.
- [x] Pointers updated: installation guide, architecture guide, documentation index, project
  report (Python 3.12), code usage hints (`.venv` → `.venv312`) and two messages that named
  old README sections, CLAUDE.md (old `.venv` commands, 35 → 38), AGENTS.md (same, plus a
  note for Codex: accuracy is already 96.0%; the weak point is recall, 43.7%).
- [x] After the changes: `Ran 38 tests in 37.253s` `OK`; 22/22, 27/27, 38/38; Node 40/40;
  every relative Markdown link and anchor resolves; trial ZIP `Verified 127 project files`.
  Test report §11 added. Browser suite not repeated (no server; page and API unchanged).
- [x] At the user's request, deleted `.venv312-codex-backup` and the unused `.venv`
  (Python 3.15), about 1 GB. Afterwards `.venv312` loads scikit-learn 1.9.1 and the demo
  gives `Normal: 3`, `Suspicious: 4`, exit 0.

Still to do:
- [ ] For the group: names on slide 1, the contribution table, the AI-use statement (§13).
- [ ] Rebuild and check the submission ZIP after the group's changes (and after any model
  change); `submission\` still holds the ZIP from `93d0a4f`, with the long README.
- [ ] Launcher and browser suite from the extracted ZIP: needs a server and the user's go-ahead.
- [ ] Decide what to do with the local branch `codex-ml-upgrade-wip` (keep, push or delete).

## Incoming handoff from GPT-6.3 Astra • 16 December 2026, Pakistan time (historical)

*Superseded by the Claude Opus 5.5 release session at the top of this file, which took over
each open item below. Kept unchanged as the record of what was handed over.*

**Stopped at the user's request for transfer to Claude Opus 5.5.** This is a reviewed
development checkpoint. Release work is still open. The active instructions and next
commands are in [OPUS_HANDOFF.md](OPUS_HANDOFF.md). Everything under **Historical
records** below describes older runs. Superseded instructions to start a particular
milestone, wait, run old automation or change reviewer models do not apply.

### Current task and recovery

- [x] Read the previous progress and handoff, inspected local changes and reconciled
  five intervening milestones with the original goal. The incoming Git tree was clean.
  Local `main` and GitHub `origin/main` were both at `3d82814ecc59cd181f4f181012d37bb96b307b06`.
  Rechecked GitHub HEAD before this checkpoint. Use `git log -1 --oneline` and
  `git ls-remote --symref origin HEAD` to compare the handoff commit and GitHub.
- [x] Preserved the trusted bundles, evaluations, raw/prepared files, tests, Streamlit
  baseline, existing presentation and local backups. The original recovery commit is
  `5386bcb`. The previous handoff is available via `git show 3d82814:OPUS_HANDOFF.md`.
- [x] Finished the in-progress layout, test, guide and packaging checks. Stopped the
  test launcher with Ctrl+C and confirmed that port 8765 no longer answered.
  No agent is continuing development or preparing a release.
- [ ] After a user-authorized restart, begin with the timing-sensitive motion test
  described below. Do not restart the old unfinished statistics task. It shipped in `59aa545`.

### What works now

- [x] Python validation, preprocessing, four saved classifiers, training-only grouped
  validation, shared command-line and loopback inference, Streamlit, and independent
  verification. Original reproducibility evidence and full metric table are below.
- [x] All six React views are implemented. Overview has an interactive 3-D SVG and flat
  alternative. Analyze CSV, Alerts and Attack Statistics share valid results. Performance
  compares classifiers and baseline. About includes an interactive architecture diagram.
- [x] Windows launcher, responsive navigation, animation and reduced-motion paths,
  accessibility checks, CSV templates, row inspection, export and model comparison.
- [x] This checkpoint improves the first screen on laptops and phones, chart contrast,
  keyboard guidance and the server-restart message. The two captured passes are
  `.verification/screens/astra1` and `astra2`. At 1280 × 720 the complete default cube
  and its axes now fit. On a 390 × 844 phone the heading fits on one line and the plot
  begins on screen. The 400-row sample still wraps the Normal denominator on that phone.
- [x] Added six browser journeys, six packaging tests, an allowlisted ZIP builder with
  per-file checksums, Git line-ending protection for the evaluation hashes, a document
  index and revised installation, demo, presentation and viva guides.
- [x] The eight university documents and 14-slide editable PowerPoint exist. This
  checkpoint retains the original deck unchanged. Final consistency review is pending.

### Verification since resuming from 3d82814

| Scope | Observed evidence |
|---|---|
| Incoming backend | 32 Python tests in 73.236 s, OK. Stage 3 passed 22/22, Stage 6 passed 27/27, Overview passed 38/38. Each saved classifier reproduced all 25,195 held-out labels. |
| Incoming browser build | Production build passed, Node 33/33, Playwright 48 passed in 4.9 min including 28 axe states, 14 motion checks passed. These preceded the latest layout adjustments. |
| Revised build | Vite production build passed with 2,130 modules. Node 33/33. Edge Overview and page specs passed 9/9 in 17.9 s. |
| New interaction spec | 6/6 passed separately in Edge in 1.1 min, including phone touch emulation, drag/drop, chooser, filtered CLI parity, pending results, reload, attack labels, matrices and export. The 48+6 tests have **not** run together on the checkpoint. |
| Motion | Second pass had 13 passes and one failure. First sample was already 4. An unchanged standalone rerun sampled 0 and passed 14/14. The final count was correct both times. The intermittent check remains open. |
| Layout | Both captures reported no page overflow or console errors for 8 states × 6 sizes. The second contains 96 viewport and full-page PNGs. Selected images were inspected visually. No claim of manual inspection of every image. |
| Docs | 66 consecutively numbered questions under 13 topics. 44 local file links resolved and 10 PowerShell examples parsed across documentation Markdown files. This did not execute the setup instructions. PowerPoint rendered all 14 existing slides read-only. |
| Package | 6 packaging tests OK, separate from the original 32. Dry run verified 129 project files plus `NIDS/SHA256SUMS.txt`. An earlier scratch archive extracted and rebuilt byte-identically. A clean dependency install and application run from the extraction are pending. |

Current evidence is local and ignored by Git. See `.verification/astra/`, especially
`unittest.log`, `stage3.log`, `stage6.log`, `overview.log`, `browser.log`, `logic2.log`,
`ui2.log`, `capture1.log`, `capture2.log`, `motion.log`, `motion2.log` and
`motion-handoff.log`. No scratch ZIP is a final deliverable.

### Known defects, remaining tasks and blockers

- [ ] Make the motion check observe the full animation rather than a single early sample.
  Keep exact final totals, intermediate movement and reduced-motion assertions.
- [ ] Check narrow sample counts and dense 3-D labels, complete manual visual and
  keyboard review, and rerun all Python, Node, browser, accessibility and motion checks
  against the same candidate. Document findings and repairs.
- [ ] Reconcile outdated claims in the project report, architecture document, slide deck,
  root README and final test report. See the exact discrepancies in the handoff.
- [ ] Verify the fresh setup, produce the clean submission ZIP, extract it separately,
  install dependencies from scratch and test inference and browser journeys there.
- [ ] Complete the four independent Phase 10 reviews required by `AGENTS.md`, repair
  findings and request appropriate re-reviews. Record verdicts and limitations.
- [ ] Rebuild and verify final delivery materials, push verified milestones and give
  the user the complete project summary, launch instructions and first viva exercise.
- **Blockers** — No external engineering blocker was established. Development stopped
  by explicit user direction. Python 3.12 works here. The older blocked environment
  is preserved. A clone omits local data and test evidence by design.

---

## Historical records

The entries below are preserved for evidence, including old task lists, original
failures and superseded handoff directions. Use the checklist above for current status.

## Handoff after the Claude Opus 5.5 session (15 December 2026, usage limit reached)

Milestones 0, A–E below are committed and pushed. **Still to do, in order** (for GPT-6.3 Astra or the next session):

1. `documentation/README.md` (an index of the documents) is not written yet. `GROUP_RESPONSIBILITIES.md` was rechecked: its links to `PROJECT_REPORT.md` and `VIVA_GUIDE.md` now resolve; it names no one.
2. **Submission ZIP**: package source, manifests (`requirements.txt`, `frontend/package*.json`), the four trusted models + `evaluation.json`, the allowed example CSVs, docs and deck; exclude `.venv*`, `node_modules`, `dist`, `.verification`, `.checkpoints`, logs, `.claude`, `.codex`, secrets. Extract it to a new folder and test there (`npm ci`, build, `serve_dashboard.py`, unittest).
3. **Phase 10**: four separate read-only Opus reviewers (Senior Software Engineer, ML Engineer, UI/UX Designer, University Examiner) on the same candidate and evidence; fix findings, re-review, record verdicts here.
4. Final delivery report to the user (launch command, URL, features, results, limitations, verdicts, ZIP and doc paths).

The deck generator (pptxgenjs, kept outside the project so no dependency was added) is saved locally as `.verification/deck-build.cjs`; it needs `npm install pptxgenjs` in a scratch folder and icons rendered from `lucide-react`. PowerPoint 16 renders slides via COM (`Slide.Export`).

## Earlier handoff (Codex, before this session)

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
| D | **Accessibility, motion and one-command start.** Automated accessibility audit (axe-core, WCAG 2.0–2.2 A/AA) of 14 page states at 1366×768 and 390×844 found 2 issues, both fixed: the selected row button in the Overview's record table had too little contrast (now dark text on mint), and the download preview could scroll but not be reached by keyboard (now focusable, named region). Motion: totals count up, bars grow, selection halo pops, pages fade in, and a moving bar shows while Python analyzes, all skipped with reduced motion. `start_dashboard.cmd` starts everything. **Bug found and fixed while testing it:** on Windows a second copy of the server could share port 8765 silently (Python's address reuse); the server now asks Windows for exclusive use, so the second copy stops with the "already running" message. Regression test added. | `a11y.spec.js`, `motion-check.mjs`, `CountUp.jsx`, `BusyBar.jsx`, `motion.js`, `Breakdown.jsx`, `AnalyzePage.jsx`, `AlertsPage.jsx`, `AttacksPage.jsx`, `TrafficStats.jsx`, `PredictionCube.jsx`, `PredictionField.jsx`, `App.jsx`, `dashboard.css`, `start_dashboard.cmd`, `serve_dashboard.py`, `tests/test_api.py`, `README.md` | Accessibility: 28 passed after the fixes (3 failed before). Motion check (motion allowed): 14 PASS, including the 3-D opening turn moving then stopping, counts ending at the exact values (4, 3, 1) and no console errors. Full Playwright suite: 47 passed (6.8 min). Node: 33 passed. Python: `Ran 31 tests … OK`; Stage 3 22/22; Stage 6 27/27; Overview 38/38; Stage 1 7 rows exit 0 and missing `bytes_received` exit 1; Stage 4 Normal 3 / Suspicious 4. Port fix: before, two servers listened on 8765 (PIDs 22712 and 13144); after, the second launcher printed `ERROR: port 8765 is already in use…` and exited 1, and `test_api` ran 10 tests OK. |
| E | **University documentation and slides.** `documentation/`: `PROJECT_REPORT.md` (abstract to references), `VIVA_GUIDE.md` (30-second introduction, key files, 66 Q&As), `PRESENTATION_GUIDE.md` (30 s / 3 min / 7 min), `DEMO_SCRIPT.md` (checked by a new browser test), `SYSTEM_ARCHITECTURE.md`, `INSTALLATION_GUIDE.md`, `FINAL_TEST_REPORT.md`, and the 14-slide editable `AI_Network_Intrusion_Detection.pptx`. Every number was taken from saved results or a recorded run (e.g. the tree's first split, bytes sent ≤ 28.5, read from the model). `test_api`'s port test moved so it runs once. Model Performance sentence reworded. | `documentation/*`, `frontend/browser/demo-script.spec.js`, `tests/test_api.py`, `PerformancePage.jsx` | Python `Ran 32 tests … OK`; Node 33/33; Playwright `48 passed (5.0m)`; motion 14 PASS; screenshots `m4` (8 states × 6 sizes): no console errors or overflow. Deck: skill validator `All validations PASSED!`, rendered in PowerPoint 16 and inspected; overflow on slides 8 and 12 and title alignment fixed; no local paths in the file. |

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
