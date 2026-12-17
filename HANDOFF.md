# Multi-Agent Live Handoff (`HANDOFF.md`)

> **Shared relay board for:** Google Antigravity (`Neon / Carbon / Hydrogen`), Claude Code (`Opus 5.5`), and Codex CLI (`GPT-6.3 Astra`).
> **Rule:** Read this file + `git status -sb` before editing anything. Update this file whenever you stop, switch models, or hit a 5-hour quota limit.

---

## Current Snapshot (Updated: 2026-12-17, Antigravity — Tasks 1–6 Complete)

- **Active Branch:** `codex/grouped-recall-20261216` *(local only — do not merge to `main`, push to `origin`, or create a new branch)*
- **Latest Commits:**
  - `216c6df` — *Reconcile documentation claims and update Section 13 AI-use disclosure*
  - `24176aa` — *Add Phase 10 final review report and fix reviewed server and UI bugs*
  - `e4d2d6b` — *Record extracted release-candidate ZIP verification and rebuilt submission archive*
  - `9cdfbc7` — *Avoid Winsock TCP reset on early POST replies with unread upload bytes*
  - `76ee5d2` — *Commit multi-agent handoff setup and register HANDOFF.md as development-only*
- **Observed Verification Evidence:**
  - **Code & UI checks after Task 4 (`24176aa`):** Python `Ran 72 tests in 84.284s · OK`; Node `47/47 pass`; Vite build `5.48s`; Playwright Edge `60 passed (4.7m)` (including 28 WCAG 2.0–2.2 A/AA checks). Earlier checks on `9cdfbc7` also passed: Stage 1 `7 rows` (exit 0) and missing `bytes_received` (exit 1), CLI `3 Normal / 4 Suspicious`, `verify_ml.py` OK, `export_ml_catalog.py --check` OK, Stage 3 `22/22`, Stage 6 `27/27`, Overview `38/38`, Motion check `19/19 PASS`, and full extracted-ZIP run (`npm ci --offline`, `47/47` Node, `3.40s` Vite build, verifiers OK, `72 Python tests · OK (skipped=1)`).
  - **Post-doc checks (`216c6df`):** `104` relative links across `15` shipped `.md` files (`0` broken); `tests/test_packaging.py` `9/9 OK`; `verify_ml.py` OK.
  - **Final Submission ZIP (`submission/AI_Network_Intrusion_Detection_System.zip`):** Rebuilt and verified via `package_submission.py --verify` (`165` project files + `NIDS/SHA256SUMS.txt` = `166` entries, `0` development-only files, SHA-256 `cec754f109b31801616b74e80d15cf7bdd7c081d7faa3b37c853f92994f48e765`).
- **Frozen Artifact Lock Check:** Recomputed SHA-256 across all **115** files in `artifacts/ml_v1/`, `artifacts/stage3/`, and `artifacts/stage6/` — **0 differences** from start (`scores.npz` = `a7fb7a7318e5bb229fd44b3a0e370dfa6b6201d7faa3b37c853f92994f48e765`).
- **Local Server Note:** Stopped after Playwright; port `8765` is free.

---

## Remaining Student-Group Tasks Before University Submission (Manual Only)

All automated engineering, verification, review (`documentation/FINAL_REVIEW.md`), and documentation-reconciliation tasks are complete. The student group must still:

1. **Slide 1 (`documentation/AI_Network_Intrusion_Detection.pptx`):** Add student names (and course code / viva date if desired). *(Optional: add a one-line footer on Slide 13 noting the two columns are different datasets and Full was not evaluated on `KDDTest+`.)*
2. **Contribution Table (`documentation/GROUP_RESPONSIBILITIES.md` lines 40–42):** Replace the `*(name)*` placeholder row with each member's real work and verifier.
3. **AI-Use Attestation (`documentation/PROJECT_REPORT.md` Section 13, lines 514–517):** Replace the warning blockquote with what the group personally ran, checked, edited, and presented.
4. **Final ZIP after manual edits:** If you edit `AI_Network_Intrusion_Detection.pptx`, `GROUP_RESPONSIBILITIES.md`, or `PROJECT_REPORT.md`, run `.\.venv312\Scripts\python.exe package_submission.py` once more (first move or delete the previous ZIP, or pass `--output submission\AI_Network_Intrusion_Detection_System_final.zip`) so your updated files are inside the submitted archive.

---

## Quick Relay Procedure When Switching AIs

1. **Outgoing AI (or User when a limit hits):** Ensure `HANDOFF.md` lists what changed and what failed/passed, and either commit a `WIP:` checkpoint or leave a clean description of unstaged edits above.
2. **Incoming AI Prompt (copy-paste into Antigravity, `claude`, or `codex`):**
   > Read `AGENTS.md` and `HANDOFF.md`, run `git status -sb`, preserve all uncommitted changes and SHA-256-pinned files, and continue from Task 1 in `HANDOFF.md`.
