---
description: Ride app — audit a whole phase (all sub-phases vs prompts, all tests, fix until green, mark done)
argument-hint: <phase: RD2>
---

# Ride app phase audit $ARGUMENTS

If `$ARGUMENTS` is empty, take the first phase in `rideapp/STATUS.md` whose sub-phases are all `[x]` and that has no audit.

## 1. Pre-check
Run `git pull --ff-only`. Every sub-phase of the phase must be `[x]` in TODO.md; otherwise stop and name it.

## 2. Each sub-phase, in order
- Read its prompt.
- Check every Acceptance item against the code, as `/r-check` does.
- Check that nothing from its "Not in this sub-phase" list was built.

## 3. Across the phase
- **Routes:** every rider and driver screen in `rideapp/docs/RIDE_SPEC.md` §11.1 exists and works.
- **Texts:** `app_bn.arb` and `app_en.arb` have the same keys.
- **API:** every endpoint the app calls is in `docs/API.md` (Ride) and has backend tests.
- **Logs:** `grep -rn "print(" rideapp/lib` is empty, and there are no tokens in logs.
- **Look:** the screens match the mockup.
- **Phase RD2:**
  - the integration test rider + driver journey (fake server) passes;
  - the wording rule holds: `grep -rniE "ride.?shar|carpool|pooling|uber" rideapp/lib rideapp/store` finds nothing;
  - 360×640 and text-scale-2.0 tests exist for every screen.

## 4. Full tests
```bash
make ride-check
make test-be
make lint
make ride-release-android
```

## 5. Fix and repeat
Fix every ❌, gap and failure, with a regression test for each bug. Repeat 2–4 until green. If something stays red after 3 honest attempts, stop and give the cause and two options.

## 6. Report file
Write `rideapp/docs/audits/audit-$ARGUMENTS.md`:
- the date and model;
- a table of sub-phase → items passed / fixed / open;
- the bugs fixed, with test names;
- the real command output;
- 📱 items the human still has to do.

## 7. Mark done
Only when everything is green **and** every 📱 item is ticked by the human. If not, list them under "Needs you" and do not mark the phase done.
- Tick the audit lines in TODO.md.
- In STATUS.md, set the phase to done with the audit date and add a log line.
- Commit `chore(rideapp): audit $ARGUMENTS` with footer `Refs: $ARGUMENTS`.
- Tag `ride-$ARGUMENTS-done` and push with tags.

## 8. Report
```
🏁 Ride app $ARGUMENTS audit: PASSED / NOT PASSED
☑️ <n> items; fixed <n>; open <n> (reasons)
🧪 <real output summary>
⚠️ Needs you: <📱 items, manual tests>
➡️ Next: /r-subphase <first ID of the next phase> (model from README.md (Build order))
```
