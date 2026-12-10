---
description: Mobile app — audit a whole phase (all sub-phases vs prompts, all tests, fix until green, mark done)
argument-hint: <phase: M0 … M7>
---

# Mobile phase audit $ARGUMENTS

If `$ARGUMENTS` is empty, take the first phase in `mobileapp/STATUS.md` whose sub-phases are all `[x]` and that has no audit.

## 1. Pre-check
Run `git pull --ff-only`. Every sub-phase of the phase must be `[x]` in TODO.md; otherwise stop and name it.

## 2. Each sub-phase, in order
- Read its prompt.
- Check every Acceptance item against the code, as `/m-check` does.
- Check that nothing from its "Not in this sub-phase" list was built.

## 3. Across the phase
- **Routes:** every route in `mobileapp/STRUCTURE.md` that belongs to this phase works.
- **Texts:** `app_bn.arb` and `app_en.arb` have the same keys.
- **API:** statuses in `mobileapp/API.md` match the code, and every REAL endpoint has backend tests.
- **Logs:** `grep -rn "print(" mobileapp/lib` is empty, and there are no tokens in logs.
- **Look:** the screens match the mockup.
- **Phase M7:** X13.1–X13.3 are `[x]` in the root `TODO.md`; the tag simulator is only in the `local` flavor.
- **Phase M4:**
  - the `integration_test` citizen journey, if present;
  - a citizen can reach every web service from the app (native or in-app browser).

## 4. Full tests
```bash
make mobile-check
make test-be
make lint
make mobile-apk-local
```

## 5. Fix and repeat
Fix every ❌, gap and failure, with a regression test for each bug. Repeat 2–4 until green. If something stays red after 3 honest attempts, stop and give the cause and two options.

## 6. Report file
Write `mobileapp/docs/audits/audit-$ARGUMENTS.md`:
- the date and model;
- a table of sub-phase → items passed / fixed / open;
- the bugs fixed, with test names;
- the real command output;
- 📱 items the human still has to do.

## 7. Mark done
Only when everything is green **and** every 📱 item is ticked by the human. If not, list them under "Needs you" and do not mark the phase done.
- Tick the audit lines in TODO.md.
- In STATUS.md, set the phase to done with the audit date and add a log line.
- Commit `chore(mobile): audit $ARGUMENTS` with footer `Refs: $ARGUMENTS`.
- Tag `mobile-$ARGUMENTS-done` and push with tags.

## 8. Report
```
🏁 Mobile $ARGUMENTS audit: PASSED / NOT PASSED
☑️ <n> items; fixed <n>; open <n> (reasons)
🧪 <real output summary>
⚠️ Needs you: <📱 items, manual tests>
➡️ Next: /m-subphase <first ID of the next phase> (model from INSTRUCTIONS.md §2)
```
