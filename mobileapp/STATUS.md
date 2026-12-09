# STATUS — DSCC e-rickshaw mobile app

## Now

| | |
| --- | --- |
| Phase | M2 Officer work |
| Next sub-phase | M2.1: finish the full gate; then M2.2 — Officer: home, search, my cases, tasks |
| Progress | 6/16 done; M2.1 built, gate not finished |
| Last commit | `feat(mobile): officer files a case (gate not finished)` (M2.1) |
| Starts after | Revision X Phase 9 (tag `revision-X`) |
| In progress | M2.1: `make ci` and `make e2e` still to pass. How to resume: `INSTRUCTIONS.md` §0 |

## Standing instruction (the human, 2026-12-09)

Build every sub-phase from M0.1 to M6.1 in one run: after a phase, audit it and start the next without asking. Use best judgement for decisions and record them in `DECISIONS.md`; keep `TODO.md`, `STATUS.md` and `CHANGELOG.md` current; commit in every phase. The web server to sync with is `https://spectrumbd.net/erickshaw/` (the demonstration VM, `DEPLOY.md`). 📱 items stay open for the human.

## Phases

| Phase | Sub-phases | Status | Audit |
| --- | --- | --- | --- |
| M0 Setup | M0.1, M0.2, M0.3 | audited 2026-12-09 (`docs/audits/audit-M0.md`); waiting for the 📱 items | — |
| M1 Login and officer scan | M1.1, M1.2, M1.3 | audited 2026-12-09 (`docs/audits/audit-M1.md`); waiting for the 📱 items | — |
| M2 Officer work | M2.1, M2.2 | in progress (M2.1 built, gate not finished) | — |
| M3 Citizen basics | M3.1, M3.2, M3.3 | not started | — |
| M4 Citizen applications | M4.1, M4.2, M4.3 | not started | — |
| M5 Release and local test | M5.1 | not started | — |
| M6 Live server | M6.1 | not started | — |

## Tools (filled in M0.1)

| Tool | Version |
| --- | --- |
| Flutter / Dart | 3.50.2 (stable, snap) / 3.14.2 |
| Android SDK / adb | SDK 36.0.0, platform android-37.0, build-tools 36.0.0 / adb 37.0.3 (not on PATH: `~/Android/Sdk/platform-tools/adb`) |
| Java | Flutter builds with Android Studio's JDK 25.0.4; system `java` is 17.0.21 |
| Test device(s) | emulator `Medium_Phone_API_37.0`; no phone tried yet |

## Session log (newest first)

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
