# Multi-Agent Live Handoff (`HANDOFF.md`)

> **Shared relay board for:** Google Antigravity (`Neon / Carbon / Hydrogen`), Claude Code (`Opus 5.5`), and Codex CLI (`GPT-6.3 Astra`).
> **Rule:** Read this file + `git status -sb` before editing anything. Update this file whenever you stop, switch models, or hit a 5-hour quota limit.

---

## Current Snapshot (Updated: 2026-12-17, Antigravity Takeover — Task 1)

- **Active Branch:** `codex/grouped-recall-20261216` *(local only — do not merge to `main`, push to `origin`, or create a new branch)*
- **Prior HEAD Commit:** `d080504` — *Step 5: Record verification and reviews, correct presentation and protect packaged evidence* (committed the `ml_export.py`, `MODEL_COMPARISON.csv`, `FINAL_TEST_REPORT.md`, dashboard, packaging hash pins, and slide updates that were previously unstaged at `29e0c48`)
- **Setup Commit (this checkpoint):** Commits the multi-agent unification setup (`AGENTS.md`, `CLAUDE.md`, `HANDOFF.md`, `.gitignore`, and `HANDOFF.md` in `package_submission.py` `DEVELOPMENT_ONLY`). Working tree is clean after this commit.
- **Frozen Evidence Status:** `artifacts/ml_v1/scores.npz` (`SHA-256: a7fb7a7318e5bb229fd44b3a0e370dfa6b6201d7faa3b37c853f92994f48e765`), `freeze.json`, `pre_evaluation.json`, `evaluation.json`, all `.joblib` bundles, `artifacts/stage3/`, and `artifacts/stage6/` are untouched (115 baseline SHA-256 hashes recorded in `.verification/artifact_hashes_start.txt`).
- **Local Server Note:** Check if `serve_dashboard.py --no-browser` is already listening on `127.0.0.1:8765` before starting a second instance.

---

## Next Concrete Tasks (In Order)

1. **Full Verifier, Unit Test, Build & Playwright Suite (`codex/grouped-recall-20261216`):**
   - Run all stage/ML verifiers, Python unit tests, frontend unit tests, production Vite build, and Playwright browser tests:
     ```powershell
     .\.venv312\Scripts\python.exe check_csv.py data\practice_traffic.csv
     .\.venv312\Scripts\python.exe check_csv.py data\practice_missing_column.csv
     .\.venv312\Scripts\python.exe predict_csv.py data\example_unlabeled.csv .verification\demo.csv
     .\.venv312\Scripts\python.exe verify_ml.py
     .\.venv312\Scripts\python.exe verify_stage3.py data\prepared\nsl_kdd_train.csv artifacts\stage3
     .\.venv312\Scripts\python.exe verify_stage6.py
     .\.venv312\Scripts\python.exe verify_overview_data.py
     .\.venv312\Scripts\python.exe export_ml_catalog.py --check
     .\.venv312\Scripts\python.exe -m unittest discover -s tests
     npm.cmd --prefix frontend test
     npm.cmd --prefix frontend run build
     npx --prefix frontend playwright test
     ```
2. **Clean Extracted Submission ZIP Verification & Rebuild:**
   - Build scratch ZIP (`.\.venv312\Scripts\python.exe package_submission.py --output .verification\release_candidate.zip`), extract to a temp folder, confirm 0 development-only files leaked (`data/example_ml.csv`, `*HANDOFF.md`, `AGENTS.md`, `CLAUDE.md`, `*_PROGRESS.md`), rebuild frontend and run tests from the extracted folder, then rebuild `submission/AI_Network_Intrusion_Detection_System.zip`.
3. **Four Independent Read-Only Final Reviews (`documentation/FINAL_REVIEW.md`):**
   - Run Senior Software Engineer, Machine Learning Engineer, Professional UI/UX Designer, and University Examiner reviews on the release candidate; fix clear bugs/doc errors within hard rules and list user-decision items.
4. **Reconcile Documentation Claims & Section 13 AI-Use Disclosure:**
   - Reconcile remaining outdated claims across `PROJECT_REPORT.md`, `SYSTEM_ARCHITECTURE.md`, `README.md`, `PRESENTATION_GUIDE.md`, and `AI_Network_Intrusion_Detection.pptx`; update Section 13 of `PROJECT_REPORT.md` to name GPT-6.3 Astra/Codex, Claude Opus 5.5/Claude Code, and Gemini/Antigravity while leaving the group's contribution paragraph and table for the students.

---

## Quick Relay Procedure When Switching AIs

1. **Outgoing AI (or User when a limit hits):** Ensure `HANDOFF.md` lists what changed and what failed/passed, and either commit a `WIP:` checkpoint or leave a clean description of unstaged edits above.
2. **Incoming AI Prompt (copy-paste into Antigravity, `claude`, or `codex`):**
   > Read `AGENTS.md` and `HANDOFF.md`, run `git status -sb`, preserve all uncommitted changes and SHA-256-pinned files, and continue from Task 1 in `HANDOFF.md`.
