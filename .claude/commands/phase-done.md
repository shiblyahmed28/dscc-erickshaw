---
description: Close a DSCC phase — exit check, STATUS.md, tag phase-<n>
argument-hint: <phase, e.g. X1 (older: W1, R1 or 7)>
---

# Close phase $ARGUMENTS

Start with `git pull --ff-only` (if it fails, stop). Write the phase in capitals (`x1` → `X1`) everywhere below, including the tag. After closing an X phase, the next step is `/audit-phase X<n>` in a fresh session (playbook Part B, ADR-X20). For `X0`…`X10` (`X10` is the phase of X10.1–X10.7, never X1): the exit check is `docs/prompts/X_PLAYBOOK.md` **Part D**, the sub-phases are `X<n>.*` (list in `docs/REVISION_X.md` §11), the source of truth is `docs/REVISION_X.md`, and the tag is `phase-X<n>` (X1 also gets `phase-W-closed`, as Part D says). Use these instead of `HOW_TO_USE.md`, which is for older phases. Finish by doing the `/handoff` steps.

1. Read `STATUS.md`, `TODO.md`, and the Phase $ARGUMENTS exit check in `docs/archive/HOW_TO_USE.md`.
2. Confirm every sub-phase of Phase $ARGUMENTS (`P<n>.*`, or `R<n>.*` / `W<n>.*` for revision phases) is `[x]` in `TODO.md` (P9.1/P9.2 may be marked "skipped — GPS not adopted"). If not, list what is missing and stop.
3. Run the exit check (test commands follow `AGENTS.md` §10a "Which checks to run"); paste real outputs; fix only small issues inside the phase's scope (otherwise report them and stop).
4. Update `STATUS.md`: phase row = done with tag `phase-$ARGUMENTS`, Now table, Next to-do, session log. Add a CHANGELOG.md phase entry with **Gaps**, **Bugs** (fixed/open) and **Manual tests** (done/pending) for the whole phase; mirror them in `TODO.md`.
5. Commit on `master`: `chore: close phase $ARGUMENTS` with footer `Refs: Phase $ARGUMENTS`, then `git tag -a phase-$ARGUMENTS -m "Phase $ARGUMENTS complete"`. Push master and tags if a remote exists.
6. Report: what the phase delivered, milestone reached (if any), open gaps, items needed from DSCC for the next phase, and `➡️ Next: /subphase <first ID of next phase>`.
