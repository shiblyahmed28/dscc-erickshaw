# Revision W pack

> History. Revision X replaces this plan (`README_X.md`); the old playbook is now `docs/archive/CLAUDE_CODE_PLAYBOOK.md`.

Unzip into your repo root and allow overwrite. It contains:
- `docs/REVISION_W.md` — source of truth for the redesign
- `docs/prompts/W0.1 … W12.2` — 28 prompts; updated `README.md` index and `CLAUDE_CODE_PLAYBOOK.md`
- `.claude/commands/` — `/subphase`, `/audit-phase`, `/phase-done` now accept W IDs
- `_merge/AGENTS.md` — do NOT copy over yours; W0.2 merges the "Revision W" line into your AGENTS.md

Before W0.1: put `docs/images/police_logo.png` and the reviewed `docs/geo/derived/areas_draft.xlsx` in place.

Then: `git add -A && git commit -m "docs: add Revision W pack"` → `/clear` → `/subphase W0.1`.
