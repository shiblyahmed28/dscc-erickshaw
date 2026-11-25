---
description: Close a DSCC phase — exit check, STATUS.md, tag phase-<n>
argument-hint: <phase, e.g. W1, R1 or 7>
---

# Close phase $ARGUMENTS

1. Read `STATUS.md`, `TODO.md`, and the Phase $ARGUMENTS exit check in `docs/prompts/HOW_TO_USE.md`.
2. Confirm every sub-phase of Phase $ARGUMENTS (`P<n>.*`, or `R<n>.*` / `W<n>.*` for revision phases) is `[x]` in `TODO.md` (P9.1/P9.2 may be marked "skipped — GPS not adopted"). If not, list what is missing and stop.
3. Run the exit check; paste real outputs; fix only small issues inside the phase's scope (otherwise report them and stop).
4. Update `STATUS.md`: phase row = done with tag `phase-$ARGUMENTS`, Now table, Next to-do, session log. Add a CHANGELOG.md phase entry with **Gaps**, **Bugs** (fixed/open) and **Manual tests** (done/pending) for the whole phase; mirror them in `TODO.md`.
5. Commit on `master`: `chore: close phase $ARGUMENTS` with footer `Refs: Phase $ARGUMENTS`, then `git tag -a phase-$ARGUMENTS -m "Phase $ARGUMENTS complete"`. Push master and tags if a remote exists.
6. Report: what the phase delivered, milestone reached (if any), open gaps, items needed from DSCC for the next phase, and `➡️ Next: /subphase <first ID of next phase>`.
