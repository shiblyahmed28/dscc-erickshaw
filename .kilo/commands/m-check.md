---
description: DSCC Officer app — independent check of a built sub-phase (check, test, fix, verify again)
agent: code
---

# Independent check of one sub-phase

You did **not** build this sub-phase. Do not trust the earlier report. Check the real code.

The sub-phase ID is the text written after this command. If there is none, check the latest sub-phase marked `[x]` in `mobileapp/TODO.md` that has "checked by: –".

## 1. Load

Read:
- `mobileapp/AGENTS.md`
- the prompt `mobileapp/docs/prompts/<ID>-*.md`
- the `<ID>` part of `mobileapp/TODO.md`
- the commit: `git log --oneline --grep "Refs: <ID>"`, then `git show --stat <commit>`

## 2. Check, item by item

For every acceptance checklist ID in the prompt:
- open the code
- write `✅ <ID> evidence (file:line or test)` or `❌ <ID> problem`
- for 📱 items, check the code only and write `📱 code ok, waiting for human` (or ❌ if the code is wrong)

Then check these too:
- **Scope:** nothing from "Not in this sub-phase" was built, and nothing unrelated was changed.
- **Rules (`mobileapp/AGENTS.md`):**
  - texts are in both ARB files
  - no hard-coded colours or strings in screens
  - screens do not call dio directly
  - no tokens or NIDs are logged
  - no NID in URLs
  - only allowed packages are used
- **Tests:** every test in "Tests to write" exists and really checks the behaviour, not just that the code runs.

## 3. Test

Run every command in the prompt's Verify section.

## 4. Fix

- Fix every ❌ and every failing test.
- Every bug fix gets a test that fails without the fix.
- Do not add features.

## 5. Verify again

Repeat 2–4 until everything is ✅ and green.

## 6. Record and commit

- In `mobileapp/TODO.md`, under `<ID>`:
  - "checked by: <model> on <date>"
  - tick the items that now pass
  - add the bugs you found and fixed
  - add any gaps that remain, with a reason
- In `mobileapp/CHANGELOG.md`: add "Fixed" lines under `[<ID>]`.
- If you changed code: commit with the message `fix(mobile): check <ID> — <summary>` and the footer `Refs: <ID>`.

## 7. Report

```
🔎 Checked: <ID>
☑️ Items: <n passed>/<n total>; fixed: <list>; still open: <list with reason>
🧪 Verify: <real output summary>
➡️ Next: <command from /m-where logic>
```
