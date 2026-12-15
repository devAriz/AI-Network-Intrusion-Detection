# Handoff for Claude Opus 5.5

**16 December 2026, Pakistan time. Work stopped on the user's instruction.** This is
a development checkpoint for the AI-Based Network Intrusion Detection System. The user
requested a handoff before final release. No replacement workflow has been started.
Resume only on the user's instruction. Read [current progress](PROJECT_PROGRESS.md)
and [the project guide](AGENTS.md) before editing. The historical notes lower down in
the tracker are evidence from earlier sessions.

## Start with this task

**Resolve the intermittent count-up check in `frontend/browser/motion-check.mjs`.**
The second visual pass finished with every motion check except “the count was still
moving right after loading”. Its first observation was already 4. A standalone rerun
without any code change observed 0 and passed all 14. Both ended at exactly 4.
The earlier baseline observed 3. This indicates a timing-sensitive observation.
The cause has not been established conclusively.

1. Read `frontend/src/components/CountUp.jsx`, `frontend/src/motion.js` and the first
   section of `frontend/browser/motion-check.mjs`. The default animation lasts 500 ms.
   Compare `.verification/astra/motion2.log` with `motion-handoff.log` on this machine.
2. Reproduce on the current production build with motion allowed. Capture the sequence
   before page scripts run, for example with a Playwright initialization script and a
   DOM observer on the Suspicious counter. A controlled browser clock is another option.
   Check for intermediate movement and the correct final value. If the component itself
   skips animation unexpectedly, fix the component. Do not merely drop the assertion,
   lengthen an arbitrary wait or hide the failure with retries.
3. Verify normal and reduced motion separately. Recheck model switching (4 to 3), row
   selection, loading and exact totals. Run the complete suites described below on the
   same build. Preserve failures as well as passes in the progress log. Review and push
   the verified milestone before moving to the remaining items.

## Source of truth and recovery

- The configured remote is [devAriz/AI-Network-Intrusion-Detection](https://github.com/devAriz/AI-Network-Intrusion-Detection)
  on `main`. This handoff follows `3d82814ecc59cd181f4f181012d37bb96b307b06`.
  Local and remote HEAD matched that parent before the checkpoint. The current commit
  can be identified by its subject **Checkpoint dashboard refinements and Opus handoff**
  and the commands below. A commit cannot contain its own SHA.
- `5386bcb` preserved the interrupted project. `fe0b2a8` restored the build and saved
  the first handoff. `59aa545` integrated active traffic statistics. `cc4ab11` added
  the 3-D view. `2e17d49` finished the six pages. `e3b2812` added the launcher,
  accessibility and motion checks and fixed Windows port sharing. `3d82814` delivered
  the guides, 14 editable slides and a tested demo sequence. No earlier commit was
  rewritten. Inspect exact historical filenames with `git diff --name-status 5386bcb 3d82814`.
- Existing recovery files, including `.checkpoints/before-takeover.zip`, are local.
  The original 101 files were backed up before the major refactor. See the tracker
  for hashes. Extract backups to a separate location. Never replace the working project
  with an older snapshot. Retrieve the prior handoff with `git show 3d82814:OPUS_HANDOFF.md`.
- Preserve uncommitted changes, uploads, training assets, the frozen `app_stage5_baseline.py`
  and user files. Keep test runs and experimental training in unique scratch directories.
  Git ignores raw/prepared data, held-out CSVs, environments, built assets, ZIPs and
  verification logs. A Git clone alone cannot reproduce every test until the omitted
  data is restored. Check [the installation guide](documentation/INSTALLATION_GUIDE.md)
  for the separate clone and package instructions.
- Do not run `run-build.ps1` or a legacy automated workflow. The original master request
  and current `AGENTS.md` require GPT-6.3 Astra for the four independent Phase 10 reviews.
  Previous notes proposing Opus reviewers are historical. Transfer of this document does
  not constitute those reviews. Apply the user's latest explicit model instructions.

## What is implemented

| Area | Current behavior and important files |
|---|---|
| Preparation and training | `prepare_data.py` and `prepare_extended.py` derive three and nine features from NSL-KDD. `pipeline_files.py` protects writes. `train_model.py` groups identical predictor triples, seed 42. `train_compare.py` compares four models and the training-majority baseline using five training-only validation folds. `validation_sensitivity.py` checks how averaging folds affects selection. |
| Local inference | `serve_dashboard.py` serves Vite's production files and a loopback API at `127.0.0.1:8765`. `model_catalog.py` chooses trusted bundles. `predict_csv.py` owns validation and prediction for the CLI and server. Uploads stay in memory. `app.py` is the retained Streamlit alternative. |
| Overview | `export_overview_data.py` generates `frontend/src/data/overview.json` from saved evaluations and predictions. `verify_overview_data.py` checks it. An SVG projection of sent bytes, received bytes and duration uses logarithmic scales and distinct zero bands. It supports keyboard, drag, touch, zoom, reset, selection, a crowded-point picker, changed labels, and a flat fallback. No WebGL dependency. |
| Analyze CSV | Drop or browse, use examples and templates, preview, receive useful validation errors, retry, switch models, inspect rows, search, filter, page and download all or matching predictions. New uploads always call Python. |
| Alerts and Attack Statistics | Cards, groups, table, filters, row detail and exports use the successful analysis. Active distributions and comparisons stay separate from historical true attack names. Only labelled test data supports attack-type statistics. |
| Performance and About | Interactive metrics, matrix, baseline, false alarms and misses, feature importance, scores export, methods, objectives, sources, architecture and limitations. Global importance cannot establish the reason for one label. |
| Student materials | [Documentation index](documentation/README.md) links the eight guides and the existing [14-slide presentation](documentation/AI_Network_Intrusion_Detection.pptx). The revised guides provide a 30-second introduction, three-minute demo, seven-minute talk and 66 questions. Group roles are suggestions. No identities or contributions were invented. |

### Design and data boundaries

- Keep the application offline and defensive. No live capture, scanning, attack
  generation, fabricated relationships, severity, certainty or attack names for uploads.
  The only predicted labels are **Normal** and **Suspicious**. A flag needs review.
- Maintain separate Overview and Analyze model selections. The Overview uses saved
  examples. Alerts and statistics must never reuse an incompatible, pending, failed or
  cleared upload as a new model result. A browser refresh clears in-memory uploads.
  The Python CLI is the reference for CSV downloads. Keep the local single-command
  launch and exclusive port. Health alone does not test inference.
- Retain the midnight surface, mint actions, blue rings for Normal, amber diamonds for
  Suspicious, consistent typography, keyboard focus and reduced motion. The updated
  drawing box follows the viewport and uses ResizeObserver so pointer coordinates still
  match the drawing. The smaller first screen keeps the controls, model and source visible.
- Preserve the recorded evaluation. Training has 100,778 rows including 57,098 attacks.
  Testing has 25,195 rows including 1,532 attacks. No identical three-input triple crosses
  the split. The 48,632 all-zero records are all in training. That grouping creates a
  major change in class balance. It does not eliminate every form of evaluation bias.
  The historical test scores had already been seen in earlier work. Do not tune on them.
- The default three-input tree achieves 96.03% accuracy yet misses 862 attacks. It catches
  670, including 450 of 451 portsweep and 0 of 245 nmap. The nine-input forest won
  validation. The three-input forest has the highest held-out F1 among these saved models.
  Training-majority predicts Suspicious for every row. See the full five-row metrics and
  sensitivity results in [the progress log](PROJECT_PROGRESS.md#verified-ml-figures).
- The seven-row classroom file is unlabelled. The original tree flags 2, 4, 6 and 7.
  The three-input forest flags 2, 6 and 7. The nine-input models reject that file.
  On the nine-input classroom file, tree 3, forest 3, tree 9 and forest 9 flag 4, 3, 4
  and 4 rows respectively. On the 400-row sample the counts are 17, 17, 23 and 25.
  Model disagreement cannot establish which answer is right without a true label.

## Files in this checkpoint

All paths below are relative to the project root. No data, model, evaluation, lockfile,
existing slide deck or dependency changed in this handoff.

| Change | Files | Purpose |
|---|---|---|
| Added | `.gitattributes` | Preserve CRLF for both evaluation files and the Windows launcher. Treat model bundles and PowerPoint as binary. The Overview compares the raw evaluation hash. |
| Modified | `frontend/src/components/OverviewPage.jsx`, `frontend/src/components/Settings.jsx`, `frontend/src/overview.js` | Explain review flags on the opening screen, shorten provenance and model notes, retain dataset and file identity. |
| Modified | `frontend/src/components/PredictionCube.jsx`, `frontend/src/useWidth.js`, `frontend/src/cube.css`, `frontend/src/dashboard.css` | Size the chart for classroom displays, improve contrast, keyboard hints, field selection and responsive spacing. |
| Modified | `frontend/src/api.js` | Point server recovery guidance to `.\start_dashboard.cmd` instead of a specific broken environment. |
| Added | `frontend/browser/interaction.spec.js` | Six new Edge tests covering uploads, search, paging, exports, stale states, touch, error recovery and comparisons to saved results. |
| Added | `package_submission.py`, `tests/test_packaging.py` | Build a repeatable ZIP from a reviewed allowlist. Check trusted inputs, archive entries, contents and SHA-256 inventory. Preserve other existing output files. Six tests. |
| Added | `documentation/README.md` | Index for students and examiners. |
| Modified | `documentation/INSTALLATION_GUIDE.md`, `documentation/DEMO_SCRIPT.md`, `documentation/PRESENTATION_GUIDE.md`, `documentation/VIVA_GUIDE.md` | Correct the forest demo count, explain disagreement without guessing, separate clone and ZIP setup, give presentation timings and organize 66 answers under 13 topics. |
| Modified | `PROJECT_PROGRESS.md`, `OPUS_HANDOFF.md` | Status, evidence, remaining work and restart plan. |

## Actual verification and open issues

The [current checklist](PROJECT_PROGRESS.md) records measured outcomes, timings and log
paths. Distinguish the incoming revision from tests run after the layout changed.

- **Incoming build** — Vite passed, Node 33/33, Python 32/32, Stage 3 22/22, Stage 6
  27/27, Overview 38/38. All 48 browser tests passed in 4.9 minutes, including 28 axe
  checks. The suite covers 12 example/model combinations, CLI bytes or matching errors,
  rejected inputs, backend outage and retry, response ordering, navigation, charts,
  keyboard and fallback behavior. All 14 motion checks passed on the first pass.
- **Revised build** — Vite production build and 33 Node tests passed. The Overview and
  page specifications passed 9/9 in 17.9 seconds. The new interaction spec passed 6/6
  separately in 1.1 minutes. It compared the nine-input forest's 400-row results and
  filtered downloads with Python, including the 14 flagged TCP rows. It also checked the
  visible chooser, pending downloads, refresh, model compatibility, 18 historical types,
  all five matrices, scores export and emulated touch at 390 × 844. No console or page
  errors in that run. The nine targeted tests overlap the original 48. Do not add all
  three figures together or claim a combined 54-test run.
- **Visual evidence** — Both capture passes reported no page overflow or console errors.
  Eight states at 1920 × 1080, 1536 × 864, 1366 × 768, 1280 × 720, 768 × 1024 and
  390 × 844 were captured. See `.verification/screens/astra1/` and `astra2/`. Selected
  screenshots were inspected, including the default 1280 × 720 cube, 1366 × 768 sample
  and 390 × 844 phone. At 390 px the sample's “383 of 400 records” wraps unevenly. Check
  that and dense axis labels without reducing legibility. Motion passed 13/14 then
  14/14 unchanged. See the first task. No complete accessibility rerun after the edits.
- **Document checks** — The question numbers are consecutive from 1 to 66. All 44 local
  link paths resolved. Ten PowerShell blocks parsed without syntax errors. This check
  does not verify heading anchors or prove the setup commands work. The original 14
  slides were rendered read-only in PowerPoint 16 under `.verification/guide/original/`.
  No slide changes were applied. Render script and original scratch copy are local.
- **Packaging** — Six isolated packaging tests passed. A dry run validated 129 named
  project files and `NIDS/SHA256SUMS.txt`. An earlier scratch package was extracted
  and rebuilt byte-identically. The last local verification archive was
  `.verification/astra/handoff-dry-run.zip` with SHA-256
  `e741ba57cf32d9aadeed3b24c953046971154b253afda47080ee29fa8c0ea984`.
  This is a scratch snapshot only. No final submission ZIP has been published, and no
  fresh installation or launch from that extraction has been verified. Rerun packaging
  after further edits. Do not include scratch directories in the distribution.

## Remaining work in order

1. **Testing and visual QA** — Resolve the motion observation. Complete a manual
   desktop, projector, tablet and phone pass on all six pages. Include keyboard and
   touch focus, flat and 3-D views, crowded points, reduced motion, responsive tables,
   filter exports, backend errors and browser console. Check the final build with the
   full suites together. Keep the exact seven-row and 400-row expectations above.
2. **University material corrections** — Inspect `documentation/PROJECT_REPORT.md`,
   `SYSTEM_ARCHITECTURE.md`, `FINAL_TEST_REPORT.md` and the deck against code. Report
   tree depth 6 (51 leaves), distinguish probability averaging from hard voting, verify
   true negatives and class counts, and remove unsupported causes for missed attacks.
   In `serve_dashboard.py` ordinary rejected CSV content returns HTTP 200 with
   `ok: false` and an error. HTTP 400 covers request problems such as an unknown model.
   Document the four-column training checker separately from the prediction schema.
   The report and test guide quote earlier totals. Reconcile the observed npm 11.20.0
   on this run with older 12.2.1 references. Use recorded results and dates.
3. **Slides and guides** — Check slide 1 for the group-name prompt. Never invent names.
   Check slides 3, 5 and 14 for absolute leakage claims, slide 6 for depth and forest
   wording, slide 9 for causal guesses, slide 10 for pipeline and download claims, and
   slide 12 for stale test counts. Preserve editability. Render and inspect all slides
   again. Rehearse the revised demo, verify the 30-second, three-minute and seven-minute
   guides and beginner answers, and confirm suggested group responsibilities. Make the
   root README current, retire the legacy runner directions and remove references to
   files excluded from the student package. Recheck frontend README and doc links.
4. **Installation and package** — Check a fresh Git clone's evaluation hashes and the
   guide's scratch training instructions. Test a fresh ZIP extraction in a short path
   with a new environment and locked Node dependencies. Verify the launcher from the
   extracted root, all Python verifiers, CLI parity, browser and Streamlit flows there.
   Check redistribution terms and retain citations for
   [NSL-KDD](https://www.unb.ca/cic/datasets/nsl.html) and Tavallaee et al. (2009).
   Ensure no private CSVs, credentials, personal configuration, installed packages,
   logs, local scratch files or obsolete AI workflows are included. Update the explicit
   packaging list for any new source. Preserve previous archives with a different path.
5. **Phase 10** — Freeze one candidate commit and its evidence. Follow `AGENTS.md` for
   four separate, independent GPT-6.3 Astra read-only reviewers in parallel, covering
   software engineering, ML, professional UI/UX and the university examiner. Require a
   verdict, severity, evidence, proposed fixes and untested areas from each. Fix issues,
   retest and obtain affected re-reviews. Record all four outcomes in the final test
   report and the progress log. None of the implementation agents or previous audits
   count as these final reviews. All four remain pending.
6. **Delivery** — After the final corrections, rebuild and check the actual clean ZIP,
   commit and push reviewed source milestones and verify the remote. Give the user
   a concise summary, URL and exact Windows command, features, real results, limits,
   four verdicts, archive and document locations, a simple architecture explanation and
   the first viva practice exercise. Keep the current project's limitations visible.

## Windows PowerShell restart commands

Use the folder containing `start_dashboard.cmd`. On this computer the working
environment is `.venv312` with Python 3.12.14. The old Python 3.15 environment had
native-module policy failures. Leave it and Windows policy intact. Node 26.12.1,
npm 11.20.0 and Microsoft Edge were used here. If this is another computer, follow
[INSTALLATION_GUIDE.md](documentation/INSTALLATION_GUIDE.md) first.

### Inspect before editing and start the production dashboard

```powershell
git status --short --branch -uall
git log -8 --oneline --decorate
git diff --stat
git diff --cached --stat
git remote -v
git rev-parse HEAD
git ls-remote --symref origin HEAD
Get-Content AGENTS.md,PROJECT_PROGRESS.md,OPUS_HANDOFF.md -Encoding UTF8
.\.venv312\Scripts\python.exe -m pip check
npm.cmd --prefix frontend run build
.\start_dashboard.cmd --no-browser
```

The normal one-command launcher is `.\start_dashboard.cmd`. With `--no-browser` open
[http://127.0.0.1:8765/](http://127.0.0.1:8765/) manually. Leave that terminal open.
Use Ctrl+C to stop it before running another copy, including an extracted package.

### Run tests in a second root terminal

```powershell
Invoke-RestMethod http://127.0.0.1:8765/api/health
$py = (Resolve-Path .\.venv312\Scripts\python.exe).Path
$work = (New-Item -ItemType Directory -Path (Join-Path .verification ([guid]::NewGuid().ToString('N')))).FullName
& $py check_csv.py data\practice_traffic.csv
& $py check_csv.py data\practice_missing_column.csv
$LASTEXITCODE
& $py predict_csv.py data\example_unlabeled.csv "$work\tree.csv"
& $py predict_csv.py data\example_unlabeled.csv "$work\forest.csv" --model artifacts\stage6\rf_3features.joblib
& $py -m unittest discover -s tests -v
& $py verify_stage3.py data\prepared\nsl_kdd_train.csv artifacts\stage3
& $py verify_stage6.py
& $py verify_overview_data.py
Push-Location frontend
try {
    node browser\motion-check.mjs
    npm.cmd test
    npm.cmd run test:browser -- browser/interaction.spec.js
    npm.cmd run test:browser
    node browser\capture.mjs ("review-" + (Get-Date -Format yyyyMMdd-HHmmss))
} finally {
    Pop-Location
}
```

The intentionally incomplete practice file should exit 1 and name `bytes_received`.
Check each result separately. A later successful command does not prove earlier tests
passed. The Playwright configuration targets installed Edge and an existing server.
For the optional training-only experiment run
`& $py validation_sensitivity.py data\prepared\nsl_kdd_train_extended.csv`.
Regenerate Overview JSON only from verified changed sources via `export_overview_data.py`.

### Test a release candidate separately, then create the deliverable

Run from the root after stopping the first server. A new scratch extraction keeps the
working project's data, models and dependencies untouched.

```powershell
$py = (Resolve-Path .\.venv312\Scripts\python.exe).Path
$trial = Join-Path $env:TEMP ("nids-" + [guid]::NewGuid().ToString('N').Substring(0,8))
New-Item -ItemType Directory -Path $trial | Out-Null
& $py package_submission.py --output "$trial\candidate.zip"
& $py package_submission.py --verify --output "$trial\candidate.zip"
Expand-Archive -LiteralPath "$trial\candidate.zip" -DestinationPath $trial
Set-Location "$trial\NIDS"
& $py -m venv .venv312
.\.venv312\Scripts\python.exe -m pip install -r requirements.txt
.\.venv312\Scripts\python.exe -m pip check
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run build
.\start_dashboard.cmd --no-browser
```

Re-run the second-terminal checks **from the extracted NIDS folder**. Stop that server
and return to the original project root. For the finished submission only, run
`.\.venv312\Scripts\python.exe package_submission.py` followed by
`.\.venv312\Scripts\python.exe package_submission.py --verify`. The target is
`submission\AI_Network_Intrusion_Detection_System.zip`. If another file already exists,
choose a fresh `--output` name. The ZIP stays out of Git. Stage only reviewed project
files, check `git diff --cached --check` and `git diff --cached --stat`, commit and push
`git push origin main`. Never force-push or discard other work.
