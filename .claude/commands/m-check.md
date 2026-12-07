---
description: Mobile app — independent check of a built sub-phase (check → test → fix → verify again)
argument-hint: <sub-phase ID>
---

# Independent check of mobile sub-phase $ARGUMENTS

You did not build this. Do not trust the earlier report; check the real code. If `$ARGUMENTS` is empty, take the latest `[x]` sub-phase in `mobileapp/TODO.md` whose "checked by" is `–`.

## 1. Load
- `git pull --ff-only`.
- Read `mobileapp/AGENTS.md`, the prompt `mobileapp/docs/prompts/$ARGUMENTS-*.md` and the `$ARGUMENTS` part of TODO.md.
- Run `git log --oneline --grep "Refs: $ARGUMENTS"` and `git show --stat <commits>`.

## 2. Check item by item
For each Acceptance item, write `✅ evidence`, `❌ problem` or `📱 code ok, waiting for human`.

Then check:
- **Scope:** nothing from "Not in this sub-phase" was built, and nothing unrelated changed.
- **Rules (`mobileapp/AGENTS.md`):**
  - no fees, rules or permission lists in Dart;
  - texts in both ARB files;
  - theme only from `lib/core/theme/`;
  - no dio calls in screens;
  - no secrets, NIDs or mobile numbers logged;
  - no NID in a URL;
  - only allowed packages;
  - the `live` flavor is HTTPS only.
- **Look:** compare the built screens (widget test screenshots or code) with the mockup screens the prompt names. Note real differences.
- **Tests:** every listed test exists and asserts behaviour, not just that something renders.

## 3. Test
Run the prompt's Verify commands.

## 4. Fix
Fix every ❌ and every failure. Each bug fix gets a test that fails without it. Add no new features.

## 5. Verify again
Repeat 2–4 until clean.

## 6. Record and commit
- In TODO.md, write "checked by: <model> <date>", tick what passes, and list the bugs fixed and any open gaps.
- Add CHANGELOG "Fixed" lines.
- If code changed, commit `fix(mobile): check $ARGUMENTS — <summary>` with footer `Refs: $ARGUMENTS`, then push.

## 7. Report
```
🔎 Checked: $ARGUMENTS
☑️ <passed>/<total>; fixed: …; open: … (reason)
🧪 <real output summary>
➡️ Next: <command and model from /m-where logic>
```
