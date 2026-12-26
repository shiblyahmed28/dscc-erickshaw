# TODO — DSCC e-rickshaw mobile app (citizens and officers)

The memory of this project. Every sub-phase: tick checklist items that pass (`- [x]`), fill Gaps, Bugs and Manual test. A sub-phase line is `[x]` only when every non-📱 item is ticked (📱 items are ticked by the human). A phase is done only after `/m-audit` passes.

Legend: `[ ]` not started · `[~]` in progress · `[x]` done · `[!]` blocked

**Current sub-phase:** none; every sub-phase is built. The audits of M3 to M7 are written. Left: the 📱 items (the human). M6.1 is parked with the live server.

## Phase M0 Setup

### [x] M0.1 — Tools check and the empty Flutter app (Sonnet 5.5)

Prompt: `docs/prompts/M0.1-tools-and-empty-app.md`

- [x] **M0.1-1** Tool versions recorded in STATUS.md.
- [x] **M0.1-2** Flutter project `dscc_erickshaw`, org `bd.gov.dscc`; docs not deleted.
- [x] **M0.1-3** All packages added with `flutter pub add`.
- [x] **M0.1-4** Folders from STRUCTURE.md exist.
- [x] **M0.1-5** `make mobile-check` passes; `make mobile-apk-debug` produces an APK.
- [ ] **M0.1-6** 📱 The app opens on the emulator or a phone and shows the green screen.
- [x] **M0.1-7** Make targets for devices, reverse and logs work.

- **Built / checked by:** Claude Sonnet 5.5, 2026-12-09 / not yet (checked by `/m-audit M0`)
- **Gaps:** the app name is a Dart constant until M0.2 adds the ARB files; `geolocator` (AGENTS §5, not in this prompt's list) is added when a sub-phase needs it; `make mobile-run` was not run on its own (the APK was installed and started with adb); root `make ci` runs with M0.3, the first backend change.
- **Bugs found / fixed / open:** none
- **Manual test:** M0.1-6 seen by Claude on the emulator `Medium_Phone_API_37.0` (Android 17, headless): green screen with the name, no errors in the log. **Waiting for the human** to confirm on a phone (`LOCAL_TEST_MANUAL.md` §5).

### [x] M0.2 — Theme, Bangla and English, app shell, server settings (Sonnet 5.5)

Prompt: `docs/prompts/M0.2-theme-languages-shell.md`

- [x] **M0.2-1** Fonts bundled; Bangla renders correctly; no Google Fonts at runtime.
- [x] **M0.2-2** Colours and components match the mockup.
- [x] **M0.2-3** All visible texts in both ARB files; Bangla default; English switch remembered.
- [x] **M0.2-4** Citizen and officer shells with the right tabs; officer has the gold centre scan button.
- [x] **M0.2-5** Server settings presets; values saved; Test connection shows a clear result.
- [x] **M0.2-6** Flavors `local` (HTTP allowed) and `live` (HTTPS only) build and run.
- [ ] **M0.2-7** 📱 Screens look right on a 360×640 phone with large system font.
- [x] **M0.2-8** `make mobile-check` passes.

- **Built / checked by:** Claude Sonnet 5.5, 2026-12-09 / not yet (checked by `/m-audit M0`)
- **Gaps:** sign-in and sign-up are placeholders (M1.1, M3.1), with a "look around" button that M1.1 removes; the Android launch screen is still white until M5.1; dark theme later.
- **Bugs found / fixed / open:** none open
- **Manual test:** seen by Claude on the emulator (role chooser; server settings and officer tabs at 360×640 with large text; the `live` build's server screen). **Waiting for the human** to check on a phone (M0.2-7).

### [x] M0.3 — Backend: two mobile Keycloak clients and the `/mobile` API base (Opus 5.5)

Prompt: `docs/prompts/M0.3-backend-mobile-clients-api.md`

- [x] **M0.3-1** Both clients exist with PKCE and the redirect after `make kc-config` (fresh and existing installs).
- [x] **M0.3-2** Officer tokens via `officer-mobile` and citizen tokens via `citizen-mobile` are accepted; crossed use gets 403 `WRONG_APP_ROLE`.
- [x] **M0.3-3** `KEYCLOAK_EXTRA_ISSUERS` works in dev, refused in production.
- [x] **M0.3-4** `/mobile/health/` 200 without login; `/mobile/me/` returns the documented fields and flags.
- [x] **M0.3-5** Existing citizen endpoints work with a `citizen-mobile` token.
- [x] **M0.3-6** Docs updated; `make test-be`, `make lint` pass.

- **Built / checked by:** Claude Sonnet 5.5, 2026-12-09 (the prompt suggests Opus; the owner asked for one run without stops) / not yet (checked by `/m-audit M0`)
- **Gaps:** a real sign-in through the two clients is first exercised by M1.1; the VM is not upgraded yet; the Wi-Fi way (ADR-M17) was not tried on a phone.
- **Bugs found / fixed / open:** fixed during the build: the new `/mobile/me/` schema renamed the web's `UserTypeEnum` and broke its type check (now a text field); none open.
- **Manual test:** both clients checked with `kcadm` on the existing dev server and on a fresh import. **Waiting for the human:** the steps of the prompt's §10.

### Phase M0 audit

- [ ] `/m-audit M0` passed (`docs/audits/audit-M0.md`): code and automatic checks passed 2026-12-09; waiting for the 📱 items
- [ ] Phase M0 marked done in STATUS.md

## Phase M1 Login and officer scan

### [x] M1.1 — Login for citizens and officers, session, logout (Opus 5.5)

Prompt: `docs/prompts/M1.1-login-both-roles.md`

- [ ] **M1.1-1** 📱 Citizen login (mobile/email + password) opens the citizen shell with the name.
- [ ] **M1.1-2** 📱 Officer login (password + authenticator) opens the officer shell.
- [ ] **M1.1-3** 📱 Reopening the app keeps the session.
- [x] **M1.1-4** 401 → one refresh → retry; parallel 401s share one refresh; failed refresh signs out with a message.
- [x] **M1.1-5** Wrong role shows the friendly screen.
- [x] **M1.1-6** Logout ends the Keycloak session and wipes storage.
- [x] **M1.1-7** No token in logs (`grep -rn "print(\|debugPrint(" lib`).
- [x] **M1.1-8** `make mobile-check` passes.

- **Built / checked by:** Claude Sonnet 5.5, 2026-12-09 (the prompt suggests Opus) / not yet (checked by `/m-audit M1`)
- **Gaps:** a signed-out phone keeps the browser's own cookies, not a Keycloak session.
- **Bugs found / fixed / open:** none open.
- **Manual test:** on the emulator with an invented citizen account on the local server: sign-in opened the citizen home with the name (M1.1-1), the session survived a force-stop (M1.1-3), sign-out returned to the role screen and the next sign-in asked for the password again, a citizen account chosen as officer got the wrong-role screen and "continue as a citizen" worked, no token in the log. Later the same day (during M1.2) a temporary officer set up the authenticator and signed in, reaching the officer home (M1.1-2). **Waiting for the human:** M1.1-1, -2 and -3 on a phone.

### [x] M1.2 — Officer: scan the QR and open the profile (Sonnet 5.5)

Prompt: `docs/prompts/M1.2-officer-scan-qr.md`

- [x] **M1.2-1** Endpoint resolves demo QRs, logs both tables, errors as documented, officers only.
- [x] **M1.2-2** Parser handles localhost, `/officer/q/`, spectrumbd.net URLs and bare tokens.
- [ ] **M1.2-3** 📱 Scanning a printed or on-screen QR opens the profile header within about 2 seconds.
- [x] **M1.2-4** Typing a token works.
- [x] **M1.2-5** No double calls after one detection.
- [x] **M1.2-6** Camera denied path works.
- [x] **M1.2-7** `make test-be` and `make mobile-check` pass.

- **Built / checked by:** Claude Sonnet 5.5, 2026-12-09 / not yet (checked by `/m-audit M1`)
- **Gaps:** reading a printed QR with the camera was not tried (the headless emulator cannot show one); no location is sent with a scan yet; recent scans are stored and shown from M2.2.
- **Bugs found / fixed / open:** fixed before the commit, both seen on the emulator: the aiming frame and torch lay over the camera-refused message; the typed-token button touched the round scan button. None open.
- **Manual test:** on the emulator with a temporary local officer (removed afterwards): camera refused → explanation and buttons; camera allowed → live picture with the frame; a real plate token typed → plate, registration number and status. **Waiting for the human:** M1.2-3 with a real phone and a printed QR.

### [x] M1.3 — Officer: vehicle, person and licence profiles (Sonnet 5.5)

Prompt: `docs/prompts/M1.3-officer-profiles.md`

- [x] **M1.3-1** Three profile types in the documented format, full NID and mobile.
- [x] **M1.3-2** Same permission and scope as the web.
- [x] **M1.3-3** "চালক নেই" when no driver.
- [x] **M1.3-4** Alerts for the listed conditions.
- [x] **M1.3-5** Generic renderer (no per-type layout code except the header).
- [x] **M1.3-6** Links open linked profiles; photo loads with the token.
- [x] **M1.3-7** Case button only with the flag.
- [x] **M1.3-8** `make test-be` and `make mobile-check` pass.

- **Built / checked by:** Claude Sonnet 5.5, 2026-12-09 / not yet (checked by `/m-audit M1`)
- **Gaps:** the case button opens a "coming soon" page until M2.1; no accident or case detail pages yet (M2.2); a vehicle's chassis photos are not shown, only its first current photo.
- **Bugs found / fixed / open:** fixed before the commit: on a small screen with large text the header photo pushed the warnings below the fold (photo now beside the title). None open.
- **Manual test:** on the emulator with a temporary local officer: scan → vehicle profile ("চালক নেই", NID and mobile in full) → owner link → person profile, and a photo loaded through `/mobile/files/`. **Waiting for the human:** the prompt's §10 on a phone.

### Phase M1 audit

- [ ] `/m-audit M1` passed (`docs/audits/audit-M1.md`) — audited 2026-12-09; waiting for the 📱 items
- [ ] Phase M1 marked done in STATUS.md

## Phase M2 Officer work

### [x] M2.1 — Officer: file a case and fine (Sonnet 5.5)

Prompt: `docs/prompts/M2.1-officer-file-case.md`

- [x] **M2.1-1** Offences and amounts from the server.
- [x] **M2.1-2** Preview payer: owner for vehicle cases, driver for licence cases.
- [x] **M2.1-3** Case created with photos; number returned.
- [x] **M2.1-4** Same Idempotency-Key → one case.
- [x] **M2.1-5** No case permission → no button and 403.
- [ ] **M2.1-6** 📱 After filing, the profile shows the open case and an unpaid-fine alert.
- [x] **M2.1-7** `make test-be` and `make mobile-check` pass.

- **Built / checked by:** Claude Sonnet 5.5, 2026-12-09 / not yet (checked by `/m-audit M2`)
- **Gaps:** no ward or time-of-offence field (the server takes now); a driver cannot be identified on a vehicle case (the owner pays unless the Police setting says otherwise; web only); no case list until M2.2.
- **Bugs found / fixed / open:** fixed before the commit: the form was a lazy list, so lower fields did not exist until scrolled to. None open in M2.1.
- **Left to do (stopped 2026-12-09 at the human's request):** code and targeted tests are done (`pytest apps/mobile` 56 passed, `make mobile-check` 107, `make lint` clean). `make ci` was stopped half way (2111 passed, 1 error) and `make e2e` was not run.
- **2026-12-10:** `make ci` (backend 3851 passed) and `make e2e` (79 passed) were green on `aece7cb`, which contains M2.1 (`306b7a6`); `make mobile-check` green (107). `/m-check M2.1` closes it.
- **Open, not from M2.1:** `apps/person/tests/test_services.py::test_permanent_address_may_be_outside_but_present_may_not` failed once in the parallel run with "a plain NID reached the logs or the audit trail"; the file passed alone (27). Cause not established: watch the next full run.
- **Check, 2026-12-21 (Claude Sonnet 5.5):** code read against the prompt: M2.1-1 to M2.1-5 hold; M2.1-6 code ok, waiting for the phone. Fixed: camera refusal or failure was not caught (test added). `dart format`, `flutter analyze` (no issues) and `flutter test` (108) passed. **Left before closing:** `make test-be` and `make lint` were not run (another session was using the machine).
- **Closed, 2026-12-25 (Claude Opus 5.6):** the backend suite (5304 passed, 31 skipped) and `make lint` were green on `4244064`, whose backend is unchanged since; `make mobile-check` green (108 tests). Only the phone check M2.1-6 waits for the human.
- **Open from the check (low):** editing the form after a send timed out but was saved gives a conflict, and filing again from a reopened form would make a second case; no app test for the disabled button, the profile reload or the three-photo limit; amounts sit under each offence and there is one add-photo button (mockup 15 differs).
- **Manual test:** waiting: M2.1-6 and the prompt's §10 on a phone (the profile warning after filing is covered by a server test).

### [x] M2.2 — Officer: home, search, my cases, tasks (Sonnet 5.5)

Prompt: `docs/prompts/M2.2-officer-home-search-cases-tasks.md`

- [x] **M2.2-1** Dashboard numbers match the database for the officer.
- [x] **M2.2-2** Search finds each kind; Bangla digits work; NID only in POST.
- [x] **M2.2-3** My cases with paging; detail shows payment status and photos.
- [ ] **M2.2-4** Tasks list shows open tasks; 📱 tapping opens the right officer portal page.
- [x] **M2.2-5** Scope: no other zone's cases or tasks.
- [x] **M2.2-6** `make test-be` and `make mobile-check` pass.

- **Built / checked by:** Claude Opus 5.6, 2026-12-25 / `/m-audit M2`, 2026-12-25
- **Gaps:** the first task opened may ask for a second sign-in in the browser (cause not established).
- **Bugs found / fixed / open:** a whole plate number in Bangla was not found, on the web too (fixed) / none open
- **Manual test:** seen by Claude on the emulator (all screens, a case with a photo, a task opened in the portal). **Waiting for the human:** the prompt's §10 on a phone
- **Checks:** `make ci` green (backend 5337, frontend 1209), `make mobile-check` 126 tests, 2026-12-25.

### Phase M2 audit

- [ ] `/m-audit M2` passed (`docs/audits/audit-M2.md`) — audited 2026-12-25; waiting for the 📱 items
- [ ] Phase M2 marked done in STATUS.md

## Phase M3 Citizen basics

### [x] M3.1 — Citizen: sign-up with code, home with 'আপনার করণীয়', notifications, profile (Sonnet 5.5)

Prompt: `docs/prompts/M3.1-citizen-signup-home.md`

- [ ] **M3.1-1** 📱 New account by SMS code and by email code; then login works.
- [x] **M3.1-2** Neutral messages and limits exactly as the server returns.
- [x] **M3.1-3** Home shows আপনার করণীয় from the server (no status logic in the app).
- [x] **M3.1-4** Each next-action button opens the right screen or the in-app browser.
- [x] **M3.1-5** Notifications list and mark read.
- [x] **M3.1-6** Profile shows the citizen's data; add contact works.
- [x] **M3.1-7** `make mobile-check` passes.

- **Built / checked by:** Claude Opus 5.6 / audited in the building session, 2026-12-26
- **Gaps:** buttons for flows that are not built natively yet open the citizen portal in the in-app browser (M3.2–M4.3 replace them).
- **Bugs found / fixed / open:** fixed while building: a bill whose bank slip waits to be verified was still in the to-do list (B-071, found on the web, same source). None open.
- **Manual test:** waiting for the human: open an account by SMS code and by e-mail code, sign in, look at the home, a to-do button, the notifications and the profile (M3.1-1).

### [x] M3.2 — Citizen: my applications, step tracker, answer a return, book an appointment (Sonnet 5.5)

Prompt: `docs/prompts/M3.2-citizen-applications-tracker.md`

- [x] **M3.2-1** List shows all the citizen's applications with next steps.
- [x] **M3.2-2** Tracker and todo match the web for the same application.
- [ ] **M3.2-3** 📱 Answering a return with a new photo works and the next step changes.
- [ ] **M3.2-4** 📱 Booking an appointment works; the booking shows.
- [x] **M3.2-5** Withdraw with confirmation.
- [x] **M3.2-6** Only actions the server allows are shown.
- [x] **M3.2-7** `make mobile-check` passes.

- **Built / checked by:** Claude Opus 5.6 / audited in the building session, 2026-12-26
- **Gaps:** an appeal is made in the portal; the free-time list has no calendar view.
- **Bugs found / fixed / open:** none open.
- **Manual test:** waiting for the human: answer a returned application with a new photo and see the next step change (M3.2-3); book an inspection time and see it on the page (M3.2-4).

### [x] M3.3 — Citizen: payments, dues, fines, receipts (Sonnet 5.5)

Prompt: `docs/prompts/M3.3-citizen-payments-fines.md`

- [x] **M3.3-1** Dues, paid and fines lists match the web.
- [ ] **M3.3-2** 📱 Paying a due fee (mock) succeeds and the application's next step changes.
- [ ] **M3.3-3** 📱 Paying a fine settles the case.
- [ ] **M3.3-4** 📱 Receipt PDF downloads and opens.
- [x] **M3.3-5** Amounts never computed in the app.
- [x] **M3.3-6** `make mobile-check` passes.

- **Built / checked by:** Claude Opus 5.6 / audited in the building session, 2026-12-26
- **Gaps:** the bank deposit slip opens the portal; no share button (the PDF viewer has one); the Payments tab always opens on "due".
- **Bugs found / fixed / open:** fixed while building: application documents opened by a link to the file store, which a phone cannot always reach. None open.
- **Manual test:** waiting for the human: pay a due fee and see the next step change (M3.3-2); pay the fine filed in M2.1 and see the case settled in the officer app (M3.3-3); open a receipt (M3.3-4).

### Phase M3 audit

- [x] `/m-audit M3` passed on what the AI can check (`docs/audits/audit-M3.md`, 2026-12-26)
- [ ] Phase M3 marked done in STATUS.md: waits for the 📱 items

## Phase M4 Citizen applications

### [x] M4.1 — Citizen: new e-rickshaw registration (step-by-step form) (Opus 5.5)

Prompt: `docs/prompts/M4.1-citizen-erickshaw-registration.md`

- [ ] **M4.1-1** 📱 A citizen completes a registration application on the phone end to end (fees mock) and sees it on the web with the same data.
- [x] **M4.1-2** Draft resume works after closing the app.
- [x] **M4.1-3** Chassis check shows only model and manufacturer on success, one neutral message on any failure.
- [x] **M4.1-4** Only licensed garages with free places are offered.
- [x] **M4.1-5** Driver can be left empty.
- [x] **M4.1-6** Required documents enforced; images compressed under the limit.
- [x] **M4.1-7** No business rules or amounts in Dart.
- [x] **M4.1-8** `make mobile-check` passes.

- **Built / checked by:** Claude Opus 5.6 / audited in the building session, 2026-12-26
- **Gaps:** vehicle photos and the condition notes of a regularisation are not offered (the portal has them); the applicant's own data comes from the profile and is changed there.
- **Bugs found / fixed / open:** fixed while building: the battery card kept offering "save" after a save, because the server writes 120 as 120.00. None open.
- **Manual test:** waiting for the human: register an e-rickshaw end to end on the phone and see it on the web (M4.1-1).

### [x] M4.2 — Citizen: driving licence and garage/charging applications (Sonnet 5.5)

Prompt: `docs/prompts/M4.2-citizen-driving-garage-applications.md`

- [ ] **M4.2-1** 📱 Driving licence application submitted from the phone; learner fee paid; permit downloads after verification.
- [ ] **M4.2-2** 📱 Garage + charging application submitted with location and photos.
- [x] **M4.2-3** Per-NID limit refusals shown as the server sends them.
- [x] **M4.2-4** `make mobile-check` passes.

- **Built / checked by:** Claude Opus 5.6 / audited in the building session, 2026-12-26
- **Gaps:** a manufacturer's application stays in the portal; the learner permit is downloaded in M4.3; no map, the ward is worked out by the server; a sent file is replaced, not removed (as on the web).
- **Bugs found / fixed / open:** none open.
- **Manual test:** waiting for the human: send a driving licence application and pay the learner fee (M4.2-1); send a garage and charging application with the phone's location and photos (M4.2-2).

### [x] M4.3 — Citizen: my vehicles and licences, documents, QR, renewals, other services (Sonnet 5.5)

Prompt: `docs/prompts/M4.3-citizen-vehicles-licences-services.md`

- [x] **M4.3-1** Vehicles and licences match the web.
- [ ] **M4.3-2** 📱 Card, Blue Book and licence PDFs download and open.
- [ ] **M4.3-3** 📱 QR shown full screen can be scanned by the officer app.
- [x] **M4.3-4** Renewal starts and goes to payment when due.
- [ ] **M4.3-5** 📱 Other services open in the in-app browser, signed in.
- [x] **M4.3-6** Cached view with a banner when offline.
- [x] **M4.3-7** `make mobile-check` passes.

- **Built / checked by:** Claude Opus 5.6 / audited in the building session, 2026-12-26
- **Gaps:** the services after registration open in the portal (as the prompt says); a licence renewal's form opens in the portal; the plate, card and Blue Book are offered only when DSCC's settings allow it.
- **Bugs found / fixed / open:** fixed: no page of the web portal let a citizen renew a licence although they are told to (B-074). None open.
- **Manual test:** waiting for the human: open the papers (M4.3-2), scan the QR on one phone with the officer app on another (M4.3-3), open another service signed in (M4.3-5).

### Phase M4 audit

- [x] `/m-audit M4` passed on what the AI can check (`docs/audits/audit-M4.md`, 2026-12-26)
- [ ] Phase M4 marked done in STATUS.md: waits for the 📱 items

## Phase M5 Release and local test

### [~] M5.1 — Icon, splash, APKs, demo script and the full local test (Sonnet 5.5)

Prompt: `docs/prompts/M5.1-release-local-test.md`

- [ ] **M5.1-1** 📱 Icon, splash and app name on the phone.
- [~] **M5.1-2** (all three build, signed with the **debug** key until the human makes the release key) `make mobile-apk-local`, `mobile-apk-wifi IP=…` and `mobile-apk-live` build signed APKs into `mobileapp/dist/`.
- [x] **M5.1-3** Keystore and passwords not in git.
- [ ] **M5.1-4** DEMO.md exists (yes); 📱 the human ran it once on the laptop setup.
- [x] **M5.1-5** Every M0.1–M4.3 item is ticked or has a written reason.
- [x] **M5.1-6** `make mobile-check` and `make test-be` pass.

- **Built / checked by:** Claude Opus 5.6, 2026-12-26 / not yet (audit-M5.md)
- **Gaps:** the APKs carry the debug key until the human makes the release key (ADR-M57); a phone that has a debug-signed app must remove it before it takes a release-signed one.
- **Bugs found / fixed / open:** an unused text was removed; none open
- **Manual test:** **waiting for the human:** make the release key and type its passwords (`README.md`), install the APK (M5.1-1), run `DEMO.md` once (M5.1-4)

### Phase M5 audit

- [x] `/m-audit M5` passed on what the AI can check (`docs/audits/audit-M5.md`, 2026-12-26)
- [ ] Phase M5 marked done in STATUS.md: waits for the 📱 items

## Phase M6 Live server

### [~] M6.1 — Live test: the app against the system on VM 36.255.69.12 (spectrumbd.net/erickshaw) (Sonnet 5.5)

Prompt: `docs/prompts/M6.1-live-server-sync-test.md`

- [x] **M6.1-1** Live URLs recorded from the VM, not guessed.
- [x] **M6.1-2** `live_check.sh` passes (or each failure has a VM step for the human): two failures on 2026-12-26, their steps are under Manual test.
- [ ] **M6.1-3** 📱 Every LIVE_TEST.md line passes on a phone on mobile data.
- [x] **M6.1-4** No certificate check disabled; `live` flavor HTTPS only.
- [x] **M6.1-5** `make mobile-check` passes; `make mobile-apk-live` builds.

- **Built / checked by:** prepared by Claude Opus 5.6, 2026-12-26 / not yet
- **Parked by the human (2026-12-26):** everything on the live server.
- **Gaps:** the live test itself waits for the upgrade of the server; no sign-in was tried there.
- **Bugs found / fixed / open:** open, on the server: six addresses of the app answer 404 (the server is older than the app), and its clock is about 30 seconds slow
- **Manual test:** **waiting for the human:** 1) on the VM set the clock (`timedatectl set-ntp true`; a slow clock can refuse authenticator codes); 2) upgrade it to `master` (`DEPLOY.md`); 3) run `mobileapp/tool/live_check.sh`; 4) go through `LIVE_TEST.md` on a phone on mobile data

### Phase M6 audit

- [x] `/m-audit M6` passed on what the AI can check (`docs/audits/audit-M6.md`, 2026-12-26)
- [ ] Phase M6 marked done in STATUS.md: waits for the 📱 items (parked)

## Phase M7 Secure tags

### [x] M7.1 — Officer: tap the plate and the chassis chip (NFC) (Sonnet 5.5)

Prompt: `docs/prompts/M7.1-nfc-plate-and-chassis-chip.md` · Needs M2.2 and **X13.1–X13.3** on the server

- [x] **M7.1-1** A real chip (or the simulator) gives "plate genuine" and "plate belongs to this vehicle": with the simulator (tests on both sides); 📱 a real chip waits for the hardware.
- [x] **M7.1-2** A replayed URL fails with its reason.
- [x] **M7.1-3** A chip from another chassis shows a mismatch and the server freezes the chassis (at an open inspection of this officer; at the roadside it alerts, ADR-M61).
- [x] **M7.1-4** No NFC: a clear message and a settings button.
- [x] **M7.1-5** The simulator is only in the `local` flavor.
- [x] **M7.1-6** `make mobile-check` passes.

- **Built / checked by:** Claude Opus 5.6, 2026-12-26 / not yet (audit-M7.md)
- **Gaps:** no real chip was tapped (none exist yet, root `TODO.md` §2).
- **Bugs found / fixed / open:** fixed while building: the simulator did not find a chassis chip, which has the state "installed" and not "bound". None open.
- **Manual test:** **waiting for the human:** on a phone with NFC, open a vehicle with a smart plate, tap plate and chassis chip; switch NFC off and see the message (needs the X13 hardware; the simulator works without it)

### Phase M7 audit

- [x] `/m-audit M7` passed on what the AI can check (`docs/audits/audit-M7.md`, 2026-12-26)
- [ ] Phase M7 marked done in STATUS.md: waits for the 📱 items

## Follow-ups

- [ ] Low, from the audits: fill in the mobile number on the login page after a sign-up; open a licence form directly from the home screen; try "answer a return with a new photo" on the emulator.

## Later

- iOS build, push notifications, Play Store, native screens for every service, chatbot in the app.
