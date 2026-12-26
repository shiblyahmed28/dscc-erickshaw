# STATUS — DSCC e-rickshaw mobile app

## Now

| | |
| --- | --- |
| Phase | all built and audited |
| Next sub-phase | none; the 📱 checks of the human |
| Progress | **17 of 17 built**; M6.1 is only prepared: the live test is parked with the live server (the human, 2026-12-26). M0–M7 audited |
| Last commit | `feat(mobile): release builds, live check, plate and chip taps` |
| Starts after | Revision X Phase 9 (tag `revision-X`) |
| In progress | – |

## What works today (checked 2026-12-26: `flutter analyze` clean, 275 tests; officer and citizen screens seen on the emulator)

| Area | Built | Not built yet |
| --- | --- | --- |
| Both roles | Theme, Bangla and English, server settings (`local` and `live` flavors), sign-in through Keycloak, session, sign-out, wrong-role screen | — |
| Officer | QR scan and typed token, recent scans, vehicle/owner/driver profiles with photos, offences and filing a case with photos (M2.1), home, search, my cases, tasks (M2.2), plate and chassis chip by NFC or simulator (M7.1) | a real chip (hardware) |
| Citizen | Sign-in, sign-up with a code, home with আপনার করণীয়, notifications, profile and contacts (M3.1); applications, tracker, answers, booking (M3.2); payments, fines, receipts (M3.3); e-rickshaw registration (M4.1); driving, garage and charging applications (M4.2); vehicles, licences, QR, renewals and other services (M4.3) | — |
| Release | APKs `local`, `wifi`, `live` with a debug key (M5.1); live check script (M6.1) | the release key (the human); the live test (parked) |
| Server side (`backend/apps/mobile/`) | `/mobile/health/`, `/me/`, `/scan/`, `/profile/…`, `/files/…`, offences and case filing, `/dashboard/`, `/search/`, `/cases/`, `/tasks/`, `/vehicles/<id>/tags/` | `/citizen/home/`, `/citizen/my-applications/`, `/citizen/my-payments/`, `/citizen/my-licence-forms/` and the sign-up settings are in `apps/citizen` and `apps/iam`; the rest of the citizen API is the web's |

## Standing instruction (the human, 2026-12-09)

Build every sub-phase from M0.1 to M6.1 in one run: after a phase, audit it and start the next without asking. Use best judgement for decisions and record them in `DECISIONS.md`; keep `TODO.md`, `STATUS.md` and `CHANGELOG.md` current; commit in every phase. The web server to sync with is `https://spectrumbd.net/erickshaw/` (the demonstration VM, `DEPLOY.md`). 📱 items stay open for the human.

## Phases

| Phase | Sub-phases | Status | Audit |
| --- | --- | --- | --- |
| M0 Setup | M0.1, M0.2, M0.3 | audited 2026-12-09 (`docs/audits/audit-M0.md`); waiting for the 📱 items | — |
| M1 Login and officer scan | M1.1, M1.2, M1.3 | audited 2026-12-09 (`docs/audits/audit-M1.md`); waiting for the 📱 items | — |
| M2 Officer work | M2.1, M2.2 | built, audited; waiting for the 📱 items | 2026-12-25 |
| M3 Citizen basics | M3.1, M3.2, M3.3 | built, audited; waiting for the 📱 items | 2026-12-26 |
| M4 Citizen applications | M4.1, M4.2, M4.3 | built, audited; waiting for the 📱 items | 2026-12-26 |
| M5 Release and local test | M5.1 | built, audited; waiting for the release key and the 📱 items | 2026-12-26 |
| M6 Live server | M6.1 | built, audited; parked with the live server | 2026-12-26 |
| M7 Secure tags | M7.1 | built, audited; a real chip waits for the hardware | 2026-12-26 |

## Tools (filled in M0.1)

| Tool | Version |
| --- | --- |
| Flutter / Dart | 3.50.2 (stable, snap) / 3.14.2 |
| Android SDK / adb | SDK 36.0.0, platform android-37.0, build-tools 36.0.0 / adb 37.0.3 (not on PATH: `~/Android/Sdk/platform-tools/adb`) |
| Java | Flutter builds with Android Studio's JDK 25.0.4; system `java` is 17.0.21 |
| Test device(s) | emulator `Medium_Phone_API_37.0`; no phone tried yet |

## Session log (newest first)

- 2026-12-26 — Phases M3 to M7 audited after a walk of the citizen screens on the emulator: 9 faults of the app and 3 of the server fixed with tests.
- 2026-12-26 — M7.1 built: taps of plate and chassis chip, `/mobile/vehicles/<id>/tags/`, the simulator; M5.1 built and M6.1 prepared; `flutter test` 271.
- 2026-12-26 — M4.3 built: `GET /citizen/mine/` and the papers, the tab "vehicles and licences", QR, renewals, a copy for no internet; `flutter test` 258.
- 2026-12-26 — M4.2 built: `GET /citizen/my-licence-forms/<id>/`, one form screen for driving, garage and charging, the phone's location; `flutter test` 246.
- 2026-12-26 — M4.1 built: `GET /citizen/my-applications/<id>/form/`, the chooser and the registration form in steps; `flutter test` 225.
- 2026-12-26 — M3.3 built: `GET /citizen/my-payments/…`, the Payments tab, the pay screen, PDFs; `flutter test` 190.
- 2026-12-26 — M3.2 built: `GET /citizen/my-applications/…`, the list, the application page and every action on it; `flutter test` 173.
- 2026-12-26 — M3.1 built beside the web test round: `GET /citizen/home/`, sign-up, home, notifications, profile; `flutter test` 153.
- 2026-12-25 — Phase M2 audited: 3 small faults fixed, walked on the emulator, `make mobile-check` 129.
- 2026-12-25 — M2.1 closed (backend suite and lint green on `4244064`, `make mobile-check` 108). M2.2 started beside the X11 browser runs: app side built (126 tests), then the server part; `make ci` and `make mobile-check` green. M2.2 built.
- 2026-12-10 — Phase M7 (M7.1) added to the trackers; the new order with the web track is `../docs/prompts/NEXT_ORDER.md`. No code.
- 2026-12-10 — Checked from the web side: the app is on `master` in `mobileapp/` (not on a branch named `mobile`; `origin/mobile` stops at X10.4, `origin/mobileapp` holds one docs commit that says to build on that branch and was **not** merged, ADR-M11 on `master` is a different decision). `make mobile-check` green (107 tests). Status tables above refreshed. Nothing else changed.
- 2026-12-09 — Stopped at the human's request. M2.1 committed with targeted tests only; the full gate was interrupted (2111 passed, 1 error in an old person test that passes alone). M2.2 server drafts saved in `docs/drafts/M2.2/`.
- 2026-12-09 — The live server (`https://spectrumbd.net/erickshaw/`) was upgraded to `b38798a` (M0.3–M1.3) so the human can sign in from a phone; backup on the server `backups/vm/20261209_092540`. Test APK: `mobileapp/dist/dscc-erickshaw-live-m1.apk` (git-ignored). Checked: health, the app clients' settings, the app opening the live sign-in page. Signing in on live is the human's check.
- 2026-12-09 — M2.1 built: offences, case preview and filing with photos, once per key; profiles show the cases and unpaid fines. M1 audited (driver licence row added, API format corrected).
- 2026-12-09 — M1.3 built: `GET /mobile/profile/…` and `/mobile/files/…`, the generic profile screen; seen on the emulator with real data. Committed with M1.2.
- 2026-12-09 — M1.2 built: `POST /mobile/scan/`, the scan screen, typed token, camera-refused path, recent scans; officer sign-in with the authenticator and a plate lookup seen on the emulator.
- 2026-12-09 — M1.1 built: sign-in, session, sign-out, wrong-role screen; `make mobile-check` 87 tests; real citizen sign-in seen on the emulator. M0 audited.
- 2026-12-09 — M0.3 built: Keycloak clients `officer-mobile` and `citizen-mobile`, `/mobile/health/` and `/mobile/me/`, `WRONG_APP_ROLE`; `make ci` green (3710 backend, 93.69 %; 860 web), `make e2e` 76 passed.
- 2026-12-09 — M0.2 built: theme and widgets, bundled Bangla fonts, bn/en texts, both shells, server settings with a connection test, `local` and `live` flavors; `make mobile-check` green (58 tests), both APKs built. The live server answered the test (no app service yet).
- 2026-12-09 — M0.1 built: the empty app, the folders, seven `make mobile-*` targets; `make mobile-check` green (2 tests), debug APK built, app seen on the emulator.
- 2026-12-07 — pack installed; nothing built.
