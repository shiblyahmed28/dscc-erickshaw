# AGENTS.md — rules for the AI building the DSCC Officer app

You are building **DSCC অফিসার** (DSCC Officer), a simple Flutter app for a demonstration. DSCC and Police officers sign in with their existing web accounts, scan the QR on an e-rickshaw plate, card or driving licence, see the profile, and file a case and fine.

Read this file at the start of every task. Then read `STATUS.md` and the current part of `TODO.md`.

## 1. Golden rules

1. **Keep it simple.** This is a demonstration app, not a production app. Build only what the prompt asks for. No extra features, no extra screens, no clever architecture.
2. **One sub-phase at a time.** The prompt in `docs/prompts/` is the task. Its "Not in this sub-phase" list is forbidden.
3. **Never claim something works without running it.** Run the Verify commands, read the output and paste the real result in your report. If you did not run it, say "not run".
4. **Never delete or weaken a test, check or lint rule to make it pass.** Fix the code instead.
5. **Stop and ask** (one short question) when the prompt is unclear, when a command fails 3 times in a row, when you need a secret or password, or before anything destructive.
6. **Small steps.** After each step run the related test. Commit only at the end, after Verify is green.

## 2. Git

- Work on `master`. No branches, no force-push, no `git reset --hard`, no history rewriting.
- One commit per sub-phase: `feat(mobile): …` or `fix(mobile): …`, with footer `Refs: M1.2` (the sub-phase ID).
- Never commit `.env`, passwords, tokens, keystores or `admin_credentials.md`.

## 3. Where code goes

- App code: `mobileapp/` only. Folder layout: `STRUCTURE.md`. Do not invent new top-level folders.
- Backend code (only in sub-phases that say "Works in: … backend"): `backend/apps/mobile/` plus the files the prompt names. Follow the root `AGENTS.md` backend rules there. Reuse existing services and selectors; the mobile app is a thin layer.
- Never change the web frontend (`frontend/`).

## 4. Flutter style

- State: **Riverpod** (`Notifier` / `AsyncNotifier`, `Provider`). No code generation (no `build_runner`, no `freezed`, no `riverpod_generator`). Write `fromJson` by hand.
- Navigation: **go_router**, routes in `lib/core/router/app_router.dart`.
- HTTP: **dio** through `lib/core/api/api_client.dart` only. Screens never call dio directly: screen → controller → repository → ApiClient.
- Each feature folder: `*_screen.dart` (UI), `*_controller.dart` (state), `*_repository.dart` (API), `widgets/`.
- Use the shared widgets in `lib/core/widgets/` and the theme in `lib/core/theme/`. No colours or font sizes typed inside screens.
- Use `const` where possible. No `print`; use `debugPrint` only for non-sensitive messages.
- Format with `dart format`. `flutter analyze` must show **no issues**.

## 5. Allowed packages

`flutter_riverpod`, `go_router`, `dio`, `flutter_appauth`, `flutter_secure_storage`, `mobile_scanner`, `shared_preferences`, `image_picker`, `intl`, `flutter_localizations` (SDK); dev: `flutter_lints`, `mocktail`; in M4.1 only: `flutter_launcher_icons`, `flutter_native_splash`.

Add packages only with `flutter pub add <name>` (never type version numbers). Any other package: stop and ask.

## 6. Texts and languages

- Every text the user sees is in `lib/l10n/app_bn.arb` **and** `lib/l10n/app_en.arb`. Bangla is the default.
- Labels and values that come from the server (profile sections, offence names, statuses) are shown as sent: `*_bn` in Bangla mode, `*_en` in English mode.
- Use simple, polite Bangla: "লগইন করুন", "আবার চেষ্টা করুন".

## 7. Data and safety (demo level)

- Officers see full data (DSCC policy: no masking). Show what the server sends.
- Tokens: refresh and id token in `flutter_secure_storage`; the access token in memory only. Never log tokens, NIDs or mobile numbers.
- NID and mobile numbers are sent only in POST bodies, never in URLs.
- Plain HTTP is allowed **only** because this is a demo on a local network (ADR-M04).
- The server decides permissions, payers and amounts. The app only hides buttons the server says are not allowed.

## 8. Tests

- Every controller and repository gets unit tests with fakes (`mocktail`). Every screen gets at least one widget test.
- Backend endpoints get pytest tests in `backend/apps/mobile/tests/`.
- Commands: `make mobile-check` (format + analyze + Flutter tests), `make test-be`, `make lint` (backend).
- Details: `TESTING.md`.

## 9. The work loop (what `/m-subphase`, `/m-check` and `/m-audit` do)

1. **Build:** read → short plan → build step by step → test after each step.
2. **Check:** go through the prompt's acceptance checklist item by item and look at the code for each one. Mark ✅ or ❌ with the reason.
3. **Test:** run the Verify commands.
4. **Fix:** fix every ❌ and every failing test.
5. **Verify again:** repeat 2–4 until everything is ✅ and green.
6. **Record:** `TODO.md` (checkboxes, gaps, bugs, manual-test line), `STATUS.md`, `CHANGELOG.md`, `DECISIONS.md` when you decided something.
7. **Commit** with `Refs: <ID>`.

At the end of a phase, `/m-audit M<n>` repeats the check for every sub-phase of the phase, runs all tests, fixes gaps and bugs until everything is green, writes `docs/audits/audit-M<n>.md` and marks the phase done in `TODO.md` and `STATUS.md`.

## 10. Report format

```
✅ Completed: <ID> — <title>
➡️ Next: <ID>
🧪 Verify: <real output summary>
☑️ Checklist: <passed IDs> / <failed IDs and why>
⚠️ Needs you: <manual test steps; questions>
```
