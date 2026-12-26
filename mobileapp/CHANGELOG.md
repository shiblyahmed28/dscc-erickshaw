# Changelog — mobile app

One entry per sub-phase: `[M1.2] YYYY-MM-DD`, then Added / Changed / Fixed / Gaps.

## [Audits M3 to M7] 2026-12-26
- **Fixed:** the tab names on the Payments screen; an e-mail address keeps its digits in Bangla; single text fields have their own name for a screen reader and the step count is read in Bangla digits; the position without Google's "location accuracy"; the name of a saved paper; the phone's signs on the first page; space between cards.
- **Changed:** a pull to refresh that fails says why, on every page.
- **Fixed (server):** B-158 to B-160, see the root `CHANGELOG.md`.
- **Reports:** `docs/audits/audit-M3.md` to `audit-M7.md`. The citizen screens were walked on the emulator.

## [M7.1] 2026-12-26
- **Added (app):** "check plate and chip" on a vehicle's profile: the officer taps the plate and the chassis chip with the phone; the level reached and the reason of a mismatch in words; "file a case" there; a clear message without NFC and a button to its settings; a simulator in the `local` app.
- **Added (server):** `/mobile/vehicles/<id>/tags/` and `…/simulate/`; `check_tags` in the profile's actions.
- **Gaps:** no real chip was tapped (none exist yet); see `TODO.md` M7.1.

## [M6.1, prepared] 2026-12-26
- **Added:** `tool/live_check.sh` (read-only), `LIVE_TEST.md`, "Live server" in `README.md`, a test that the live app speaks HTTPS only.
- **Open:** the live server is older than the app (six addresses answer 404) and its clock is 30 seconds slow; the test itself waits for its upgrade.

## [M5.1] 2026-12-26
- **Added:** app icon and green splash with the DSCC logo; `make mobile-apk-local`, `mobile-apk-wifi IP=…` and `mobile-apk-live` (release APKs in `mobileapp/dist/`); release signing from a git-ignored key file, with the debug key as fallback; `DEMO.md`; install and signing steps in `README.md`.
- **Removed:** the unused text "coming soon".
- **Gaps:** the release key does not exist yet (the human makes it); see `TODO.md` M5.1.

## [M4.3] 2026-12-26
- **Added (app):** the tab "vehicles and licences": every e-rickshaw and licence with its state, papers, QR on the full screen and renewal when it is due; other services open in the portal; the last answer is kept on the phone and shown with a banner when there is no internet, until sign-out.
- **Added (server):** `GET /citizen/mine/`, `…/vehicles/<id>/<kind>/` and `…/licences/<id>/pdf/`; `renewal` in `GET /citizen/licences/`.
- **Changed:** the portal's pages of vehicles and licences open in the app; the tests of those taps moved with them. The driving licence screen of M4.2 names no outside agency (root ADR-X90 wins over the prompt).
- **Gaps:** see `TODO.md` M4.3.

## [M4.2] 2026-12-26
- **Added (app):** driving licence and garage or charging licence applications: what will come, the fee first where there is one, the parts and papers the server asks for, the phone's location for the premises, a last look, "submit"; the form opens from the application's page, also when it came back with a reason.
- **Added (server):** `GET /citizen/my-licence-forms/<id>/`; `licence` and `form` in `GET /citizen/my-applications/<id>/`.
- **Changed:** a licence application in a message or on the home screen opens in the app; three tests that expected the portal moved with it. The app asks for the location permission, only when "take my location" is tapped.
- **Gaps:** see `TODO.md` M4.2.

## [M4.1] 2026-12-26
- **Added (app):** the chooser of services; a new e-rickshaw registration in steps: owner, chassis or typed vehicle, garage and driver, battery, papers from the camera or the phone, a last look, "submit"; a draft goes on where it stopped.
- **Added (server):** `GET /citizen/my-applications/<id>/form/`.
- **Fixed (found by the new tests):** the battery card kept offering "save" after a save.
- **Gaps:** see `TODO.md` M4.1.

## [M3.3] 2026-12-26
- **Added (app):** the Payments tab (due, paid, fines); the pay screen with the amount as the server breaks it down and the ways to pay; waiting for the result and showing it; receipts and invoices as PDF.
- **Added (server):** `GET /citizen/my-payments/`, `…/bills/<id>/`, `…/<payment_no>/`, the PDFs, `/citizen/my-files/<id>/`, `/public/app/paid/`; `from_app` on the pay call.
- **Changed:** documents of an application are downloaded with the sign-in instead of opened by a link; a bill in the home list opens in the app (its test moved with it).
- **Gaps:** see `TODO.md` M3.3.

## [M3.2] 2026-12-26
- **Added (app):** the Applications tab with under way / finished / all; the application page with the next step, the steps, documents and events; answering a question with files, adding documents and submitting again, withdrawing with a reason, booking an inspection time or proposing dates, cancelling a booking.
- **Added (server):** `GET /citizen/my-applications/`, `…/<id>/` and `…/<id>/booking/`.
- **Changed:** an application in the home list or in a message opens in the app, not in the browser; the tests of those two taps moved with it.
- **Gaps:** see `TODO.md` M3.2.

## [M3.1] 2026-12-25
- **Added (app):** sign-up with a code by SMS or email in three steps; the citizen's home with "আপনার করণীয়", running applications and the hotline; the bell and the notifications; the profile with "add the other contact"; "forgot password".
- **Added (server):** `GET /citizen/home/`; `GET /public/citizen/code/` (code and password rules).
- **Changed:** the profile tab shows language, server and sign-out directly (ADR-M38).
- **Fixed (found by the new tests):** "send again" left the old code in the boxes.
- **Gaps:** see `TODO.md` M3.1.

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
