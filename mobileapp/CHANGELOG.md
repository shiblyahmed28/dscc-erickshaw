# Changelog — mobile app

One entry per sub-phase: `[M1.2] YYYY-MM-DD`, then Added / Changed / Fixed / Gaps.

## [M2 audit] 2026-12-25
- **Fixed:** after filing a case the profile shows the new warning at once; Bangla digits in the character counters; space between the numbers on the home screen.
- **Checks:** `make mobile-check` 129 tests; all officer screens seen on the emulator. Report: `docs/audits/audit-M2.md`.

## [M2.2] 2026-12-25
- **Added (app):** officer home (scan button, today's numbers, recent scans and cases), search with recent searches, my cases by period with details and photos, tasks that open in the officer portal, the More page with language, server, sign-out and about.
- **Changed:** sign-out also wipes the recent searches; a scan or a filed case refreshes the home numbers.
- **Added (server):** `/mobile/dashboard/`, `/mobile/search/`, `/mobile/cases/` (list and one case), `/mobile/tasks/`, with tests in `backend/apps/mobile/tests/test_m22.py`. An NID is searched in the POST body only.
- **Fixed (also on the web):** a whole plate number in Bangla was not found by any search.
- **Gaps:** not tried on a real phone.

## [M2.1 closed] 2026-12-25
- The backend suite, `make lint` and `make mobile-check` (108 tests) are green. The phone check M2.1-6 waits for the human.

## [M2.1 check] 2026-12-21
- **Fixed:** a refused or failed camera on the file-case screen now shows a message; before, nothing happened.
- **Not yet verified:** `make test-be` in this check.

## [M2.1] 2026-12-09
- **Added:** file a case from a profile (offences, police division, place, note, up to three photos), the confirmation sheet and the case numbers; `/mobile/offences/`, `/mobile/cases/preview/`, `/mobile/cases/`; cases and unpaid fines on every profile.
- **Fixed (M1 audit):** the vehicle profile names the driver's licence number.
- **Gaps:** see `TODO.md` M2.1.
- **Not yet verified:** the full `make ci` and `make e2e` (stopped at the human's request).

## [M1.3] 2026-12-09
- **Added:** `GET /mobile/profile/<type>/<id>/` and `/mobile/files/<id>/`; the profile screen with warnings, sections, links, photo, pull to refresh and the case button.
- **Gaps:** see `TODO.md` M1.3.

## [M1.2] 2026-12-09
- **Added:** `POST /mobile/scan/`; the officer scan screen (camera, torch, typed token), the record header, recent scans, the camera-refused help.
- **Changed:** `can_scan` follows `profile.view_via_qr` (ADR-M22).
- **Gaps:** see `TODO.md` M1.2.

## [M1.1] 2026-12-09
- **Added:** sign-in for citizens and officers (Keycloak in the browser, PKCE), kept session, one shared refresh on 401, sign-out, the wrong-role screen, the signed-in name on both home screens, error texts by status.
- **Removed:** the placeholder sign-in screen and its "look around" button; the tests that used it now sign in through a fake.
- **Gaps:** see `TODO.md` M1.1.

## [M0.3] 2026-12-09
- **Added (server):** the Keycloak clients `officer-mobile` and `citizen-mobile`; `apps/mobile` with `health` and `me`; 403 `WRONG_APP_ROLE` for a crossed account; development-only `KEYCLOAK_EXTRA_ISSUERS`.
- **Changed:** the Wi-Fi steps of `LOCAL_TEST_MANUAL.md` §6.
- **Fixed:** nothing released before.
- **Gaps:** see `TODO.md` M0.3.

## [M0.2] 2026-12-09
- **Added:** the theme and shared widgets of `UI_GUIDE.md`; Noto Sans/Serif Bengali bundled; Bangla (default) and English texts; Bangla digits, lakh grouping, money and dates as on the web; the role chooser, both tab shells, settings and server settings with "Test connection"; the API client with the server's error shape; flavors `local` (HTTP allowed) and `live` (HTTPS only).
- **Changed:** `make mobile-run` and `mobile-apk-debug` build the `local` flavor (`FLAVOR=live` for the other).
- **Fixed:** the app had no internet permission outside debug builds (added).
- **Gaps:** see `TODO.md` M0.2.

## [M0.1] 2026-12-09
- **Added:** the Flutter project `dscc_erickshaw` (Android, application id `bd.gov.dscc.erickshaw`, label "DSCC ই-রিকশা"), the allowed packages, the folder tree of `STRUCTURE.md`, the green start screen with its widget tests, and `make mobile-get / mobile-check / mobile-run / mobile-apk-debug / mobile-devices / mobile-reverse / mobile-logs`.
- **Changed:** Material widgets come from `material_ui` (ADR-M11).
- **Fixed:** nothing.
- **Gaps:** see `TODO.md` M0.1; the phone check (M0.1-6) waits for the human.

## [pack-3] 2026-12-07
- One app for citizens and officers, built with Claude Code; 16 prompts M0.1–M6.1; UI mockup `docs/mockups/mobile-app-mockup.html`; `LOCAL_TEST_MANUAL.md`; commands `/m-where`, `/m-subphase`, `/m-check`, `/m-audit`. Replaces the earlier officer-only packs.
