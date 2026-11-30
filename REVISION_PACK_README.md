# Revision R pack — how to add it to your repo

> History. Revision X replaces this plan (`README_X.md`); the files it lists under `docs/prompts/` were removed in X0.3.

1. Unzip this pack **into your repo root** and allow it to overwrite. It only contains:
   - `docs/REVISION_R.md` (new: the change request and all decisions)
   - `docs/prompts/` (new R0.1–R6.1 prompts; amended P4.2, P4.3, P5.4, P5.5, P6.1, P6.2, P7.1, P8.1; updated playbook and README). Prompt files are never edited during the build, so overwriting is safe.
   - `.claude/` (commands now accept R IDs, e.g. `/subphase R1.1`, `/audit-phase R1`, `/phase-done R1`)
   - `docs/images/dscc-logo.png`, `docs/rules/` (old card back, reference only), `docs/geo/source/` (DSCC E-Rickshaw Zone Map PDF)
   - `_merge/AGENTS.md` and `_merge/WORKPLAN.md` — **not** copied over your files; R0.1 merges them (your repo versions may contain changes).
2. It does **not** touch `TODO.md`, `STATUS.md`, `CHANGELOG.md`, `README.md` or code. R0.1 updates the trackers.
3. Commit: `git add -A && git commit -m "docs: add Revision R pack"`.
4. In Claude Code: `/clear` → `/subphase P5.3` (finish the map) → `/clear` → `/subphase R0.1` → continue with `/subphase next`.
