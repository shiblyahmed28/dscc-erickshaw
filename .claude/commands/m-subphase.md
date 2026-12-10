---
description: Mobile app — build one sub-phase (build → check → test → fix → verify again → record → commit)
argument-hint: <sub-phase ID, e.g. M1.2; empty = next>
---

# Build mobile sub-phase $ARGUMENTS

If `$ARGUMENTS` is empty, use "Next sub-phase" from `mobileapp/STATUS.md` and say which one you chose. Do the steps in order and write one short line to the human after each step.

## 1. Load
Read fully:
- `mobileapp/AGENTS.md`
- `mobileapp/STATUS.md`
- the sub-phase part of `mobileapp/TODO.md`
- `mobileapp/docs/prompts/$ARGUMENTS-*.md`
- every file in its "Read first" list, including the named screens of `docs/mockups/mobile-app-mockup.html`

## 2. Pre-flight
Stop and ask if any of these fails:
- `git pull --ff-only` succeeds;
- the branch is `master`;
- `git status --short` is empty (otherwise show the changes and ask);
- the "Depends on" sub-phase is `[x]` in TODO.md (a web one, such as X13.1–X13.3 for M7.1, in the root `TODO.md`);
- this sub-phase is not `[x]` already;
- the model named in the prompt header is the one in use (otherwise tell the human; continue only if they say so).

## 3. Plan
Write at most 15 lines: files, tests and backend changes. Remove anything listed under "Not in this sub-phase". Mark `[~]` in TODO.md and set "In progress" in STATUS.md.

## 4. Build
Follow the prompt's Steps. Run the closest test after each step: `cd mobileapp && flutter test test/<path>` or `make test-be` for backend changes.

## 5. Check against the prompt
For every Acceptance item, write one of:
- `✅ <ID> <file:line or test name>`;
- `❌ <ID> <what is missing>`;
- `📱 <ID> code ok, waiting for human`.

Also check that every listed file and every listed test exists.

## 6. Test
Run every Verify command and read the output.

## 7. Fix
Fix every ❌ and every failure, with a regression test for each bug. Never weaken a test. After 3 honest failed attempts on the same problem, stop and give the cause and two options.

## 8. Verify again
Repeat 5–7 until all items are ✅ or 📱 and all commands pass. Keep the final real output.

## 9. Record
Do everything in the prompt's "Update docs":
- in TODO.md, tick items, write "Built by: <model>", and fill in gaps, bugs and "Manual test: waiting";
- set "Current sub-phase" to the next one;
- update STATUS.md progress and add a session-log line;
- update CHANGELOG, DECISIONS (if you decided something) and API.md statuses.

## 10. Commit
`git add` only this sub-phase's files, then commit `feat(mobile): <summary>` with footer `Refs: $ARGUMENTS`, then push.

## 11. Report
Use the format in `mobileapp/AGENTS.md` §10, with the manual test steps (pointing to `mobileapp/LOCAL_TEST_MANUAL.md`). End with: "Run `/clear`, then `/m-check $ARGUMENTS`." If this was the last sub-phase of a phase, add: "Then `/clear` and `/m-audit M<n>`."
