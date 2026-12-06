---
description: Start a session - pull, read the shared memory, say where we are and what to run next
---

# Catch up

Apart from `git pull --ff-only`, change nothing: no edits, commits, tests, builds or stack commands.

1. `git branch --show-current` (must be `master`), `git status --short`, then `git pull --ff-only`. If the tree is dirty or the pull fails, show why; do not stash, reset, merge or rebase.
2. Read `CONTEXT_CLAUDE.md` (the system map and the newest 3 handoff entries), `STATUS.md`, and the current part of `TODO.md` ("Current sub-phase" and the Revision X checklist).
3. `git log --oneline -5`; `echo "${DSCC_AGENT_ACCOUNT:-unknown}"`. For the next sub-phase, read its row in `docs/prompts/X_PLAYBOOK.md` Part C.
4. Reply in at most 10 lines:
   - this account, as a label only (either account does any work: never ask to switch, ADR-X20);
   - last completed sub-phase and the last commit;
   - anything in progress, and any uncommitted files (compare with the newest handoff entry; if they do not match, say so and ask before touching them);
   - next sub-phase, its prompt file and model; if the last completed one is ★ and no `Refs: <ID> review` commit exists (`git log --grep`), say that it needs its review first (a fresh session, ADR-X20);
   - what waits for the human;
   - **the exact next command** (for example `/subphase X0.3`).
