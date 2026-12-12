# AGENTS.md — rules for Claude Code building the DSCC Ride app

**DSCC Ride (ই-রিকশা যাত্রা)** is a separate Flutter app (Android and iOS) for **riders**, who hire a licensed e-rickshaw at the DSCC fare, and **drivers**, who take those hires. It is a **client of the server**: fares, rules, statuses and allowed actions come from `/api/v1/ride/**` and the ride WebSocket. The product is described in `docs/RIDE_SPEC.md`; read it once in full, and read the sections each prompt names every time.

Read this file at the start of every task, then `STATUS.md` and the current part of `TODO.md`. The root `AGENTS.md` rules apply when a sub-phase touches the backend.

## 1. Golden rules
1. **The server decides.** The app never computes a fare, a fee or a permission. It shows what the server sends.
2. **One sub-phase at a time.** The prompt in `docs/prompts/` is the task. Its "Not in this sub-phase" list is forbidden.
3. **Look and feel follow `docs/mockups/ride-app-mockup.html`** and §11.1 of the spec. Differences need an entry in `DECISIONS.md`.
4. **Wording:** this is hiring an e-rickshaw, like a taxi; never "ride-sharing" or "pool". Never name another company's app in code, texts or docs.
5. **Never claim something works without running it.** Paste real command output. If something was not run, say "not run".
6. **Never weaken, skip or delete a test, lint rule or check.**
7. **Stop and ask** (one short question) only when the prompt is unclear, a secret is needed, an action is destructive, or something stays red after 3 honest attempts.

## 2. Git
- Work on `master` (or on the `rideapp` worktree branch if the human says so). Never force-push, never rewrite history.
- One commit per sub-phase: `feat(rideapp): …` or `fix(rideapp): …`, footer `Refs: RD2.x`. Push.
- Never commit `.env`, keystores (`*.jks`), `android/key.properties`, `google-services.json`, `GoogleService-Info.plist`, tokens or passwords.

## 3. Where code goes
- App: `rideapp/` only:
  - `lib/core/` (api, auth, realtime, location, theme, widgets, l10n, router);
  - `lib/features/common/`, `lib/features/rider/<area>/`, `lib/features/driver/<area>/`.
- Backend changes only if a prompt says "backend", and only in `backend/apps/ride*`, with tests.
- Never touch `mobileapp/`, `frontend/` or the homepage.

## 4. Flutter style
- **State:** Riverpod (`Notifier`, `AsyncNotifier`). No code generation; write `fromJson` by hand.
- **Navigation:** `go_router`. **HTTP:** `dio`, only through `lib/core/api/api_client.dart`. **Realtime:** `lib/core/realtime/ride_socket.dart` (WebSocket with reconnect and REST polling fallback).
- Screens call controllers, controllers call repositories, repositories call the ApiClient or the socket.
- Colours, spacing and type only from `lib/core/theme/`; shared widgets only from `lib/core/widgets/`.
- `dart format`; `flutter analyze` with **no issues**; no `print`.

## 5. Allowed packages
`flutter_riverpod`, `go_router`, `dio`, `flutter_secure_storage`, `shared_preferences`, `flutter_map`, `latlong2`, `geolocator`, `web_socket_channel`, `url_launcher`, `share_plus`, `intl`, `flutter_localizations` (SDK), `audioplayers` (offer sound), `vibration`, `package_info_plus`, `device_info_plus`, `connectivity_plus`.
- Push (RD2.5 only): `firebase_core`, `firebase_messaging`, `flutter_local_notifications`.
- Release (RD2.6 only): `flutter_launcher_icons`, `flutter_native_splash`.
- Dev: `flutter_lints`, `mocktail`.
- Add packages with `flutter pub add`, never by typing versions. Anything else: ask first.

## 6. Texts
- Every visible text is in `lib/l10n/app_bn.arb` and `app_en.arb`; Bangla is the default.
- Short, polite, plain Bangla for readers with little schooling. Icons always have words.
- Bangla digits in Bangla mode. Money: `৳ ৬০` in Bangla, `Tk 60` in English.

## 7. Data and safety
- Ride tokens: the refresh token in `flutter_secure_storage`, the access token in memory. Never log tokens, codes, PINs, mobile numbers, licence numbers or coordinates.
- Mobile and licence numbers only in POST bodies.
- Location:
  - riders: "while using" only;
  - drivers: background only while online, with the foreground notification, and a Bangla explanation screen before the system permission dialog.
- Plain HTTP only in the `local` flavor; `live` is HTTPS with normal certificate checks.

## 8. Tests
- Every repository and controller has unit tests with fakes (`mocktail`).
- Every screen has a widget test, including a **360×640 overflow check** and a **text scale 2.0 check**.
- The socket has tests for reconnect and the polling fallback.
- Backend: pytest.
- Commands: `make ride-check` (`flutter analyze` + `flutter test` in `rideapp/`), `make test-be`, `make lint`.

## 9. Work loop (`/r-subphase`, `/r-check`, `/r-audit`)
1. **Build:** read, plan in 15 lines or fewer, build in steps, test after each.
2. **Check against the prompt:** mark each acceptance item ✅ with evidence, ❌ with the problem, or 📱 (code ok, waiting for a phone test by the human).
3. **Test:** run the Verify commands.
4. **Fix:** fix every ❌, with a regression test for each bug.
5. **Verify again** until all are green.
6. **Record:** `TODO.md`, `STATUS.md`, `CHANGELOG.md`, `DECISIONS.md`.
7. **Commit and push.**

## 10. Report format
```
✅ Completed: <ID> — <title>
➡️ Next: <ID>
🧪 Verify: <real output summary>
☑️ Checklist: <passed IDs> / <failed IDs and why>
⚠️ Needs you: <phone test steps; questions>
```
