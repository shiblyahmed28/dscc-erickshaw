---
description: End a session - write the handoff entry, update STATUS and TODO, commit and push
argument-hint: [sub-phase, optional]
---

# Hand off to the next session $ARGUMENTS

The repository is the only memory both accounts share (either one may run the next session, ADR-X20). Do every step in order.

1. `git branch --show-current` must be `master`. `git status --short` and `git log --oneline -5`.
2. **Refuse to hand off with unexplained changes.** Every modified or untracked file must be either finished work that belongs in a commit, or half-built work you can describe. If you cannot say where a change came from (it may be the other account's or the human's), show it, ask, and stop.
   - Finished and checked work: commit it first with its own message and `Refs:` footer.
   - Half-built work with red or unrun tests: **do not commit it** (AGENTS.md §10b). Describe it in the entry and in STATUS "In progress", list the files, and say that they exist only on this laptop.
   - Never commit `.env`, secrets, dumps or temporary files. Never commit while a test run is writing files.
3. Account name: `echo "${DSCC_AGENT_ACCOUNT:-unknown}"`. Time: `date '+%Y-%m-%d %H:%M'`.
4. `CONTEXT_CLAUDE.md`:
   - Add one entry **directly below** the "newest entry goes directly below this line" comment, using the template above it: date-time, account, sub-phase, state, last commit, what changed, what is next (an exact command), open questions, traps. Short, factual, no secrets or personal data.
   - If modules, apps, roles, settings groups, flows or traps changed, update the system map (≤ 150 lines).
   - Keep the newest 30 entries; move older ones, unchanged, to the top of `docs/archive/handoff-log.md` (create it if needed).
5. `STATUS.md`: the "Now" table, "Next to-do" and "In progress" must match reality, plus one session-log line (keep 10). `TODO.md`: tick or `[~]` what changed; "Current sub-phase" matches STATUS.
6. Commit only these tracking files: `chore(handoff): <sub-phase> <state>`, with the attribution lines of this session. If a sub-phase is half built and its tests are red or were not run, **commit nothing** (AGENTS.md §10b): leave the tracking edits uncommitted too, say so, and skip step 7. When the session was an independent review of a ★ sub-phase, add the footer `Refs: <ID> review`, also when the review found nothing (`/catchup` looks for it).
7. `git push origin master`. Never force. If the push is rejected, `git pull --ff-only`; if that fails, stop and tell the human (no rebase, no merge, no force).
8. Reply with: the commit hash, pushed or not, any uncommitted files, and the exact first command of the next session (`/catchup`, then …).
