# CLAUDE.md — Claude Code Entrypoint

@AGENTS.md
@HANDOFF.md

---

## Claude Code Session Guidelines (Claude Pro / Opus 5.5)

1. **Shared Brain:** `AGENTS.md` (above) is the single source of truth shared with **Google Antigravity** (`Gemini 4 Neon / Carbon / Hydrogen`) and **OpenAI Codex CLI** (`GPT-6.3 Astra`). `HANDOFF.md` tracks the live relay state across all three tools.
2. **Check Working Tree First:** Always inspect `git status -sb` and `HANDOFF.md` before modifying files. Never clobber uncommitted changes left by Codex or Antigravity, and never touch the SHA-256-pinned files listed in `AGENTS.md` §3 unless explicitly instructed by the user.
3. **Quota Efficiency on Claude Pro:**
   - Use **Claude Opus 5.5** at default **Medium** effort for multi-file React/Python engineering, documentation alignment, and tests.
   - Use Haiku/fast read-only exploration for file searches and log reading.
   - Avoid switching to **Fable 5.2** on Pro unless hitting a 2-attempt architectural deadlock (or hand off deep 1M-context audits / Phase 10 four-role reviews to **Gemini 4 Carbon / Neon** in Antigravity, or low-level CLI debugging to **GPT-6.3 Astra** in Codex).
   - Run `/clear` between unrelated tasks so conversation history does not burn the rolling 5-hour window.
4. **Working With the User:**
   - Use plain, direct language and explain new domain/ML terms clearly when introducing them.
   - Provide exact Windows PowerShell commands run from the project root using `.\.venv312\Scripts\python.exe`.
   - Report **only real observed command output**—never predicted output.
   - Before ending a session or when approaching a usage cap, update `HANDOFF.md` with your branch, modified/committed files, observed test results, and exact next task.
