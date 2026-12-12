# STATUS.md — where the project stands

> Updated at the end of every sub-phase and phase, and before any session stops with unfinished work. Read after `CONTEXT_CLAUDE.md`. Keep it short (session log: last 10). History before Revision X: [`docs/archive/STATUS-before-X.md`](docs/archive/STATUS-before-X.md).

## Progress at a glance (updated 2026-12-10)

| Part | Done | Left | Where it runs |
| --- | --- | --- | --- |
| **Web system** (API, citizen portal, officer portal, field PWA, homepage) | **Revision X: 38 of 38 sub-phases** (X0–X9, audited) **+ X10: 6 of 7** (X10.1–X10.6; X10.5 also had its follow-up) | **Required, in order:** X10.7 → close X10 → X14 (1) → X12 (7) → X13 (5). **Optional after that:** X10.8, X15 (3), X11. Plus the human's manual tests | Dev stack on the laptop. The demonstration VM `https://spectrumbd.net/erickshaw/` runs the older commit `b38798a`: X10.5 and its follow-up are **not deployed yet** |
| **Mobile app** (`mobileapp/`, Flutter, Android first) | **7 of 17 sub-phases built:** M0.1–M0.3, M1.1–M1.3 (audited) and M2.1 (built, not closed) | Close M2.1, then M2.2, M3.1–M3.3, M4.1–M4.3, M5.1, M6.1, **M7.1** (new: NFC tap, needs X13.1–X13.3); the 📱 phone checks are the human's | Emulator only; a test APK for the live server is on the laptop (`mobileapp/dist/`, git-ignored). Nothing tried on a real phone yet |

**Web, last full gates (2026-12-10, on `aece7cb`):** `make ci` green as one command (backend 3851 passed, 4 skipped, coverage 93.74 %; frontend 876 passed; build ok) and `make e2e` 79 passed. **Mobile, 2026-12-10:** `make mobile-check` green (format, analyze, 107 tests).

**What the mobile app can do today:** sign in as an officer or a citizen (Keycloak, wrong-role screen, sign-out), switch Bangla/English, set the server, **officer:** scan a QR or type a token, open vehicle/owner/driver profiles with photos and unpaid fines, **file a traffic case** with photos. **Not yet:** officer home, search, my cases and tasks (M2.2); every citizen screen after sign-in (sign-up, home, applications, payments and fines, registration, driving and garage applications, vehicles and licences); release build; live-server sync test.

## Order of the remaining work (the human, 2026-12-10; [`docs/prompts/NEXT_ORDER.md`](docs/prompts/NEXT_ORDER.md))

Two tracks take turns on `master`, never both at once.

| Track A (web) | Track M (mobile) |
| --- | --- |
| X10.7 → close X10 → X14 → X12.1…X12.7 → X13.1…X13.5 → *optional* X10.8 → *optional* X15.1…X15.3 → *optional, last* X11 | close M2.1 → M2.2 → M3.1…M3.3 → M4.1…M4.3 → M5.1 → M6.1 (needs the VM up to date) → M7.1 (needs X13.1–X13.3) |

## Temporary setting to change later

**TEMPORARY, change before go-live (ADR-X93, the human, 2026-12-08):** the System setting **Demo: inspections on any date** (`DEMO_ANY_INSPECTION_DATE`) is **ON in the dev database**, for full end-to-end demonstrations in one sitting. Switch it off in the System settings screen; details in TODO.md "Remove or switch off before go-live". The slot-list part of it came after commit `a56f781` and was checked with targeted tests only (109 passed), at the human's request: no full `make ci` or `make e2e` since.

## Now

| | |
| --- | --- |
| Current phase | **X13 Smart plates and chassis chips** (5/5 built: X13.1 to X13.5; `/phase-done X13` is next). Closed, audit owed: **X12** (tag `phase-X12`) and **X14** (tag `phase-X14`) — see "Audits and reviews due" in `TODO.md`. **X10** is 6/7: the X10.7 live SMS checks are deferred and the X10 close is owed. Revision X (X0–X9) is complete: 38/38, tag `revision-X` |
| Last completed sub-phase | **X13.5** (2026-12-13) — four reports, the `watch.hit` message, manuals for the four roles, a browser spec for readers (ADR-X115). Before it **X13.4** (2026-12-13) — UHF reader gateway: one HMAC credential per reader (shown once), signed ingest, eight read rules, the watch list for the police (ADR-X114). Before it **X13.3** (2026-12-13) — smart plates: plate orders with tags from stock, bind on arrival, the three-way fitting check that gates the handover, three check levels, duplicate plate, old plates list (ADR-X113). Before it **X13.2** — chassis chips: allocation within the model quota, hand-over and signature, install with a first tap and photo, the chip check at the fitness inspection (freeze and alert), roadside check, replacement (ADR-X112). Before it **X13.1** (tag security core, ADR-X111). |
| Previous sub-phase | **X13.4** (2026-12-13) — UHF reader gateway and watch list (ADR-X114). |
| In progress | **X10.7** (2026-12-11): tooling and fixes built and committed; **the 8 live checks are pending** (`docs/SMS_TEST_CHECKLIST.md`). Also open: **mobile app M2.1**, built, not closed (`/m-check M2.1`). A demonstration runs on the VM (`DEPLOY.md`) on commit `b38798a`. |
| **Next sub-phase** | **Web (track A):** `/phase-done X13`, then `/audit-phase X13` in a fresh session (X13.1 and X13.2 are ★) (`docs/prompts/X13-secure-plates-and-chassis-chips.md`, Sonnet); owed: `/audit-phase X12` and `/audit-phase X14` in fresh sessions. **Mobile (track M):** close M2.1, then M2.2. |
| Git | **one branch, `master`** (2026-12-07: `puku` fast-forwarded into `master` and deleted, tag `pre-review`; ADR-X45 reversed; tag `pre-X`) · `stash@{0}` kept, local only (TODO.md, X0.1) |
| `make ci` on last commit | **2026-12-13 (X13.5): every gate green** — backend 4242 passed / 4 skipped, coverage 93.92 %, frontend 995 passed, build, theme and homepage checks, hygiene, lint, migrations, docs. `make e2e` **89 passed, 2 failed, 1 skipped** (the new reader spec passes; the 2 failures are `homepage-style.spec.ts` nothi and poth, open since X13.4, see TODO.md "Follow-ups"). |
| Before Revision X | W0–W7 built and audited; W8 built and audited (manual tests pending); W9–W11 partly built (rebuilt by X4, X6, X7) |

## Next to-do (top 3, from TODO.md)

- 1. **`/phase-done X13`**, then `/audit-phase X13` in a fresh session (with the ★ reviews of X13.1 and X13.2). Owed: `/audit-phase X12` in a fresh session with the ★ reviews of X12.2 and X12.5.
- 2. **Later, when the SMS provider works:** the 8 X10.7 live checks, then close X10 (independent ★ review of X10.1, `/phase-done X10`, `/audit-phase X10`, deploy to the VM).
- 3. **Audits and reviews due** (fresh session, `TODO.md` "Audits and reviews due"): `/audit-phase X12`, `/audit-phase X14`, the ★ reviews of X12.2, X12.5 and X14.

**The human's pending manual tests** (not blocking): X10.1, X10.2, X10.4 (`make up-demo`), X10.5 and its follow-up (CHANGELOG), the X10.6 tests on the VM, the X10.3 workflows 1, 6, 8, 9, and the older H1 and X8.2 tests (TODO.md).

## In progress

**X10.7** (2026-12-11): `make sms-preflight`, `SMS_ONLY_TO`, three fixes (CHANGELOG `[X10.7]`) and the checklist are done and committed. The 8 live checks are **deferred by the human (2026-12-11, the SMS provider has a problem)**; results go in `docs/reports/sms-live-test.md`, then tick X10.7. No red tests.

**Mobile app M2.1:** built and committed, not closed (`mobileapp/TODO.md`).

Before any test run: `pgrep -af 'fork-session|make ci|pytest'` must show nothing. The e2e sign-up limit needs `SIGNUP_MAX_PER_IP_PER_HOUR=300` (dev) for repeat runs. Docker may need `sg docker -c '…'`.

## Manual testing (2026-12-08, not a sub-phase)

Two browser walks; the second on an **empty database** (test logins in `MANUAL_TEST.md`, git-ignored). **Everything is uncommitted.**

| Flow (fresh database) | Result |
| --- | --- |
| Users, committee, speedometer | pass |
| Manufacturer licence with model, company login, chassis, sale | pass (visit now waits for the document approval) |
| Garage licence, suspend and reinstate | pass (holder now told, with the reason) |
| E-rickshaw registration without a driver → fitness → approvals → handover → Blue Book | pass after fixes (`DSCC-ER-2026-000001`) |
| Police case → profile, dues, Blue Book → fine paid | pass |
| Driving licence: permit, driver profile, fail, retake, pass, licence | pass |
| Duplicate Blue Book | pass after fix |
| Permission sweep and every menu page, desktop and phone width | pass after fixes |

Fixed bugs: CHANGELOG `[Fresh-database walk]`, `[Decisions and papers]`, `[Manual testing]`. The five questions were decided (ADR-X92). Open findings and what was not walked: TODO.md "Fresh-database walk". `DL_RETAKE_WAIT_DAYS` was set to 0 for the retake and put back to 7.

## Completed sub-phases (Revision X; earlier ones in the archive)

| ID | Name | Date | Commit | Review | Notes |
| --- | --- | --- | --- | --- | --- |
| X13.5 | Four reports (chips against quota, plates and old plates, alarms by zone and day, reader activity), `watch.hit` message, manuals §33, reader browser spec | 2026-12-13 | see `git log` (Refs: X13.5) | self-review | `make ci` green (4242 / 995, 93.92 %); `make e2e` 89 passed, 2 failed (homepage style, TODO follow-up), 1 skipped; ADR-X115 |
| X13.4 | UHF reader gateway: reader registry, signed ingest, eight read rules, watch list, `reader_sim`, Readers tab and Watch page | 2026-12-13 | see `git log` (Refs: X13.4) | self-review | `make ci` green; ADR-X114 |
| X13.3 | Smart plates: plate orders, bind on arrival, three-way fitting check that gates the handover, check levels, duplicate plate, old plates, the Plates tab | 2026-12-13 | see `git log` (Refs: X13.3) | self-review | `make ci` green (4185 / 988, 93.86 %); `make e2e` 90 passed, 1 skipped; ADR-X113 |
| X13.2 | Chassis chips: allocation within the quota, install with first tap, inspection check with freeze and alert, roadside check, replacement | 2026-12-13 | see `git log` (Refs: X13.2) | in-session reviewer ★ (1 high, 5 medium fixed; independent at end of X13) | `make ci` green (4149 / 986, 93.88 %); `make e2e` 90 passed, 1 skipped; ADR-X112 |
| X13.1 | Tag security core: keys, registry, verification, simulator, the Tags page | 2026-12-13 | see `git log` (Refs: X13.1) | in-session reviewer ★ (6 medium fixed; independent at end of X13) | `make ci` green (backend 4094 passed / 4 skipped, coverage 93.86 %, frontend 972 passed, build); tags tests 138 |
| X12.7 | All styles end to end: full-style e2e runs, print, first-visit hold, pictures, docs | 2026-12-13 | see `git log` (Refs: X12.7) | self | `make ci` green, `make e2e` and `make e2e-style FULL=1` in nothi and poth green (twice) |
| X12.6 | Citizen portal and homepage in nothi and poth: citizen homes, `Journey`, homepage `ui.js` and two stylesheets, `HOME_UI` | 2026-12-13 | see `git log` (Refs: X12.6) | self | `make ci` green (3967 / 964), `make e2e` 87, `make e2e-style` poth 9 / nothi 8 / classic 2, homepage specs 15 |
| X12.5 | Poth officer screens: stat row, transit line, split inbox with keys, facet registers | 2026-12-12 | see `git log` (Refs: X12.5) | in-session reviewer ★ (8 findings fixed; independent at end of X12) | `make ci` green (backend 3967 passed / 4 skipped, coverage 93.79 %, frontend 953 passed, build, `make check-theme`), `make e2e` and `make e2e-style` (poth 9, nothi, classic) green |
| X12.4 | Nothi officer screens: ledger dashboard, my desk, file view, note sheet, decision box, sentence filters | 2026-12-12 | see `git log` (Refs: X12.4) | self | `make ci` green (3963 / 934), `make e2e` 83 passed, `make e2e-style` ×3 (8 / 7 / 2); ADR-X107 |
| X12.3 | Shells for nothi and poth: officer and citizen frames, one menu, Bangla calendar helper | 2026-12-12 | see `git log` (Refs: X12.3) | self | `make ci` green (3963 / 927), `make e2e` 83 passed, `make e2e-style` ×3 (7 / 7 / 2); ADR-X106 |
| X12.2 | Appearance editor in Master settings: drafts, validated tokens, contrast gate, versions, `appearance.css` | 2026-12-12 | see `git log` (Refs: X12.2) | in-session reviewer ★ (independent at end of X12) | `make ci` green (3963 / 902, 94 %), `make e2e` 83, `make e2e-style` ×3; ADR-X105 |
| X12.1 | Style framework: classic, nothi, poth; Appearance settings, user choice, tokens, fonts | 2026-12-12 | see `git log` (Refs: X12.1) | self | `make ci` green (3909 / 894, 93.76 %), `make e2e` 81, `make e2e-style` ×3; ADR-X104 |
| X14 | Two assistants: citizen own data only, officer portal access | 2026-12-11 | see `git log` (Refs: X14) | `phase-reviewer`: pass with fixes, all fixed; independent review owed | `make ci` green (3897 / 877, 93.73 %), `make e2e` 79; ADR-X103 |
| X10.5 | Help assistant without an AI model (citizen and officer, Bangla and English) | 2026-12-09 | see `git log` (Refs: X10.5) | self | rule engine behind an interface (ADR-X102), 140 Q&A per language, 51/51 samples, task intents, redacted log, widget in both portals; backend 3848 / frontend 872; hygiene blocked by the human's 6 MB PNG; 7 e2e specs blocked by full dev garages |
| X10.4 | Demo data container; administrators always seeded | 2026-12-09 | see `git log` (Refs: X10.4) | self | `make ci` green (3694 / 860, 93.67 %), `make e2e` 76; full-scale run on a throwaway project, repeat run changes no table; fixed there: demo citizens had no password |
| X10.6 | VM deployment guide and deployment | 2026-12-09 | see `git log` (Refs: X10.6), tag `x10.6` | self | `make ci` green (3699 / 860, 93.68 %), `make e2e` 76, `make e2e-prefix` 6; deployed to the VM; fixed there: QR and mail links pointed at localhost |
| X10.3 | Full audit X0.1–X10.2, browser walk, all tests green | 2026-12-09 | see `git log` (Refs: X10.3) | it is the review (6 blocks of `subphase-auditor`) | 2 high + 23 medium fixed across A1–A5; 13 workflow specs; `make ci` green; `make e2e` 76 passed twice; X0 not re-audited; manual walk pending |
| X10.2 | All ports from `.env`; mock NID portal on 8030 with a new look | 2026-12-08 | see `git log` (Refs: X10.2) | self | addresses built from ports, `make ports` / `e2e-ports`, port check in `compose-check`, ADR-X83 |
| X10.1 | Roles and permissions: custom roles, zones, menu visibility, RBAC test ★ | 2026-12-08 | see `git log` (Refs: X10.1) | in-session phase-reviewer (pass with fixes, 0 high; mediums fixed); **independent review owed at the end of X10** | Reviewer merged into Officer (24 roles), role default zones, HomeGate, endpoint walk + role matrix, ADR-X82; the human kept ADR-R-022 |
| X9.2 | Starter data, manuals and final documents | 2026-12-07 | see `git log` (Refs: X9.2) | self | `seed_starter`, opt-in compose service, 7 role manuals, ADR-X80 |
| X9.4 | Citizens see the status of every application and what to do next | 2026-12-07 | see `git log` (Refs: X9.4) | self | one `next_action`, tracker `progress`, to-do card, officer panel, ADR-X79 |
| X9.3 | Citizen account management (officer side) ★ | 2026-12-07 | see `git log` (Refs: X9.3) | in-session phase-reviewer + independent review 2026-12-07 (pass with fixes, 0 high; mediums fixed in `494ac11`) | 8 permissions, 6 events, profile page with 7 tabs, realm `editUsernameAllowed`, ADR-X78 |
| X9.1 | End-to-end check of every module ★ | 2026-12-07 | see `git log` (Refs: X9.1) | self + independent review 2026-12-07 (pass with fixes) | 4 new specs, licensing spec completed, 4 bugs fixed (1 product); `make e2e` green twice in a row (68 + 68); the dev-database wipe by the conftest flush fixed |
| XR-6 | Close of the XR pass (full `make ci` + `make e2e`) | 2026-12-07 | see `git log` (Refs: XR-6 review) | self | `make ci` green (3446 / 820, coverage 93.67 %); `make e2e` 62 passed, 1 red (licensing, X9.1); `parallel-lint.sh` fixed, 5 e2e specs repaired; tag `xr-reviewed` |
| XR-5 | Review of H1 (homepage, prefix) | 2026-12-07 | see `git log` (Refs: H1 review) | 1 `subphase-auditor` | PASS WITH FIXES: 8 fixed (chooser honours `kind`, track link, nginx-test, config default + test, 404 page, API base under prefix, honest Blockers); frontend/e2e/nginx checks green; no migration |
| XR-2 | Review of X6.1 ★, X6.2, X6.3 | 2026-12-07 | see `git log` (Refs: X6.1 review, X6.2 review, X6.3 review) | **X6.1 ★ independent review done** (`phase-reviewer`) + 3 `subphase-auditor` | PASS WITH FIXES: 16 bugs fixed, ADR-X77, migration `licensing/0009`; touched apps 1710 passed |
| H1 | Public homepage for the DSCC E-Rickshaw system | 2026-12-05 | `d0363c8` (Refs: H1) | self-review | manual test pending; ADR-X67, ADR-X68, ADR-X69; **no migration, no new permission, no new setting**; the static site in `homepage/` (nine pages, the content in `homepage/content/*.json`, the fonts bundled, no framework and no third-party host); the runtime configuration generated at container start (six `HOME_*` variables); the citizen origin's root is now the homepage (the old `/` → `/citizen/` redirect is gone); `VITE_BASE_PATH` for the `/erickshaw/` prefix; `make up-prefix` and `docs/DEPLOY_SPECTRUMBD.md`; **verified after the commit** (11 e2e specs, every route 200, the security headers, the rendered `config.js`) |
| **M pack** | The Phase M pack (the DSCC Officer mobile app's documents, prompts and commands) | 2026-12-05 | `790ea62` (Refs: M) | self-review | **no application code** — the Flutter project is created in M0.1, by the human, in Kilo Code, with the Flutter toolchain, `adb` and a phone; `mobileapp/` (15 documents and the eleven prompts under `docs/prompts/`), `.kilo/commands/` (`/m-where`, `/m-subphase`, `/m-check`, `/m-audit`) and `README_MOBILE.md`; **not in Revision X** — it comes after the tag `revision-X` |
| X8.2 | Real Bulk SMS (sendmysms.net), the OTP at registration and the text next to every e-mail | 2026-12-05 | see `git log` (Refs: X8.2) | self-review (the independent review ★ is a fresh session, ADR-X20) | manual test pending; ADR-X64, ADR-X65, ADR-X66; migrations `notify/0005` (the SMS outbox) and `notify/0006` (`Template.is_edited`); permission `notification.sms_log_view`; settings `SMS_API_URL`, `SMS_API_USER`, `SMS_API_KEY`, `SMS_HTTP_METHOD`, `SMS_TIMEOUT_SECONDS`, `SMS_MAX_CHARS`, `SMS_PHONE_FORMAT`, `SMS_SENDER_PREFIX`, `SMS_RETRY_MAX`, `SMS_LOW_CREDIT_ALERT_EMAIL`, `OTP_TTL_MINUTES`, `OTP_LENGTH`, `OTP_MAX_ATTEMPTS`, `OTP_RESEND_SECONDS`, `OTP_MAX_SMS_PER_PHONE_PER_HOUR`, `SMS_ENABLED`; the outcome contract (`OK` / `PROVIDER_FAULT` / `PERMANENT` / `RETRY`); 85 short English texts in one place; the texts are English and the values they read are English too |
| X7.3 | Garage licences in registration and the map | 2026-12-04 | see `git log` (Refs: X7.3) | self-review | manual test pending; ADR-X59; migration `geo/0010` (the demo places' licences); **no new permission and no new setting**; the registration picks only licensed garages (the licence decides, not the mirror column), no manual garage creation (`GARAGE_CREATION_RETIRED`), the garage's licence columns are read-only, the licence's number is shown on the garages list, the pickers, the officer's garage options, the citizen's list and the map (which colours the markers by the licence's status), and the hub report is queued at the issue |
| X7.2 | Garage and charging: the site visit, the CRO's decision, the licences | 2026-12-04 | see `git log` (Refs: X7.2) | self-review | manual test pending; ADR-X58; migration `geo/0009` (`Garage.licence_no` and `Garage.licence_valid_to`); **no new permission and no new setting**; 3 events (`garage.licence_fee_due`, `garage.licence_issued`, `garage.licence_expired`); the chain `SUBMIT → VERIFICATION → SITE_VISIT → DECISION (cro, VISIT_DONE + CHECKLISTS_PASSED) → LICENCE_FEE (GAR_LIC and/or CHG_LIC on one invoice) → ISSUE`; one application may issue **two** licences and creates the two places with them; the renewal moves the place's last day with it; the expiry hides the garage, flags its vehicles and tells the owner; the inspector's list `/garage/site-visit`; the backend suite **3177 passed, 4 skipped, 0 failed** and the frontend **125 files / 789 tests passed** |
| X7.1 | Garage and charging point licence: the application and the verification | 2026-12-04 | see `git log` (Refs: X7.1) | self-review | manual test pending; ADR-X56; migration `geo/0008` (`ChargingPoint.owner_person`); no new permission and no new setting; 3 events (`garage.fee_due`, `garage.returned`, `garage.approved`); the chain `SUBMIT → VERIFICATION (licence_verification_officer, DOCS_VERIFIED) → SITE_VISIT (garage_inspector)`; the module owns its form; the per-NID limits are GARAGE and/or CHARGING by the ticks |
| X6.3 | Driving licence: the issue, the lifecycle, the retirement of the old card | 2026-12-04 | see `git log` (Refs: X6.3) | self-review (the independent review of X6.1 is still a fresh session, ADR-X20) | manual test pending; ADR-X54; **no new migration** (everything reuses the X3.1 licence models); 2 settings (`DL_RENEWAL_REQUIRES_MEDICAL`, `DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT`); 1 event (`driving.licence_issued`); the chain `SUBMIT → LEARNER_FEE → VERIFICATION → ISSUE(LEARNER) → EXAM → LICENCE_FEE(DL_LIC) → DECISION(dl_issuing_officer) → ISSUE_LICENCE(DRIVING)`; the `DRIVER_CARD` type is retired for new work (the old data stays readable) |
| X6.2 | Driving exam: slots, scores, retakes | 2026-12-04 | see `git log` (Refs: X6.2) | self-review (the independent review of X6.1 is still a fresh session, ADR-X20) | manual test pending; ADR-X53; migration `driving/0001` (`DrivingExamAttempt`); 3 settings (`DL_RETAKE_WAIT_DAYS`, `DL_MAX_ATTEMPTS`, `DL_MISSED_COUNTS_AS_ATTEMPT`); 1 event (`driving.exam_result`); the chain `SUBMIT → LEARNER_FEE → VERIFICATION → ISSUE(LEARNER) → EXAM`; the exam is **after** the permit |
| X6.1 | Driving licence: the learner permit ★ | 2026-12-04 | `9e43c8d` (Refs: X6.1) | self-review (the independent review is a fresh session, ADR-X20) | manual test pending; ADR-X51; no new model or migration (the module reuses `licensing.Licence`); 3 settings (`DL_MIN_AGE`, `DL_REQUIRE_EDUCATION`, `DL_REQUIRE_TRAINING`); 3 events (`driving.fee_due`, `driving.returned`, `driving.approved`); the chain `SUBMIT → LEARNER_FEE → VERIFICATION → ISSUE(LEARNER)` |
| X5.5 | Manufacturer reports | 2026-12-03 | `ce52d9f` (Refs: X5.5) | self-review; **X5 audit 2026-12-04: 4 bugs and 1 gap fixed** (the Police read every manufacturer's NIDs, the closed sale, the MANUFACTURER scope on the wrong column, the unbounded endpoints; the model's status surfaced) | manual test pending; ADR-X46, ADR-X49, ADR-X50; migration `reports/0005`; 2 fixed reports; dataset `MODEL_LICENCES`; no new permission (149) |
| X5.4 | Chassis protection ★ | 2026-12-03 | see `git log` (Refs: X5.4) | in-session `phase-reviewer`: PASS WITH FIXES (0 high, 6 medium, 10 low; mediums fixed except the staff exemption of M5, left to the human; 5 lows fixed); X5 audit 2026-12-04: PASS (the reserved-then-frozen case checked, no defect) | manual test pending; ADR-X44; migrations `fleet/0024`, `licensing/0007`; permissions `manufacturer.sales`, `chassis.unfreeze`; 3 settings; 2 events |
| X5.3 | Manufacturer renewal, more models, quota | 2026-12-03 | see `git log` (Refs: X5.3) | self-review; X5 audit 2026-12-04: PASS (the migrations now reverse-tested) | manual test pending; ADR-X43; migrations `fleet/0022`, `0023` (data), `iam/0021` (data), `licensing/0006`; setting `MODEL_APPROVAL_REQUIRES_VISIT`; permission `manufacturer.apply` replaces `model.review` |
| X5.2 | Manufacturer: committee, factory visit, licence and account ★ | 2026-12-03 | see `git log` (Refs: X5.2) | in-session `phase-reviewer`: PASS WITH FIXES (1 high, 5 medium, 9 low; high, M2–M5 and 3 lows fixed, M1 to the human); X5 audit 2026-12-04: PASS (the PUSH channels checked, no defect) | manual test pending; ADR-X42; migration `licensing/0005`; browser spec `manufacturer.spec.ts` |
| X5.1 | Manufacturer licence application ★ | 2026-12-03 | see `git log` (Refs: X5.1) | in-session `phase-reviewer`: PASS WITH FIXES (0 high, 5 medium and 6 lows fixed); X5 audit 2026-12-04: PASS | manual test pending; ADR-X41; migrations `core/0016`, `manufacturing/0001`, `0002` (data) |
| X4.2 | Accidents and enforcement records on profiles and reports | 2026-12-03 | see `git log` (Refs: X4.2) | self-review | manual test pending; ADR-X39; migrations `enforcement/0008`–`0010` |
| X4.1 | Traffic cases and fines: filing, payer rules, citizen page ★ | 2026-12-03 | see `git log` (Refs: X4.1) | in-session `phase-reviewer`: PASS WITH FIXES (2 high, 3 medium, 7 low; all fixed); independent review 2026-12-03 with the X4 audit (session not cleared, fresh `phase-reviewer`): PASS WITH FIXES (1 high, 2 medium, 8 low), high, mediums and 5 lows fixed (`Refs: X4.1 review`) | manual test pending; ADR-X37; migrations `enforcement/0007`, `iam/0020`, `notify/0004` |
| X3.5 | Modules in the menu, settings and roles | 2026-12-02 | see `git log` (Refs: X3.5) | self-review | manual test pending; ADR-X35; no migration (`seed_permissions`, `seed_roles --add-missing`) |
| X3.4 | Committees: members, votes, chair decision, minutes ★ | 2026-12-02 | see `git log` (Refs: X3.4) | in-session `phase-reviewer`: PASS WITH FIXES (1 high, 5 medium fixed); independent review 2026-12-02 (session not cleared, fresh `phase-reviewer`): PASS WITH FIXES (0 high, 3 medium, 10 low), mediums and 4 lows fixed (`Refs: X3.4 review`) | manual test pending; ADR-X34; migrations `core/0015`, `iam/0017`–`0019`, `workflow/0019`, `licensing/0004` |
| X3.3 | Appointments and scored checklists ★ | 2026-12-02 | see `git log` (Refs: X3.3) | in-session `phase-reviewer`: PASS WITH FIXES (0 high, 8 medium fixed); independent review 2026-12-02 (fresh session): PASS WITH FIXES (0 high, 4 medium, 11 low), mediums and 5 lows fixed (`Refs: X3.3 review`) | manual test pending; ADR-X33; migrations `licensing/0003`, `core/0014` |
| X3.2 | Licence applications on the workflow engine ★ | 2026-12-02 | `5b1806e` (Refs: X3.2) | in-session `phase-reviewer`: PASS WITH FIXES (0 high, 5 medium fixed); independent review 2026-12-02 (session not cleared, fresh `phase-reviewer`): PASS WITH FIXES (0 high, 3 medium, 10 low), M2, M3 and 4 lows fixed, M1 documented (`Refs: X3.2 review`) | manual test pending; ADR-X32; migrations `finance/0019`, `workflow/0018` |
| X3.1 | Licence core: one licence record for all modules ★ | 2026-12-02 | see `git log` (Refs: X3.1) | in-session `phase-reviewer`: PASS WITH FIXES (1 high, 3 medium fixed); independent review 2026-12-02 (session not cleared, fresh `phase-reviewer`): PASS WITH FIXES (0 high, 2 medium, 6 low), mediums and 4 lows fixed (`Refs: X3.1 review`) | manual test pending; ADR-X31; migrations `licensing/0001`, `0002` (data), `fleet/0021` |
| X2.6 | Per-NID limits, national hub (mock) and the mock NID portal ★ | 2026-12-02 | see `git log` (Refs: X2.6) | in-session `phase-reviewer`: PASS WITH FIXES (0 high, 5 medium, 10 low), mediums fixed; independent review 2026-12-02 (session not cleared, fresh `phase-reviewer`): PASS WITH FIXES (0 high, 3 medium, 8 low), mediums and 4 lows fixed (`Refs: X2.6 review`) | manual test pending; ADR-X29; nidmock `hub/0001` |
| X2.5 | City identity settings | 2026-12-02 | see `git log` (Refs: X2.5) | self-review | manual test pending; ADR-X28; structural DSCC identifiers stay (multi-tenancy out of scope) |
| X2.4 | Blue Book in Bangla with cases and fines | 2026-12-02 | see `git log` (Refs: X2.4) | self-review | manual test pending; ADR-X27 (refresh in place, same number); `stash@{0}` kept untouched |
| X2.3 | Counter payments from the application screen | 2026-12-01 | see `git log` (Refs: X2.3) | self-review | manual test pending; one unexplained e2e flake (TODO X2.3 gaps) |
| X2.2 | Registration: driver optional, no manual chassis or garage, silent chassis lookup | 2026-12-01 | see `git log` (Refs: X2.2) | self-review | manual test pending |
| X2.1 | No masking anywhere ★ | 2026-12-01 | see `git log` (Refs: X2.1) | in-session `phase-reviewer`: PASS WITH FIXES (0 high, 4 medium), fixed; independent review 2026-12-01: PASS WITH FIXES (0 high, 2 medium, 8 low), **not fixed: deferred to TODO by the human** (`Refs: X2.1 review`) | manual test pending |
| X1.3 | Enforcement money: fine versions, invoices built once, locks, reversal ★ | 2026-12-01 | see `git log` (Refs: X1.3) | in-session `phase-reviewer`: PASS WITH FIXES, fixed; then independent review (session not cleared): PASS WITH FIXES, fixed (`Refs: X1.3 review`) | manual test pending |
| X1.4 | Loose ends: retired fee, REGULARISE, dead code, small bugs | 2026-12-01 | see `git log` (Refs: X1.4) | self-review | manual test pending |
| X1.5 | Close W8 and W11, make the documents true | 2026-12-01 | see `git log` (Refs: X1.5) | `subphase-auditor` ×3 + self | manual test pending |
| X1.1 | Security holes S1–S3, per-NID counting, throttles ★ | 2026-12-01 | see `git log` (Refs: X1.1) | in-session reviewer, then independent review 2026-12-01 (account A, session not cleared): PASS WITH FIXES, fixed (`Refs: X1.1 review`) | manual test pending |
| X0.3 | Revision X rules, ADRs, old prompts removed | 2026-11-30 | see `git log` (Refs: X0.3) | self | 64 prompts removed (P and R: built or superseded, in tag `pre-X`; W9, W10, W12: replaced by X4, X6, X7, X9.2); manual test pending |
| X0.2 | Shared memory, X-aware commands, shorter trackers | 2026-11-30 | see `git log` (Refs: X0.2) | self | `/catchup` instead of `/resume` (ADR-X-001); manual test pending |
| X0.1 | Merge kilocode into master, clean the repository | 2026-11-30 | `18c2874`, `aa51aed` (Refs: X0.1) | self: `make ci` green | `kilocode` deleted; tag `pre-X`; `stash@{0}` kept; manual test pending |
| X1.2 | Garage integrity: capacity lock, freed places, purge, dropped fields, approval gate | 2026-12-01 | see `git log` (Refs: X1.2) | self-review |

## Phases

| Phase | Status | Tag |
| --- | --- | --- |
| X0 Housekeeping and shared memory | done, audited (pass with deferred items); `/catchup` from both accounts not shown | `phase-X0`, `phase-X0-audited` |
| X1 Stabilise | **done, audited** (5/5; manual tests pending) | `phase-X1`, `phase-X1-audited`, `phase-W-closed` |
| X2 Agreed changes and foundations | **done, audited** (pass with deferred items; 6/6; manual tests pending) | `phase-X2`, `phase-X2-audited` |
| X3 Shared licensing engine | **done, audited** (pass with deferred items; 5/5; manual tests pending) | `phase-X3`, `phase-X3-audited` |
| X4 Traffic enforcement | **done, audited** (pass with deferred items; 2/2; manual tests pending) | `phase-X4`, `phase-X4-audited` |
| X5 Manufacturer licence and model approval | **done, audited, reviewed (XR-1, Sonnet)** (pass with deferred items; 5/5; 4 bugs and 1 gap fixed; manual tests pending) | `phase-X5`, `phase-X5-audited` |
| X6 Driving licence | **done (3/3), audited, reviewed (XR-2, 2026-12-07, Opus 5.5; X6.1 ★ independent review done)** — tag `phase-X6-audited` | X6.1 (the learner permit), X6.2 (the exam), X6.3 (the issue and the lifecycle) |
| X7 Garage and charging licence | **done (3/3), audited, reviewed (XR-3, Sonnet)** — 30 findings reported, 20 accepted, **all fixed**, nothing deferred; the report is `docs/reports/audit-phase-X7.md` | `phase-X7`, `phase-X7-audited` |
| X8 Reports and notifications | **done (2/2), audited and reviewed** (XR-4, 2026-12-07; tags `phase-X8`, `phase-X8-audited`; X8.2 ★ independent review done) | X8.1 (the thirteen reports, the filters, the exports and the screen), X8.2 (the real SMS gateway, the OTP at registration and the text next to every e-mail) |
| X9 Final check and documents | **done (4/4: X9.1, X9.3, X9.4, X9.2)** — tags `phase-X9`, `revision-X`; audited 2026-12-08 (`phase-X9-audited`) | exit check 2026-12-08: `make ci` green (backend 3540 passed, coverage 93.57 %, frontend 831), `make e2e` 69 passed twice |
| X10 Hardening, demo data, deployment | **in progress (6/7: X10.1–X10.6; tags `x10.3-audited`, `x10.6`)** — X10.1 ★ → X10.2 → X10.3 → X10.4 → X10.5 → X10.6 → X10.7; prompts `docs/prompts/X10.*.md` | exit check in `X_PLAYBOOK.md` Part D |
| X14 Assistant limits (1) ★ | **done (1/1)** — closed 2026-12-13, tag `phase-X14`; independent ★ review and `/audit-phase X14` owed | `docs/prompts/X14-assistant-scope.md` |
| X12 Three UI styles and the Appearance editor (7; X12.2 and X12.5 ★) | **7/7 done** — closed 2026-12-13, tag `phase-X12`; `/audit-phase X12` next | `docs/prompts/X12-ui-three-styles.md` |
| X13 Smart plates and chassis chips (5; X13.1 and X13.2 ★) | **built 5/5 (X13.1 to X13.5); close owed** — built with the simulator | `docs/prompts/X13-secure-plates-and-chassis-chips.md` |
| X10.8 (optional) | **not started** — homepage management; now needs X12 | `docs/prompts/X10.8-homepage-redesign.md` |
| X15 Local AI for officers (optional, 3; X15.2 ★) | **not started** — needs X14 | `docs/prompts/X15-local-ai-officer-assistant.md` |
| X11 Final review (optional, F0–F6) | **not started** — last of all, after the mobile app | `docs/prompts/X11-final-review.md` |
| **Mobile app (Phase M, citizens and officers)** | **in progress (7/17 built: M0.1–M1.3 audited, M2.1 built, not closed)** — M0–M7; built with Claude Code only; own memory in `mobileapp/STATUS.md` and `mobileapp/TODO.md`; on `master`, one session at a time, taking turns with the web track | `/m-audit M<n>` per phase; order in `docs/prompts/NEXT_ORDER.md` |

Earlier phases (0–5, R0–R5, W0–W8, W11): see the archive. Tags `phase-0`…`phase-3`, `phase-R2`…`phase-R5`, `phase-W1`…`phase-W7(-audited)`, `phase-W8-audited`, `pre-X`.

## Decisions

- **2026-12-11, the human:** the X10.7 live checks are done later (SMS provider problem); X14 starts now, before X10 is closed. This relaxes X14's "phase X10 closed" and ADR-X38's order for this one step.
- **2026-12-10, the human:** the order of the remaining work and the new phases X12–X15 and M7 (`docs/prompts/NEXT_ORDER.md`). X12 (three switchable styles) replaces the single nothi redesign.
- X10.1: ADR-X82 — the Reviewer is merged into the Officer; zones stay on the assignment, a role carries default zones; only the super admin edits the admin roles. **The human (2026-12-08) kept ADR-R-022:** the DSCC admin keeps finance and approval rights and the override; the prompt's "no finance or approval" line is not built.
- X8.2: ADR-X66 (the human, 2026-12-05): the one-time code at registration comes by SMS **or** by e-mail, as the citizen chooses; a code at **login** by SMS needs a Keycloak authenticator provider and is **not** built — recorded as a gap.
- X8.2: ADR-X65 (the human, 2026-12-05): **every** event that sends an e-mail also sends a short text; the texts live in one place (`apps/notify/sms_texts.py`) and the seed never overwrites an edited one. The vehicle owner, who is told for information only (X4.1), is left out of the text messages.
- X8.2: ADR-X64 (the human, 2026-12-05): a send answers with an **outcome**, not with an exception — the gateway's fault, a permanent fault and a retry are three different things; a wrong key or no credit is never retried and the administrator is told once an hour.
- X7.1: ADR-X56 (builder's judgement): the garage application has its own chain, its own form and its own papers; the generic engine's tests now ride on the types that still carry it (the renewal and the manufacturer) — nothing weakened.
- X5.5: ADR-X50 (the X5 audit, builder's judgement): the production row shows the approved model's own status beside the licence's status, and each has its own filter.
- X5.5: ADR-X49 (the X5 audit): the X5.5 reports belong to the DSCC and the manufacturers — the permission alone is not enough, because the rows carry the NIDs; only a current sale is a sale.
- X5.5: ADR-X46 (builder's judgement): the report rows are grouped by the approved model; the quota comes from the licence and the chassis counts from the chassis rows; a model without a licence is listed with an empty quota; the two new reports are readable with `report.operations` or `page.manufacturer` (no new permission).
- X5.4: ADR-X44 (builder's judgement): one quota place per manufacturer chassis; only a free chassis is frozen by wrong codes; a pass (not a failure) needs every part number answered; staff records are outside the manufacturer rules (for the human to confirm).
- X5.3: ADR-X43 (builder's judgement): the company is the applicant; the chair's number is added to a quota; a model test for a larger quota only if the committee starts one; the portal's direct model creation and `model.review` are retired.
- X5.2: ADR-X42. **The human:** the company login uses the company contact e-mail. Builder's judgement: gates on approval, committee-signed checklists, secretary records the visit, quota, no payment-transaction issue. Open for the human: M1.
- X5.1: ADR-X41 (builder's judgement): the form stays on the application until X5.2; a manufacturer chain with a committee round; issue waits for the company.
- **2026-12-03, the human (X4 audit, ADR-X40):** when a driver pays, the repeat fine follows that driver's own history.
- X4.2: ADR-X39 (builder's judgement): accident vehicles and people in their own rows; one status chain with `accident.manage`; history follows the reader's rights; the inspector sees the vehicle without names.
- **2026-12-03, the human (ADR-X38):** independent ★ reviews happen at the end of their phase, with the phase audit, not before the next sub-phase.
- X4.1: ADR-X37 (builder's judgement, for the human to confirm): one case per offence; the unpaid-fine block leaves annual renewal payments and requests under way alone; a refunded fine is not billed again.
- Revision X: ADR-X01…X10, ADR-X-001 and ADR-X25…X35 (X35 modules; X34 licence committees, with the human's two decisions of 2026-12-02: the DSCC admin manages Committee accounts too, and officers see votes early; X30 staff vehicle create, X31 one licence record, X32 licence applications on the engine, X33 appointments and checklists; the manufacturer licence's typed number and date are its mirror) (`docs/DECISIONS.md`; X26 counter payments, X27 the Blue Book is refreshed in place with the same number, X28 the city identity is a setting, X29 per-NID limits of every kind and the national hub of hashes and counts). Rule 19 decided 2026-12-01: citizens may see the NID of drivers staff entered (ADR-X24 (8) stands).
- P and R prompts removed: built or superseded, kept in git (tag `pre-X`). W9, W10 and W12 prompts replaced by X4, X6, X7 and X9.2.

## Blockers / waiting on DSCC or the human

- ~~Decide (audit X1): staff receipt permissions~~ **decided 2026-12-01: both permissions (ADR-X26)**; built in X2.3.

- **The human:** the pending manual tests (TODO.md).
- **DSCC:** does the end of the economic life forgive overdue renewal years (today: yes); confirm wards 7, 63, 73 and give official boundary data; the BIN; official text of the card rules; Tax = 0; pending fees and holidays. More in TODO.md, "Open questions for DSCC".
- **Not fixable by code alone:** real payment, SMS, push and NID providers (accounts, documents, keys).
- A server running the first W10 code must be updated or stopped (a police user could mark any invoice paid).

## Session log (last 10)

| Date | Sub-phase | What happened |
| --- | --- | --- |
| 2026-12-13 | **Phase X14 closed** (tag `phase-X14`) | Exit check: 131 assistant tests (red-team ≥ 60 asserted), `make ci` reused from X13.1 (it contains X14). Owed: ★ review and `/audit-phase X14`. |
| 2026-12-13 | X13.5 (done) | Reports 14 to 17, `watch.hit` message, manuals, reader browser spec; `make ci` green |
| 2026-12-13 | X13.4 (done) | UHF reader gateway: signed ingest per reader, eight read rules, watch list (only a person closes an event), Readers tab, Watch page; `make ci` green |
| 2026-12-13 | X13.3 (done) | Smart plates: `PlateOrder`, bind, three-way fit check gating the handover, levels, duplicate plate, old plates, Plates tab; `make ci` and `make e2e` green |
| 2026-12-13 | X13.2 (done) | Chassis chips: allocation (model quota), signed hand-over, install, inspection check (closed tamper loop needed; freeze, one alert), roadside, replacement; reviewer: untied chip on import paths fixed in `create_chassis`; disk was full once (build cache pruned) |
| 2026-12-13 | X13.1 (done) | Tag security core: NXP vectors, keys, registry, verification, simulator, `tag_sim`, Tags page; reviewer's 6 medium findings fixed |
| 2026-12-13 | **Phase X12 closed** (tag `phase-X12`) | Exit check: classic, nothi and poth full suites green twice in a row, `make ci` green. Owed: `/audit-phase X12`, ★ reviews of X12.2 and X12.5. |
| 2026-12-13 | X12.7 (done) | Whole suite green in nothi and poth (`FULL=1`), print, first-visit hold, pictures in `docs/images/ui-styles/`, DEPLOY §23. **Needs you:** show the three looks to two colleagues; recolour Path's primary to DSCC's red and restore; keyboard in the Path inbox (MANUALS §28). |
| 2026-12-13 | X12.6 (done) | Citizen home in poth (yellow "এখন আপনার কাজ" card, journey line, small cards, four tiles) and nothi (ticket, route, ledger, numbered services); homepage in poth and nothi (`?ui=`, `HOME_UI`). **Needs you:** `?ui=poth` and `?ui=nothi` walk-through as a citizen and on the homepage (MANUALS §27). |
| 2026-12-12 | X12.5 (done) | Poth dashboard (stat row, transit line, my tasks, zone lines), split inbox with J K A R and `?selected=`, facet registers (vehicles, owners, drivers, licences), `state=OPEN`/`due_on`/`step` task filters, pipeline `service`/`steps`. **Needs you:** `?ui=poth` walk-through (MANUALS §26). Independent ★ review at the end of X12. |
| 2026-12-12 | X12.4 (done) | Nothi dashboard (lede, ledger, my desk, zone bars, ink bars), file view for the review and application pages, filter sentences on four registers. **Needs you:** `?ui=nothi` walk-through (MANUALS §25) |
| 2026-12-12 | X12.3 (done) | Poth and nothi officer frames, citizen frames, drawers, command palette with pages, `formatBanglaCalendar`; the same menu for all styles (tested); e2e at four widths. **Needs you:** every portal at 1440 / 1024 / 768 / 360 px |
| 2026-12-12 | X12.2 (done) | `AppearanceTheme` and `core/0019`, token validation and the contrast gate (14 pairs), `appearance.css` with ETag, permissions `appearance.manage` / `appearance.publish`, editor with live preview, history, restore; reviewer findings fixed; `make ci` green (3963 / 902), `make e2e` 83. **Needs you:** the four manual tests |
| 2026-12-12 | X12.1 (done) | Appearance settings and permission, public config, `ui_style` on the account (audited), style provider and switch, palettes, fonts per style, base elements, `make e2e-style`; `make ci` green (3909 / 894), `make e2e` 81. **Needs you:** the three manual tests |
| 2026-12-11 | X14 (done) | Two assistant endpoints, citizen refusal guard, officer lookups with audit; the review's 2 medium and 8 low findings fixed; `make ci` green (3897 / 877), `make e2e` 79. **Needs you:** the three manual tests; independent review owed |
| 2026-12-11 | X10.7 (in progress) | Preflight, number guard, fixes (empty number sent, SMS-off sign-up, tests could use the real key), checklist; `make ci` green (3863 / 876); `make e2e` 78 + 1 fixed spec. **Needs you:** the 8 live checks |
| 2026-12-10 | Next prompts (housekeeping, done) | Prompts for X12–X15 and M7.1 taken in; playbook, slash commands, indexes and trackers updated; committed, **not pushed** |
| 2026-12-10 | DOC1 (documentation task, done) | `make docs-shots` → `dist/docs-screens.zip`: 90 images (en 38, bn 38, PDF 6, mobile 8) for the proposal and the manual; 8 skipped (not built). Product issues seen are in TODO.md Follow-ups. **Needs you:** look through the images, upload the zip. |
| 2026-12-10 | X10.5 follow-up (done) | Checked against the prompt: fallback contact link, homepage FAQ widget, unanswered-questions screen built; hygiene hook exempts the human's PNG; sample garages raised to capacity 200 in the dev DB; `make ci` green (3851 / 876, 93.74 %), `make e2e` 79 passed |
| 2026-12-09 | X10.5 (done) | Help assistant built (rule engine, 2 banks of 140, data intents, log, widget); matcher 51/51; two bugs of mine found by the suites and fixed (leaked reply fields, footer overlap); hygiene and 7 e2e specs blocked by environment (TODO.md) |
| 2026-12-09 | Mobile app: M0.1–M1.3 done and on the live server; M2.1 committed with targeted tests only. Resume: `mobileapp/INSTRUCTIONS.md` §0. |
| 2026-12-09 | X10.6 (done) | Guide, rehearsal, production bugs fixed; deployed to 36.255.69.12 by IP, then moved to `https://spectrumbd.net/erickshaw/`; demo data loaded |
| 2026-12-09 | X10.4 (done) | Demo seed, administrators from `.env`, compose profile; `make ci` and `make e2e` green; X10.5 skipped, X10.6 started |
