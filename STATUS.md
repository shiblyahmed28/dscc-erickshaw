# STATUS.md — where the project stands

> Updated at the end of every sub-phase and phase, and before any session stops with unfinished work. Read after `CONTEXT_CLAUDE.md`. Keep it short (session log: last 10). History before Revision X: [`docs/archive/STATUS-before-X.md`](docs/archive/STATUS-before-X.md).

## Progress at a glance (updated 2026-12-10)

| Part | Done | Left | Where it runs |
| --- | --- | --- | --- |
| **Web system** (API, citizen portal, officer portal, field PWA, homepage) | **Revision X: 38 of 38 sub-phases** (X0–X9, audited) **+ X10: 6 of 7** (X10.1–X10.6; X10.5 also had its follow-up) | **X10.7** real SMS and OTP test; optional **X10.8** homepage redesign and **X11** final review; the human's manual tests; the X10.1 ★ independent review and `/audit-phase X10` at the end of X10 | Dev stack on the laptop. The demonstration VM `https://spectrumbd.net/erickshaw/` runs the older commit `b38798a`: X10.5 and its follow-up are **not deployed yet** |
| **Mobile app** (`mobileapp/`, Flutter, Android first) | **7 of 16 sub-phases built:** M0.1–M0.3, M1.1–M1.3 (audited) and M2.1 (built; its full gate is not finished) | M2.1 gate, then M2.2, M3.1–M3.3, M4.1–M4.3, M5.1, M6.1; the 📱 phone checks are the human's | Emulator only; a test APK for the live server is on the laptop (`mobileapp/dist/`, git-ignored). Nothing tried on a real phone yet |

**Web, last full gates (2026-12-10, on `aece7cb`):** `make ci` green as one command (backend 3851 passed, 4 skipped, coverage 93.74 %; frontend 876 passed; build ok) and `make e2e` 79 passed. **Mobile, 2026-12-10:** `make mobile-check` green (format, analyze, 107 tests).

**What the mobile app can do today:** sign in as an officer or a citizen (Keycloak, wrong-role screen, sign-out), switch Bangla/English, set the server, **officer:** scan a QR or type a token, open vehicle/owner/driver profiles with photos and unpaid fines, **file a traffic case** with photos. **Not yet:** officer home, search, my cases and tasks (M2.2); every citizen screen after sign-in (sign-up, home, applications, payments and fines, registration, driving and garage applications, vehicles and licences); release build; live-server sync test.

## Temporary setting to change later

**TEMPORARY, change before go-live (ADR-X93, the human, 2026-12-08):** the System setting **Demo: inspections on any date** (`DEMO_ANY_INSPECTION_DATE`) is **ON in the dev database**, for full end-to-end demonstrations in one sitting. Switch it off in the System settings screen; details in TODO.md "Remove or switch off before go-live". The slot-list part of it came after commit `a56f781` and was checked with targeted tests only (109 passed), at the human's request: no full `make ci` or `make e2e` since.

## Now

| | |
| --- | --- |
| Current phase | **H1 Public homepage** (built and **committed** 2026-12-05 as `d0363c8`; the human's manual tests and `make ci` are the gate) · **X8 Reports and notifications** (X8.1 and X8.2 built; the phase audit **deferred** by the human) · **X7 Garage and charging licence is 3/3 — the phase is complete and audited** (tag `phase-X7-audited`) · **X6 Driving licence is 3/3 — the phase is complete and audited** (tag `phase-X6-audited`) · progress **`Revision X: 36/36`** · X5 closed (5/5, tag `phase-X5`) and **audited** (tag `phase-X5-audited`) |
| Last completed sub-phase | **X10.5** (2026-12-09, follow-up and full gates 2026-12-10) — help assistant without an AI model, citizen and officer, Bangla and English, now also on the homepage and with an admin screen for unanswered questions (ADR-X102; migration `assistant/0001`). Before it **X10.6** (2026-12-09) — VM deployment guide, rehearsal, and the deployment itself to `https://spectrumbd.net/erickshaw/` (ADR-X99–X101). No migration. |
| Previous sub-phase | **X10.6** (2026-12-09) — VM deployment guide and deployment (ADR-X99–X101). |
| In progress | **Mobile app M2.1** (2026-12-09): built and committed, full `make ci` and `make e2e` still to pass — resume from `mobileapp/INSTRUCTIONS.md` §0. X10.5 is built and committed (see Last completed). A **demonstration** runs on the VM (`DEPLOY.md`), upgraded to commit `b38798a` for the mobile app. |
| **Next sub-phase** | **Master (X):** **X10.7** real SMS and OTP test (`docs/prompts/X10.7-real-sms-otp-test.md`). **Mobile (Phase M):** M0.1 and M0.2 are safe any time. |
| Git | **one branch, `master`** (2026-12-07: `puku` fast-forwarded into `master` and deleted, tag `pre-review`; ADR-X45 reversed; tag `pre-X`) · `stash@{0}` kept, local only (TODO.md, X0.1) |
| `make ci` on last commit | **2026-12-10 (X10.5 and its follow-up): `make ci` green as one command** — hygiene, lint, migrations, backend 3851 passed / 4 skipped / 93.74 %, frontend 876 passed, build; **`make e2e` 79 passed**, none skipped or flaky. Earlier, 2026-12-09 (X10.5): every gate green except `hygiene` (the human's staged 6 MB `docs/images/erickshaw.png` fails the large-file hook; run separately: lint, migrations, docs, homepage, backend 3848 passed / 4 skipped / 93.74 %, frontend 872 passed, build) · `make e2e`: 70 of 78 passed, then the shell spec fixed and re-run green; **7 specs fail only because the dev database's garages are full** (TODO.md X10.5). Earlier: **2026-12-09 (X10.6): green** — backend 3699 passed, 4 skipped, coverage 93.68 %; frontend 860 passed; `make e2e` 76 passed; `make e2e-prefix` 6 passed. The last changes to the production compose file and `scripts/vm/` came after that run: checked by `make hygiene` and used for the real deployment. |
| Before Revision X | W0–W7 built and audited; W8 built and audited (manual tests pending); W9–W11 partly built (rebuilt by X4, X6, X7) |

## Next to-do (top 3, from TODO.md)

- 0. **The human:** X10.5 manual tests (CHANGELOG `[X10.5]` and `[X10.5 follow-up]`: homepage chat, *Contact* link, *Assistant questions* screen). The staged `docs/images/erickshaw.png` is exempt from the large-file hook; commit it when you want.
- 1. **The human, on the VM:** the X10.6 manual tests (TODO.md); then **X10.7** real SMS and OTP test. Still open: X10.4 `make up-demo` and the X10.3 workflows 1, 6, 8, 9.
- 2. **The human's X10.2 manual tests** (CHANGELOG `[X10.2]`; first empty the `PUBLIC_BASE_URL` line in `.env`, DEPLOY §20) **and X10.1 manual tests:** the menu of each seeded role; "Driving desk Zone-1" with a test user and a Manufacturer URL (অনুমতি নেই); change the role and refresh. On an existing server, after pulling: `make migrate`, then `seed_roles --add-missing`, `seed_policies`, `seed_templates`.
- 3. **At the end of phase X10:** the independent ★ review of X10.1 in a fresh session (`phase-reviewer`), then `/audit-phase X10`. Older open items: the H1 and X8.2 manual tests, the sendmysms.net key (TODO.md).

## In progress

Nothing open for X10.5. **Mobile app M2.1** (2026-12-09): built and committed, full `make ci` and `make e2e` still to pass — resume from `mobileapp/INSTRUCTIONS.md` §0.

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
| X10 Hardening, demo data, deployment | **in progress (6/7: X10.1–X10.6; tags `x10.3-audited`, `x10.6`)** — X10.1 ★ → X10.2 → X10.3 → X10.4 → X10.5 → X10.6 → X10.7; prompts `docs/prompts/X10.*.md` | exit check in `X10_PLAYBOOK_ADDITIONS.md` (to merge into the playbook) |
| X10.8 / X11 (optional) | **not started** — homepage redesign; final review (blocks F0–F6) | independent of X10.1–X10.7; X11 last |
| **Mobile app (Phase M, citizens and officers)** | **in progress (7/16 built: M0.1–M1.3 audited, M2.1 built with its gate open)** — M0–M6; built with Claude Code only; own memory in `mobileapp/STATUS.md` and `mobileapp/TODO.md`; on `master`, one session at a time, taking turns with X10 | `/m-audit M<n>` per phase; order in TODO.md "Order of X10 and the mobile app" |

Earlier phases (0–5, R0–R5, W0–W8, W11): see the archive. Tags `phase-0`…`phase-3`, `phase-R2`…`phase-R5`, `phase-W1`…`phase-W7(-audited)`, `phase-W8-audited`, `pre-X`.

## Decisions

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
| 2026-12-10 | X10.5 follow-up (done) | Checked against the prompt: fallback contact link, homepage FAQ widget, unanswered-questions screen built; hygiene hook exempts the human's PNG; sample garages raised to capacity 200 in the dev DB; `make ci` green (3851 / 876, 93.74 %), `make e2e` 79 passed |
| 2026-12-09 | X10.5 (done) | Help assistant built (rule engine, 2 banks of 140, data intents, log, widget); matcher 51/51; two bugs of mine found by the suites and fixed (leaked reply fields, footer overlap); hygiene and 7 e2e specs blocked by environment (TODO.md) |
| 2026-12-09 | Mobile app: M0.1–M1.3 done and on the live server; M2.1 committed with targeted tests only. Resume: `mobileapp/INSTRUCTIONS.md` §0. |
| 2026-12-09 | X10.6 (done) | Guide, rehearsal, production bugs fixed; deployed to 36.255.69.12 by IP, then moved to `https://spectrumbd.net/erickshaw/`; demo data loaded |
| 2026-12-09 | X10.4 (done) | Demo seed, administrators from `.env`, compose profile; `make ci` and `make e2e` green; X10.5 skipped, X10.6 started |
| 2026-12-09 | X10.3 A6 (done) | `make migrate && make seed` (nothing new), `make ci` green (3681 / 860, 93.61 %), `make e2e` 76 passed twice; report, tag `x10.3-audited` |
| 2026-12-09 | X10.3 A3–A5 | 10 high/medium fixed (chassis buyer, per-NID kinds, expired places, garage ward, learner permit, revenue states, sms-test, SMS link, prod /assets/, front proxy doc, homepage switch); super admin opens the manufacturer models page; `make ci` green (3681 / 860) |
| 2026-12-09 | X10.3 A2 | 4 medium fixed (fees before issue/renewal, renew 409, negative readings, `SETTINGS_ANY`); `make ci` green (3669 / 858) |
| 2026-12-08 | X10.3 A1 | X1–X2 audited; 11 medium bugs fixed (ADR-X94–X96), `8bffb41`; `make ci` green; X0 and browser exit checks not run |
| 2026-12-09 | X10.3 A6 (part) | Workflow map and specs for workflows 3, 4, 6–10, 13 (green alone); walk committee retired; workflow 1 red on the card signatory; `make ci`/`make e2e` not run yet |
| 2026-12-08 | Fresh-database walk | Dev database emptied (backup kept); workflows walked again; bugs fixed (ADR-X88–X92); documents updated; nothing committed |
| 2026-12-08 | Manual testing | Every main workflow walked in a browser; two security and several blocking bugs fixed (ADR-X84–X87); `MANUAL_TESTING.md`, `MANUAL_TEST.md`; nothing committed |
| 2026-12-08 | X10.2 | Ports from `.env`, nidmock on 8030 with a new UI; `make ci`, `make e2e` (74) and the other-ports run (35) green |
| 2026-12-08 | X10.1 ★ | Reviewer merged into Officer, role default zones, role editor, HomeGate, RBAC tests (endpoint walk, matrix, zones, migrations), e2e custom role; police API root closed; copy-from bug fixed; the human kept ADR-R-022; in-session review pass with fixes. |
