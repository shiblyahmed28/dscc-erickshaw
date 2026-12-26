# AGENTS.md — rules for Claude Code building the DSCC e-rickshaw mobile app

**DSCC ই-রিকশা** is one Android app for **citizens** (owners, drivers, garage and factory applicants) and **officers** (DSCC, Police, committee). It is a **client of the web application**. It keeps no business data of its own: every screen calls the server's API, and the same accounts work in the app and on the web.

Read this file at the start of every task, then `STATUS.md` and the current part of `TODO.md`. The root `AGENTS.md` rules also apply when a sub-phase changes the backend.

## 1. Golden rules

1. **The server decides.** Fees, amounts, statuses, next steps, allowed actions, permissions, payers and labels all come from the API. Dart code never contains a fee, a rule or a list of who may do what.
2. **One sub-phase at a time.** The prompt in `docs/prompts/` is the task. Its "Not in this sub-phase" list is forbidden.
3. **Look and feel follow `docs/mockups/mobile-app-mockup.html`** and `UI_GUIDE.md`. Differences need an ADR.
4. **Never claim something works without running it.** Paste real command output. If something was not run, say "not run".
5. **Never weaken, skip or delete a test, lint rule or check.**
6. **Stop and ask** (one short question) only when the prompt is unclear, you need a secret, an action is destructive, or something stays red after 3 honest attempts.

## 2. Git

- Work on `master`. Never force-push, never branch, never rewrite history.
- One commit per sub-phase: `feat(mobile): …` or `fix(mobile): …`, footer `Refs: M1.2`. Push.
- Never commit `.env`, passwords, tokens, keystores (`*.jks`), `android/key.properties`, or `admin_credentials.md`.

## 3. Where code goes

- App: `mobileapp/` only, in the layout from `STRUCTURE.md`.
- Backend (only in sub-phases marked "backend"):
  - officer endpoints in `backend/apps/mobile/`;
  - a missing citizen endpoint in `backend/apps/citizen/`, the smallest possible, with tests.
  - Reuse existing services and selectors.
- Never change the web frontend (`frontend/`) or the homepage.

## 4. Flutter style

- **State:** Riverpod (`Notifier`, `AsyncNotifier`). No code generation; write `fromJson` by hand.
- **Navigation:** `go_router` (`lib/core/router/app_router.dart`).
- **HTTP:** `dio`, only through `lib/core/api/api_client.dart`. A screen calls its controller, the controller calls a repository, and the repository calls ApiClient.
- **Features:** `lib/features/citizen/<area>/`, `lib/features/officer/<area>/`, shared code in `lib/core/`.
- **Styling:** colours, spacing and type only from `lib/core/theme/`. Shared widgets only from `lib/core/widgets/`.
- `dart format`; `flutter analyze` must report **no issues**. No `print`.

## 5. Allowed packages

`flutter_riverpod`, `go_router`, `dio`, `flutter_appauth`, `flutter_secure_storage`, `mobile_scanner`, `shared_preferences`, `image_picker`, `file_picker`, `url_launcher`, `path_provider`, `open_filex`, `geolocator`, `intl`, `flutter_localizations` (SDK).

- Dev packages: `flutter_lints`, `mocktail`.
- In M5.1 only: `flutter_launcher_icons`, `flutter_native_splash`.
- From M7.1: `nfc_manager`.
- Add packages with `flutter pub add` and never type versions by hand. Any other package: ask first.

## 6. Texts

- Every visible text lives in both `lib/l10n/app_bn.arb` and `app_en.arb`. Bangla is the default.
- Server labels come in `*_bn` and `*_en` fields; show the one for the current language.
- Numbers the app formats itself use Bangla digits in Bangla mode. Money: `৳ ১,১৫০` in Bangla, `Tk 1,150` in English.
- Short, polite, plain Bangla, for readers with little schooling.

## 7. Data and safety

- **Citizens** see only their own records; the server enforces this. **Officers** see full data (DSCC policy: no masking).
- **Tokens:** refresh and id tokens go in `flutter_secure_storage`; the access token stays in memory. Never log tokens, codes, passwords, NIDs or mobile numbers.
- **NIDs and mobile numbers** go only in POST bodies, never in URLs.
- **Plain HTTP** only in the `local` flavor. The `live` flavor is HTTPS with normal certificate checks.
- **Payments** go through the server's flow. The app never computes or changes an amount.

## 8. Tests

- Every repository and controller has unit tests with fakes (`mocktail`). Every screen has a widget test, including a 360×640 overflow check.
- Backend endpoints get pytest tests.
- Commands: `make mobile-check`, `make test-be`, `make lint`. Details in `TESTING.md`.

## 9. The work loop (`/m-subphase`, `/m-check`, `/m-audit`)

1. **Build:** read, write a short plan, build step by step, test after each step.
2. **Check against the prompt:** go through every acceptance item and mark it ✅ with evidence or ❌ with the problem.
3. **Test:** run the Verify commands.
4. **Fix:** fix every ❌ and every failure.
5. **Verify again:** repeat 2–4 until all green.
6. **Record:** update `TODO.md`, `STATUS.md`, `CHANGELOG.md`, `DECISIONS.md` and `API.md`.
7. **Commit and push.**

`/m-check <ID>` is an independent check in a new session. `/m-audit M<n>` audits a whole phase, fixes everything until green, writes `docs/audits/audit-M<n>.md`, and marks the phase done.

## 10. Report format

```
✅ Completed: <ID> — <title>
➡️ Next: <ID>
🧪 Verify: <real output summary>
☑️ Checklist: <passed IDs> / <failed IDs and why>
⚠️ Needs you: <manual test steps; questions>
```
