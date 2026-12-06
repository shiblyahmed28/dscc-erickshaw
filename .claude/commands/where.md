---
description: Show where the DSCC build stands (read-only)
---

Run `git pull --ff-only` (if it fails, say why and continue with the local state). Read `CONTEXT_CLAUDE.md` (newest 3 handoff entries), `STATUS.md`, the current part of `TODO.md`, `git log --oneline -5`, `git status` and `git tag`. Change nothing. Reply in at most 8 lines: last completed sub-phase, anything in progress (and whether uncommitted changes exist), next sub-phase with its prompt file and suggested model (X IDs: the order in `docs/prompts/X_PLAYBOOK.md` Part C — since 2026-12-07 … → X8.2 → XR-0 … XR-6 → X9.1 → X9.3 → X9.4 → X9.2; an XR block `XR-<n>` is block n of `docs/prompts/XR-review-puku-work.md`, its progress in `docs/reports/review-XR-<n>.md` and its tick in `TODO.md`), blockers / items needed from DSCC, progress `Revision X: x/38` (the 36 plus X9.3 and X9.4; XR blocks not counted, shown as `XR: x/7`), and the exact command to run next (e.g. `/subphase XR-0`, `/subphase X9.3`).
