# Phase 10 Final Release-Candidate Review

**Date:** 17 December 2026
**Branch:** `codex/grouped-recall-20261216` *(local only)*
**Reviewed candidate:** commit `e4d2d6b` (code revision `9cdfbc7`)
**Reviewers:** Four independent read-only AI review passes (Gemini / Antigravity) covering **Senior Software Engineer**, **Machine Learning Engineer**, **Professional UI/UX Designer & Accessibility Specialist**, and **University Examiner**.

> **Frozen ML evidence unchanged:** All four reviews audited the locked final evaluation (`artifacts/ml_v1/scores.npz`, SHA-256 `a7fb7a7318e5bb229fd44b3a0e370dfa6b6201d7faa3b37c853f92994f48e765`). No model was retrained, rescored, or reselected, and no threshold or reported number was changed. On `KDDTest+` (the only clean test, 22,544 rows), `ml_compact` reached **80.54% recall** and **84.66% accuracy** with **962 false alarms among 9,711 normal rows (9.91%)**. No evaluated model reached both ≥90% recall and ≥90% accuracy.

---

## Verdict Summary

| Independent Reviewer | Verdict | High | Medium | Low | Nit |
| --- | --- | ---: | ---: | ---: | ---: |
| Senior Software Engineer | **PASS WITH MINOR ISSUES** | 0 | 0 | 4 | 2 |
| Machine Learning Engineer | **PASS WITH MINOR ISSUES** | 0 | 0 | 3 | 2 |
| Professional UI/UX Designer | **PASS WITH MINOR ISSUES** | 0 | 2 | 3 | 1 |
| University Examiner | **PASS WITH MINOR ISSUES** | 1 *(student action)* | 5 *(docs)* | 5 | 5 |

**Observed verification evidence supplied to all four reviewers (commit `e4d2d6b` / `9cdfbc7`):**
- Stage 1/3/4/6/Overview/ML verifiers: `check_csv.py` (7 rows exit 0; missing `bytes_received` exit 1), `predict_csv.py` (`3 Normal / 4 Suspicious`), `verify_ml.py` OK, `export_ml_catalog.py --check` OK, Stage 3 `22/22`, Stage 6 `27/27`, Overview `38/38`.
- Automated suites: Python `Ran 72 tests in 34.716s · OK` (including the `9cdfbc7` `lingering_close()` Winsock fix and 215 KB unread-body `408` regression check), Node `47/47 pass`, Vite build `3.39s`, Playwright Microsoft Edge `60 passed (4.0m)` (including 28 WCAG 2.0–2.2 A/AA axe checks), Motion check `19/19 PASS`.
- Extracted student ZIP verification (`.verification/extracted_rc_check/NIDS`): 164 project files + `NIDS/SHA256SUMS.txt`, **0 development-only files leaked** (`data/example_ml.csv`, `*HANDOFF.md`, `AGENTS.md`, `CLAUDE.md`, `*_PROGRESS.md`, retired runners all absent), `npm ci --offline` (27 packages), `47/47` Node tests, Vite build `3.40s` (identical asset hashes), all Python verifiers OK, `Ran 72 tests in 50.504s · OK (skipped=1)`.

---

## Findings Ranked by Severity

### High (Mandatory Pre-Submission Student Action Items)

1. **[Examiner · High] Missing student names, confirmed contribution table, and group AI-use attestation**
   - **Locations:** `documentation/AI_Network_Intrusion_Detection.pptx` (**Slide 1**), `documentation/GROUP_RESPONSIBILITIES.md:34-42`, `documentation/PROJECT_REPORT.md:514-517`.
   - **Finding:** Slide 1 has no student names or course code; `GROUP_RESPONSIBILITIES.md` retains the `*(name)*` example row; and `PROJECT_REPORT.md` Section 13 keeps the explicit warning blockquote (`"To be completed by the group before submission..."`).
   - **Status:** **Left for the student group to complete** before university hand-in (AI must not fabricate student names or contributions).

---

### Medium (Clear Bugs & Documentation Discrepancies)

2. **[Examiner & ML Engineer · Medium] `FEATURE_GUIDE.md` verification command fails in the extracted ZIP and retains pre-evaluation wording**
   - **Locations:** `documentation/FEATURE_GUIDE.md:154, 165-174` (specifically line 171).
   - **Finding:** Line 154 says `data/example_ml.csv` stays out of the dashboard and ZIP `"until the final evaluation"` (even though the evaluation is complete and the file remains permanently excluded). Line 171 instructs readers to run `ml_examples.py --source historical --verify data`, which fails with `FileNotFoundError` inside an extracted submission ZIP because `data/example_ml.csv` is excluded.
   - **Status:** **Fixed in Task 5** (updated phrasing and scoped `--source historical --verify data` as Git-clone-only).

3. **[Examiner & ML Engineer · Medium] Outdated four-model descriptions in `PROJECT_REPORT.md` header note and Section 8**
   - **Locations:** `documentation/PROJECT_REPORT.md:5, 228-231`.
   - **Finding:** Line 5 described `FINAL_TEST_REPORT.md` as recording checks only on `"the original application"`. Section 8 bullets 4–5 described **Attack Statistics** as comparing only `"compatible original models"` (it compares up to all six compatible models) and **Model Performance** as showing only `"held-out scores of the original models"` (omitting the top **Frozen model results** table switching between `KDDTest+ · clean test` and `KDDTrain+ · retrospective` and its combined CSV export).
   - **Status:** **Fixed in Task 5.**

4. **[Examiner · Medium] Incomplete AI-tool disclosure in `PROJECT_REPORT.md` Section 13**
   - **Location:** `documentation/PROJECT_REPORT.md:505-512`.
   - **Finding:** Section 13 named only OpenAI (`GPT`/`Codex`/`Astra`) and Anthropic (`Claude`) and omitted **Google Gemini / Antigravity** as well as several development-only notes kept in Git (`HANDOFF.md`, `ASTRA_HANDOFF.md`, `ML_PROGRESS.md`, `STAGE_2_HANDOFF.md`, `STAGE_4_HANDOFF.md`).
   - **Status:** **Fixed in Task 5** (named GPT-6.3 Astra/Codex, Claude Opus 5.5/Claude Code, and Gemini/Antigravity, while keeping the group's own contribution blockquote at lines 514–517 untouched for the students).

5. **[Examiner & SSE · Medium/Low] Incomplete excluded-files list in `README.md`**
   - **Location:** `README.md:202-206` vs. `package_submission.py:116-122`.
   - **Finding:** Listed 8 excluded files, omitting `HANDOFF.md`, `ASTRA_HANDOFF.md`, `ML_PROGRESS.md`, and `data/example_ml.csv` from `DEVELOPMENT_ONLY`.
   - **Status:** **Fixed in Task 5.**

6. **[Examiner & ML Engineer · Medium/Low] `FINAL_TEST_REPORT.md` candidate metadata lagged behind `9cdfbc7` / `e4d2d6b`**
   - **Locations:** `documentation/FINAL_TEST_REPORT.md:83, 94-95, 118-126, 150`.
   - **Finding:** Claimed no code/tests changed after tree `1795c333...` and that `"The original submission ZIP was left in place"`, predating the `9cdfbc7` Winsock `lingering_close()` fix, the `e4d2d6b` extracted-ZIP verification and rebuild, and this Phase 10 review.
   - **Status:** **Fixed in Task 5** (added a concise addendum recording the final revision, observed verification outputs, and rebuilt ZIP while preserving the earlier `d080504` record).

7. **[UI/UX Designer · Medium] Color-only emphasis on `ml_compact` in `Frozen model results` (WCAG 1.4.1)**
   - **Locations:** `frontend/src/components/PerformancePage.jsx:68-69`; `frontend/src/dashboard.css:110`.
   - **Finding:** `ml_compact` was highlighted in mint (`--action`) with no visible text badge explaining why, conveying its recommended status by color alone.
   - **Status:** **Fixed in Task 4** (added visible `<span className="compare-tag">Recommended</span>` badge on the `ml_compact` row header, reusing the existing responsive `.compare-tag` style).

8. **[UI/UX Designer · Medium / ML Engineer · Nit] Secondary `"test set" / "test data"` labels on retrospective `KDDTrain+` views**
   - **Locations:** `frontend/src/components/AttacksPage.jsx:73, 75, 112, 165, 201-202, 231-232, 236, 243, 262, 275, 284-288`, `frontend/src/components/TestScores.jsx:26`, `frontend/src/components/Settings.jsx:51`, `frontend/src/components/AlertsPage.jsx:233-241`.
   - **Finding:** Both views already display explicit retrospective disclaimers pointing readers to **Model Performance** for clean `KDDTest+` results, but secondary button/link/heading text (`"Test scores"`, `"Known attack types in test data"`, `"Known attack types in labelled test data"`) still says `"test data"` / `"test set"` and uses plain text instead of a clickable link to `#/performance`.
   - **Status:** **Listed for user decision** (changing those exact button/link names affects `DEMO_SCRIPT.md` and Playwright selectors in `interaction.spec.js` and `demo-script.spec.js`, and the retrospective disclaimer is already visible right beneath the heading).

---

### Low (Clear Bugs, Accessibility Gaps & Doc Drift)

9. **[SSE · Low] `DashboardHandler.log_message()` raises `AttributeError` on idle socket timeout or malformed request line**
   - **Location:** `serve_dashboard.py:309-311`.
   - **Finding:** `self.command` and `self.path` are unset if `handle_one_request()` times out waiting for the request line (`timeout = 30`), causing `log_error()` -> `log_message()` to print an unhandled `AttributeError` traceback.
   - **Status:** **Fixed in Task 4** (guarded both attributes via `getattr`, added regression assertion in `tests/test_api.py`).

10. **[SSE · Low] Client disconnect mid-upload logged a full traceback and attempted a 500 reply**
    - **Location:** `serve_dashboard.py:386, 405-408`.
    - **Finding:** Unlike disconnects during a reply (`send_json()`), an abrupt client disconnect mid-upload fell into `except Exception:`, printing a traceback before releasing `ANALYSIS_SLOTS`.
    - **Status:** **Fixed in Task 4** (caught `(BrokenPipeError, ConnectionResetError, ConnectionAbortedError)` explicitly in `do_POST` to log one quiet line and close cleanly).

11. **[UI/UX Designer · Low] Overview `RecordExplorer` wide-table scroll container not keyboard-focusable**
    - **Location:** `frontend/src/components/RecordExplorer.jsx:53`.
    - **Finding:** Unlike every other wide table wrapper in the app, `<div className="table-wrap">` omitted `tabIndex={0} role="region" aria-label="..."`, preventing keyboard-only horizontal scrolling on narrow viewports.
    - **Status:** **Fixed in Task 4.**

12. **[UI/UX Designer · Low] 3-D cube hover tooltip lacked a left-edge clamp**
    - **Location:** `frontend/src/components/PredictionCube.jsx:429`.
    - **Finding:** `left: Math.min(tipMark.x + 14, width - 230)` had no `Math.max(4, ...)` floor when zoomed near the left edge.
    - **Status:** **Fixed in Task 4.**

13. **[SSE · Low] `frontend/README.md` Files table omitted `src/mlCatalog.js`**
    - **Location:** `frontend/README.md:50-98`.
    - **Status:** **Fixed in Task 5.**

14. **[Examiner · Low] `README.md` dataset section & Files table omitted `KDDTest+.txt` and `export_ml_catalog.py`**
    - **Locations:** `README.md:106-116, 159-200`.
    - **Status:** **Fixed in Task 5.**

15. **[Examiner · Low] `documentation/README.md` index omitted shipped guides**
    - **Location:** `documentation/README.md:23-33`.
    - **Finding:** Omitted `FEATURE_GUIDE.md`, `ML_HISTORICAL_AUDIT.md` (and now `FINAL_REVIEW.md`).
    - **Status:** **Fixed in Task 5.**

16. **[Examiner · Low] `GROUP_RESPONSIBILITIES.md` demo plan only referenced Stage 6 retrospective artifacts**
    - **Locations:** `documentation/GROUP_RESPONSIBILITIES.md:10, 21`.
    - **Status:** **Fixed in Task 5** (updated role evidence & handoff #4 while keeping lines 34–42 contribution table untouched for students).

17. **[Examiner · Low] `VIVA_GUIDE.md` roadmap skipped Question 66; Q8 omitted `artifacts/ml_v1/` bundles**
    - **Locations:** `documentation/VIVA_GUIDE.md:16-18, 81-83`.
    - **Status:** **Fixed in Task 5** (no numbers or clean/retrospective labels changed).

18. **[UI/UX Designer · Low] Overview section heading outline (`h2` panels following `h3` field)**
    - **Locations:** `OverviewPage.jsx`, `Breakdown.jsx`, `Inspector.jsx`, `Incompatible.jsx`, `RecordExplorer.jsx`, `TestScores.jsx`, `AttacksPage.jsx:159`.
    - **Status:** **Listed for user decision** (non-blocking heading outline polish).

19. **[Examiner · Low] Slide 13 lacks a brief on-slide caution against directly comparing its two columns**
    - **Location:** `documentation/AI_Network_Intrusion_Detection.pptx` (**Slide 13**).
    - **Finding:** Slide 13 speaker notes explicitly explain `"These columns describe different populations... The full forest has no clean test result"`, but a reader inspecting a printed PDF without notes sees both columns side by side.
    - **Status:** **Listed for user decision** (easily added in PowerPoint alongside student names on Slide 1 without risking automated XML layout drift on the verified deck).

---

### Nits & Minor Polish (Recorded for Transparency)

- **Fixed in Task 4 / Task 5:**
  - Added `type="button"` to `<button>` elements in `frontend/src/components/PerformancePage.jsx`.
  - Clarified `documentation/PRESENTATION_GUIDE.md:18` (`"The seven-row classroom example has no labels."`), `documentation/SYSTEM_ARCHITECTURE.md` (`20 MiB`, `503` on missing example/unbuilt `dist`, `lingering_close()`), and `documentation/INSTALLATION_GUIDE.md:240` (`OK (skipped=1)` expected outside Git).
- **Left unchanged (user decision / intentional):**
  - `documentation/PROJECT_REPORT.md:389`: Seed-2027 recall written as `"99.9%"` (1-decimal rounding of `99.92%` in `freeze.json`); left untouched to strictly avoid altering any reported number in the report.
  - `start_dashboard.cmd:19`: Preflight checks `import sklearn, joblib` (not `pandas`); missing `pandas` is already safely caught as `ModelError` (`503`).
  - `frontend/README.md:108`: Mentions `Atkinson Hyperlegible Next` (the visible typeface; `@fontsource-variable/stix-two-text` is also bundled in `package.json`).
  - Minor UI polish nits: second Performance table narrow-screen `.scroll-hint`, `.examples-panel` alignment at `601px–900px`, `<BusyBar />` on `AlertsPage` when `stale && running`, clearing `cubeFailedFor` on manual 3-D retry, static `<title>` in `frontend/index.html`.
  - Slide 4/5/10 minor wording tweaks (already factually accurate with full detail in speaker notes).

---

## Items for the Group / User to Decide Before Final Hand-In

1. **Mandatory before university submission (only the students can complete these):**
   - Add real student names (and course code/date choice — December 2026 completion vs. January viva date) on **Slide 1** of `documentation/AI_Network_Intrusion_Detection.pptx`.
   - Complete the contribution table in `documentation/GROUP_RESPONSIBILITIES.md` (lines 40–42).
   - Replace the group AI-use attestation blockquote in `documentation/PROJECT_REPORT.md` Section 13 (lines 514–517) with what each member ran, checked, wrote, edited, or presented.
2. **Optional polish items (safe to ship as-is, or adjust if you prefer):**
   - Add a one-line footer directly on **Slide 13** in PowerPoint: `"Different datasets (not directly comparable) · Full forest was not evaluated on KDDTest+."`
   - Decide whether to rename secondary `"Test scores"` / `"Known attack types in test data"` labels on Overview and Attack Statistics (and update `DEMO_SCRIPT.md` + Playwright selectors to match), or keep them as-is since both already display retrospective notices pointing to **Model Performance**.
   - Decide whether to apply the minor heading-level / CSS spacing nits noted by the UI/UX Designer.
