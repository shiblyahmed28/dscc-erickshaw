---
description: DSCC Officer app — audit a whole phase (all sub-phases vs prompts, full tests, fix until green, mark phase done)
agent: code
---

# Phase audit

The phase is the text written after this command: `M0`, `M1`, `M2`, `M3` or `M4`. If there is none, take the first phase in `mobileapp/STATUS.md` whose sub-phases are all `[x]` and that has no audit yet.

## 1. Pre-check

Every sub-phase of the phase is `[x]` in `mobileapp/TODO.md`. If one is not, stop and name it.

## 2. Audit each sub-phase

For each sub-phase of the phase, in order:
1. Read its prompt.
2. Check every acceptance checklist ID against the code, as `/m-check` does.
3. Write `✅`, or `❌` with the problem.
4. Check that no "Not in this sub-phase" item was built.

## 3. Check across the phase

- **Navigation:** every route listed in `mobileapp/STRUCTURE.md` for this phase works.
- **Texts:** every string is present in both ARB files. Compare the keys of `app_bn.arb` and `app_en.arb`; they must be the same set.
- **Contract:** `mobileapp/API.md` statuses match the code. Every REAL endpoint has backend tests.
- **Logging:** `grep -rn "print(" mobileapp/lib` is empty, and no token is logged.

## 4. Full tests

Run all of these:
```bash
make mobile-check
make test-be
make lint
```

## 5. Fix and repeat

- Fix every ❌, gap and failing test. Each bug fix gets a regression test.
- Repeat steps 2–4 until everything is ✅ and every command is green.
- If something stays red after 3 honest attempts, stop and explain the cause and two options.

## 6. Report file

Write `mobileapp/docs/audits/audit-<phase>.md` with:
- the date and model
- a table of sub-phase → items passed / fixed / open
- the bugs fixed (with test names)
- the final real outputs of the commands
- the manual tests the human must still do

## 7. Mark the phase done

Only if everything is green and every 📱 item is ticked by the human (if one is not, list it under "Needs you" and do not mark the phase done):
- In `mobileapp/TODO.md`:
  - tick "`/m-audit <phase>` passed"
  - tick "Phase <phase> marked done"
- In `mobileapp/STATUS.md`:
  - the Phases table: status `done`, audit `<date>`
  - a session-log line
- Commit with the message `chore(mobile): audit <phase>` and the footer `Refs: <phase>`.
- Tag `mobile-<phase>-done` (for example `mobile-M1-done`). Push if a remote exists.

## 8. Report

```
🏁 Phase <phase> audit: PASSED / NOT PASSED
☑️ <n> items checked; fixed <n>; open <n> (reasons)
🧪 <real output summary>
⚠️ Needs you: manual tests listed in the report file
➡️ Next: /m-subphase <first sub-phase of the next phase>
```
