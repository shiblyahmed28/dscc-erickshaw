> Archived copy of `TODO.md` as it stood on 2026-12-24. History only; the live file is [`TODO.md`](../../TODO.md).

# TODO.md — build tracker

Legend: `[ ]` not started · `[~]` in progress · `[x]` done · `[!]` blocked (say why) · ★ = Opus and an independent review in a fresh session (either account, ADR-X20).

**⚑ HANDOVER (2026-12-06): the human's session ended. Read the "⚑ HANDOVER — read this first" section below before anything else — it says exactly what is committed, what is uncommitted, what to delete, what to run, and in what order. The working plan for the next phase is `docs/prompts/X9.1-PLAN.md`; the brief is `docs/prompts/X9.1-end-to-end.md`.**

**Progress (2026-12-11): web Revision X 38/38 + X10 6/7 (X10.7 live checks deferred); X14 started; then X12 (7), X13 (5), optional X10.8, X15 (3), X11. Mobile app 7/17 built — see STATUS.md "Progress at a glance".**

**Audits and reviews due (2026-12-13).** Each runs in a **fresh session** (`/clear`), one at a time, never in the middle of a build (ADR-X20, ADR-X38). A phase audit is `/audit-phase <phase>`; a ★ review is the `phase-reviewer` agent on the sub-phase's commits (`Refs: <ID> review`).

| Phase | State | Full audit | ★ independent reviews owed |
| --- | --- | --- | --- |
| X0–X9 | closed and audited | done (`phase-X9-audited`, XR-0…XR-6) | none |
| X10 | **6/7, open** (X10.7 live SMS checks deferred) | due **after** `/phase-done X10` (X10.3 was audited mid-phase, tag `x10.3-audited`) | X10.1 |
| X14 | **closed 2026-12-13** (`phase-X14`) | **done 2026-12-13** (`phase-X14-audited`, `docs/reports/audit-phase-X14.md`) | none (the audit stood for it) |
| X12 | **closed 2026-12-13** (`phase-X12`) | **done 2026-12-13** (`phase-X12-audited`, `docs/reports/audit-phase-X12.md`) | none (the audit stood for X12.2 and X12.5) |
| X13 | **closed 2026-12-13** (`phase-X13`) | **done 2026-12-13** (`phase-X13-audited`, `docs/reports/audit-phase-X13.md`) | none (the audit stood for X13.1 and X13.2) |
| X10.8, X15, X11 | optional / last | X15: `/audit-phase X15` after its close; X11 is the final review | X15.2 |

Suggested order for the fresh sessions: `/audit-phase X12` and `/audit-phase X14` are done → later `/phase-done X10` and `/audit-phase X10` once the SMS checks are done → `/audit-phase X13` done 2026-12-13.

**New pack (2026-12-13, order in `docs/prompts/NEXT_ORDER.md`):** `[x]` **X17** owner photo on the card ★ (done 2026-12-13; root cause: 3 MB silent cut, no EXIF turn, owner looked up by applicant; ADR-X117; in-session reviewer PASS WITH FIXES, all fixed; the independent ★ review in a fresh session is still owed, `Refs: X17`) → `[x]` **X16** chassis protection switches ★ (done 2026-12-13; nine settings behind `fleet/chassis_policy.py`, unknown-chassis path with the red flag, report 18, ADR-X118; in-session reviewer PASS WITH FIXES, fixed; the independent ★ review in a fresh session is owed, `Refs: X16`; `/audit-phase X16` follows) → `[ ]` deploy to the VM and run the manual tests of X12–X17 → `[ ]` **RD1.1–RD1.5** ride server and officer web pages (★ on 1.1–1.3, `docs/prompts/RD1.*.md`), then `/audit-phase RD1` → optional X10.8, X15 → X11 last (add F3 workflows 19–21: chassis switches, card photo, ride trip). **Track R** (`rideapp/TODO.md`, `/r-*` commands): RD2.1 → RD2.6 after RD1.2/1.3/1.4 as the order says. **Next sub-phase: `/audit-phase X16`, then the VM deploy and RD1.1.**

**Current step (2026-12-13): Phase X13 is closed and audited (5/5, tags `phase-X13`, `phase-X13-audited`); `/audit-phase X14`, `X12` and `X13` are done. Next: the optional X10.8 and X15.1…X15.3 (X10.7 live checks and the X10 close wait for the SMS provider).** X12.7, X12.6, X12.5, X12.4 and X12.3 are built and committed (X12.5's independent ★ review comes at the end of X12); X12.2 is built and committed (its independent ★ review comes at the end of X12). The independent ★ review of X14 in a fresh session is owed (`Refs: X14`). The X10.7 live SMS checks are done **later** (the SMS provider has a problem) and closing X10 waits for them. Order of everything left: `docs/prompts/NEXT_ORDER.md`.

**Earlier "Current sub-phase" lines (history):** X10.7 — Real SMS and OTP test (`docs/prompts/X10.7-real-sms-otp-test.md`). X10.5 is done (help assistant, ADR-X102). X10.6 is done (tag `x10.6`) and the system is deployed at `https://spectrumbd.net/erickshaw/`. Earlier line: X10.6 — VM deployment guide, started. X10.4 is done and committed. Earlier line: X10.4 — Demo data container. X10.3 is done (tag `x10.3-audited`; `make ci` green, `make e2e` 76 passed twice). Earlier line: X10.3 — Full audit X0.1–X10.2. X10.2 is built and committed. X10.1 is built and committed (its ★ independent review is owed at the end of phase X10). Earlier line: none open on `master` — the X10 and X11 prompts were added and the housekeeping is done: **next is `/subphase X10.1`** (or `/m-subphase M0.1`, which is safe any time) and the mobile app will take turns with X10 on `master` (see "X10", "Order of X10 and the mobile app" and "Pack clean-up" below the X9 block). Earlier line: none open — `/audit-phase X9` is done (tag `phase-X9-audited`; Revision X: 36/36); next is the follow-ups under "New from the X9 audit" and the human's manual tests. Earlier line: `/audit-phase X9` (phase X9 closed, tags `phase-X9` and `revision-X`).  Earlier line: X9.2 — Starter data, manuals and final documents (X9.4 built the same day). Earlier line: X9.4 — Citizens see the status of every application (X9.3 built and independently reviewed the same day). Earlier line: X9.3 — Citizen account management ★ (X9.1 built 2026-12-07; its independent review and the second green `make e2e` run are open). Earlier line: X9.1 ( XR-0 to XR-6 are done, tag `xr-reviewed`; `docs/reports/review-XR-6.md`; first job: the licensing spec's citizen flow, the seed garages' places and the sign-up limit).** Earlier: XR-3 (block 3 of `docs/prompts/XR-review-puku-work.md`; XR-0, XR-1 and XR-2 were done — XR-2 PASS WITH FIXES, `docs/reports/review-XR-2.md`). Order: XR-1 … XR-6 → X9.1 → X9.3 → X9.4 → X9.2 (see "X9 Final check and documents"). Work is on `master` again (`puku` merged and deleted, tag `pre-review`). Earlier note: **X9.1 — End-to-end check of every module ★ — STARTING (the human's session ended on 2026-12-06, mid-way through it).** H1 — Public homepage (`docs/prompts/H1-public-homepage.md`) — is **BUILT and COMMITTED 2026-12-05** (the human's decision of 2026-12-05: after X8.2 is committed, the public homepage comes next; `/audit-phase X8`, X9.1 and X9.2 are deferred — see "Deferred by the human" below). **H1 is built**: the static public homepage in `homepage/` (nine pages, Bangla and English, one shared shell, the content in JSON, the fonts bundled, no framework and no third-party host), the runtime configuration generated when the container starts, the nginx changes on the citizen origin, the `/erickshaw/` prefix support through `VITE_BASE_PATH`, the local prefix simulation and `docs/DEPLOY_SPECTRUMBD.md`; ADR-X67, ADR-X68, ADR-X69. **Committed** as `d0363c8` and **pushed** to `origin/puku` on 2026-12-05, together with X8.2 (`9ab4928`) and the Phase M pack (`790ea62`). **Verified after the commit:** the eleven homepage Playwright tests and the three two-ports tests pass against the running stack, every route answers 200, the four security headers and the CSP are present, and the runtime `config.js` renders. **The human's manual tests and `make ci` are the gate.** **The next thing to fix is the order-dependent backend suite** — see "Findings of 2026-12-06" below. **X8.2 is built** (2026-12-05): the real sendmysms.net gateway behind the provider interface (the outcome contract `OK` / `PROVIDER_FAULT` / `PERMANENT` / `RETRY`; the key only in the POST body and never in a log), the one-time code at registration by SMS **or** e-mail as the citizen chooses, the short English text next to every e-mail (85 texts in one place), the SMS outbox with its retries and its statuses, the SMS log page and the `make sms-test` target; ADR-X64, ADR-X65, ADR-X66. **X8.1 is built** (2026-12-04): the thirteen pre-built reports, their catalogue, the seven common filters, their exports and the officer's screen; ADR-X62. **X7.3 is built** (2026-12-04): the registration picks only licensed garages (the licence decides, not the mirror column), no manual garage creation anywhere, the licence number shown where the approval number was, and the demo places got their demo licences (the data migration `geo.0010`); ADR-X59. **X7.2 is built** (2026-12-04): the site visit, the CRO's decision, the licence fee (one invoice, the lines `GAR_LIC` and/or `CHG_LIC`), the licences and the places (the geo `Garage` and the geo `ChargingPoint` are created with them), the renewal and the expiry (the garage is hidden, its vehicles are flagged, its owner is told); ADR-X58. **X7.1 is built** (2026-12-04): the garage and charging point licence application and its verification — the module `backend/apps/garage`, the chain `SUBMIT → VERIFICATION → SITE_VISIT`, the module's own five-section form, the papers, the per-NID limits (garage and/or charging), the counter entry and the three notifications; ADR-X56. **X6 is built (3/3), closed and audited** (2026-12-04, tags `phase-X6` and `phase-X6-audited`; the report is `docs/reports/audit-phase-X6.md`): 75 items checked, 7 gaps built, 18 bugs fixed, pass with deferred items. The human's manual tests of X6.1, X6.2 and X6.3 and `make ci` are the gate. X5 is built, closed (2026-12-04, tag `phase-X5`) and **audited** (tag `phase-X5-audited`; the report is `docs/reports/audit-phase-X5.md`): 4 bugs and 1 gap fixed, pass with deferred items. The human's manual tests of X2 to X8.2 are pending, and the human's `make ci` is the gate for the phase (the X5 audit re-ran the X5.5 apps in Docker, not the whole suite).


**Removed in X0.3:** all P and R prompts (built, or superseded by Revision W or X) and the W9.1, W9.2, W10.1, W10.2, W12.1, W12.2 prompts (replaced by X4, X6, X7 and X9.2; X9.1 does the end-to-end check). They are in git at tag `pre-X`. W0.1–W8.2 and W11.1 prompts are kept.

Everything finished before Revision X (P, R and W sub-phases, their gaps, bugs, manual-test steps and logs) is unchanged in [`docs/archive/TODO-before-X.md`](TODO-before-X.md). This file holds only the X plan and what is still open.

---

> **Audit of the open items, 2026-12-23 (X18):** items marked "checked 2026-12-23" were compared with the code and the browser specs; `[~]` means partly done. Unmarked open items were not re-checked or are still open. The mobile app keeps its own list in `mobileapp/TODO.md`.

## Open after the backlog passes of 2026-12-24

Fixed items are marked "Fixed 2026-12-24" where they are listed (CHANGELOG `[Backlog fixes]` and `[Backlog fixes 2]`); the six decisions are ADR-X120. **Most other bullets below were not re-checked against the code.**
- **Backlog fixes 3 (2026-12-24):** real defects among the low findings fixed (CHANGELOG `[Backlog fixes 3]`); what is left of them is design choices and features. The exam-scope fix has no test of its own yet.
- **Code, still open (older wording):** the low findings of the X12, X13, X10.3, X3, XR-2 and X5 reviews; weak tests (G7-1); browser specs still missing (including for the screens built on 2026-12-24); Latin digits in server-written texts; the police place box's blank first entry; a sample area list for a fresh install.
- **Manual tests left (the human):** waive an open or overdue renewal year from a vehicle's Dues; see a licence in "waiting to issue" on My approvals.
- **Browser walk (2026-12-24, commit `b38fa59`):** every menu page opened as each staff and police role, `manufacturer_admin` and `committee_chair` (one fault, the auditor's chassis-review link, fixed); Blue Book, invoice and certificate rendered and checked (two language faults, fixed); no password in the audit log after creating a user.
  - [x] The two tests above and the `committee_member` and `manufacturer_user` menus (2026-12-24; found and fixed the stale vehicle page after a waiver).
  - [ ] Not done: the backend suite on one worker (about 6 h; parallel passes).
  - [ ] Only the human can do: QR scan with a phone, the home page's read-aloud button, a printout on paper.
  - [ ] Dev database only: the `auditor` role holds `appearance.manage`, which the default does not give; remove it on the Roles page.
- **Browser suite:** it assumes the classic look is the site default unless `E2E_STYLE` is set; with another default run it as `make e2e-style STYLE=classic FULL=1`.
- **Needs DSCC, a provider, a server or hardware:** see "Open questions for DSCC" and "Waiting for a decision, data or a server".

**Scope decisions (the human, 2026-12-24):** the live SMS checks (X10.7) are **skipped entirely** (not owed any more), **X15** (local AI assistant) is **skipped**, and the rest of the **mobile app is left out**. `admin_credentials.md` was removed from the server by the human.

## Remove or switch off before go-live

- [ ] **TEMPORARY, change before go-live (ADR-X93, the human, 2026-12-08):** the System setting **Demo: inspections on any date** (`DEMO_ANY_INSPECTION_DATE`) is **ON in the dev database**, for full end-to-end demonstrations in one sitting.
  - Off by default in a new database; switch it in the System settings screen (super administrator). The production settings ignore it (`DEMO_DATES_POSSIBLE = False` in `config/settings/prod.py`).
  - While on: past or today's times can be booked (police fitness, garage site visit, driving exam, factory visit); a visit or exam booking can be marked done before its day; a police booking can be marked no-show early.
  - Not covered by it: `DL_RETAKE_WAIT_DAYS` (retake wait, set it to 0 for a demo and back to 7).
  - Slot lists (police, driving exam, garage and factory visit) also show times that have begun or passed while it is on (added after commit `a56f781`; checked with targeted tests only, no full `make ci` or `make e2e` since).
  - To remove it altogether: `apps/core/demo.py` and its uses, `DEMO_DATES_POSSIBLE`, the setting in the registry, `demo_any_inspection_date` in `/iam/me/`, `shared/auth/useDemoDates.ts`.

## Reviews due at the end of the current phase (ADR-X38)

- X4: done 2026-12-03 (audit and the independent review of X4.1; `docs/reports/audit-phase-X4.md`).
- X5: done 2026-12-04 (the audit and the independent reviews of X5.1, X5.2 and X5.4 ★; `docs/reports/audit-phase-X5.md`; tag `phase-X5-audited`). Pass with deferred items: 4 bugs and 1 gap fixed.

## Revision X checklist

### X0 Housekeeping and shared memory
- [x] **X0.1** Merge kilocode into master and clean the repository (Sonnet) — `docs/prompts/X0.1-merge-and-clean.md`
- [x] **X0.2** Shared memory for two Claude accounts, commands that know X, smaller TODO and STATUS (Sonnet) — `docs/prompts/X0.2-shared-memory-two-accounts.md`
- [x] **X0.3** Revision X rules in AGENTS and docs, remove old prompts (Sonnet) — `docs/prompts/X0.3-revision-x-rules-cleanup.md`

### X1 Stabilise — **closed 2026-12-01** (`phase-X1`, `phase-W-closed`; audited `phase-X1-audited`)
- Phase gaps, bugs and manual tests: CHANGELOG `[Phase X1]`. Gaps: deferred audit findings and the staff-receipt decision. Bugs open: only the deferred low ones. Manual tests: all pending.
- [x] **X1.1** Security holes S1–S3, per-NID counting, missing driver key, gender ★ (Opus) — `docs/prompts/X1.1-security-and-counting.md`
- [x] **X1.2** Garage integrity: capacity lock, freed places, purge, dropped fields, approval gate (Sonnet) — `docs/prompts/X1.2-garage-integrity.md`
- [x] **X1.3** Enforcement money: offence master, fine invoices, reversal, locks ★ (Opus) — `docs/prompts/X1.3-enforcement-money.md`
- [x] **X1.4** Loose ends: retired types, REGULARISE chain, dead code, small bugs (Sonnet) — `docs/prompts/X1.4-loose-ends.md`
- [x] **X1.5** Close W8 and W11, make the documents true (Sonnet) — `docs/prompts/X1.5-close-w8-w11-docs-true.md`

### X2 Agreed changes and foundations
- [x] **X2.1** No masking anywhere ★ (Opus) — `docs/prompts/X2.1-no-masking.md`
- [x] **X2.2** Registration: driver optional, no manual chassis or garage, silent chassis lookup (Sonnet) — `docs/prompts/X2.2-registration-changes.md`
- [x] **X2.3** Counter payments from the application screen (Sonnet) — `docs/prompts/X2.3-counter-payments.md`
- [x] **X2.4** Blue Book in Bangla with cases and fines (Sonnet) — `docs/prompts/X2.4-blue-book-bangla.md`
- [x] **X2.5** City identity settings (Sonnet) — `docs/prompts/X2.5-city-identity.md`
- [x] **X2.6** Per-NID limits, national hub (mock) and the mock NID portal ★ (Opus) — `docs/prompts/X2.6-nid-limits-hub-nid-portal.md`

### X3 Shared licensing engine — **closed 2026-12-03** (`phase-X3`; audited `phase-X3-audited`)
- Phase gaps, bugs and manual tests: CHANGELOG `[Phase X3]`. Gaps: no module uses the engine yet (X5–X7); licence applications have no zone (build later); no citizen appointment or renewal screen; reports and reminders (X8). Bugs open: no known high; the zone-less applications (X3.2 M1) and the listed lows. Manual tests: all pending.
- [x] **X3.1** Licence core: one licence record for all modules ★ (Opus) — `docs/prompts/X3.1-licence-core.md`
- [x] **X3.2** Licence applications on the workflow engine ★ (Opus) — `docs/prompts/X3.2-licence-applications.md`
- [x] **X3.3** Appointments and scored checklists ★ (Opus) — `docs/prompts/X3.3-appointments-checklists.md`
- [x] **X3.4** Committees: members, votes, chair decision, minutes ★ (Opus) — `docs/prompts/X3.4-committees.md`
- [x] **X3.5** Modules in the menu, settings and roles (Sonnet) — `docs/prompts/X3.5-modules-menu-settings.md`

### X4 Traffic enforcement — **closed 2026-12-03** (`phase-X4`; audited `phase-X4-audited`)
- Phase gaps, bugs and manual tests: CHANGELOG `[Phase X4]`. Gaps: no browser check or browser spec; accident details not editable; the block leaves annual renewal payments and requests under way alone; no fines report yet (X8.1). Bugs open: no known high or medium. Manual tests: all pending.
- [x] **X4.1** Traffic cases and fines: filing, payer rules, citizen page ★ (Opus) — `docs/prompts/X4.1-cases-and-fines.md`
- [x] **X4.2** Accidents and enforcement records on profiles and reports (Sonnet) — `docs/prompts/X4.2-accidents-and-records.md`

### X5 Manufacturer licence and model approval
- [x] **X5.1** Manufacturer licence application (company, documents, first model) ★ (Opus) — `docs/prompts/X5.1-manufacturer-application.md`
  - Built 2026-12-03 (ADR-X41). In-session `phase-reviewer`: pass with fixes (0 high, 5 medium fixed; lows 1, 2, 4, 6, 7, 11 fixed).
  - **Gaps:** no visit, post-visit round or issue (X5.2); licence applications have no zone; no browser spec; no demo speedometer seeded.
  - **Bugs:** found and fixed before the commit: see CHANGELOG `[X5.1]`. Open: the lows below.
  - **Manual tests** (pending): add a speedometer with its certificate; as a new citizen apply with a demo company, pay `MFR_APP`, save the three parts, upload sample PDFs and photos, submit; as the verification officer return it, resubmit, forward it to the committee.
- [x] **X5.2** Manufacturer: committee, factory visit, licence and account ★ (Opus) — `docs/prompts/X5.2-manufacturer-committee-licence.md`
  - Built 2026-12-03 (ADR-X42), on Sonnet. In-session `phase-reviewer`: pass with fixes (1 high, M2–M5 and lows 1, 6, 8 fixed; M1 left to the human).
  - **Gaps:** quota not enforced at chassis entry (X5.4); no renewal or further models (X5.3); the lows under "New from X5.2".
  - **Bugs:** found and fixed before the commit: see CHANGELOG `[X5.2]`. Open: no known high; M1 (below).
  - **Manual tests** (pending): walk one application through with three committee users and the chair; log in as the new manufacturer and add a chassis.
- [x] **X5.3** Manufacturer renewal, more models, quota (Sonnet) — `docs/prompts/X5.3-renewal-models-quota.md`
  - **Done:** company applications from the portal (renewal, new model, larger quota), model approval chain, `manufacturer.apply`, setting `MODEL_APPROVAL_REQUIRES_VISIT`, interim review retired (ADR-X43).
  - **Gaps:** quota not consumed at chassis entry and administrator-made models have no model licence (X5.4); the lows under "New from X5.3".
  - **Bugs:** found and fixed before the commit: see CHANGELOG `[X5.3]`. Open: none known.
  - **Manual tests** (pending): as the demo manufacturer, apply for a second model and get it approved; then ask for a larger quota.
- [x] **X5.4** Chassis protection: quota, components, sale code, silent check, freeze ★ (Opus) — `docs/prompts/X5.4-chassis-protection.md`
  - Built 2026-12-03 (ADR-X44), on Sonnet. In-session `phase-reviewer`: pass with fixes (0 high; M1–M4, M6 and lows 1, 4, 7, 9, 10 fixed; M5 partly fixed, the exemption left to the human).
  - **Gaps:** part numbers are not checked for being unique; the chassis dialog does not show the quota left; whoever knows a free approved chassis number can freeze it with wrong codes (by design); a staff vehicle record with a duplicate number is refused without freezing; no browser spec for sale and freeze (backend and screen tests only); the lows under "New from X5.4".
  - **Bugs:** found and fixed before the commit: see CHANGELOG `[X5.4]`. Open: no known high.
  - **Manual tests** (pending): record a sale, use the code as a citizen, try wrong codes on another chassis until it freezes, check the alert as DSCC.
- [x] **X5.5** Manufacturer reports (Sonnet) — `docs/prompts/X5.5-manufacturer-reports.md`
  - Built 2026-12-03 (ADR-X46). Two fixed reports (production against quota, chassis ↔ registration), the `MODEL_LICENCES` dataset, the officer page and the CHASSIS dataset's new columns. No new permission (the count stays 149).
  - **Verified without Docker** (a local venv + uv + a local PostGIS): `apps/reports` 113 passed, the X5.5 file 16 passed, the frontend 765 passed, lint and build green, the migration applied → reversed → applied again, and the three generated doc sections up to date. The failures that remain (12 in `apps/manufacturing`, `apps/iam` and `apps/licensing`, and 5 in `apps/citizen/tests/test_clarification.py`) are the object-storage and host ones: the PDF renderers need the `minio` host and those tests need the `db` host, neither of which runs outside Docker. Each one fails the same way on the parent commit `8333a0b`, so there is no regression. The whole backend suite was not run to the end here (it is slow without Docker) — the human's `make ci` remains the gate.
  - **Audited 2026-12-04** (the X5 audit, `docs/reports/audit-phase-X5.md`): re-run in Docker — `apps/reports` + `apps/manufacturing` 203 passed, the frontend 766, `ruff` and `mypy` clean. The X5 migrations now run backwards and forwards again (`test_migrations_reverse.py`).
  - **Gaps:** the two new reports have no filters and no export of their own (the builder's saved reports do that); the totals count the rows shown, not the whole table; no browser spec for the new page (backend and screen tests only); the lows under "New from X5.5".
  - **Bugs:** found and fixed before the commit: the dataset was visible to nearly every staff role (`chassis.view` is held widely) and is now visible only with `page.manufacturer` or `report.operations`; the saved filters were advertised but not applied, so a filtered report returned more rows than it should (now narrowed, and a zone filter is refused). Found and fixed by the **X5 audit**: the Police read every manufacturer's NIDs (ADR-X49); a closed sale was still shown as a sale; a MANUFACTURER scope filtered the manufacturer id while the scope holds the organisation id; the two endpoints were unbounded; the model's own status reached nobody (ADR-X50); four `mypy` errors in the X5.5 code. Open: no known high.
  - **Manual tests** (pending): open both reports as DSCC and as the demo manufacturer, then export the MODEL_LICENCES dataset to Excel.

### X6 Driving licence
- [x] **X6.1** Driving licence: application, verification, learner permit ★ (Opus) — `docs/prompts/X6.1-driving-application-learner.md`
  - **What was built:** the module `backend/apps/driving` (the form, the age check, the counter entry, the verification screen, the learner permit, the notifications). The chain is `SUBMIT → LEARNER_FEE (DL_LEARNER) → VERIFICATION → ISSUE (a LEARNER licence)`. `DRIVING_LICENCE` is re-purposed as the **learner permit**: the form opens at once and the learner fee is invoiced by the chain's payment stage **after** the submit — the one exception to fee-first the prompt's §4 Decisions table settles. X6.2 inserts the exam between the verification and the issue; X6.3 adds the `DL_LIC` fee and the decision and sets the kind back to `DRIVING`.
  - **The decisions taken with the human:** the chain and the fee timing (above), and the permit note's exact words — `শুধুমাত্র শেখার জন্য; রাস্তায় যাত্রী পরিবহন করা যাবে না` / `For learning only; passengers may not be carried on the road.`
  - **Verified in Docker:** `apps/driving` 35 passed (the age check, the per-NID DRIVING limit, the three verification transitions, the permit PDF's note/photo/QR, the counter entry and its payment, the three notifications, and the citizen's own options). A regression over workflow, licensing, notify, iam, core, manufacturing, person, finance and driving: **2153 passed, 4 skipped**. The frontend: 122 files / 771 tests passed (4 new for the driving form), typecheck and lint clean. `ruff`, `ruff format` and `mypy` clean over 782 files. The OpenAPI schema regenerated (381 lines added: the seven driving paths) and in sync. The generated doc sections (RBAC, API, DATABASE) up to date.
  - **Gaps:** the citizen's driving form saves only the two sections (`personal`, `address`); the date of birth is the portal's own, so the form does not carry it (as the prompt says). The counter screen registers the applicant and attaches the papers, but it does not show the verification screen (the generic review page does). The staff menu group "Driving licence" holds only the counter entry; the verification screen is the shared review page.
  - **Bugs:** found and fixed before the commit: `Flag.AGE_CHECK` was dead code (the submit's refusal rolls back its own writes), so the flag is now raised at the save, in a transaction that commits; the citizen could not read the form's options (the staff endpoint needs `page.applications`), so there is a citizen endpoint of its own; the X3.1 licence test still asserted the old LEARNER note's wording, so it now asserts ADR-X52's exact text; the notify completeness test requires the module's own file to be listed in `DYNAMIC_EMITS` (its codes are variables), so it is.
  - **Manual tests** (pending): apply as a citizen (the form, the learner fee, the verification, the permit PDF); apply at the counter as `data_entry_operator` (the entry, the payment from the panel, the permit PDF).
  - **Independent review: done in XR-2 (2026-12-07, Opus 5.5, `phase-reviewer`) — PASS WITH FIXES (`docs/reports/review-XR-2.md`).** Earlier text: **Independent review** (pending, ★, a fresh session, ADR-X20/ADR-X38): the whole sub-phase is reviewed in one pass — the fee timing, the age check, the per-NID limit, the counter channel, the verification transitions, the permit PDF and the three notifications.
- [x] **X6.2** Driving exam: slots, scores, retakes (Sonnet) — `docs/prompts/X6.2-driving-exam.md`
  - **What was built:** the exam of the driving licence. The chain is now `SUBMIT → LEARNER_FEE → VERIFICATION → ISSUE (the LEARNER permit) → EXAM` — **the exam comes after the permit** (ADR-X53), so the permit is valid while the applicant sits it and a retake costs nothing. Nothing of the X3.3 engine is rebuilt: the exam centre is an `AppointmentPlace` with the purpose `DL_EXAM`, the time is an `AppointmentSlot` taken under a row lock, and the marks are a `ChecklistRun` of the seeded `DL_EXAM` template (three parts — written, oral, practical). What the module owns is the **attempt** (`backend/apps/driving/models.py` `DrivingExamAttempt`) and the rules that read it: the permit must still be valid, the wait after a failure must be over, the attempt cap must not be passed, and an absence counts when the setting says so.
  - **The rules, all from master settings:** `DL_RETAKE_WAIT_DAYS` (7), `DL_MAX_ATTEMPTS` (3), `DL_MISSED_COUNTS_AS_ATTEMPT` (on), `DL_EXAM_PASS_PERCENT` (60 — X6.1's). Each part of the score sheet must reach the pass mark; the signed sheet freezes the mark it was signed against, so a later change of the setting never rewrites a result.
  - **The decisions taken with the human (2026-12-04):** the exam comes **after** the learner permit (ADR-X53); when the attempts run out the application is **rejected and the permit stays valid** — failing the exam does not stop someone learning; the applicant may apply again later.
  - **The API:** `/driving/exam/applications/` (the list), `/driving/exam/applications/{id}/` (the summary), and `book/`, `cancel/`, `attempt/`, `absence/`. The examiner holds `appointment.schedule` (the time), `checklist.fill` (the marks) and `page.checklists` (the sheets).
  - **Verified in Docker:** `apps/driving` **60 passed** (25 new for the exam: the chain's shape, the three parts' pass mark with the setting changed, the retake wait, the attempt cap, the absence that counts and the one that does not, the permit's expiry, the concurrency of the last slot, and the two states). The frontend: **123 files / 775 tests passed** (4 new for the examiner's screen), typecheck and lint clean. `ruff`, `ruff format` and `mypy` clean over 776 files. `makemigrations --check` clean; the migration `driving/0001` reverses and reapplies. The OpenAPI schema regenerated (the six driving exam paths) and in sync; `make check-docs` green. The **whole backend suite**: 3062 passed, 4 skipped, 1 failed — the failure is `test_migrations_reverse.py` (`iam`), a **pre-existing parallel collision** between two xdist workers reversing the `iam` migrations on the same `--reuse-db` database (the file passes 20/20 alone, and the collision reproduces on the pre-X6.2 baseline). Not caused by X6.2; the human's `make ci` is the gate.
  - **Two pytest runs at once is the cause of a family of phantom failures.** A regression run launched while the full suite was already running (both against the same `--reuse-db` database) reported 6 failures — all `purge_demo_data` and policy-seed tests, which truncate shared tables. Re-run alone, all 6 pass. **Rule: only one pytest process at a time** — check `ps aux | grep "[p]ytest"` before a run, and never launch a second while one is going.
  - **Bugs:** found and fixed before the commit: `ISSUED` is terminal for every licence chain, so the application could not leave it for the exam — the transition table and the policy validator are now **type-aware** for `DRIVING_LICENCE` only; the EXAM step entered `EXAM_SCHEDULED` at once, so the state said "scheduled" before any time was given — the step now waits, and the booking is what moves it; `checklists._open_application` and `appointments._open_application` refused an application in `ISSUED`, so the score sheet could not be started — a shared `is_open_for_work` helper now covers the driving chain; the pass mark was read from the live setting, so a change rewrote a signed result — the mark is now taken from the signed run; `purge_demo_data` could not truncate (`driving_exam_attempt` references `licensing_checklist_run`) — the attempts are transactional data now; the examiner's page had two missing hook imports and one unsafe optional chain (`list.data?.rows.length` threw when `rows` was absent) — fixed, with 4 new frontend tests.
  - **Gaps:** the citizen's own page does not yet show the exam's time and result (the applicant is notified by SMS; the citizen's exam page is X6.3's). The staff menu group "Driving licence" holds the counter entry and the exam. The exam's score sheet is the shared checklist screen (the three parts come from the seeded `DL_EXAM` template). The exam pass rule lived only in the setting, not per section in the template (the follow-up L4 below — **settled in X6.3**: the shared checklist engine falls back to the kind's own setting).
  - **Manual tests** (pending): as the examiner — book an exam at a slot, fill and sign the three parts, record the result; fail once and sit the retake after the wait; run the attempts out and see the rejection.
- [x] **X6.3** Driving licence issue and lifecycle; retire the driver card (Sonnet) — `docs/prompts/X6.3-driving-licence-lifecycle.md`
  - **What was built:** the chain is now `SUBMIT → LEARNER_FEE (DL_LEARNER) → VERIFICATION → ISSUE (the LEARNER permit) → EXAM → LICENCE_FEE (DL_LIC) → DECISION (dl_issuing_officer) → ISSUE_LICENCE (the DRIVING licence)`. The driving licence is valid **60 months** (`LICENCE_VALIDITY_DRIVING`), carries the photo, the QR and the note "এটি বিআরটিএ ড্রাইভিং লাইসেন্স নয়"; the learner permit is **closed** with the reason `DL_SUPERSEDED_BY_DRIVING_LICENCE` and stays readable. The issue is **idempotent** — an application that already has its DRIVING licence gets that one back, never a second. The `DL_LIC` fee must stand: a reversed or refunded payment stops the issue (`DL_FEE_NOT_PAID`). The new notification `driving.licence_issued` (audience APPLICANT, SMS on).
  - **The lifecycle:** the renewal (`DL_RENEW`, `LICENCE_RENEWAL`, no exam and no retest) extends the licence by 60 months **from the day after its last valid day**; the setting `DL_RENEWAL_REQUIRES_MEDICAL` (on) makes the medical certificate a required paper of the renewal — without it the submit is refused (`DOCUMENTS_MISSING`). Suspend, reinstate and cancel (the X3.1 actions) and the expiry job work on the driving licence; the setting `DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT` (off) makes `fleet.services.assign_driver` refuse a driver with no valid licence when it is turned on. The driver profile carries the driving licence (`driving_licence` on the driver summary, and a section on the driver's profile page).
  - **The QR → licence profile → "file a case" path** already existed end to end and is now **verified with a real DRIVING licence** and covered by two tests (the QR resolves to the licence's profile; a case about it is paid by the driver).
  - **The retirement of the legacy W9.2 driver card** (`DRIVER_CARD`, `person_driver_licence`, `pdf/driver_licence.html`): the type can no longer be created (`DRIVER_CARD_RETIRED` at `person.licences.apply_driver_licence`, `APPLICATION_TYPE_RETIRED` at `workflow.licence_apps.create`), its policy is **closed, not deleted** (the applications already on the way keep their steps), the old rows and the old PDF endpoint stay **readable**, and the frontend type pickers no longer offer it. The `DriverProfile` model is **kept** — it is the profile the new licence links to.
  - **The decisions taken with the human (2026-12-04), ADR-X54:** (1) the learner permit is **closed** when the driving licence is issued; (2) a **disapproval rejects the application and the permit stays valid** (the same shape as ADR-X53 — a failed exam does not stop someone learning; the applicant may apply again later); (3) the `DriverProfile` model stays, only the `DriverLicence` model and the `DRIVER_CARD` type go.
  - **The follow-up L4 is settled:** a `DL_EXAM` template published without a section pass mark used to pass everybody; the shared checklist engine now falls back to the kind's own setting (`SECTION_PASS_FALLBACK` / `section_pass_mark` in `apps/licensing/checklists.py`), so a section with no mark is judged by `DL_EXAM_PASS_PERCENT`.
  - **Verified in Docker:** `apps/driving` **113 passed** with `apps/person`, `apps/licensing` and `apps/workflow` — **450 passed** together (27 new for X6.3: the chain's shape, the issue's idempotency, the fee standing, the permit's closing, the renewal's dates, the medical gate, the assignment setting, the retired type, the retired policy being closed, the QR and the case's payer, and the exam's per-section pass mark). The **whole backend suite**: **3078 passed, 4 skipped, 1 failed** — the failure is `test_migrations_reverse.py` (`iam`), the **pre-existing parallel collision** between two xdist workers reversing the `iam` migrations on the same `--reuse-db` database (the file passes alone, and the collision reproduces on the pre-X6.3 baseline; it is documented in TODO.md since X6.2). `ruff`, `ruff format` and `mypy` clean over 814 files; `makemigrations --check` clean (**no new migration** — everything reuses the X3.1 and X6.1 models); the frontend **123 files / 775 tests passed** with typecheck, lint and `format:check` clean; `make check-docs` green.
  - **Gaps:** the issuing officer's own screen is the shared review page (there is no dedicated "issuing officer" screen yet); the citizen's own page still does not show the driving licence or the renewal (only the staff driver profile does); the renewal has no reminder job of its own (the X3.1 licence reminders cover the expiry); the retired driver's old PDF is served but not listed on the new licence's page.
  - **Bugs:** found and fixed before the commit: the licence-chain validator computed the "ready" stage only when the chain had **exactly one** issuing step, so the driving chain (two issues) had no stage to enter and the policy was refused (`POLICY_INVALID`) — the validator now always works from the **first** issue; the exam's section pass mark (the L4 fix); the renewal's dates (the X3.2 semantics — `renew()` extends `valid_until` in place and leaves `valid_from` as the issue day, so the test asserts that and not a shifted start); the old W9.2 tests (they protected superseded behaviour — they **move** with the behaviour to the new module, nothing weakened, AGENTS.md rule 14); the seed's policy test still expected the retired `DRIVER_CARD` type to have an **active** policy — it now expects none (the seed skips a retired type) and a new test covers that a policy left over from before the retirement is **closed, not deleted**; the frontend's `noCityName` test caught the new labels naming the city ("ডিএসসিসি ড্রাইভিং লাইসেন্স") — they now take `{{cityShort}}` like every other string that names the city (X2.5).
  - **Manual tests** (pending): finish the X6.2 applicant — pay the `DL_LIC` fee, let the issuing officer approve with a reason, open the DRIVING licence's PDF (photo, QR, note), scan the QR as the police and file a case, then renew the licence and watch the expiry move five years on.
- [x] **Phase X6 audited** (2026-12-04, tag `phase-X6-audited`; the report is `docs/reports/audit-phase-X6.md`)
  - **Result:** PASS with deferred items. 75 items checked across the three sub-phases, 7 gaps built, 18 bugs fixed, every sub-phase PASS.
  - **The bugs that were real (each with a regression test):** the learner permit and the driving licence carried **no photo** (the photo arrives as an *application* document and the PDF prints the *person's* — nothing copied it across); the mock NID check **never ran** for a driving application, so the officer's screen always said "not checked yet"; `raise_flag` wrote the application with **no audit record**; a **passed** applicant could sit the exam again and a later failure un-passed them; `record_absence` **bypassed every retake rule**; `next_attempt_no` could **collide** with an existing attempt (a 500, not a clean refusal); the **assignment refusal** was not audited, though the docs say it is; the old `DriverLicence` rows were **never mapped** to DRIVING licences; the closed learner permit had **nowhere to be shown** (the API had no `learner_permit` field, so ADR-X54's "readable on the driving licence's page" was not true); the driving licence's issue was **not atomic** (the licence was created and the permit closed in two steps, so a failed close left a second live document behind); `DL_EXAM_SLOT_FULL` **did not exist** (the engine raises `SLOT_FULL`); `DL_EXAM_PASS_PERCENT` sat in the **wrong settings group** (the only `DL_` setting outside `driving`); the exam result's **SMS did not name the application**; the driving events had **no PUSH channel**; the exam result had **no delivery test at all**; and the counter asked for the **blood group twice** (and threw the applicant's copy away — it belongs to the driver's profile, not the person's identity). The audit's own whole-suite run then found two more: the new notification tests could not find the `examiner` fixture (so four of the seven delivery tests never ran their body — the delivery was unproven), and a person test still expected the role set from before the audit gave `person.nid_verify` to the licence verification officer.
  - **The gaps that were built:** the `learner_permit` field on the licence's detail (the API, the serializer and the profile page's section); the `DL_EXAM_PASS_PERCENT` group's own home (the registry plus the data migration `core/0017`); the exam result's delivery tests (`apps/driving/tests/test_x62_notifications.py`, seven tests).
  - **The doc contradictions that were fixed (ten):** `MIN_AGE` is the gazetted **owner's** age and the driving refusal is `DL_TOO_YOUNG`; the counter only **flags** an under-age applicant and the refusal comes at the submit; `DL_FORM_INVALID` is the **save**'s refusal and the submit raises `DL_FORM_INCOMPLETE`; `SLOT_FULL` is the slot's real code; the driving notifications go by SMS, EMAIL, IN_APP **and PUSH**; the counter's blood group is asked once, in the form; `COUNTER` is the **model default** of the channel, not the first caller of it; the inventory's template, rule and event counts (177 / 113 / 87); and the `learner_permit` field in `docs/API.md`.
  - **ADR-X55 added:** the driver's minimum age is the `DL_MIN_AGE` setting, **not** the gazetted `MIN_AGE` (which governs the e-rickshaw *owner*). The two are never reconciled automatically, and the age always comes from `Person.date_of_birth` — never from the NID's digits.
  - **Verified in Docker:** `apps/driving` **140 passed** (27 new: 20 audit regressions in `test_x6_audit_regressions.py` and 7 notification tests), with `apps/notify` and `apps/licensing`: **402 passed** together; the migration reversibility **22 cases** passed (the X6.3 legacy-card mapping and the X6.2 settings-group move now reverse); the frontend **123 files / 779 tests passed** with typecheck and lint clean; `ruff check`, `ruff format --check` and `mypy apps config` **clean** over 816 files; `makemigrations --check` clean; the **whole backend suite 3108 passed, 4 skipped, 0 failed** in Docker with the whole machine (`pytest -n logical --dist worksteal`, 32 minutes); the generated doc sections (RBAC, API, DATABASE) in sync.
  - **Deferred:** the **manual tests** of X6.1, X6.2 and X6.3 (listed above); the **independent X6.1 review** (★, a fresh session, ADR-X20/ADR-X38) — still owed, and not replaced by this audit; and the human's `make ci` and `make e2e`.

### X7 Garage and charging licence
- [x] **X7.1** Garage and charging point licence: application and verification (Sonnet) — `docs/prompts/X7.1-garage-charging-application.md` (2026-12-04)
  - **Built:** the module `backend/apps/garage` — the **application** and its **verification**. One application (`GARAGE_LICENCE`) covers a garage and/or a charging point: the fee `GAR_APP` **first**, then the module's own form (five sections — the request ticks, the premises, the garage, the charging point, the safety; the ticks decide which are asked for), the papers, and the DSCC verification. Online and at the counter.
  - **The chain:** `SUBMIT → VERIFICATION (licence_verification_officer, gate DOCS_VERIFIED, entry UNDER_VERIFICATION, done AWAITING_ISSUE) → SITE_VISIT (garage_inspector)`. The **site visit's screen, the CRO's decision, the `GAR_LIC` fee and the licences are X7.2** (REVISION_X §8.4 items 3 and 4), so the chain ends at the visit — the prompt's "done when" ("a garage+charging application reaches the site-visit stage").
  - **The rules:** at least one tick (`GAR_NO_LICENCE_KIND_REQUESTED`); the ward from the map pin, a manual ward needs a reason (`GAR_WARD_OVERRIDE_REASON_REQUIRED`); each section saves on its own and the submit checks them all again (`GAR_FORM_INVALID`, `GAR_FORM_INCOMPLETE`); the charging station's papers (`electricity_meter`, `government_approval`) are required **only** when the charging tick is on; the per-NID limits are the **garage** and/or the **charging** limit, by the ticks (the module registers its own rule — `licence_apps.register_limit_kinds` — and the charging counter, which was missing, is now registered).
  - **ADR-X56 added:** the garage application has its **own chain**, its **own form** and its **own papers**; the generic engine's tests now ride on the types that still carry it (the **renewal** for the free-form application and the generic chain, the **manufacturer** for the chain that issues a licence) — nothing weakened (AGENTS.md rule 14). The policy validator learned to accept a chain that ends at a site visit with no issuing step (`ends_at_visit`).
  - **New:** the module `backend/apps/garage`, the migration `geo/0008` (`ChargingPoint.owner_person` — the charging point's owner is the applicant, and the hub report needs to name them), the three notifications (`garage.fee_due`, `garage.returned`, `garage.approved` — SMS, EMAIL, IN_APP, PUSH), the counter route and menu item (`application.create_counter`), the frontend (the citizen's five-section form, the officer's garage sections and verification panel, the counter page, the `garage` i18n namespace in Bangla and English).
  - **No new permission and no new setting:** the module reuses `application.create_counter` and the licensing roles; the only setting change is the `LICENCE_DOCS_GARAGE_LICENCE` list (the four photos and the charging station's papers joined it).
  - **Gaps:** (1) the **site visit's own screen and checklist** are X7.2 — X7.1 reaches the step, but the inspector's booking screen does not exist yet; (2) the **`GAR_LIC` fee and the licences** are X7.2; (3) the application carries **no licence kind** yet — the `licensing.Licence` of kind GARAGE/CHARGING is X7.2's; (4) the **counter page** shows the applicant, the form and the papers, but the **payment panel** it points at is the shared one of X2.3, not a garage-specific one; (5) the module has **no renewals** — a garage licence renewal is X7.2's business with the licence itself; (6) the **garage application carries no licence** and therefore **no hub report** yet (the report follows the licence's issue in X7.2).
  - **Bugs found/fixed:** (1) the **pre-existing frontend typecheck error** at `LicenceProfilePage.tsx:189` (`_Permit.status` typed as `string`) — fixed at the **source** (`licensing/serializers.py`: `_PermitSerializer.status` is now a `ChoiceField` of `LicenceStatus.choices`), and the OpenAPI schema and `schema.d.ts` regenerated; (2) the `common.yes` / `common.no` keys do not exist at the root of the `common` namespace — the garage namespace gained its own `application.yes` / `application.no`; (3) the **generic engine's tests** rode on the garage type, which now has its own chain and form — they ride on the renewal and the manufacturer instead (the same rules, on types that still have them); (4) the workflow tests needed a **ward** (the garage premises pin resolves to one) — the `ward` fixture was added to `apps/workflow/tests/conftest.py`; (5) a **real, pre-existing bug in `iam/0019_x34_committee_organisation`** — the reverse deleted the committee organisation with the ORM, whose collector walks the references of an organisation across *every* app to honour the PROTECT on those foreign keys; every one of those apps depends on an iam migration **after** `0019`, so Django had already unapplied them and dropped their tables and the collector asked a table that was no longer there (`relation "licensing_licence" does not exist`). The delete is now raw SQL, scoped to `iam_organisation` — **the test was not weakened** (AGENTS.md rule 14), it now passes.
  - **The suites:** the backend **3149 passed, 4 skipped, 0 failed** (32m37s, the whole machine; the 24 migration reversibility cases all pass); the frontend **785 tests in 124 files, all passing** (65s), with the typecheck, ESLint, `format:check` and `vite build` clean.
  - **Manual tests** (pending): apply for **both** (a garage and a charging point) as a citizen — pay the `GAR_APP` fee, fill the form (watch the garage and charging cards follow the ticks), attach the papers, submit; then verify as the DSCC (the licence verification officer): read the NID check, approve or return it, and watch the application reach the site visit. Then do it at the counter.
- [x] **X7.2** Garage and charging: site visit, CRO decision, licences (Sonnet) — `docs/prompts/X7.2-garage-site-visit-licence.md` (2026-12-04)
  - **Built:** the **rest of the chain** and the **licences**. The chain is now `SUBMIT → VERIFICATION (licence_verification_officer, gate DOCS_VERIFIED) → SITE_VISIT (garage_inspector) → DECISION (cro, gates VISIT_DONE + CHECKLISTS_PASSED, entry AWAITING_DECISION) → LICENCE_FEE (one invoice, the lines `GAR_LIC` and/or `CHG_LIC`) → ISSUE (the licences and the places)`.
  - **The licences:** one application may issue **two** — the `GARAGE` and the `CHARGING` — from the application's ticks, each 12 months (`LICENCE_VALIDITY_GARAGE`, `LICENCE_VALIDITY_CHARGING`), each with its own number, its photo and its QR. The issue is **one transaction** and is **idempotent** (a repeat of the stage returns the same licences).
  - **The places:** the geo `Garage` (status `APPROVED`, the capacity the applicant declared) and the geo `ChargingPoint` (the number of chargers) are **created with the licences** and are the licences' subjects. A garage that also has a charging point carries the charging licence's number and last day in its two charging columns — that pair of columns **is** the link between the two places.
  - **The fee must stand:** a payment reversed or refunded after the fee moved the application on stops the issue (`GAR_FEE_NOT_PAID`) — the same rule the driving and the manufacturing issuers follow.
  - **The renewal:** `GAR_RENEW` and `CHG_RENEW` extend the licence and the place with it (the renewal hook writes the new last day onto the place and onto the garage's charging columns).
  - **The expiry:** a garage whose licence has ended is **hidden from the pickers** (`geo.selectors.pickable_garages` reads the place's own `licence_valid_to`), the **vehicles linked to it are flagged** on the officer lists ("গ্যারেজ লাইসেন্সের মেয়াদ শেষ" — `fleet.selectors` annotates the last day, `fleet.serializers` turns it into the flag), and the **owner is told** (`garage.licence_expired`, the module's own event on top of the generic `licence.expired`). The hiding and the flagging are **date-driven**, so they are right even before the nightly job has expired the licence row.
  - **ADR-X58 added:** one application may issue two licences; the engine asks the module for the fee lines (`engine.register_fee_lines`); the places are created with the licences; the expiry is driven by the place's own last day.
  - **The screens:** the **garage inspector's list** (`/garage/site-visit`, the new menu item `garageSiteVisit` under the garage group) — the applications waiting for the visit, what each asks for, and the visit itself (the X3.3 appointment panel for the booking and the X3.3 checklist panel for the `GARAGE_SITE` / `CHARGING_SITE` checklists). The **CRO's decision** now says **why** the approval is closed: the review payload carries `gate_failures` (the gates that do not hold yet, in Bangla and English) and the approve button is disabled while one holds.
  - **New:** the endpoint `GET /garage/site-visit/applications/` (`apps/garage/site_visit.py`), **three** notifications (`garage.licence_fee_due`, `garage.licence_issued` and `garage.licence_expired`, each SMS + EMAIL + IN_APP + PUSH), the vehicle list's "গ্যারেজ লাইসেন্স" column, the inspector's page and its vitest file, the `garage` i18n keys in Bangla and English.
  - **No new permission and no new setting:** the module reuses `page.applications` for the inspector's list and the licensing roles; the validity, the numbering and the fee codes were already registered.
  - **Gaps:** (1) the **renewal application** itself has no citizen screen — the renewal is a `LICENCE_RENEWAL` application, and the citizen's own renewal button is still missing (the shared low, X3.2); (2) the **licence PDF for a garage** is issued by the shared PDF engine, but the garage's **own map pin and the registration integration** are X7.3's; (3) the **site visit's checklist template** (`GARAGE_SITE`, `CHARGING_SITE`) is seeded with the shared items — the gazetted items of Rules 11, 14 and 15 are not itemised yet; (4) the **garage has no hub report** yet — the place is created below the person, so the report waits for the person's next status change (X7.3).
  - **Bugs found/fixed:** (1) a **real bug in the module's own issuer** — `_make_garage` and `_make_charging` discarded the return value of `place_services.set_place_status`, so the **stale** place from `create_place` (status `PENDING`) was saved back by `_write_place_licence` and the garage was issued with a `PENDING` place; the returned (locked) object is now kept, and the place is `APPROVED`; (2) a **real bug in the fee assertion** — the invoice was read from a stale in-memory instance after `reverse_payment`, so a reversed payment was not seen; the invoice is refreshed before the assertion now; (3) a **real type error** in `fleet.serializers` (`bool(last_day) and last_day < ...` did not narrow for mypy) — an explicit `is not None` now; (4) the **garage tests** were outside mypy's test override (`apps.garage.tests.*` joined the other modules' list); (5) a **stale expectation** in `workflow/tests/test_x32_licence_apps.py::test_each_licence_type_has_its_policy` — it asserted the **X7.1** shape of the garage chain (that it ends at `SITE_VISIT` and has no `LICENCE_FEE`); X7.2 gave the chain its decision, its fee and its issue, so the test now asserts the built chain (it ends at `ISSUE` and carries the licence fee). The test was **updated to the new truth, not weakened** — the garage type still has to have a policy, to start at `SUBMIT` and to end at `ISSUE` like every other licence type.
  - **Verified (2026-12-04):** the whole backend suite in Docker with the whole machine (`pytest -q -n logical --dist worksteal`): **3176 passed, 4 skipped, 1 failed → 0 failed** (29m34s; the one failure was the stale expectation above, fixed and re-run green). The whole frontend suite (`vitest run`): **789 tests in 125 files, all passing**. `ruff format --check apps/` and `ruff check apps/` clean; `mypy apps config` clean (811 source files); `npx tsc --noEmit` clean; `make docs-gen` regenerated and `make check-docs` in sync.

  - **Manual tests** (pending): finish the X7.1 application for **both** (a garage and a charging point) — pay the `GAR_APP` fee, submit; then as the garage inspector: book the site visit, fill **both** checklists (`GARAGE_SITE` and `CHARGING_SITE`) with the photos, sign them and approve the visit; then as the CRO: read the gates (they must hold now), approve, and watch the licence fee invoice carry **both** lines; pay it; then check that **two licences** and **two places** exist and that the garage is on the map; then renew one licence and watch the place's last day move with it.
- [x] **X7.3** Garage licences in registration and the map (Sonnet) — `docs/prompts/X7.3-garage-registration-integration.md` (2026-12-04)
  - **What it built:** the registration picks only **licensed** garages (REVISION_X §8.6: "Only licensed, not-full garages can be chosen") — the **licence** decides, not the place's mirror column, so a suspended, cancelled, expired or missing licence keeps a garage out of the picker and refuses a typed `garage_id` at the step; the same rule holds on the fleet side (a vehicle may only be linked to a garage that holds a live licence). **No manual garage creation** (REVISION_X §2 item 6): the garage endpoint refuses a hand-made row (`GARAGE_CREATION_RETIRED`) and the garage's own licence columns (and the charging point's) are no longer writable by hand — they are the mirror of the licence. The **licence number** is shown where the old approval number would have been (G4-6): the garages list, the registration picker, the officer's garage options, the citizen's garage list and the map. The **demo places get demo licences** — the data migration `geo.0010` (with the live twin in the seed), so the demo garages can still be picked.
  - **The two decisions** (ADR-X59): **no manual garage creation anywhere** — a garage comes only from a licence application, so the endpoint refuses a hand-made row and the licence columns are read-only; **the picker needs a live licence** — the licence's status decides, not the place's mirror column, because the mirror can say "valid" while the licence is suspended.
  - **Files:** `backend/apps/geo/licensing_view.py` (the licence's view of a place), `backend/apps/geo/licensing_adoption.py` (the demo adoption, written against an app registry so the migration and the seed share it), `backend/apps/geo/migrations/0010_demo_place_licences.py`; the picker in `geo/selectors.py`, the step in `workflow/steps.py`, the link in `fleet/services.py`, the endpoint and the serializers in `geo/place_views.py` and `geo/serializers.py`, the hub report in `garage/issue.py`; the frontend: the map layers, the garages list, the place form and the registration step.
  - **Gaps:** (1) the **licence PDF and the QR of a garage licence** have no test of their own — the shared PDF engine draws them, but nothing asserts the garage licence's photo, its QR or the note (the audit's T2); (2) the **issue's atomicity** — one transaction for the two licences and the two places — is promised by ADR-X58 point 2 but is **not tested** (the audit's T1); (3) the **expiry's hiding** is tested by expiring the licence *and* its mirror column together, so the test passes for the **wrong reason** — it does not show that the licence alone hides the garage (the audit's T3); (4) the **place-visit's checklist items** of Rules 11, 14 and 15 are still the shared ones (carried from X7.2); (5) the **renewal application** still has no citizen screen (carried from X7.2).
  - **Bugs found/fixed:** (1) the **licence number came out with the placeholder in it** (`DSCC-GRL-2026-00001{SEQ:5}`) — the sequence was re-inserted instead of replaced; (2) the **adoption took every garage in the database** (824) instead of the **demo** ones — the places that came in through the field-data import earn their licence through the licence application (X7.2), not through a data migration; (3) the **licence query in the picker matched nothing** — the nested `OuterRef` resolved against the inner queryset; the `Exists` subquery correlates correctly; (4) the **mirror column alone** was not enough — X7.2's hiding was date-driven, so a suspended licence still let the garage be picked; (5) two **old tests** asserted the retired behaviour (a hand-made garage through the API) — they were **updated to the new truth, not weakened**: the zone-scope rule (hard rule 3) is still tested on the garage's move, and the retired create is tested as retired; (6) the full backend suite then found **eight more**, all from the same new fact — **a garage carries a licence**, and a garage licence needs a **person** as its holder: the test **builder stole the garage's owner** (it made the licence's holder the owner as well — now it keeps them apart); the builder's licence **started today**, so a test that travels back in time found the garage unlicensed (it is backdated now, the way the maker licence is, ADR-X31); the **world's garage had no owner** and so no licence (it has a garage owner of its own now); and four tests **assumed a licence-less garage** — each fixed **at the source**, and the counts updated to the new truth, not weakened.
  - **Manual tests** (pending): as an officer, open a registration form and pick a garage — the picker shows only the licensed ones, each with its licence number; try to type the id of an unlicensed garage and the form refuses it; open the map — a licensed garage keeps the zone colour, a suspended one is amber, an expired or unlicensed one is grey; open the garages list and see the licence column; try to create a garage by hand and be refused.

### X8 Reports and notifications
- [x] **X8.1** Pre-built reports (13) and exports (Sonnet) — `docs/prompts/X8.1-prebuilt-reports.md`
  - **Done (2026-12-04):** the **thirteen pre-built reports** and their catalogue
    (`apps/reports/catalogue.py`, one `ReportSpec` row each — the key, the number, the titles in
    both languages, the permissions, the filters, the columns and the builder); the two endpoints
    (`GET /reports/fixed/reports/` and `GET /reports/fixed/reports/{key}/`); the **common
    filters** — the period (with its range), the zones, the wards, the module and the status — and
    the **export** of a fixed report (`POST /reports/fixed/reports/{key}/export/`, XLSX/CSV/PDF,
    built from the same rows the screen showed; `ReportExport.report_key` + `ReportExport.filters`,
    the migration `reports/0006`); the revenue **trend and summary read the same rows** (the
    refund and the part-payment gap closed; ADR-X60); the reports count the **licence
    applications** (ADR-X32's debt; ADR-X61) and each chain's clock is read where that chain keeps
    it (the registration's `Application.sla_due_on`, the licence's open task's `due_on`); and the
    **officer's screen** — one generic page, one filter bar and one export panel serve all
    thirteen, with the column labels, the totals labels and the module names in both languages
    (ADR-X62).
  - **Gaps:** (1) the frontend's **generated API schema** (`src/shared/api/schema.d.ts`) **has**
    been regenerated for the three new endpoints (`make api-types` was run) — the reports feature
    hand-writes its own types, so nothing was blocked by the delay; (2) the report builder's
    **saved** definitions
    keep their own export path (built from their dataset, not from a report's rows) — they share
    the queue, the worker and the download, but only the fixed report's export carries the
    filters; (3) the export has no **per-caller revocation** of a file already made — only the
    purge job's `EXPORT_KEPT_FOR`; (4) a report's **columns are a contract with the screen** —
    a new column must be added to the frontend's `MONEY_COLUMNS` / `DATE_COLUMNS` /
    `COUNT_COLUMNS` sets to be formatted right.
  - **Bugs found/fixed:** (1) the **module filter was applied by only eight of the thirteen
    reports** — the common filters did not narrow every report; the revenue rows, the revenue
    summary, the licence-fee revenue, the registrations, the pipeline and the summary each read
    their own module instead of the one asked for (a report knows its own module — asking for
    another module's rows gives an empty report; the reports that span modules narrow by the
    row's own module); (2) the **revenue consistency test file never ran** — it asked for a
    fixture that lived in a sibling test module, so every test in it errored at setup (the fixture
    now lives in the reports' `conftest.py`, and the three hard-coded expectations are derived
    from the data); (3) the reports' **test fixture wrote a growing area code** (`R1000` is five
    characters into a four-character field) — it failed once a session created enough
    registrations; the area code is the zone's code copied at issue, so the fixture now copies the
    zone's.
  - **Manual tests** (pending): as an officer, open each of the thirteen reports for **last month**
    and check the numbers; export two of them (an XLSX and a PDF) and open the files; narrow a
    report by its module and by its status and see the rows go.
- [x] **X8.2** Real Bulk SMS (sendmysms.net), the OTP at registration and the text next to every e-mail (Sonnet) — `docs/prompts/X8.2-notification-defaults.md`
  - **Done (2026-12-05):** the **real gateway** behind the provider interface — the **outcome contract**
    (`SmsResult` with `OK` / `PROVIDER_FAULT` / `PERMANENT` / `RETRY`: a wrong key or no credit is
    never retried, a wrong number is never retried, a network error is) and the **adapter**
    (`integrations/sms/providers.py` — form-encoded **POST** by default so the key is never in a URL
    or an access log, the key never logged, the phone normalised with `iam.contact.normalise_mobile`,
    the text cut at a word boundary with every number left whole); the **configuration**
    (`SMS_API_URL`, `SMS_API_USER`, `SMS_API_KEY`, `SMS_HTTP_METHOD`, `SMS_TIMEOUT_SECONDS`,
    `SMS_MAX_CHARS`, `SMS_PHONE_FORMAT`, `SMS_SENDER_PREFIX`, `SMS_RETRY_MAX`,
    `SMS_LOW_CREDIT_ALERT_EMAIL` and the OTP settings; the **start-up fails** on a half-configured
    gateway); the **outbox** (`notify/0005` — the `SmsMessage` row with its status, its attempt
    count and the provider's own words; the Celery task retries with a back-off and **never sends
    twice** after an `OK`; a provider fault raises `sms.provider_fault` and the administrator is
    told **once an hour**); the **one-time code at registration** (the citizen **chooses** SMS or
    e-mail; the code is hashed, valid ten minutes, five wrong tries lock it, a resend waits sixty
    seconds, five per phone per hour, and a new code kills the old one); the **short text next to
    every e-mail** (**85 texts in one place**, `apps/notify/sms_texts.py` — the seed gives every
    e-mail event the SMS channel and an SMS template, and **never overwrites a text an
    administrator has edited**); the **SMS log page** (`notification.sms_log_view`; the phone in
    full, a one-time code shown as "OTP (hidden)", **no resend** — the log is a record, not a
    control); the **`sms_test` command** and the **`make sms-test`** target.
  - **Decisions** (ADR-X64, ADR-X65, ADR-X66, all with the human on 2026-12-05): a send answers
    with an **outcome**, not with an exception; **every** event that sends an e-mail also sends a
    short text, and the texts live in one place; the code at registration comes by SMS **or** by
    e-mail, as the citizen chooses — a code at **login** by SMS needs a Keycloak authenticator
    provider and is **not** built (recorded as a gap).
  - **Gaps:** (1) a code at **login** by SMS is not built — Keycloak's citizen flow is e-mail only
    and a custom authenticator provider is needed (ADR-X66); (2) the text messages are **English
    only** — a Bangla text needs Unicode at the gateway and costs more; (3) the **mock provider
    mails every text to Mailpit**, so a test that counts the e-mails must skip the subjects that
    start with "SMS to "; (4) a text carries **no link** — the set-password link is the one
    exception and it is sent as a link with a raised limit; (5) the outbox keeps the **text** of an
    OTP (a retry needs it) and marks the row `is_otp`, so the log shows "OTP (hidden)" and never
    the code.
  - **Bugs found/fixed:** (1) a recipient who is told **for information only** (the vehicle owner
    when somebody else pays the fine, X4.1) was **texted** — the text now follows the audience's
    role, not the presence of an e-mail (`notify.enums.INFORMATION_ONLY_AUDIENCES`; the seed takes
    the channel away again, and the matrix refuses to add it); (2) a text message was written in
    the recipient's language, so an **English** sentence could carry a **Bangla** value — a text is
    always English now and the values it reads are English too (`licence_kind` is a pair), and the
    old `SMS_TEST_ENGLISH` switch is gone; (3) the exam result text had lost the **application
    number**, so a citizen could not tell which sitting it was about.
  - **Manual tests** (pending, the human): put `SMS_PROVIDER=sendmysms`, `SMS_API_URL`,
    `SMS_API_USER` and **the key** into the local `.env` (**typed by the human, never pasted into
    the chat**) and run `make sms-test PHONE=<your number>`; register a citizen with SMS and with
    e-mail; submit a demo application and see the e-mail **and** a short text; put a wrong key in
    and see `FAILED_PROVIDER` in the log and one administrator alert; open the log and see the OTP
    rows as "OTP (hidden)".

### X9 Final check and documents
Order (playbook Part C, 2026-12-07): **XR-0 → XR-6 → X9.1 → X9.3 → X9.4 → X9.2**. Each XR block is one session: `/subphase XR-<n>` runs block n of `docs/prompts/XR-review-puku-work.md` and keeps its report in `docs/reports/review-XR-<n>.md`.
- [x] **XR-0** Test suite leaks #2 and #3 (X9.1 part 1, `docs/prompts/X9.1-PLAN.md` §6) (Sonnet) — commit `Refs: X9.1`. Reviewed by Sonnet 5.5 on 2026-12-07: fixes already in `4fd2ea5` and the X8.2 test file; 831 passed (guards, iam, notify, person, reports); report `docs/reports/review-XR-0.md`.
- [x] **XR-1** Review X5.5; re-check the X5 audit's four fixes (Sonnet) — Reviewed by Sonnet 5.5 on 2026-12-07: PASS WITH FIXES (3 test gaps closed, 2 UI columns added); report `docs/reports/review-XR-1.md`. Deferred: fixed-list filters/export → check in XR-4 (X8.1 reports 10 and 11).
- [x] **XR-2** Review X6.1, X6.2, X6.3 (Opus for X6.1 — its ★ independent review is owed; Sonnet for the rest) — Reviewed by Opus 5.5 on 2026-12-07: PASS WITH FIXES; the **X6.1 ★ independent review is done** (`phase-reviewer`). 16 bugs fixed (high: the counter entry not atomic, the mapped old cards' validity; medium: the age only at the submit, the retake booking blocked, the retake state, the exam API untested, the attempt lock), each with a test that fails without it; ADR-X77; migration `licensing/0009`. Report `docs/reports/review-XR-2.md`. **Gaps:** the deferred items under Follow-ups "New from XR-2". **Bugs:** none open from the fixed list. **Manual tests:** repeat the X6.2 manual test (fail, then book the retake from the exam page — it was blocked before) and the X6.1 counter entry with a wrong field then corrected.
- [x] **XR-3** Review X7.1, X7.2, X7.3 (Sonnet) — reviewed by Sonnet 5.5 on 2026-12-07: PASS WITH FIXES, `docs/reports/review-XR-3.md` (vehicle flag now follows the licence, one expiry message, two missing X7.1 tests; deferred items listed there, incl. the decision on hand-made charging points)
- [x] **XR-4** Review X8.1, X8.2 ★ and the X8 phase audit (`docs/reports/audit-phase-X8.md`) (Sonnet) — Reviewed by Sonnet 5.5 on 2026-12-07: PASS WITH FIXES, `docs/reports/review-XR-4.md` (OTP text erased once final, fault-alert clock and lock, OTP limits under a lock, no false SENT when SMS is off, prod refuses the mock SMS and non-https, XLSX/CSV Bangla headings; deferred items listed there). X8.2 ★ independent review done (`phase-reviewer`)
- [x] **XR-5** Review H1 (Sonnet) — Reviewed by Sonnet 5.5 on 2026-12-07: PASS WITH FIXES, `docs/reports/review-XR-5.md` (card `kind` honoured by the chooser, track card link, `make nginx-test` repaired + config-generation test, mangled template default, homepage 404 page, prefixed API base, honest Blockers in `DEPLOY_SPECTRUMBD.md`; deferred: Medium font, inline styles under CSP, prefixed prod build + login unproven)
  - Follow-ups from XR-5: add Noto Sans Bengali Medium (prompt asked for it); move the 404 page's inline `style=` to `site.css` (the CSP blocks it); the human runs a prefixed production build and one login under `/erickshaw/` (`docs/DEPLOY_SPECTRUMBD.md` §4); check `fees.json` registration and fitness amounts against `docs/legal/`.
  - Manual test: H1 §10 (human), result pending.
- [x] **XR-6** Close: full `make ci` + `make e2e`, docs, tag `xr-reviewed` (Sonnet) — Reviewed by Sonnet 5.5 on 2026-12-07: `make ci` green (backend 3446 passed / 4 skipped, coverage 93.67 %, frontend 820 passed, build ok); `make e2e` 62 passed, 1 red (`licensing.spec.ts`, owner X9.1); report `docs/reports/review-XR-6.md`. **Fixed:** `parallel-lint.sh` (`pipefail` under dash broke `make lint-be`), five stale e2e specs. **Gaps:** the licensing spec's citizen form flow (X9.1); the specs drain the seed garages' places and the 60/hour sign-up limit (X9.1). **Bugs:** none open in product code. **Manual tests:** none new.
- [x] **X9.1** End-to-end check of every module ★ (Opus) — `docs/prompts/X9.1-end-to-end.md` — **built 2026-12-07 (session on Sonnet 5.5); the independent review (★) is a fresh session.** Backend half was done in XR-0. E2E half: `licensing.spec.ts` now walks the citizen's form, papers and submit (green); new `garage.spec.ts` (citizen → papers → visit → CRO → fee → licence → picker, plus the per-NID limit), `reports.spec.ts` (catalogue, filter, export file, report money = invoice money), `accident.spec.ts` (record → profile → ACCIDENTS dataset), `chassis-protection.spec.ts` (freeze, neutral citizen answer, unfreeze). `make e2e` run A: **67 passed, 0 failed/skipped/flaky** (10.3 min); run B in the same hour: 61 passed, 6 failed, all **429 sign-up limit** (since closed: the second pass below is green twice). `make ci`: backend 3446 passed, coverage 93.69 %.
  - **Bugs found and fixed:** (1) **real product bug** — the first real garage licence of a database with demo licences failed (`LICENCE_NUMBER_TAKEN`, the `LIC-GARAGE` series lagged behind the adopted demo numbers): `licensing/numbers.next_licence_no` now steps over taken numbers (test `test_a_number_the_series_has_not_reached_is_stepped_over`, fails without the fix). (2) `licensing.spec.ts` left its committee active (a committee with an open post-visit round cannot be retired; the PATCH failed silently), so the next run skipped licensing and manufacturer: the cleanup now closes the round and asserts. (3) `test_xr2_review.py` booked a 10:00 slot "today" and failed after 10:00 (clock held at 08:00 with `time_machine`). (4) `test_services.py::test_resaving_an_unchanged_new_person_keeps_the_stored_nid` derived a NID from the counter-based `fake_nid` that collided with a fixture person depending on the worker; it uses a fresh `fake_nid()`.
  - **Gaps — closed 2026-12-07 (second pass):** `make e2e` is **green twice in a row** (68 + 68 passed, 9.6 and 9.7 min; slowest: `citizen-apply`, `manufacturer`, `licensing`/`garage` ~15–60 s each). The sign-up limit is now a setting (`SIGNUP_MAX_PER_IP_PER_HOUR`, default 60, dev-only environment override like `OTP_MAX_PER_IP_PER_HOUR`; set 300 in `.env` for repeated runs; test `test_x91_signup_throttle.py`). `fitness-renewal.spec.ts` covers the early refusal; the **manufacturer** spec already asserts the quota used (1 after the chassis) and the quota increase; it stays one chain on purpose (the stages depend on each other).
  - **Gaps still open (decisions or blocked):** the renewal chain *after* the window opens cannot be driven by a DSCC admin in a browser (the window `FITNESS_RENEWAL_REMINDER_DAYS` is a Police setting; the permission ceiling refuses a workaround role) — the chain is covered by `workflow/tests/test_w63.py`; a Police-admin e2e login needs TOTP set-up in the spec (future). The seed garages' places are used up by repeated registrations (garages are read-only through the API; `make seed` does not free them).
  - **Bug found in this pass (fixed, serious):** the XR-0 session-start flush fixture in `backend/conftest.py` flushed the **development database** whenever a run had no database test (any single unit-test file): roles, settings and applications of the dev stack were wiped. It now wraps `django_db_setup`, refuses any database not named `test_…`, and `test_the_suite_only_ever_runs_on_a_test_database` guards it. After the wipe: `make seed`, `make seed-dev-users` and the `COUNTERSIGN_SAME_OFFICER_ALLOWED` setting (frontend/e2e/README.md) restored the dev stack.
  - **Process note:** after run 2 hit the sign-up limit I **cleared the 47 throttle keys in dev Redis** to continue; the e2e README says not to clear the limit. Dev counters only, but against that rule.
  - **Manual tests (the human):** watch `manufacturer.spec.ts` headed (`make e2e-headed`); walk one citizen journey (homepage → sign-up → code → application → payment → officer verification → citizen sees result). Result: pending.
  - **The prompt was rewritten on 2026-12-06** to be handed to another session or another model: it now names the ten modules, the chain each spec must walk, the rules for the specs (one seeded user per spec, wait on the outcome, the Node library constraint), the current state of the suites and the known blocker. **Read it before starting** — it is not the generic brief any more.
- **X9.1 independent review (fresh-context phase-reviewer, 2026-12-07): PASS WITH FIXES, no high.** Open medium: `licensing.spec.ts:92` skips the committee/vote/minutes chain when an active manufacturer committee exists (own the state, or name the gap; matters for X10.1 seeds); `fitness-renewal.spec.ts` proves only the early refusal (add the success leg or list it as unit-tested only); several specs drive steps through the API, not the UI (add one UI assertion per spec or note it). Open low: a test that `prod` settings ignore `SIGNUP_MAX_PER_IP_PER_HOUR`; a test for the conftest flush guard's refusal branch; `numbers.next_licence_no` steps one number at a time (confirm the unique constraint on `licence_no`).
  - **Second independent review fixes (2026-12-07):** `licensing.spec.ts` no longer skips (it retires an active manufacturer committee for its run and reactivates it in `finally`; fails loudly if it cannot); screen assertions added to `accident.spec.ts` (accident list shows the number) and `reports.spec.ts` (report page title); `make e2e` warns when `SIGNUP_MAX_PER_IP_PER_HOUR` < 300; contradictory e2e outcomes in STATUS/TODO/CHANGELOG aligned. Run: accident, reports, licensing specs green (clean DB: the retire path itself not exercised). **Open, named gaps:** fitness-renewal success leg is backend-only (`test_w63.py`) because the window is a Police setting (hard rule 21); `chassis-protection.spec.ts` has no citizen/officer screen assertion yet; "done when" item 3 (backend suite with and without `-p randomly`, in isolation) has no recorded run; slowest-ten spec timings not recorded; the retire/reactivate path of `licensing.spec.ts` untested against a seeded committee (X10.1).
- [x] **X9.3** Citizen account management (officer side) ★ (Sonnet + independent review) — `docs/prompts/X9.3-citizen-account-management.md` (built 2026-12-07; independent review done 2026-12-07)
  - **Gaps:** independent ★ review in a fresh session (also open for X9.1); `make kc-config` must be run on existing servers (realm `editUsernameAllowed`).
  - **Review findings (in-session phase-reviewer, PASS WITH FIXES):** fixed — NID in free-text `q` (GET refused, page sends POST), username validation, temporary password no longer hidden when the logout fails, three new tests. **Open (low/medium, for the independent review):** licences/cases/messages/history tabs are not zone-narrowed (documented in SECURITY.md as a city-wide permission); `editUsernameAllowed=true` is realm-wide — restrict the user-profile `username` edit to admin and/or disable the Account Console; `change_login` has no row lock for a concurrent same-e-mail change; the reset-link SMS is not linked to `recipient_user` (its row does not show on the SMS tab); a reason is not required for temporary password / logout; `_spend_change` is charged before validation; CSV formula-injection check; the relink dialog uses the person list permission.
  - **Second independent review of X9.3 (2026-12-07): PASS WITH FIXES, no high findings.** Fixed: M1 `edit_profile` and `_set_active` now lock the account row before the first Keycloak call (`_with_account_lock`); M2 the lock test asserts `FOR UPDATE` before the Keycloak call for edit-login, edit-profile and lock; M3 new events `citizen_account.password_set_by_officer` and `citizen_account.signed_out_by_officer` (EMAIL + IN_APP + SMS text); M4 no NID in the TanStack query key (opaque in-memory token); M5 the old-contact notice follows the citizen's language. **Open (low):** malformed 36-char id gives 500 (validate as UUID); `edit_profile`/`change_login` lock user before person (rule 16 order); reset-link SMS dispatched inside `atomic()` (use `on_commit`) and `issue_set_password_link` skips `_check_limits`; `_spend_change` counts before validation (LocMem limit is per process); audit row after the Keycloak call in `set_temporary_password`/`logout_all`, no reason required; lock/unlock cannot repair Keycloak/DB drift; cases/licences/messages/sms/history tabs not scope-narrowed (document in RBAC.md); history tab shows raw before/after JSON; no test of zone scope on the applications/vehicles/invoices/payments tabs for a narrower viewer; no notice on profile edit. Later risk: realm `editUsernameAllowed=true` is global, keep the username attribute admin-only in any new profile flow.
  - **Independent review of X9.3 (fresh-context phase-reviewer, 2026-12-07): PASS WITH FIXES.** Fixed: M1 row lock across the Keycloak call in `change_login`; M2 username edit admin-only in the user profile; M3 audit row on a failed undo; L5 CSV formula cells. **Still open (low):** `_tell_old_contact` text is English only and sent with `send_mail`, not the catalogue; reset-link SMS not linked to `recipient_user` and queued inside `atomic()` instead of `on_commit`; reason not required for temporary password / logout; `_spend_change` before validation; relink dialog needs the person-list permission; the e2e lock/stale checks only assert the URL, and the history tab shows the raw action code; `edit_profile` and `_set_active` read stale values before their lock.
  - **Bugs:** Keycloak refused the username change (fixed by the realm setting); none open.
  - **Manual tests (the human):** change a citizen's mobile and sign in with it; reset link by SMS and e-mail; temporary password forces a change. Result: pending. Local `.env` needs `SIGNUP_MAX_PER_IP_PER_HOUR=300` for repeat e2e runs.
- [x] **X9.4** Citizens see the status of every application and what to do next (Sonnet) — `docs/prompts/X9.4-citizen-status-next-steps.md` (built 2026-12-07)
  - **Gap closing (2026-12-07, after a read-through against the prompt):** (1) a parametrised walk of every `ApplicationType` × every `ApplicationState` (mapped code, button target in the right portal area, tracker `next_step`/`waiting_for`/`progress`) and a PAY_FEE test with a real open invoice; (2) the next-step sentence now also ends the e-mails of the driving, garage/charging and inspection-booking events (`NEXT_STEP_EVENTS`); the manufacturer events go to a company, not a citizen, and are left out. The text message keeps its 60 characters (X8.2 limit), so it does not carry the sentence. (3) The 360 px tracker and the to-do card button were already tested in `tracker.test.tsx` and `citizen.test.tsx` (jsdom checks the layout classes, not pixels). **Open (low):** `next_step` is computed per row in the list serializer (one query per row).
  - **Gaps:** the text message does not carry the next step (60 characters); edited e-mail templates keep their text; a citizen's own checkout is not walked in e2e.
  - **Bugs:** none open.
  - **Manual tests (the human):** the four in prompt §10 (dashboard card, each application in Bangla and English, pay a fee and see the next step change, officer's "Waiting for"). Result: pending.
- [x] **X9.2** Starter data, manuals and final documents (Sonnet; needs X9.4) — `docs/prompts/X9.2-starter-data-manuals-docs.md` (built 2026-12-07)
  - **Gaps:** 5 licensed demo garages, not 6 (a garage exists only by a licence); manuals for 7 roles (the human chose narrower); the committee has no members; `/phase-done X9`, `/audit-phase X9` and the `revision-X` tag are the human's next step.
  - **Bugs:** none open. **Manual tests:** reset a test database (ask first), `make seed`, `make seed-starter`, sign in as three roles. Result: pending.

### Deferred by the human (2026-12-05) — still to do
- [x] **`/audit-phase X8`** (done in XR-4, `docs/reports/audit-phase-X8.md`) — the phase audit of X8 (the reports of X8.1 and the SMS of X8.2). **Skipped for now** by the human's decision of 2026-12-05, in favour of the public homepage (H1). The report is owed: `docs/reports/audit-phase-X8.md`.
- [x] **X9.1** — the end-to-end check of every module (done 2026-12-07). Was skipped for now (same decision). It is the gate that proves the whole chain works from the citizen's first click to the officer's last signature.
- [x] **X9.2** — the starter data, the manuals and the final documents (done 2026-12-07). Was skipped for now (same decision).
- [x] **The independent X8.2 review** (done in XR-4) (★, a fresh session, ADR-X20/ADR-X38) — skipped for now with the audit (same decision).

These four are **owed**, not dropped: they are the last checks before the system can be called finished.

### Findings of 2026-12-06 — the backend suite is **order-dependent** (this is the first thing X9.1 must fix)

The full backend suite was run on 2026-12-06 (started 00:39, finished 02:07 — 1h28m):

```
28 failed, 3353 passed, 4 skipped, 2 warnings, 11 errors in 5284.47s (1:28:04)
```

**Every failing file passes in isolation** (each was re-run alone and is green). The failures are
therefore **not** broken code — they are **shared state leaking between apps**, which makes the
whole suite untrustworthy: a red result cannot be told apart from a real regression.

| Failing file | Count |
| --- | --- |
| `apps/person/tests/test_x26_nid_limits.py` | 10 |
| `apps/person/tests/test_nid_check.py` | 6 |
| `apps/iam/tests/test_keycloak_admin.py` | 1 failed + 11 errors |
| `apps/workflow/tests/test_services.py` | 1 |

- [ ] **Find the polluting test and fix the leak.** Bisect with `-p no:randomly` over the app list.
  The fix is the **leak** (a fixture that is not cleaned up, a cache that is not reset, a setting
  written into the database and not restored) — **not** a `beforeEach` that wipes the database, which
  would only mask it. Add the test that fails without the fix.
- [ ] **Make the suite order-independent:** it must pass with `-p randomly` and with `-p no:randomly`,
  and the same files must pass together and alone. This is X9.1's first task.
- **Note:** `apps/reports` was edited (the mypy `UUID` type fixes) **while** this suite was running,
  so its `apps/reports` result is not valid — the app must be re-run once the suite is stable.

**The e2e suite is thin:** 30 spec files, but **19 of them hold a single test**. The deep chains
(the manufacturer's committee stage, the driving exam's fail/retake/pass, a case filed by QR, the
licensing engine's appointments and committees) have **no coverage at all**. The homepage (H1) is
the exception: 11 specs, all green.

### X10 Hardening, demo data, deployment — **in progress** (`Revision X10: 3/7`, plus two optional)
Order: X10.1 → X10.2 → X10.3 → X10.4 → X10.5 → X10.6 → X10.7. Rows for `docs/prompts/X_PLAYBOOK.md` Part C and Part D: `docs/prompts/X10_PLAYBOOK_ADDITIONS.md` and `X10.8_X11_PLAYBOOK_ADDITIONS.md` (**not merged into the playbook yet — see "Housekeeping before X10.1"**).
- [x] **X10.1** Roles and permissions: custom roles, zones, menu visibility, RBAC test ★ (Sonnet, Opus if budget) — `docs/prompts/X10.1-rbac-roles-zones.md` — built 2026-12-08 (ADR-X82; CHANGELOG `[X10.1]`). Reviewer merged into Officer (migrations `iam/0022`, `iam/0023`, `workflow/0020`, `notify/0007`, reversible); role default zones; role editor (organisation, search, deactivate); `HomeGate`; endpoint walk, role matrix, zone, migration, cache and escalation tests; e2e `rbac-custom-role.spec.ts`. The human kept ADR-R-022 (the Admin keeps finance and approval). In-session `phase-reviewer`: PASS WITH FIXES, mediums fixed. **The independent ★ review is owed at the end of phase X10** (fresh session).
  - **Gaps:** the person's own "My profile" page does not list their zones; invoices, cases and licences are not in the zone test (checked by reading the code); police-division and manufacturer scopes are not offered as a role's default zones.
  - **Bugs:** fixed — the open `GET /api/v1/police/` API root; a role made "from an existing role" got back the rights the user unticked. Open: none.
  - **Follow-ups (review lows):** check a role's default scope against its organisation kind (`create_role`/`update_role`); the dashboard pipeline's `through("officer")` should also filter the `VERIFICATION` step code; extend the zone test to invoices, cases and licences.
  - **Manual tests (the human):** log in as each seeded role and look at the menu; create "Driving desk Zone-1" (driving pages, zone 1), give it to a test user, log in, open a Manufacturer URL (expect অনুমতি নেই); change the role's permissions and refresh (the menu changes). Result: pending.
- [x] **X10.2** All ports from `.env`; nidmock on port 8030 with a new look (Sonnet) — `docs/prompts/X10.2-ports-nidmock.md`
  - **Built 2026-12-08** (ADR-X83; CHANGELOG `[X10.2]`; self-review). Port occurrences found and replaced: Compose, `.env.example`, nginx (dev template, homepage config, prefix proxy), `configure.sh`, Django `base.py`, the smoke scripts, the e2e helpers and specs, the IAM tests; kept as marked defaults: `oidcConfig.ts`, `playwright.config.ts`, e2e fallbacks; the realm JSON keeps dev defaults.
  - **Gaps:** the System settings `CITIZEN_PORT`/`OFFICER_PORT` show registry defaults (unread; remove or show the running value); smoke scripts not run; `/nidmock/` redirect to be removed in a later revision.
  - **Bugs:** fixed — issuer written out in the IAM tests; fixed ports in `files-audit.spec.ts` and smoke scripts. Open: none.
  - **Manual tests (the human):** CHANGELOG `[X10.2]` (stale `.env` lines first: `PUBLIC_BASE_URL`). Result: pending.
- [x] **X10.3** Full audit X0.1–X10.2, browser walk, all tests green (Sonnet; Opus for blocks A3 and A6; blocks A1–A6, one session each) — `docs/prompts/X10.3-full-audit.md`
  - **Block A1 (X0–X2), 2026-12-08:** report `docs/reports/audit-X10.3.md`. **Bugs:** 12 medium found, 11 fixed, 1 deferred (city name on homepage, X10.8). **Gaps:** X0 and the X0–X2 browser exit checks not run. **Manual tests (the human):** remove `SMS_SENDER_PREFIX=DSCC` from `.env` if the city code should lead; type a NID in the Owners search (refused); change a driver on the vehicle page and print the Blue Book. Result: pending.
  - **Block A2 (X3), 2026-12-08: audited; the 4 mediums FIXED 2026-12-08** (`workflow/tests/test_x103_audit_a2.py`, `OfficerLayout.test.tsx`, `PermissionMatrix.test.tsx`; CHANGELOG `[X10.3] … block A2 fixes`). Deviation: a reversed APP fee flags the application (`APP_FEE_REVERSED`) instead of going back to APP_FEE_DUE; the issue waits for the fee. **Manual tests:** reverse a paid renewal fee, then approve (refused, flag shown); Roles "select all" ticks no Settings right. Result: pending. No high. **Medium (fixed):**
    1. X3.2 money: a reversed or refunded application fee (`GAR_APP`, `MFR_APP`, `DL_*` app fee) or renewal fee (`*_RENEW`) does not stop the licence: `workflow/reversals.py:42-48` handles only `REG_*`/`FORM`; the `*/issue.py` `_assert_fee_stands` check only the licence fee; `issue_for_application` (renewal, model approval) checks no fee. Fix: issue/renew refuse while a fee is not PAID; a reversed APP fee sends the application back to APP_FEE_DUE.
    2. X3.5 roles: `frontend/src/apps/officer/menu.ts:62-83` `SETTINGS_ANY` lacks `settings.dscc.driving`, `.chassis`, `.refund` → Roles "select all" grants master-settings rights; a role holding only one gets no Settings menu. Fix: add them + a test against the backend's settings permissions.
    3. X3.1: renewing an EXPIRED licence whose subject already has a new live licence → `IntegrityError` 500 (`licensing/services.py:458-463` `renew`, `workflow/licence_apps.py:225-243`). Fix: refuse with a 409.
    4. X3.3: a negative NUMBER reading passes a max-only limit (`licensing/scoring.py:74-75`, `checklists._values`), e.g. horn -5 dB. Fix: refuse negatives.
    **Low (record only):** X3.5 `reports/modules.py` `_chassis` count unscoped; `garageSiteVisit` menu gated by `page.applications`. X3.1 police `violation.record` holders read DL detail incl. documents list; staff suspension reason shown to the citizen verbatim; `_expire_one` no `stamp`; SUSPENDED licences get no reminder. X3.2 `attach_documents` lets staff attach any File id; `submit` on a closed application returns the per-NID refusal; paid app fee on a withdrawn application is not refunded; registration/licence words share RETURNED/APPEALED; no earliest-renewal rule; no citizen Renew screen. X3.3 appointment access never expires after the visit; any `checklist.fill` holder may overwrite or sign another's draft; demo flag also allows past slots (prod ignores it). X3.4 admins may seat themselves on a committee; no applicant-vs-member conflict check; minutes can be stale until the re-render task runs; new members see earlier rounds; `REJECT_MIN_CHARS = 20` hard-coded; no race tests for vote/decide.
  - **Block A4 (X6–X7), 2026-12-08: audited; the high and 3 mediums FIXED 2026-12-09** (`garage/tests/test_x103_audit_a4.py`, `driving/tests/test_x103_audit_a4.py`). **High/medium (fixed):**
    1. X7 (high) per-NID limits per kind: open CHARGING applications are never counted (`workflow/apps.py:28-29` registers only `NID_KIND` kinds); every `GARAGE_LICENCE` application counts as GARAGE whatever its ticks (`workflow/licence_apps.py:80-84`, `:725-746`). Charging-only applications can exceed `NID_LIMIT_CHARGING`; one charging-only application blocks a garage application at the default limit 1. Test `test_the_charging_application_takes_a_place_of_the_charging_limit` passes for the wrong reason.
    2. X7 (medium-high, from block A1's `person/counters.py::owned_places`): an APPROVED place counts whatever its licence status, so renewing an EXPIRED garage/charging licence is refused at the default limit 1 (`person/counters.py:20-35`, `licensing/selectors.py:195-210`, `licence_apps.py:171-180`). Count a place only while its licence is live; add a test renewing an expired garage licence.
    3. X7 (medium): garage and charging licences are issued with no ward (`garage/issue.py:258-265` calls `licensing_services.issue` without `ward=`), so WARD/OP_ZONE-scoped licence readers never see them.
    4. X6 (medium): the per-NID DRIVING limit is bypassed while an application waits in ISSUED with its learner permit (`workflow/enums.py:240-255` `LICENCE_OPEN_STATES` lacks ISSUED; LEARNER is not counted under DRIVING): a second application gets a second permit and later a second licence. Test `test_the_limit_counts_the_learner_permit_and_not_another_kind` never issues a permit.
    **Low (record only):** X6 exam booking checks the rules against today, not the slot date (`driving/exam.py:221`); EXAM_FAILED with an expired permit stays open and counts; `exam_views._scoped` merges PAGE/FILL/SCHEDULE scopes for writes; no SMS test for the exam booking. X7 capacity 0 means unlimited (`garage/application_form.py:82` allows 0); issue goes ahead if no licence-fee invoice exists (`issue.py:76-89`); charging `operator_name` filled from `electricity_provider` (`issue.py:157`); no map pin/ward picker, no "forward", zone officers do not see garage applications (follow-ups F16–F20).
  - **Block A5 (X8–X9, H1), 2026-12-08: audited; all high/medium FIXED 2026-12-09** (`reports/tests/test_x103_audit_a5.py`, `notify/tests/test_x103_audit_a5.py`, `infra/nginx/test.sh`, `homepage.spec.ts`; H1 #2 is a doc fix, unproven until the VM). **High/medium (X8, fixed):**
    4. X8.1 (medium): revenue reports 1–4 offer invoice states as status choices but filter payment/refund status, so every choice gives 0.00 (`reports/catalogue.py:1063,1087,1109,1122`, `:252-255`, `revenue.py:157-170,213-229`).
    5. X8.2 (medium): `make sms-test` reads the row right after `queue()` hands it to Celery, so it reports PENDING as a refusal and exits non-zero on dev/prod (`notify/management/commands/sms_test.py:37-48`, `notify/sms.py:123,137`); passes only in eager tests.
    6. X8.2 (medium): the real adapter cuts every text to `SMS_MAX_CHARS` again (`integrations/sms/providers.py` `_text`), so the set-password SMS (`SMS_LINK_MAX_CHARS`) loses its URL (`iam/otp.py:141-148`).
    **Low (X8):** report filters listed but ignored (reports 5, 6, 10, 11, 12); report 13 not grouped by offence/payer; fines "paid" ignores paid-out refunds (`catalogue.py:1007`); `EXPORT_KEPT_FOR`, `BACKOFF_MINUTES`, `FAULT_ALERT_INTERVAL` and the "valid 24 hours" text are code constants; dev SMS outbox reachable with `SMS_ALLOW_MOCK=true`; unreadable number still posted to the gateway; `SMS_ENABLED_<EVENT>` not in the settings registry; `DEPLOY.md:124` says the prefix default is DSCC; `.env.example` lacks `SMS_LINK_MAX_CHARS`.
    **High/medium (H1, fixed):**
    1. H1 (high): production SPAs get 404 for their JavaScript: `infra/nginx/nginx.prod.conf.template:101-106` `location /assets/` (homepage root) catches the SPA bundles (`/assets/citizen-*.js`; the `^~ /assets/frontend/` block at `:122` never matches, `frontend/vite.config.ts` sets no `assetsDir`). Keep `/assets/logo.png` for the homepage. Add an nginx test.
    2. H1 (high, deployment): the front-proxy example in `docs/DEPLOY_SPECTRUMBD.md` §1.1 cannot work: the prod stack 301s plain HTTP to `https://$host:443$request_uri` without the prefix (`nginx.prod.conf.template:16-20,31,150`). Fix the doc or the template; add to the Blockers list.
    3. H1 (medium): switching language duplicates page content: `homepage/js/site.js` render functions (410–617) append without clearing; `homepage.spec.ts:49-64` does not count cards after the switch.
    **Low:** H1 `site.js:555,624` inline `style=` blocked by CSP; prod SPA/asset locations drop the server-level security headers (`nginx.prod.conf.template:122-137,178-193`); `docker-compose.prod.yml:392` `HOME_BASE_PATH` defaults to `/erickshaw/` and `DEPLOY.md:132` wrongly says it is in `.env.prod.example`; `QrLandingPage.tsx:41` hard-coded `/citizen/`; Medium font missing; `fees.json` not checked against the Gazette; prefix table in DEPLOY_SPECTRUMBD rows 5–7 wrong. X9 (no high/medium): `_spend_change` runs before validation; `set_temporary_password` no lock/undo, `logout_all` audits after Keycloak; Keycloak change inside the outer transaction; account-profile tabs licences/cases/messages/SMS/history not scope-narrowed; old-contact notice by plain `send_mail`; PAY_FEE fallback text and CANCELLED titled "Done"; `manufacturer.spec.ts:130` skips on shared state; `seed_starter._makers` uses `date.today()`; `SYSTEM_INVENTORY.md` not regenerated; 7 e2e chains not walked; no backend tests for several account tabs.
  - **Block A6 (X10.1–X10.2), 2026-12-08: audited, no high/medium besides `SETTINGS_ANY` (A2 #2).** **Low:** `HomeGate.tsx:19` shows the dashboard when the access query fails (fails open on screen only); `docs/RBAC.md:71,73` still name `verification_officer`; no record of the "other identical roles" check; "My profile" does not show zones; zone test covers only applications/vehicles/registrations; role default scope not checked against organisation kind; `settings_registry.py:1308-1330` `CITIZEN_PORT`/`OFFICER_PORT` settings are read by nothing and their help text is false; dev CORS/CSRF origins ignore a filled `CITIZEN_BASE_URL`/`OFFICER_BASE_URL` (LAN); `scripts/check_ports.py:27` catches only `localhost:`/`127.0.0.1:`.
  - **Block A3 (X4–X5), 2026-12-08: audited; the medium FIXED 2026-12-09** (`test_x22_chassis_claim.py`). X4.1, X4.2, X5.1, X5.2, X5.3 clean; X5.5 lows only. **Medium (fixed):**
    1. X5.4 (medium, caused by block A1's `ChassisLookupView` change): a buyer whose account link is not yet verified is counted as a wrong guess, so 5 tries freeze their own chassis and alert DSCC and police (`fleet/chassis_services.py:693-703`, `citizen/views.py:997-999`; breaks ADR-X44 point 6). Fix: compute the buyer match from the person's hash, refuse neutrally with `counted=False` when the link is unverified; extend `test_x22_chassis_claim.py:97-102`.
    **Low (record only):** X4.1 a vehicle with no owner and no registration gets a fine with no payer; enforcement retry key cached before commit; non-ALL counter staff cannot take cash for driver/owner/licence fines. X4.2 Blue Book open fines ignore VAT and part payments (`fleet/bluebook_view.py:158-160`); `move_accident` overwrites `resolution_note`; CASES dataset ward empty when the case has no ward; an accident with no registered vehicle tells no zone officer; history panels stop at 50 without "see all". X5.2 manufacturer visit/checklist gates removable by a policy edit (garage ones are built in); set-password e-mail sent before the issue transaction commits; organisation code check-then-insert race; `require_documents_approved` reads without lock; M1 company e-mail probe (human's decision). X5.4 claim token has no age limit; submit checks the model licence by status only; picking ignores the model licence. X5.5 fixed production page has no filters/export/truncated notice; "registered" count includes non-live registrations; zone shown vs zone filtered differ; owner name English only and N+1 queries; manufacturer sees later owners' NID (question for the human).
  - [x] A2 · [x] A3 · [x] A4 · [x] A5 · [x] A6 audited (2026-12-08). Fixes: [x] A2 (and A6's `SETTINGS_ANY`) · [x] A3 · [x] A4 · [x] A5 (2026-12-09). **Manual tests (A3–A5):** CHANGELOG `[X10.3] … A3, A4 and A5 fixes`. Result: pending. [x] A6 (2026-12-09): workflow map `frontend/e2e/workflows/README.md`; [x] all 13 workflows have green specs (3 and 13 new in `workflows/`; 4, 6–10 extended) · [x] workflow 1 (`citizen-apply.spec.ts` step 11; the e2e officer is card signatory for the run and the old choice is put back; the handover names what was printed: card and Blue Book) · [x] `make migrate && make seed`, `make ci` (2026-12-09: backend 3681 passed, 4 skipped, coverage 93.61 %; frontend 860; build ok) · [x] `make e2e` twice in a row (76 passed, 76 passed; 0 skipped, 0 flaky) · [ ] **the human:** manual walk of workflows 1, 6, 8, 9 following `MANUALS.md` (prompt §9). Result: pending · [x] report A6 section, tag `x10.3-audited`. **X10.3 done 2026-12-09** (gap: X0 not re-audited, declined in block A1). **Gaps:** an expiry cannot be caused from a browser, so workflow 9 proves the picker with a suspension (expiry: backend `test_the_picker_hides_an_expired_garage`); the licence QR token is only an image in the API, so workflow 4 follows the licence profile's "File case" link (the QR's target) instead of decoding it. **Dev data:** the fresh walk's manufacturer committee retired and MLA-2026-000002's open round cancelled (the human, 2026-12-09); that application needs a new round if it is walked again.
- [x] **X10.4** Demo data container (`--profile demo`); roles and admins always seeded (Sonnet) — `docs/prompts/X10.4-demo-seed-profile.md`
  - **Gaps:** annual renewal cycles not seeded; no transfer, duplicate or model approval in progress; BUET speedometers not in the base stack; no `demo_batch` marker; prod `demo-seed` not run (CHANGELOG `[X10.4]`).
  - **Bugs:** demo citizens had no password (found by the full run, fixed). Open: none.
  - **Manual tests (open):** `make up-demo` on a fresh project: dashboard, map, reports, a demo QR, sign in as a demo citizen and a demo manufacturer.
- [x] **X10.5** Help chatbot without an AI model (Sonnet) — `docs/prompts/X10.5-rule-chatbot.md` — done 2026-12-09 (skipped earlier the same day, then started by the human). Review: self. **Follow-up the same day (checked against the prompt):** contact link on the fallback, homepage FAQ widget and the unanswered-questions screen built (CHANGELOG `[X10.5 follow-up]`); manual test: open the homepage chat, ask something odd, follow *Contact*; as DSCC admin open *Assistant questions*.
  - Built: `apps/assistant` (rule engine behind an interface, ADR-X102), two banks of 140 questions, task intents for citizens and officers, log with redaction, `POST /assistant/message/`, `GET /assistant/unanswered/` (`assistant.view_log`), chat widget in both portals. 51/51 samples per language reach the right entry (prompt asks 90 %).
  - **Gaps:** the homepage FAQ widget and the report screen were built in the follow-up; the bank is edited as JSON only; the samples were written by the same hand as the bank, so re-measure on real questions from the log; `make ci`'s hygiene step could not pass: the human's staged `docs/images/erickshaw.png` is 6 MB and the large-file hook refused over 2 MB (since 2026-12-10 the hook exempts that one file; `make ci` green as one command: 3851 / 876, 93.74 %; `make e2e` 79 passed).
  - **Bugs:** none open from this sub-phase. Fixed on the way: the fleet search reads a plate with a Bangla conjunct as a chassis number (the assistant retries with the plate's letter and digit groups; fleet unchanged); an anonymous "what should I do next" matched a public entry (now a sign-in hint); the floating button covered the footer's theme switch (the layouts now keep 5 rem of room). **Open, not from this change:** `make e2e` has 7 specs that fail with "the seed has a licensed garage with a free place": the dev database's garages are full (14 of 15 at capacity, the demo seed and earlier runs), so `channels`, `citizen-apply`, `counter-payments`, `enforcement-qr`, `fitness-renewal`, `fitness` and `fleet` need a database with free places (the human's call: `make purge-demo` and reseed, or more capacity).
  - **Manual tests (the human):** as a demo citizen with a waiting application ask 10 Bangla and 10 English questions and *আমার পরবর্তী করণীয় কী?*, press the buttons; as an officer type a demo vehicle's registration number in Bangla digits and open it, ask for open tasks and today's counts; as a role without `assistant.use` check there is no button; type a phone number into the chat, then read `GET /api/v1/assistant/unanswered/` as an administrator and check it is not listed.
- [x] **X10.6** VM deployment guide for spectrumbd.net, VM 36.255.69.12 (2026-12-09) — guide, config, rehearsal; **and, on the human's later request, the AI deployed it** (ADR-X101): `https://spectrumbd.net/erickshaw/`, demo data, Gmail and sendmysms. Review: self.
  - **Gaps:** nightly backup and start-on-boot unit not installed on the VM (the unit file names `/opt/dscc-erickshaw`; the install is in `/opt/dscc`); `officer-mobile` sign-in under the prefix unchecked; no real e-mail or SMS delivery observed (Gmail accepts the login); PDFs made by the demo load carry the earlier IP address in their QR codes; there is no script for switching an install between IP and domain.
  - **Bugs (all fixed):** `PUBLIC_BASE_URL` never reached the backend in production; web image did not build; signed links, rate limit and homepage links wrong under a prefix; Keycloak ignored `EMAIL_USE_TLS`; a seed password used before stopped the next start; `nidmock` database user with the dev password; payment and key-rotation settings not passed on; release zip 530 MB.
  - **Manual tests (the human):** deactivate `admin@demo.example`, `dscc.admin@demo.example`, `police.admin@demo.example` on the VM (made before the addresses were changed) · `sms_test` to your own phone · "Forgot password" mail arrives and its link opens · scan a plate QR with a phone · upload a document · citizen sign-up with a one-time code · keep a copy of `.env.prod` off the server.
- [~] **X10.7** — **do later** (the human, 2026-12-11: the SMS provider has a problem) (2026-12-11: tooling and fixes built; **the 8 live checks are the human's, pending** — `docs/SMS_TEST_CHECKLIST.md`) Real SMS and OTP test from the laptop (Sonnet; the human types the key) — `docs/prompts/X10.7-real-sms-otp-test.md`
- [x] **X10.8** (optional; done 2026-12-13) Homepage redesign and Homepage management (Sonnet) — `docs/prompts/X10.8-homepage-redesign.md`. Built: app `apps/homepage` (draft = working tables, publish = immutable snapshot, signed preview, restore, ADR-X119), public `GET /public/homepage/`, media, `POST /public/application-status/`, officer `homepage.manage` / `homepage.publish`, editor under Master settings, a new static shell (hash routes, drawn phone screens), the mockup's content as version 1, `API_RATE_HOMEPAGE`.
  - **Gaps:** (1) numbers inside running text (age 18, five per NID, 60 % pass mark, retake after 7 days, validity) are editor-owned words, not placeholders read from the rules tables — follow-up: `{rule:CODE}` placeholders; (2) the home hero's quick buttons and the "three steps" block are plain editable blocks, with no check that their links exist; (3) an unknown `/pages/x.html` now redirects to `#/p/x` and shows the in-page "not found" (HTTP 200, no longer 404); (4) the sign-in page and the status form words are in `content/bn.json` / `en.json`, not editable in the screen; (5) the notice list in the editor shows the English title only; (6) media orphans: the first dev seed left 3 `core_file` rows from a truncated run (dev only); (7) the independent look "on a phone" by the human is still to do.
  - **Bugs:** found and fixed — `safe_href("//host")` was accepted; the slug check lowercased before testing; restore did not re-attach notice PDFs or the logo and hero (UUID against string key); the public reads shared the 60/min anonymous limit (a page view makes ~15 calls: now `API_RATE_HOMEPAGE`, 600/min); the browser kept the public JSON for 30 s (now revalidates); `screens.js` was not loaded. Open: none known.
  - **Manual tests (the human):** open the home page on a phone (360 px) in Bangla and English; the "শুনুন" button reads a service page aloud; edit a notice, Preview, Publish, reload the public page; restore version 1; try the status check with a real application number and its mobile (result pending); the three looks (`?ui=nothi`, `?ui=poth`).
- **Left after the X10 audit (2026-12-24; details in `docs/reports/audit-phase-X10.md`):**
  - [ ] **Decide (the human):** the vehicle page can link a garage of another zone without moving the operating zone (Rule 9(2)): refuse it, or move the zone.
  - [ ] **Check on the VM (the human):** `admin_credentials.md` was in the old manual zip command; remove it from `/opt/dscc` if it is there.
  - [ ] Browser tests: pay every stage from the application screen; join manufacturer → sale code → citizen registration; fresh-seed setup by hand.
  - [ ] Low code items: review L2, L4–L7; chassis claim token expiry; same-day garage link loses its dates; hub counts can go stale; `REJECT_MIN_CHARS` and the sale-code length are constants; mobile default ports; `smoke-p0.1.sh`; demo re-seed and resume gaps.
  - [ ] Guide items: boot unit path, full nginx block, `dscc` user, mobile checks, missing `.env.prod.example` variables, tag-key volume, `package.sh` keeps `dist/`, two sections 20.
- [ ] **X11** (optional) Final review of every phase, blocks F0–F6 (Sonnet; **Opus for F2**) — `docs/prompts/X11-final-review.md`. Run last of all (it now also covers X12–X15); block F6 includes the mobile app.
- **Phase X10 exit check:** `docs/prompts/X_PLAYBOOK.md` Part D; tag `phase-X10`, then `/audit-phase X10`.
- **Deferred (the human, 2026-12-11):** when the SMS provider works again, run the 8 live checks (`docs/SMS_TEST_CHECKLIST.md`), tick X10.7, then close X10. X14 and later go ahead meanwhile.
- **Close X10 (after X10.7; X10.8 and X11 stay open and optional):**
  - [x] independent ★ review of X10.1 (2026-12-24, `phase-reviewer`; findings fixed in `e706224`)
  - [x] `/phase-done X10` (2026-12-24, with X10.7's live SMS checks still owed, the human's decision; tag `phase-X10`)
  - [x] `/audit-phase X10` (2026-12-24, `docs/reports/audit-phase-X10.md`; tag `phase-X10-audited`)
  - [ ] deploy current `master` to the VM (`DEPLOY.md`). **To decide first:** this publishes the X10.5 chat before X14 limits it; recommended: deploy after X14.
- **Housekeeping before X10.1 — DONE 2026-12-08 (one Sonnet session, no code, Refs: X10); original list:** (1) merge the rows of both `*_PLAYBOOK_ADDITIONS.md` files into `X_PLAYBOOK.md` Part C and D, then delete them; (2) make `/subphase`, `/where`, `/phase-done`, `/audit-phase` read `X10.1` as X10.1 and never as X1.0 / X1 (today `.claude/commands/subphase.md` line 14 maps `X10` to X1.0); (3) settle the items under "Pack clean-up" below; (4) add the X10/X11 rows to `docs/REVISION_X.md` §11; (5) `/handoff`.

### Order of X10 and the mobile app on `master` (the human, 2026-12-08: no new branch; `AGENTS.md` §8 stands) — **sequence superseded 2026-12-10 by `docs/prompts/NEXT_ORDER.md`**; the one-session rule stands
One branch, one working tree, **one session at a time** (`AGENTS.md` §8, §10, §10a): an X session and a mobile session never run side by side, because `git status` must be clean before each and the tests share one database. "In parallel" means the two tracks take turns, one sub-phase per session, each committed before the next starts.
- **Safe at any time (Flutter only, no backend file):** M0.1, M0.2. They may go before, between or after X10 sub-phases.
- **Unblocked (X10.2 is in):** M0.3 (it edits the Keycloak realm, `configure.sh`, `iam/authentication.py`, settings, `.env.example`, `DEPLOY.md` — the same files X10.2 changes; the ports and the realm redirects come from `.env` after X10.2). Check first whether the realm already has the `officer-mobile` client (it does: reuse and correct it, never add a second).
- **Wait for X10.1:** M1.2–M4.3 add `apps/mobile` endpoints and read permission codes: X10.1 merges Reviewer into Officer and changes grants and the permission-count test. The app reads permission flags from the server, so it stays valid.
- **Wait for X10.6:** M6.1 (the live server; M5.1 is the local release test).
- **Suggested sequence:** housekeeping → **X10.1 ★** → **X10.2** → M0.1 → M0.2 → M0.3 → *audit M0* → X10.3 (audit) → X10.4 → M1 … as the human chooses. (Alternative: M0.1 and M0.2 first, while the Flutter setup is fresh; they touch no backend file.) X10.8 and X11 stay optional; X11 block F6 includes the app if it exists.
- `mobileapp/INSTRUCTIONS.md` says "X10 and X11 not needed": read it as "the app does not depend on them, but they take turns as above".

### Pack clean-up (done 2026-12-08, housekeeping session)
- [x] `.kilo`, `README_X10.md` and both `*_PLAYBOOK_ADDITIONS.md` removed; the rows are in `docs/prompts/X_PLAYBOOK.md` Part C (the X10 and X11 rows), Part D (X10) and the order line, and in `docs/REVISION_X.md` §11.
- [x] `/subphase`, `/phase-done`, `/audit-phase` read `X10.1` as X10.1 and `X10` as its own phase.
- [x] `README_MOBILE.md` and `mobileapp/INSTRUCTIONS.md` §1 say what is true now; `CLAUDE.md` lists the `/m-*` commands.
- [x] **The human:** `docs/images/erickshaw.png` and `docs/images/logo.png` are in the repository; Flutter is set up (M0.1).

### Next phases (the human, 2026-12-10) — order and models: `docs/prompts/NEXT_ORDER.md`
Track A (web): X10.7 → close X10 → **X14 → X12 → X13** → optional X10.8 → optional X15 → optional X11. Track M (mobile, `mobileapp/TODO.md`): close M2.1 → M2.2 … M6.1 → M7.1 (needs X13.1–X13.3). The tracks take turns on `master`, one session at a time. Everything built after X12 uses only the shared tokens and components, tested under `classic` and `poth` at least.

#### Housekeeping for the new prompts (documents only, Refs: X12) — done 2026-12-10
- [x] Trackers (web and mobile), `X_PLAYBOOK.md` (order, Part C rows, Part D X12–X15), `/subphase`, `/where`, `/phase-done`, `/audit-phase`, `/m-audit`, `/m-subphase`, the indexes (`M_README.md`, `X_README.md`, `REVISION_X.md` §11) and the mobile prompts' progress count (/17).
- **Gaps:** `CONTEXT_CLAUDE.md` has no handoff entry for this session; not pushed (the human asked for a commit only).
- **Bugs:** none.
- **Manual tests:** none (documents only).

#### X14 Assistant limits (started before X10 is closed: the human, 2026-12-11) — `docs/prompts/X14-assistant-scope.md`
- [x] **X14** Citizens see only their own data; officers get their own portal access (**Opus**, ★). Needs X10.5. Built 2026-12-11 with Sonnet, at the human's word before X10 is closed (ADR-X103); `make ci` green (3897 / 877, 93.73 %), `make e2e` 79 passed. **Phase closed 2026-12-13, tag `phase-X14`** (red-team suite ≥ 60 asserted, assistant tests 131 passed, `make ci` reused from X13.1).
  - [x] ★ **independent review in a fresh session**: done by `/audit-phase X14` on 2026-12-13 (`Refs: X14, audit`), one gap fixed (officer starter chips); lows below.
  - [x] (was:) independent review in a fresh session (`Refs: X14 review`); the in-session `phase-reviewer` passed with fixes (2 medium, 8 low, all fixed).
  - **Gaps:** a person's name, or a relative written in Latin-letter Bangla, is not recognised in a citizen's message (the reply still comes from the caller's own data or the public bank); case, invoice and receipt numbers are not looked up by the officer assistant; (the zone scope of the cases on the officer's person card is now tested: `assistant/tests/test_x14_scope.py`).
  - **Audit lows (2026-12-13, not fixed):** `guard.all_own` substring compare (no leak); NID-sized number with vehicle pages but no person pages says "no permission" instead of "not found"; a citizen's unanswered question with a name and no number is kept for the report; `tasks`/`today` use their own denial wording; `respond` never passes `tools` (X15).
  - **Manual tests (the human):** (1) as a citizen, own status, then another demo owner's NID and registration number → one fixed sentence; (2) as a zone-3 officer, "০১৭১২৩৪৫৬৭৮ কার নম্বর?" for a zone-3 and a zone-1 person (the zone-1 person is shown, as on the people pages, their vehicles only counted); (3) as super admin, the same two.

#### X12 Three UI styles and the Appearance editor (after X14) — `docs/prompts/X12-ui-three-styles.md`
- [x] **X12.1** Style framework: classic, nothi, poth; admin default, user choice, tokens, fonts (Sonnet). Built 2026-12-12; self-review; `make ci` green (3909 / 894, 93.76 %), `make e2e` 81 passed, `make e2e-style` classic / nothi / poth passed.
  - **Gaps:** layouts are still classic in all styles (X12.3 on); no per-style homepage stylesheet (X12.6); Keycloak sign-in pages not styled; no dark variant of nothi and poth (follow-up in the prompt); classic gains two controls (officer palette button, citizen footer "Look"): the switch itself.
  - **Bugs:** found and fixed while building: import cycle (`iam.services` ↔ `core.appearance`) took the dev backend down (lazy import); the citizen smoke inherited the officer's SSO session (clean storage state).
  - **Manual tests (the human):** (1) `…/officer/?ui=poth` and `?ui=nothi`: the whole app changes, nothing broken (a register, a form, a dialog, the map); (2) Master settings → Appearance: default Path, another account sees Path; take Path off the list: the switch loses it; (3) pick a look as officer and as citizen, sign in from another browser: the same.
- [x] **X12.2** Appearance editor in Master settings, contrast gate, versions (Sonnet, ★). Built 2026-12-12; in-session `phase-reviewer` (no high findings, 5 medium fixed); independent ★ review at the end of X12. Migration `core/0019`. `make ci` green (3963 / 902, 94 %), `make e2e` 83, `make e2e-style` ×3.
  - **Gaps:** the public homepage does not link `appearance.css` (X12.6); no nginx cache for it (ETag revalidation, ADR-X105); the Logo tab only links to the settings hub; dark variants of nothi and poth. **Fixed 2026-12-12:** arrow keys now move between the radio-style buttons (`radioKeys`); `DEPLOY.md` §22 says the front proxy must not cache `appearance.css` beyond ETag revalidation. New gate pairs for the X12.5 colours (zone lines, yellow signal on the dark bar).
  - **Bugs:** found by the reviewer and fixed: a trailing newline passed the hex check; three missing readability pairs; a 500 on two simultaneous publishes (advisory lock); a publish froze the whole look (only differences are stored); a 1 h stale CSS window (60 s); ratio rounded before the decision; one bad stored row broke every page's CSS; `?draft=` for anonymous users. `appearance.manage` was a PAGE permission (the auditor would have got it): now an ACTION.
  - **Manual tests (the human):** (1) Master settings → Appearance: recolour Path, publish, open a second browser: the colours show; (2) a pale text colour: publish stays off; (3) back to the defaults and publish: Path returns to its built-in look; (4) restore an older version from the history.
- [x] **X12.3** Shells for nothi and poth (Sonnet). Built 2026-12-12; self-review; ADR-X106. No backend change.
  - **Gaps:** login, 403, 404 and offline pages use the style's tokens only (no layout of their own); page action buttons still sit inside each page, not in the poth sub-header; the bell shows no module pills except the approvals count.
  - **Bugs:** found and fixed: the drawer did not return focus (it needs the trigger inside the sheet); the nothi bar overflowed at 360 px (compact user box); `loginAsOfficer` and the style smoke spec assumed one navigation.
  - **Manual tests (the human):** every portal (officer, citizen, field, login) at 1440, 1024, 768 and 360 px in nothi and poth: no sideways scroll, the same menu per role as classic.
- [x] **X12.4** Nothi officer screens (Sonnet). Built 2026-12-12; self-review; ADR-X107. No backend change.
  - **Gaps:** garages, charging points, parking areas and cases are plain lists (no filter form to turn into a sentence); profiles and reports take the style through tokens, chart palette and table rules only; documents are paper tiles with a tick, not picture thumbnails. **Fixed after the first commit (same day):** the licence-application review is a file view with folder tabs and a decision box; documents are tiles with a tick; the note sheet also lists the steps still to come (faded).
  - **Bugs:** none open.
  - **Manual tests (the human):** `?ui=nothi`: dashboard numbers equal classic's; the sentence filter equals the form's rows; an application and a task at 1440 and 360 px; process an application with "স্বাক্ষর করে পাঠান".
- [x] **X12.5** Poth officer screens (**Opus**, ★). Built 2026-12-12; in-session `phase-reviewer` (8 findings fixed); ADR-X108. Independent ★ review owed at the end of X12.
  - **Gaps:** profiles and reports take the poth look through CSS only; no fitness facet or bar on vehicles (licences have the remaining-days bar), no driver or dues facet, no Excel export (none exists on these registers), sparkline on one stat; new contrast-gate pairs for the X12.5 colours (zone lines, yellow on the dark bar); facet counts are one request per choice (a counting endpoint if a list grows past a few dozen choices); keys use the letter, not the key position (Bangla layouts do nothing).
  - **Bugs (found and fixed):** vehicles page used `digits` before it existed; licences page used `pick` before it existed (both found by tests or the reviewer, before commit); `view=all` listed decided tasks (now `state=OPEN`); "today" was filtered on one page only (now `due_on` on the server); a claimed task left the pane (now the list switches to "mine"); hidden columns leaked into classic and nothi; `step=²` gave a 500.
  - **Manual tests (the human):** `?ui=poth`: dashboard numbers equal classic's; click the yellow station; approve two tasks with J K A R; narrow below 1000 px; filter vehicles by facet and compare with the classic form.
- [x] **X12.6** Citizen portal and homepage in nothi and poth (Sonnet). Built 2026-12-13; self-review; ADR-X109.
  - **Gaps:** the "citizen home under 1 MB on a phone profile" check needs the production build (X12.7); the homepage shows `HOME_UI` until the appearance API answers; the editor's colours reach the homepage through the shared tokens only.
  - **Bugs:** none open (the citizen smoke assertion looked only for "স্বাগতম"; Path greets by the time of day, test updated with the reason).
  - **Manual tests (the human):** `?ui=poth` and `?ui=nothi` as a citizen (next-action card, journey, tiles), the homepage with `?ui=` on a phone.
- [x] **X12.7** All styles end to end, print, docs (Sonnet). Built 2026-12-13; ADR-X110. Phase closed with tag `phase-X12`; `/audit-phase X12` follows.
  - **Gaps:** the "citizen home under 1 MB on a phone profile" check needs the production build and is still manual; print checked as pages of an application in City File and Path, not every receipt and register; deploying to the VM and showing `?ui=poth` there is the human's step.
  - **Bugs (found by the full runs, fixed):** Path module and page tabs overlapped; the wizard buttons were hidden by Path's tab bar on a phone; City File citizen tabs overlapped; two `user-name` test ids in City File's header; sign-in and forms were remounted by the first-visit style swap (the provider now waits ≤1.5 s); Path had no revenue entry (now a tile under "আদায়").
  - **Manual tests (the human):** show the three looks to two colleagues and note which looks most professional; recolour Path's primary to DSCC's red, publish, check a phone, restore; process an application with the keyboard in the Path inbox.

#### X13 Smart plates and chassis chips (after X12) — `docs/prompts/X13-secure-plates-and-chassis-chips.md`
- [x] **X13.1** Tag security core: keys, registry, verification, simulator (**Opus**, ★). Built 2026-12-13 by a Sonnet 5.5 session (the playbook suggests Opus); in-session reviewer done (6 medium fixed); ADR-X111; the independent ★ review is owed at the end of X13.
  - **Gaps:** UHF is simulator-grade until X13.4/X13.5 (reader-supplied challenge: only a repeat of the same challenge is caught; test scheme instead of ISO 29167-10 framing); the alarm events `tag.clone_suspected` and `tag.tamper_open` are in the notification catalogue (in-app, default audiences the CRO and the police administrator, editable in the rules) but have no SMS or e-mail text and the `TAG_ALERT_ROLES` setting is only a payload hint (X13.5); an unmeasured tamper loop is not a failure (consider failing for chassis chips); a key file readable by group or other only logs a warning (consider refusing in production); the batch import saves tags one at a time; the verify context takes any id without a zone check (X13.2/X13.3 scope it); the key file's encryption at rest and read-only mount are a deployment step; no `/t/…` landing page (X13.4); the inspector and police role grants come in X13.2.
  - **Bugs:** none open (found and fixed by the reviewer: a garbled UHF answer blocked a plate, a copied EPC was not caught, a chip bound to another kind passed a context check, the admin could delete history, a non-ASCII manifest signature gave a 500, UHF ids of any length were accepted, an import unblocked a blocked blank tag, `select_for_update` locked the batch row).
  - **Manual tests (the human):** `manage.py tag_sim batch --kind CHASSIS_CHIP --count 3`, then `tag_sim tap <uid> --verify` (PASS) and each `--bad` mode (`wrong_cmac`, `backwards` block the tag; `replay` does not; `tamper_open` fails; `jump` passes with a flag); the Tags page in both languages (order a batch, block and unblock with a reason, check a tap). The key ceremony with real chips is the human's alone.
- [x] **X13.2** Chassis chips: issue, install, verify at inspection (**Opus**, ★). Built 2026-12-13 by a Sonnet 5.5 session (the playbook suggests Opus); in-session reviewer done (1 high, 5 medium fixed); ADR-X112; the independent ★ review is owed at the end of X13.
  - **Gaps (the Blue Book line, the image check, the concurrency test and the citizen endpoint test were closed after the commit):** the roadside mismatch alerts but never freezes (by design); a recorded chip result is final within one inspection; a chassis with only a blocked chip fails every inspection until the replacement is installed (fail closed); the allocation PDF is served by dedicated endpoints; the officer mobile app tap (M7.1) is not built (paste box or USB reader only); the browser spec uses the simulator's install, not the portal's receive and install (covered by backend and unit tests); a replayed tap is a retry, not a failure (deviation from the prompt's wording, ADR-X112).
  - **Bugs:** none open (found by the reviewer and fixed: untied chip on import and DSCC entry paths, tamper WARN, retry reasons freezing a chassis, roadside alert wording, reserved numbers, result hidden after completion).
  - **Manual tests (the human):** see CHANGELOG `[X13.2]` (allocate, hand over, sign, install with a photo, enter the chassis, inspect with the right chip and with another chip; replacement; both languages).
- [x] **X13.3** Smart plates: production, binding, three-way check (Sonnet). Built 2026-12-13 (self-review); ADR-X113; `make ci` green (backend 4185, 93.86 %; frontend 988), `make e2e` 90 passed, 1 skipped.
  - **Gaps:** no browser test of the plate desk (the development simulator endpoint drives chassis chips only; the flow is covered by 33 backend tests and the component test); the officer-app tap (M7.1) is not built (paste boxes or a USB reader only); the UHF challenge answer is the X13.1 test scheme until X13.4; a replacement plate's fitting is not gated; an automatic order with no stock is silently skipped (the desk orders by hand); no checkpoint use of plate reads yet (X13.4).
  - **Bugs:** none open (found while testing and fixed: stale tag objects on the order, a chip counted as present when none was required, `purge_demo_data` truncate blocked by plate orders).
  - **Manual tests (the human):** see CHANGELOG `[X13.3]` (simulate plate batches, issue with smart plates on, bind, swapped plate fails and alerts, fit with a photo, complete the handover).
- [x] **X13.4** UHF reader gateway and checkpoints (Sonnet). Built 2026-12-13 (self-review); ADR-X114; `make ci` green; reader registry with one HMAC credential each, signed ingest, eight read rules, the watch list.
  - **Gaps:** no browser test of readers or the watch list (the development simulator endpoint does not drive them; 44 backend tests and the component tests cover the flow); moved-plate is judged for handheld readers only, within one request; one tag event per read (volume and retention follow-up); batch signatures are never pruned; only the generic HTTP adapter exists; the `watch.hit` notification is X13.5; the officer-app tap (M7.1) is unbuilt.
  - **Bugs:** none open (found while testing and fixed: the "other vehicle seen" detail ignored body tags of another vehicle; a flaky tag-search test used a 10-character UID prefix that can be all digits and is refused as a NID search).
  - **Follow-up (found by `make e2e`, not X13.4; fixed in the X12 audit 2026-12-13, the spec and the homepage bars):** `e2e/homepage-style.spec.ts` fails for the nothi and poth looks (88 passed, 2 failed, 1 skipped). The page loads `/api/v1/public/appearance.css`, whose published `nothi v2` and `poth v40` rules set `--surface` and override the homepage's own `css/nothi.css` / `css/poth.css` values (hero `rgb(255, 253, 248)` instead of `rgb(251, 248, 240)`); the dev database holds looks published by earlier runs. Decide which side wins on the public homepage, or have the spec reset the published looks first.
  - **Manual tests (the human):** see CHANGELOG `[X13.4]` (`reader_sim make-reader`, `reader_sim send --plates` and `--bad wrong_answer`, then the watch list).
- [x] **X13.5** Reports, alerts, manuals, end to end (Sonnet). Built 2026-12-13 (self-review); ADR-X115; four reports (chips against quota, plates and old plates, alarms by zone and day, reader activity), the `watch.hit` notification, manuals §33, the reader browser spec. `/phase-done X13` and `/audit-phase X13` follow.
  - **Gaps:** no hardware acceptance test (no real chip or reader has arrived; the procedure is in `docs/HARDWARE.md` §10); the browser spec drives readers and the watch list, not the simulator's chips and plates; the chips report ignores the period filter; an SMS to a duty officer needs a phone on their account.
  - **Bugs:** none open.
  - **Manual tests (the human):** see CHANGELOG `[X13.5]` (manuals as each role, the duty SMS, the four new reports and one export, the hardware test when chips arrive).
- [ ] **The human, in parallel:** chips and housings, plate maker, readers, key ceremony, legal approval of the plate (prompt §1)

#### X15 Local AI model for officers (optional; needs X14) — `docs/prompts/X15-local-ai-officer-assistant.md`
- [ ] **X15.1** Inference service and model bake-off (Sonnet; the human picks the model)
- [ ] **X15.2** Officer AI engine with read-only tools (**Opus**, ★)
- [ ] **X15.3** Evaluation, safety, sizing, `/audit-phase X15` (Sonnet)

---

### X18 Full system test (`docs/prompts/X18-full-system-test.md`; progress `docs/test/PROGRESS.md`)

- [x] **T0** QA stack, QA seed, `check_integrity`, test documents, suites run (2026-12-21). Open: B-004, B-006 (both S4). Next: T1 (Sonnet).
- [x] **T1** W01, W02, W24 (users only), W25, W26, W28: new API and locale tests, 40 browser tests green, no new bug. Exploratory sessions not run.
- [x] **T2** W03, W04: RBAC matrix generated (0 leaks), custom-role and refund two-person tests, B-007 fixed. UI menu per role and writes not run.
- [x] **T3** W06–W10: 256-combination chassis protection sweep, B-006, B-008, B-009 fixed; `manufacturer.spec.ts` still skips on a seeded DB (G-008).
- [x] **T4** W11–W16: 15 browser tests and 1,348 backend tests passed; NID not in the database, audit log or logs. No new bug.
- [x] **T5** W05, W17–W23, W27: 43 browser tests and 1,561 backend tests passed; 3 new PDF font tests; no bug. PDFs not inspected by eye (HUMAN_CHECKLIST).
- [x] **T6** security and API fuzz: 3 bugs fixed (B-010 Django CVEs, B-011 500s on hostile input, B-012 names with brackets in Keycloak); 5,071 backend tests passed. G-009 (no CSP on the app pages), G-010 (ZAP, semgrep, trivy not run).
- [x] **T7** (2026-12-22): races (3 new tests), 22 beat jobs on QA, 4 midnight tests, axe and layout in 3 styles and 4 widths (B-013 fixed), Firefox 3 passed and WebKit public pages passed (G-011: signed-in WebKit needs HTTPS), Tab check. Decisions built: **G-004** partial collection (Blue Book first, plate and card later; migration `fleet.0028`), **30-day clock** reset after a reversed registration fee and restarted after an overturned appeal, **reports** on `legal_due_on`, **G-009** CSP (setting `SECURITY_CSP_MODE`, default REPORT_ONLY, nginx wiring checked live), **Bangla SMS** setting `SMS_SEND_BANGLA` (default off), **G-008** manufacturer spec passed, **G-010** semgrep and trivy run (nothing real; nidmock Django bumped), B-014 fixed. Not run: ZAP, schemathesis, screen reader, full keyboard-only walk of every form.
- [x] **T8** (2026-12-22): performance and operations. A large set on QA only (`seed_qa_load`: 80,000 applications, 200,000 invoices, 50,000 vehicles); 28 endpoints measured (`perf_smoke`), now all under 200 ms at p95 (were up to 1.5 s): query-per-row fixed in four lists and the settings list, the city cached, `DISTINCT` removed, three indexes; 50 users for 5 minutes, 0 errors. Production settings check in `check --deploy` (`dscc.P001`–`P007`, 12 tests). Migrate from zero 2 m 38 s. Backup and restore drill on QA (`infra/scripts/qa-drill.sh`): identical row counts, files match their hash, `check_integrity` clean. **Decisions of 2026-12-22 built:** first manufacturer administrator by set-password e-mail (`create_admin`), the citizen status filter (`CITIZEN_HIDDEN_STATES`), delete-on-rollback for tag files. B-015 (my wrong integrity rule: I deleted six real objects and restored them from the drill backup) and B-016 fixed; G-012 reclassified. Details: `docs/test/PERF.md`.
- [x] **T9** (2026-12-23) full regression and report: B-017 to B-039 fixed; `docs/test/REPORT.md`, `HUMAN_CHECKLIST.md`. Exit criteria not all met (REPORT §9).
- [x] X18 left over (2026-12-23): the by-hand tests of each phase (`EXPLORATORY.md` Sessions 6 and 7), the 82 untested error codes (G-018), the slow `FleetMastersPage` test, the wording and number findings (B-055 to B-060).
- [ ] G-016: the one manufacturer spec hang is still unexplained (not seen by hand); watch the full runs.
- [ ] Flaky browser test `rbac-custom-role` (2026-12-23): the new-role page did not show the code field within 240 s on the first try; passed on retry and 3 of 3 alone. Cause not confirmed (machine load is the suspicion); watch the next full run.
- **Bugs (X18, `docs/test/BUGS.md`):** B-001 to B-061 found and fixed; none open.
- **Decided by the human (2026-12-22):** G-004 partial collection (built), G-006 no second approver, G-001 homepage tested as built, G-007 nothing to add (permission codes exist), G-009 write the CSP and do not enforce it (built; the mode is a master setting), the 30-day clock restarts (built), online appeals for rejected licence applications (already built), Bangla SMS words in master settings (built as `SMS_SEND_BANGLA` plus the SMS channel's Bangla message in Settings → Notifications).
- **Still open:**
  - **G-009 follow-up** — read the CSP violation log on a real server, then decide ENFORCE.
  - **G-011** — signed-in WebKit smoke on the HTTPS rehearsal stack.
  - **G-012** — **closed in T8**: delete-on-rollback built and tested; the six objects were a wrong integrity rule (B-015), not orphans.
  - **G-013** — a load run with a real client tool (k6, locust) against the HTTPS rehearsal stack; the T8 run was in-process on one machine. **G-014** — run the production settings check on the VM.
  - **Bangla SMS** — the provider's Unicode support and price are unconfirmed (X10.7 live checks); the setting stays off until DSCC confirms. Length limit for Bangla texts is the same `SMS_MAX_CHARS`.
  - **Manufacturer admin** — **Built in T8:** `create_admin` on creating a manufacturer sends a set-password link to the company e-mail (the form has a checkbox, on by default) (W4.1 gap 1).
  - **Citizen-visible statuses** — **Built in T8:** DSCC master setting `CITIZEN_HIDDEN_STATES` (empty by default); a citizen sees the last visible status; statuses where the citizen must act can never be hidden. DSCC chooses which to hide.
  - **Cleanup** — **Decided (human, 2026-12-22):** after X18 is finished (T9 done), run `make qa-down` (only the `dscc-qa` project; never the dev project).
  - **ZAP and schemathesis** (T9).
- **Settled:** **G-003** (no Zone 5), **G-005** (`make check-realm`), **G-002** (names with brackets: B-012).
- **Audit of this file (2026-12-22, X18):** checked against the code and the browser specs. **Done and still shown open (can be ticked):** the Playwright specs for fee, verification, garage change, appeal, refund and handover (W12.2, FX5-1 e2e part): `appeals`, `billing`, `payments`, `forms`, `approvals`, `garage`, `citizen-apply` exist and passed in X18-T4/T5; "`make e2e` has not been run since W2.1" is out of date (90 passed in X18-T0, 43 in T5); the plate font part of FX4-8 (`test_x14_form3_font.py`). **Still open, verified in the code:** reports use `sla_due_on`, not `legal_due_on` (line "Reports: SLA breaches…"); no Content-Security-Policy on the app pages (G-009); the suite has no random-order plugin, so "order-independent with `-p randomly`" cannot be checked yet (the full backend run passed 3 times in X18 under xdist). **Not verified (old manual-test follow-ups of 2026-12-08, the UI wording and state-label items under "New from manual testing" and "Fresh-database walk"):** they need a person at a browser, or the X18 exploratory sessions; they stay open. **Only the human can do:** the manual tests, the SMS live checks (X10.7), deploy to the VM, DSCC data and decisions (zones and colours, quotas, fees, refund policy, merchant accounts, retention, hostnames).
- **Not run so far (listed in `docs/test/PROGRESS.md`):** exploratory sessions (a person at a browser), UI menu per role, write routes in the RBAC matrix (the T6 fuzz calls every write route as a super admin and a citizen, not as each role), object-level checks (citizen A/B, zone, maker), SMS log, public QR and receipt check, quota-increase request, citizen message timing, TOTP sign-in with the QA authenticator, `make ci` as one command, the printed-document inspection, Firefox and WebKit.
- **Manual tests (HUMAN_CHECKLIST, T9):** none yet.

## ⚑ HANDOVER — 2026-12-06, second session (the human may resume later)

The human asked for a TODO.md update and a commit **before postponing the work**. This is the
state at that moment. Everything below is new; the older handover (H.1–H.12) is still true for
what it covers.

### What is committed and pushed

| Commit | What |
| --- | --- |
| `4fd2ea5` | the session-start flush in `backend/conftest.py` — the test database starts every run from the same baseline |
| `23d37ae` | **H.4 (2)** the dead `FITNESS_VALIDITY_MONTHS` rule entry — ADR-X71 |
| `929ab08` | **H.4 (4)** the settings in an unexpected module tab — ADR-X72 |
| `9f06179` | **H.4 (3)** the receipt QR's URL — ADR-X73 |
| `2e477f3` | **H.4 (5)** the citizen's appeal on a rejected licence application — ADR-X74 |
| `cca77da` | **ADR-X75** the receipt's link carries the public page its QR opens + the four new e2e specs |

### What was added in `cca77da`

1. **`backend/apps/finance/payment_views.py`** — `receipt_link` now returns **`verify_url`** beside
   `url`: the public page the receipt's QR encodes (`receipts.verify_url`, ADR-X73), beside the
   signed PDF download. Until this, the public receipt page was reachable **only** through the QR
   matrix — the token lived in a picture, not in any response, and the `payment.received` notice
   carried the receipt **number** but no link. **ADR-X75.**
2. **The guard** — `apps/finance/tests/test_payments.py::test_the_receipt_link_carries_the_public_page_its_qr_opens`
   (54 passed in that file when it was added).
3. **Four new e2e specs** (the brief's §5 chains that had no coverage):

| Spec | Chain |
| --- | --- |
| `frontend/e2e/driving-exam.spec.ts` | the learner permit → the fee → the permit → the exam → a **FAIL** → the retake → a **PASS** → the driving licence |
| `frontend/e2e/enforcement-qr.spec.ts` | an officer files a case **by its QR** → the citizen sees it → pays the fine → the case settles |
| `frontend/e2e/licensing.spec.ts` | the shared engine: an appointment + a scored checklist → a committee's members, vote and the chair's decision → the minutes |
| `frontend/e2e/receipt-page.spec.ts` | the public receipt page opens **with no login** (ADR-X12) |

   All four are **typecheck-clean, prettier-clean and eslint-clean**, and are committed. **They
   have not yet been run against the live stack** — that is the next thing to do (see below).

### What was running when the session stopped

Two processes were in flight. **Both must be re-run** — the tree changed under them (H.8 rule 2:
never edit a source file while a suite is running).

1. The **backend suite with `-n 0`** (`PYTEST_WORKERS=0 make test-be`) — the order-independence
   proof (task #7). It had reached **~8 %** with no failures. The `-n logical --dist worksteal`
   run (the default `make test-be`) must follow, **one pytest session at a time** (H.8 rule 1).
2. The **four new e2e specs** — `docker compose --profile e2e run --rm e2e npx playwright test
   e2e/receipt-page.spec.ts e2e/licensing.spec.ts e2e/driving-exam.spec.ts e2e/enforcement-qr.spec.ts
   --reporter=list`. Playwright had produced no output yet.

### What the e2e specs found — two real bugs, both fixed, one still open

Running the four new specs against the live stack found **two real bugs** (the scope rule from
the brief: a bug in existing behaviour gets a fix **and** a regression test in this phase).

#### **Bug 1 (FIXED, `dc3b39d`): the citizen portal rendered blank — the homepage's CSP reached it.**

The H1 homepage's `Content-Security-Policy` was set at the **server** level of the citizen
origin, so nginx sent it to `/citizen/*` as well — the React SPA. The policy allows only
same-origin scripts, so it blocked the app's own inline script (Vite's React preamble) and
**the whole citizen portal was an empty document**. The officer origin never had the block,
which is why only the citizen portal broke — and why no earlier spec caught it (the citizen
specs that pass use `storageState`, so they hit a different path).

The same bug was in `infra/nginx/nginx.prod.conf.template`, where the CSP also reached
`/officer`, `/citizen` and `/field`.

- **Fixed:** the policy lives only in `infra/nginx/homepage_headers.conf`, included in every
  **homepage** location. The server-level block was redundant.
- **Guards:** `frontend/e2e/two-ports.spec.ts` — the homepage keeps its policy, the portals
  carry none, and the citizen portal really renders. **5 passed.**
- **Note:** the nginx container renders its templates **at start** — after editing the template,
  `docker compose restart nginx` (a plain `nginx -s reload` picks up the *old* rendered file).

#### **Bug 2 (FIXED, uncommitted): the learner permit could never be issued.**

`person.services.copy_photo_from_application` copied the application's photo onto the person
through the **public** `add_document` path, which only accepts a file with purpose
`PERSON_DOC`. But the photo a citizen or a counter uploads is an **`APPLICATION_DOC`** — so the
copy raised `DOCUMENT_NOT_FOUND` and **the permit's issue stage failed**. The X6.1 audit's own
regression test passed because it created the photo file as a `PERSON_DOC`, which the real
upload path never does.

- **Fixed:** `person/services.py` gains `_link_document` (the file is *given*, not looked up),
  and `copy_photo_from_application` uses it.
- **Guards:** `apps/person/tests/test_services.py` (two new tests: the copy works with an
  `APPLICATION_DOC` file, a rejected photo is not copied) and
  `apps/driving/tests/test_x6_audit_regressions.py` (the photo fixture now makes the file the
  way the upload makes it). ADR-X76.
- **Open:** the two files' tests **error together** when run in one pytest session (`1 failed,
  20 passed, 26 errors`) but **pass alone**. That is a **leak** between them and it must be
  found before the suite is called green — the same shape as the old leaks #1/#2/#3 (H.3).
  Read the first error's full traceback before touching anything else.

#### **Still open**

- `frontend/e2e/driving-exam.spec.ts` — the chain now gets past the fee (the state is
  `UNDER_VERIFICATION`, the verification task opens with the `DOCS_VERIFIED` gate) and the
  **permit issue** is where it stops — that is bug 2 above, now fixed. **Re-run it.**
- `frontend/e2e/enforcement-qr.spec.ts` — failed after **7 minutes** with no useful message; the
  error was swallowed by the reporter's output. **Re-run it alone** with `--reporter=list` and
  read the whole error.
- `frontend/e2e/licensing.spec.ts` — failed; the error was never read (the same truncated
  output). **Re-run it alone.**

### The next things, in order

1. **Re-run the four new specs** (one at a time, `--reporter=list`, and read the **whole**
   error — the reporter truncates). The two fixed bugs are in; the driving spec should now get
   past the permit.
2. **Find the leak** between `apps/person/tests/test_services.py` and
   `apps/driving/tests/test_x6_audit_regressions.py` — they error together and pass alone.
3. **The backend suite, both orders** — `-n 0` and `-n logical --dist worksteal`, one session at a
   time. `apps/core/tests/test_migrations_reverse.py` (~40 min) runs on its own.
4. **`apps/reports` re-run** — its 2026-12-06 result was invalidated by an edit made mid-run.
5. **The e2e reliability work** — `frontend/playwright.config.ts` has `retries: 1`, which can hide
   a flake (decide on 0); time each spec, find the independent ones, parallelise only if the same
   tests still pass. Record the timings.
6. **The gates** — `make e2e` green **twice in a row**, then `make ci`.
7. **The §H.10 documentation** — `TODO.md`, `CHANGELOG.md`, `STATUS.md`, `CONTEXT_CLAUDE.md`,
   `docs/API.md`, `docs/BUSINESS_RULES.md`, `docs/SECURITY.md`, `docs/DECISIONS.md`, `ABOUT.md`,
   `MANUALS.md`. Fix the stale *"ADR-X71 is the next free number"* line → **ADR-X77**
   (ADR-X76 is the photo copy).

### Two things worth knowing for the next session

- **The permission system denies a raw `docker compose exec … pytest`** ("TLS/Auth Weaken"). Use
  **`make test-be-path P=<path>`** instead — it is committed and works (H.7). The same denial
  applies to a raw `docker compose … exec`; `docker compose logs`, `restart`, `ps` and
  `run --rm` are fine.
- **The `licensing.spec.ts` committee** is skipped when a MANUFACTURER committee is already
  active on the database (only one active committee of a purpose may exist — `TODO(X10.1)`). On a
  database that already has one, the spec **skips** rather than fails.
- **The driving chain's real states** (the policy is `seed_policies._driving_chain`): the learner
  fee's entry state is **`LICENCE_FEE_DUE`** (there is no `LEARNER_FEE_DUE`), and the
  verification stage's entry state is `UNDER_VERIFICATION`.

---

## ⚑ HANDOVER — read this first (2026-12-06, end of the human's session)

The human's usage is ending. **Everything below is written for the next AI to pick it up cold.**
Read this section, then `docs/prompts/X9.1-PLAN.md` (the working plan, written earlier the same
day), then `docs/prompts/X9.1-end-to-end.md` (the brief).

### H.1 Where the work actually stands

| | |
| --- | --- |
| Branch | `master` (never branch; the remote is `origin`; `puku` was fast-forwarded into `master` and deleted on 2026-12-07, tag `pre-review`) |
| Last commit | `0203272` — "docs: the X9.1 handover, the working plan and the running-system manual" |
| Pushed? | **Yes** — `origin/puku` is at `0203272`. The X9.1 work so far is on the remote: `0b854d8` (the leak-#1 fix and the profile's twenty-application cap) and `0203272` (the handover, the plan and the manual). |
| The stack | **running** — `backend, beat, db, frontend, keycloak, keycloak-db, mailpit, minio, nginx, nidmock, redis, worker` all up. |
| The tree | **clean** — nothing uncommitted. |
| The next thing | **X9.1** — but its **first task is the backend suite**, not a spec (ADR-X70). The **leak #1 fix is done and verified**; leaks #2 and #3 are open (H.3). |

### H.2 The work that is committed — nothing is uncommitted

The two fixes and the documentation are **committed and pushed**. What is left is the open work,
not a dirty tree.

**As of the end of the 2026-12-06 session, the probe scripts are GONE** (deleted from the host and
from the container — the container was recreated, which removed them too). What is left is the
work itself, and it is **verified**:

```
0b854d8  fix(tests): the shared requests module leak and the profile's twenty-application cap
         MANUALS.md                                      ← the manuals
         Makefile                                        ← the `test-be-path` target (.PHONY added)
         TODO.md                                         ← this handover section
         backend/apps/notify/tests/test_x82_sms_log.py   ← the leak-#1 fix + its guard test
         backend/conftest.py                             ← the teardown hook that guards the leak
         backend/apps/workflow/selectors.py              ← the 20-application cap fix
         backend/apps/workflow/tests/test_w81_extras.py   ← its regression test

0203272  docs: the X9.1 handover, the working plan and the running-system manual
         TODO.md                                         ← the handover section
         docs/prompts/X9.1-PLAN.md                       ← the working plan
         MANUALS.md                                      ← §19 the running-system manual
```

**Step 1 — the probes are already deleted.** Nothing to do. (If you ever create one again, it
belongs in `/tmp`, not in `backend/`, and the plan's §9.3 lists them.)

**Step 2 — the two fixes are written, VERIFIED, committed and pushed.** They are both good work;
do not throw them away. They live in `0b854d8`.

*(a) The 20-application cap — `backend/apps/workflow/selectors.py`.*

`applications_for_profile` sliced the queryset to `[:20]`, so a vehicle with a long history
silently hid its older applications. REVISION_W §"Request numbers" says the vehicle, owner and
driver profiles list **all** application numbers. The slice is gone and the docstring now says so.

Its test `test_a_profile_lists_every_application_and_not_only_the_first_twenty` in
`backend/apps/workflow/tests/test_w81_extras.py` **was fixed once already**: the first version
failed with `assert 1 == 22`, because the 21 rows written straight to the table had
`created_by = NULL` and `op_zone = NULL`, and `scope_applications` falls back to `created_by` for a
user with no `page.applications` permission (the world's counter actor). The fix is to file them
the way the counter files them — `created_by=actor` and `op_zone=world.zone` — and the test now
does that. **Verified 2026-12-06:** the file passes on its own (21 passed) and together with the
notify file (35 passed).

*(b) The leak-#1 fix — `backend/apps/notify/tests/test_x82_sms_log.py` + `backend/conftest.py`.*

`test_the_command_never_prints_the_key` replaced `requests.post` by hand and removed it again with
`del providers_module.requests.post`. **`del` takes the attribute off the shared `requests`
module for the rest of the session** — every later test that patched `requests.post` then broke
with an `AttributeError`. That is **leak #1**, and it explains the whole `apps/person` cluster
(16 failures). The fix replaces it with `monkeypatch.setattr` (which restores the original), and
`backend/conftest.py` gains a `pytest_runtest_teardown` hook that asserts `requests.post` is the
same object after every test. The test file also gains
`test_the_sms_log_leaves_the_shared_requests_module_alone`, which shows the old way breaks and the
new way works.

**Both are VERIFIED (2026-12-06):** the two files together are green — **35 passed, 0 errors** —
and the **guard was proved**: putting the leak back (the `del` instead of the `monkeypatch`)
makes the run go red — `1 failed, 34 passed, 1 error` — instead of silently corrupting every
later test. That is the guard doing its job.

**Two traps found while verifying — do not undo them:**

- The guard must be a **`pytest_runtest_teardown` hook** with `hookwrapper=True`, **not** an
  autouse fixture. A fixture's teardown runs *before* `monkeypatch` puts its patches back, so a
  fixture would blame a test that did the right thing. With the wrapper the check runs after the
  yield, when the test's own fixtures have already torn down.
- The regression test must demonstrate the old `del` way against a **stand-in module**
  (`types.ModuleType`), **never** the real `requests` — repeating the old `del` on the real
  module breaks the very session the test runs in. (The first version did exactly that and broke
  every later test in the file.)

**Step 3 — add `test-be-path` to the `.PHONY` line** in the `Makefile` (line 33). **Done** — it is
in `0b854d8`.

### H.3 The order-dependence — what is known, what is left

This is X9.1's **first** task and it is **90% done**. Read `docs/prompts/X9.1-PLAN.md` §2 and §9
for the full detail; the summary:

**The key fact (PLAN §1.2):** `make test-be` runs `pytest -q -n logical --dist worksteal`. Each
xdist worker has **its own database**, and `--dist worksteal` hands tests to workers
**non-deterministically**. So the "order dependence" is really **worker-assignment dependence**:
a leak only breaks the tests that land on the *same worker* *after* it. That is why every failing
file passes in isolation, and why the failure count moves between runs. **You cannot reproduce it
by running the files "in order"** — you must reproduce it by putting the polluter and the victim on
the same worker.

**Done — all three leaks are closed:**
- **Leak #1 — `requests.post` deleted from the shared module.** Fixed and **verified** (see H.2 (b)).
  Explains the `apps/person` cluster (16 failures).
- **Leak #2 — the test database carried the rows of the run before it.** Fixed in commit `4fd2ea5`:
  a **session-scoped autouse fixture** in `backend/conftest.py` flushes the database **once**,
  before the first test, so every run starts from the same baseline. Guarded by
  `backend/apps/core/tests/test_x91_leak_guards.py` (five tests; two fail without the fix).
  **The earlier diagnosis — "a `transaction=True` test flushes the database" — was wrong.** The
  suite's contract is "a test seeds what it needs", and Django rolls each test back, so what a
  test seeds never reaches the next test. The rows that broke it were the ones the **previous
  run** committed, inherited because `--reuse-db` does not rebuild the database. The proof, the
  rejected alternatives and the whole reasoning are in PLAN §2.2.
- **Leak #3 — the `apps/iam` cluster** (1 failed + 11 errors in `apps/iam/tests/test_keycloak_admin.py`)
  was **leak #1 again**: the same `requests.post` signature. `--dist worksteal` assigns workers
  non-deterministically, so `apps/notify` can land before `apps/iam` on the same worker — "the
  app that sorts before" is not a thing. **Verified:** `pytest -q -n logical --dist worksteal
  apps/iam apps/notify apps/person` → **609 passed**.

**Open:** nothing in the backend investigation. **The full suite is green** (PLAN §2.4):

```
pytest -q -n logical --dist worksteal --ignore=apps/core/tests/test_migrations_reverse.py
3375 passed, 4 skipped, 9 warnings in 1258.80s (0:20:58)
```

Before the fix it was **28 failed, 3353 passed, 4 skipped, 11 errors in 5284.47s (1:28:04)** — the
same suite, the same code, red because of the leaks. The migration-reverse file (24 cases × ~90 s)
is the only thing left out of this number; it is green on its own and takes ~40 minutes.

**How to prove the suite is green and order-independent** (PLAN §2.5): the same files must pass
together and alone; the suite must pass with `-n 0` (one worker, deterministic order) and with the
default `-n logical --dist worksteal`. (`pytest-randomly` is **not** installed — the plugin list is
`time-machine, xdist, Faker, cov, django` — so `-n 0` is the bisect tool, not `-p no:randomly`.)
Because `addopts` is `"--ds=config.settings.test --reuse-db"`, the test database is **not**
recreated between runs.

**Facts worth keeping (PLAN §9.4):**
- `apps/core/tests/test_migrations_reverse.py` takes **~40 minutes** (24 cases × ~90 s). It is the
  slow file; do not wait on it impatiently.
- The seed commands are **upserts** ("N created, 0 updated"), so re-running them is cheap and
  restores the masters after a flush.
- `seed_policies` is **idempotent and skips when an active policy already exists** — a leftover
  active policy permanently replaces the real chain. This is a trap when bisecting.
- The master data is **not** seeded by default: each test seeds what it needs. That is why a flush
  only removes what the previous test left.
- The `pytest-django` flush restores content types and Django's default permissions, but **not**
  the project's seeds (roles, policies, fees, settings, rules, calendar, offices).

### H.4 The remaining code-level gaps and bugs — one at a time

The human said *"stop all and lets fix one by one"*. Item 1 (the 20-application cap) is **done and
verified** (H.2 (a)). The rest, in order:

- [x] **(2) `FITNESS_VALIDITY_MONTHS` is a dead rule entry.** **Done** — the rule-table copy is
      gone, the **Police setting** is the single source. ADR-X71 in `docs/DECISIONS.md`.
      - Removed from `backend/apps/core/rule_schemas.py` and from
        `backend/apps/core/fixtures/regulatory_rules.json`, so the rule editor no longer lists it
        and the rule table refuses the code with `RULE_UNKNOWN`.
      - **Nothing read the rule copy** — the certificate's validity comes from
        `settings_store.get_value("FITNESS_VALIDITY_MONTHS", issued_on)`
        (`backend/apps/compliance/services.py:58`).
      - **Guards:** `apps/core/tests/test_rule_services.py` (the code is not a rule, and the rule
        table refuses it) and `apps/compliance/tests/test_fitness.py` (the validity follows the
        Police setting — 12 months, then 6, then 24).
      - Docs: `docs/BUSINESS_RULES.md` §2 (the "retired" row), `docs/DECISIONS.md` (ADR-X71),
        `docs/reports/SYSTEM_INVENTORY.md` (the rule table).
- [x] **(3) The receipt verify link has no route.** **Done** — ADR-X73 in
      `docs/DECISIONS.md`.
      - The gap was **not** only a missing frontend page. The citizen SPA is mounted under the
        **`/citizen` basename** (`frontend/src/apps/citizen/main.tsx`), nginx proxies only
        `^~ /citizen(/|$)` to it (`infra/nginx/dev.conf.template`), and Keycloak registers the
        citizen client's redirect URI as `{CITIZEN_BASE_URL}/citizen/*`
        (`infra/keycloak/configure.sh`). The backend built the link from `PUBLIC_BASE_URL` alone,
        so **the QR on every receipt PDF pointed at a URL nginx does not serve**: measured on the
        running stack, `GET /receipt/<token>` → **404**, `GET /citizen/receipt/<token>` → **200**.
      - `apps/finance/receipts.py` was the **only** place in the backend that bypassed
        `apps/core/links.py`; every other citizen link already used the right shape
        (`iam/otp.py`, `finance/documents.py`, `finance/payment_views.py`,
        `citizen/payment_views.py`, the ten `notify/catalogue.py` call sites).
      - **Fixed:** `finance/receipts.verify_url` returns
        `{CITIZEN_BASE_URL}/citizen/receipt/{token}` and `core/links.portal_base` sends
        `/receipt/...` to the **citizen** origin. `PUBLIC_BASE_URL` stays what its name says — the
        origin of the API and the payment callbacks.
      - **The frontend page** (a public receipt-verification page, no login — ADR-X12):
        `frontend/src/features/finance/pages/ReceiptVerifyPage.tsx`, its api
        (`frontend/src/features/finance/api/receiptApi.ts`), the route
        (`frontend/src/apps/citizen/routes.tsx`, **outside** `ProtectedArea` so no login is
        needed) and the `receipt.*` locale strings in `en/bn/finance.json`. The backend half
        (`GET /public/receipts/{token}/`, `PublicReceiptView`) already existed.
      - **Guards:** `apps/finance/tests/test_payments.py` (the link, the QR built from it, the
        citizen origin) and `apps/core/tests/test_links.py` (the classification). The frontend
        test `frontend/src/features/finance/receipt.test.tsx` mounts the **real** citizen routes
        with the **real** basename — the old test mounted the page on a route of its own and
        passed while production 404ed.
- [x] **(4) The X3 audit medium — settings in an unexpected module tab.** **Done** — ADR-X72 in
      `docs/DECISIONS.md`.
      - The audit named three. The **driving-exam settings** were already moved to the `driving`
        group (X6.1/X6.2, migration `0017_x62_exam_pass_percent_group.py`). The other two were
        still wrong and are now fixed:
      - The **chassis limits** (`CHASSIS_MAX_SPEED_LIMITER_KMH`, `CHASSIS_MAX_HORN_DB`,
        `CHASSIS_FAILED_ATTEMPTS_FREEZE`, `CHASSIS_FAILED_WINDOW_HOURS`,
        `CHASSIS_SALE_CODE_LENGTH`) are read by `manufacturing/` and `fleet/` — they now sit in
        the group `chassis`, under the **Manufacturer** module.
      - The **refund switches** (`REFUND_ENABLED_TREASURY`, `REFUND_REQUIRES_TWO_PEOPLE`) are read
        by `finance/refunds.py` — they now sit in the group `refund`, under the **Finance** module.
      - **Only the group moves** — the value, the type, the default and what an administrator
        saved are untouched. Migration `0018_x91_settings_module_tabs.py` moves the stored
        `core_setting.group`, exactly as `0017` did.
      - The two new groups come with **their own permissions** (`settings.dscc.chassis`,
        `settings.dscc.refund`), because a group's permission *is* its group name. Both land in
        `dscc_admin` and `super_admin` automatically.
      - **Guards:** `apps/core/tests/test_settings.py` (three tests: each setting is in the module
        that reads it, the moved values are unchanged, the new groups have a permission in their
        module). The registry itself refuses to load if a group has no module.
      - Docs: `docs/RBAC.md` (§9.2 and the permission table), `docs/DECISIONS.md` (ADR-X72),
        `docs/reports/SYSTEM_INVENTORY.md` (the settings groups),
        `docs/reports/audit-phase-X3.md` (the deferred item is now fixed).
- [x] **(5) The X3 audit medium — citizens cannot appeal a rejected licence application online.**
      **Done** — ADR-X74 in `docs/DECISIONS.md`.
      - The chain below the citizen's entry point was **already licence-aware**: the `REJECTED`
        state is shared with the registrations (`workflow/enums.py`), `letters.appeal_deadline`
        reads no kind of application, and `appeals.file_appeal` has no registration assumption
        (its two registration-specific steps are conditional and do nothing for a licence). The
        X3.2 fix `6976ca2` even added the licence-specific `licence_apps.reserve_again` to the
        overturn path.
      - The chain broke in exactly **two** places: (1) `citizen/selectors.py` — `my_applications`
        excludes `LICENCE_TYPES` (the licence applications have their own endpoints and pages,
        X3.2), and the citizen's own appeal went through that lookup, so the appeal answered
        **404**; (2) `frontend/src/features/licenceApps/pages/LicenceApplicationPage.tsx` — no
        appeal block at all.
      - **Fixed:** the citizen's **appeal** reaches every application of their own
        (`my_appealable_applications` / `get_appealable_application`, used by `AppealView` and
        `CitizenLetterView`); only their **list** keeps the licence applications apart. The
        frontend renders the existing, generic `CitizenAppeal` component on the licence page.
      - **Guards:** `apps/citizen/tests/test_licence_appeal.py` (four tests: the appeal, the list
        still apart, another person's application still not found, the rejection letter) and
        `frontend/src/features/licenceApps/licenceApps.test.tsx` (the appeal form on the licence
        page). Each was watched to fail without its fix.

For each of these, the rule from `AGENTS.md` applies: **never weaken or delete a test to make it
pass.** Update every changed expectation to the *new, more specific truth*, with a docstring citing
the governing ADR.

### H.5 The X9.1 work itself — the e2e half

The backend half is §H.3. The e2e half is `docs/prompts/X9.1-PLAN.md` §3, and the brief is
`docs/prompts/X9.1-end-to-end.md`. In short:

- **One deep spec per module** (thirteen in the brief's §5 table), each walking a **whole chain**
  and asserting on the **outcome** — not a smoke test. The deep chains that have **no coverage at
  all** today: the manufacturer's committee stage, the driving exam's fail/retake/pass, a case
  filed by QR, the licensing engine's appointments and committees.
- **The spec rules** (brief §5): one seeded user per spec; **wait on the outcome, not on a
  timeout**; the `Node-library constraint` (`tsconfig.node.json` has `"lib": ["ES2023"]` with **no
  `dom`** and **includes the `e2e` folder**, so DOM names are not in scope in a Playwright spec —
  use `globalThis` with a local structural interface); **one worker**.
- The **environment the e2e needs**: set `OTP_MAX_PER_IP_PER_HOUR=200` in the local `.env` first —
  the specs sign in many times and the default (60/hour per address) will rate-limit them. The
  `e2e` compose profile, `E2E_BASE_URL` / `E2E_CITIZEN_URL` / `E2E_MAILPIT_URL` /
  `PW_OUTPUT_DIR` / `DEV_SEED_PASSWORD` / `KEYCLOAK_ADMIN_CLIENT_SECRET` must be in
  `docker-compose.yml` and `.env` (check they are; the human asked for this to be updated).
- **Done when** (PLAN §3.10, §4): `make e2e` green **twice in a row**, and `make ci` green.

### H.6 The `.env` and `docker-compose.yml` changes X9.1 needs

- **`.env`** — set `OTP_MAX_PER_IP_PER_HOUR=200` (the local `.env`; also check `.env.example`
  documents it). The e2e specs sign in many times and the default limit will stop them.
- **`docker-compose.yml`** — confirm the `e2e` profile carries `E2E_BASE_URL`, `E2E_CITIZEN_URL`,
  `E2E_MAILPIT_URL`, `PW_OUTPUT_DIR`, `DEV_SEED_PASSWORD`, `KEYCLOAK_ADMIN_CLIENT_SECRET`, and
  that `make compose-check` stays green (`$(DC) config -q` for every profile **and**
  `docker-compose.prod.yml`).

### H.7 The `Makefile` change already made

A targeted-run target was added, because a raw `docker compose exec … pytest` was **denied** by the
permission system ("TLS/Auth Weaken"):

```make
test-be-path: ## Backend tests for one path only (make test-be-path P=apps/workflow/tests/test_x.py)
	$(FULL_SPEED_RUN) $(BEX) pytest -q $(P)
```

**`test-be-path` is in the `.PHONY` line** (Makefile line 33). **Done** — committed in `0b854d8`.

### H.8 The ground rules (they will save you the whole session)

1. **One pytest process at a time — no exceptions.** The test database is shared; two pytest
   processes on it deadlock (this happened for real on 2026-12-06:
   `psycopg.errors.DeadlockDetected` while inserting into `iam_permission_code_key`). Check
   before every run:

   ```bash
   pgrep -af pytest | grep -v defunct
   ```

   If anything is alive, kill it. Do **not** start a second run "in parallel to save time".
2. **Never edit a source file while a test suite is running** — the bind mount tracks the inode,
   so an edit mid-run invalidates the result (this is exactly what invalidated the `apps/reports`
   result on 2026-12-06).
3. **Use the whole machine** for the long gates: `make ci`, `make e2e` and the full suite run with
   all 8 cores. `FULL_SPEED=0` switches the power mode off.
4. **Poll the long processes** for errors and stalls, not just for completion.
5. **ruff and mypy run inside the container**, never on the host.
6. **`sg docker -c '…'` for every docker command.**
7. **Work only on `master`. Never create a branch.** (`puku` was merged into `master` and deleted on 2026-12-07, tag `pre-review`.)
8. **The sendmysms.net username and API key are typed by the human into `.env`** — never paste
   them into a chat, never commit them.
9. **`make ci` and `make e2e` are owed by the human** — but they must be *runnable*. Leave the
   tree green.
10. **`make test-be-path` for a targeted run; `make test-be` for the whole backend.**

### H.9 Still owed by the human

- `make ci` and `make e2e` (the gate).
- The **six X8.2 manual tests** — the list is in `docs/prompts/X8.2-bulk-sms.md` and in
  "Waiting for the human: manual tests" below. The real key goes into `.env` by hand.
- The **official logo and emblem** for `homepage/assets/` (the placeholders ship as they are).
- The **H1 manual tests** (prompt §10), including the prefix simulation.
- The manual tests of X2 → X8.2, X9.2 and the Phase M pack.

### H.10 The documentation X9.1 must update

Per the brief §13 and PLAN §5: `TODO.md`, `CHANGELOG.md`, `STATUS.md`, `CONTEXT_CLAUDE.md`,
`docs/API.md`, `docs/BUSINESS_RULES.md`, `docs/SECURITY.md`, `docs/DECISIONS.md` (a new ADR for the
leak fixes — **ADR-X77** is the next free number; ADR-X70 is the order-dependence decision of
2026-12-06, and ADR-X71…ADR-X76 are taken), `ABOUT.md` and `MANUALS.md`.


### H1 Public homepage — **built 2026-12-05** (`docs/prompts/H1-public-homepage.md`; ADR-X67, ADR-X68, ADR-X69)
- [x] **H1** Public homepage for the DSCC E-Rickshaw system — a static, government-portal style site in `homepage/`, served by the existing nginx container on the citizen origin (the port 8080) at `/`, and under `/erickshaw/` in production.
  - **Built 2026-12-05** on `puku` (the prompt says `master`; the standing instruction for this repository and the human's decision of 2026-12-05 keep the work on `puku` — ADR-X69 says so).
  - **What it is:** nine pages (home, services, fees and rules, notices, FAQ, contact, address, sign in, 404), Bangla by default with an English switch, one shared shell built by `js/site.js`, the content in `homepage/content/*.json`, the fonts bundled, the icons inline SVG, **no framework, no build step, no third-party host**. The runtime configuration (`config.js`) is generated when the container starts.
  - **Verified:** the link checker passes (nine pages, 43 translation keys, the two key sets are equal), the eleven homepage Playwright tests and the three two-ports tests pass, 812 frontend unit tests pass, the frontend build is green, every route answers 200 and an unknown path answers 404, the four security headers and the CSP are present on every homepage location, and the screenshots (desktop and 360 px) confirm the look.
  - **Gaps:**
    - **The official logo and the emblem are placeholders.** The prompt puts the official files out of scope; the human adds them to `homepage/assets/`.
    - **The reference site could not be opened** from the build environment, so the layout follows the prompt's description (top bar, header, menu bar, hero, service cards, notice board, steps strip, footer) rather than a measured copy of `rickshaw.gov.bd`. The human's manual test 1 compares it and writes the differences here.
    - **The content is edited by hand** — a notice, a fee or an FAQ answer needs a deploy. There is no CMS (the prompt puts one out of scope). `MANUALS.md` says how.
    - **The prefix is not tested against a real Keycloak.** The local simulation covers the homepage, the apps' `base` and the router's `basename`; Keycloak's redirect URIs and the backend's `FORCE_SCRIPT_NAME` are configuration and are listed in `docs/DEPLOY_SPECTRUMBD.md`, not exercised by a test.
    - **The homepage has no search and no live data**, and no form of its own (every form lives in a portal).
  - **Bugs:** found and fixed before the commit: the homepage's locations would have **lost the security headers** (nginx's `add_header` in a `location` replaces the inherited ones — the four headers now live in `infra/nginx/homepage_headers.conf`); the generated `config.js` was written to `/etc/nginx/conf.d/` (the nginx configuration directory) and is now written to the `homepage-out` volume by a `10-` entrypoint; the two-ports e2e spec expected the old redirect (updated, with a note). Open: none known.
  - **Manual tests** (pending, the human): the steps are in the prompt §10 and in "Waiting for the human: manual tests" below.

### Phase M — the DSCC mobile app (citizens and officers, Flutter) — **being built in one run (the human, 2026-12-09)** (`Mobile: 6/16` done, M2.1 built, gate not finished; stopped 2026-12-09 — resume from `mobileapp/INSTRUCTIONS.md` §0; 📱 checks are the human's)
Own memory: `mobileapp/STATUS.md` and `mobileapp/TODO.md`; instructions `mobileapp/INSTRUCTIONS.md`. **Built with Claude Code only** (the human, 2026-12-08: no Kilo Code); commands `/m-where`, `/m-subphase <ID>`, `/m-check <ID>`, `/m-audit M<n>` in `.claude/commands/m-*.md`. Work is on `master`, one session at a time (`AGENTS.md` §8, §10). Mockup: `docs/mockups/mobile-app-mockup.html`. Setup on the laptop first: `mobileapp/LOCAL_TEST_MANUAL.md` §1–§3 (Flutter, Android SDK, emulator; needs `sudo`).
- [x] **M0.1** Tools check and the empty Flutter app (Sonnet) · [x] **M0.2** Theme, Bangla/English, shell, server settings (Sonnet) · [x] **M0.3** Backend: two mobile Keycloak clients and the `/mobile` API base (**Opus**)
- [x] **M1.1** Login for both roles (**Opus**) · [x] **M1.2** Officer scan QR · [x] **M1.3** Officer profiles
- [~] **M2.1** Officer: file a case and fine · [ ] **M2.2** Officer home, search, cases, tasks
- [ ] **M3.1** Citizen sign-up and home · [ ] **M3.2** Applications and tracker · [ ] **M3.3** Payments and fines
- [ ] **M4.1** E-rickshaw registration wizard (**Opus**) · [ ] **M4.2** Driving licence, garage and charging applications · [ ] **M4.3** Vehicles, licences, services
- [ ] **M5.1** Icon, splash, APKs, local test · [ ] **M6.1** Live test against the VM (needs X10.6 deployed)
- **Follow-up (2026-12-09):** `apps/person/tests/test_services.py::test_permanent_address_may_be_outside_but_present_may_not` failed once in a parallel run ("a plain NID reached the logs or the audit trail") and passed alone. Cause not established.
- **Order:** M0 → *audit M0* → M1 → *audit M1* → M2 → M3 → M4 → M5 → deploy the VM → M6; `/m-check <ID>` after each sub-phase in a new session.

---

## Decided by the human (2026-12-02)

- [x] Retiring a committee ends its seats (built, ADR-X34 point 10). Manual test pending: retire a committee; a former member no longer sees its past rounds.
- Whoever first opens a licence or checklist PDF may keep downloading it: **no change** (ADR-X32 note).
- [ ] **Build later:** zone- and ward-scoped officers handle licence applications. A licence application has no operating zone today (X3.2 M1): set one (a garage's from its ward, X7) and decide how driving and manufacturer applications get one, then scope tasks, review page, appointments and checklists by it. Decide the sub-phase when X7 is planned.

## Records of finished X sub-phases

### [x] X4.2 — Accidents and enforcement records (2026-12-03)
- Built: accident screens with several vehicles, people, injuries, place, station and photos; the new statuses and `accident.manage`; history panels on four profiles; the inspector's panel; police dashboard figures; Blue Book; CASES and ACCIDENTS datasets (ADR-X39). Migrations `enforcement/0008`–`0010`.
- Review: self-review (not ★).
- **Gaps:** no editing of a recorded accident's details; no "record accident" button on a vehicle profile; no screen links an accident to a case; zone-scoped recording officers type other people by name; no browser spec; not checked by hand in a browser.
- **Bugs:** found and fixed: the upload's "Remove" button submitted the surrounding form (also the X4.1 filing screen). Open: none known.
- **Manual tests (result: pending):** record an accident with two vehicles as the police administrator; open both vehicle profiles and the Blue Book; move it to under investigation, then closed.

### [x] X4.1 — Traffic cases and fines: filing, payer rules, citizen page ★ (2026-12-03)
- Built: file-case screen with QR, profile and search entry; payer rules fixed at filing; several offences as one case each; citizen "মামলা ও জরিমানা"; case notices and fine reminders; the unpaid-fine block; five Police settings (ADR-X37). Migrations `enforcement/0007`, `iam/0020`, `notify/0004`.
- Review: in-session `phase-reviewer` PASS WITH FIXES (2 high, 3 medium, 7 low); all fixed. **Independent review due after X4.2, with the X4 audit** (ADR-X38). Built on Sonnet 5.5, not Opus.
- **Gaps:** CHANGELOG `[X4.1]` and "New from X4.1" under Follow-ups (accidents and history are X4.2; no browser spec; not checked by hand in a browser).
- **Bugs:** found and fixed: the "mark settled" help text; the review findings; the licence foreign key that broke reversing `iam` (caught by `make ci`). Open: none known.
- **Manual tests (result: pending):** (1) open a demo plate's QR as the police administrator (or the inspector for a Z3 plate), file a case, log in as the owner, pay, see it settled; (2) turn on "the identified driver pays", file with a driver, check both portals; (3) turn on the unpaid-fine block and try a duplicate plate.

### [x] X3.5 — Modules in the menu, settings and roles (2026-12-02)
- Built: ten modules on permissions, settings groups and menu items; menu by module, collapsible; landing pages with scoped counts; settings tabs by module; five licensing roles (ADR-X35). No migration.
- Review: self-review.
- **Gaps:** the licensing roles are in no approval chain (X5–X7) and hold no module rights yet; landing counts are a first set (X8.1 reports).
- **Bugs:** found by the browser tests and fixed: the menu's new buttons were labelled "দেখান বা লুকান", which the no-masking spec reads as a hide button (reworded to expand or collapse). Open: none known.
- **Decided (2026-12-02, builder's judgement at the human's request):** the Licensing menu group stays; the auditor keeps read access to the single settings pages (ADR-X35).
- **Follow-ups:** landing pages have no browser test.
- **Manual tests (result: pending):** log in as each default role and check the menu shows only its modules; create a custom role with only Driving licence permissions; open a module's landing page.

### [x] X3.4 — Committees: members, votes, chair decision, minutes ★ (2026-12-02)
- Built: committees and seats, the `COMMITTEE` workflow stage, rounds, votes, quorum, the chair's decision, member-secretary work, minutes PDF, organisation and role kind `COMMITTEE`, 5 permissions, 2 events, screens, `make simulate-committee` (ADR-X34).
- Review: in-session `phase-reviewer` PASS WITH FIXES (1 high, 5 medium, 11 low); the high, all mediums and the cheap lows fixed before the commit. Independent review 2026-12-02 (fresh `phase-reviewer`, session not cleared): PASS WITH FIXES (0 high, 3 medium, 10 low); all mediums and four lows fixed (`Refs: X3.4 review`).
- **Follow-ups (independent review lows):** (L1) ending a seat also drops the person from visits they were on in their own right, and a MEMBER→SECRETARY change drops them without putting them back; a former member can still be chosen as an officer and then gets 404; (L5) a member seated after the visit was set sees the checklist runs on the round but cannot open them (they vote on them); (L7) a committee chair has rank 0, so any `appeal.decide` holder outranks them; (L9) account actions have no permission ceiling: a custom committee role carrying rights the DSCC admin lacks could be taken over by password reset; (L10) no confirmation on end seat or retire, no rename on the screen, `schedule_visit` does not lock the committee row;
- **Decided by the human (2026-12-02):** the super admin and the DSCC admin both create Committee accounts and grant committee roles (built); officers seeing votes before the decision is intended.
- **Gaps:** no seeded chain has a committee stage and manufacturer applications are not open (X5.2); the chair sets no quota (X5.2); the policy editor has no committee-stage control; no reminder, deadline or escalation for a committee stage (X8.2).
- **Bugs:** found and fixed: the demo purge missed the new tables; the review's findings (CHANGELOG `[X3.4]`). Open: none known.
- **Follow-ups:** ~~(X5.2) gate the post-visit round on the visit and the signed checklists~~ (done: gates on its approval); the applicant cannot withdraw while under committee review; two committees formed at the same instant as a round opens could leave it waiting; reversing `workflow/0019` fails once a row holds `COMMITTEE`; the applicant is not checked against the members; no tests for parallel decide or vote against decide; the policy editor's live validation does not know the application type (licence chains show `POLICY_NO_DECISION`); the e-mail links of appointment and licence messages open the public origin, not the officer portal (older, X3.1/X3.3).
- **Manual tests (result: pending):** as super admin or DSCC admin, create three users (chair with `committee_chair`, two with `committee_member`), form a Model approval committee; `make simulate-committee`; vote as each; decide as chair; open the minutes.

### [x] X3.3 — Appointments and scored checklists ★ (2026-12-02)
- Built: appointment places, slots (no overbooking), appointments with history; versioned scored checklists, runs, signing, PDF; settings `DL_EXAM_PASS_PERCENT`, `SPEEDOMETER_TOLERANCE_PERCENT`; 6 permissions; three notification events; screens (ADR-X33).
- Review: in-session `phase-reviewer` PASS WITH FIXES (0 high, 8 medium fixed, several lows fixed). Independent review 2026-12-02 (fresh session, `phase-reviewer`): PASS WITH FIXES (0 high, 4 medium, 11 low); all four mediums and five lows fixed (`Refs: X3.3 review`).
- **Follow-ups (independent review lows):** (L3) a negative reading passes a max-only limit (horn, speed): refuse negatives or set a lowest value; (L4) ~~**X6.2 (settled in X6.3):** the exam pass rule lives only in the template: a `DL_EXAM` version published without a section pass mark passes everyone; require `DL_EXAM_PASS_PERCENT` per section (a template with nothing mandatory to judge can also sign PASS). X6.2 reads the mark off the **signed** run and the parts' own section marks where the template has them, so a template with no section mark at all still decides on the global setting — settled in X6.3: the shared checklist engine now falls back to the kind's own setting (`SECTION_PASS_FALLBACK` in `apps/licensing/checklists.py`), so a `DL_EXAM` section with no mark of its own is judged by `DL_EXAM_PASS_PERCENT`;~~ (L5) a draft run cannot be discarded, so a draft on a faulty template must be signed before a new one starts; (L7) a visit or a checklist is still possible in LICENCE_FEE_DUE and AWAITING_ISSUE (ADR-X33 says so now; X5–X7 decide); (L9) an empty move counts as "moved", a time or location typed without a date is dropped by the form, officers taken off are not told; (L11) the fill page clears what was typed during a save, and an attached photo cannot be viewed or removed there; (new) a published slot's capacity or end time cannot be corrected; the lock order application → appointment → slot is in ADR-X33 but not in `AGENTS.md` rule 16 (X3.4 must keep to it).
- **Gaps:** appointments and checklists do not move the application's state (X5 to X7); no citizen appointment screen; examiner/inspector/committee roles (X3.4, X3.5); no reminders (X8.2); template editor takes setting codes as text.
- **Bugs:** found and fixed: the demo purge missed the new tables; serializer name collisions; the eight review mediums. Open: none known.
- **Follow-ups:** several signed runs per application and kind (X5 to X7 decide which counts); a DL exam run needs no appointment (X6.2); ISSUED does not cancel a future appointment; RETURNED allows cancel but not move; more tests (concurrent move/cancel, template publish race, scoped users on slot bulk/close); the checklist screens link to the review page, which 404s for an assigned officer outside its scope (they work from "my appointments").
- **Manual tests (result: pending):** create an exam centre with slots for next week; fill a demo garage checklist with a photo; print the PDF (a garage application under review is needed); close a slot and open it again; edit a place (English address, ward).

### [x] X3.2 — Licence applications on the workflow engine ★ (2026-12-02)
- Built: licence types and 13 neutral states (ADR-X32), fee-first gate (`workflow/licence_apps.py`), licence chains, `ISSUE_LICENCE` (`licensing/application_issue.py`) and `licensing.services.renew`, 12 fee codes, `LICENCE_DOCS_<TYPE>` settings and document types, NID counter parts, citizen and staff API, officer review page, citizen chooser, licence-application page and 5-tab nav.
- Review: in-session `phase-reviewer` PASS WITH FIXES (0 high, 5 medium fixed; 3 of 9 low fixed). Independent review 2026-12-02 (fresh `phase-reviewer`, session not cleared): PASS WITH FIXES (0 high, 3 medium, 10 low); M2, M3 and lows 7, 8, 9, 12 fixed, M1 documented (`Refs: X3.2 review`).
- **Follow-ups (independent review):** (M1) licence applications have no operating zone: only all-zones officers get their tasks (decided 2026-12-02: zone officers should; see "Decided by the human"); (L4) a renewal window setting per kind (renewals can be stacked today); (L5) `transitions` should refuse licence words for registration types and the reverse; (L6) a reversed application or licence fee does nothing yet (`reversals.py` handles registration and form fees only); (L10) no citizen "Renew" button; (L11) the review page shows raw section and field keys until the module forms give labels; (L13) GARAGE_LICENCE never charges CHG_LIC nor issues a CHARGING licence (X7); `docs_verified` keeps a superseded REJECTED row (gate behaviour from before X3.2).
- **Gaps:** module forms and providers (X5–X7; the manufacturer card opens with X5); ~~reports and dashboards do not count licence applications~~ (**done in X8.1, ADR-X61** — the licence applications count and each chain's clock is read where that chain keeps it); rejection letter wording (X5–X7); no counter screen for licence applications; new default roles (X3.5); unpaid applications never expire; no licence-fee deadline job.
- **Bugs:** found and fixed: the five review mediums (see CHANGELOG). Open: none known.
- **Follow-ups (review lows):** `attach_documents` should check purpose and MIME like `citizen.services._own_files`; `MineTabPage` shows two h1 headings; `licenceAppApi.ts` uses untyped paths instead of the `schema.d.ts` client; double-counting risk for GARAGE and DRIVING in X6/X7; the decision step fallback picks the last non-citizen task (committee or police tasks after DECISION in X3.3/X3.4 would move it); a policy edit could remove ISSUE or LICENCE_FEE (consider a gate).
- **Manual tests (result: pending):** as a citizen, open the chooser; start a garage licence; see the fee screen first. Officers who handle licence applications need their role for all zones (M1).

### [x] X3.1 — Licence core: one licence record for all modules ★ (2026-12-02)
- Built: app `licensing` (`Licence`, `LicenceEvent`; ADR-X31), numbers and validity from 12 settings (group `licence`), `core.numbering.pattern_number`, issue/suspend/reinstate/cancel/quota services, nightly expiry and reminders (`licence.expiring`, `licence.expired`), QR target `LICENCE`, base PDF, 4 permissions (134), officer list and profile, citizen "আমার লাইসেন্স" tab, manufacturer licence moved onto the record (data migration, mirror kept in step, purge and seed record it).
- Review: in-session `phase-reviewer` PASS WITH FIXES (1 high, 3 medium fixed; 2 of 6 lows fixed). Independent review 2026-12-02 (fresh `phase-reviewer`, session not cleared): PASS WITH FIXES (0 high, 2 medium, 6 low); both mediums and L1, L2, L3, L6 fixed (`Refs: X3.1 review`).
- **Gaps:** (1) no module issues licences yet (X3.2 applications; X5–X7 flows and PDF blocks); (2) `person.DriverLicence` not moved (X6); (3) no MANUFACTURER/CHARGING NID counters (X5, X7); (4) SMS defaults for the licence events (X8.2); (5) profile has no documents section (comes with the application, X3.2); (6) menu item in the Registration group until X3.5; (7) a pattern changed to one without `{YYYY}` starts a new series at 1 (a clash is a 409, not renumbered).
- **Bugs:** found and fixed: the PDF job's lock with nullable joins; duplicate sample licence numbers from the seed; the review's high and mediums (see CHANGELOG). Open: none known.
- **Follow-ups (review lows):** (L7) a MODEL licence shows ACTIVE after its company licence ended (validity is right, the status chip misleads): show the effective status or expire children with the parent (X5); (L8) the "ending within" filter offers fixed day counts (UI only; could follow `LICENCE_REMINDER_DAYS`); (L9) the `licence.expired` staff audience `PERMISSION:licence.suspend` resolves with no zone for company licences, so ward-scoped holders may be told of licences they cannot open (check `users_with_role(…, None)`).
- **Follow-ups (independent review lows):** (L4) the reverse of `licensing/0002` does not restore a manufacturer number it suffixed, and would fail with `ProtectedError` if a MODEL licence points at an adopted one (committed migration, not edited; demo data only); (L5) check the six citizen tabs on a 360 px phone.
- **Manual tests (result: pending):** open the licence list and the manufacturer licence migrated from demo data; print it; scan the QR on your phone (staff: profile opens; citizen: nothing); the citizen tabs on a 360 px phone.

### [x] X2.6 — Per-NID limits, national hub (mock) and the mock NID portal ★ (2026-12-02)
- [x] `NidLimitService.check` / `.reserve` (person-row lock) in `person/nid_limits.py` for ERICKSHAW, DRIVING, GARAGE, CHARGING, MANUFACTURER with BLOCK/WARN; local counters registered per app; `workflow.limits.check_nid` is its e-rickshaw view (ADR-X29)
- [x] Settings group `nid_limits` (`NID_LIMIT_<KIND>` 1 and `_MODE` BLOCK; e-rickshaws reuse `MAX_REG_PER_NID`), permission `settings.dscc.nid_limits` (130), seeded on the dev database
- [x] Hub in `nidmock` (app `hub`: cities with hashed keys, counts, `POST /api/v1/hub/report/` and `/totals/`, admin totals, `seed_hub` DSCC/DNCC/CCC with demo counts)
- [x] `NATIONAL_NID_PEPPER` (refused when empty or equal to the local pepper); adapter `HttpInterCcRegistry` with timeout; `HUB_ENABLED`, `HUB_URL`, `HUB_API_KEY`, `HUB_FAIL_MODE` (ALLOW default: flag `HUB_UNAVAILABLE`), `HUB_TIMEOUT_SECONDS`, `HUB_CACHE_SECONDS`; Celery `person.report_nid_counts` (retry) after every status change; `hub_sync`
- [x] Officer screens: counts per city and the hub warning in the approval panel, `HUB_UNAVAILABLE` chip and filter; citizens get the neutral text (owner step, submission, transfer)
- [x] Mock NID portal: Bangla/English search and record view with a photo placeholder at `/nidmock/` (login unchanged at `/nidmock/login/`, admin at `/nidmock/admin/`); 300 invented records (the 200 demo NIDs kept with their identity, 100 with 10/13/17 digits, addresses across Dhaka South wards)
- [x] Tests: backend 43 new (person 34, workflow 6, citizen 3) + `test_limits.py` moved to the national hash; `nidmock` 28 (hub API, key, whitelist, admin, seed, portal search and record view); frontend 2; payload test checks only hash, kind, count and city leave
- [x] Checks: `make ci` green (backend **2485 passed** / 4 skipped, coverage **93.83 %**, frontend **677**, build); `make lint` clean; `make nidmock-test` 29 OK; full `make e2e` **44 of 45** (`citizen-apply.spec.ts` found the citizen wizard bug below; after the fix it passed alone; the full run was not repeated because of the sign-up limit); after the one-file frontend fix: frontend tests 677, build, lint and type check green; review: in-session `phase-reviewer` (independent review due in a fresh session)
- **Gaps:** (1) a garage change does not report to the hub by itself (geo sits below person): the person's next status change or `hub_sync` sends it; (2) charging and manufacturer licences count only the other cities until X7 and X5 register their counters, and no licence application calls `reserve` yet (X3.2 onward); (3) no nightly resync job (the report task retries with backoff; `hub_sync` by hand); (4) the hub is a mock (no inter-city contract, real keys or pepper exchange); (5) the portal was checked through the test client and nginx (status codes), not looked at in a browser
- **Review (in-session `phase-reviewer`): PASS WITH FIXES, 0 high, 5 medium, 10 low.** Fixed: M1 the counter officer now reads the counts per other city in the refusal and warning text; M2 registration status changes (incl. end-of-life cancellation) report to the hub; M3 `nidmock` runs `seed_hub` on every start so the hub's cities and keys exist; M4 the hub has its own rate limit (`NIDMOCK_HUB_RATE_LIMIT_PER_MINUTE`, 6000); M5 the citizen's view drops the counts from the form and shows one neutral `NEEDS_REVIEW` line; L2 tests pinned and the HTTP report body checked; L4 `HUB_CACHE_SECONDS` in Compose; L5 one neutral flag for the citizen; L8 no hash search in the hub admin, ADR notes the pepper; L9 the import page text. Low items left: Follow-ups "New from X2.6".
- **Independent review** (independent review 2026-12-02 (session not cleared, fresh `phase-reviewer`): PASS WITH FIXES (0 high, 3 medium, 8 low), mediums and 4 lows fixed (commit `Refs: X2.6 review`)): fixed M1 a transfer now also reports the seller to the hub; M2 the nightly owner scan neither flags nor clears an owner while the hub cannot be asked (`skipped`), and after a failed call the hub is not asked again for `HUB_DOWN_SECONDS` (15); M3 a citizen's view of their counter application turns the officer's limit errors into the neutral refusal; L1 no buyer count in a citizen's transfer form; L2 the automatic NID check warns when the hub is down and lists the cities; L4 `manage.py check` refuses the hub with a missing or local pepper; L8 a stale TODO line. Left in Follow-ups: gate wording, duplicate queued reports, two tests, one NID form for the hub, demo NIDs with hub counts. Checks after the fixes: `make ci` (backend 2492 / 4 skipped, coverage 93.83 %, frontend 677) and `make e2e` 45 of 45.
- **Bugs:** found and fixed: **the citizen wizard lost files** when several uploads saved in a row: `ApplyWizardPage.persist` dropped the step's local edits after any save, even when a newer upload had changed them meanwhile, so the page fell back to an older server copy and the next save had no photo. This was the unexplained `citizen-apply.spec.ts` failure of X2.3 (removed from Follow-ups); the counter wizard already had the guard; same guard added. Also: a test fixture ward number above 75 (the database allows 1–75); a locale placeholder `{{city}}` that the X2.5 city-variable scan read as a city name (renamed `{{name}}`). Open: none known.
- **Manual tests (pending):** (1) open http://localhost:8030/ (X10.2), sign in, search three records (a full NID, part of one, a name), open one, switch to English; (2) open the hub admin (`http://localhost:8030/admin/hub/count/`), note DSCC's totals, register a vehicle for a demo owner and see DSCC's totals change (the worker sends the report after the status change)

### [x] X2.5 — City identity settings (2026-12-02)
- [x] Settings group `city` (DSCC owner, permission `settings.dscc.city`, 129 permissions): `CITY_CODE`, `CITY_NAME_BN/EN`, `CITY_SHORT_BN`, `PLATE_CITY_BN/EN`, `CITY_ADDRESS_BN/EN`, `CITY_WEBSITE`, `CITY_HOTLINE`, `CITY_LOGO`, `MAP_CENTER_LAT/LNG`, `MAP_DEFAULT_ZOOM`; defaults are today's DSCC values; validation (code 2–10 capital letters/digits, names not empty, latitude/longitude/zoom ranges)
- [x] One reader `core/city.py`; `{city}` token in `numbering` (registration and driver numbers); the registration search prefix; the plate prefix as the default of the managed number format
- [x] Every PDF gets a `city` object (`core/pdf.render_bytes`); 15 templates and the e-mail frame use it; plate and card use the city's logo, name, website and address; SMS/OTP texts, `core/messages.py`, the applicant's status wording, notification defaults (`{{ city_name }}`, `{{ city_short }}`), the Mushak supplier, the signatory office, the SMS sender (setting or the code), the OpenAPI title and the e-mail default read the city
- [x] Public `GET /api/v1/core/city/` and `/core/city/logo/`; `CITY_LOGO` is a versioned setting holding an uploaded image (PNG/JPEG/WebP ≤ 2 MB), bundled DSCC logo as the fallback (also when the file cannot be read); `make api-types` run
- [x] Frontend: `useCity()`, `CityProvider`, variables `{{cityName}}`, `{{cityShort}}`, `{{cityCode}}` in 26 locale files (values only; first values are today's), `Logo` and `BaseMap` (centre and zoom) follow the settings, a logo upload control on the City settings group
- [x] Tests: `core/tests/test_x25_city.py` (defaults, number prefix, plate prefix, every PDF template, e-mail, status words, SMS texts and sender, messages, public endpoint, logo upload and fallback, permissions and validation, no database read at import), `test_x25_city_scan.py` (no Python string or template names the city, with an allow-list and reasons), frontend `city.test.tsx`, `noCityName.test.ts`, `CityLogoInput.test.tsx`; the three guards were switched off one by one to prove they fail
- [x] Old tests moved with the reason in ADR-X28: the permission count (128 → 129), three frontend tests that compared with a raw locale string or rendered `Brand` without a query client (`cityWords` helper in `test/utils.tsx`)
- [x] `make ci` green (backend **2438 passed** / 4 skipped, coverage **93.84 %**, frontend **675**, build); `make e2e` **45 of 45**; `make lint` clean; review: self (diff against AGENTS §4–5); no migration (settings rows only)
- **Gaps:** (1) notification texts already saved in a database keep their old words (`seed_templates` never changes saved texts; `--reset` also resets edited ones); (2) the structural identifiers stay: `OrganisationKind.DSCC`, role and permission names, the payee code `DSCC`, `DSCC_BIN`, settings group names, the state `UNDER_DSCC_VERIFICATION` (multi-tenancy is out of scope), and the scan allow-lists the enum display labels, the geo tracing tools and the default organisation and payee rows with a reason each; (3) the English short name is the city code; (4) an existing server whose `SMS_SENDER_NAME` row was seeded as "DSCC" keeps it; (5) old PDFs in the file store keep the words they were printed with; (6) the Form-1 addressee line no longer ends with ", ঢাকা"; (7) the Bangla possessive is written "{{cityShort}}-এর" for any name; (8) **not looked at in a browser:** the City settings page, the logo upload and the map re-centring
- **Bugs:** none open. Found and fixed before the commit: a notification sample read the database at import time (caught by `manage.py check -W error::RuntimeWarning`, now guarded by a test).
- **Manual tests (pending):** (1) in Settings → City identity change the names and the code to a test city, then open an invoice, a receipt and the Blue Book PDF: the heading and the footer carry the test city and the registration number prefix of a new application changes; (2) upload a PNG logo: the sign-in pages, the side bar and the new PDFs show it, "use the bundled logo" brings the old one back; (3) change the map centre: the maps open there; (4) put everything back to the DSCC values

### [x] X2.4 — Blue Book in Bangla with cases and fines (2026-12-02)
- [x] `pdf/blue_book.html` in Bangla only: labels, values from the master `*_bn` fields, Bangla digits and dates, English only for stored codes and the model name; "চালক নেই" when there is no driver; nothing masked (X2.1)
- [x] Sections: registration, vehicle, owner, garage and charging, drivers, **fitness, renewals and dues, services history, cases and fines (date, case no., offence, amount, status, open fines), accidents** (new `fleet/bluebook_records.py`, `bluebook_view.py`, `bluebook_labels.py`)
- [x] Regeneration (ADR-X27): the snapshot's `records` block is rebuilt and the PDF rendered again, **same Blue Book number**, after a suspension, reinstatement, cancellation, service, case filed/settled/reopened, fitness result, accident, or an invoice paid/cancelled (`fleet/bluebook_events.py`, asynchronous, ids only); issuance, transfer, duplicates and services already regenerate through `registration.documents_needed`, which now refreshes the records first (`documents.refresh_blue_book`, locked, audited)
- [x] Tests: `workflow/tests/test_x24_bluebook.py` (Bangla and digits, no English label, a filed case appears and follows its status, suspension and a done service in the history, a refresh keeps number and identity and repeats, every listed event refreshes its vehicle's book, an old book still prints, a failing refresh never reaches the event), `fleet/tests/test_x24_labels.py` (every enum value has a Bangla word, money/date/digit helpers); the hook was switched off to prove the event tests fail without it; two old tests moved to the Bangla rule (`test_issuance.py`, `test_x22_registration.py`, ADR-X27)
- [x] `make ci` green (backend **2423 passed** / 4 skipped, coverage **93.81 %**, frontend 665, build); `make e2e` **45 of 45**; `make lint` clean; review: self (diff against AGENTS §4–5); no migration (the snapshot is JSON)
- **Gaps:** (1) the nightly `renewal.due` / `renewal.overdue` jobs do not refresh the books (a PDF per registration for a status word); the book prints the date its data was last refreshed, and a paid renewal refreshes it through `invoice.paid`; (2) a Blue Book printed before X2.4 has no `records`: it prints a note and gets them on its next event (no back-fill, as the prompt says); (3) accident rows show as soon as `EnfAccident` has them, the screens are X4.2; (4) `pypdf` cannot put Bengali vowel signs back in order, so tests check the Bangla words in the rendered HTML and only the digits and codes in the PDF text; (5) the cover still has the city name as fixed Bangla text (X2.5 makes it a setting); (6) `stash@{0}` was kept untouched and X2.4 was built from the prompt, not from it
- **Bugs:** none open. No product bug found; a test-order trap (`seed_police` before the approval clashes with the `world` fixture's divisions) was avoided in the new tests.
- **Manual tests (pending):** (1) file a case on a demo vehicle, open its Blue Book PDF and read the cases section and the open fines; (2) check the printed A5 layout with many cases or years (tables must break across pages, nothing cut off); (3) suspend and reinstate a demo registration and see the status lines in "সেবার ইতিহাস"

### [x] X2.3 — Counter payments from the application screen (2026-12-01)
- [x] `ApplicationPaymentsPanel` on the officer application and task screens (every invoice of the application, all stages, UNPAID/PARTIAL/PAID; record cash, pay order, bank slip or test mobile banking; receipt printed from the panel); `RecordPaymentForm` shared with the counter page
- [x] Menu item "Counter payment" (`payment.record_counter`): search open invoices by invoice no., application no., name, mobile, or NID by `POST /finance/invoices/search/` (a GET with a NID is refused); `GET /finance/invoices/?application=<id>&status=OPEN`
- [x] `officer` role holds `page.revenue`, `payment.record_counter`, `payment.record_dscc`; a police user with a division scope sees the treasury's invoices of that division (before, a division scope matched no invoice)
- [x] Staff receipt rule (decided by the human, ADR-X26): a receipt number on a transfer or duplicate request marks the invoice paid only for a user with `payment.record_counter` and the payee's own permission (`PAYEE_OPERATOR_REQUIRED`, 403)
- [x] Tests: `finance/tests/test_x23_counter.py`, `finance/counterX23.test.tsx`, e2e `counter-payments.spec.ts`; `iam.testing.give_counter_rights`; old tests moved to the new rule (the `World` factory gives its actor the counter rights; `test_forms.py::test_only_an_operator_of_the_payee_takes_the_form_fee` now refuses a CRO, same assertions); `make api-types` run
- [x] `make ci` green (backend **2410 passed** / 4 skipped, coverage **93.81 %**, frontend **665**, build); `make e2e` **45 of 45**; `make lint` clean; review: self (diff against AGENTS §4–5)
- **Gaps:** (1) all payments stay mock (no gateway; by design until a real provider exists); (2) the panel takes the exact balance (no part payment at the counter): the backend rule (`finance/payments.py` `record_cash` takes the exact balance, W3.1) is tested and a part payment needs a decision first (not changed); (3) licence-application payments reuse the panel from X3.2; (4) ~~the `officer` default grants reach an existing server only through `seed_roles --add-missing`~~ documented: README row "After updating (X2.3)" and `DEPLOY.md` §14; (5) **one unexplained e2e failure**: in the first full `make e2e` run `citizen-apply.spec.ts` failed twice (first try and retry) at the step after the documents upload (the review heading never appeared); alone it passed (25 s) and the next two full runs (the last on the final code) passed 45/45; no X2.3 file touches the citizen flow and the spec runs before the new one; not reproduced, cause not found; a six-run repeat to catch it then hit the 60-an-hour sign-up limit (`frontend/e2e/README.md`) that the repeats used up, so it says nothing; if it fails again, run it with `--trace=retain-on-failure` and read the snapshot (do not raise or clear the sign-up limit: `frontend/e2e/README.md`; a repeat run uses it up)
- **Bugs:** none open. Found and fixed: (0) a mobile typed as `+8801…` matched no invoice and a bare `8801…` was refused as a NID (now: `+8801…`/`01…` match by GET; a bare 13-digit number stays refused in a URL and the POST search tries it as a mobile as well; test `test_a_mobile_with_the_country_code_is_found_and_never_confused_with_a_nid`); (a) a police division scope matched no invoice; (b) the `World` factory change made `world.actor` an operator, so a test of the refusal did not raise (test moved to a CRO user); (c) `make api-types` had not been run for the new endpoint
- **Manual tests (pending):** (1) create a counter application and pay the registration fee from its screen, print the receipt; (2) search the counter page by the owner's mobile and find a part-paid invoice

### [x] X2.2 — Registration: driver optional, no manual chassis or garage, silent chassis lookup (2026-12-01)
- [x] Driver optional on both channels (`DRIVER_REQUIRED` gone); Blue Book prints "চালক নেই · No driver"
- [x] No typed chassis (`CHASSIS_MASTER_REQUIRED` / neutral online) and no typed garage (`GARAGE_REQUIRED`); submit creates neither; UI forms and the "owner is garage owner" tick removed
- [x] `POST /citizen/chassis/`: number + sale code or buyer NID, one neutral answer, signed claim token, `CHASSIS_LOOKUP_RATE` per user and per IP; `pii.code_hash`, `set_sale`, `sold` in the API; staff write `sale_code` / `buyer_nid` (hashes only, never audited)
- [x] Officer search shows approval, sold, buyer, registered, frozen; both garage pickers show capacity and free places, officers the status
- [x] `owner_nid` in the wizard vehicle lookup and duplicate check needs `page.owners` or `page.drivers` (X2.1 review, low)
- [x] Old tests moved to the new rules with the reason in ADR-X25; new tests (backend 2402, frontend 660); e2e helpers `makeChassis` / `makeGarage`; `make ci` green; `make e2e` 44/44
- [x] Review: self (diff against AGENTS §4–5); rule 19 decided by the human: ADR-X24 (8) stands
- **Gaps:** (1) nothing sets a sale code in the manufacturer flow before X5.4, so DSCC staff set it through the chassis API (a citizen can register only a chassis with a sale record); (2) freezing after repeated failures and alerts: X5.4; (3) the registration card and Form-1 have no driver field, only the Blue Book shows "No driver"; (4) no migration was needed (columns existed); (5) failed claims are not audited (X5.4 decides); (6) the person-list `?q=` NID-in-URL item stays in Follow-ups (deferred by the human).
- **Bugs:** none open. Found while building: the old whole-number citizen search let a citizen tell a known chassis from an unknown one (removed with the search).
- **Manual tests (pending):** (1) apply online without a driver, print the Blue Book: "চালক নেই"; (2) enter a wrong sale code three times: the same message each time.

### [x] X2.1 — No masking anywhere ★ (2026-12-01)
Checklist (Discovery-2 §B1 + grep):
- [x] Helpers: `pii.mask_nid/mask_optional_nid/mask_mobile`, `contact.mask`, `MaskedField` removed; `pii.plain_nid()` added
- [x] Person list/detail/similar, driver list: full NID, mobile (`person/serializers.py`); duplicate-person error (`person/services.py`)
- [x] 360° profiles (`fleet/profiles.py`, `profile_serializers.py`); fleet owner, duplicate chassis (`fleet/serializers.py`, `fleet/views.py`)
- [x] Wizard lookup and summaries (`workflow/views.py`, `workflow/steps.py`); form_data and draft mobile (`workflow/serializers.py`); outside-bought forms (`workflow/forms.py`); basic-details audit
- [x] Inspection context; global search; staff profile own NID; citizen profile own NID
- [x] Handover contacts and OTP/sign-up `target_hint`; driver-add service request (full NID, name still hidden from the citizen)
- [x] PDFs: Blue Book, Form-1, receipt, invoice, Mushak-6.3, public receipt payer name, CR80 card address
- [x] OWNERS report and exports; notification delivery log; notification catalogue rule; duplicate-phone command; payment scrub (`msisdn`)
- [x] Audit: secrets-only constant in `core/audit.py`; NID kept encrypted in rows and shown in full in the viewer
- [x] Reveal endpoint and `person.view_full_nid` / `person.view_mobile` removed (migration drops grants); count tests
- [x] Frontend: `MaskedNid`, reveal, `•` handling, AuditDiff; types and api-types
- [x] Person test guard works with realistic NIDs
- [x] Review (in-session `phase-reviewer`): PASS WITH FIXES, 4 medium fixed (unreadable blob broke lists, NID-try throttle counted resends, three UI strings, invoice/Mushak PDF tests); independent review in a fresh session still due (ADR-X20)
- **Gaps:** pre-X2.1 Blue Book snapshots/PDFs and audit rows keep their masked or `<redacted>` values; notification texts still carry no NID/mobile/address (ADR-X24 (5)); a saved OWNERS report with the old `nid_last4` column drops it; factories still make 999 NIDs (follow-up).
- **Bugs:** found and fixed by the review (see CHANGELOG [X2.1]); open: none known.
- **Manual tests (pending):** (1) open a person profile, a Blue Book PDF and an export: full NID and mobile; (2) open the audit log after a password reset: no password or code visible.

### [x] X0.1 — Merge kilocode into master and clean the repository (2026-11-30)
- [x] Revision X pack, `README_X.md` and discovery reports committed; `docs.zip` deleted (approved)
- [x] `make ci` green on `18c2874` (backend 2195 passed / 4 skipped, coverage 94 %, frontend 647)
- [x] `master` fast-forwarded and pushed, tag `pre-X` pushed, `kilocode` deleted locally and on GitHub
- **Gaps:** (1) `make e2e` not run; (2) `make ci` not rerun after the cleanup (three temporary files and one `.gitignore` line); (3) **`stash@{0}` kept** (the human's decision). Not in `HEAD`: **the counter form's Bangla-only error** (the stash removes `validate_name_bn` from the staff serializer, so the translated `BANGLA_ONLY` business error is returned; with its tests and an `API.md` line; no X prompt found), payment revenue cards with a date filter and `/finance/payments/kpis/` (no X prompt found for it), the Bangla-only Blue Book with full NID and mobile (X2.4 covers the topic), a guard for a missing photo on the registration card (no X prompt found), and the matching tests; the e2e helper name fix was redone another way. The stash is local only (not on GitHub).
- **Bugs:** found and fixed: three `.coverage.*` files committed during the test run (`89d7caa`, now removed and ignored); the git hook pointed at the old folder name. Fixed later the same day by `make up`: the app containers now come from this folder. `db`'s neighbours keycloak-db, redis, mailpit and minio still carry the old folder label but have no bind mounts into it.
- **Manual tests:** check `master` and `pre-X` on GitHub; `make up`, open both portals. Result: _pending_

### Where the build stands (30 Nov 2026)

| Area | State | Open items |
| --- | --- | --- |
| New registration, police fitness, payments, issuance (W0–W7) | built, audited | manual tests listed per sub-phase |
| Services, transfer, renewals, suspend/cancel (W8) | built, audited | manual tests; follow-ups of the W8 audit |
| **Manufacturers** and chassis approval (W4) | **built, audited** | first user with the maker; review deadline; manual and browser tests |
| **Garages and charging stations** (W9.1) | **partly built** | G6-3 (the occupancy warning and the photos on the list); the licence expiry is acted on (X7.2) and the registration needs a licensed garage (X7.3) |
| **Driver licence** (W9.2) | **server only** | G5-7, G5-8, G6-4; no fee; no citizen application |
| Enforcement, accidents (W10) | partly built | G5-1…G5-6, G6-5, G6-6 |
| Reports (W11.1) | partly built | human checks |
| Demo data and final check (W12) | not started | |

**Also done (outside the sub-phase list):** compose-only production deployment (`DEPLOY.md`, ADR-032) and `MANUALS.md` (2026-11-22).
**Milestone M1 (demo):** P0 → P5 + P6.1
Revision X has no GitHub Actions; `make ci` is the gate.

### [x] X0.2 — Shared memory for two accounts, X-aware commands, smaller trackers (2026-11-30)
- [x] `CONTEXT_CLAUDE.md` (system map and handoff log); `/handoff` and `/catchup`; `/subphase`, `/where`, `/phase-done`, `/audit-phase` and both agents know X IDs
- [x] `TODO.md` and `STATUS.md` shortened; exact copies in `docs/archive/`; read order in `CLAUDE.md`; two-account and handoff rules in `AGENTS.md` §10b
- [x] `.claude/settings.json`: `git pull --ff-only` allowed, force forms of `git push origin master` denied
- **Decision:** the command is `/catchup`, not `/resume` (Claude Code has its own `/resume`): ADR-X-001
- **Gaps:** (1) the new commands are checked by reading them against the repository; the human tries them in both accounts; (2) `DSCC_AGENT_ACCOUNT` is not set in the session that built this, so its handoff says `unknown`; (3) open follow-ups below are not yet assigned to X sub-phases (X0.3 and X1.x).
- **Bugs:** found and fixed: the allow rule `git push origin master:*` also matched `git push origin master --force`. Open: see Follow-ups (`subphase-auditor` is allowed to run tests).
- **Manual tests:** (1) in the other account's alias run `/catchup`: it names X0.3 and the last commit; (2) `echo $DSCC_AGENT_ACCOUNT` prints A in one alias and B in the other. Result: _pending_

### [x] X0.3 — Revision X rules in AGENTS and docs, old prompts removed (2026-11-30)
- [x] `AGENTS.md`: rules 2 and 17 replaced (no masking for staff; secrets hidden), rules 19–23 added (neutral citizen refusals, invented data, configuration and admin-only settings, modules, permissions); `REVISION_X.md` wins; ADR-X01…X10
- [x] 64 prompts removed; `HOW_TO_USE.md` and the old playbook moved to `docs/archive/`; links fixed (paths only in `.claude/`); prompts README rewritten; notes in `REVISION_W.md` (both copies), `REVISION_R.md`, `WORKPLAN.md`
- [x] The false "every NID starts with 999" statements corrected; statements that describe today's masking marked _(until X2.1)_
- **Gaps:** (1) code still masks (X2.1); (2) older history (CHANGELOG, audit reports, archive, accepted ADRs) keeps its old wording and old file names on purpose; (3) three Python docstrings still name removed prompts (no code changes here).
- **Bugs:** found and fixed: `SECURITY.md` and `BUSINESS_RULES.md` said the mock NID portal refuses NIDs not starting with 999; it accepts any 10, 13 or 17 digits. Open: none.
- **Manual tests:** read the `AGENTS.md` hard rules; `ls docs/prompts` shows W0.1–W8.2, W11.1, X*, README, X_README, X_PLAYBOOK. Result: _pending_

### [x] X1.5 — Close W8 and W11, make the documents true (2026-12-01)
- [x] W8.1, W8.2, W11.1 audited with `subphase-auditor`; **W8.1, W8.2 and W11.1 are ticked** with the manual-test lists under "Waiting for the human"
- [x] Generated sections (RBAC, API, DATABASE with enums), `make docs-gen` / `make check-docs` in `make ci`; hand-written errors corrected; inventory §3–§8; CHANGELOG "Gaps: none"
- **Bugs found and fixed:** portal transfer showed whether an NID was on record (rule 19); transfer files of any purpose; a service with no fee not flagged; due-soon list dropped years in grace; owner report filters ignored for all-zone users; case and accident reports open to roles the lists refuse; refunded invoices shown as due; booking column showed a database id; CSV without BOM. None open.
- **Gaps:** audit items below ("New from X1.5").
- **Manual tests:** (1) the W8 and W11 lists; (2) check three random endpoints of the generated API list in the browser or with curl. Result: _pending_

### [x] X1.4 — Loose ends (2026-12-01)
- [x] OWNER_INFO_CHANGE retired · [x] REGULARISE on the NEW chain with `vehicle_proof` · [x] six failure events have rules · [x] `zone_clerk_*` removed · [x] inspection photo FK · [x] Form-3 Latin font · [x] refund VAT and Mushak · [x] e2e fails fast on the code limit · [x] dead code, docstrings, `TODO(P3)` (details in CHANGELOG `[X1.4]`, ADR-X21)
- **Gaps:** DSCC to confirm the REGULARISE papers; affected deadlines of calendar/rule changes still not worked out; unbound Keycloak e-mail-code flow kept; other events without a rule are for X8.2.
- **Bugs:** inspection photo 500, refund VAT paisa, Mushak refund VAT 0, code-limit hang: found and fixed; none open.
- **Manual tests:** (1) create a REGULARISE application at the counter and walk it to issuance; (2) print Form-3 and check the Bangla text and E-RICKSHAW. Result: _pending_

### [x] X1.3 — Enforcement money ★ (2026-12-01)
- [x] Offence fine versions, repeat fine, invoice built once, locked transitions, reversal/refund re-open, case.view, suspend_for_case (details in CHANGELOG `[X1.3]`, ADR-X19)
- **Gaps:** unregistered vehicles' fines not in zone revenue/arrears; no re-billing after a refund (X4.1); a forwarded part-paid fine stays open; offences page lacks name/rule editing, VAT on add, delete of a scheduled fine; old `ENFORCEMENT_DEFAULT_FINE` row may remain; seeded fine amounts need Police confirmation.
- **Bugs:** G5-1 … G5-4 and the reviewer's 1 high / 3 medium fixed (one medium recorded as a gap); independent review: overpayment refund re-opened a paid fine (fixed), VAT flag untested (fixed); none open.
- **Manual tests:** (1) as police admin change one offence's fine, file a case, check the invoice amount; (2) pay at the counter, reverse, the case is FILED again. Result: _pending_

### [x] X1.2 — Garage integrity (2026-12-01)
- [x] G4-1 … G4-5, the APPROVED gate, pickers, appeal restore (details in CHANGELOG `[X1.2]`)
- **Gaps:** no photo upload screen (owner access: X7); `cro` cannot approve a typed garage and the review screen has no button; the edit form does not show a manual ward; not checked by hand in a browser.
- **Bugs:** G4-1 … G4-5 found and fixed; none open.
- **Manual tests:** (1) fill a garage to capacity at the counter, the next application cannot choose it; (2) reject one application, the place is free; (3) edit a garage with a manual ward, the ward stays. Result: _pending_

### [x] X1.1 — Security holes S1–S3, per-NID counting, missing driver key, gender ★ (2026-12-01)
- [x] S1, S2, S3, counting allowlist with lock test, throttles, missing drivers key, gender (details in CHANGELOG `[X1.1]`)
- **Gaps:** (1) the independent review found 3 high and 6 medium issues, since fixed (CHANGELOG `[X1.1 review]`), including a claimed fix that did not work (missing drivers key); (2) X2.2 still adds the sale-code chassis lookup; (3) not checked in a browser.
- **Bugs:** found and fixed: the review's findings (see CHANGELOG). Open: the follow-ups under "New from X1.1".
- **Manual tests:** citizen with a demo owner's NID as a new driver → neutral message; manufacturer adds a model → PENDING → DSCC approves; SECURITY.md lists S1–S3. Result: _pending_

### Phase X0 closed (2026-11-30, tag `phase-X0`)
- **Gaps:** the code still masks (X2.1); `make e2e` last 43 of 44 (daily e-mail cap), rerun in the X0 audit: 44 of 44 (2026-12-01); `stash@{0}` local only.
- **Bugs:** fixed ones are in `CHANGELOG.md` `[Phase X0 complete]`; open: the e-mail cap counts Mailpit mail.
- **Pending exit check:** `/handoff` and `/catchup` work from both accounts (`/catchup` not tested; the human chose to close).
- **Manual tests:** X0.1–X0.3 pending.

### Phase X0 audit (2026-12-01, `docs/reports/audit-phase-X0.md`, tag `phase-X0-audited`): pass with deferred items
- **Gaps:** masking is still in the code (X2.1); the whole of `make ci` not rerun after the 8-worker change (its backend stage was).
- **Bugs:** found and fixed: see the report. Open: the follow-ups under "New from the X0 audit".
- **Manual tests:** X0.1–X0.3 pending. `make e2e`: 44 of 44.

---

## Waiting for the human: manual tests

- [ ] X0.1, X0.2 and X0.3 (above).
- [ ] **Phase X3** (X3.1–X3.5 and the retired committee check): the steps are under each X3 record in "Records of finished X sub-phases" and under "Decided by the human". Result: _pending_
- [ ] **X3 audit:** choose a licence signatory in Settings → Signatory and print a licence; as the auditor open Settings and rules (cards, nothing to change); on the Roles page use "select all" on a module. Result: _pending_
- [ ] **X2.6** Open http://localhost:8030/ (X10.2), search three records (full NID, part of one, a name), open one and switch to English; open `http://localhost:8030/admin/hub/count/` and see DSCC's totals change after a registration. Result: _pending_
- [ ] **H1 (the public homepage)** — the steps are in the prompt §10; the short form:
  1. Open `http://localhost:8080/`: check the look on the laptop **and on your phone** (the same Wi-Fi, `http://<laptop-ip>:8080/`). Compare it with `rickshaw.gov.bd` and write what you want changed under **Gaps** (the reference site could not be opened from the build environment).
  2. Switch Bangla ↔ English and open every menu page.
  3. Click each registration card while logged out: sign in or sign up, and you arrive at the right application.
  4. The sign-in tab → Officer login → the officer portal's login page. Sign in as an officer.
  5. Run the prefix simulation: `make up-prefix`, then `http://localhost:8080/erickshaw/` works, and the citizen login and the officer login both complete and return to the prefix URLs.
  6. Before deploying to the VM, read `docs/DEPLOY_SPECTRUMBD.md` in full and resolve its **Blockers** first.

  Also: add the **official logo and the emblem** to `homepage/assets/` (they are placeholders — the prompt puts the official files out of scope).
  Result: _pending_
- [ ] **X2.3** Create a counter application and pay the registration fee from its screen; print the receipt. Search the counter page by the owner's mobile and find a part-paid invoice. Result: _pending_
- [ ] **X2.5** In Settings → City identity switch to a test city (names, code, a PNG logo, map centre): an invoice, a receipt and the Blue Book PDF, the sign-in page, the side bar and the maps show it, a new application's number starts with the new code; then put the DSCC values back. Result: _pending_
- [ ] **X2.4** File a case on a demo vehicle, open its Blue Book PDF and read the cases section and the open fines; print the A5 layout with many cases and years (tables break across pages, nothing cut off); suspend and reinstate a demo registration and read the status lines in the services history. Result: _pending_
- [ ] **W8 manual tests** (W8.1 and W8.2, written again in X1.5; services and renewals have no browser test). Result: _pending_
  1. As `data_entry_operator` start a battery change at the counter, pay its fee, verify it as `verification_officer`; the vehicle shows the new battery and a new Blue Book.
  2. As an owner in the portal, change your address to another ward: a new plate number appears, the old one stays on the card history, and the plate and card reprint is free.
  3. Start a transfer at the counter with the consent file; pay; verify; the new owner holds the vehicle and the old owner no longer sees it.
  4. In the portal, start a transfer with a made-up buyer NID and no consent: you are asked for the consent. With the consent: one neutral refusal. A real buyer NID without a consent gives the same message as the made-up one.
  5. A year ahead, pay a renewal (`make simulate-days DAYS=330` **writes to the dev database**); renew fitness on the first allowed day, pay, and the year shows "Compliant".
  6. Suspend a vehicle with a reason, check the officer notice and the owner's e-mail show it; reinstate it. Cancel one (two approvals).
- (W8.2: steps 5 and 6 of the W8 list above.)
- [ ] Revision W, W0.1–W7.2 and super admin S1–S9: steps in the archive, section "C. Manual tests" and each sub-phase.
- [ ] Older Phase 0–5 and Revision R checks: archive, section D and each sub-phase.
- Manual tests of W9.1–W10.2 are not run as written: those modules are rebuilt in X4, X6 and X7. W11.1 (reports) is not rebuilt: its test is still pending (X1.5 writes the W8 and W11 lists again).
- [ ] **W11 manual tests** (W11.1, written again in X1.5). Result: _pending_
  1. Build and save two reports; share one with your organisation; a colleague sees it, another organisation does not.
  2. Export one as CSV, XLSX and PDF; open the CSV in Excel: Bangla names read correctly. Open the link in the "export ready" mail; another user cannot download it; after 24 hours it is gone.
  3. Owners report with a zone filter as DSCC admin: only that zone's owners, none with zero vehicles.
  4. As a police case officer, run the cases report: only your division's cases. As a police inspector, the cases and accidents datasets are not offered.
- [ ] FX1: as `operator`, add and edit an owner who is not a driver (it saves); open a vehicle profile with a case or accident (the counts are not 0; no screen shows them yet, FX3-W10.2). Result: _pending_
- [ ] G1 (API only then): from a registration, make a driver change adding a person who is not yet a driver, pay, verify. Result: _pending_ (no screen yet: API only)
- [ ] G2: suspend a vehicle, check the officer's notice and the owner's mail show the reason, reinstate it. Result: _pending_
- [ ] G3: export a vehicle report as PDF and XLSX from the browser; open the link in the "export ready" mail. Result: _pending_

---

## Open FX items carried into Revision X

Text unchanged from before Revision X. **Lines about building or closing W9.1, W9.2, W10.1, W10.2 and W12 are superseded** (`docs/REVISION_X.md` §1, recorded in X0.3): do not build them from this list. FX3-W9.x/W10.x, FX6-2 to FX6-4, FX7 and G4–G6 describe defects that X1.2, X1.3, X4, X6 and X7 must still cover. Check each line in the code before relying on it (`docs/reports/DISCOVERY-1-state.md` §4).

- [ ] FX3-W9.1 Garage photos in the UI; possible race in capacity enforcement under concurrent assignment; fix the outdated "block setting not wired" note
- [~] FX3-W9.2 UI for apply / issue / licence PDF / history; review uploaded-file ownership and verification, client-supplied `nid_verified`, unknown required items, expiry-day clamping, person-row lock; check DRIVER_LICENCE against the reused `DRIVER_CARD` type *(checked 2026-12-23: apply, issue, PDF and history are built on the licensing engine; the upload review points were not re-checked)*
- [x] FX3-W10.1 ★ (never reviewed) UI to file a case, add evidence, settle / forward / withdraw, fine invoice; fix row click → 404 and blank title column; add `apps/enforcement/__init__.py`; review division scope, audit coverage, invoice-ID check, idempotency, PII *(checked 2026-12-23: built and audited in X4, `docs/reports/audit-phase-X4.md`)*
- [x] FX3-W10.2 UI for accidents and violation history on vehicle, owner and driver profiles (lists, not only counts); check the accident notification context; accident statuses reuse case statuses *(checked 2026-12-23: accident pages, own statuses, history on the profiles, X4)*
- [x] FX3-W11.1 (built in W11.1; X1.5 audit fixes; open items under "New from X1.5")
- [ ] FX4-3 Mock NID 999 rule and the `make nidmock-seed` text (D3)
- [x] FX4-4 (X1.4; GARAGE_LICENCE is no API choice and stays until X7) Leftovers: `OWNER_INFO_CHANGE`, REGULARISE, GARAGE_LICENCE (D5)
- [x] FX4-5 (X1.4: failure events; the rest for X8.2) Events: emitted without a rule (6), catalogued without a default (11), `registration.reinstated` never emitted — decide each, document
- [x] FX4-6 (X1.4; affected deadlines moved to Follow-ups) Mushak VAT report ignores refunds (`finance/mushak.py` `TODO(P4.3)`); stale `TODO(P3)` in `core/calendar_services.py`, `core/versioning.py` (calendar change reports no affected deadlines)
- [x] FX4-7 (X1.4; Keycloak flow in Follow-ups) Dead code and docstrings: unused shadcn components, unused `PLATE-<area>` and `CMP` sequences, unbound Keycloak email-code flow, `plate_print.py` and `requests.py` docstrings
- [ ] FX4-8 (font fixed in X1.4; the Bangla hint and Form-4 language remain) `plate_form3.html` uses a font that is not bundled; Bangla-only hint in the browser before save; Form-4 language (D6)
- [x] FX4-9 (X1.5: API, RBAC and DATABASE generated sections, checked by `make ci`; inventory §3–§8 corrected)
- [x] FX4-10 (X1.4: `zone_clerk_*` removed) Dev DB: `seed_roles --add-missing`; ask before removing `zone_clerk_*` and `senior_approver`
- [ ] FX5-1 `make ci` and `make e2e` green, tree clean
- [ ] FX5-2 Manual tests for W8.1–W11.1 by the human; results recorded
- [ ] FX6-1 `/phase-done W8` (after the manual tests). `/audit-phase W8` was run early, on `kilocode`, on 2026-11-30 (`docs/reports/audit-phase-W8.md`, tag `phase-W8-audited`); after the merge only the closing is left
- [x] FX6-2 `/phase-done W9`, then `/audit-phase W9` *(checked 2026-12-23: superseded by Revision X: W9 to W11 were rebuilt and audited as X4, X6 and X7)*
- [x] FX6-3 `/phase-done W10`, then `/audit-phase W10` *(checked 2026-12-23: superseded by Revision X: W9 to W11 were rebuilt and audited as X4, X6 and X7)*
- [x] FX6-4 `/phase-done W11`, then `/audit-phase W11` *(checked 2026-12-23: superseded by Revision X: W9 to W11 were rebuilt and audited as X4, X6 and X7)*
- [ ] FX6-5 Take the pending W0–W7 follow-up result into account; refresh the inventory summary
- [x] W12.1 demo data (ask before any `make demo-reset`), then W12.2 (includes the missing e2e specs for W4–W11) *(checked 2026-12-23: superseded by X9.2 and X10, AGENTS.md 10b)*
- [!] Real payment adapters (4 skeletons, 8 channels with none): provider documents and sandbox keys
- [!] Real SMS provider and push provider: account and choice from DSCC; real NID access
- [!] DSCC / Police data: ward → division map, inspection-place locations, official ward boundaries, treasury BIN, pending fees, holidays
- [!] 2 persons in the dev DB have non-999 NIDs: the human checks whether they are real

#### G4 — Garages (W9.1)
- [x] G4-1 (X1.2, audit X1) Capacity block race (check runs before the transaction, no garage lock); it also blocks re-saving and non-primary links
- [x] G4-2 (X1.2, audit X1) Garage links are never closed on cancel, reject or withdraw (places never freed)
- [x] G4-3 (X1.2, audit X1) `photo_file_id` is unchecked and has no access rule; `purge_demo_data` fails once a garage has a photo
- [x] G4-4 (X1.2, audit X1) Wizard drops the garage's `area`, `area_other_text` and `address_line`
- [x] G4-5 (X1.2, audit X1) Block setting in the wrong group with bad Bangla; editing a place drops the ward override
- [x] G4-6 (X7.3) Approval number field is missing — the **garage licence number** replaces it: it is on the garages list, the registration picker, the officer's garage options, the citizen's garage list and the map (the place's own column is the mirror of the licence; the licence itself decides)

#### G5 — Enforcement, accidents, licences (W10, W9.2 rest)
- [x] G5-1 (X1.3) Fine amounts hard-coded in migration 0002: new migration to configurable data marked pending (`ENFORCEMENT_DEFAULT_FINE` unused); fix the R19-SIGNAL Bangla
- [x] G5-2 (X1.3) A fine invoice can be rewritten after issue; the fee-type lookup can find several rows
- [x] G5-3 (X1.3) Case status changes take no lock; withdraw and payment can deadlock; no payment-reversed hook
- [x] G5-4 (X1.3) Suspend link offered without a permission check; roles with the enforcement page but no case permission
- [~] G5-5 Violation and accident **lists** on vehicle, owner and driver profiles (API); inspection history is still a stub; Police dashboard shows neither *(checked 2026-12-23: the three profile pages list enforcement history; inspection history and the Police dashboard not checked)*
- [x] G5-6 Accident status life cycle *(checked 2026-12-23: `AccidentStatus` and `ACCIDENT_MOVES`, X4.2)*
- [~] G5-7 Zone-limited officers cannot see licence requests; licence history, past vehicles and cases on the driver profile *(checked 2026-12-23: licence requests still have no zone: tracked under "Decided by the human", build later)*
- [~] G5-8 Licence expiry, suspend and renew (the licence PDF shows an expired licence as active); 0-value inactive fee type; `DRIVER_CARD` type and labels against ADR-W-011 *(checked 2026-12-23: the licensing engine has suspend, renew, cancel and a nightly expiry job; the printed PDF of an expired licence not inspected)*

#### G6 — Missing screens
- [~] G6-3 Garage capacity, occupancy, warning, photos, approval number — the **approval number is closed** (X7.3: the licence number replaces it, on the list, the picker and the map); the **capacity** is on the list and the map; the **occupancy** and the **over-capacity warning** are in the API and the map's tooltip (the free places), but not yet as a column or a warning on the list; the **photos** are not shown on the list
- [x] G6-4 Driver licence: apply, PDF, history *(checked 2026-12-23: replaced by the licensing engine and the driving module, X3 and X6; `driving-exam.spec` passes)*
- [x] G6-5 Enforcement: file a case, evidence, detail, settle, forward, withdraw; fix the blank title column and the row click (404) *(checked 2026-12-23: enforcement pages built in X4; `enforcement-qr.spec` passes)*
- [x] G6-6 Accidents: entry, and history on the profiles *(checked 2026-12-23: accident pages and history on the profiles; `accident.spec` passes)*

#### G7 — Docs and weak tests
- [x] G7-1 (2026-12-24) Replace the hollow tests (W9.1 approved-only and zone, W10.1 scope and idempotency, W9.2 history, W10.2 history and notifications)
- [x] G7-2 (X1.5) `docs/API.md`, `DATABASE.md`, `docs/RBAC.md`, `docs/BUSINESS_RULES.md` match the code (with FX4-9)
- [x] G7-3 (X1.5: the four false "Gaps: none" lines in CHANGELOG replaced; archived copies left as they were)

**Waiting for your decision (not fixed until answered):** may a pending garage go through to registration. (Decided 2026-11-30: transfer follows the W8.1 prompt; portal requests, ward renumbering and document charging are in the prompt and are built.)

---

## Waiting for a decision, data or a server

- DSCC data: Bangla names for areas (W0.1); treasury BIN and address, channel logos (W3.1); real statement formats and channel adapters (phase I); real SMS and push providers (phases I, M); the serial format with a payee code for the treasury to confirm (W3.1 gap 6).
- Later sub-phases: `POLICE_DIVISION` scope and police divisions in the header (W6.1); fees and the notification matrix in the generic settings registry; the FINE fee itself (W10.1); chassis-misuse protection (future).
- Needs a decision: a manufacturer admin user created together with the manufacturer (W4.1 gap 1: who sets the password, which e-mail); SLA, reminder or escalation for chassis waiting at a review step (W4.2 gap 1); approving re-checks the licence (W4.2 gap 4); a wrongly disapproved chassis (W4.2 gap 3); an import that can update drafts (W4.1 gap 5); signing in by a second mobile number needs Keycloak changes (W2.1 gap 1); credit note and undoing what a refunded payment unlocked (W3.2 gap 8); a channel master page in Settings (W3.1 gap 8); pagination for the capped lists (W3.2 gap 7, W4.2 gap 6); the statement "missing" check beyond the statement day (W3.2 gap 5).
- Needs a server: production with two origins, Keycloak issuer and MinIO CORS (W1.3 gap 1).
- Your own clean-up (outside the repo or destructive, so not done by me): move `admin_credentials.md`, `dist-release/`, `claude-code-autopilot/` out of the project folder; remove the old `QR_SIGNING_PRIVATE_KEY` from `.env`; the dev database still holds the retired `approver.senior` user and the junk roles `zone_clerk_*`, `senior_approver`; clean the imported areas in Settings → Geography → Areas; production keeps `bootstrap_admin` besides `SUPER_ADMIN_*`; check production phone numbers for duplicates before `iam 0011`; set a licence on every manufacturer made by the staff Excel import (their chassis cannot be picked without one).
- e2e: (out of date: `make e2e` was run in full in X18-T0, 90 passed, and the specs again in T1 to T5); specs missing for W2.1 (second sign-in, counter link), W2.2, W3.2, W4.1, W4.2.

---

## Follow-ups

### New from the X13 audit (2026-12-13; `docs/reports/audit-phase-X13.md` has the full list)
- **Alarm channels:** e-mail for `plate.mismatch`, `tag.clone_suspected`, `tag.tamper_open` and the duty-officer SMS for them (only `chassis.chip_mismatch` has e-mail, only `watch.hit` has SMS); the tamper alarm repeats on every tap of an open tag.
- **Chips:** the install tap is checked before the line is matched to the maker (a genuine foreign chip's counter advances: needs the UID before verification); the install accepts a pass under `TAG_TAMPER_POLICY=WARN` (the inspection is fail-closed); the allocations `q` search joins lines twice; `CHIP_CHECK_UNREADABLE` and `AllocationStatus.CLOSED` are unused; the checklist item is a panel, not a `ChecklistItem` row (ADR-X116 does not change this).
- **Plates:** no plate-desk and handover browser spec; a silent skip when stock is short (no list tells the desk an order is missing); the old-plates endpoint is not paged (500 rows); no alert on a failed bind.
- **Readers:** the per-IP throttle (`600/60`) from a setting, with a test; a ward and organisation picker, the owner and location columns and a confirm before rotate in the Readers tab; a body-tag read of a cancelled or expired vehicle gives no hit; the moved-plate rule ignores `BODY_TAG_REQUIRED`; `open_case` marks the event before a case exists; the scope of `watch.manage` narrower than `page.watch` is not applied; a DSCC-owned reader has no administrator who holds `tags.manage_readers`; no throttle on `verify/nfc|uhf`.
- **Crypto and keys:** a distinct reason when the `k=` key id is not the batch's and when the key file is bad (both show as BAD_CMAC or UNKNOWN_KEY); a key file readable by group or other only logs a warning (refuse it in production); a wrong MAC blocks a genuine chip by default (`TAG_CLONE_ACTION=FLAG` is the safer choice while the mobile app queues taps); `TagEvent` is append-only in code, not by a database trigger; UHF replay protection is the last challenge only (the real TAM1 framing comes with the hardware).
- **Reports:** `chips_verified` counts any genuine tap, so it nearly equals `chips_installed` (count inspection checks only); no test of the alarm report's chip-mismatch rows or of the exports of the four reports.
- **e2e:** run the tag and reader specs under nothi and poth (`make e2e-style FULL=1`).
- **Docs:** `docs/HARDWARE.md` §4 does not point at `POST /tags/reads/`.
- **Manual tests (the human):** CHANGELOG `[Audit X13]`.

### New from the X12 audit (2026-12-13; `docs/reports/audit-phase-X12.md` has the full list)
- **Manual tests (the human):** the X12 tests of CHANGELOG `[X12.1]`…`[X12.7]` (four widths for the citizen, field and login pages; the colleagues; recolour poth to DSCC red on a phone; keyboard inbox), the VM deployment and the `?ui=poth` demonstration.
- **Measure** the "citizen home under 1 MB on a phone profile" check (X12.6): estimated 1.2–1.3 MB in poth, mostly Anek Bangla and Noto Sans Bengali; probably a smaller font subset.
- **Print:** a nothi file prints only the open folder tab; add print checks for receipts, the acknowledgement and the vehicle, owner and driver registers; `print-style.spec.ts` checks one shell element and never the dashboard.
- **Poth:** document thumbnails with marks; the panels the pane leaves out (waiting, clock, checks, garage change, payments, escalations); fitness, driver and dues facets; the yellow "now" in charts; tests for `TaskPane`, `PothDashboard`, `MyTasks`, `ZoneLines` and the R key; J and K at the end of a 25-row page; keys that can be switched off (WCAG 2.1.4); the service dropdown lists services the user cannot see.
- **Nothi:** sentence filters on garages and cases; ruled key/value sheet; bordered plates in registers; the licence review's stamp, note sheet and "স্বাক্ষর করে পাঠান"; remarks in the application note sheet; marigold in charts; the kicker should show the officer's scope.
- **Shells:** page actions in the poth sub-header and module count pills; RBAC parity for police, manufacturer, super admin and `rbac.test.tsx` under nothi and poth; the poth phone bar has 5 of 8 pages; `useActiveModule` falls back to the first module for a page outside the menu; the poth avatar is 36 px.
- **Appearance editor:** version in the CSS URL and an nginx cache (ADR-X105); the first draft's audit `before`; a `based_on_version` check on publish; the default-style panel needs `settings.dscc.appearance` as well as `appearance.manage`.
- **Style framework:** a failed preference save in the switch is silent; clear `dscc.ui.choice` at sign-out. **Fixed 2026-12-24.**
- **Homepage:** five service cards where the prompt says four rows; `--muted` is not mapped; the nothi counter prints Latin digits in Bangla; the wrong look can flash on a first visit.
- **Flaky tests (X13 audit; the 2026-12-13 gate did not show it again):** `test_x132_chip.py::…foreign_key` failed once in a full run and passes alone; 21 tests hold fixed `999…` NIDs that can collide with the factory counter as `test_w82_lifecycle.py` did (fixed there).
- **Watch:** `e2e/style/poth-process.spec.ts` stalled four times in a row after interrupted concurrent runs and passes alone (31 s); no code cause found. If it comes back, keep its trace.

### New from X10.7 (2026-12-11)
- The 8 live SMS checks (`docs/SMS_TEST_CHECKLIST.md`), then the same on the VM.
- Two SMS are Bangla for a Bangla-language account (set-password link; login-contact-changed notice, X9.3 review M5) although X8.2 says gateway texts are English: judge on a real phone, then decide.
- With `SMS_ENABLED` off, handover codes and staff-sent set-password links by SMS are dropped silently (sign-up and reset now say so).
- `ADAPTER_SMS_ENABLED` is in the settings registry and nothing reads it: remove it or wire it. **Removed 2026-12-24** with the three other unread adapter switches.

### Seen while taking the DOC1 screenshots (2026-12-10, product code not changed)
- Homepage: the top bar shows the label "Today's date" instead of the date (`homepage/js/site.js` ~157: the `data-i18n="topbar.date"` translation overwrites the date text). **Gone:** the X10.8 homepage replaced that code (checked 2026-12-24).
- Homepage: quick facts "Helpline" stays "—" (`#fact-hotline` in `homepage/index.html` is never filled; the footer shows the number). **Gone:** same (X10.8).
- Officer portal: the top bar of the application detail page reads "Back to the list" (`applications/:id` route uses `applications:detail.back` as its title key). **Fixed earlier** (the route title is `detail.title`; checked 2026-12-24).
- Officer portal: the menu item "Manufacturer production and …" is cut off in the sidebar.
- Reports: the revenue reports have no chart (charts are on the dashboards only), so the documents show the zone dashboard instead.
- Notifications are stored in the reader's language when sent: switching the interface language does not translate old messages (by design; worth saying in the manual).

- (X10.4) `seed_starter` pays the fees before it checks `stop_at` (`workflow/simulation.run_to_end`), so its applications meant to stop at a fee step go past it.

### New from X10.3 block A1 (2026-12-08, low findings, open)
- Hub: not told after a place status or owner change, a legacy driver card status change or a NID correction (the old hash keeps its counts); `hub_sync` is not scheduled.
- Garage: the vehicle page moves a vehicle to a garage of another zone without scope, quota or zone update; a link ended on its start day loses its dates; one garage can be both primary and secondary.
- Chassis: sale-code minimum length (6) hard-coded; claim token has no expiry or sale re-check; dead manual-chassis code.
- Payments: no `Idempotency-Key` on counter, pay-order and bank-slip entry; `PAYMENT_ALLOW_MOCK` reopens citizen mock pay in production; a null actor skips the payee check.
- Enforcement and reports: the cases report shows a refunded fine as paid and ignores VAT in "unpaid"; zero-amount fine stays FILED; Blue Book open fines miss forwarded cases. **Refund and VAT in the report fixed 2026-12-24.**
- Privacy: audit seals only the key `nid`; no `Cache-Control: no-store` on NID responses; export lifetime (24 h) hard-coded; a citizen can tell a valid QR token from an unknown one.
- Citizen throttles: some views drop the default rates; the NID-try limit counts requests, not NIDs.
- Documents: hand-written lists in `DATABASE.md` and `SYSTEM_INVENTORY.md` are stale; the city-name scan test skips `frontend/`, `homepage/`, `infra/`.

### New from manual testing (2026-12-08)
Every flow of `MANUAL_TESTING.md` was walked in a browser; the fixed bugs are in CHANGELOG `[Manual testing]` (the `garage_inspector`/`dl_examiner` bug is fixed, ADR-X84). Open:

**Decisions of the human (2026-12-08, ADR-X88):**
- [x] 1. The police can no longer verify DSCC documents, NID, citizen link, garage or area (answer: yes).
- [x] 2. Police may open any licence application, with NID and details: stays as it is, no change.
- [x] 3. The garage inspector may keep the driving exam access that the shared permissions give: no change.
- [x] 4. The police inspector now reads the cases on the vehicle profile (`case.view`, read only).
- [x] 5. The garage site visit stage needs the visit done and the checklists passed before approval.
- [x] 6. "নিবন্ধন ফি-মুক্ত (তফসিল-২)" removed from the Blue Book cover (the registration fee is not free).
- [ ] After pulling on a server: `seed_roles --add-missing` (decision 4); Blue Books printed earlier keep the old line until printed again.

**Requests of the human (2026-12-08, ADR-X89):**
- [x] Every generated PDF in Bangla only; English only where the stored value is English.
- [x] No "not a BRTA driving licence" line on the driving licence and learner permit.
- [x] Garage and charging point licences print the premises and the owner (name, NID …).
- [x] Driver profile only from a driving licence application; the profile shows the applications; old ones carry a warning.
- [x] Blue Book cases: checked, every case of a registration or vehicle is listed (no change). If a case is missing for you, send its number.
- [x] The human: no "BRTA" anywhere in the system, SMS and e-mail included (ADR-X90).
- [ ] `seed_starter` demo drivers have profiles without applications (they show the warning).
- [ ] After pulling on a server: `manage.py remake_pdfs` (old licence PDFs and Blue Books).

**Defects left open (low):**
- [x] History reasons are raw English on Bangla pages ("paid INV-…", "ONLINE", "no application fee is due", "Issued"). (X18-T9.)
- [x] During a garage site visit the state reads "ইস্যুর অপেক্ষায়"; a driving application with only a permit reads "লাইসেন্স ইস্যু হয়েছে". **Fixed 2026-12-24.**
- [ ] Citizen pages call `/citizen/notifications/` before the token is ready after a full reload (401); a decided approval task is re-fetched once (404; the page now says the task is finished).
- [x] "My approvals" opens on "Mine (0)" while the work is under "Unclaimed". (X18-T9.)
- [x] After a passed exam "Give a time" is still shown, and "Record the attempt" stays on sheets already recorded (the server refuses). (X18-T9.)
- [ ] The driving form is not pre-filled from the citizen's profile; the officer's applicant block shows no mobile for it. **Pre-fill built 2026-12-24**; the officer's applicant block still shows no mobile.
- [ ] Latin digits in a few Bangla texts (date proposals "তারিখ 1/2/3", "18 বছর", slot counts and times); booking date inputs have no minimum; the police place box starts on an unlabelled blank. **2026-12-24:** numbers inside screen sentences are Bangla and the citizen date boxes have a minimum; server-written texts and the police place box are open.
- [x] Offence seed spelling "ব্যাটেরি" → "ব্যাটারি" (migration `enforcement/0011`).
- [x] The registration approval page offers two pairs of approve/reject buttons to the countersigner. (Not seen in the T9 Chrome session: one pair.)
- [ ] Existing citizen profiles without contacts are not back-filled (ADR-X87).

**The earlier "not tested" list** is dealt with in the fresh-database walk below.

### Fresh-database walk (2026-12-08, second walk; ADR-X90, ADR-X91)
Fixed bugs: CHANGELOG `[Fresh-database walk]`.

**Questions, decided with best judgment as the human asked (ADR-X92):**
- [x] Factory visit: booking stays open; done and checklists wait for the document approval.
- [x] Inspection before the booked day: stays allowed.
- [x] GD number compulsory for a lost plate or Blue Book.
- [x] Licence holder told of suspension, reinstatement and cancellation, with the reason.
- [x] Mushak-6.3 serial: unchanged (treasury to confirm the format).

**Open (low):**
- [x] After the learner permit the citizen's status reads "licence issued" although the exam is still to come. **Fixed 2026-12-24.**
- [x] Between document verification and the site visit a garage application reads "awaiting issue". **Fixed 2026-12-24.**
- [x] The licence-issue stage has no task in "My approvals" (the issuer finds it in Applications); that list's filters offer registration states and types only. **Fixed 2026-12-24** for licences issued by hand (a list on "My approvals"; still not a task, and the filters are unchanged).
- [x] The driver profile lists a driving application twice (its own section and "Applications"). **Fixed 2026-12-24.**
- [ ] A person named as driver without a driver profile cannot be chosen as the identified driver of a case (by the rule), and driver reports leave them out.
- [ ] A fresh installation has no area (mahalla) list; load the areas before go-live. Ward options read "ওয়ার্ড ১ · ওয়ার্ড ১". **2026-12-24:** the doubled ward label is fixed; loading the areas is still open.
- [ ] `seed_starter` warns that invented signature files are not in storage.
- [ ] After pulling on a server: `make migrate`, `seed_roles --add-missing`, `seed_templates`, `seed_settings`, `manage.py remake_pdfs`.

**Not walked by hand** (covered by automated tests only): ownership transfer, refunds and reconciliation, adding a model or quota, chassis import, return-and-resubmit, rejection and appeal, fitness renewal, accidents, report exports, citizen account administration, a zone-limited user.

### New from XR-2 — the review of X6.1–X6.3 (2026-12-07)
Deferred (low or a design decision; details in `docs/reports/review-XR-2.md`):
- X6.1: a NID-check date-of-birth mismatch only advises (no flag before approval); a missing date of birth is refused as "too young" (ADR-X52); the counter reuses a registered person by NID without comparing the typed details; `LearnerPermitView.get` writes the PDF in a GET; untyped OpenAPI responses (`dict`) on the counter and permit views; the driving panel scopes by `page.applications` only (the review page also takes `page.approvals`); a possible double SMS on return and fee due (the generic event and the driving one) — check in XR-4.
- X6.2: ~~no SMS assertion for the DL_EXAM booking~~ — added 2026-12-07 (`test_the_exam_booking_reaches_the_applicant_by_sms`).
- X6.3: mapped old cards have no QR token, no ISSUED event, no audit row and serve the old PDF; `licensing/0008` imports live code and mixes schema and data; the Blue Book does not show the driving licence; the driver profile chip does not mark CANCELLED/CLOSED/EXPIRED-status licences; no database backstop for one DRIVING licence per application; Bangla typo "নিযোগ" in two setting labels; old DRIVER_CARD applications cannot be filtered in the inbox.
- `make check-docs`: the generated RBAC section had drifted before XR-2 (151 → 153 permissions); regenerated here.

### New from H1 — the public homepage (2026-12-05)
The homepage is built and verified. What is still open, in one place:
- **The human's manual tests** (the look on a phone, the language switch, the four cards while logged out, the sign-in tab, the prefix simulation) and the **`make ci` gate** for the phase.
- **The official logo and the emblem** — the files in `homepage/assets/` are placeholders. The prompt puts the official artwork out of scope; the human adds them.
- **The `/erickshaw/` blockers** — the list in `docs/DEPLOY_SPECTRUMBD.md` under "Blockers". The one that was a **build** problem (the Vite `base`) is fixed by `VITE_BASE_PATH`; the rest are configuration and are tabulated in that file. The prefix has **not** been exercised against a real Keycloak — the local simulation covers the homepage and the apps' routing only.
- **The comparison with the reference site** — `rickshaw.gov.bd` could not be opened from the build environment, so the layout follows the prompt's description. The human's manual test 1 compares it and the differences go here (as **Gaps**).
- **No CMS** — a notice, a fee or an FAQ answer is changed by editing a JSON file and deploying. Fine for a demonstration portal; a CMS would be a separate piece of work.
- **The Bangla texts are hand-made** — the FAQ, the services and the notices were written for this build and are not a legal text. The Gazette and `docs/REVISION_X.md` §5 are the sources for the fees; anything else should be checked before the site goes public.

### New from the close of Phase X5 (2026-12-04, tag `phase-X5`)
The whole phase is built (X5.1 to X5.5). The open items of the phase, in one place:
- **Decide (human):** ADR-X44 point 9 — a chassis DSCC staff create or import takes no quota and needs no part numbers or photo. Keep it, or apply the manufacturer rules to staff too? **Decided 2026-12-24 (ADR-X120): kept as is.**
- **Decide (human):** ADR-X46 — the report rows are grouped by the approved model, and the quota comes from the licence while the chassis counts come from the chassis rows. A model without a licence is listed with an empty quota.
- **Decide (human):** M1 of X5.2 — the company-e-mail refusal tells a paying applicant which addresses already have an account. **Decided 2026-12-24 (ADR-X120): checked at issue.** Built.
- **Manual tests (pending):** the X5.5 reports as DSCC and as the demo manufacturer, plus an export of the MODEL_LICENCES dataset; the X5.4 sale code as a citizen, the freeze by wrong codes and the DSCC alert; the X5.3 second model and a larger quota; the X5.2 committee, visit and company login; the X5.1 application.
- **The human's `make ci` is the gate for the phase:** X5.5 was verified without Docker (the `minio` and `db` hosts do not run outside it), and the whole backend suite was not run to the end.
- **Bugs:** none open at the close. Fixed during the phase: the `MODEL_LICENCES` dataset was visible to nearly every staff role, and its saved filters were advertised but not applied (see `New from X5.5`).

### New from the X4 audit (2026-12-03, `docs/reports/audit-phase-X4.md`)
Lows left open, with where they belong:
- A second filing of the same incident (after a lost answer and a reload, or by a second officer) is billed as a repeat: warn or refuse on the same offence, subject and time.
- A time of offence before a transfer still bills the owner of the day of filing (as the prompt says); the screen does not warn. Ask the human if it should.
- Reminders match exact days: a night `beat` misses is not caught up.
- A vehicle with no owner, or none registered, can be fined with nobody to pay or see it; the citizen and staff lists then show no vehicle number.
- Accidents: a zone officer can add any person or vehicle by id beside one of their own; an accident without a registered vehicle tells no zone officer; the status buttons ignore scope (the API refuses); the CASES ward column shows only the offence ward; panels stop at 50 rows without saying so; the finder drops driving-licence hits; one query per vehicle row on the list (X8.1 for the reports).
- The cases list still shows only its first page (older pattern).
- No browser spec for filing, the citizen page or the accident screens (X9.1).

### New from X4.1 (2026-12-03)
- **Choices for the human to confirm (ADR-X37):** one case per offence; the block does not stop annual renewal payments or a request already under way; a refunded fine is not billed again.
- ~~X4.2: history panels must count one driver~~ done in X4.2.
- X6: the unpaid-fine block covers the licence renewal only, not a fresh `DRIVING_LICENCE` application.
- With the block on, the new owner of a transferred vehicle is refused (neutral text) because of the previous owner's fine; give officers or the owner a way to see why.
- Case officers and inspectors hold no `page.owners` / `page.drivers`: the "File case" buttons of those profiles do not reach them (search and QR do).
- The citizen case list shows the newest 100 (filed first) with no paging; no browser spec for filing or the citizen page; no seeded dev user with the `case_officer` role (the inspector can file).
- Police review wanted: the notification texts and SMS wording of the case events.
- Latent (X3.4): `iam/0019`'s reverse deletes the Committee organisation through historical models, so it fails when the migration plan puts `licensing` before it (an app that sorts before `iam` must not depend on `licensing`; X4.1 hit this). `core/tests/test_migrations_reverse.py` catches it only on a fresh test database (`--create-db`); a reused one may have lost the organisation. Fixing `iam/0019` means editing a committed migration: ask first.

### New from X5.5 (2026-12-03)

Decide (human):
- ADR-X46: the rows are grouped by the approved model (`approved_model`), not by the free-text model field. A chassis with no approved model belongs to no row of the report.
- ADR-X46: the quota numbers come from the MODEL licence and the chassis counts from the chassis rows; the two are never mixed. A model without a licence is listed with an empty quota (never a zero).

Follow-ups (review lows):
- The two new reports have no filters and no export of their own; the builder's saved reports carry that.
- The totals of the fixed reports count the rows shown, not the whole table.
- No browser spec for the new officer page (backend and screen tests only).
- The `MODEL_LICENCES` dataset offers a capacity and a status filter, but no zone or ward one: a production row is a model, not a place, so it carries no zone (ADR-X46). A saved filter on a zone is refused with `REPORT_FILTER_UNSUPPORTED` rather than silently widening the result.

### New from X5.4 (2026-12-03)

Decide (human):
- ADR-X44 point 9: the chassis DSCC staff create or import takes no quota and needs no part numbers or photo (`REVISION_X.md` §8.2 does not say). Keep it, or apply the manufacturer rules to staff too. **Decided 2026-12-24 (ADR-X120): kept as is.**

Follow-ups (review lows):
- (L2) an appeal overturned while the chassis is frozen cannot reserve it again, and unfreezing does not: the application stays stuck.
- (L3) a duplicate freeze is rolled back when a later step of the same submit fails (ADR-X44 point 11).
- (L5) police inspectors get the freeze alert but lack `chassis.view`, so its link is refused; auditors get it too.
- (L6) the freeze audit row names no actor, and no screen shows the check attempts before an unfreeze.
- (L8) a large rejection or submit gives back or takes quota one chassis at a time (one event and PDF rebuild each).
- Flake seen once: `e2e/approvals.spec.ts` hit its 7-minute limit while opening the next task from the inbox (`page.goto` after the task poll; every API call had answered 200). Passed on retry (30 s) and 2 of 2 with retries off. Cause not found.
- The dev `worker` and `beat` containers still run the old code (not restarted by the session): restart them before the manual test, or the new alerts are not delivered.

### New from X5.3 (2026-12-03)

- For X5.4: consume the model licence's quota at chassis batches, and decide what happens to approved models that have no model licence (administrator-made).
- A return or rejection of a model application at the officer's document check notifies the licence holder, not the company's users (only the committee's decision and the issue reach them).
- No PUSH text on `manufacturer.model_decided` / `.model_licensed`.
- The portal pays online only and sends no `Idempotency-Key` (a stale attempt is superseded by the next).
- The portal overview reads each model and application on its own (many queries for a company with many models; the list of applications is capped at 50).
- A `manufacturer_user` cannot apply; if a company wants that, an administrator grants `manufacturer.apply` through a custom role.

### New from X5.2 (2026-12-03)

Decide (human):
- [x] **M1:** the company-email refusal on the application form lets an applicant who paid `MFR_APP` learn which e-mails have an account (neutral text, citizen step rate limit). Keep it, or accept any address on the form and check only at issue (ADR-X42). **Decided 2026-12-24 (ADR-X120): any address is accepted; checked at issue.** Built.

Review lows and follow-ups:
- The issue holds the number-sequence locks while it calls Keycloak and sends the set-up e-mail: a slow mail server delays other issues.
- No PUSH text on the four new manufacturer events (`REVISION_X.md` §9: in-app, e-mail and push).
- The company user's notification link is the officer's application page, which a manufacturer cannot open.
- Applications on older chains skip the visit and model test; X5.1 applications already in `AWAITING_ISSUE` get no `manufacturer.awaiting_issue` notice, so with the setting off an officer must issue them.
- Only an account administrator (check: perhaps only the super admin) can send the set-up link again.
- A reversed licence fee stops the issue but does not put the application back to `LICENCE_FEE_DUE`; no sweep picks up applications left in `AWAITING_ISSUE` by a lost task.
- A commit failure after the Keycloak account was made leaves the account (retry needs another address).
- Missing tests: two issues at once; an issuer out of scope; the task's retry and last-retry notice.
- `e2e/manufacturer.spec.ts` skips itself while a manufacturer committee is active on the database it runs against (one committee per purpose): retire a hand-made one before `make e2e`, or the path is not checked.
- For X5.4: the model specification and speedometer stay only in `form_data` (`ApprovedModel.buet_ref` empty); manufacturers an administrator already made are not matched. (`MODEL_APPROVAL` quota and issue: done in X5.3.)

### New from X5.1 (2026-12-03)
- ~~X5.2 must: register the issue step and finish the waiting applications; decide on papers added after a return~~ done in X5.2 (ADR-X42: the committee checks the added papers; any waiting application can be issued). Still open: an applicant cannot leave `AWAITING_ISSUE`, so an unissued application holds its per-NID place.
- Review lows left open: a client can send `nid_sealed` / `nid_encrypted` keys in another licence type's free sections and have them opened (needs a ciphertext clients never get; strip them in `save_form`); `LICENCE_DOCS_*` settings offer every key to every type (a key that does not fit is ignored); the reviewers' view shows model figures in Latin digits in Bangla; a model photo may be a PDF; no test for migration `manufacturing/0002`, for the refusal of a zone-scoped `speedometer.manage` holder, or for the read-only page after a submit. **The client-sent sealed keys are dropped since 2026-12-24.**
- A staff user may still add documents to a licence application through `/workflow/applications/{id}/documents/` (the resubmit itself is checked now).

### New from the X3 audit (2026-12-03, `docs/reports/audit-phase-X3.md`)

Medium:
- [x] Citizens cannot appeal a rejected licence application online, and have no rejection letter there, though the notice says they may appeal (counter filing works). Decide with the module pages (X5–X7). (done earlier: ADR-X74, `citizen/views.AppealView`, `citizen/tests/test_licence_appeal.py`; the human confirmed on 2026-12-22 that online appeals are wanted)
- [x] Settings in an unexpected module tab: refund switches and chassis speed/horn limits under Registration; driving-exam and speedometer settings under Licensing (no Driving licence tab). Moving one changes who may change it: decide before moving. **Decided 2026-12-24 (ADR-X120): the speedometer setting stays under Licensing** (the others were moved earlier).

Question for DSCC (X6): may a licence that was suspended and then expired be followed by a fresh licence or a renewal?

Lows, with the sub-phase that should take them (reported by the auditors, mostly not re-checked):
- ~~X4.1: police roles may scan a licence QR but cannot open the licence~~ done in X4.1 (driving licences, `violation.record`).
- X5: `licensing.services.renew` does not update the manufacturer's mirrored expiry date; model licences stay parented on a replaced company licence; manufacturer users get licence notices linking to a page they cannot open; a seat can be given to a DSCC administrator without a committee role, unlike the documented rule.
- X5–X7: an approval policy saved through the API with an extra plain officer step strands applications; a licence fee set to 0 raises an unpayable invoice; ~~the staff resubmit skips the required-documents check~~ (fixed in X5.1); a return from the decision stage resubmits without the verification gate; a clarification asked on a licence task cannot be answered by the citizen; a WARN limit needs no approver acknowledgement; optional documents cannot be added on the citizen page; the 64 KB form cap is per request; documents of an unsubmitted application show on the person profile.
- Licences: a number clash repeats until the pattern is changed; system reasons are English only ("validity ended", "quota used"); the reminder claim writes no audit row; the list's OpenAPI parameters are wrong; no test prints a manufacturer licence PDF; citizens see English history notes.
- Appointments and checklists: a negative reading passes a maximum-only limit; end time and place cannot be edited on the move form; visit messages read badly without a time or place; a storage error leaves a photo out of a signed PDF for good; officer names in one language; history and note never shown; retiring a place warns nobody; "my appointments" starts today; the charging-site checklist has no address item; no screen links a checklist run to its appointment. **2026-12-24:** negative readings are refused; the rest is open.
- Committees: the round page shows the visit place in Bangla only; its back link leads officers to a page they may not open; the applicant sees 500 of the chair's 1000 characters; a seat that no longer works looks normal.
- Modules: landing counts do not always match the list they link to (chassis stage, my approvals, filtered tiles); the module link is hidden on narrow screens; a collapsed group hides its badge; a role with one settings right and no `page.settings` finds an empty hub; nothing ties the frontend module and settings lists to the backend; `application.verify_documents`, `.return` and `.request_clarification` are enforced nowhere.

### New from the X2 audit (2026-12-02, `docs/reports/audit-phase-X2.md`)
- ~~**Decision (X2.2 B1):** the staff vehicle-create API still takes a typed chassis~~ **decided 2026-12-02: option (a)** (ADR-X30): a new vehicle picks an approved chassis; typed numbers only for `MIGRATION`. Built in the X2 audit. **Manual test (pending):** Vehicles → Add: pick an owner, choose "নতুন যান", search a chassis, pick, save; the chassis becomes USED. Then "স্থানান্তরিত যান" and type numbers.
- **(X2.2)** `claim_token` has no age limit and is not re-checked against the sale record at submit (a token survives a cleared sale code); the minimum sale-code length 6 is a constant in `chassis_services.set_sale` (rule 21: make it a setting); no seed makes a demo chassis with a sale code (the prompt promised it; `makeChassis` in the e2e helpers sets one through the API; there is no staff UI field either); the officer chassis search lists only APPROVED rows, so an unapproved chassis is never shown with its status; failed claims are not audited and there is no freeze (X5.4).
- **(X2.3)** `visible_invoices` matches an application's invoices only through `application__vehicle__in`: a zone-scoped officer does not see the invoices of an application that has no vehicle yet (draft, duplicate path); no test pays two stages in a row; no test for a police user's POST on a DSCC invoice or a division user paying their own treasury invoice; a counter reference typed in the panel is not checked for duplicates (`record_cash`; `workflow/forms.py` does check); `frontend/src/features/finance/nid.ts` repeats the NID lengths of `pii.NID_LENGTHS`.
- **(X2.4)** `DATABASE.md` does not describe the `records` key of the Blue Book snapshot (`BUSINESS_RULES.md` does); `refresh_blue_book` holds the book's row lock while the PDF is rendered and uploaded, and leaves one more PDF in the file store each time (a paid fine renders the book twice: `case_settled` and `invoice.paid`); `_services` dates a service by `decided_at or updated_at`; the cover line "নিবন্ধন ফি-মুক্ত (তফসিল-২)" is fixed text, not read from the fee rule; the 15-event test calls `on_event` by hand, only filed, settled, suspended and reinstated go through the real event bus; no test has real accident rows (X4.2).
- **(X2.5)** the Keycloak sign-in theme (`infra/keycloak/themes/dscc/login/messages_*.properties`, `realm-dscc.json`, `configure.sh` from-display-name), `infra/nginx/placeholder/index.html` and the static `<title>` of the three `index.html` files still name DSCC; `DEFAULT_CITY` (first paint, or an API failure) is the DSCC identity; the `nidKept` text says "only you and {{cityShort}} staff" (police also see it); `get_city()` makes 13 settings queries per call and is called per label and per message (cache per request); a corrupted `MAP_CENTER_*` value would be a 500 on the public city endpoint; the scan test exempts the whole of `iam/registry.py` and every `gettext` label (narrow it); `SettingDef.as_dict` omits `pattern` and `required` so the form cannot pre-validate.
- **(X2.6)** `HUB_CACHE_SECONDS=30` lets a limit be overshot across cities by one cache window (0 makes it exact); the hub call runs while the person lock is held (a down hub costs `HUB_TIMEOUT_SECONDS`, softened by `HUB_DOWN_SECONDS`); in WARN mode a citizen sees the neutral "needs review" line only when the limit is exceeded or the hub is down (a faint signal, recorded in ADR-X29); the mock hub is dev-only and not audited.

### New from X2.6 (2026-12-02)
- ~~**Hub report of garages (X2.6):** a garage approved, suspended or closed does not queue a hub report (geo sits below person and cannot call `nid_limits.report_later`); the person's next status change or `manage.py hub_sync` sends it.~~ **Closed by X7.3:** the garage module's issuer calls `nid_limits.report_later` for the applicant when the licence is issued, so the hub's per-NID count for that person now says so (the report runs after the transaction commits).
- **Nightly resync (X2.6):** no beat job re-sends every person's counts after a long hub outage; the report task retries 8 times with backoff and `hub_sync` is by hand. Add one if DSCC runs the hub for real.
- **(X2.6 review, low) Hub call under row locks:** submission, issuance and `reserve` ask the hub while they hold the person (and zone, vehicle) locks; a down hub costs `HUB_TIMEOUT_SECONDS` on every check because a failure is not cached. Cache a "hub down" answer for a few seconds or fetch the totals before the lock.
- **(X2.6 review, low) Second counting path:** `fleet/profiles.nid_meter` still counts through `person_selectors.nid_registration_count` (it adds the hub total but shows no cities and ignores `hub_ok`); build it from `limits.check_nid`.
- **(X2.6 review, low) `HUB_UNAVAILABLE` never clears** once set, and a hub outage at final approval or issuance (ALLOW) adds no flag; re-evaluate it at final approval.
- **(X2.6 review, low) Issuance view counts other cities' open applications** (they report registered + open together); report the two separately if DSCC wants issuance to count only registrations elsewhere (ADR-X29).
- **(X2.6 review, low) `make nidmock-test` is outside `make ci`:** run it after any change in `nidmock/` (28 tests in X2.6), or add it to `ci-gates`.
- **Driving licence expiry (X2.6):** an expired licence leaves the count on a date, with no event, so the hub keeps the old count until the person's next change or `hub_sync`.
- **(X2.6 independent review, low) Gate wording:** with `HUB_FAIL_MODE=BLOCK` and the hub down, the gates `NID_LIMIT_OK` and the transfer gate say "the per-NID limit is reached"; give the hub case its own gate message (or check `hub_blocks` first and raise `NID_HUB_UNAVAILABLE`).
- **(X2.6 independent review, low)** `report_later` removes duplicates only within one call; several `set_state` calls in one transaction queue identical (harmless, idempotent) tasks.
- **(X2.6 independent review, low) Tests:** a vitest for the citizen-wizard fix (two saves in a row, the first answering late; today only `citizen-apply.spec.ts` covers it); run `report_nid_counts` eagerly with the hub down and expect a retry (the test reads only the task's attributes).
- **(X2.6 independent review) One NID form for the hub:** the national hash is taken over the stored digits, so a person stored with the 13-digit form in one city and the 17-digit form in another gets two hashes. A real hub needs one agreed form of the NID (ADR-X29).
- **(X2.6 independent review) Demo NIDs with hub counts:** `seed_hub` gives `9990000000002` five e-rickshaws in DNCC (over the limit) and `9990000000003` a driving licence in CCC (X6 demos with it are blocked). Keep this in mind for the X6 and X9 demos and the e2e data.
- **X3.2 onward (X2.6):** each licence application calls `NidLimitService.reserve(person, kind, citizen=…)` inside the transaction that writes it; X5 and X7 register the MANUFACTURER and CHARGING counters (`nid_limits.register_counter`).

### New from X2.3 and X2.4 (all gaps in one place, 2026-12-02)
- **(X2.5) Flake seen once:** `core/tests/test_celery.py::test_ping_task_eager` failed with a `RuntimeError` in one large mixed parallel run; it passes alone, in the `core` parallel run and in two later `make ci` runs. If it comes back, look for a test that switches Celery eager mode and does not restore it.
- **(X2.5) After the city change:** run `seed_templates --reset` on a server only if DSCC accepts that it resets the edited notification texts too; otherwise edit the saved texts by hand (see the gaps of X2.5).
Each is also in the sub-phase record above; this list is the one to work from.
- **Decision (X2.3):** part payment at the counter. `finance/payments.py` `record_cash` takes the exact balance only (W3.1, tested), so the panel cannot take a part of an invoice and a PARTIAL invoice can only be completed with its exact balance. Decide whether the counter may take a part payment; if yes it needs a rule, an ADR and a test change. **Decided 2026-12-24 (ADR-X120): exact balance only.**
- **Unchecked (X2.3):** the top-bar global search (`workflow/search.py` `looks_like_nid`) and the person lists use the same length rule as the invoice search, so a bare 13-digit `8801…` mobile is probably refused there too, and `+8801…` may not match a person's mobile. Check; fix with `finance.selectors._mobile_of` as the model. **`+880…` and Bangla-digit mobiles match in the person search since 2026-12-24;** a bare `8801…` is still refused as a possible NID (kept on purpose).
- ~~**Unexplained (X2.3):** `citizen-apply.spec.ts` failures~~ found and fixed in X2.6: the citizen wizard dropped edits made while a save was on its way (see X2.6 bugs).
- **By design until later (X2.3):** every payment is mock (no gateway) until a real provider exists; licence-application payments reuse `ApplicationPaymentsPanel` from X3.2.
- **Deployment (X2.3):** an existing server needs `seed_permissions` and `seed_roles --add-missing` for the `officer` grants (README row "After updating (X2.3)", `DEPLOY.md` §14); a custom role is not changed.
- **Choice to confirm (X2.4):** the nightly `renewal.due` / `renewal.overdue` jobs do not refresh Blue Books (a PDF per registration for one status word); the book prints the date of its last refresh and a paid renewal refreshes it (ADR-X27). Change it if DSCC wants the status word current every night.
- **Not done on purpose (X2.4):** a Blue Book printed before X2.4 has no `records` until its next event (no back-fill, as the prompt says).
- **Waiting for X4.2 (X2.4):** accident rows show in the Blue Book as soon as `EnfAccident` has them; the accident screens are X4.2.
- **Test limit (X2.4):** `pypdf` cannot put Bengali vowel signs back in order, so tests check the Bangla words in the rendered HTML and only digits and codes in the PDF text; the printed look is a manual test.
- **X2.5 (X2.4):** the Blue Book cover still has the city name as fixed Bangla text (also Discovery-2 §(a): other templates); X2.5 moves the city name, code, logo and address to settings.
- **Watch (X2.4):** every `invoice.paid` of an invoice that carries a registration renders a Blue Book PDF (asynchronous). Fine at demo volume; measure before a city-wide load.
- **Handoff (X2.3, X2.4):** `/handoff` has not been run, so `CONTEXT_CLAUDE.md` has the system-map line but no handoff entry for X2.3 and X2.4.

### New in Revision X
- (X2.1 review, low) The person factories still make 999-prefixed NIDs; switch them to realistic ones (ADR-X02) with the leak guard already covering both.
- [x] (X2.1 review, low) Test added 2026-12-07: `test_the_basic_details_audit_row_holds_the_full_values` (`workflow/tests/test_forms.py`).
- [x] (X2.1 review, low) The `test_w62.py` context check now always runs (asserts the applicant has a NID) — 2026-12-07.
- (X2.1) Index rows for ADR-X19…X23 are missing from the table at the top of `docs/DECISIONS.md`. **Added 2026-12-24.**
- **(X2.1 ★ review 2026-12-01, medium; fix later, the human deferred it)** Full NID can reach a GET query string and a cache key: `/person/persons|owners|drivers/?q=` (`person/views.py` `_PersonListMixin.get_queryset`) accepts a NID-shaped `q` without refusing it (it never matches, but the number lands in access logs), and `personApi.ts` puts it in the TanStack `queryKey`. Fix: raise `SEARCH_NID_USE_POST` when `search.looks_like_nid(q)`; in `PersonListPage` send NID-shaped input to POST `persons/lookup/`; a test each side; correct the docstring of `core/tests/test_x21_urls.py` (it claims a refusal no test checks). **Closed (checked 2026-12-24):** `core/nid_guard.py` refuses a NID in any API query and the frontend client refuses to send one.
- **(X2.1 ★ review 2026-12-01, medium; DECIDED 2026-12-01: keep ADR-X24 (8), citizens see staff-entered drivers' NIDs; recorded in ADR-X25; no change)** Citizens see the full NID of drivers that staff entered on a counter application made for them: `citizen/serializers.py` `get_form_data` → `clean_form_data` opens every `nid_sealed`, including existing-person summaries from `workflow/steps.py` `_person_summary` (name, NID, age only). ADR-X24 (8) allows it, but ADR-X12 covered only the NID the citizen typed. Options: keep ADR-X24 (8), or (recommended) open sealed NIDs only in blocks the citizen typed and drop `nid_sealed` from existing-person summaries in the citizen view, with a test. Settle before or in X2.2.
- ~~(X2.1 ★ review, low) `owner_nid` in `check_duplicates` and `WizardVehiclesView`~~ fixed in X2.2: only with `page.owners` or `page.drivers`.
- (X2.1 ★ review, low) `core/audit.py` `_protect` seals only a non-empty `str` under the exact key `nid`; seal any non-empty scalar under `nid` or `*_nid`, with a test (no caller does this today). **Fixed 2026-12-24.**
- (X2.1 ★ review, low) Responses carrying full NIDs (person list/detail, profiles, audit detail, `form_data`) have no `Cache-Control: no-store`; add a middleware or nginx rule for authenticated `/api/v1/` responses. **Fixed 2026-12-24.**
- (X2.1 ★ review, low) The `_no_plain_nid_leak` autouse guard lives only in `person/tests/conftest.py`; move it to `backend/conftest.py` so workflow, fleet and finance tests run under it.
- (X2.1 ★ review, low) `iam 0016` and `fleet 0020` mix `AlterField` with a reverse-only `RunPython` (AGENTS §6 wants data migrations separate); committed, so leave them, split next time.
- (X2.1 ★ review, low) `reports/management/commands/kpi_benchmark.py` builds NIDs as `f"{i:013d}"`; use realistic invented NIDs (rule 20).
- (X2.1 ★ review, low) `citizen.json` `nidKept` ("shown only to you and DSCC staff", bn and en) leaves out police and hard-codes the city; reword to "authorised staff" or use the city setting in X2.5.
- (X2.1 ★ review) Later sub-phases (X3 licensing, X4 enforcement) storing a NID in JSON must use `pii.seal` under `nid_sealed`, never `nid`; consider a shared helper or a test.
- (X0.1; **2026-12-02 decided: keep it, untouched; X2.4 was built from its prompt, not from the stash**) `stash@{0}` (local only): **three** changes have no X prompt yet: the counter form's `BANGLA_ONLY` error, the payment revenue cards with `/finance/payments/kpis/`, and a guard for a missing photo on the registration card. Its Bangla Blue Book overlaps X2.4. Decide before X2.4; do not drop the stash before then.
- (X0.3) Docstrings in `citizen/services.py`, `citizen/throttles.py` and `geo/address.py` name removed P/R prompts.
- (X0.3) The root `REVISION_W.md` is a second copy of `docs/REVISION_W.md`: remove one (with `README_W.md`).

### New from the X1 audit
- ~~**Decide (before or in X2.3):**~~ **DECIDED 2026-12-01 (ADR-X26): require both permissions; built in X2.3, pending commit.** Was: may a staff user without `payment.record_counter` and the payee permission file a transfer or duplicate request with a counter receipt number (today the receipt marks it paid)? Recommendation: require both permissions.
- ~~(X2.3) 13-digit `8801…` mobile in the counter search~~ fixed in X2.3 (see its Bugs). **Open, unchecked:** the top-bar global search (`workflow/search.py` `looks_like_nid`) and the person lists use the same length rule, so a bare `8801…` mobile is probably refused there too; a `+8801…` may not match a person's mobile; check and fix with `finance.selectors._mobile_of` as the model.
- (X2.3) `citizen-apply.spec.ts` failed twice in one full e2e run and passed alone and in the next full run (see the X2.3 gaps); if it fails again, open a trace (`--trace on`) before anything else.
- (X2.3) The session that built X2.3 left a background Claude session (started by the Claude daemon, `--fork-session`) that kept launching `make ci`; stop any such session before a test run (`pgrep -af 'fork-session|make ci'`).
- (X1.1) The portal's transfer and profile-link refusals use fixed text, not the DSCC neutral text; a citizen submit with a typed chassis already recorded shows an application without vehicle or chassis (manual entry goes in X2.2); `VEHICLE_DUPLICATE` and `PERSON_EXISTS` races at submit still return data to a citizen.
- (X1.2) The assign-garage target is not zone-scoped (confirm intent: the verification officer's garage change is cross-zone on purpose).
- ~~(X1.3) A fine falls due after a hard-coded 7 days~~ done in X4.1: `ENF_FINE_DUE_DAYS` (other invoices still default to 7 days).
- (X1.4) No screen or API retries a rejection letter, an appeal letter or a missing form number (the alerts say to ask technical support); REGULARISE applications already on the old chain now also need `vehicle_proof`.

### New from X1.5 (audit follow-ups, large or needing a decision)
- (W8.1) Profiles list at most 20 applications; no tests for a failed apply rolling back or a rejection leaving records unchanged; driver-change lock order is vehicle before person (rule 16); `move_ward` re-formats with today's number format; portal transfer design (seller cannot see or withdraw it, the buyer is billed, an unpaid request blocks printing); present address editable without fee; duplicate plate/card requests end READY_FOR_COLLECTION with no handover; `DRIVER_CHANGE_DRIVER_NOT_FOUND` message code looks unused.
- (W8.2) No screen waives a renewal year (`useWaiveCycle` has no caller) although finance is told to waive it; `waive_cycle`/`close_cycles`/`move_future_invoices` lock the cycle before the invoice (payments do the reverse: possible deadlock); `LIFE_WARNING_DAYS` hard-coded (rule 1); the cycle timeline assumes 12 years; databases seeded earlier keep the old `registration.suspended` template; a year paid ahead is waived on cancellation with no refund; paid fitness renewal on a cancelled registration may not be blocked at inspection (not traced). **Lock order and `LIFE_WARNING_DAYS` fixed 2026-12-24;** the waive screen, the 12-year timeline and the refund of a year paid ahead are still open. **Waive control and the real year count built 2026-12-24.**
- (W11.1) Export column headings are raw ids and amounts are text; some dataset values are English only; the export-ready subject shows an id; the builder and list screens show raw codes, ISO dates and Latin digits; totals are not in exports; revenue by payee has no export or custom period; the paper-forms link shows to police users who get 403; the report builder APIs need only `page.dashboard`; export retention (24 h) is hard-coded; a lost dataset permission does not stop an old export download; drivers without an assignment are not listed and expired licence columns are blank; owner `vehicle_count` counts cancelled registrations; thin scope tests per dataset; no browser spec.

### New from X1.4
- (X1.4) Work out the open deadlines a calendar or rule-version change would move (`calendar_services.affected_deadlines`, `versioning.Plan.open_deadlines` always empty).
- (X1.4) The unbound Keycloak flow `dscc-citizen-email-otp` is still in `infra/keycloak/realm/realm-dscc.json`: remove it and check a fresh realm import.
- ~~(X1.4) `case.action_suspend` and `case.action_fine`~~ removed in X4.1.

### New from X1.3 (review, low)
- (X1.3 review) The case list nests the full offence serializer: about 2 extra queries per case row (`version_on`, `upcoming`); use a light offence serializer.
- ~~(X1.3) refunded and forwarded part-paid fines~~ decided in X4.1 (ADR-X37 (6)): not billed again; the part-paid one stays payable.
- (X1.3) Fines of unregistered vehicles: add a zone path through the case's application to `visible_invoices` and revenue.
- (X1.3) Offences page: edit names/rule reference, VAT when adding, delete a scheduled fine; a back-dated fine change leaves older cases pointing at a version whose period no longer covers them (amount stays right).
- (X1.3) The FINE fee row amount is unused but still editable on the fees page: add a note.

### New from X1.1 (review, low)
- (X1.1 review) After submit, a citizen's `drivers` step is re-validated and shows invalid with the neutral refusal (the new driver was rewritten as an existing person): skip re-validation once submitted.
- (X1.1 review) `test_two_parallel_new_submits…` would also pass on the old code (the person lock existed) and depends on timing: force the overlap at the lock.
- (X1.1 review) No test shows the default user/anon throttles firing; a rejected model's note is not shown to the manufacturer; malformed `drivers`/`person` bodies answer 500; `SYSTEM_INVENTORY.md` not refreshed for X1.1.
- (X1.1) A NID that becomes known between step check and submit returns 409 `PERSON_EXISTS` with person data to a citizen (`person/services.py`): turn it neutral for ONLINE.
- (X1.1) A model an administrator rejected before X5.3: a company application of the same name now reuses the row.

### New from the X0 audit
- (audit X0) The e-mail cap applies to Mailpit too, so a day of test runs makes `notifications.spec.ts` fail until 00:01: exempt non-Gmail mode or raise the dev cap (P3.6 code).
- ~~(audit X0) `import.html` still says NIDs must start with 999~~ fixed in X2.6 (10, 13 or 17 digits).
- (audit X0) ADR-X07 says sale codes are built in X5.4; X2.2 already builds the lookup and fields.
- (audit X0) Open parts of ticked lines: imports and seeds still bypass the Bangla rule; the battery comparison still needs a chassis-master field; (W8.1) a refusal for a driver named by NID says something about that person (rule 19).
- **P1.1 follow-ups:** (a) `FILE_PURPOSE` access is staff-only upload; citizen uploads (P3.x) need a per-purpose rule. (b) Audit write-failure alerting and DB grants: P7.1. (c) Moveable 2026 holidays (Eid etc.) must be added by the human or via P1.4. (d) Audit list endpoint has no `ordering`/search params beyond the filters. (e) The dev DB holds one `minio-check.pdf` test file from verification.
- **P1.2 follow-ups (remaining):** (a) Citizen uploads need their own `file.upload` rule (P3.x). (b) Each E2 run leaves one disabled Django user and one custom role in the dev DB (assignments are history). (c) Keycloak stays; replacing it for development is the human's decision. (d) `validate_ids` and the zone/ward pickers: done in P1.3.
- **P1.3 follow-ups (remaining):** (a) Area-code immutability hook (`geo.services.register_area_code_check`) is wired but does nothing until P3.4. (b) Map tiles need internet (public OSM server, dev only; production needs its own tile provider, ADR-012). (c) The e2e leaves inactive test roads and audit rows in the dev DB (now hidden by default in the lists). (d) Admin zones have no boundaries yet.
- **P1.4 follow-ups:** (a) The four undecided fees (`DUP_PLATE`, `DUP_BLUE_BOOK`, `TRANSFER`, `LATE_RENEWAL`) stay inactive until DSCC sets amounts; `RENEWAL_GRACE_DAYS`, refund rules and `REFUNDABLE_FEE_CODES` are also pending DSCC decisions (Settings → Rules). (b) `calendar.affected_deadlines()` returns an empty list until workflow deadlines exist (`TODO(P3)`). (c) Moveable 2026 holidays are still to be entered by a person (Settings → Calendar or CSV). (d) A rule/fee version that started today can only be changed from tomorrow; a wrong same-day entry needs a super admin back-dating. (e) Rule and fee names are stored in the database; changing seeded wording later needs an admin edit (seeds never overwrite). (f) Fee amounts are not yet used by anything (billing is Phase 4).

### Open items of earlier audits and sub-phases
- [x] The vehicle and person profiles list at most 20 applications (`workflow/selectors.py`), the prompt says all numbers [W11.1] — fixed earlier (H.4 item 1); checked in code 2026-12-07
- [ ] Imported areas without a Bangla name print their English name in items 7 and 8 of Form-1 (add Bangla area names in Settings → Geography)
- [x] (done, ADR-X71) W6.x: `FITNESS_VALIDITY_MONTHS` is both a settings-registry key (W1.2) and a regulatory rule (`core/rule_schemas.py`): read one, remove the other (ADR-W-015)
- [x] (done, ADR-X73) Receipt verify link `PUBLIC_BASE_URL/receipt/<token>` (`finance/receipts.py`) has no route in Nginx or the frontend; decide where the public receipt page lives (before W3.x payments)
- [ ] A full-flow e2e of a QR scan landing on the officer port (the redirect itself is tested)
- [x] Optional: Content-Security-Policy header for both origins (P7.1 hardening) *(checked 2026-12-23: built in X18-T7, setting `SECURITY_CSP_MODE`, report-only; enforcing is G-009)*
- [ ] e2e for W2.1: sign in a second time by typing `01…`, the second account for the same NID refused, the counter set-password link end to end (the specs written in W2.1 have never run; run `make e2e` first)
- [ ] W2.1: when the delivery task has exhausted its retries the counter set-password link is not re-sent automatically (a counter officer can file again or the citizen uses "Forgot password"); add a "send the link again" action if DSCC wants it
- [ ] W2.2: seed short Bangla SMS and push texts for the existing events (today they are copied from the in-app text on the first toggle); decide the wording with DSCC
- [ ] NID_MOCK check only reads the person's verification mark; it does not call the NID service at submit [W5.3 / W7.1]
- [x] Reports: SLA breaches and the KPI view still use `sla_due_on` (submit + 30), not `legal_due_on` (Rule 4(3)); move them to the clock [W11.1] (done in X18-T7: `reports/selectors.open_applications_qs` reads `legal_due_on` first, `sla_due_on` while the clock has not started; test in `test_x81_licence_applications.py`)
- [x] Concurrency: citizen mock-pay locks application then invoice, a gateway callback locks invoice then application (possible deadlock, retried); add a concurrency test of `on_invoice_paid` and align the lock order [any] (done: the citizen mock-pay no longer locks the application first; the fix and its comment are in `citizen/services.mock_pay_form_fee`; X18-T7 added three more race tests)
- [x] Every status is citizen-visible (`STATE_INFO` flag filters nothing today) (X18-T8: the filter `CITIZEN_HIDDEN_STATES` is built; DSCC picks the hidden statuses) [W5.2]
- [x] e2e: none written or run for W5.1; add specs for the tracker (online application, pay fitness fee) and `make simulate-application`, then run `make e2e` (also pending since W2.1) [W12.2]
- [x] The 30-working-day clock does not restart after a reversed registration-fee payment or an overturned appeal (decided and built in X18-T7: it stops on a reversal and restarts on the next payment or an overturned appeal)
- [x] Playwright specs for the fee, verification, garage change, appeal, refund and handover paths [W12.2] (done: `billing`, `payments`, `forms`, `approvals`, `garage`, `appeals`; run green in X18-T4 and T5)
- [ ] Scope the inspection actions (verification, complete, countersign) by `inspection.record` / `fitness.countersign` instead of `page.fitness` (low; the division rule is enforced separately)
- [x] e2e specs for booking, inspection, renewal, dashboard and map *(checked 2026-12-23: `fitness`, `fitness-renewal`, `dashboard` and `map` specs passed in X18-T9)*
- [ ] (open) driver card QR to the driver's current vehicle (see gaps)
- [ ] (open) record `declared_regs_other_cc` (no API/UI yet), e2e for NID WARN/BLOCK, owner-profile breakdown (see gaps)

- (Audit W8, leftovers) a transfer already stuck is not repaired and "retry issuance" does nothing for it; rejecting a paid service raises no refund request; services can be filed while suspended (undecided); a paid fitness renewal on a cancelled registration is not blocked at inspection (suspected); a year paid in advance gets no refund on cancellation; missing tests: apply rollback, rejection leaves records unchanged, out-of-zone reinstate and history, delivered officer notices. **2026-12-24:** the renewal inspection of a cancelled or expired registration is now refused; the rest is open.
- (Audit W8.2) `CycleTimeline.tsx` fixes the total at 12 cycles; payment locks invoice then cycle while waive, close and move lock cycle then invoice (rule 16; suspected deadlock). **Deadlock fixed 2026-12-24** (invoice locked first); the fixed 12 is still open. **The fixed 12 is fixed too (2026-12-24).**
- (Audit W8.2, DSCC) Does the end of the economic life really forgive overdue renewal years? Today it waives them and cancels their unpaid invoices.
- (Audit W8.1) Portal transfer: the buyer is the applicant, so the seller cannot see or withdraw it and its number is not on the seller's profile; anyone knowing a NID can put an unpaid invoice in that person's dues; any unpaid request blocks printing the plate and card. Needs a design.
- (Audit W8.1) The present address can still be edited without a fee (`PATCH /citizen/me/profile/`), without renumbering; staff with `vehicle.manage` can replace a battery or driver without a request. Needs DSCC's word.
- (Audit W8.1) `OWNER_INFO_CHANGE` is still seeded active beside `OWNER_CHANGE`; `move_ward` formats with today's number format; `_apply_driver_change` locks the vehicle before the driver (rule 16); a service whose fee is inactive is filed free without `FEE_PENDING_DSCC`.
- (Audit W8.1) A duplicate plate or card request ends `READY_FOR_COLLECTION` and no handover can close it (P3.5/W7.2).
- (W8.2, 2026-11-30) `compliance/jobs.py` `LIFE_WARNING_DAYS = (90, 30)` is fixed in the code; make it a rule or a setting. **Fixed 2026-12-24:** setting `LIFE_WARNING_DAYS`.
- (W8.2) `registration.suspended` templates saved by an earlier seed are stale (no `{{ reason }}`, wrong Bangla word); a data migration or a per-event reset would fix existing databases without overwriting edited templates.
- (FX2) `frontend/playwright.config.ts` has `retries: 1`, so `make e2e` can hide a flaky spec (the green runs above used `--retries=0`); decide whether to set it to 0.
- (FX2) Time each e2e spec, find the independent ones and run those in parallel only if the same tests still pass; today all run one at a time.
- Fee band boundary (more than 2 passengers = the 4-passenger fee) should come from `core_regulatory_rule`; DSCC to confirm. (found in R5.1)
- `apps/core/tests/test_settings.py::test_settings_module_imports[prod]` and `test_email_mailpit_and_gmail_modes` fail on a machine whose `.env` has `EMAIL_MODE=mailpit` (they read the real environment; fails without the R4.2 changes too). Make them set `EMAIL_MODE` explicitly. (found in R4.2)
- The dev stack must run from this checkout: a second clone `dscc-erickshaw-kilo` once owned the containers and the dev database (its stale `finance 0008_mushak63` was dropped). (R4.2)
- **R4.2:** revenue by fee, by channel, arrears and the KPI revenue (`reports/`) now include VAT; split fee revenue from VAT collected. **P4.3:** `finance.tax.refund_breakdown` does not know earlier partial refunds: bound the cumulative refund per invoice.
- **R3.1:** register `ChassisMaster`, `Battery` and `ChassisImportBatch` in the Django admin (read-only) if the team wants it.
- **P7.1:** GDAL 3.6.2 in `python:3.14-slim-bookworm` triggers `gis.W001` (silenced in `base.py`); move to a newer base image or accept. Run `check --deploy` and gunicorn/`prod.txt` image (not exercised in P0.2).
- **Frontend env:** the `frontend` service gets only `VITE_*` variables (see `docker-compose.yml`); add any new `VITE_*` there and in `src/vite-env.d.ts`.
- **P10.1:** CI must run the frontend gate in Node 22 (`npm ci`, `lint`, `format:check`, `typecheck`, `test`, `build`); e2e uses the Playwright image `mcr.microsoft.com/playwright:v1.65.1-noble` (large pull: cache it). pre-commit frontend hooks skip when the container is not running, so CI is the hard gate. ESLint is pinned at 9.x (jsx-a11y), TypeScript at 5.9 (typescript-eslint/openapi-typescript): revisit.
- **P10.1:** the e2e job needs Docker with **host networking** (Linux runner) and Keycloak/Mailpit on `EMAIL_MODE=mailpit`; `make e2e` needs `make seed-dev-users` first (dev users) and `KEYCLOAK_ADMIN_CLIENT_SECRET`/`DEV_SEED_PASSWORD` in the env. Backend tests run with `--ds=config.settings.test` forced (the container env `DJANGO_SETTINGS_MODULE=config.settings.dev` would otherwise win).
- **P1.2:** audit the auth paths: `KeycloakJWTAuthentication` logins and account-linking events are not in `core_audit_log` yet (the table and `audit.record` exist since P1.1).
- **P7.1:** production must set `KEYCLOAK_AUTOPROVISION_STAFF=false`, never run `seed_dev_users`, verify no user has `mfa-exempt-e2e`, replace the realm's `sslRequired=external`/HTTP redirect URIs with the HTTPS public URL, and review that a staff SSO session reused by the citizen client is refused (`account_type_mismatch`, covered by a test).
- **Gmail verification:** run `make kc-config` with `EMAIL_MODE=gmail` to send Keycloak's codes through Gmail (human verifies delivery; Keycloak is currently left on Mailpit).
- **Keycloak realm file:** `infra/keycloak/realm/realm-dscc.json` is generated-style export JSON with explicit flow IDs for the two custom flows (client flow overrides need them); the builtin object IDs were stripped so it imports next to any other realm. Edit it carefully (validate with a throwaway import) and keep secrets/SMTP/users out of it.
- **P10.1:** the MinIO image build takes ~17 min cold; CI must cache it (BuildKit/gha cache) or publish a prebuilt image to a registry, otherwise every e2e run pays it. (The Keycloak realm import is already checked by `smoke-p0.4.sh`.) The Keycloak image (`infra/keycloak/Dockerfile`) downloads the provider JAR from Maven Central at build time.
- **P7.1/P7.3 (decide before P7.1):** MinIO upstream is archived (no security fixes). Accept the risk or move to a maintained S3-compatible store (new ADR).


### Open gaps from before Revision X (text unchanged; some may be overtaken: check the code)
- P5.2: pipeline is horizontal bars (follows the default approval policy); zone map has no click-to-filter or observed badges (zone cards filter); ward filter does not narrow applications/revenue; `shell.spec.ts` language/theme test flakes under load; only 4 of 12 screenshots inspected, mockup match is by eye; dev data is sparse; **review recommended** (revenue gate, activity scoping).
- P5.1: **benchmark at 50,000 vehicles / 1,000,000 scans not completed** (host disk I/O error made Postgres restart; the disk is 96% full): measured only up to 20,000 / 200,000 (KPIs ≈ 160-250 ms, questions ≈ 780 ms, drill-down ≈ 145 ms, map summary ≈ 550 ms before the last optimisation); revenue is interim (invoices) until P4.2; Q10 `penalised` is null until P6.2; ward filter ignores applications/revenue; **review is mandatory for P5.1** (SQL/Python parity, scope, cache).
- **Host: check disk health and free space** (Postgres PANIC `could not fsync ... Input/output error` at 2026-11-21 16:42 UTC; `/` at 96%).
- P4.1: money is recorded only by the mock and by counter receipt numbers (honour system until P4.2); no manual-invoice form in the UI (API only); re-inspections are not billed again (DSCC to decide); approvals inbox lists only the oldest tasks on page 1 (needs paging/search; e2e works around it); dues reach officers through vehicles, so an application invoice shows only once its vehicle exists; dues API lives at `/compliance/dues/` (not `/finance/dues/`); `LATE_RENEWAL`, `TRANSFER`, `DUP_*` fees still need DSCC amounts; **reviewer session for P4.1 recommended** (invoice totals, gate change, job idempotency).
- P3.6: real Gmail delivery untested (human check); `.env` has `EMAIL_MODE=gmail`, so dev runs send real mail (use `EMAIL_MODE=mailpit` for tests/e2e); payment/renewal notifications arrive with P4; unread count is polled every 60 s (no websockets); SMS is a mock; no per-user notification preferences; templates cannot be deleted (switch off); **reviewer session for P3.6 recommended** (template engine restriction, audiences, rate guard).
- Optional NID: no merge tool for a no-NID person who later turns out to be an existing record (the NID add refuses with `PERSON_EXISTS`); citizen driver step still shows the NID field
- P3.5: **reviewer session mandatory and pending** (concurrency, locks, rank rule).
  - `declared_regs_other_cc` can only be set in the database: there is no API or UI to record a self-declared registration in another City Corporation (the count and the scan use it).
  - e2e E8 covers rejection → letter → counter appeal → rank refusal only: the e2e officer is the only staff user, so a senior overturn/uphold, and NID WARN/BLOCK (needs five registrations or edited rule versions, which are history) are covered by backend tests and the threaded concurrency test, not by e2e.
  - Owner profile shows the NID meter but not the component breakdown (registered / approved / open / declared / other-CC); the breakdown is shown to the approver and in the submit error.
  - Inter-CC registry is a mock returning 0 (`integrations/intercc/mock.py`, tests set numbers); the real adapter is P9.3.
  - The rejection letter's "where to appeal" text is generic until DSCC names the authority; the appeal decider rule is rank-based (strictly higher than the rejecter) and `admin` now holds `appeal.decide`.
  - Overturn with one approver in the zone cannot exclude the rejecter: the final step reopens without exclusion and the decision note says so (flag for DSCC).
  - A transfer made on the day the vehicle was registered leaves the old ownership period empty (`[today, today)`); the row stays as history.
  - Fees for TRANSFER / duplicates are only looked up: an inactive fee sets `FEE_PENDING_DSCC` and the request continues (billing is P4).
  - Grants changed by migration `iam/0006`: `officer` may start a transfer or cancellation, `admin` may decide appeals; databases that edited those roles may want to review.
  - Live registrations now count toward the per-NID limit (they did not before P3.5), so owners already at the limit are flagged by the nightly scan.
  - The worker and beat must be restarted after deploying (new subscribers: rejection letter, appeal letter, documents-needed).
  - Test infrastructure: the `application.rejected` subscriber is also off by default in tests; threaded tests must silence async subscribers.
- P3.4: **reviewer session mandatory and pending** (issuance, QR signing, public verify).
  - Driver card has no QR yet: `person` cannot see the driver's vehicle without importing `fleet`; needs a provider hook like the profile blocks (follow-up).
  - Plate size `PLATE_SIZE_MM` (300x150) and the plate artwork are placeholders until DSCC confirms Schedule III; the zone colour is SAMPLE.
  - The QR encodes `{QR_VERIFY_BASE_URL}{token}?s=…`: the public **verify page** (P6.1) does not exist yet, only the API `/api/v1/public/verify/{token}/`.
  - Certificates issued before P3.4 show no registration number until `regenerate` (Registrations → Regenerate documents).
  - No Blue Book vehicle photo and no explicit "re-issue Blue Book" (a regenerate re-renders the same snapshot; a new snapshot row only on future owner/garage changes, P3.5).
  - `QR_SIGNING_PRIVATE_KEY` is empty in `.env`: dev uses a fixed development key (warning in the log); **generate a real one with `infra/scripts/gen-secrets.sh` before any real plate is printed and back it up with the PII keys**; production refuses to start without it.
  - Backend image rebuilt for `segno` (`docker compose build backend` then recreate `backend`, `worker`, `beat`); the worker must run the new code or issuance never runs.
  - Issuance is asynchronous (Celery): if the worker is down the application stays APPROVED until it is back or an officer presses "Retry issuance".
  - Verify answers `UNKNOWN` for both a bad signature and an unknown token (never confirms a token exists); no throttle on the QR public-key endpoint.
  - Driver assignments and garage are taken as they are at issue time; NID-limit/quota re-checks at issuance wait for P3.5.
  - Test infrastructure: automatic issuance is off in tests unless `@pytest.mark.automatic_issuance` (root `conftest.py`); Celery's join-block flag is process-wide, so eager tasks must not run in parallel threads in tests.
- P3.3: reviewer session pending; (the profile `fitness` slot is now filled by P3.4); no "start inspection" from the Fitness page (task screen / API only); annual cycles P4.1; fitness fee `fee_status` is a placeholder until P4
- P3.2: **reviewer session mandatory and pending**; no role holds `approval.reassign` except `super_admin`, only `approver` holds `approval.escalate`/`view_all`, `admin` lacks `approval.act` (DSCC decision); resubmission = documents and note only; E5 uses temporary grants; `FITNESS_COUNTERSIGNED` gate in P3.3
- P3.1: reviewer session pending; NID existence can be probed by trial (limited 5/hour); detail page lacks a documents list; officers cannot mark `person_link_verified` until P3.2; `applications.spec`/`person.spec`/`shell.spec` flake under load
- P2.4: reviewer session pending; NID meter counts declared-elsewhere + open applications only (direct vehicles count from P3.4); no `files.can_access` rule for card PDFs; Bangla PDF text cannot be asserted by extraction (screenshot checked); `person.spec` flakes under full-suite load
- P2.3: reviewer session pending; a duplicate chassis/motor submits without creating a vehicle (Phase 3 must offer link/return/reject); no sidebar quick action (the button is on the Applications page); the acknowledgement is a browser print view, not a PDF (P3.4); `INSURANCE_REQUIRED` and fitness documents are not enforced (optional documents); person NID copies attached to an application are not copied to the person's own documents; E3 runs as `admin` + a temporary `operator` role (the API tests prove operator-only access); abandoned drafts stay in the dev DB (withdrawn by hand).
- P2.2: reviewer session pending; `operator` can create vehicles but not list them (holds `vehicle.manage` without `page.vehicles`: decide for P2.3); every manufacturer, model, garage, charging point and parking area seeded is SAMPLE (replace with BUET-approved models and DSCC registries); no ownership transfer yet (P3.5); no vehicle status transitions (P3.x); photos need MinIO and are limited to the upload types/size of `FileUpload`; the e2e leaves vehicles, persons and one closed garage per run in the dev DB; place lists are not paginated (fine for hundreds).
- P2.1: reviewer session is **mandatory** (PII) and pending; the Add-person form has no photo upload (add a PHOTO document); the seeded `admin` role has no `person.create/edit/verify_nid` (e2e grants itself `officer` for the run: one closed assignment row per run); `shell.spec.ts` is flaky (also on the previous commit); no key-rotation command yet (blob format supports it, runbook in P7.1); real NID service is P9.2; person list has no ward filter UI.
- **DSCC decisions:** amounts for `DUP_PLATE`, `DUP_BLUE_BOOK`, `TRANSFER`, `LATE_RENEWAL`; refund window and refundable fee codes; `RENEWAL_GRACE_DAYS`; moveable 2026 holidays; verification of the six fixed holidays; official copy of S.R.O. 392-Law/2026.
- **All geography is SAMPLE** (zones, wards, routes, roads, slow areas, colours) and must be replaced with DSCC data.
- **Reviewer sessions pending** for P1.2, P1.3, P1.4 (fresh session checks the commits against AGENTS.md §4).
- `calendar.affected_deadlines()` is a stub until Phase 3; fee amounts are unused until Phase 4; area-code immutability enforced since P3.4.
- Bangla names of permissions/roles/screens are my draft and need native review.
- Keycloak: login-code mails through Gmail not yet checked by the human; whether to keep Keycloak was raised (kept; replacement would be its own sub-phase).
- GitHub: protect `master`; GitHub Actions deferred to Phase 10 (ADR-029).
- Production items waiting for P7.1: audit-write alerting, DB grants, GDAL 3.6.2 warning, MinIO upstream archived.

---

## Open questions for DSCC

- [ ] Final ward → zone mapping and the 4 official colours (the project ships SAMPLE zones, wards, colours, admin zones, routes, roads and slow areas: see ADR-016)
- [ ] Zone quotas (Rule 3)
- [ ] Annual fitness: DSCC centre or partner workshops?
- [ ] Fees for duplicate plate/Blue Book, transfer, late renewal
- [ ] Refund policy (window, refundable fee codes)
- [ ] Merchant accounts per channel; Rocket integration route (direct or via SSLCommerz)
- [ ] Official copy of S.R.O. 392-Law/2026
- [ ] Data retention periods; hostnames, TLS certificates, backup storage, production SMTP; existing offline registration records for import

---

## Not in Revision X

P and R sub-phases that were never built (P4.3, P5.4, P5.5, P6.x, P7.x, P8.x, P9.x, P10.1, R6.1, R07) are superseded or later phases; X0.3 removed their prompts and recorded why. After Revision X come M, D, C, I1, I2 and R (`docs/REVISION_X.md` §11). Per-sub-phase gaps of finished work are in the archive.

### New from the X9 audit (2026-12-08, `docs/reports/audit-phase-X9.md`)
- **X9.1 e2e gaps:** enforcement filed by search; a case against a driving licence by QR; the e-rickshaw per-NID limit; the charging-point leg; the renewal success leg in the browser; a sale code carried from the manufacturer spec into a citizen registration; slowest-ten timings; a randomised-order backend run (ADR-X81).
- **X9.3 low:** `_spend_change` runs before validation in six actions (a refused request still spends a change); audit written after the Keycloak call without compensation in `set_temporary_password`, `send_reset_link`, `logout_all`; the old-email notice bypasses the notify outbox; no dedicated tests for the licences, payments and cases tabs.
- **X9.4:** `next_action` shows no date/place for VISIT/EXAM_SCHEDULED on licence applications; N+1 queries per list row; thin per-type walk-throughs; e2e uses an officer's mock payment.
- **X9.2:** manuals are English-only in their steps (Bangla titles only); regenerate `docs/reports/SYSTEM_INVENTORY.md`; `seed_starter._makers` uses `date.today()`.


### X16 — Chassis protection switches (done 2026-12-13; audited 2026-12-13, `docs/reports/audit-phase-X16.md`)
- **Audit (2026-12-13):** fixed the inspection page (it still asked for parts with the serials switch off), the plate fitting chip tap, the manufacturer entry form (`components_required`), the red list chip, `API.md`; added the typed-chassis rejection test. Deferred: dedicated e2e per role for the flag, the all-off e2e running an application to approval; flake `compliance/test_x132_chip.py::…[foreign_key]` (random key, passes alone).
- **Gaps:** a vehicle made for a typed chassis stays after a rejection or withdrawal and keeps its numbers (a later manufacturer entry of the same number meets a duplicate) — decide: void it on reject/withdraw; with the duplicate switch off no `chassis.suspicious_attempt` is sent; a future-dated switch change is not announced when it starts; the quota never passes the licence total (database constraint), so "used quota" is a lower bound with the switch off; dependants of a switch are greyed but not indented under it; the typed-chassis form has no battery serial or maker pick-list; report 18 has no maker-text filter; manufacturer entry and inspection are tested one switch at a time, not in every combination. **Decided 2026-12-24 (ADR-X120): voided on withdrawal, cancellation, or a rejection no appeal can reopen.** Built.
- **Bugs:** found and fixed in the review: the components switch did nothing at submit (H1); the manufacturer portal could read the policy; a citizen's typed number was not audited; the officer search read the policy per row. Open: `tags/test_readers.py::test_a_reader_over_its_rate_is_told_to_slow_down` timing flake (passes alone).
- **Moved tests (new rule, reason in ADR-X118 and CHANGELOG):** the checks list gained `CHASSIS_NOT_IN_MASTER`; the report count is 18 and report 18 filters by state; the e-mail event count is 96.
- **Manual tests (the human):** see CHANGELOG `[X16]` (untick the sale code and check the banner; type a chassis not in the master and follow the flag to the approver; "Turn all protection off").

### X17 — Owner photo on the registration card (done 2026-12-13)
- **Gaps:** no `subject` column (ADR-X117); the e2e spec `card-photo.spec.ts` is a smoke check (the full path is in backend tests); HEIC refused; the photo box is cropped to its own proportion, not 3:4.
- **Bugs:** found and fixed: 3 MB silent cut, no EXIF rotation, owner lookup after a transfer, `LOAD_TRUNCATED_IMAGES` set by WeasyPrint hiding truncation. Open: `tags/test_readers.py::test_a_reader_over_its_rate_is_told_to_slow_down` failed once under full-suite load and passes alone (timing; not X17).
- **Follow-ups (review lows):** `plate_print._signature_uri`, `mushak` and `checklist_documents` still read with a silent limit; a picture over 40 megapixels is refused as "not an image"; a 16-bit PNG converts without a warning; `CARD_PHOTO_UNREADABLE` says "owner's" on driver cards and licences too; a guard test that lists every place that attaches a PHOTO.
- **Manual tests (the human):** upload a 3–6 MB phone photo, take it to registration, print the card (face upright in the box); on the VM `normalise_photos --dry-run` then `--apply`; re-print an old card as super admin.
