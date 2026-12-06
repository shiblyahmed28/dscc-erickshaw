# TODO — DSCC Officer app

The memory of this project. Every sub-phase: tick checklist items that pass (`- [x]`), fill Gaps, Bugs and Manual test. A sub-phase line is `[x]` only when every item is ticked or has a written reason. A phase is done only after `/m-audit` passes.

Legend: `[ ]` not started · `[~]` in progress · `[x]` done · `[!]` blocked (reason under it)

**Current sub-phase:** M0.1

## Phase M0 Setup

### [ ] M0.1 — Tools check and the empty Flutter app

Prompt: `docs/prompts/M0.1-tools-and-empty-app.md`

- [ ] **M0.1-1** `flutter doctor` result is recorded in STATUS.md (Tools).
- [ ] **M0.1-2** `mobileapp/` contains a Flutter project named `dscc_officer` with org `bd.gov.dscc`; the docs files were not deleted.
- [ ] **M0.1-3** All packages listed above are in `pubspec.yaml` and were added with `flutter pub add`.
- [ ] **M0.1-4** Folders from STRUCTURE.md exist under `lib/`.
- [ ] **M0.1-5** `make mobile-check` runs format check, analyze and tests and passes.
- [ ] **M0.1-6** 📱 The app starts and shows "DSCC অফিসার" on green.
- [ ] **M0.1-7** `minSdk` ≥ 23; app label is DSCC Officer.

- **Built by / checked by:** – / –
- **Gaps:** –
- **Bugs found / fixed / open:** –
- **Manual test:** waiting

### [ ] M0.2 — Theme, Bangla/English and the app shell

Prompt: `docs/prompts/M0.2-theme-languages-shell.md`

- [ ] **M0.2-1** Noto Sans Bengali is bundled and used; Bangla text renders correctly.
- [ ] **M0.2-2** Light and dark themes follow UI_GUIDE colours.
- [ ] **M0.2-3** All visible texts come from `app_bn.arb` / `app_en.arb`; Bangla is default; switching to English works and is remembered.
- [ ] **M0.2-4** Bottom bar with Home, Scan, Search, Settings works.
- [ ] **M0.2-5** Server settings: presets, manual edit, saved after restart, Test connection shows OK against the running stack.
- [ ] **M0.2-6** Plain HTTP to the laptop works on Android and iOS (demo config).
- [ ] **M0.2-7** Shared widgets exist and are used by the placeholder screens.
- [ ] **M0.2-8** `make mobile-check` passes.

- **Built by / checked by:** – / –
- **Gaps:** –
- **Bugs found / fixed / open:** –
- **Manual test:** waiting

### [ ] M0.3 — Backend: mobile client in Keycloak and the /mobile API

Prompt: `docs/prompts/M0.3-backend-mobile-api.md`

- [ ] **M0.3-1** `officer-mobile` is enabled with PKCE S256 and redirect `bd.gov.dscc.officer:/oauthredirect` after `make kc-config` (fresh and existing installs).
- [ ] **M0.3-2** A token from `officer-mobile` is accepted by the API; user type STAFF.
- [ ] **M0.3-3** `KEYCLOAK_EXTRA_ISSUERS` works in dev and is refused in production settings.
- [ ] **M0.3-4** 📱 The Keycloak login page can be opened from a phone by the laptop IP (or the reason it cannot is documented with the fix).
- [ ] **M0.3-5** `GET /api/v1/mobile/health/` → 200 without login.
- [ ] **M0.3-6** `GET /api/v1/mobile/me/` returns the fields above; flags follow permissions.
- [ ] **M0.3-7** Citizen and manufacturer tokens get 403 `MOBILE_STAFF_ONLY`.
- [ ] **M0.3-8** `docs/API.md`, `mobileapp/API.md`, `.env.example`, `DEPLOY.md` updated.
- [ ] **M0.3-9** `make test-be` and `make lint` pass.

- **Built by / checked by:** – / –
- **Gaps:** –
- **Bugs found / fixed / open:** –
- **Manual test:** waiting

### Phase M0 audit

- [ ] `/m-audit M0` passed (report `docs/audits/audit-M0.md`)
- [ ] Phase M0 marked done in STATUS.md

## Phase M1 Login and scan (demo core)

### [ ] M1.1 — Officer login with the same account as the web

Prompt: `docs/prompts/M1.1-officer-login.md`

- [ ] **M1.1-1** 📱 Login opens the Keycloak page; after password and authenticator code the app shows Home with the officer's name.
- [ ] **M1.1-2** 📱 Closing and reopening the app keeps the officer signed in.
- [ ] **M1.1-3** A 401 triggers one refresh and the request succeeds; a failed refresh returns to login with the session message.
- [ ] **M1.1-4** A citizen account sees the "for officers" screen with a logout button.
- [ ] **M1.1-5** Logout ends the Keycloak session and clears stored tokens.
- [ ] **M1.1-6** No token is printed in logs (`grep -rn "print(\|debugPrint(" lib` shows no token output).
- [ ] **M1.1-7** All texts in ARB (bn, en).
- [ ] **M1.1-8** `make mobile-check` passes.

- **Built by / checked by:** – / –
- **Gaps:** –
- **Bugs found / fixed / open:** –
- **Manual test:** waiting

### [ ] M1.2 — Scan the QR and open the profile

Prompt: `docs/prompts/M1.2-scan-qr.md`

- [ ] **M1.2-1** `POST /mobile/scan/` returns target and summary for a demo plate QR; uses the existing resolver; writes `ops_qr_resolution` and `ops_field_scan` (FIELD_APP).
- [ ] **M1.2-2** Errors 400/404/410/403 with the codes above.
- [ ] **M1.2-3** 📱 Scanning a real printed QR opens the profile header within about 2 seconds.
- [ ] **M1.2-4** Typing the token by hand works.
- [ ] **M1.2-5** 📱 Torch button works; camera stops after a detection (no double calls).
- [ ] **M1.2-6** Error sheet shows a clear Bangla message and lets the officer scan again.
- [ ] **M1.2-7** Camera permission text present on Android and iOS.
- [ ] **M1.2-8** `make test-be` and `make mobile-check` pass.

- **Built by / checked by:** – / –
- **Gaps:** –
- **Bugs found / fixed / open:** –
- **Manual test:** waiting

### [ ] M1.3 — Profile screens: vehicle, person, licence

Prompt: `docs/prompts/M1.3-profile-screens.md`

- [ ] **M1.3-1** Vehicle, person and licence profiles return the documented format with full NID and mobile.
- [ ] **M1.3-2** Profiles respect the same permissions and scope as the web.
- [ ] **M1.3-3** A vehicle with no driver shows "চালক নেই".
- [ ] **M1.3-4** Alerts appear for suspended registration, expired fitness, unpaid dues and unpaid fines (test data).
- [ ] **M1.3-5** The app draws any profile from the response without type-specific code except the header photo.
- [ ] **M1.3-6** Owner/driver/licence links open the linked profile.
- [ ] **M1.3-7** Photo loads through `/mobile/files/` with the token.
- [ ] **M1.3-8** The "মামলা দিন" button shows only when `actions.file_case` is true.
- [ ] **M1.3-9** `make test-be` and `make mobile-check` pass.

- **Built by / checked by:** – / –
- **Gaps:** –
- **Bugs found / fixed / open:** –
- **Manual test:** waiting

### Phase M1 audit

- [ ] `/m-audit M1` passed (report `docs/audits/audit-M1.md`)
- [ ] Phase M1 marked done in STATUS.md

## Phase M2 Cases and fines

### [ ] M2.1 — File a case and fine from the profile

Prompt: `docs/prompts/M2.1-file-case-fine.md`

- [ ] **M2.1-1** Offence list comes from the server with amounts.
- [ ] **M2.1-2** Preview shows the owner as payer for a vehicle case and the driver for a driving-licence case.
- [ ] **M2.1-3** A case is created with photos, place and note; the response has the case number.
- [ ] **M2.1-4** Sending the same Idempotency-Key twice creates one case.
- [ ] **M2.1-5** Officer without case permission gets 403 and never sees the button.
- [ ] **M2.1-6** After filing, the profile shows the new open case and an unpaid-fine alert.
- [ ] **M2.1-7** Submit cannot be pressed twice.
- [ ] **M2.1-8** `make test-be` and `make mobile-check` pass.

- **Built by / checked by:** – / –
- **Gaps:** –
- **Bugs found / fixed / open:** –
- **Manual test:** waiting

### [ ] M2.2 — My cases and case details

Prompt: `docs/prompts/M2.2-cases-list-detail.md`

- [ ] **M2.2-1** My cases lists the officer's cases for the chosen period, newest first, with paging.
- [ ] **M2.2-2** Case detail shows status, payer, amounts, payment status and photos.
- [ ] **M2.2-3** Profile shows the latest cases and links to their details.
- [ ] **M2.2-4** Scope: an officer cannot open a case outside their scope (403).
- [ ] **M2.2-5** Status after the owner pays online shows PAID / SETTLED after refresh.
- [ ] **M2.2-6** `make test-be` and `make mobile-check` pass.

- **Built by / checked by:** – / –
- **Gaps:** –
- **Bugs found / fixed / open:** –
- **Manual test:** waiting

### Phase M2 audit

- [ ] `/m-audit M2` passed (report `docs/audits/audit-M2.md`)
- [ ] Phase M2 marked done in STATUS.md

## Phase M3 Search and home

### [ ] M3.1 — Search by registration number, NID, mobile or licence number

Prompt: `docs/prompts/M3.1-search.md`

- [ ] **M3.1-1** Each kind finds the right demo record; Bangla digits work for registration numbers.
- [ ] **M3.1-2** No NID or mobile appears in any URL (POST body only).
- [ ] **M3.1-3** Results open the profile.
- [ ] **M3.1-4** Recent searches saved, shown and cleared.
- [ ] **M3.1-5** Throttle returns a clear message.
- [ ] **M3.1-6** `make test-be` and `make mobile-check` pass.

- **Built by / checked by:** – / –
- **Gaps:** –
- **Bugs found / fixed / open:** –
- **Manual test:** waiting

### [ ] M3.2 — Home screen, recent scans and settings

Prompt: `docs/prompts/M3.2-home-and-settings.md`

- [ ] **M3.2-1** Dashboard numbers match the database for the officer.
- [ ] **M3.2-2** Home shows officer card with organisation colour, Scan button, stats, recent scans and cases.
- [ ] **M3.2-3** Recent scans kept after restart, max 10.
- [ ] **M3.2-4** Settings has all items listed; logout asks to confirm.
- [ ] **M3.2-5** Screens look good in Bangla and English, light and dark, on a small phone (360×640) without overflow.
- [ ] **M3.2-6** `make test-be` and `make mobile-check` pass.

- **Built by / checked by:** – / –
- **Gaps:** –
- **Bugs found / fixed / open:** –
- **Manual test:** waiting

### Phase M3 audit

- [ ] `/m-audit M3` passed (report `docs/audits/audit-M3.md`)
- [ ] Phase M3 marked done in STATUS.md

## Phase M4 Demo release

### [ ] M4.1 — Icon, splash, demo APK and demo script

Prompt: `docs/prompts/M4.1-demo-release.md`

- [ ] **M4.1-1** 📱 Icon and splash show on the phone; launcher name is "DSCC অফিসার".
- [ ] **M4.1-2** `make mobile-apk` builds an installable APK; `make mobile-apk-wifi IP=…` builds one that talks to the laptop over Wi-Fi.
- [ ] **M4.1-3** 📱 DEMO.md exists and the human completed the demo once without help.
- [ ] **M4.1-4** Every checklist item of M0.1–M3.2 in TODO.md is ticked or has a written reason.
- [ ] **M4.1-5** `make mobile-check` and `make test-be` pass.

- **Built by / checked by:** – / –
- **Gaps:** –
- **Bugs found / fixed / open:** –
- **Manual test:** waiting

### Phase M4 audit

- [ ] `/m-audit M4` passed (report `docs/audits/audit-M4.md`)
- [ ] Phase M4 marked done in STATUS.md

## Phase M5 Live server (spectrumbd.net)

### [ ] M5.1 — Connect the app to the live server (spectrumbd.net)

Prompt: `docs/prompts/M5.1-live-server-spectrumbd.md`

- [ ] **M5.1-1** `mobileapp/API.md` and README hold the real live URLs (taken from the VM, not guessed).
- [ ] **M5.1-2** Server settings has the Live preset; the live APK uses it by default.
- [ ] **M5.1-3** 📱 Login on a phone with a VM officer account works (password + authenticator).
- [ ] **M5.1-4** 📱 Scanning a QR printed from the VM opens that profile with the VM's data.
- [ ] **M5.1-5** 📱 A case filed from the phone appears on the VM's officer web portal and the owner's citizen page.
- [ ] **M5.1-6** 📱 Search by registration number finds a VM vehicle.
- [ ] **M5.1-7** No certificate check is disabled; HTTP is allowed only for local issuers.
- [ ] **M5.1-8** `make mobile-check` passes; `make mobile-apk-live` builds.

- **Built by / checked by:** – / –
- **Gaps:** –
- **Bugs found / fixed / open:** –
- **Manual test:** waiting

### Phase M5 audit

- [ ] `/m-audit M5` passed (report `docs/audits/audit-M5.md`)
- [ ] Phase M5 marked done in STATUS.md

## Follow-ups (found during work, outside the current sub-phase)

- none yet

## Later (not in Phase M)

- Push notifications, offline mode, accident reports, maps, citizen app, Play Store release, chatbot (phase C).
