# TODO.md — build tracker

Legend: `[ ]` not started · `[~]` in progress · `[x]` done · `[!]` blocked (say why). Detail, dependencies and "done when" checks for every sub-phase are in [`docs/WORKPLAN.md`](docs/WORKPLAN.md).

**Snapshot 2026-11-25 (git tag `snapshot-2026-11-24-1st-demonstration`, commit "1st Demonstration 24 November"):** state shown at the 1st demonstration. Read-only system inventory is in `docs/reports/SYSTEM_INVENTORY.md` (28/41 sub-phases; `make ci` stops at missing `pre-commit`; e2e 23 passed / 14 failed; open bug: `GAR` number sequence missing → HTTP 500 on counter submit; `geo_area` has 0 rows).

**Snapshot 2026-11-24 (git tag `snapshot-2026-11-24-pre-R07`):** everything through P4.2 is committed (28/41 sub-phases; phases 0–3 and R2–R5 tagged). The human will run a new phase **R07** to change the payment rules; compare against "Payments as they work today" in `ABOUT.md`. P4.3 waits for the R07 decision.

**Current sub-phase: X0.2 — shared memory for two accounts (`docs/prompts/X0.2-shared-memory-two-accounts.md`). Revision X (`docs/REVISION_X.md`) is the current plan: W9.1, W9.2, W10.1, W10.2, W12.1 and W12.2 are superseded and will not be built. All work is on `master`. The W8.1 and W8.2 manual tests are still pending. The sections below are older history until X0.2 archives them.**

## Revision X (order: `docs/REVISION_X.md` §11; the full checklist arrives with X0.2)

### [x] X0.1 — Merge kilocode into master and clean the repository (2026-11-30)
- [x] Revision X pack, `README_X.md` and discovery reports committed; `docs.zip` deleted (approved)
- [x] `make ci` green on `18c2874` (backend 2195 passed / 4 skipped, coverage 94 %, frontend 647)
- [x] `master` fast-forwarded and pushed, tag `pre-X` pushed, `kilocode` deleted locally and on GitHub
- **Gaps:** (1) `make e2e` not run; (2) `make ci` not rerun after the cleanup (three temporary files and one `.gitignore` line); (3) **`stash@{0}` kept** (the human's decision). Not in `HEAD`: payment revenue cards with a date filter and `/finance/payments/kpis/` (no X prompt found for it), the Bangla-only Blue Book with full NID and mobile (X2.4 covers the topic), a guard for a missing photo on the registration card (no X prompt found), and the matching tests; the e2e helper name fix was redone another way. The stash is local only (not on GitHub).
- **Bugs:** found and fixed: three `.coverage.*` files committed during the test run (`89d7caa`, now removed and ignored); the git hook pointed at the old folder name. Open: the running containers were started from `…/dscc-erickshaw-kilocode`; they read this checkout today (same inodes), but a restart without recreating them would use the old path: run `make up` from this folder.
- **Manual tests:** check `master` and `pre-X` on GitHub; `make up`, open both portals. Result: _pending_

### Where the build stands (30 Nov 2026)

| Area | State | Open items |
| --- | --- | --- |
| New registration, police fitness, payments, issuance (W0–W7) | built, audited | manual tests listed per sub-phase |
| Services, transfer, renewals, suspend/cancel (W8) | built, audited | manual tests; follow-ups of the W8 audit |
| **Manufacturers** and chassis approval (W4) | **built, audited** | first user with the maker; review deadline; manual and browser tests |
| **Garages and charging stations** (W9.1) | **partly built** | G4-1…G4-6, G6-3; licence expiry not acted on |
| **Driver licence** (W9.2) | **server only** | G5-7, G5-8, G6-4; no fee; no citizen application |
| Enforcement, accidents (W10) | partly built | G5-1…G5-6, G6-5, G6-6 |
| Reports (W11.1) | partly built | human checks |
| Demo data and final check (W12) | not started | |

**Also done (outside the sub-phase list):** compose-only production deployment (`DEPLOY.md`, ADR-032) and `MANUALS.md` (2026-11-22).
**Milestone M1 (demo):** P0 → P5 + P6.1
**Phase 10 (GitHub Actions CI/CD)** is planned for later (start when the human decides); until then `make ci` is the local gate (ADR-029).

---

## Revision W — workflow redesign (source of truth: `docs/REVISION_W.md`; order in §9; prompts in `docs/prompts/W*.md`)

### Remediation plan FX (from `docs/reports/SYSTEM_INVENTORY.md`, 2026-11-30) — **this list is the tracker**

**Scope (the human, 2026-11-30):** in this development stage everything is deployed and checked on **localhost only**. `NEW_DEPLOY.md` is for the VM deployment: nothing is done from it, and the demo server is not part of this plan.

Order: FX0 → FX1 → FX2 → FX3 → FX4 → FX5 (merge) → FX6 (audit, on `master`) → FX7. One stage at a time. A box is ticked only when its check has passed. `(Dn)` = waits for the decision below; `[!]` = blocked outside the code.

#### Decisions (the human accepted all recommendations, 2026-11-30)
- [x] **D1** (accepted) One checkpoint commit of the uncommitted W11.1 work on `kilocode` while the suite is still red (exception to "never commit red tests"). Recommended: yes; the fixes touch the same files (`iam/registry.py`, `notify/*`).
- [x] **D2** (accepted) Merge before audit: `/audit-phase` works only on `master` with a clean tree. Recommended: merge after FX5 is green, then run FX6 on `master`.
- [x] **D3** (accepted) Mock NID portal: restore the "NIDs start with 999" rule removed by `fc60c36`? Recommended: restore (all W prompts require synthetic data only).
- [x] **D4** (accepted) Request numbers FIT / OWN / DRV share counters and format with certificates and profiles. Recommended: new request prefixes (FTR, OWC, DRC) for new numbers; old numbers unchanged.
- [x] **D5** (accepted) Leftovers: retire the `OWNER_INFO_CHANGE` fee; move REGULARISE to the staged chain or retire it; GARAGE_LICENCE (no policy): refuse the type until licensing is built.
- [x] **D7** (accepted (a), 2026-11-30; FX2-3) The e2e suite needs more than 5 one-time codes an hour from one address. Options: (a) recommended: a separate per-address limit, default 5 as today, that only the dev settings may raise through an env variable (production unchanged, per-contact limit unchanged); (b) a dev-only command that clears codes before `make e2e`; this alone is not enough for one run.
- [x] **D8** (accepted (a), 2026-11-30; FX2-3a; ADR-W-033) How to stop asking citizens for TOTP: one login flow, TOTP unless the login holds `mfa-exempt-e2e` or `citizen`. Rejected: a password-only flow for `citizen-portal` (shared SSO cookie: staff would reach the officer portal without TOTP).
- [x] **D6** (accepted) Form-4: stay bilingual or Bangla only?

#### FX0 — Safeguard
- [x] FX0-1 Check the uncommitted files (no secrets, server addresses or personal data included), then commit the checkpoint (D1). Done 2026-11-30: `NEW_DEPLOY.md` kept out of git (server addresses, SSH paths, emails; local `.git/info/exclude`), addresses removed from the added doc lines
- [x] FX0-2 Correct the inventory report §10.2: the person-500 group is 8 tests, not 11; `test_age_limits_come_from_the_rules` is a separate date bug (FX1-7)

#### FX1 — Make `make ci` green (33 failures on 2026-11-30; a regression test for each bug; never loosen a test)
- [x] FX1-1 Person create/edit/lookup/verify returns 500 for a non-driver (`person/serializers.py` `get_violation_count`; check `get_accident_count` too) — 8 tests
- [x] FX1-2 Migrations no longer reverse because of the enforcement seed migration (`enf_offence_type`, pending trigger events) — 12 tests. If the fix means editing a committed migration, ask first (hard rule 12)
- [x] FX1-3 `purge_demo_data` fails on `person_driver_licence`; check the other W9–W11 tables (`enf_*`, `reports_*`) — 6 tests
- [x] FX1-4 Register `driver.apply_licence` with a role grant; `seed_permissions`, `seed_roles --add-missing`; permission count — 1 test
- [x] FX1-5 Add `registration.service_done` to the notify catalogue, names and defaults (bn/en) — 1 test
- [x] FX1-6 Move the count tests to the new totals, with the reason in CHANGELOG (fee codes 17, permissions, vehicle-profile keys) — 4 tests
- [x] FX1-7 `test_age_limits_come_from_the_rules` fails on the 29th–31st (`born_years_ago` uses `min(day, 28)`): freeze the date with `time_machine`; confirm the service's age rule is right at month end — 1 test
- [x] FX1-8 Verify: `make ci` exits 0 — 2026-11-30: backend 2041 passed / 4 skipped, coverage 92.76 %, frontend 628 passed, build green
- **Gaps:** enforcement offence types exist only through migration 0002 (the tests now re-seed them; other tests could depend on migration-seeded rows in the same way under `--reuse-db`). **Bugs found and fixed beyond the 33:** the vehicle profile always showed 0 violations and accidents.
- **Manual tests:** as `operator`, add and edit an owner who is not a driver (it saves); open a vehicle profile with a case or accident (the counts are not 0; no screen shows them yet, FX3-W10.2). Result: _pending_

#### FX2 — Make `make e2e` green (16 failed / 27 passed; causes not yet confirmed one by one)
- [x] FX2-1 Causes recorded (2026-11-30). Re-run after FX1: the same 16 failed, so the person API error was not their cause
- [x] FX2-1a Fixed and each run green on its own: `auth-guard` (W2.1 password sign-in), `fleet`, `profiles` (W5.3 Bangla-only names), `rbac` (ADR-W-025 protected super admin), `channels` (**product bug**: the pay request refused the 8 channels added by W3.1)
- [x] FX2-2 Old-flow specs rewritten for the current flow, with a working `workflow-helpers.ts` (2026-11-30). Needs `COUNTERSIGN_SAME_OFFICER_ALLOWED` on in the dev database (`frontend/e2e/README.md`; the human chose this)
- [x] FX2-1b `applications` (stale specs): the W5.3 Bangla-only rule refused the hex tag in Bangla fields (`banglaTag`); submit now ends in `FITNESS_FEE_DUE`; six document rows (the counter receipt is its own row). R1.3: the area correction is refused (403) while no officer task is open, so that spec no longer corrects in the screen (success stays covered by `test_registration_area.py`); restore the screen step once the FX2-2 helper reaches a task stage
- [x] FX2-3a **Product bug fixed (D8, ADR-W-033): citizens could not sign in.** (1) The TOTP step asked every login without `mfa-exempt-e2e`, citizens included. (2) Found next: mobile-only citizens were stopped on Keycloak's "Update Account Information" because the user profile required an email (now optional). Verified 2026-11-30: email, mobile and reset sign-in specs pass; `auth-totp` and `auth-staff` pass; `make kc-config` run twice. Dev DB: `mark_citizen_logins` marked 56, skipped 2 as staff-looking
- [x] FX2-3 Citizen specs (`auth-citizen` ×4, `citizen-apply`) all pass (2026-11-30, the last two after waiting out `SignupIPThrottle`, 60 requests an hour per address)
- [x] FX2-4 `channels` and `rbac` (see FX2-1a)
- [x] FX2-5 Verify: `make e2e` all green (2026-11-30: 44 passed, retries off, about 6 minutes)
- [x] FX2-6 "Correct area" shows only when the server would allow it (`can_correct_area`), and the R1.3 step is back in the spec; a failed inspection says why a re-inspection cannot start

#### FX3 — Review W8.1–W11.1 against the prompts, build what is missing, fix, verify

**Checked against the prompts 2026-11-30 (read-only): `docs/reports/check-W8.1-W11.1.md`: all seven BUGS, two critical authorisation holes in W10.1. The report's list adds to the boxes below; fix its security and money items first.**
- [x] FX3-SEC the report's "Fix first: security and money" items 1–7, each with a regression test (2026-11-30)
For each: run `subphase-auditor` on the prompt file → checklist → build MISSING/PARTIAL, fix BROKEN (with tests) → run its Verify → `phase-reviewer` for ★ → commit. The known items below are the minimum; the auditor may find more.
- [x] FX3-W8.1 (2026-11-30, see the W8.1 section below): screens, battery history, transfer follows the prompt
- [x] FX3-W8.2 (2026-11-30, see the W8.2 section below): `REN-` numbers (G2), suspend/reinstate screens (G6-2), renewal numbers on the owner profile, the renewal window from the rules
- [ ] FX3-W9.1 Garage photos in the UI; possible race in capacity enforcement under concurrent assignment; fix the outdated "block setting not wired" note
- [ ] FX3-W9.2 UI for apply / issue / licence PDF / history; review uploaded-file ownership and verification, client-supplied `nid_verified`, unknown required items, expiry-day clamping, person-row lock; check DRIVER_LICENCE against the reused `DRIVER_CARD` type
- [ ] FX3-W10.1 ★ (never reviewed) UI to file a case, add evidence, settle / forward / withdraw, fine invoice; fix row click → 404 and blank title column; add `apps/enforcement/__init__.py`; review division scope, audit coverage, invoice-ID check, idempotency, PII
- [ ] FX3-W10.2 UI for accidents and violation history on vehicle, owner and driver profiles (lists, not only counts); check the accident notification context; accident statuses reuse case statuses
- [ ] FX3-W11.1 Finish and commit the builder UI; serializers for the report and fine views (9 OpenAPI errors in total, then `make api-types`); build, share, export, expiry and Police-scope checks

#### FX4 — Other inventory findings
- [x] FX4-1 Remove the duplicated service-effect block in `engine.complete_application` (the first, reachable one remains)
- [x] FX4-2 Request number prefixes (D4): `FTR-`, `OWC-`, `DRC-` (2026-11-30; old numbers unchanged)
- [ ] FX4-3 Mock NID 999 rule and the `make nidmock-seed` text (D3)
- [ ] FX4-4 Leftovers: `OWNER_INFO_CHANGE`, REGULARISE, GARAGE_LICENCE (D5)
- [ ] FX4-5 Events: emitted without a rule (6), catalogued without a default (11), `registration.reinstated` never emitted — decide each, document
- [ ] FX4-6 Mushak VAT report ignores refunds (`finance/mushak.py` `TODO(P4.3)`); stale `TODO(P3)` in `core/calendar_services.py`, `core/versioning.py` (calendar change reports no affected deadlines)
- [ ] FX4-7 Dead code and docstrings: unused shadcn components, unused `PLATE-<area>` and `CMP` sequences, unbound Keycloak email-code flow, `plate_print.py` and `requests.py` docstrings
- [ ] FX4-8 `plate_form3.html` uses a font that is not bundled; Bangla-only hint in the browser before save; Form-4 language (D6)
- [ ] FX4-9 Docs match the code: `DATABASE.md` (inventory §5.6), `docs/API.md`, `docs/RBAC.md`, `STATUS.md`
- [ ] FX4-10 Dev DB: `seed_roles --add-missing`; ask before removing `zone_clerk_*` and `senior_approver`

#### FX5 — Gate and merge
- [ ] FX5-1 `make ci` and `make e2e` green, tree clean
- [ ] FX5-2 Manual tests for W8.1–W11.1 by the human; results recorded
- [x] FX5-3 Merge `kilocode` into `master` (fast-forward: `master` has no commits of its own); push only after the human's yes — done in X0.1 (2026-11-30), ahead of FX5-1 and FX5-2
- [x] FX5-4 Run the stack from `master`; delete `kilocode` after the human's yes; from then on only `master` (STATUS.md exception removed) — done in X0.1

#### FX6 — Close and audit, on `master`
- [ ] FX6-1 `/phase-done W8` (after the manual tests). `/audit-phase W8` was run early, on `kilocode`, on 2026-11-30 (`docs/reports/audit-phase-W8.md`, tag `phase-W8-audited`); after the merge only the closing is left
- [ ] FX6-2 `/phase-done W9`, then `/audit-phase W9`
- [ ] FX6-3 `/phase-done W10`, then `/audit-phase W10`
- [ ] FX6-4 `/phase-done W11`, then `/audit-phase W11`
- [ ] FX6-5 Take the pending W0–W7 follow-up result into account; refresh the inventory summary

#### FX7 — Then continue
- [ ] W12.1 demo data (ask before any `make demo-reset`), then W12.2 (includes the missing e2e specs for W4–W11)

#### Outside this plan — blocked or later (not fixable by code alone)
- [!] Real payment adapters (4 skeletons, 8 channels with none): provider documents and sandbox keys
- [!] Real SMS provider and push provider: account and choice from DSCC; real NID access
- [!] DSCC / Police data: ward → division map, inspection-place locations, official ward boundaries, treasury BIN, pending fees, holidays
- [!] 2 persons in the dev DB have non-999 NIDs: the human checks whether they are real
- Later phases, not gaps: P7 (security, performance, operations, UAT), P10.1 (GitHub Actions); field-scan app (P6.1 superseded, no W replacement)

### FX open fix list (written 2026-11-30; tick a box only when its test passes)

From `docs/reports/check-W8.1-W11.1.md`. Items the check only *reported* are confirmed in the code before they are fixed. Done already: FX3-SEC items 1–7, citizen sign-in (D8), W9.2 backend issue flow, accident/case messages, current owner fined.

#### G1 — Service requests (W8.1)
- [x] G1-1 A request with attached files returns 500 (the view passes a list, the service reads a mapping); the API must say which document each file is
- [x] G1-2 ADD driver assigns before the driver profile exists (fails after payment); check driver, age and shift at submit
- [x] G1-3 REMOVE of a driver who is not assigned is approved and changes nothing
- [x] G1-4 Battery change drops capacity, voltage and brand and writes no history without a serial (`replace_battery`); validate battery type and numbers
- [x] G1-5 Duplicate open requests are allowed (DRAFT missing from the open states)
- [x] G1-6 Owner change skips the Bangla-only, type and length checks; a non-object payload returns 500
- [x] G1-7 Unpaid requests show in the drafts list with the new-registration "Continue" / "Discard" and the citizen "buy the form"
- [x] G1-8 OWN / DRV / FIT request numbers share counters with profiles and certificates (D4, was FX4-2)
- [x] G1-9 `docs/API.md` names the field `data`, the API reads `payload`
- Done 2026-11-30 (`apps/workflow` regression tests in `test_w81.py`: 25 passed; workflow, fleet, citizen, compliance: 747 passed). D4: new request numbers are `FTR-`, `OWC-`, `DRC-`.
- **Gaps:** officers have no button yet to withdraw an unpaid request (the API is `/workflow/drafts/{id}/withdraw/`) and no request screens (G6-1); the officer status chip of an unpaid request still reads "Draft".
- **Manual tests:** from a registration, make a driver change adding a person who is not yet a driver, pay, verify. Result: _pending_ (no screen yet: API only)

#### G2 — Renewals, suspend, cancel (W8.2)
- [x] G2-1 Reinstate after suspend (decided: build it); emit `registration.reinstated`; audit SUSPEND with its own action
- [x] G2-2 Cancel and end-of-life leave future renewal invoices open
- [x] G2-3 Transfer leaves the renewal invoice with the old owner
- [x] G2-4 The `REN-` request is never created or linked to the renewal cycle
- [x] G2-5 Status history is not exposed; officer notification rules; the suspend message has no reason
- [x] G2-6 Renewal job: one bad record stops the run; reminders are not claimed with a conditional update
- Done 2026-11-30 (ADR-W-034; `test_w82_lifecycle.py` + `test_w82.py` 21 passed; compliance, notify, fleet, `test_requests.py` 272 passed). Dues and cycles were already on the vehicle profile; the profile's application list now also shows unpaid requests.
- **Gaps:** years opened before this change have no `REN-` number; existing databases get the new `registration.reinstated` rule from `seed_templates`, but keep the old suspension text and audiences (edit in Settings → Notifications).
- **Manual tests:** suspend a vehicle, check the officer's notice and the owner's mail show the reason, reinstate it. Result: _pending_

#### G3 — Report builder (W11.1)
- [x] G3-1 PDF headers follow registry order, cells the saved order
- [x] G3-2 Corrupt Bangla in `report_export.html`
- [x] G3-3 Joins duplicate rows and inflate totals (owners, cases, accidents, chassis); seat capacity is totalled
- [x] G3-4 Filters silently ignored; a bad filter value returns 500; a vehicle ward shows a UUID
- [x] G3-5 Default period "today" hides dues and stock reports; editing a report loses the capacity filter
- [x] G3-6 Export: expiry, dead notification link `/reports?export=`, no purge, failure and retry, missing message codes
- [x] G3-7 Scope and audit: revenue uses the dashboard scope; forms-outside-system has no organisation check; Police see all payees' arrears; no EXPORT audit; unbounded run
- [x] G3-8 Serializers and OpenAPI errors for the report and fine views (`make api-types`)
- Done 2026-11-30 (`test_report_fixes.py`; `apps/reports` 84 passed; sample PDF looked at: Bangla shapes correctly, headings over their cells). An export is kept 24 hours; a preview shows 1,000 rows and an export holds 20,000 (technical limits in code, not regulated values).
- **Gaps:** the "chassis-review" and "manufacturer" notification links have no `/officer` prefix and were not checked (follow-up).
- **Manual tests:** export a vehicle report as PDF and XLSX from the browser; open the link in the "export ready" mail. Result: _pending_

#### G4 — Garages (W9.1)
- [ ] G4-1 Capacity block race (check runs before the transaction, no garage lock); it also blocks re-saving and non-primary links
- [ ] G4-2 Garage links are never closed on cancel, reject or withdraw (places never freed)
- [ ] G4-3 `photo_file_id` is unchecked and has no access rule; `purge_demo_data` fails once a garage has a photo
- [ ] G4-4 Wizard drops the garage's `area`, `area_other_text` and `address_line`
- [ ] G4-5 Block setting in the wrong group with bad Bangla; editing a place drops the ward override
- [ ] G4-6 Approval number field is missing

#### G5 — Enforcement, accidents, licences (W10, W9.2 rest)
- [ ] G5-1 Fine amounts hard-coded in migration 0002: new migration to configurable data marked pending (`ENFORCEMENT_DEFAULT_FINE` unused); fix the R19-SIGNAL Bangla
- [ ] G5-2 A fine invoice can be rewritten after issue; the fee-type lookup can find several rows
- [ ] G5-3 Case status changes take no lock; withdraw and payment can deadlock; no payment-reversed hook
- [ ] G5-4 Suspend link offered without a permission check; roles with the enforcement page but no case permission
- [ ] G5-5 Violation and accident **lists** on vehicle, owner and driver profiles (API); inspection history is still a stub; Police dashboard shows neither
- [ ] G5-6 Accident status life cycle
- [ ] G5-7 Zone-limited officers cannot see licence requests; licence history, past vehicles and cases on the driver profile
- [ ] G5-8 Licence expiry, suspend and renew (the licence PDF shows an expired licence as active); 0-value inactive fee type; `DRIVER_CARD` type and labels against ADR-W-011
- [x] G5-9 `__latest__` migration dependencies fixed (2026-11-30, approved by the human)

#### G6 — Missing screens
- [x] G6-1 Service requests: officer and portal request dialogs, the requested change on the review and application pages, type names, fees on the fees page, withdraw (2026-11-30; not checked in a browser)
- [x] G6-2 Suspend and reinstate (vehicle page, with the status history and renewal numbers; 2026-11-30)
- [ ] G6-3 Garage capacity, occupancy, warning, photos, approval number
- [ ] G6-4 Driver licence: apply, PDF, history
- [ ] G6-5 Enforcement: file a case, evidence, detail, settle, forward, withdraw; fix the blank title column and the row click (404)
- [ ] G6-6 Accidents: entry, and history on the profiles
- [x] G6-7 Report export recovery and the missing builder parts (2026-11-30: failed/expired exports can be made again, the notification link opens the export, "all dates", zone and ward lists, "preview is cut" notice; not checked in a browser)
- [x] G6-8 "Correct area" only when allowed (2026-11-30, FX2-6)

#### G7 — Docs and weak tests
- [ ] G7-1 Replace the hollow tests (W9.1 approved-only and zone, W10.1 scope and idempotency, W9.2 history, W10.2 history and notifications)
- [ ] G7-2 `docs/API.md`, `DATABASE.md`, `docs/RBAC.md`, `docs/BUSINESS_RULES.md` match the code (with FX4-9)
- [ ] G7-3 Correct the CHANGELOG and TODO lines that claim "Gaps: none"

Then: FX2 (old-flow e2e specs, R1.3 screen step, full `make e2e`), FX4 (other boxes below), `make ci`.

**Waiting for your decision (not fixed until answered):** may a pending garage go through to registration. (Decided 2026-11-30: transfer follows the W8.1 prompt; portal requests, ward renumbering and document charging are in the prompt and are built.)

## Open gaps, fixes and manual tests — Revision W (W0–W4), consolidated 2026-11-26

One list for everything still open. Each sub-phase section below keeps its own Gaps and Manual tests; this section says what is to be **fixed**, what is **waiting** and what **you test by hand**. Tick a box when it is done (and write the result in the sub-phase section).

### A. Fixes I can do without anyone's input (status updated as they are done)
- [x] F1 (W3.2 gap 4) the same bank statement can be imported twice → refuse a statement whose content was already imported for that channel
- [x] F2 (W3.2 gap 6) cash refunds paid at the counter are not subtracted from the drawer total of the day
- [x] F3 (W3.2 gap 3) partial refunds only by API → the refund screen takes an amount (default: the whole remainder)
- [ ] ~~F4~~ (W3.1 gap 5) not fixable now: `FINE` is an invoice kind, not a fee code; a fine fee needs its own fee row with an amount (a regulated value, DSCC data) and `TREASURY_FEES` gets the code when W10.1 adds it
- [x] F5 (W3.1 gap 4, W3.2 gap 9) the dashboard activity feed is not payee-scoped for the Police organisation
- [x] F6 (W4.1 gap 4, W4.2 gap 2) pictures only as ticks or a count → thumbnails in the manufacturer's chassis page and the review page
- [x] F7 (audit W4.1) the import dry run does not check that an image is really a picture
- [x] F8 (W4.1 gap 6) no "licence ends soon" warning → banner in the portal and a notice to the manufacturer at 30 and 7 days
- [x] F9 (audit W3.2) `GET /finance/counter-days/?scope=mine` no longer writes a row (test). `submit_bank_deposit` keeps its payee check in the staff view on purpose: the citizen's own bank-deposit path calls the same service
- [x] F10 (W2.1 gap 7, gap 8) missing test: relinking an out-of-scope account is refused; a command that lists duplicate citizen phone numbers before `iam 0011` is applied in production

- [x] F11 (found while doing F6, fixed) manufacturer roles inherited `document.view`, which reads every person, application and vehicle document of DSCC: removed from `manufacturer_admin` and `manufacturer_user` (migration `fleet 0015` for seeded databases) and `files.can_access` now lets a manufacturer's people read only their own uploads and their own organisation's chassis pictures, whatever role they hold
- [x] F12 (2026-11-27, requested) the super administrator `admin@dscc.local` can do everything — DSCC, Police, Manufacturer, Citizen (ADR-W-025): repaired after every `migrate` and `docker compose up` (`SUPER_ADMIN_EMAIL`, default `admin@dscc.local`), cannot be disabled or limited from the API, acts as a manufacturer (`X-Act-As-Manufacturer`) and as a citizen (`X-Act-As-Citizen`, also signs in on the citizen portal), every use audited; pickers in both portals. Open: whether Keycloak's citizen sign-in flow sends the super admin a code (test S6); the `admin@dscc.local` Keycloak user is created only when `SUPER_ADMIN_PASSWORD` is set in `.env`
- Also done: F1 adds `finance 0014` (`content_hash` on the statement batch); F2 also refuses a cash refund after the day is closed; F6 lets a colleague of the same manufacturer see the pictures; F8 adds `licence_days_left` to `/fleet/portal/me/`

### B. Waiting for a decision, data or a later sub-phase (not fixable now)
- DSCC data: Bangla names for areas (W0.1); treasury BIN and address, channel logos (W3.1); real statement formats and channel adapters (phase I); real SMS and push providers (phases I, M); the serial format with a payee code for the treasury to confirm (W3.1 gap 6).
- Later sub-phases: `POLICE_DIVISION` scope and police divisions in the header (W6.1); fees and the notification matrix in the generic settings registry; the FINE fee itself (W10.1); chassis-misuse protection (future).
- Needs a decision: a manufacturer admin user created together with the manufacturer (W4.1 gap 1: who sets the password, which e-mail); SLA, reminder or escalation for chassis waiting at a review step (W4.2 gap 1); approving re-checks the licence (W4.2 gap 4); a wrongly disapproved chassis (W4.2 gap 3); an import that can update drafts (W4.1 gap 5); signing in by a second mobile number needs Keycloak changes (W2.1 gap 1); credit note and undoing what a refunded payment unlocked (W3.2 gap 8); a channel master page in Settings (W3.1 gap 8); pagination for the capped lists (W3.2 gap 7, W4.2 gap 6); the statement "missing" check beyond the statement day (W3.2 gap 5).
- Needs a server: production with two origins, Keycloak issuer and MinIO CORS (W1.3 gap 1).
- Your own clean-up (outside the repo or destructive, so not done by me): move `admin_credentials.md`, `dist-release/`, `claude-code-autopilot/` out of the project folder; remove the old `QR_SIGNING_PRIVATE_KEY` from `.env`; the dev database still holds the retired `approver.senior` user and the junk roles `zone_clerk_*`, `senior_approver`; clean the imported areas in Settings → Geography → Areas; production keeps `bootstrap_admin` besides `SUPER_ADMIN_*`; check production phone numbers for duplicates before `iam 0011`; set a licence on every manufacturer made by the staff Excel import (their chassis cannot be picked without one).
- e2e: `make e2e` has not been run since W2.1 (you declined); specs missing for W2.1 (second sign-in, counter link), W2.2, W3.2, W4.1, W4.2.

### C. Manual tests — the complete list (Revision W, W0.1 → W5.2, and the super admin), written 2026-11-27
Do them in this order. Tick the box and write the result (date, what you saw, anything wrong) after each; a failed test becomes a bug line under its sub-phase. Older Revision R / Phase 0–5 manual tests stay in their sub-phase sections and in section D at the end of this file.

**Before you start (once)**
1. `git pull`, then `make up`, `make migrate`, `docker compose exec backend python manage.py seed_permissions`, `seed_roles --add-missing`, `seed_settings`, `seed_policies`, `seed_templates`, `seed_fleet_masters`; `make seed-dev-users`; `docker compose restart worker beat`.
2. Addresses: citizen portal `http://localhost:8080`, officer portal `http://localhost:8090/officer/`, Mailpit (login codes, SMS text) `http://localhost:8025`, Keycloak `http://localhost:8081`.
3. Accounts (staff sign in at the officer address; the dev users use `DEV_SEED_PASSWORD` from your `.env`, nothing here prints it):

| Who | Account | Role |
| --- | --- | --- |
| Super administrator | `admin@dscc.local` (password from `SUPER_ADMIN_PASSWORD` in `.env`) | `super_admin` |
| DSCC administrators | `shiblyahmed28@gmail.com`, `sis.sumon@gmail.com` | `dscc_admin` (+ CRO, operator) |
| DSCC counter operator | `operator@dscc.local` | `data_entry_operator` |
| DSCC verification officer | `reviewer@dscc.local` | `verification_officer` |
| DSCC officer | `officer@dscc.local` | `officer` |
| Police administrator | `police.admin@dscc.local` | `police_admin` |
| Police countersigner | `traffic@dscc.local` | `police_countersigner` |
| Police viewer | `police@dscc.local` | `police_viewer` |
| Manufacturer administrator | `manufacturer.admin@dscc.local` (Sample Motors) | `manufacturer_admin` |
| Citizen | one you sign up in W2.1 | citizen |

**S. Super administrator `admin@dscc.local` can do everything (ADR-W-025)** — do these first
- [ ] **S1 The account is guaranteed.** `docker compose up -d seed-admins`, then `docker compose logs seed-admins | tail`: it says `super admin admin@dscc.local: ok` (or `repaired`). Sign in at `http://localhost:8090/officer/` as `admin@dscc.local`: the header shows your name, every menu group is there, including the Manufacturer group (Models, Chassis, Import). Result: _pending_
- [ ] **S2 DSCC and Police settings and users.** Settings shows the DSCC, Police and System tabs (a DSCC administrator sees no Police tab; check once as `shiblyahmed28@gmail.com`). Users → create a DSCC user, a police user and a manufacturer user (pick the organisation); all three are accepted. Result: _pending_
- [ ] **S3 Acts on every task (the countersign rules do not apply to the super administrator, W6.2).** `make simulate-application PAUSE=0` (or file one by hand) and stop it at the police inspection: open the Inbox as `admin@dscc.local` and approve the inspection and the countersign tasks (police steps) and the DSCC verification and CRO tasks. Result: _pending_
- [ ] **S4 Takes the money of both payees.** On Payments record a pay order for a DSCC invoice (it is paid) and for a fitness invoice (the treasury's; it is paid too). Result: _pending_
- [ ] **S5 Acts as a manufacturer.** Open Manufacturer → My models: you are asked which manufacturer to act as; choose Sample Motors; a yellow banner says "You are acting as the manufacturer …". Add a model, open Chassis and Import chassis list (the pages work as the manufacturer's). Press "Stop acting as this account": the picker returns. Settings → Audit log shows the changes as `iam.act_as_manufacturer` under your name. Result: _pending_
- [ ] **S6 Acts as a citizen.** First sign up a citizen (W2.1) so there is one. Open `http://localhost:8080`, sign in with `admin@dscc.local` (the code goes to Mailpit if Keycloak asks for one). After the sign-in the portal asks which citizen to act as: search by name or email, choose, and the banner "You are acting as the citizen …" shows. Open Profile, Apply (do the W5.2 Buy the form steps), Payments, Notifications: they are that citizen's. "Stop acting as this account" returns to the picker. The audit log has `iam.act_as_citizen` rows. Result: _pending_
- [ ] **S7 Nobody else gets this.** As a DSCC administrator open `http://localhost:8090/officer/manufacturer/models`: the page says it is for manufacturer accounts (no menu entry either). A police administrator and the manufacturer administrator see no "act as" picker. A staff account on `http://localhost:8080` still gets "This account cannot be used for this portal". Result: _pending_
- [ ] **S8 The account is protected.** As another administrator open Users → `admin@dscc.local`: Disable is refused with "designated super administrator account"; ending its `super_admin` role is refused too. Result: _pending_
- [ ] **S9 Repair (dev only).** `docker compose exec backend python manage.py shell -c "from apps.iam.models import UserRole; import datetime; UserRole.objects.filter(user__email='admin@dscc.local', role__code='super_admin').update(valid_to=datetime.date.today()-datetime.timedelta(days=2))"`, check you lose access, then `docker compose up -d seed-admins` (or `make migrate`): access is back. Result: _pending_

**W0 Baseline**
- [ ] **W0.1-1** Counter application (New counter application → Sell the form → Form-1): in the owner step pick an area: the ward and zone fill in. **W0.1-2** Settings → Geography → Areas lists areas per ward. **W0.1-3** Create a garage inside a counter application. Result: _pending_
- [ ] **W0.2** Read `ABOUT.md` and the ADR list (ADR-W-000 … ADR-W-025) and confirm they match what you decided. Result: _pending_

**W1 Organisations and access**
- [ ] **W1.1-1** Sign in as `police.admin@dscc.local`, create a police inspector: works. Try to create a DSCC user: refused. **W1.1-2** The super admin from `.env` signs in (see S1). Result: _pending_
- [ ] **W1.2-1** As a DSCC administrator change a DSCC setting (for example "Decision deadline warnings") from tomorrow: today's value is unchanged and the history shows both. **W1.2-2** As `police.admin@dscc.local` Settings shows only the Police tab; change the booking mode. **W1.2-3** The DSCC administrator sees no Police tab. Result: _pending_
- [ ] **W1.3** Open `http://localhost:8080` and `http://localhost:8090` on a laptop and a phone (`BIND_HOST=0.0.0.0`, your LAN address); a police user sees the police logo and header text; a DSCC officer opening `http://localhost:8080/officer/` is sent to port 8090; a plate QR opens on 8090; a password-setup email link points at 8090. Result: _pending_

**W2 Accounts and notifications**
- [ ] **W2.1-1** Sign up with a mobile number (read the code in Mailpit as "SMS to +880…"), set a password, sign in with `01…`. **-2** Sign up with an email and sign in. **-3** The same mobile again: a neutral answer, no second account. **-4** Forgot password for both. **-5** At the counter file an application for an owner with a mobile number: the SMS (Mailpit) holds a link, open it, set a password, sign in. **-6** Add a second contact on the home page. Result: _pending_
- [ ] **W2.2** Settings → Notification matrix: switch SMS on for "Application approved" × "Applicant"; approve an application whose owner has a mobile: the text is in `/officer/dev/sms-outbox`; switch it off and approve another: no SMS; a clerk is refused the matrix page. Result: _pending_

**W3 Money**
- [ ] **W3.1** As a citizen pay an invoice with each of the nine online buttons (the mock checkout names the channel); "over the counter" and "pay order" explain the payee and the invoice number; a DSCC operator records a pay order for a DSCC invoice (paid, receipt names DSCC) and is refused for a fitness invoice; a police operator records one for a fitness invoice and does not see DSCC invoices; two Mushaks, one per payee, have separate serials. Result: _pending_
- [ ] **W3.2** A counter operator pays a registration fee by bKash (mock) and asks a refund with a reason; an administrator approves it; a third person records the payout (invoice shows REFUNDED); `make mock-statement CHANNEL=bkash DATE=$(date +%F)`, upload it on Reconciliation: two exceptions, explain both, the batch is Reconciled; Counter day: count, close (note if different), verify as another person; cash after closing is refused; the dashboard revenue has no "interim" label; try a partial refund and a cash refund in the drawer. Result: _pending_

**W4 Manufacturers and chassis**
- [ ] **W4.1** `make_manufacturer_sample --manufacturer "Sample Motors" --out /tmp/mfr` and `docker compose cp backend:/tmp/mfr .`; as `manufacturer.admin@dscc.local` the Manufacturer menu has three pages; add model `SM-4P` if missing; Import chassis list with `chassis_list.xlsx` and `chassis_images.zip`: Check (10 rows, 50 pictures, no errors), Import, Submit the batch; as an administrator set the licence date of Sample Motors to yesterday (Settings → Manufacturers & models): the pages turn red and a new chassis is refused; add a new manufacturer with a licence and one seat count. Result: _pending_
- [ ] **W4.2** A verification officer opens Chassis review: verify most rows, return one with a reason, reject one; the manufacturer sees the reason, fixes it and submits again; the CRO approves part of the batch and disapproves one with a reason; in Form-1 an approved chassis is found, a rejected or unreviewed one is not, and a chassis of an unlicensed or expired maker is not pickable. Result: _pending_

**W5 Application lifecycle**
- [ ] **W5.1-1** `make simulate-application PAUSE=2`: every status from FITNESS_FEE_DUE to COLLECTED is printed. **-2** Open the printed officer tracker address as a DSCC administrator and reload between steps. **-3** As a citizen file an online application and buy the form: the application page shows the tracker with "Pay the fitness fee" and a Pay link. **-4** Withdraw works until the fitness fee is paid. Result: _pending_
- [ ] **W5.2-1 Online.** As a citizen: Apply → choose New e-rickshaw → the name and mobile are filled from the profile (change one) → "Continue to buy the form": the page shows the form fee (100, no VAT) and no application number yet. Press "Pay (test)": the number `APP-YYYY-NNNNNN` appears (in the notice and on the application page), Form-1 opens at the Vehicle step, and the status is "Form bought". Result: _pending_
- [ ] **W5.2-2 Receipt.** On the application page press "Download the form receipt": one page in Bangla and English with the receipt number, the payer name, the payee (DSCC), the amount and the **application number**. Result: _pending_
- [ ] **W5.2-3 Counter cash.** As `operator@dscc.local`: Applications → New counter application → type, name, mobile → "Cash at the counter" with a paper receipt number → "Take the fee and issue the number": the wizard opens and the application has a number. Leave the receipt number empty: refused. Result: _pending_
- [ ] **W5.2-4 Pay order.** Same dialog with "Pay order" (number, date, bank, branch): the number is issued; use the same pay order number again: refused as a duplicate. Result: _pending_
- [ ] **W5.2-5 Legacy paper form.** As a DSCC administrator choose "Paper form sold before the system", write a remark (at least 5 characters), "Mark as paid and issue the number": a number is issued, no payment or invoice exists (Payments and the dashboard revenue do not change). Without a remark: refused. As `operator@dscc.local` the option is not offered. Result: _pending_
- [ ] **W5.2-6 Report.** Open Applications → "Forms outside the system" (or `/officer/applications/forms-outside-system`): the paper form is listed with remark, who marked it and when, the mobile masked; the cash and online forms are not. Result: _pending_
- [ ] **W5.2-7 Form-1 needs the form.** In a second citizen account start an application and do not pay: opening `/apply/<id>/vehicle` goes back to the Buy the form page. Result: _pending_
- [ ] **W5.2-8 Fee split.** Submit Form-1 of a bought form and run it with `make simulate-application`-style steps (or by hand) to "Registration fee due": the registration fee invoice (10,000 or 8,000 by seats, plus VAT) is created only now, and the 30-working-day clock starts when it is paid, not at submit. Result: _pending_
- [ ] **W5.2-9 Validity.** Settings → DSCC → Registration: set "Form validity after purchase" to 1; buy a form: the application page says "Submit Form-1 by …". Two days later (or run `docker compose exec backend python manage.py shell -c "from apps.workflow import forms; import datetime; print(forms.expire_forms(datetime.date.today()+datetime.timedelta(days=3)))"`) the unsubmitted form is Cancelled; a submitted one is not. Set the setting back to 0. Result: _pending_
- [ ] **W5.3-1 Bangla rule.** At the counter (or as a citizen) start Form-1 and type English letters in the Bangla name: "Write this in Bangla" appears under the field and the step cannot be saved as complete; Bangla letters, digits and punctuation are accepted; the English name, mobile and NID take English. Settings → DSCC → Registration → "Input language" set to BN_EN: English letters are accepted; set it back. Result: _pending_
- [ ] **W5.3-2 Education and battery.** The education list shows None, PSC, JSC, SSC, HSC, Diploma, Honours, Masters, PhD, Other; choosing Other shows a text box. On the Vehicle step the Battery panel takes a serial number and a capacity (Ah); a capacity of 0 or letters is refused. Result: _pending_
- [ ] **W5.3-3 Pictures and signature.** On the Documents step upload a 200×100 picture as the NID copy: refused with its size and the minimum; upload a blurred photo: a yellow "may be blurred" warning (the application can still be submitted); upload a PDF as a photo or as the signature: refused ("must be an image"); upload a real signature on white paper and two sharp photos: accepted. Result: _pending_
- [ ] **W5.3-4 Form-1 PDF.** Submit Form-1 on your phone in Bangla; the status becomes "Fitness fee due". Open "Form-1 (PDF)" on the application page (citizen and the officer's detail page): it is Schedule I with items 1–17, the declaration, your signature picture and the date, the NID shown as dots and the last four digits. Put it next to the Gazette form (`docs/legal/SRO-384-Law-2026-e-rickshaw-rules-bn.pdf`, Schedule I) and note every difference. Result: _pending_
- [ ] **W5.3-6 Full address.** In the owner and the driver person form, Present address and Permanent address each have "Full address" (পূর্ণ ঠিকানা): write the house, road and block in Bangla (English letters are refused). Pick the area (the ward fills in) or change the ward; save. Open Form-1 (PDF): items 7 and 8 read "<full address>, <area>, ওয়ার্ড নং <ward number in Bangla digits>". Result: _pending_
- [ ] **W5.3-7 Form-1 language.** Read the whole Form-1 PDF: every label, hint, the declaration, the date and the signature caption are Bangla. English letters appear only in what comes from the data: items 2 (English name), 10 (NID), 12 (manufacturer and model), 13 (chassis), 14 (motor), and values such as the application number, insurance policy number and receipt number. Result: _pending_
- [ ] **W5.3-5 Settings.** Change "Document photo minimum width/height" and the blur limit in Settings and repeat W5.3-3: the new limits apply at once; blur limit 0 switches the warning off. Result: _pending_
- [ ] **W6.1-1 Slots.** Log in to the Officer portal as `inspector@dscc.local` (police inspector): Inspection slots → pick the Wari place, type two future dates, 10:00–13:00, 3 at a time → Publish: two slots appear with "3 of 3 free". Result: _pending_
- [ ] **W6.1-2 Book and confirm.** As a citizen with an application whose fitness fee is paid (mock payment), open the application: the "Inspection time" panel shows the division and the slots; take one: "Waiting for police". As `inspector@dscc.local`: Inspection bookings → Confirm: the citizen's page shows "Confirmed" with date, time and place and the status is Inspection Scheduled; the citizen got an in-app message (and an email in Mailpit). Result: _pending_
- [ ] **W6.1-3 Ward map.** As `police.admin@dscc.local`: Police divisions → every ward has a division and "To review"; change one ward to another division and press Confirm on a few; the division list shows how many wards are still to review. Result: _pending_
- [ ] **W6.1-4 Propose dates, move, no-show.** As a citizen (fee paid, no slot free or set Settings → Police → Booking mode to "Proposed dates only") propose two dates; as the inspector confirm with a place and one of those dates; move it to another time with a reason (the citizen is told); after the time has passed press "Did not come" (it works only after the start) and book again. Result: _pending_
- [ ] **W6.1-5 Reminders.** Confirm a booking for tomorrow and, in the worker, run `docker compose exec backend python -c "from apps.police import jobs; print(jobs.send_reminders())"`: one reminder is sent for the day before and, within 2 hours of the start, one more; running it again sends nothing. Result: _pending_
- [ ] **W6.2-1 Inspect.** As `inspector@dscc.local` open an application with a confirmed booking (W6.1-2): Inspection page → the "Application and checks" panel shows the applicant, the booking, the documents (open one in the viewer), the NID as dots and the last four digits, and the comparison table; a chassis the manufacturer listed shows "Same" rows; change the applicant's colour (or use a hand-typed chassis) to see "Differs" tinted. Complete is disabled until you tick documents, NID and chassis. Result: _pending_
- [ ] **W6.2-2 Countersign rules.** With the default settings countersign as `traffic@dscc.local` (a different person): it works. Then make a second vehicle and, as an account holding both roles, try to countersign your own inspection: refused ("The officer who inspected may not countersign"); Police settings → turn "Same officer may countersign" on: it works. Turn "Same division only" on and use a countersigner with a division scope of another division: refused. Result: _pending_
- [ ] **W6.2-3 Form-4.** After countersign the application is "Registration fee due". Open the fitness certificate PDF (Fitness → certificates, and as the citizen if Settings → Police → "Citizen can see Form-4" is on): put it next to the Gazette Schedule IV (`docs/legal/SRO-384-Law-2026-e-rickshaw-rules-bn.pdf`): certificate no., date, registration no. (blank until registration), chassis no., the five items only, "fit until", both signature blocks. Note every difference. Result: _pending_
- [ ] **W6.2-4 Fail and re-inspect.** Fail a horn (45 dB): a defect notice is made and the application is "Fitness failed". With "Re-inspection allowed" off (default) the citizen cannot book again; turn it on (max 1), book again, confirm, inspect (a second fitness invoice appears when "fee again" is on), fail again: a third try is refused. Result: _pending_
- [ ] **W7.2-1 Both plates.** Settings → DSCC → Plate template: print a plate as DSCC (yellow, green band) and print again as **Gazette Form-3** (white text on the zone colour, E-RICKSHAW, the plate number, QR); compare the Form-3 with Schedule III in `docs/legal/` and note every difference. The first plate and card are free; a second print asks for the print fee. Result: _pending_
- [ ] **W7.2-2 Zone source.** Settings → DSCC → Zone source: leave GARAGE and approve an application whose owner lives in another zone: the plate has the garage's zone letter and colour; switch to OWNER_ADDRESS for the next one: it has the owner's zone. Result: _pending_
- [ ] **W7.2-3 Handover with the code.** Approve and issue an application, print the plate and card, then as `collection@dscc.local` open the Collection task: **Send the code** (SMS: read it on the mock outbox `/dev/sms-outbox`; Email: Mailpit), type a wrong code once (it is counted), then the right one with the items ticked: the application is "Collected", the log shows items, officer, channel and the wrong try; the owner gets a message. Try approving the task with the normal button: refused. Result: _pending_
- [ ] **W7.2-4 Documents with the number.** Open Form-4 and Form-1 of that application: both show the registration number. As the citizen: the card and the Blue Book are not offered for download until Settings → DSCC → Citizen allows them. Result: _pending_
- [ ] **W7.1-1 Full path.** Create an application, pay the fitness fee, book, inspect and countersign (as in W6), then as the citizen pay the registration fee: the application is "Under DSCC verification" and the officer's review page (`/approvals/:id`) shows the **Decision clock** (30 working days) and the **Automatic checks**. Result: _pending_
- [ ] **W7.1-2 Verify and garage.** As `verify@dscc.local` (verification officer): mark the documents and NID verified, press **Run the checks again**, then **Change garage** to another approved garage with a reason; the page shows the new zone's officers' view afterwards and the status history lists the change. Approve. Result: _pending_
- [ ] **W7.1-3 Return from the CRO.** As the CRO press Return with a reason; as the citizen correct and resubmit; the application comes back to the CRO (not to verification) and no fee is asked again; approve: "Registered". Result: _pending_
- [ ] **W7.1-4 Reject and appeal.** Reject another application as the CRO: the citizen has a letter within 7 working days; in Finance → Refunds a refund request for the registration fee waits for the administrator, who cannot approve it until the 10 working days (or the appeal) have passed. Appeal as the citizen and overturn as an administrator: the verification step reopens for a different officer and the refund request is closed. Result: _pending_
- [ ] **W7.1-5 Fee deadline.** Settings → DSCC: deadline 5 days, reminder 2 days, automatic cancel on; leave a registration fee unpaid and run `docker compose exec backend python -c "from apps.workflow import regfee; print(regfee.run())"` on the due date and the day after (time-travel in a shell): one reminder, then the application is cancelled and the chassis is free again. Result: _pending_
- [ ] **W7.1-6 Straight-through.** Switch "Straight-through to the CRO" on: an application whose NID is verified skips verification; one whose NID is not verified (or whose check failed) still waits for the verification officer. Result: _pending_
- [ ] **W6.3-1 Reminders.** In the dev stack pick a registered vehicle, then in `docker compose exec backend python manage.py shell` set its certificate to end in 30 days (`from apps.compliance.models import FitnessCertificate as C; from datetime import timedelta; from django.utils import timezone; c=C.objects.filter(status="VALID").first(); c.valid_until=timezone.localdate()+timedelta(days=30); c.save()`) and run `from apps.compliance import jobs; print(jobs.fitness_renewal_reminders())`: one reminder; run again: none. The owner's bell (and Mailpit, if email is on) shows "Renew your fitness: 30 days left". Result: _pending_
- [ ] **W6.3-2 Renew end to end.** Sign in as that owner (Citizen portal, My e-rickshaws): the fitness line says it ends soon and shows **Renew fitness**; press it: an application FIT-… opens at "Fitness fee due"; pay (test button), book a slot, then as `inspector@dscc.local` confirm, inspect (three ticks) and as `traffic@dscc.local` countersign. Result: the application is "Collected"/done, the new Form-4 (Fitness → certificates) is valid for 12 months from today, and My e-rickshaws says valid. Result: _pending_
- [ ] **W6.3-3 Too early, and expired.** A vehicle whose certificate ends in 200 days: **Renew fitness** is not offered. Set a certificate's `valid_until` to yesterday and run `jobs.expire_certificates()`: My e-rickshaws shows a red alert "may not operate", the public verify page (scan the plate QR) says not eligible, and **Renew fitness** still works; after the countersign it is eligible again. Result: _pending_
- [ ] **W6.3-4 Police dashboard.** As `inspector@dscc.local` (scope ALL) open Police dashboard: the numbers agree with Inspection bookings (waiting, today), Fitness (countersign queue) and the vehicles list (expiring, expired). Give an officer a `POLICE_DIVISION` scope for one division only: they see only that division's numbers and one row in "By division". A DSCC officer (CRO) cannot open the page. Result: _pending_
- [ ] **W6.3-5 Police map.** Open Police map: division outlines, the four "P" inspection places (placeholders), garages as circles coloured by the worst fitness state with counts in the popup. Untick "Valid": only garages with expiring or expired vehicles remain. In Police divisions → Inspection places move one place (latitude, longitude) and see it move. Result: _pending_
- [ ] **W6.3-6 Simulate a year.** `make simulate-days DAYS=340` writes to the dev database (future events): prefer the rolled-back run in the W6.3 report, or accept the extra `fitness.renewal_due` events. Result: _pending_
- [ ] **W6.2-5 Checklist editor.** As `police.admin@dscc.local` open Police → Inspection checklist: the 10 items of v1; New version → remove "Tyres", set a start date after today, publish; try removing "Brake system": refused (the five Schedule IV items must stay). An inspection started before the start date keeps v1. Result: _pending_


#### Follow-ups from the Phase W5 audit (2026-11-27; report `docs/reports/audit-phase-W5.md`)
- [x] Staff screens for the automatic checks, the status history and the Rule 4(3) clock (the API returns them; no officer page shows them) [W7.1] — built in W7.1 (review panels and the clock on the task page)
- [x] A reversed or refunded form-fee payment does not cancel the application number (no reversal hook in `forms`) [W7.1 / finance] — fixed 2026-11-28 (TODO fixes): `workflow/reversals.py` cancels a bought, unsubmitted form and flags a submitted application `FORM_FEE_REVERSED`
- [ ] The vehicle and person profiles list at most 20 applications (`workflow/selectors.py`), the prompt says all numbers [W11.1]
- [x] `billing.capacity_of` falls back to 4 seats when the seats are unknown, which picks REG_4P [W7.1] — done in W7.1 (`REG_FEE_CAPACITY_UNKNOWN`, no guessed fee)
- [x] Re-inspection with "fee again" bills a new invoice (W6.2); [x] straight-through still counts a SKIPPED check as green [W7.1] (re-read at the gate in W7.1)
- [x] The Form-1 PDF is regenerated with the fitness certificate (W6.2); [ ] the layout still needs the side-by-side check with the Gazette (manual test W5.3-4)
- [x] The Bangla rule is not applied to charging-point and parking names, or to imports and seeds (they bypass the serializers) — fixed 2026-11-28 (TODO fixes): charging points and parking areas validated (test); imports and seeds still bypass the serializers (open)
- [ ] Imported areas without a Bangla name print their English name in items 7 and 8 of Form-1 (add Bangla area names in Settings → Geography)
- [x] No reverse-migration test for `workflow 0008`/`0009`/`reports 0003` — fixed 2026-11-28 (TODO fixes): cases in `core/tests/test_migrations_reverse.py`

### [x] W0.1 Clean baseline, data reset, area list (2026-11-25)
- [x] `make setup-dev` (pre-commit in the git-ignored `.tools/` venv + git hook); `make hygiene`/`make ci` use it
- [x] `purge_demo_data`: every garage and the SAMPLE manufacturers, models, chassis and batteries are removed; every number series restarts (fixes the `GAR-000001` collision / HTTP 500 on counter submit); NID checks and staff photo/signature links no longer block the purge; regression tests (garage collision, sample masters, NID check + staff files)
- [x] `import_areas --file … [--dry-run] [--skip-invalid]` command (service gets `skip_errors`); `docs/geo/derived/areas_draft.xlsx` imported: 630 areas created, 21 rows skipped
- [x] `make seed-demo` removed (returns with W12.1); stale e2e specs fixed (retired verify page, profiles texts, VAT/print-fee totals, payment number, checkout path, NID display by R2.2, chassis decision, manual-chassis button, driver area, dashboard label); e2e global setup now waits for the token and creates the E2E area; e2e runs with one worker and one retry
- [x] Dev DB purged, masters re-seeded, areas imported; `make ci` green (backend 1435 passed / 4 skipped, coverage 94.92 %, frontend 525 passed)
- **Gaps:** (1) the 21 skipped area rows: 2 repeated names (rows 162, 614) and 19 rows with no ward (rows 634–652, extraction leftovers such as "(Dhaka", "rishna"); the file still holds low-confidence names ("oad", "rter") that were imported because they have a ward: the human should clean Settings → Geography → Areas; (2) areas have no Bangla names; (3) the e2e suite is intermittently red under the full run (see Bugs); (4) `docs/images/` changes (police logo, icon, `backup/`) are the human's and are not part of this commit.
- **e2e result:** 5 full runs: 34 of 36 passed at best (serial); the failing specs differ per run (counter application, citizen sign-up/apply, settings, auth-citizen) and every one passes when run alone; the last run (one retry) 32 passed, 2 flaky, 2 failed (`applications:32`, `citizen-apply`). Citizen sign-up waits for Keycloak mail: check `EMAIL_MODE=mailpit` and the Gmail caps in `.env` before the next run. **`make e2e` is therefore not green: carried into W0.2/W12.2.**
- **Bugs:** found and fixed: purge left sample garages with an emptied `GAR` series (500 on counter submit); purge failed on `person_nid_check` and staff signature files; e2e global setup never created the E2E area (401: token not stored yet); stale e2e specs listed above. Open: see e2e note in CHANGELOG `[W0.1]`.
- **Manual tests (human):** (1) counter application: pick an area, the ward and zone fill in; (2) Settings → Geography → Areas lists areas per ward; (3) create a garage in a counter application. Result: _pending_.

### [x] W0.2 Re-baseline the docs to Revision W (2026-11-25)
- [x] `_merge/AGENTS.md` merged (the "Revision W" line) and `_merge/` deleted
- [x] Superseded line on R6.1, R7.1, P4.3, P5.4, P5.5, P6.1–P6.3, P8.x, P9.x
- [x] `DATABASE.md` rewritten from the code (real table names, 96 tables) with the W design tables marked `[W<id>]`
- [x] ADR-W-001…013 in `docs/DECISIONS.md` (organisations, workflow, payees, request numbers, chassis approval, handover OTP, Gazette forms, settings split, notifications, ports, driver licence, enforcement, retirements)
- [x] W banners and sections in BUSINESS_RULES (§11), RBAC (§9), API (§14), SECURITY (§11), WORKPLAN, REVISION_R, ARCHITECTURE, UI_GUIDE, GLOSSARY, ABOUT; this file lists every W sub-phase with its scope
- [x] Retired in code (reversible migrations `core/0010`, `fleet/0012`): `QR_SIGNING_PRIVATE_KEY` and `fleet_qrtoken.signature`; rules `SEAT_CAPACITY_DEFAULT` (seats must be given), `FIRST_ISSUE_PRINT_FEES`, `RENEWAL_INCLUDES_PRINT_FEES` (first issue and renewals carry no print fees); dev role `senior_approver`; `GARAGE_LICENCE` stays hidden from the UI
- [x] Repo tidy: `claude-code-autopilot/` untracked and git-ignored (the folder stays on disk: move it out of the project by hand); `dist-release/` and `admin_credentials.md` were already ignored
- [x] 38 backend tests updated to the new behaviour (totals 11,615 / 5,750, no print lines, seats required); e2e totals updated; worker and beat restarted on the new code
- **Gaps:** (1) ABOUT.md, RBAC.md, API.md and BUSINESS_RULES.md carry W sections and banners but their older sections are kept as history until the building sub-phase rewrites them; (2) the dev database still has the retired `approver.senior` user and role; (3) `make e2e` is intermittently red (see W0.1); (4) `admin_credentials.md`, `dist-release/` and `claude-code-autopilot/` are still on disk inside the project folder (git-ignored): move them out by hand; (5) your local `.env` may still hold `QR_SIGNING_PRIVATE_KEY` (ignored).
- **Bugs:** found and fixed: `seed_dev_users` lost its `handle` decorator while removing the senior role (caught by tests); Celery worker kept the old rules in memory and stopped issuance until restarted (restart `worker` and `beat` after pulling W0.2).
- **Manual tests (human):** read ABOUT.md and the ADR list (ADR-W-000…013) and confirm they match the decisions. Result: _pending_.

### Revision W — the remaining sub-phases, in order (scope from each prompt; detail in `docs/prompts/W*.md`)
Legend as above. ★ = strongest model plus a reviewer session. Order and dependencies: `docs/REVISION_W.md` §9. After W12.2 comes Phase 7 (P7.1–P7.4).

#### [x] W1.1 — Organisations, organisation-scoped roles and admins ★ (2026-11-25)
- [x] `iam_organisation` (DSCC, POLICE, TREASURY, CITIZEN seeded; one per manufacturer later); migrations `iam/0008` (schema), `iam/0009` (role mapping + users into organisations), `iam/0010` (check constraint + kind triggers), `notify/0002` (audience codes); all reversible
- [x] Organisation on users (required, `rank_bn/en`) and `organisation_kind` + `is_org_admin` on roles; a role fits only users of its kind (service check + database trigger; a citizen holds no role)
- [x] Scope types `POLICE_DIVISION` (valid ids from W6.1) and `MANUFACTURER`; `scoping.own_organisation` (admin views) and `scoping.organisation_queryset` (organisation-owned data)
- [x] 18 default roles; Revision R codes renamed everywhere (registry, seeds, policies, notification audiences, dashboard, ~40 test files, e2e); new roles collection_desk, report_viewer, police_admin, police_operator, manufacturer_admin, manufacturer_user
- [x] Delegation: org admins create/edit/disable users and roles only inside their organisation (foreign objects are 404; services raise `ORG_FORBIDDEN`), only roles of their own kind, only permissions they hold (`PERMISSION_CEILING`); `org.user_manage` required to act on other accounts; manufacturer roles are the super admin's; organisations are created or edited by the super admin (`org.manage`); staff profile, signature, photo, posting and login-event routes scoped too
- [x] `/iam/me/` header data (organisation, rank, designation, roles in force, unit); `SUPER_ADMIN_EMAIL` / `SUPER_ADMIN_PASSWORD` seeded by `seed_super_admin` (dev and prod compose; never printed)
- [x] UI: users page organisation column, form organisation + rank fields with kind-filtered roles, roles page organisation kind; audit coverage walker over the admin services; ADR-W-014
- **Review (phase-reviewer ★):** FAIL on first pass: HIGH profile/signature/photo/postings routes not organisation-scoped; MEDIUM login events unscoped, `org.user_manage` unused, manufacturer roles shared by all manufacturers, e2e label, prod compose without the super admin seed. All fixed with tests; LOW: audit walker widened to offices and profiles, seed_super_admin refuses a non-DSCC user; open LOW: offices are not organisation-scoped (reference data, W1.2), granting a role does not apply the permission ceiling (no escalation today).
- **Gaps:** (1) `POLICE_DIVISION` scope cannot be granted until W6.1; (2) `dscc_admin` still holds every permission (DSCC settings groups arrive in W1.2); (3) Treasury organisation has no users by design; (4) migration `iam/0009` ends police-role assignments on mixed DSCC accounts (demo data only; the reverse does not restore them); (5) the dev DB keeps the old e2e junk roles (`zone_clerk_*`, `senior_approver`); (6) production keeps `bootstrap_admin` besides the new `SUPER_ADMIN_*`; (7) `make e2e` stays intermittent (W0.1); (8) existing environments must re-run `seed_all` (the compose one-shot does) and restart `worker` and `beat`.
- **Bugs:** found and fixed: profile routes across organisations (review); notification audiences kept the old role codes; the DSCC admin lost sight of `super_admin` (intended, tests updated). None open.
- **Manual tests (human):** (1) sign in as a police admin (`police.admin@dscc.local`, password = `DEV_SEED_PASSWORD`; run `make seed-dev-users` first), create an inspector; try to create a DSCC user (refused); (2) sign in as the super admin from `.env` (`SUPER_ADMIN_EMAIL` / `SUPER_ADMIN_PASSWORD`, then `docker compose up -d seed-admins`). Result: _pending_.

#### [x] W1.2 — Master settings split: DSCC, Police, System (2026-11-25)
- [x] `core_setting` versioned (`owner_org`, `effective_from/to`, `reason`; overlap forbidden by an exclusion constraint; migration `core/0011`, reversible); number format, plate, card, signatory, BIN and chassis-field settings now read and save through `core/settings_store` (history per key)
- [x] Registry `core/settings_registry.py` (type, default, choices, bounds, bn/en label and help, group, permission); every key of the prompt seeded by `seed_settings` (in `seed_all`): 13 DSCC, 10 Police, 7 System
- [x] `change_setting` (from today or later, dry run, audit, reuses `core/versioning`), `GET /core/settings/`, `/{key}/history/`, `/{key}/versions/`; the API lists and accepts only what the caller's group permission allows (others: 404)
- [x] Permissions `settings.dscc.registration|citizen|licence`, `settings.police.fitness|countersign|assignment`, `settings.system`; `dscc_admin` no longer holds Police or System settings, `police_admin` holds the Police ones; org admin roles receive new defaults on every seed
- [x] Settings hub with DSCC / Police / System tabs (a tab shows only when the user may change something in it), generic registry forms with history and a dated, dry-run change dialog; menu and route accept any settings permission; bn/en strings
- [x] Tests: registry integrity, validation, version selection by date, same-day correction, dry run, DB no-overlap, per-group permission matrix, number-format history, roles; frontend: draft conversion, registry rendering, change dialog, hub tabs
- **Review:** self-review against the prompt and AGENTS.md §4–5 (not ★): every write audited; no regulated value in code; the structured settings keep their own permissions; no scope gaps found.
- **Gaps:** (1) the keys are recorded and audited but most are not read yet: later sub-phases act on them (`CITIZEN_PORT`/`OFFICER_PORT` in W1.3, booking and countersign settings in W6.x, `INPUT_LANGUAGE` in W5.3, citizen visibility in W5/W7); (2) `NUMBER_FORMAT` etc. are saved "from today" by their own pages (no date picker there); (3) fees and the notification matrix are still on their own pages, not in the generic registry; (4) `police_admin` cannot open DSCC pages (no `page.settings`) by design; (5) `make e2e` stays intermittent (W0.1).
- **Bugs:** none found; fixed on the way: `seed_roles` kept `police_admin` without the new police settings until an organisation admin role was made to receive new defaults.
- **Manual tests (human):** (1) as a DSCC admin open Settings → DSCC settings, change "Fitness validity"-like DSCC setting (e.g. decision warning days) from tomorrow and check history and that today's value is unchanged; (2) as `police.admin@dscc.local` (run `make seed-dev-users`) open Settings → only the Police tab, change booking mode; (3) the DSCC admin cannot see the Police tab. Result: _pending_.

#### [x] Gap fixes for W0.1–W1.2 (2026-11-25)
- [x] W0.1 open areas: `import_areas --min-confidence` leaves out rows the map reader was unsure about (86 of 651 stay in the file for review); the dev DB re-imported with 0.3: 550 areas, the unsure ones inactive
- [x] W0.1 e2e flakiness: the red runs after W1.1 were a dev stack **reset by hand** mid-run (the dev users vanished), not flakiness; on the restored stack the full suite is 35 passed, 1 flaky; that flaky spec exposed a **real wizard race** (overlapping uploads saved out of order, an older reply overwrote newer edits): saves are now serialised and keep newer local edits (`WizardPage.tsx`, regression test)
- [x] W1.1 low findings: granting a role applies the permission ceiling; offices are listed to DSCC users and the super admin only (tests)
- [x] W1.2 gap: the registration number format has an **effective date** (Settings → Registration number): `settings_store.schedule`, `save_format(effective_from)`, `get_format(on)`, scheduled version shown, tests
- **Not solvable now (still open):** Bangla names for areas (need DSCC data); `POLICE_DIVISION` scopes (W6.1); fees and the notification matrix in the registry (W3.1, W2.2); plate and card pages have no date picker (same pattern as the number format, add when DSCC asks); moving `claude-code-autopilot/`, `dist-release/`, `admin_credentials.md` out of the project folder (outside the repo: you do it); your `.env` may still hold `QR_SIGNING_PRIVATE_KEY` (ignored)

> **Phase W1 closed 2026-11-25 (tag `phase-W1`).** Phase gaps and pending manual tests are in CHANGELOG.md `[Phase W1 complete]`.

#### [x] W1.3 — Police branding, header user box, two portal ports (done 2026-11-25)
- [x] Organisation-aware branding: police users see the DSCC brand plus the police logo and "বাংলাদেশ পুলিশ (ট্রাফিক) / Bangladesh Police (Traffic)" (`OrgBrand`); DSCC staff and citizens see nothing extra; manufacturers show their name
- [x] Header user box: name (link to the profile), roles, rank or designation, zone or office, organisation (`headerDetails`, from `/iam/me/`)
- [x] Nginx two listeners: dev citizen `:8080`, officer `:8090` (`dev.conf.template`, `dev_common.conf`; envsubst of the two ports); each portal sends the other's paths across; `/q/<token>` on the officer port; API, Keycloak, files reachable from both
- [x] Prod template: second server block (officer origin on `8090`/`8453`), shared locations in `nginx.prod.common.inc.template`; the first block still serves every app, so one origin keeps working
- [x] `CITIZEN_BASE_URL` / `OFFICER_BASE_URL` (`apps/core/links.py`): emails and SMS, QR codes, setup-email redirects, payment return URLs; payment return validation accepts both portal origins
- [x] Keycloak: citizen client allows only the citizen origin, officer clients only the officer origin; dev CORS/CSRF for both ports; HMR websocket follows the page's port
- [x] `make nginx-test` (`nginx -t` for dev and prod); e2e on two origins (`two-ports.spec.ts`, citizen specs on `E2E_CITIZEN_URL`)
- **Gaps:** (1) production with two origins is configured but not tried on a server: Keycloak's issuer stays `PUBLIC_BASE_URL/auth` and file links are signed for `PUBLIC_BASE_URL`, so the officer origin calls them cross-origin (check CORS on MinIO and Keycloak web origins when you switch a real server to two origins; the default stays one origin); (2) a police logo is a built-in file for the POLICE kind, uploaded organisation logos (`logo_url`) arrive with W4.1; (3) the field app and CSP headers: there is no CSP header today, so nothing per-origin to change; (4) the header box shows the zone or office only, police divisions arrive with W6.1.
- **Bugs:** none open. Found and fixed: tests broke when the container env set the two portal URLs (tests now run single-origin by default, `conftest.py`).
- **Manual tests (you do, record the result here):** (1) open `http://localhost:8080` (citizen) and `http://localhost:8090` (officer) on laptop and phone (`BIND_HOST=0.0.0.0`, your LAN address); (2) sign in as a police user and check the logo and header text; (3) as a DSCC officer open `http://localhost:8080/officer/` and see the jump to port 8090; (4) scan a QR code: it opens on port 8090; (5) request a password setup email and check the link points at port 8090. Result: not done yet.

#### Follow-ups from the Phase W1 audit (2026-11-26)
- [ ] W6.x: `FITNESS_VALIDITY_MONTHS` is both a settings-registry key (W1.2) and a regulatory rule (`core/rule_schemas.py`): read one, remove the other (ADR-W-015)
- [x] `settings_store.ensure_base` has no test for two simultaneous first writes (the constraints would reject the second with a 500, not corrupt data) — fixed 2026-11-28 (TODO fixes): a second first writer now continues with version 1 (test)
- [ ] Receipt verify link `PUBLIC_BASE_URL/receipt/<token>` (`finance/receipts.py`) has no route in Nginx or the frontend; decide where the public receipt page lives (before W3.x payments)
- [ ] A full-flow e2e of a QR scan landing on the officer port (the redirect itself is tested)
- [ ] Optional: Content-Security-Policy header for both origins (P7.1 hardening)


#### Follow-ups from the Phase W2 audit (2026-11-26)
- [ ] e2e for W2.1: sign in a second time by typing `01…`, the second account for the same NID refused, the counter set-password link end to end (the specs written in W2.1 have never run; run `make e2e` first)
- [ ] W2.1: when the delivery task has exhausted its retries the counter set-password link is not re-sent automatically (a counter officer can file again or the citizen uses "Forgot password"); add a "send the link again" action if DSCC wants it
- [ ] W2.2: seed short Bangla SMS and push texts for the existing events (today they are copied from the in-app text on the first toggle); decide the wording with DSCC
- [x] W2.2: purge job for `notify_smsoutbox` (development only table; grows without limit with the mock provider) — fixed 2026-11-28 (TODO fixes): `notify.purge_sms_outbox` daily, `SMS_OUTBOX_RETENTION_DAYS`
- [ ] W7.2: the handover code adds the purpose `HANDOVER` to `iam_otp`


> **Phase W2 closed 2026-11-26 (tag `phase-W2`).** Phase gaps and pending manual tests are in CHANGELOG.md `[Phase W2 complete]`.

#### [x] W2.1 — Citizen accounts: email or mobile, OTP, password, one per NID ★ (done 2026-11-26)
- [x] `iam_otp` (hashed codes and link tokens), contact validators (mobile `01[3-9]…` → `+880…`, email, disposable-domain list file), OTP rules from settings (6 digits, 5 min, 5 tries, 60 s resend per purpose, 5 an hour per contact and per address)
- [x] APIs: `/public/citizen/code|signup|password-reset|set-password/`, `/iam/me/contact/code|confirm/`, `/person/persons/{id}/relink-account/`; old `/public/citizen-signup/` removed
- [x] Keycloak: users made by Django with the password (username = `01XXXXXXXXX` or email); citizen client uses the username/password flow; labels "Mobile number or email address"; realm no longer forces username = email
- [x] One per NID (existing neutral refusal + one-to-one `person`), one citizen account per mobile (partial unique index), officer relink with reason (audited, ends sessions)
- [x] Counter path: account for the owner after a counter submit (task, no code), one-time set-password link 24 h by SMS or email, never over a contact that belongs to another account
- [x] UI: register (contact → code → password), forgot password, set-password link page, add the second contact card; bn + en
- [x] Tests: backend 53 new/changed (validators, limits, expiry, tries, neutral answers, Keycloak failures, add contact, counter, relink); frontend 8; e2e specs rewritten (not run, see Manual tests)
- **Review (phase-reviewer, 2026-11-26): PASS WITH FIXES.** Fixed: counter link no longer marks the NID link verified; mobile username is the form people type; one conditional update for the try counter + lockout audit; delivery through a worker task (no timing oracle); Keycloak first when adding an email; a lost set-password link is re-sent on retry and a Keycloak orphan adopted; relink scope + session logout; 409 → `ACCOUNT_EXISTS`; placeholder domain refused; inactive account refused at the link; token removed from the address bar; throttle 60/h per address.
- **Gaps:** (1) signing in by the *second* contact works only for an email (Keycloak signs in by username or email); a mobile added to an email account is for messages only; (2) citizens made before W2.1 have no password and must use "Forgot password" (no automatic notice); (3) the real SMS provider is W2.2 (the mock sends a mail "SMS to +880…" to Mailpit); (4) no automated e2e of a *second* sign-in by typing `01…` and none of the counter link end to end (the e2e specs were written but not run); (5) the counter contact is unproven: the account link stays unverified until an officer checks the NID copy; (6) the OTP code travels in the worker queue (Redis, internal) for a few seconds; (7) a relink test for an out-of-scope account is missing (the check is in the view); (8) the migration adds a unique index on citizen phones: check production data for duplicates first.
- **Bugs:** none open. Found and fixed in review: see above.
- **Manual tests (you do, record the result here):** (1) sign up with a mobile number: read the code in Mailpit (`SMS to +880…`), set a password, sign in with `01…` and the password; (2) sign up with an email, sign in; (3) try the same mobile again: neutral answer, no second account; (4) forgot password for both; (5) at the counter, file an application for an owner with a mobile number: the SMS (Mailpit) holds a link, open it, set the password, sign in; (6) add the second contact on the home page. Result: not done yet.

#### [x] W2.2 — Notification matrix, SMS adapter, push placeholder (done 2026-11-26)
- [x] `notify_event` catalogue (47 events, bn/en names, module), filled from the code by `seed_templates` and by the matrix; a test scans the source for `emit("…")` and fails on a missing code or name
- [x] Matrix: `GET /notify/matrix/`, `PUT /notify/matrix/cell/`; page Settings → Notification matrix (events × recipients × EMAIL/SMS/IN_APP/PUSH, add a role or organisation column); permission `notification.manage` (super admin, DSCC admin only); every change audited; a channel switched on gets a text copied from the in-app text
- [x] Recipient kinds `ROLE:<code>` (any zone) and `ORGANISATION:<code>` added to the existing audiences
- [x] SMS adapter: `send(to, text, sender)`; providers `mock` (outbox table + page `/dev/sms-outbox`, still mailed to Mailpit), `bulksmsbd` and `sendmysms` stubs raising `NotConfigured` (message stays queued and retries); masked sender setting `SMS_SENDER_NAME` (default DSCC); `SMS_TEST_ENGLISH`
- [x] Push placeholder: channel PUSH, status `PENDING_DEVICE` (stored, never sent), `notify_device` + register/remove API (token kept as a hash)
- [x] Tests: backend 20 new (catalogue completeness, permission, toggle-then-SMS-in-outbox, off switch + audit, refusals, role/organisation audiences, providers, retry on NotConfigured, English SMS, language fallback, dev outbox 404, OTP SMS in outbox, push pending, devices); frontend 8
- **Gaps:** (1) real SMS and push providers (phase I and M); (2) a column added in the matrix page exists only until the page is closed, unless a cell in it is switched on (rules are the stored thing); (3) templates for events of later sub-phases are added by those sub-phases (one builder + one name line each); (4) the permission is `notification.manage` for the matrix while texts and rules keep `notification.templates_manage`; (5) the matrix cannot yet be tried in the real stack end to end: no e2e was written or run for W2.2 (you declined e2e runs); (6) SMS texts copied from in-app text may exceed 160 characters: the templates page warns, an admin shortens them.
- **Bugs:** none open. Found while building: `beforeEach(() => mock.mockReset())` returns the mock, and vitest then calls it as a teardown (fixed in the two new test files).
- **Manual tests (you do, record the result here):** (1) as DSCC admin open Settings → Notification matrix; (2) switch SMS on for "Application approved" × "Applicant"; (3) approve an application whose owner has a mobile number (or file a counter application: the W2.1 link SMS also lands there) and open `/officer/dev/sms-outbox`: the text is there; (4) switch it off and approve another: no SMS; (5) as a clerk the matrix page and `/notify/matrix/` are refused. Result: not done yet.

#### [x] W3.1 — Payees and payment channels ★ (done 2026-11-26)
- [x] `finance_payee` (DSCC, GOB_TREASURY with their organisations); payee on fee types (fitness → treasury, all others → DSCC) and invoices (one payee per invoice, mixed lines refused); `finance_channel` master with the 11 buttons (bKash, EkPay, six banks, DBBL Nexus and Card, over the counter, pay order); migrations 0010–0012 with the backfill
- [x] Each online button pays through the labelled mock checkout (Success/Fail/Cancel/Delay); a button switched off in the master is neither offered nor payable; in live mode a channel without an adapter is not offered
- [x] Recording by the payee's operator: counter cash, bank slip, pay order, verifying a slip, reversing a payment and mock-pay need `payment.record_dscc` (DSCC fees) or `payment.record_police` (treasury fees) inside the services; the system's counter submission bypasses explicitly; the Police organisation sees only the treasury's invoices, payments, Mushaks and revenue
- [x] Pay order: number, bank, branch, date, optional scan (upload on the counter page); exact balance, SUCCESS at once with a receipt; one per bank and number; distinct messages for incomplete, future date, duplicate and a lost race
- [x] Mushak per payee and fiscal year (DSCC format unchanged, the treasury's serial carries its code); supplier = payee; the backfill continues the treasury sequence after the numbers its old Mushaks used; FORM fee not subject to VAT by default (the version in force)
- [x] Receipts and invoice PDFs name the payee (BIN from the VAT settings for DSCC); payment page: payee, amount breakdown, one button per channel, counter/pay-order explanation; staff counter page with the pay-order form and the payee switch
- [x] Tests: backend 25 new (payees, channels, every button, permission matrix incl. verify/reverse/mock-pay, pay order, police scope, per-payee Mushak, backfill numbering, reverse migration), frontend 6, e2e `channels.spec.ts` (written, not run)
- **Review (phase-reviewer, 2026-11-26): FAIL as first submitted, then fixed.** High: payee check missing from verify, reverse, cash service and mock-pay (fixed, tests); Mushak backfill sequence collision (fixed, test). Medium: pay-order race to 500 (fixed), scan upload (added, optional), receipt BIN (fixed), report and register payee scope (fixed), FORM VAT in place update (now the current version only), role sync note (README). Changed tests judged legitimate: FORM VAT 0, permission count 111, channel lists, Mushak tests moved to DSCC fees.
- **Gaps:** (1) real adapters for the new channels (phase I): they are the labelled mock; (2) channel logos are a key and a badge with the first letters, no brand files yet; (3) the treasury's BIN and address are blank (Mushak shows BIN pending): DSCC data; DSCC's BIN stays in Settings → VAT and Tax; (4) the dashboard activity feed (`reports/dashboard.py`) is not payee-scoped for the Police organisation (no police dashboard role yet: W6/W11); (5) there is no FINE fee code yet: the fines of W10.1 will belong to the treasury (add the code to `TREASURY_FEES`); (6) the serial format with a payee code for the treasury is a design choice to confirm with DSCC; (7) a reversed pay order cannot be recorded again (policy); (8) a channel master page in Settings does not exist (edit the table); (9) e2e `channels.spec.ts` and the existing specs not run for W3.1; (10) the Mushak unique key change makes the migration reverse safe only before treasury Mushaks exist.
- **Bugs:** none open (review findings fixed).
- **Manual tests (you do, record the result here):** (1) as a citizen open an invoice and pay it with each of the nine online buttons (the mock checkout names the channel); (2) press "over the counter" and "pay order": the explanation names the payee and the invoice number; (3) as a DSCC counter operator record a pay order for a DSCC invoice (it is paid, receipt names DSCC) and try the same for a fitness invoice (refused); (4) as a police operator record a pay order for a fitness invoice (works) and check the DSCC invoices are not listed; (5) look at two Mushaks, one per payee: separate serials. Result: not done yet.

#### [x] W3.2 — Refunds, reconciliation, day-close, revenue from payments ★ (done 2026-11-26)
- [x] Refunds: `finance_refund`; ask (operator of the payee) → administrator decides (`finance.refund_decide`, not the asker) → payout recorded (`reconciliation.manage`, not the decider or asker while `REFUND_REQUIRES_TWO_PEOPLE`); amount includes its VAT/Tax share; whole payment never exceeded; whole invoice refunded → REFUNDED; Mushak stays; treasury refunds off by default (`REFUND_ENABLED_TREASURY`); a live refund blocks reversing the payment
- [x] Reconciliation: `finance_recon_batch/line`; CSV statement (txn_id, amount, date, reference; Bangla digits; 5000 rows), matching by transaction id then reference ±1 day, duplicates, amount differences, payments the statement lacks; resolve by explain or by linking an unused payment; batch RECONCILED when nothing is left; scoped to the importing organisation; `make mock-statement CHANNEL=bkash DATE=…` (two deliberate exceptions)
- [x] Counter day: `finance_counter_day`; totals by payee and channel, cash counted, difference needs a note, closed by the operator, verified by another; a closed day takes no more cash or pay orders (also while filing an application)
- [x] Revenue from payments: Σ SUCCESS payments minus refunds paid out, by day/channel/fee/zone; the "interim" label and flag removed (API, dashboard, definitions)
- [x] Screens: Refunds (+ "Ask a refund" on a successful payment), Reconciliation, Counter day; menu, routes, bn + en
- [x] Tests: backend 23 new (refund flow, VAT parts, over-refund, treasury switch, two-people switch, statement parsing and matching, resolution, mock statement, API, counter day, revenue parity incl. refunds and the Police scope, review fixes), frontend 9; reverse migration finance 0013 ↔ 0012
- **Review (phase-reviewer, 2026-11-26): PASS WITH FIXES.** High: refund payout after a reversal, and reversal after a refund (fixed, tests). Medium: reconciliation batches/lines/counter days not scoped by organisation, explain without a check, a payment linkable twice or on the wrong line, lockout bypass through application-filing cash, bank slips counted for the wrong operator, no statement limits (all fixed with tests). Low: statement imported twice, MISSING_IN_STATEMENT only for the statement day, cash refunds not in the drawer total, list caps without pagination (recorded below).
- **Gaps:** (1) real statement formats per channel (phase I): only the generic CSV and the mock; (2) a refund is recorded, not sent to a gateway; (3) partial refunds only through the API (the screen asks for the whole remainder); (4) the same statement can be imported twice (two batches); (5) a payment of the day before or after the statement that the statement lacks is not queued (matching uses ±1 day, the "missing" check only the statement day); (6) cash refunds paid at the counter are not subtracted from the drawer total of the day; (7) lists are capped (200 refunds, 100 batches/days) without pagination; (8) a refund of the whole invoice sets REFUNDED but does not undo what the payment unlocked (registration validity, renewal cycle) and the Mushak stays issued (no credit note for the demo); (9) the dashboard activity feed is still not payee-scoped (see W3.1); (10) e2e for W3.2 was not written or run.
- **Bugs:** none open (review findings fixed).
- **Manual tests (you do, record the result here):** (1) as a DSCC counter operator pay a registration fee through bKash (mock), then on the Payments page press "Ask a refund" with a reason; (2) as a DSCC administrator open Refunds and approve it; (3) as a third person with reconciliation rights record the payout (method + reference): the invoice shows REFUNDED; (4) run `make mock-statement CHANNEL=bkash DATE=$(date +%F)`, upload the CSV on Reconciliation: the two exceptions appear, explain both and the batch becomes Reconciled; (5) on Counter day count the cash, close (with a note if it differs) and, as another person, verify it; try to take cash afterwards: refused; (6) the dashboard revenue has no "interim" label and equals the payments minus refunds. Result: not done yet.

**Phase W3 closed 2026-11-26 (tag `phase-W3`).** Open gaps and manual tests are listed under W3.1 and W3.2; audited 2026-11-26 (`docs/reports/audit-phase-W3.md`).

**Phase W5 closed 2026-11-27 (tag `phase-W5`).** Open gaps and manual tests are listed under W5.1, W5.2 and W5.3 and in CHANGELOG.md `[Phase W5]`. Found by the exit check: dev-only Mushak sequence for the treasury was behind old rows (raised to 26).

**Phase W4 closed 2026-11-26 (tag `phase-W4`).** Open gaps and manual tests are listed under W4.1 and W4.2; audited 2026-11-26 (`docs/reports/audit-phase-W4.md`).

#### [x] W4.1 — Manufacturer portal: licence, capacities, models, chassis batches (done 2026-11-26)
- [x] Manufacturer licence rules: licence no. + expiry required; chassis add/submit only while valid and ACTIVE; hourly `fleet.expire_licences` suspends and notifies (`manufacturer.licence_expired`); re-activation needs a valid date
- [x] `fleet_manufacturer_capacity` (2 and/or 4, set by the admin on Settings → Manufacturers & models; cannot be removed while models or chassis use it)
- [x] Manufacturer organisation made with the manufacturer (`MFR-<code>`); portal roles `page.manufacturer` + `manufacturer.chassis_manage` (no more staff `chassis.view`); every portal query scoped by the user's organisation
- [x] `fleet_chassis_batch`; chassis `approval_status`, controller no., speed limiter, horn, speedometer, `approved_model`, `sold_to_nid_hash`/`claim_code_hash` (unused); seats 2 or 4 on chassis and vehicle (ADR-W-020)
- [x] Manual add and Excel/CSV + ZIP images import into DRAFT (check first, all-or-nothing, template with this manufacturer's limits)
- [x] Edit while DRAFT/RETURNED, delete a draft, five photos, Submit one chassis or a batch (all or nothing, lists what is missing)
- [x] Screens: My models, My chassis, Import chassis list, licence banner; licence, date and seats on the DSCC manufacturer form; menu, routes, bn + en; `make_manufacturer_sample` command; nginx body limit for the import only
- [x] Tests: backend 19 new (licence gate, capacities, model/seat/rating checks, import with ZIP, errors stop all, isolation, staff view scoping, roles, expiry job), reverse migration fleet 0013 → 0012; frontend 6 new; old seat-rule tests rewritten for 2 or 4
- **Review (self, AGENTS §4–5):** scope, audit on every write, scoping, settings instead of constants, reversible migration, bn + en checked; found and fixed during build: manufacturer roles of an already-seeded database kept `chassis.view` (migration removes it, and the staff chassis list is scoped to the user's manufacturer anyway); staff Excel import must still create makers without a licence.
- **Gaps:** (1) the first users of a manufacturer are made by the super admin in Users (organisation = the manufacturer's); no admin user is created with the manufacturer; (2) a manufacturer made by the staff Excel import has no licence or organisation until a licence is recorded on it; (3) review, return and approval are W4.2 (submitted rows wait; the "submitted" notice goes to holders of `chassis.manage` until W4.2 routes it); (4) the portal shows a tick per photo, not a preview; (5) an import only adds new rows (it cannot update drafts; a repeated chassis number is an error); (6) no "licence ends in 30 days" warning, only the expiry suspension; (7) pictures are JPEG or PNG; (8) the 2-or-4 rule moved demo vehicles with other capacities to 2 or 4 in migration 0013; (9) e2e for W2.1 to W4.1 was not written or run.
- **Bugs:** none open.
- **Manual tests (you do, record the result here):** (1) `seed_fleet_masters` and `seed_roles --add-missing` once, then `docker compose exec backend python manage.py make_manufacturer_sample --manufacturer "Sample Motors" --out /tmp/mfr` and copy the two files out (`docker compose cp backend:/tmp/mfr .`); (2) log in to the officer portal as `manufacturer.admin@dscc.local`: the Manufacturer menu shows three pages; on My models add `SM-4P` (4 seats) if it is not there; (3) Import chassis list: pick `chassis_list.xlsx` and `chassis_images.zip`, Check (10 rows, 50 pictures, no errors), Import, then Submit the batch; (4) as a DSCC administrator open Settings → Manufacturers & models, set the licence date of Sample Motors to yesterday: the manufacturer's pages turn red and a new chassis is refused; (5) as the administrator add a new manufacturer with a licence and one seat count. Result: not done yet.

#### [x] W4.2 — Chassis approval: DSCC verification, CRO approval (done 2026-11-26)
- [x] Two-step review on the chassis rows (not the application engine, ADR-W-022): verification officer (`chassis.verify`) → CRO (`chassis.approve`); both permissions, so roles are configurable; seeded on `verification_officer` and `cro`
- [x] Per-row and whole-batch decisions: Verified / Returned / Rejected, then Approve / Disapprove; named rows all-or-nothing; a reason is required to return, reject or disapprove
- [x] Returned rows go back to the manufacturer with the reason, are edited and submitted again; Rejected and Disapproved are final
- [x] Notifications: submit → `chassis.verify` holders; verified → `chassis.approve` holders; every decision → the manufacturer's organisation
- [x] Form-1 search: APPROVED only; an available chassis also needs an ACTIVE manufacturer with a valid licence; reserved/used/blocked are listed but cannot be picked
- [x] API `/fleet/chassis-review/` (list, batches, verify, decide); `fleet 0014` (review note + who/when); review page, menu item, portal shows the reason; bn + en
- [x] Tests: backend 7 new (full path to the Form-1 search, per-row decisions and reasons, return and resubmit, CRO approve/disapprove and finality, permissions per step, search matrix incl. licence, seeded roles) + reverse migration; frontend 3 new
- **Review (self, AGENTS §4–5):** every write audited per row, endpoints permission-gated per step, no regulated values added (the rating limits stay in settings), bn + en complete, migration reversible. Found and fixed while building: `select_for_update` over the nullable batch join (500), the guard test for events with a variable code (`DYNAMIC_EMITS`), the Form-1 search must keep listing reserved chassis (so only the licence rule is limited to available ones).
- **Gaps:** (1) no SLA, reminder or escalation for chassis waiting at a step; (2) the review page shows the photo count, not the pictures; (3) Disapproved is final: a manufacturer whose chassis was wrongly disapproved needs DSCC staff to add the record (the number is never reused); (4) approving does not re-check the licence (the search does); (5) the "submitted" notice is sent per batch each time rows are re-submitted; (6) lists are capped at 300 rows per step; (7) e2e for W2.1 to W4.2 not written or run.
- **Bugs:** none open.
- **Manual tests (you do, record the result here):** (1) run `seed_permissions` and `seed_roles --add-missing`, and `migrate`; (2) as the manufacturer admin import the sample chassis (W4.1) and submit; (3) as a verification officer open Chassis review: verify most rows, return one with a reason, reject one; (4) as the manufacturer see the reason on the returned row, fix it and submit again; (5) as the CRO approve part of the batch and disapprove one with a reason; (6) from a citizen Form-1 search an approved chassis number: found; search a rejected or unreviewed one: not found. Result: not done yet.

#### [x] W5.1 — Workflow engine for the new flow: statuses, stages, tracker, checks, routing ★ (done 2026-11-26)
- [x] New ApplicationState values (20, bn/en labels, citizen flag, next action; `transitions.set_state` + allowed table; old values mapped by `workflow 0009`)
- [x] `kind` (NEW_REGISTRATION and service kinds) with per-kind number prefixes
- [x] `root_application_id`
- [x] Step `organisation_kind`, `stage_kind`, `fee_code`, `auto_skip_rule` (+ `code`, `system_action`, entry/done/reject states, step `invoice`)
- [x] `workflow_application_status`
- [x] `workflow_check_result`
- [x] Seeded policy for NEW_REGISTRATION (`seed_policies`, versions the old NEW policy)
- [x] Clock fields and jobs (`formally_received_on`, `legal_due_on`, daily `workflow.decision_clock`, `DECISION_ESCALATE_ON_DUE`)
- [x] Citizen tracker API + UI shell (and the staff tracker API), typed schema
- [x] `make simulate-application`; scripted test through every status (`test_lifecycle.py`)
- **Review (phase-reviewer ★): PASS WITH FIXES.** High: a failure in the paid hook undid the payment (savepoint + `application.stage_resume_failed` + `resume_payment_step`); engine status changes, step finishes, checks and clock start not audited. Medium: payment step could take an unpaid invoice before a paid one; clock date = stage-open day instead of the payment day; transition table let any in-progress status reach REGISTERED; failed inspection cancelled the chain (dead end); citizen tracker API and staff zone tests missing; untyped tracker schema; "30 working days" in UI/setting texts; loosened test asserts. All fixed with tests. Low findings: see follow-ups below.
- **Gaps:** (1) the online wizard and the counter still take the form and registration fees in one invoice before submit (W5.2/W7.1 split them), so REG_FEE finishes at once and the clock starts after countersign with the original payment day; (2) booking, inspection screens, Form-1/Form-4 PDFs, OTP handover are W6.x/W7.x (their stages exist, completed by helpers); (3) re-inspection after a failed fitness is W6.2 (the chain waits at the inspection step; the applicant may withdraw); (4) NID_MOCK reads the person's verification mark (no NID call at submit); (5) reports' SLA breaches still use `sla_due_on`, not `legal_due_on`; (6) e2e not written or run for W5.1.
- **Bugs:** none open. Found and fixed: the review findings above; `select_for_update` over a nullable join in the retry path (caught by the new test); a test run of the reviewer and mine deadlocked each other on the shared test database (process, not code).
- **Manual tests (you do, record the result here):** (1) after pulling: `make migrate`, then `docker compose exec backend python manage.py seed_settings`, `seed_policies`, `seed_roles --add-missing`; `docker compose restart worker beat`; (2) `make simulate-application PAUSE=2`: every status from FITNESS_FEE_DUE to COLLECTED is printed; open the printed officer tracker address as a DSCC administrator and reload between steps; (3) as a citizen, file an online application, pay the form fee (mock): the application page shows the tracker with "Pay the fitness fee" and a Pay link. Result: not done yet.

#### W5.1 gaps to fix later (one box each; the sub-phase that owns it is in brackets)
- [x] Fee split: `billing.application_lines` takes only the form fee; the REG_FEE stage raises its own invoice after the fitness countersign; tests updated (`test_forms.py`, `test_lifecycle.py`) [W5.2] — fixed in W5.2
- [x] Booking: the BOOKING stage is confirmed by the police through the real booking (slots, places, citizen and police screens, reminders, reschedule, no-show) [W6.1]
- [x] Inspection screens, comparison, checklist and countersign rules (W6.2)
- [x] Form-4 and the regenerated Form-1 by `FITNESS_DOCUMENTS` (W6.2)
- [x] Re-inspection after a failed fitness by Police setting; the fee is billed again when the setting is on (W6.2)
- [ ] OTP handover and the COLLECTION stage: the stage exists, completed by a helper; build the handover screen and code [W7.2]
- [ ] NID_MOCK check only reads the person's verification mark; it does not call the NID service at submit [W5.3 / W7.1]
- [ ] Straight-through to the CRO reads the checks stored at submit (stale at verification) and counts SKIPPED as green: re-run the checks before deciding, treat a skipped NID check as not green [W7.1]
- [ ] Reports: SLA breaches and the KPI view still use `sla_due_on` (submit + 30), not `legal_due_on` (Rule 4(3)); move them to the clock [W11.1]
- [ ] Appeals: an overturned appeal reopens the later steps with `.update()` (no audit) and a rejection at verification that is overturned jumps to AWAITING_FINAL_APPROVAL, skipping verification [W7.1]
- [x] Clock job: a warning fires only on the exact day; if the job misses a day the warning is lost (warn for the nearest threshold not yet sent) [any] — fixed (`clock.run` warns for the nearest threshold reached, kept in `decision_warned_days`)
- [x] Clock job and `_enter_review` scan `EventLog.payload__application_id` with no index: add an index or a `decision_warned_days` field [any] — fixed (`decision_warned_days`, `decision_overdue_notified`, `review_notified`; `workflow 0010`, `0011`)
- [ ] Concurrency: citizen mock-pay locks application then invoice, a gateway callback locks invoice then application (possible deadlock, retried); add a concurrency test of `on_invoice_paid` and align the lock order [any]
- [ ] Every status is citizen-visible (`STATE_INFO` flag filters nothing today); decide with DSCC which statuses a citizen should not see [W5.2 → needs DSCC, still open]
- [ ] e2e: none written or run for W5.1; add specs for the tracker (online application, pay fitness fee) and `make simulate-application`, then run `make e2e` (also pending since W2.1) [W12.2]
- [ ] Manual test of W5.1 not done yet (see Manual tests above)

#### Follow-ups from the W5.1 review (low)
- [x] Clock: a warning fires only on the exact day; if the job misses a day the warning is lost (fixed)
- [x] Clock and `_enter_review` scan `EventLog.payload__application_id` without an index (fixed: fields on the application)
- [ ] Straight-through reads the checks stored at submit (stale at verification) and counts SKIPPED as green: re-run the checks before deciding; treat SKIPPED NID checks as not green (W7.1)
- [ ] Appeal overturn reopens later steps with `.update()` (no audit); a rejection at verification that is overturned skips verification (W7.1)
- [x] Re-inspection with "fee again" bills a new invoice (W6.2)
- [ ] Reports: SLA breaches from `legal_due_on` (Rule 4(3)) instead of `sla_due_on` (W11.1)
- [ ] Lock order: citizen mock-pay locks application → invoice, a gateway callback invoice → application; no concurrency test of `on_invoice_paid`

#### [x] W5.2 — Buy Form: online, counter, pay order, legacy
- [x] Draft basic details (`form_data.basic`: name bn/en, mobile, email; edit until Form-1 is submitted)
- [x] Buy Form stage (form-fee invoice at the draft; paid hook issues the number; the FORM_FEE stage only records the purchase)
- [x] Application number on payment (not at draft): `application_no` empty until paid; unique when set
- [x] Receipt bn/en (the finance receipt, both languages on one page, now with the application number)
- [x] Counter purchase (cash with the paper receipt number; operator of the payee, open counter day)
- [x] Pay order (number, bank, branch, date; duplicate refused)
- [x] Legacy marking with remark and flag (`form.mark_legacy_paid`, FORM_FEE_OUTSIDE_SYSTEM kept to the end, LEGACY purchase of 0, no invoice)
- [x] Form expiry setting (`FORM_EXPIRY_DAYS`, 0 = never; daily job cancels bought forms past it)
- [x] Report of forms outside the system (`/reports/forms-outside-system/`, page `/applications/forms-outside-system`)
- [x] Fee split (W5.1 gap 1): form fee alone at purchase, registration fee by the REG_FEE stage after the countersign
- **Gaps:** (1) `FORM_EXPIRY_DAYS` stays 0 (never) until DSCC sets a period; (2) which statuses a citizen should not see is still open (`STATE_INFO` flag filters nothing), needs DSCC; (3) the online payment page (`/dues/:id/pay`) does not return to the application: the citizen opens it again from the list (the test button in mock mode goes straight to Form-1); (4) no automatic reminder before a form expires; (5) a legacy form has no printed acknowledgement (no payment, so no receipt); (6) e2e `forms.spec.ts` written and the older specs (`citizen-apply`, `workflow-helpers`) updated for the new flow, none run (`make e2e` pending since W2.1); other e2e specs that assume the registration fee on the application invoice (`billing`, `channels`, `payments`) are unchecked.
- **Bugs:** found and fixed while building: the wizard's flag recomputation removed the legacy flag (now sticky); an unpaid counter draft would be left behind if recording the money failed (the officer screen withdraws it).
- **Manual tests (the human):** after `make migrate`, `seed_permissions`, `seed_roles --add-missing`, `seed_settings`, restart `worker` and `beat`: (1) citizen: Apply → basic details → Buy the form → "Pay (test)" → the number appears, Form-1 opens, "Download the form receipt" shows both languages and the number; (2) officer: New counter application → cash with a receipt number → number issued, wizard opens; repeat with a pay order; (3) as admin choose "paper form sold before the system", enter a remark → number issued; open `/officer/applications/forms-outside-system` and see it; (4) set Form validity to 1 day in Settings → DSCC → Registration, buy another form and check the citizen detail page says "Submit Form-1 by …" (the 07:15 job cancels it after that day). Result: not done yet.

#### [x] W5.3 — Form-1 (Schedule I) application and Bangla PDF
- [x] Bangla input rule (`core/language.py`, `INPUT_LANGUAGE`; person fields and garage names; error `BANGLA_ONLY`)
- [x] Education list (PSC … PhD, Other + text; migrations `person 0006`, `0007`)
- [x] Area → ward → zone (ward editable): already built in R1.3, unchanged
- [x] Chassis search (approved only) filling manufacturer/model/seats/motor/battery: already built in W4.2, unchanged
- [x] Applicant battery serial/capacity (vehicle step panel; kept in `form_data`)
- [x] Garage choice (list + map): already built, unchanged
- [x] Uploads with quality checks (resolution, blur, type; settings; `DOCUMENT_BLURRY` flag)
- [x] Signature (required image document, printed on the PDF)
- [x] Checks: age, ≤ 5 per NID, chassis, duplicates, NID mock: built in W5.1, unchanged
- [x] Form-1 PDF (Schedule I, Bangla; NID masked; `workflow 0013`; links for citizen and officer)
- [x] Submit → Fitness Fee Due (tested end to end with the PDF)
- **Gaps:** (1) the optional OCR hint for the NID copy is only a setting (`NID_OCR_HINT`, off): no OCR engine is installed and none was added; (2) the blur score is a heuristic and may warn on plain pictures (tune `DOC_BLUR_MIN_SCORE`, 0 = off); (3) the applicant's battery is kept in `form_data` and printed, but compared with the manufacturer's record only in W6.2; (4) the PDF is not regenerated with the fitness certificate yet (W6.2); (5) the PDF layout was checked by text extraction and a rendered page in tests, not side by side with the printed Gazette form (manual test W5.3-4); (6) e2e specs updated (real PNGs, signature slot, sell dialog) but not run; (7) the Bangla rule covers the person and garage fields; occupation and free-text notes are not Bangla fields.
- **Bugs:** found and fixed: the W5.2 flag labels `FORM_FEE_OUTSIDE_SYSTEM` was missing in the officer screens (added with `DOCUMENT_BLURRY`); the e2e helpers uploaded 1×1 pictures that the new resolution check refuses.
- **Manual tests (the human):** see section C, W5.3-1 to W5.3-7. Result: not done yet.

#### [x] W6.1 — Police divisions, routing, inspection slots and booking
- [x] `police_division`, `police_division_ward`, `police_inspection_place`, `police_inspection_slot`, `police_booking` (+ `workflow_application.police_division`); `POLICE_DIVISION` scope validator
- [x] Seeds (`seed_police`: four divisions, one place each, ward map by judgement marked "to review"; part of `seed_all`)
- [x] Police pages: Inspection bookings, Inspection slots, Police divisions (divisions, ward map, places); permissions `page.police_bookings`, `booking.manage`, `slot.manage`, `division.manage`
- [x] Fitness fee stage (already built in W5.1) hands over to the BOOKING stage
- [x] Routing by the garage's ward when the BOOKING step opens; unrouted wards are routed by hand
- [x] Booking UI: citizen panel on the application page (slot or up to three dates), police list with confirm / move / cancel / no-show / claim
- [x] Reminders (job every 15 minutes; 24 h and 2 h before, settings)
- [x] Reschedule / no-show; task assignment SHARED_QUEUE or LEAST_BUSY
- **Gaps:** (1) the ward → division map is a guess (bands by ward number), every line is "to review": the police must confirm it (manual test W6.1-3); (2) the four seeded places are placeholders without an address; (3) a citizen cannot move a confirmed booking himself, he cancels and books again (the police can move it); (4) `DONE` is never set yet (W6.2 marks the booking done when the inspection starts); (5) no map picker for the inspection place; (6) dev police users have the `ALL` scope; grant `POLICE_DIVISION` scopes to try the division scoping in the browser; (7) `make e2e` has no booking spec yet.
- **Bugs:** none open. Found while building: the first test of the race (two citizens, the last place) passed only after the slot row lock; the event log lists newest first, so tests order by id.
- **Manual tests (the human):** section C, W6.1-1 to W6.1-5. Result: not done yet.

#### [x] W6.2 — Inspection, countersign and Form-4 PDF ★ (2026-11-27)
- [x] Inspection screen: "Application and checks" panel (application, booking, documents gallery, masked NID and check, notes) above the checklist; Complete is disabled until the three ticks
- [x] Comparison: manufacturer chassis data against the applicant's entries side by side, mismatches tinted and labelled (`GET …/inspections/{id}/context/`)
- [x] Verification ticks (documents, NID, chassis) + notes, audited, required for an application's PASS (`INSPECTION_VERIFICATION_REQUIRED`); `compliance 0005`
- [x] Violation history panel (says "not available yet" until W10)
- [x] Editable checklist (Police → Inspection checklist, `settings.police.fitness`): dated versions; must keep the five Schedule IV codes, unique codes, known limit rules, start after the version in force; started inspections keep theirs
- [x] Pass/fail; starting an inspection marks the confirmed booking Inspected; the application must belong to the vehicle
- [x] Re-inspection rules (`REINSPECTION_ALLOWED`, `REINSPECTION_MAX`, `REINSPECTION_FEE_AGAIN`) apply to every new inspection after a failure whatever `kind` is sent; police confirming the citizen's new booking reopens the step
- [x] Countersign rules (`COUNTERSIGN_SAME_OFFICER_ALLOWED`, `COUNTERSIGN_SAME_DIVISION_ONLY`, `POLICE_DIVISION` scope); the super administrator is exempt (human decision 2026-11-27)
- [x] Form-4 PDF: the five Schedule IV items in order, signatures; `FITNESS_DOCUMENTS` makes Form-4 and Form-1 again with the certificate (never blocks the chain)
- [x] Citizen Form-4 download per `CITIZEN_CAN_SEE_FORM4` (API, audited)
- [x] ADR-W-029; DATABASE.md, docs/API.md, docs/RBAC.md, docs/BUSINESS_RULES.md, docs/UI_GUIDE.md §11f, ABOUT.md, CHANGELOG `[W6.2]`
- **Review (phase-reviewer ★): PASS WITH FIXES.** Fixed: the fee-again test (split by setting), application of another vehicle refused, `kind` could skip the re-inspection limits, the checklist could drop the Form-4 items / duplicate codes / unknown limit rules / start before the version in force, checklist 500s, booking never set to Inspected, TS type of the NID check, double `get_object`. Tests added for the simulation override, division edges, ALL scope, unrouted application, `FITNESS_DOCUMENTS`, citizen Form-4 (setting, other citizen, audit), checklist API, masked NID.
- **Gaps:** (1) the citizen portal has no Form-4 button or "re-inspection left" text yet, only the API; the new re-inspection fee invoice is raised when the inspector starts it, so the citizen sees it only then; (2) the context does not show the applicant's battery against the manufacturer's record (the chassis master has no battery field); (3) the inspector's comparison row labels are bilingual strings in Python, not locale files; (4) no e2e spec for the inspection screen; (5) `FITNESS_VALIDITY_MONTHS` still exists in the rule table but is no longer read (the Police setting is); (6) a failed Form-4/Form-1 PDF is only logged and recorded on the application event (no staff warning); (7) the Form-4 layout was checked by text extraction, not side by side with the Gazette (manual test W6.2-3); (8) the context screen is read-only for countersigners (they still countersign from the Fitness page).
- **Bugs:** none open. Found and fixed: the simulator (one administrator inspecting and countersigning) broke on the same-officer rule (scoped `simulated_countersign`); booking `DONE` was never set (W6.1 gap).
- **Manual tests (the human):** section C, W6.2-1 to W6.2-5. Result: not done yet.

#### Follow-ups from the Phase W7 audit (2026-11-28; report `docs/reports/audit-phase-W7.md`)
- [ ] The 30-working-day clock does not restart after a reversed registration-fee payment or an overturned appeal: DSCC to decide
- [x] The pending-application quota count (`limits.check_quota`) counts by the application's own zone, not the `ZONE_SOURCE` zone — fixed 2026-11-28 (TODO fixes): follows `zones.zone_of`
- [x] A reversed registration-fee payment keeps the application at its step (only the CRO gate closes): add a hook that returns it to the fee stage — fixed 2026-11-28 (TODO fixes): `reversals.on_invoice_reversed` returns it to "Registration fee due"
- [ ] Playwright specs for the fee, verification, garage change, appeal, refund and handover paths [W12.2]

#### Phase W7 closed (tag `phase-W7`, 2026-11-28)
Gaps, bugs and manual tests of the whole phase: see the W7.1 and W7.2 entries below and CHANGELOG `[Phase W7]`. Manual tests W7.1-1…6 and W7.2-1…4 are pending for the human; no open bugs; main open gaps: no e2e specs, one appeal per application, Form-3 not compared with the Gazette, handover contact not flagged verified.

#### Follow-ups from the Phase W6 audit (2026-11-27; report `docs/reports/audit-phase-W6.md`)
- [x] `legal_to_operate` in the citizen vehicle API is fitness-only: rename it or derive it from `eligibility` (W7.1/W11) — fixed 2026-11-28 (TODO fixes): derived from `eligibility`
- [x] Citizen Form-4 button and "re-inspections left" text; battery comparison needs a chassis-master field (W7) — fixed 2026-11-28 (TODO fixes) (button and text; battery comparison still needs the chassis-master field)
- [ ] Scope the inspection actions (verification, complete, countersign) by `inspection.record` / `fitness.countersign` instead of `page.fitness` (low; the division rule is enforced separately)
- [x] `BookingView.get` routes (writes) on first read; make routing explicit when the booking step opens only — fixed 2026-11-28 (TODO fixes): the read no longer saves the division
- [x] Reminder job is check-then-send: add a lock if more than one beat ever runs — fixed 2026-11-28 (TODO fixes): certificate row locked, re-checked before the send
- [ ] e2e specs for booking, inspection, renewal, dashboard and map

#### Phase W6 closed (tag `phase-W6`, 2026-11-27)
Gaps, bugs and manual tests of the whole phase are in the sub-phase entries below and in CHANGELOG `[Phase W6]`: manual tests W6.1-1…5, W6.2-1…5, W6.3-1…6 and S3 are still pending for the human; no open bugs; main open gaps: ward map to be confirmed by the police, placeholders for inspection places, no e2e specs, Form-4 layout check against the Gazette.

#### [x] W6.3 — Fitness renewal, police dashboard and map (2026-11-27)
- [x] `FITNESS_RENEWAL` application type: own number `FIT-…`, linked to the original (`root_application`), chain fitness fee → booking → inspection → countersign → Form-4, ends `COLLECTED` with no decision (ADR-W-030); `workflow 0015`
- [x] Window and eligibility: starts from the largest reminder day before the end, and after it; one open renewal per vehicle; refused too early with the opening date; never counts against the NID limit or a zone quota
- [x] Reminders: Police setting `FITNESS_RENEWAL_REMINDER_DAYS` (60, 30, 7), job `compliance.fitness_renewal_reminders` (03:00, also in `simulate-days`), event `fitness.renewal_due` (email and in-app, bn/en), once per certificate and threshold
- [x] Expired = not legal to operate: `NO_VALID_FITNESS` until a renewal is countersigned; renewal allowed while expired; fitness state (`VALID`, `EXPIRING`, `EXPIRED`, `NONE`) on the citizen vehicle list
- [x] Citizen: My e-rickshaws fitness line, **Renew fitness** button, link to the open renewal; counter/officer API `…/registrations/{id}/fitness-renewal/`
- [x] Police dashboard (`/police/dashboard`) and map (`/police/map`): bookings, inspections, pass/fail, countersign queue, fitness counts, open renewals, by division; division outlines, inspection places, garages by fitness state; cut by `POLICE_DIVISION` scope; `page.police_dashboard`; cases card says "later" (W10)
- [x] Inspection places have latitude/longitude (`police 0002`), editable in Police divisions; seeded places are put inside their division
- [x] Fix found on the way: a failed inspection of an earlier application no longer turns a new application's first inspection into a re-inspection
- [x] Tests: backend `workflow/tests/test_w63.py` (20) and `police/tests/test_w63.py` (8); frontend police (4 new), citizen (3 new)
- **Gaps:** (1) the fitness validity of an early renewal starts on the countersign day: the days left on the old certificate are lost (ADR-W-030 (7), a DSCC/Police choice); (2) a counter renewal needs `page.vehicles` and `application.create_counter`, held only by administrators today; DSCC counter staff cannot start one for an owner; (3) application KPIs and the DSCC dashboard count renewals as applications (approved, in review); split them in W7.1 or the reports; (4) the map pins garages, not vehicles (a vehicle has no position); a vehicle with no primary garage is not on the dashboard fitness counts; (5) the seeded places sit at a point inside their division, a placeholder (the police must move them); (6) no map picker for a place, only latitude and longitude fields; (7) no e2e spec for renewal, dashboard or map (`make e2e` not run); (8) the citizen reminder has no SMS (matrix cell is available in Settings → Notifications); (9) the Form-1 PDF is not regenerated for a renewal (only Form-4).
- **Bugs:** none open. Found and fixed: `_reinspection_needed` looked at the vehicle's last inspection whatever the application, so a renewal after an old failed inspection would have been refused as a re-inspection while re-inspection is off; two parallel test runs on the shared test DB deadlocked (test process issue, not code).
- **Manual tests (the human):** section C, W6.3-1 to W6.3-6. Result: not done yet.

#### [x] W7.1 — Registration fee, DSCC verification and CRO decision ★ (2026-11-27)
- [x] Registration fee stage (built in W5.1, fee by seats): the invoice's due date from `REG_FEE_DEADLINE_DAYS`, one reminder (`REG_FEE_REMINDER_DAYS`), automatic cancel after the due date (`REG_FEE_AUTO_CANCEL`), daily job, events bn/en; no guessed fee class (`REG_FEE_CAPACITY_UNKNOWN`); `workflow 0016`
- [x] Verification and CRO screens: decision clock, automatic checks with "run again", status history with who and why, garage change (`/approvals/:id`)
- [x] Garage change by the verification officer (`application.change_garage`, approved and active garage, quota of a new zone, zone follows, tasks back to the role, audited)
- [x] Straight-through re-runs the checks and needs the NID check to pass (SKIPPED no longer green)
- [x] Return goes back to the step that returned it; reject → letter within 7 working days, appeal 10 working days (existing, tested); an appeal overturned at verification reopens verification (audited, was silent and skipped it)
- [x] Refund request on rejection after the registration fee was paid (administrator decides; not before the appeal window ends; closed when the rejection is overturned)
- [x] ADR-W-031; DATABASE.md, docs/API.md, docs/RBAC.md, docs/BUSINESS_RULES.md, docs/UI_GUIDE.md §11h, ABOUT.md, CHANGELOG `[W7.1]`
- **Review (phase-reviewer ★): PASS WITH FIXES.** Fixed: the nightly cancel locked the application before the invoice (deadlock with a payment); one failing application stopped the whole run and a part-paid invoice could be cancelled; the refund could be approved while the appeal window was open; a garage change into a full zone, an inactive garage, tasks left on the old zone's officers, a 500-row garage list without search, the CRO-step state, the recheck audit named nobody.
- **Gaps:** (1) no Playwright spec for the path (the backend whole-path test and the panel tests cover it; `make e2e` not run); (2) the registration-fee reminder is a single message per application; (3) a reversed or refunded form-fee payment still does not cancel the application number (finance hook); (4) the NID check still reads the person's verification mark; it does not call the NID service at submit; (5) a part-paid registration invoice is never cancelled by the job and nobody is told (officers see it in Revenue); (6) the police division is not re-routed on a garage change; (7) one appeal per application (`APPEAL_EXISTS`): after an overturn and a second rejection there is no second appeal (confirm with DSCC); (8) the deadline counts calendar days; (9) the citizen portal shows the fee deadline only through the invoice.
- **Bugs:** none open. Found and fixed: the items above; `billing.capacity_of` silently picked REG_4P; an overturned appeal always reopened the final step.
- **Manual tests (the human):** section C, W7.1-1 to W7.1-6. Result: not done yet.

#### [x] W7.2 — Issuance, Form-3 plate template and OTP handover (2026-11-28)
- [x] `ZONE_SOURCE` read at issuance (garage zone by default, owner's address by setting)
- [x] Plate template setting `PLATE_TEMPLATE` (DSCC yellow / Gazette Form-3, white on the zone colour, E-RICKSHAW, QR); preview and snapshot follow it
- [x] First plate and card free (reprint pays); Blue Book never charged; R5.2 tests moved to the new rule
- [x] Form-4 and Form-1 regenerated with the registration number (Form-1 gets "নিবন্ধন নম্বর")
- [x] READY_FOR_COLLECTION until the handover (existing state, now ended only by the handover: gate `HANDED_OVER`)
- [x] `fleet_document_handover`: officer starts, OTP to the owner's email or mobile (HANDOVER purpose of `iam_otp`, W2.1 limits), items ticked, DELIVERED → COLLECTED, full log; `registration.handover`; UI on the Collection task; `fleet 0016`, `iam 0012`
- [x] Citizen visibility: card and Blue Book hidden unless the DSCC settings allow
- [x] ADR-W-032; DATABASE.md, docs/API.md, docs/RBAC.md, docs/BUSINESS_RULES.md, docs/UI_GUIDE.md §11i, ABOUT.md, CHANGELOG `[W7.2]`
- **Review (self, not ★):** the code of another handover of the same owner is refused (two vehicles, one phone); a wrong code never changes the handover; the contact is shown masked only.
- **Gaps:** (1) the owner's contact is the one recorded on the person (no separate "verified contact" flag; the code proves possession); (2) the Gazette Form-3 layout was checked by text extraction, not side by side with the printed Gazette (manual test W7.2-1); (3) the handover list is the Inbox (no separate handover page or search by owner); (4) no Playwright spec (`make e2e` not run); (5) the old R5.2 rule that the registration invoice pays for the first print is gone, reprint prices are the fee table's; (6) only the first issue has a handover: duplicates (W8) hand over by their own flow later; (7) SMS in dev goes to the mock outbox page.
- **Bugs:** none open. Found and fixed: the citizen could download the card and the Blue Book although DSCC settings said no (the settings were not read).
- **Manual tests (the human):** section C, W7.2-1 to W7.2-4. Result: not done yet.

#### [~] W8.1 — Services: owner data, vehicle data, transfer, driver change
Checked against the prompt and completed on 2026-11-30 (`/subphase W8.1`, ADR-W-035). Earlier ticks overstated it: no portal, no reviewer view, `SERVICE_DOCS_FREE` never read, no ward change, driver profiles without the requests. Stays `[~]` until `make e2e` is green and the manual test is done. `make ci` 2026-11-30: green (backend 2156 passed / 4 skipped, coverage 93.60 %, frontend 643).
- [x] **Phase W8 audit (2026-11-30):** 24 findings; fixed: B1–B10, B12, B14–B20, B26 (see the report). **Bugs fixed (high):** a pending request could reach the new owner; a request with a reversed fee could be approved; no non-admin role reached the service buttons. **Gaps:** B11, B13, B21–B24 in Follow-ups. **Manual tests (add to the one above):** at the counter as `officer` and as `data_entry_operator`, open a vehicle and start a service; change an owner's name (the proof is asked for; the verification officer must mark it verified); approve a transfer and see it end "Collected". Result: _pending_
- [x] Service types and policies (pay → DSCC verification → done), **transfer included** (500 + VAT, no CRO; decided by the human)
- [x] Per-service fee settings (500 + VAT each); existing databases through `seed_fees` and `seed_policies`
- [x] Documents per service (signed consent for a transfer, verified before approval)
- [x] Apply changes in one transaction with history
- [x] New documents free or charged by setting; a new Blue Book after an owner or driver change
- [x] Ward change: number re-formatted with the same serial, old number kept (`fleet 0017`; `enforcement 0001/0002` dependencies fixed with the human's approval)
- [x] Owners ask in the portal; the officer sees old and requested values; unpaid requests can be withdrawn
- [x] Profiles show the request numbers, the driver's included
- **Bugs found and fixed:** files → 500; a new driver failed after payment; battery values lost; duplicate unpaid requests; unpaid requests shown as editable drafts, and then hidden from their own creator; the reviewer could not see what was requested; type names missing; a new area kept the old ward; the portal showed the name behind an NID; the `__latest__` migration break.
- **Gaps:** a transfer's fee is billed to the new owner, so an old owner who starts it in the portal does not see or pay it there; a ward change renumbers only the registration the request is made on (the owner's other vehicles keep their ward digits); a refusal for a driver named by NID says something about that person; no e2e spec for the services; nothing checked in a browser.
- **Manual tests (the human):** request a battery change and a transfer (prompt §10); also an owner change to another ward in the portal, then check the new number, the old one on the registration card and the free plate reprint. Result: _pending_

- **Follow-up (not W8.1):** `enforcement/0001_initial.py` uses `CheckConstraint(check=…)`, which Django 6 removes (a deprecation warning in every test run).

#### [~] W8.2 — Yearly renewal fee, dues on profiles, suspend/cancel
_Checked against the prompt and completed 2026-11-30 (ADR-W-034, ADR-W-037). Stays [~] until the manual test._
- [x] **Phase W8 audit (2026-11-30):** 18 findings; fixed: B1–B4, B6–B15, B17 and the weak tests; B5 kept by the human's decision. **Bugs fixed (high):** an on-time fitness renewal left the year overdue; an invoice could be cancelled while its payment was on the way. **Gaps:** B16, B18 in Follow-ups; end-of-life arrears wait for DSCC. **Manual tests (add to the one above):** renew fitness on the first allowed day, pay the renewal and see the year "Compliant". Result: _pending_
- [x] Renewal invoices from the second year only, none in the first, no print lines; amounts `RENEW_2P` 4,000 / `RENEW_4P` 5,000 + VAT from the fee table
- [x] Each renewal year gets its own request number `REN-…`; vehicle and owner profiles list them
- [x] Dues on profiles; status history on the vehicle page
- [x] Overdue: flag and notification, no automatic suspension
- [x] Suspend and reinstate with a reason (screens included); cancel with a reason through officer then CRO (ADR-W-037)
- [x] Notifications: suspended, cancelled, reinstated (owner and DSCC officers), renewal due and overdue
- [x] Verify: `make migrate` (nothing to apply), `make simulate-days` for 330 days in a rolled-back transaction (15 renewal invoices, all `RENEW_4P` with `REN-` numbers, none in year 1, none suspended, one paid), `make e2e`; `make ci` (result in `STATUS.md`)
- **Bugs found and fixed:** the fitness window of a renewal year was a fixed 60 days; the owner profile had no renewal numbers; `ABOUT.md` said renewal invoices carry print fees. (Earlier the same day, FX3 G2: renewal bills on reinstate, cancel, end of life and transfer; `REN-` numbers.)
- **Gaps:** no browser test of renewals; the owner profile list not looked at in a browser; the end-of-life warning days are fixed in the code (follow-up); an earlier-seeded database keeps the old suspension message.
- **Manual tests (the human):** move a year ahead and pay a renewal (prompt §10; `make simulate-days DAYS=330` **writes to the dev database**). Result: _pending_

#### [~] W9.1 — Garage management (admin)
_Reopened 2026-11-30 by the inventory: see FX3-W9.1. The ticks below record what was claimed then._
- [x] Garage fields (owner, address, area/ward/zone, pin, capacity, charging points, solar, approval no.) — already existed (geo.Garage, GarageViewSet, place_services)
- [x] Occupancy — occupied_count() + over_capacity on Garage; serializer + geojson fields
- [x] Over-capacity warning — over_capacity property (warn only; block-setting is later)
- [x] Operating-zone rule setting — ZONE_SOURCE setting (GARAGE default) already in zones.py
- [x] Map layer — garages_geojson already existed; now includes occupied_count/over_capacity
- [x] Tests — test_occupancy.py: occupancy counting, over-capacity, ended links, zone derivation, approved-only list
**Gaps:** garage photos not yet added; block-at-capacity setting not yet wired (warn only)
**Bugs:** none open
**Manual tests:** add a garage with a map pin; select it in Form-1. Result: pending.

#### [~] W9.2 — Driver licence management
_Reopened 2026-11-30 by the inventory: see FX3-W9.2. The ticks below record what was claimed then._
- [x] DRIVER_LICENCE request type + policy (verification → issue) — ApplicationType.DRIVER_CARD + ApplicationKind.DRIVER_LICENCE already seeded; policy seeded with one Officer step
- [x] `person_driver_licence` — new model with licence_no (DL-YYYY-NNNNNN), issue/expiry dates, status, file (PDF), one-active-licence-per-driver constraint
- [x] Requirement settings — DRIVER_LICENCE_REQUIRED_ITEMS (JSON, default []) + DRIVER_LICENCE_VALIDITY_MONTHS (INT, default 12) in settings_registry
- [x] Licence PDF — pdf/driver_licence.html template, generated via pdf.render on issue
- [x] Driver profile history — DriverProfile.licences reverse relation shows all licences
- [x] Service — person/licences.py: apply_driver_licence (DRAFT application, DLC number, start officer policy), issue_driver_licence (APPROVED → DriverLicence record + PDF + set COLLECTED)
- [x] API — POST /person/drivers/{id}/apply-licence/, GET /person/drivers/{id}/licence-pdf/ (gated on driver.apply_licence / page.drivers)
- [x] Tests — test_licence.py: 8 tests (apply, no driver profile, open application exists, issue, not approved, active licence exists, shown on profile, service_done event)
**Gaps:** none (licence requirement validation via `DRIVER_LICENCE_REQUIRED_ITEMS` wired in `apply_driver_licence`; BRTA verification not applicable — DSCC issues driver licences directly, no external BRTA adapter).
**Bugs:** none open
**Manual tests:** apply for a driver licence as a driver; officer approves; download PDF card. Result: pending.

#### [~] W10.1 — Enforcement: Rule 19 cases, evidence, fines ★
_Reopened 2026-11-30 by the inventory: see FX3-W10.1. The ticks below record what was claimed then._
- [x] `enforcement` app: `enf_offence_type` (10 seeded offence types with fines from Police settings), `enf_case`, `enf_evidence` (append-only, sha256)
- [x] Case statuses: FILED → SETTLED / FORWARDED_TO_COURT / WITHDRAWN
- [x] Fine invoices: payable to GOB_TREASURY, auto-SETTLES case when paid
- [x] API: `/api/v1/enforcement/` — offence-types, cases (file/settle/forward/withdraw/attach-evidence), evidence, fines/pay — all with division scoping and idempotency keys
- [x] Settings: `ENFORCEMENT_DEFAULT_FINE` (POLICE), `FeeCode.FINE` → TREASURY_FEES, `settings.police.enforcement` permission
- [x] Tests: `test_enforcement.py` (11 tests: case filing, scope by division, evidence immutability, settle/withdraw, invoice payee, audit, events, permission refusal)
**Gaps:** none (all enforcement error codes registered in messages.py; enforcement notification events registered in event_names/catalogue/defaults; payments.settle() verified).
**Bugs:** none open
**Manual tests:** file a case as police case officer; verify division scoping; pay fine invoice; verify case auto-settles. Result: pending.

#### [~] W10.2 — Accidents to DSCC, violation history on profiles
_Reopened 2026-11-30 by the inventory: see FX3-W10.2. The ticks below record what was claimed then._
- [x] `enf_accident` model: accident_no, vehicle/driver/owner FKs, police_division, accident_date, location, description, status, related_case, reported_by
- [x] DSCC notification: `accident.recorded` event (event_names, catalogue, defaults) → OWNER (EMAIL + IN_APP)
- [x] History panels: violation_count + accident_count on PersonDetailSerializer; violation_count + accident_count on VehicleDetailSerializer; violation_count + accident_count on VehicleProfile
- [x] `record_accident` service + `AccidentViewSet` + URLs (`/api/v1/enforcement/accidents/`) with division scoping and idempotency keys
- [x] `numbering.accident_no()` → `ACC-YYYY-NNNNNN`
- [x] Tests: `test_accident.py` (6 tests: record, event emission, permission refusal, API create, vehicle accident count, person accident count)
- [x] Police dashboard figures: `_accidents()` adds accident counts by status cut by division to `dashboard()`
- [x] DSCC suspend/cancel links from history: `EnfCaseSerializer.actions` returns suspend/cancel URLs for open cases against a vehicle with a live registration
**Gaps:** none (W10.2 gaps resolved: police dashboard accident figures wired; DSCC suspend/cancel action links on case serializer)
**Bugs:** none open
**Manual tests:** record an accident as police case officer; check DSCC notification; verify accident appears on vehicle, owner and driver profiles; check police dashboard shows accident counts; check enforcement case shows suspend/cancel actions. Result: pending.

#### [~] W11.1 — Reports and dynamic report builder
- [x] Datasets (applications, payments by payee, invoices/dues, fitness, bookings, vehicles, owners, drivers, chassis, cases, accidents)
- [x] Builder UI (saved definitions: create/list/get/update/delete/run/share)
- [x] Exports (Excel, CSV, PDF) async with expiry
- [x] Saved definitions and sharing UI
- [x] Fixed reports incl. forms outside the system, Mushak register, revenue by payee/channel
- [x] Scope regression tests, export permissions, fixed revenue totals, notification recipient assertions
- [x] API docs, RBAC/UI docs, generated API types, and deployment guide
**In progress:** Focused backend tests pass (31); frontend suite passes (628), typecheck and API type generation pass. `make lint` remains red on 17 mypy findings in untouched `fleet/serializers.py` and `enforcement/{services.py,views.py,tests/test_enforcement.py}`; no out-of-scope fixes have been made. `make e2e` completed with 25 passed and 18 failed across workflow, citizen-auth, payment, and RBAC specs (including draft API 400s and missing citizen codes); no report-module cause is confirmed. The user authorized a public demo with mock payments and synthetic data; it is not production. The demo runs on a separate server (details kept outside git). A separate `dscc-prod` Compose project is running from `/opt/dscc` with mode-600 `.env.prod`; application services are healthy and public Officer/Citizen routes return 200 after HTTPS redirects. The requested Gmail account is the designated super admin with 125 active permissions; the former bootstrap account's assignment was ended through the user-management service, and its Django admin flags were cleared. The other DSCC admin retains DSCC roles and 120 active permissions. Gmail is configured in Keycloak and Django as `smtp.gmail.com:587` with STARTTLS, but SMTP egress from the VM times out on ports 587, 465 and 25. The DSCC admin setup email was not delivered; have the VM/network provider allow outbound TCP 587, then resend the existing user's setup action (rerunning `seed_admins` does not resend it). Human sign-in/TOTP/act-as and report-page checks remain pending. The separate loopback-only `dscc-staging` Mailpit project and existing port-80 service remain untouched. The earlier `.107` public demo remains online with an unresolved admin mismatch and was not changed during this public deployment. No Git commit has been made because verification is red.
**Gaps (localhost; demo-server items dropped 2026-11-30, see Remediation plan FX):** W11.1 report build/share/export/access/expiry/Police-scope checks; e2e failures and project-wide mypy findings must be resolved before production release. The demo uses mock payments and must not receive real personal data or payments.
**Bugs:** Fixed: dataset-specific scope mismatches, police division vehicle report access, fitness report application scoping, VehicleStatus zone relation, and invalid enforcement serializer field blocking OpenAPI. No open W11.1 report defect confirmed; SMTP failure is an environment/network blocker.
**Manual tests:** Build and save two reports, share one, export in supported formats, verify requester access/expiry and Police division scoping; sign in as the super admin on localhost and complete TOTP/act-as. Result: pending (FX5-2).

#### [ ] W12.1 — New demo data and demo script
- [ ] `seed_demo` command (time travel through services), mock NID records for every demo person, `docs/demo/DEMO_SCRIPT.md`, `make demo-reset`

#### [ ] W12.2 — Full end-to-end check and audit
- [ ] E2e coverage of: signup both ways, buy form (each source), Form-1, fitness (book, inspect, fail, countersign), registration fee, verification, CRO, issuance, OTP handover, services, renewals, fitness renewal, chassis approval, cases, accidents, reports, notifications per channel, two ports, branding

---

## Phase 0 — Foundation

### [x] P0.1 Repository & Docker stack
- [x] Monorepo folders per `docs/PROJECT_STRUCTURE.md`
- [x] `docker-compose.yml`: postgres-postgis, redis, minio, keycloak (+ its own db), mailpit, backend, worker, beat, frontend, nginx
- [x] `.env.example`, `Makefile`, `.editorconfig`, `.gitignore`, pre-commit config
- [x] Health checks for every service
- [x] Version pins recorded in `docs/DECISIONS.md` ADR-001

### [x] P0.2 Backend skeleton
- [x] Django project `config/` with `settings/{base,dev,test,prod}.py`
- [x] Empty apps: core, iam, geo, person, fleet, compliance, workflow, finance, ops, notify, reports, citizen
- [x] DRF, drf-spectacular (`/api/docs/`), django-filter, CORS, Celery wiring
- [x] `/api/v1/health/` (db, redis, s3, keycloak reachability)
- [x] pytest-django, factory_boy, ruff, mypy configured

### [x] P0.3 Frontend shell
- [x] Vite + React + TS; entry points: officer, citizen, field, verify
- [x] Tailwind + shadcn/ui; theme tokens (DSCC/Light/Dark) + footer switch
- [x] react-i18next with `bn` default, `en`; Bangla digit/date/money formatter
- [x] Officer layout (sidebar, top bar, language switch), Citizen layout, 404/403 pages
- [x] Vitest + Testing Library, ESLint, Prettier, Playwright scaffold

### [x] P0.4 Keycloak & authentication
- [x] Realm `dscc` export in `infra/keycloak/realm/realm-dscc.json` (clients: officer-portal, citizen-portal, field-app, backend-admin)
- [x] Staff: password policy + required TOTP; Citizen: email + one-time code (email OTP) flow — see ADR-013
- [x] Keycloak + Django send mail through Gmail SMTP (app password) when `EMAIL_MODE=gmail`; Mailpit in dev
- [x] Backend `KeycloakJWTAuthentication` (JWKS cache, audience, expiry) + user auto-link by `sub`
- [x] Frontend OIDC (Auth Code + PKCE), silent refresh, logout everywhere
- [x] Keycloak events → `iam_login_event`

### [x] P0.5 Quality gates (local CI)
- [x] Makefile quality targets: `wait-healthy`, `lint-be`, `lint-fe`, `check-migrations`, `test-be-ci`, `test-fe-ci`, `build-fe`, `compose-check`, `hygiene`, `build-images`, `audit` (report-only), and `make ci`
- [x] Strict targets: a gate fails when a container is down (no false green)
- [x] Coverage gates: backend `fail_under = 80` (94.9%), frontend `src/shared` 60% lines/statements (66.5%); never lowered
- [x] Gates proven: a temporary failing test turns `make ci` red, a skipped suite trips the coverage gate, a stopped service fails `wait-healthy`
- [x] GitHub Actions moved to Phase 10 (`docs/prompts/P10.1-github-actions-ci.md`, ADR-029); README "Repository settings" for protecting `master`

---

## Phase 1 — Core framework & masters

### [x] P1.1 Core framework
- [x] `BaseModel`, `MasterModel`, `BusinessRuleError` (+ `ConflictError`), error envelope; `core/0001` creates the Postgres extensions
- [x] `core_regulatory_rule` + `rules.get(code, on=date)` with cache; JSON schemas; `seed_rules` (`REG_VALIDITY_YEARS` as two versions)
- [x] `core_working_day` + `calendar.add_working_days()`; `seed_calendar` (6 fixed holidays, all flagged to verify)
- [x] `core_number_sequence` + `numbering.next_number()` (50-thread concurrency test)
- [x] `core_file` + MinIO storage + upload and presigned-URL endpoints (magic-byte type, size, sha256)
- [x] Audit middleware + `audit.record()`; PII redaction; Audit log page; `FileUpload` component; `make seed` runs `seed_all`
- Decision: `iam.User` is **not** moved onto `BaseModel` (it keeps `created_at`/`updated_at`); revisit only if P1.2 needs `created_by`.

### [x] P1.2 Identity & access (RBAC)
- [x] `iam_*` models (+ role rank); offices master (zone links in P1.3); `seed_permissions` from code registry (81 codes); `seed_roles` (11 system roles; `--reset-defaults`); `seed_offices`
- [x] User create / update / enable / disable / reset password / resend setup via the Keycloak Admin API (compensation on failure)
- [x] Custom role builder + permission matrix UI (copy-from, diff before save)
- [x] Role assignment with scope and validity dates (ending an assignment closes its period; nothing is deleted)
- [x] `HasPermission` (fail closed), `ScopedQuerySetMixin`, `scope_queryset`, `/api/v1/iam/me/` (permissions + scopes)
- [x] Frontend `useAccess`, `<Can>`, `RequirePermission`, permission-filtered menu; Users, Roles, Offices, Login history pages
- [x] E2E journey E2 (`e2e/rbac.spec.ts`)
- Decisions: `file.upload` added to the catalogue (not for `auditor`); `/me/` scopes are a list per code; offices list needs `page.settings`, writes `settings.geo_manage`; login events need `audit.view`; one migration `iam/0003_rbac_models`.

### [x] P1.3 Geo masters
- [x] `geo_op_zone` (4 zones, colours, area codes, quota), `geo_admin_zone`, `geo_ward` (75) with derived zone boundaries
- [x] Sample geography (`generate_sample_wards`, `seed_geo`, all marked SAMPLE) + `import_wards` / `import_admin_zones`; admin UI for zone colour (contrast check), quota and ward→zone mapping
- [x] Routes, restricted roads, slow areas (CRUD + GeoJSON endpoints); public `GET /public/zones/`
- [x] Office ↔ zone links; real OP_ZONE / WARD / OFFICE scope validation (registry, `iam` never imports `geo`); zone/ward pickers in the user-role form
- [x] `BaseMap`, `ZoneLayer`, `GeoJsonLayer`; Settings → Geography page (tabs); e2e journey `geo.spec.ts`
- Decisions: one Geography page with tabs; `iam_office` FKs by string reference; `geo_ward.admin_zone` nullable until DSCC gives the list; sample colours darkened to pass 4.5:1 (`#996600`, `#0B7A7A`); bbox `90.33,23.66,90.50,23.78`.

### [x] P1.4 Rules, fees & calendar admin
- [x] `finance_fee_type` (overlap constraint) + `seed_fees` (10 codes: Schedule II, FORM from 2026-11-03, 4 pending inactive) + `get_fee()` / `fee_for_registration` / `fee_for_renewal` lookup
- [x] Versioning engine (`core/versioning.py`): changes close the version in effect and open a new one; versions in effect are never edited; future ones can be edited/deleted; back-dating only for a super admin with a reason; dry run
- [x] Rule and fee change services (reference + reason, schema validation, audit); calendar services (past dates locked, CSV preview-then-commit); `/core/rules`, `/core/calendar`, `/finance/fee-types`, `/finance/fees/quote` APIs; `is_super_admin` on `/iam/me/`
- [x] Settings hub, Rules (schema-driven forms), NID-limit WARN/BLOCK card, Fees, Calendar (12 months, CSV wizard, working-days helper), shared change dialog with dry-run summary; e2e `settings.spec.ts`
- Decisions: a version that started today cannot be replaced today (switch back from tomorrow); CSV import goes through the existing upload (purpose IMPORT); one Settings hub with sub-pages; an override equal to the normal week removes the calendar exception.
- **Phase 1 complete** (P1.1–P1.4); tag `phase-1`.

---

## Phase 2 — Registry

### [x] P2.1 Person registry
- [x] `person_person` with NID encryption/hash/mask (10/13/17 digits); owner & driver profiles; driver_no generation; `MIN_DRIVER_AGE` rule (already seeded in P1.1)
- [x] Search (NID exact via hash in a POST lookup, name trigram, mobile, owner_no, driver_no, last 4)
- [x] NID verification modes (off/manual/api-mock) via `NidVerifier`
- [x] Person documents upload; reveal with reason + `VIEW_SENSITIVE` audit; Owners/Drivers lists, Add person, person page
- Decisions: persons are city-wide (no zone scope); lookup is POST; reveal needs a reason of 10+ characters and shows for 30 s; AES-256-GCM blob = key id ‖ nonce ‖ ciphertext (ADR-007); production refuses to start without the PII keys.

### [x] P2.2 Vehicles & garages
- [x] Manufacturers, approved models (capacity 2/4); `seed_fleet_masters` (SAMPLE data); Settings → Manufacturers & models; permissions already existed (`vehicle.manage`, `settings.fleet_masters_manage`)
- [x] `fleet_vehicle` (+ photos with history, `op_zone_id` for scoping, normalised unique chassis/motor), ownership history with exclusion constraint
- [x] `geo_garage` (+ owner link), charging points, parking areas on the map with ward detection; vehicle↔garage assignment (one primary at a time)
- [x] Driver assignment (DAY/NIGHT/FULL, exclusion constraints + FULL rule in the service); Vehicles and Garages screens, vehicle page with photos and assignment dialogs
- Decisions: no new permission codes; garage logic in `geo` with a string FK to person; vehicle ward scope = current primary garage's ward; exclusion constraints as raw SQL; same-shift rules in the DB, FULL rule in the service.

### [x] P2.3 Assisted entry wizard (Officer "Add e-rickshaw")
- [x] Steps: owner (find or create by NID) → vehicle → zone & garage → driver(s) → documents → review & submit; autosave, resume from "My drafts"
- [x] Duplicate chassis/motor/NID-limit/quota/NID-unverified/missing-fitness flags inline; owner below `MIN_AGE` blocks
- [x] `workflow_application`, `_document`, `_event` models; submit creates a SUBMITTED COUNTER application (one transaction, full rollback; SLA = 30 working days); read-only application detail, list, timeline, acknowledgement print view; wizard lookups for the operator role
- Decisions: a draft is an Application in DRAFT (nothing created before submit); new persons' NIDs kept only encrypted until submit; duplicate chassis/motor is flagged and **no second vehicle is created**; NID count through a registered-counter list; creator always sees their own applications; acknowledgement is a browser print view (no PDF).

### [x] P2.4 Profiles (360°)
- [x] E-rickshaw profile (all fields in `docs/UI_GUIDE.md` §6)
- [x] Owner profile (vehicles list, 5-limit meter, garages, drivers, dues)
- [x] Driver profile (family status, licence, vehicles, history)
- [x] Timeline component (ownership, assignment, inspections, payments, scans, status)
- [x] Frozen profile payload contracts; global quick search; driver ID card issue + PDF (`core.pdf` with Bangla fonts)

---

## Phase 3 — Applications & approval

### [x] P3.1 Citizen portal: apply & track
- [x] Citizen email-OTP login, profile from NID (safe linking), "My e-rickshaws"
- [x] Schedule I form (NEW, REGULARISE) reusing P2.3 services, document upload, declaration, form fee (mock pay until P4.2)
- [x] Application tracking timeline (citizen-safe); withdraw

### [x] P3.2 Approval engine
- [x] `core.events` dispatcher + event log
- [x] Policies & steps (ANY_ONE/ALL/MIN_N, parallel steps, gates), policy snapshot per application
- [x] Tasks inbox, claim, approve/reject/return/clarify, escalate to higher authority (rank), reassign; citizen clarification reply + resubmission
- [x] SLA timers (working days), amber/red, breach list
- [x] Policy editor UI; seed default chains (`docs/RBAC.md` §5)

### [x] P3.3 Fitness & inspection
- [x] Checklist versions + items; inspection form (tablet friendly), photo evidence
- [x] Certificate issue + Traffic countersign; certificate PDF
- [x] Gates INSPECTION_PASSED + FITNESS_COUNTERSIGNED added to default policies; defect notice + re-inspection

### [x] P3.4 Registration issuance
- [x] On final approval: registration_no, plate serial, plate_no_bn/en, dates (12y), ownership row, annual cycle 1
- [x] Signed QR token; plate artwork PDF (zone colour, white letters)
- [x] Blue Book PDF (vehicle, owner, zone, garage + charging details)
- [x] Annual cycle model + cycle 1; eligibility function; minimal public verify API; plate search
- [ ] (open) driver card QR to the driver's current vehicle (see gaps)

### [x] P3.5 Limits, rejection & appeals
- [x] Per-NID limit (WARN flag / BLOCK) incl. declared other-CC count; nightly over-limit scan
- [x] Zone quota check with row lock
- [x] Rejection letter (bn/en PDF) within 7 working days; refund decision task (the refund task itself is P4.3, which subscribes to `application.rejected`)
- [x] Appeals (10 working days); TRANSFER, DUPLICATE, CANCEL application types
- [ ] (open) record `declared_regs_other_cc` (no API/UI yet), e2e for NID WARN/BLOCK, owner-profile breakdown (see gaps)

### [x] P3.6 Notifications
- [x] Notify subscriber on `core.events`, audiences, templates bn/en, event rules UI, in-app bell
- [x] Email via Gmail SMTP (Mailpit in dev) as the primary channel; SMS adapter kept optional (mock) via Celery; delivery log
- [x] Events wired for every application/registration status change (payment events join in P4 as data: catalogue builder + template + rule)

---

## Phase 4 — Revenue

### [x] P4.1 Invoices & annual cycles
- [x] Invoice generation from fee table (application stage FORM+REG, fitness, renewal, transfer/duplicate); invoice PDF with amount in words; arrears; due dates
- [x] Annual cycle generator (beat), renewal invoices, OVERDUE marking, reminders (60/30/7 days); fitness expiry + economic-life jobs; `make simulate-days`

## Revision R — DSCC change request (new work; order is in `docs/REVISION_R.md`)

**Order:** P5.3 → R0.1 → R1.1 → R1.2 → R1.3 → R2.1 → R2.2 → R2.3 → R3.1 → R3.2 → R3.3 → R4.1 → R4.2 → P4.2 → P4.3 → R5.1 → R5.2 → R5.3 → R6.1 → P5.4 → P6.1 → P5.5 → P6.2 → … The R sub-phases are listed where they run (R0–R4 before P4.2, R5–R6 before P5.4). They count in the totals once the human confirms the new total.

### [x] R0.1 Adopt revision, align docs, remove demo data
- [x] Docs aligned (DATABASE §18, BUSINESS_RULES §10, RBAC §8, API §13, SECURITY §10), ADR-R001…R012, `ABOUT.md`, WORKPLAN Revision R section, `_merge/` merged and deleted
- [x] `purge_demo_data --yes` + `make purge-demo` (dev only) with tests; run on the dev DB; masters and seeds intact
- [x] TODO/STATUS show the new order; asset folders in place
- **Gaps:** totals (x/41) do not include the R sub-phases yet; permission names in `docs/RBAC.md` §8 are proposals; purged citizens' Keycloak accounts remain.
- **Bugs:** found and fixed: TRUNCATE blocked by master FKs / deferred triggers (see CHANGELOG). Open: none.
- **Manual tests (pending, human):** dashboards empty without errors; read `ABOUT.md` and ADR-R001…R012.
- Prompt: `docs/prompts/R0.1-adopt-revision-reset-data.md` · depends on P5.3

### [x] R1.1 Colour zones, administrative zones, 75 wards, boundaries ★
- [x] Seed 4 colour zones + 10 admin zones; 75 wards with admin zone and default colour zone; boundaries traced from the PDF (geodash unreachable; RMS 0.52 m); zone polygons as union of wards; settings pages updated
- **Gaps:** no official boundaries (geodash.gov.bd DNS failure; traced shapes ≈10–25 m); wards 7, 63, 73 colour zone = map judgement; sample garages keep sample positions; admin-zone tick box → R1.3, area overrides → R1.2; preview not viewed in a browser.
- **Bugs:** none open (fixed: PyMuPDF error type, bottom latitude label offset).
- **Manual tests (pending, human):** open `docs/geo/derived/preview.html` vs the PDF; confirm wards 7, 63, 73 and the grey area near 63; change Purple and back in Settings → Geography; list any wrong ward shape here.
- Prompt: `docs/prompts/R1.1-zones-wards-boundaries.md` · depends on R0.1

### [x] R1.2 Areas master
- [x] `geo_area` model, per-ward text-box editor (diff before apply), list/search, override zone
- [x] Excel/CSV import + template (dry run, apply, batch rollback), map-label extraction to `docs/geo/derived/areas_draft.xlsx`, unlisted-area queue (add to ward list / dismiss), area API
- **Gaps:** the draft Excel is raw (651 rows; fragments and landmarks included, 481 rows with confidence ≥ 0.5) and has no Bangla names: the human corrects it; unlisted areas get no data until R1.3 address forms call `report_unlisted`; an area's zone scope uses its ward's zone (a scoped officer cannot see an area whose override points to another zone from that other zone); permission names `geo.area_manage` / `geo.area_add_unlisted` are final but only admin/approver/reviewer hold them; Bangla UI wording needs native review.
- **Bugs:** none open. Found and fixed: `normalise()` first stripped Bangla vowel signs/virama (matched bare consonants), caught by the search test.
- **Manual tests (pending, human):** open `areas_draft.xlsx`, correct about 20 rows, add Bangla names for one ward, import it (dry run first); type areas for one ward in the text box and check the diff screen; override one area's colour zone; roll one import back.
- Prompt: `docs/prompts/R1.2-areas-master.md` · depends on R1.1

### [x] R1.3 Addresses and map
- [x] Address fields on person/garage/application with shared `AddressFields`, ward-override warning, registration area snapshot
- [x] Map layers and controls (admin-zone tick box, ward/area labels, area/ward search), unlisted-area submission
- **Gaps:** e2e written but not run (Playwright image cannot be pulled offline: run `make e2e`); the wizard zone step still offers a zone choice though the server derives it from the owner's area; an existing person without a structured present address gives no registration area; the backend does not force an area on a new owner (the screens do); garage ward still comes from the map pin; Bangla wording needs native review.
- **Bugs:** none open. Fixed: ward-only person edit did not flag the override; undefined state tuple in `correct_registration_area`.
- **Manual tests (pending, human):** citizen application on a phone (pick area, check ward/zone, change ward, submit); officer review shows the yellow badge and corrects the area; map: tick administrative zones, zoom for ward numbers and area names, search an area.
- Prompt: `docs/prompts/R1.3-addresses-and-map.md` · depends on R1.2

### [x] R2.1 Staff profile & signatory
- [x] `iam_staffprofile`, posting history, self-service page, admin edit, signature upload, signatory settings, fitness display of inspector/countersigner
- **Gaps:** e2e not written/run (Playwright image offline); no printed document reads the signatory yet (R4.2/R5.2/R5.3 use `iam.signatory.resolve`); no signature crop tool; the task-review fitness panel lacks the sign-off block; Bangla wording needs native review.
- **Bugs:** none open.
- **Manual tests (pending, human):** edit own profile (designation refused); upload a signature and set the card signatory; check the fitness certificate PDF and inspection screen names.
- Prompt: `docs/prompts/R2.1-staff-profile-signatory.md` · depends on R1.3

### [x] R2.2 Police role & login-only QR
- [x] QR link scheme and resolver; public verify retired; `police` role; 30-day sessions; full-NID display change; mobile-ready OIDC client
- **Gaps:** the 30-day session is configured (Remember Me 30 d, client `officer-long`) but not proven on a real server; Keycloak cannot limit it to police (any staff can use `/officer/?long=1` or tick Remember Me; see SECURITY.md); owner/card QR tokens exist on demand but nothing prints them until R5.3; field scans read vehicle tokens only; `QR_SIGNING_PRIVATE_KEY` is unused and can be dropped later; e2e not run (Playwright image offline); the full-NID reveal still writes one audit row (ADR-R-005 note).
- **Bugs:** none open (reviewer findings fixed, see CHANGELOG).
- **Manual tests (pending, human):** phone camera on a plate QR → login → vehicle profile; `police@dscc.local` (first `/officer/?long=1`) cannot edit; citizen scans a card QR; confirm the 30-day session in Keycloak.
- Prompt: `docs/prompts/R2.2-police-role-login-qr.md` · depends on R2.1

### [x] R2.3 Document/photo viewer
- [x] `DocumentViewer` (zoom/rotate/PDF/next-previous), documents section on application/task/profiles, photo galleries with source labels, access rule
- **Gaps:** manufacturer photo group waits for R3.1/R3.2; no viewer in the citizen portal yet; task screen shows documents first instead of a tab; e2e not written/run.
- **Bugs:** none open.
- **Manual tests (pending, human):** approve an application by looking at its documents inline (desktop + phone); police from another zone opens owner and vehicle profile photos.
- Prompt: `docs/prompts/R2.3-documents-photos-viewer.md` · depends on R2.2

### [x] R3.1 Manufacturer & chassis master
- [x] Manufacturer fields (code, phone, email, contact person; licence optional and hidden), `fleet_chassis_master`, `fleet_battery`, `fleet_vehicle_battery` (history), `fleet_chassis_photo`, statuses with edit locks, permissions `chassis.view/manage/import`, rule `SEAT_CAPACITY_DEFAULT`
- [x] API: CRUD, search/filters, block/unblock, photos, template, import (dry run/apply), batch rollback, vehicle battery history + replace battery
- [x] UI: Settings → Chassis information (list, detail with battery and photos, add/edit, block, import dialog), sidebar entry for `chassis.view`, manufacturers form without licence, battery history + "Replace battery" on the vehicle profile
- **Gaps:** e2e not written/run (Playwright image offline); the vehicle profile does not show the manufacturer's chassis photos yet (the chassis-to-vehicle link is made by R3.2 through `mark_chassis_used`); `chassis.decide_manual` and the application-side selection are R3.2; a chassis may have 1-12 seats but `fleet_vehicle.passenger_capacity` still allows only 2 or 4 (R3.2 must reconcile); no Django-admin registration for the new tables; Bangla wording needs native review.
- **Bugs:** found and fixed while testing: seat capacity 0 fell back to the default (`or` instead of a None check); none open.
- **Manual tests (pending, human):** `docker compose exec backend python manage.py make_chassis_sample --out /tmp/chassis_sample.xlsx` (two manufacturers, 100 rows each), import it in Settings → Chassis information (dry run, apply, roll back, apply again); block one chassis with a reason and unblock it; open a vehicle profile → Battery → Replace battery and check the history; sign in as a reviewer and as police: the list opens, no add/edit buttons.
- Prompt: `docs/prompts/R3.1-manufacturer-chassis-master.md` · depends on R2.3

### [x] R3.2 Chassis selection in applications
- [x] Chassis search in the vehicle step (counter and citizen), server-side auto-fill, `CHASSIS_FIELDS_EDITABLE` setting + audit + "edited after selection" badge, reserve at submit (row lock), release on rejection/withdrawal, USED in the issuance transaction, appeal re-reserve, manual-entry flag + approver banner + add-to-master dialog, manufacturer photos on the vehicle profile
- **Gaps:** e2e not written/run (Playwright image offline); no expiry hook (the application has no EXPIRED state); a re-application for a chassis whose number is already held by a rejected application's vehicle is flagged as a duplicate and creates no second vehicle (the existing duplicate rule), so that chassis stays AVAILABLE meanwhile; the citizen wizard cannot show the "edited" badge (staff only); no UI to pick manufacturer photos for a manually added chassis; Bangla wording needs native review.
- **Bugs:** found and fixed while testing: the vehicle instance kept by submit was stale after linking; the add-to-master answer was overwritten by the engine's own save of the application; a master pick skipped the duplicate-vehicle check; none open.
- **Manual tests (pending, human):** citizen application on a phone using a chassis from the master; counter application with a manual chassis, approve it and add it to the master; turn on "Allow editing details filled from the chassis list" (Settings → Chassis information), edit the colour, check the audit log and the badge.
- Decision: seats include the driver (passengers = seats − 1), ADR-R-016.
- Prompt: `docs/prompts/R3.2-chassis-selection-in-applications.md` · depends on R3.1

### [x] R3.3 Mock NID portal
- [x] `nidmock/` service (own DB `nidmock`, admin login, API key, Excel/CSV import, 200 synthetic records, verify API), Compose service + Nginx `/nidmock/` + `make nidmock-up/-seed/-test/-admin`
- [x] Main system: `MockNidPortalChecker`, `person_nid_check`, permission `person.nid_verify`, endpoints (person, application, counter wizard), "Verify NID" button and result on the application review, the counter person step and person profiles
- **Gaps:** the owner-information-change application (R6.1) does not exist yet, so its button waits for R6.1 (`person.services.check_nid` is ready); e2e not written/run (Playwright image offline); the production stack has no mock portal on purpose; the details table (entered vs on record) is shown only right after the check, later views list the field names; no real EC adapter (P9.2); Bangla wording needs native review.
- **Bugs:** none open (a test literal with a wrong digit count was my own mistake).
- **Manual tests (pending, human):** `make nidmock-up`, `make nidmock-admin`, `make nidmock-seed`; log in at `http://localhost:8080/nidmock/`, add a record (NID starting 999); in the officer portal create a person with that NID and press "Verify NID" with the exact data, with one wrong name, and with an unknown NID; stop the portal (`docker compose stop nidmock`) and check the "service unavailable" message.
- Prompt: `docs/prompts/R3.3-mock-nid-portal.md` · depends on R3.2

### [x] R4.1 VAT & Tax engine
- [x] `finance_tax_setting` (versioned, exclusion constraint, default VAT 15 % / Tax 0), per-fee-type `vat_applicable` / `tax_applicable`, new fees `PLATE_PRINT` 100, `CARD_PRINT` 100, `OWNER_INFO_CHANGE` 1,000, invoice line snapshot (rates, labels, VAT, Tax) and invoice `vat_total` / `tax_total` / `show_tax` with CHECKs
- [x] `finance/tax.py` (`quote_lines`, `compute_line`, `refund_breakdown`, `invoice_summary`), hooked into `create_invoice`; settings `FIRST_ISSUE_PRINT_FEES` and `RENEWAL_INCLUDES_PRINT_FEES`; permission `finance.tax_manage` (catalogue 93)
- [x] API: `/finance/tax/` (+ versions, preview calculator), `/finance/quote/`, fee quote with VAT, fee flags; citizen `form_fee.breakdown`
- [x] UI: Settings → VAT and Tax (current, history, change with dry-run, calculator), fee flags and the three new fees on Settings → Fees, base / VAT / Tax / total on the citizen payment and application screens; invoice PDF with the breakdown in Bangla and English
- [x] P4.1 and related tests updated for the new totals (VAT, and the two print lines on the registration and renewal invoices)
- **Gaps:** Tax is 0 until DSCC finance confirms a legal basis (ADR-R-008/R-018); `refund_breakdown` is built but not wired (P4.3); fines (P6.2) will use the same engine; revenue reports still sum paid amounts and per-fee line totals, which now include VAT (VAT reports are R4.2); no staff invoice detail screen exists, the PDF carries the breakdown; the citizen dues list shows balances (VAT included) without a per-invoice breakdown; `OWNER_INFO_CHANGE` is billed from R6.1; e2e not written/run; Bangla wording needs native review.
- **Bugs:** found and fixed while testing: print fees alone made an application "fee due" when no registration or form fee was active (now added only to a registration invoice).
- **Manual tests (pending, human):** Settings → VAT and Tax: change VAT to 10 % from tomorrow and check today's quote (citizen payment screen, `/finance/quote/`) is still 15 %; set Tax to 15 % and then back to 0 %; read one invoice PDF in Bangla (a sample was checked: base ৳ ১০,৩০০, VAT ১৫ % ৳ ১,৫৪৫, no Tax row, total ৳ ১১,৮৪৫).
- Prompt: `docs/prompts/R4.1-vat-tax-engine.md` · depends on R3.3

### [x] R4.2 Mushak-6.3 & VAT reports
- [x] `finance_mushak63`, gap-free numbering, PDF on `invoice.paid`, cancellation, register list, VAT summary, BIN/supplier settings
- **Gaps:** `refund_vat` is 0 until P4.3; no NBR e-filing export. Reviewer accepted gaps: invoices with no VAT (exempt fee types) get no Mushak-6.3 by design (confirm with DSCC); invoices paid before R4.2 have none (no backfill); the summary's `refund_vat` is wired in P4.3; export has no row cap. **Bugs:** none open. **Manual tests:** `test_pay_invoice --last`, then `/officer/mushak`, set BIN, regenerate (pending the human).
- Prompt: `docs/prompts/R4.2-mushak-6-3-vat-reports.md` · depends on R4.1

### [x] P4.2 Payment channels — **amended by Revision R** (section 0 of its prompt)
- [x] `PaymentGateway` interface; mock gateway with a hosted checkout (Success / Fail / Cancel / Delay)
- [x] Adapters: bKash, Nagad, Rocket (routes through SSLCommerz by default), SSLCommerz: structure, config and switches only, off unless enabled with credentials, every provider-specific part `TODO(PAYMENT-DOCS)`; counter cash and bank slip with maker-checker verification
- [x] Idempotent callbacks, query-before-paid, return/callback/poller (incl. late SUCCESS), reversal, receipts `RCP-YYYY-NNNNNN` + PDF + public verify; every mock-pay path now makes a payment row and a receipt
- [x] UI: citizen Pay page (channel cards, bank slip), return page with polling, my payments; officer Payments list (requery, verify, reverse, raw data), Counter payment; e2e E11 written
- Prompt: `docs/prompts/P4.2-payment-channels.md` · review: independent (phase-reviewer ★): 3 high + 8 medium findings fixed, see CHANGELOG
- **Gaps:** no real adapter is written (no merchant accounts, no provider documentation: `TODO(PAYMENT-DOCS)`; contract tests skipped until recorded sandbox fixtures exist); Rocket route unconfirmed (open question); receipt e-mail carries a link, not the PDF (notify has no attachments); reversal does not call the provider or reopen a submitted application; e2e E11 not run (Playwright image offline); `make ci` stops at `pre-commit` (not installed on this host); "Done when" 7 (sandbox payment) not tested: no credentials.
- **Bugs:** none open. Found by review and fixed: a public return URL could cancel a pending payment; production defaulted to the mock gateway; open redirect via a backslash; rolled-back stale payment; optional merchant reference; idempotency race; spoofable client IP; incomplete secret scrubbing; same-person slip verification; unchecked slip file; NULL payer match.
- **Manual tests (pending, human):** pay through every mock channel with Success / Fail / Cancel / Delay; counter cash; a bank slip verified by a second person; reverse one payment; look at the receipt PDF; check Mailpit for the payment e-mail.
- **Open questions:** Rocket route (direct API or through SSLCommerz); merchant accounts per channel.

### [ ] P4.3 Finance operations — **amended by Revision R** (section 0 of its prompt)
- [ ] Reconciliation upload & matching with channel presets; exception queue with maker/checker
- [ ] Refund decisions (two-person); counter day closing; collections (day/month/FY, channel, fee type, zone) + exports

---

## Phase 5 — Insight (demo milestone)

### [x] P5.1 Status view & KPI layer
- [x] `ops_field_scan` model + `record_scan()` (UI/API in P6.1)
- [x] `rpt_vehicle_status` view (parity with Python eligibility), `rpt_kpi_daily` matview + refresh task
- [x] Selectors + endpoints answering Q1–Q13 (`docs/BUSINESS_RULES.md` §8), drill-downs, trends, map summary; caching; benchmark (command built; **full-size run not completed**, see gaps)

### [x] P5.2 Admin dashboard
- [x] KPI tiles with drill-down lists; zone cards; revenue, channel, pipeline charts; inbox; alerts
- [x] Filters in URL (zone, ward, period, capacity); zone dashboards; activity feed; ECharts wrapper

### [x] P5.3 Map view
- [x] Leaflet + OSM; layers: zones, wards, garages, charging, parking, routes, restricted roads, slow areas
- [x] Per-zone badges (registered / eligible / operating now); heat + recent scans layers; garage clusters; plate search; click-through

### [x] R5.1 Number format & Bangla calendar
- [x] Versioned `fleet_number_format`, formatter + preview, issuance change (2-digit ward + 5-digit global serial), search normalisation, Bangla calendar utility, card label setting
- Prompt: `docs/prompts/R5.1-number-format-bangla-calendar.md` · depends on P4.3 (run first by the human's choice; nothing from P4.3 is used)
- **Gaps:** plate PDF layout is R5.2; no DB unique on the global serial. Reviewer items kept as gaps: the fee-band boundary (more than 2 passengers pays the 4-passenger fee) is in code, not in `core_regulatory_rule`, and needs DSCC confirmation; migration `fleet/0009` cannot be reversed once a vehicle has a capacity other than 2 or 4; `plates.looks_like_plate`/`normalise` are now unused (remove in R5.2); a single-part search term (`00001`) only searches chassis numbers; `ZONE_NUMBER` renders 0 for a zone without a number; `seed_admins` defaults to the two named emails by the human's decision, so a production deployment must set `SEED_ADMIN_EMAILS` if that is not wanted. **Bugs:** none open. **Manual tests:** number mode without prefix + preview; issue two registrations → 00001, 00002 (pending the human).

### [x] R5.2 Licence plate PDF
- [x] Plate template (yellow, Bangla, A5 default) and generator, original e-rickshaw icon, QR from the vehicle token, signatory block, hologram circle
- [x] Settings (colour, A5/A4/custom, label, dates) with a live PDF preview; permission `settings.plate_manage`
- [x] Print gating (ACTIVE, current-cycle invoices paid, one paid `PLATE_PRINT` invoice per print), print-fee invoice, `fleet_document_print`, audit, citizen download of the latest print
- [x] Old plate and plate sheet removed; also fixed at the human's request: capacity "2 or 4" on Review and Submit; admin and super admin act on every approval task
- Prompt: `docs/prompts/R5.2-licence-plate-pdf.md` · depends on R5.1
- **Gaps:** plate size and artwork need DSCC's confirmation; the application number printed is the system's `APP-…` number; the snapshot test checks colours at fixed points (no image diff); the approved-model master keeps its 2-or-4 rule; e2e not written or run; `make ci` stops at `pre-commit` (not installed on this host), the other gates were run one by one.
- **Bugs:** found and fixed: capacity check in `create_vehicle`; admin blocked from tasks. None open.
- **Manual tests (pending, human):** print the plate on A5 paper and scan the QR; change colour/dates in Settings → Licence plate and reprint; as admin approve a task that is not yours; save Review and Submit with a 5-seat chassis.

### [x] R5.3 Registration card PDF
_(Phase R5 closed, tag `phase-R5`; gaps, bugs and manual tests of R5.1–R5.3 are listed under each sub-phase and in CHANGELOG.md.)_
- [x] Card templates (A6, CR80), settings, editable Bangla rules text, gating/fee/print record, new card per renewal
- Prompt: `docs/prompts/R5.3-registration-card-pdf.md` · depends on R5.2

- **Gaps:** rules text is a DRAFT from the Gazette, DSCC to confirm (ABOUT.md); CR80 rules print at about 4 pt and the fit is estimated; no image-diff snapshot; e2e not run; `make ci` stops at `pre-commit` (not installed on this host).
- **Bugs:** none open.
- **Manual tests (pending, human):** print A6 double-sided and check alignment; CR80 proof; correct the rules in Settings → Registration card; print a plate and a card with the sample signature.

### [ ] R6.1 Owner information change
- [ ] Application type `OWNER_INFO_CHANGE`, citizen + officer forms, fee gate, single-step policy, before/after update screen, notifications, card reprint link
- Prompt: `docs/prompts/R6.1-owner-information-change.md` · depends on R5.3

### [ ] P5.4 Reports — **amended by Revision R** (section 0 of its prompt)
- [ ] Report registry + catalogue; async PDF (Bangla) / XLSX / CSV exports with expiry; saved (shared to roles) & scheduled reports (email link)

### [ ] P5.5 Demo data — **amended by Revision R** (section 0 of its prompt)
- [ ] `seed_demo`: ~1,500 owners (some at 5, a few above), ~2,000 vehicles, drivers, garages, applications in all states, payments, scans
- [ ] Demo mode (`demo_tick` keeps operating-now live), presenter accounts, `demo-reset` / `demo-check`
- [ ] `docs/demo/DEMO_SCRIPT.md` (bn/en) passes end to end

---

## Phase 6 — Field operations & enforcement

### [ ] P6.1 Scan & verify (part of M1) — **amended by Revision R** (section 0 of its prompt)
- [ ] Public verify page (`/verify/<token>`): plate, zone colour, status, masked owner
- [ ] Field PWA: camera QR scan + manual plate entry, result card, sighting with GPS, checkpoint mode, offline queue + offline signature check + zone snapshot
- [ ] Hardened public verify API; scan log page; out-of-zone alerts; `make dev-https` (mkcert) for phone testing

### [ ] P6.2 Enforcement — **amended by Revision R** (section 0 of its prompt)
- [ ] Violations (Rule 19 list + road/zone rules; penalties configurable, none in Gazette), evidence with hash + view log, confirmation, cases, actions (warning/fine/suspend/seize/release/revoke fitness/cancel)
- [ ] Suspension with auto-reinstatement job; FINE invoices payable online; appeals with effect reversal; repeat offenders; citizen cases

### [ ] P6.3 Complaints & accidents
- [ ] Public complaint form with email code verification; routing (location → plate → HQ); SLA; public status page; convert to violation
- [ ] Accident register (Rule 18) linked to vehicles/drivers/cases; dashboard cards; reports

---

## Phase 7 — Production readiness

### [ ] P7.1 Security hardening — **amended by Revision R** (section 0 of its prompt)
- [ ] Endpoint permission/scope coverage test; blocking audits, Trivy, ZAP; CSP + headers; prod settings; `check_prod_safety`
- [ ] DB roles + append-only grants; PII key rotation; log PII scan; optional ClamAV; retention jobs; privacy/terms + consent
- [ ] Threat model + pentest guide; `docs/SECURITY.md` §9 ticked with evidence
### [ ] P7.2 Performance
- [ ] Perf dataset (50k vehicles, 5M scans); monthly partitions (audit, events, scans); index work; N+1 assertions
- [ ] Gunicorn/Celery queues/PgBouncer; bundle budgets + Lighthouse CI; k6 baseline vs final results
### [ ] P7.3 Deployment & operations
- [x] Prod compose (`docker-compose.prod.yml`), prod images, Keycloak prod mode, `bootstrap_admin`, `DEPLOY.md`, `make package`, `infra/scripts/smoke-prod.sh` (pulled forward 2026-11-22, ADR-032)
- [ ] Staging variant, secrets files, TLS (provided/Let's Encrypt)
- [ ] Encrypted backups + WAL archiving + restore drill; monitoring/alerts; GlitchTip; release pipeline, deploy/rollback; runbooks; sizing guide
### [ ] P7.4 UAT, data migration, training & go-live
- [ ] Import framework (templates, validation, preview, commit, rollback, provenance, plate reservation)
- [ ] UAT plan + role scripts + sign-off; Bangla manuals + quick cards; in-app help; go-live + hypercare runbooks

## Phase 8 — AI assistant (later)
### [ ] P8.1 Tool catalogue & query understanding — **amended by Revision R** (section 0 of its prompt)
- [ ] 27 read-only tools over report selectors (scope + PII guards); bilingual normaliser + lexicon; router hints; answer templates; coverage against `docs/ai/eval/questions_v1.yaml`
### [ ] P8.2 Local LLM runtime + Ask panel
- [ ] Ollama (profile `ai`), OpenAI-compatible client, Qwen 2.5 small first; orchestrator with template/llm/hybrid modes and guardrails; Ask drawer with sources, streaming, feedback
### [ ] P8.3 Evaluation & model choice
- [ ] `ai_eval` on 200 bn+en questions (400 prompts), dev/test split, metrics; compare Qwen 2.5 sizes, then Qwen 3.5 9B if needed; ADR-025 decision; nightly regression

## Phase 9 — Integrations (GPS optional; no EC/BRTA)
### [ ] P9.1 GPS (optional, flag `GPS_ENABLED`): device registry, ingestion (HTTP + optional Traccar gateway), partitioned points, live cache, simulator, "tracked" KPI
### [ ] P9.2 GPS (optional): geofence engine (out of zone, outside DSCC, restricted road, speeding), alerts, violation drafts (never auto-penalty), live map, track replay
### [ ] P9.3 NID ownership summary on Owner profile + counter check screen (DSCC records, no EC); signed file exchange with DNCC (hash + count only), API behind flags; EC and BRTA stay disabled

---

## Phase 10 — CI/CD with GitHub Actions (planned; start when the human decides)

### [ ] P10.1 GitHub Actions CI/CD
- [ ] `ci.yml`: `hygiene`, `backend`, `frontend`, `audit`, `images` jobs, each calling the Makefile targets of `make ci` (never different commands); third-party actions pinned to commit SHAs
- [ ] `e2e.yml`: nightly/on demand (Keycloak on Mailpit, `make seed-dev-users`, `make e2e`, artefacts); caching for the MinIO source build, Keycloak and Playwright images
- [ ] Dependabot, pull-request template (AGENTS.md §4 checklist), CI badge, `actionlint`

---

## Future (after Phase 9)

### [ ] F1 Flutter officer/police app (prompts written later)
- [x] F1.1 mobile auth & API · F1.2 app shell · F1.3 QR scan → profiles · F1.4 traffic cases · F1.5 offline & release (R2.2 prepares the API and Keycloak client)

### [ ] F2 Mobile (SMS) OTP as an option (prompts written later)

---

## Follow-ups (found during work, not yet scheduled)

- (Audit W8, leftovers) a transfer already stuck is not repaired and "retry issuance" does nothing for it; rejecting a paid service raises no refund request; services can be filed while suspended (undecided); a paid fitness renewal on a cancelled registration is not blocked at inspection (suspected); a year paid in advance gets no refund on cancellation; missing tests: apply rollback, rejection leaves records unchanged, out-of-zone reinstate and history, delivered officer notices.

- (Audit W8.2) `CycleTimeline.tsx` fixes the total at 12 cycles; payment locks invoice then cycle while waive, close and move lock cycle then invoice (rule 16; suspected deadlock).
- (Audit W8.2, DSCC) Does the end of the economic life really forgive overdue renewal years? Today it waives them and cancels their unpaid invoices.

- (Audit W8.1) Portal transfer: the buyer is the applicant, so the seller cannot see or withdraw it and its number is not on the seller's profile; anyone knowing a NID can put an unpaid invoice in that person's dues; any unpaid request blocks printing the plate and card. Needs a design.
- (Audit W8.1) The present address can still be edited without a fee (`PATCH /citizen/me/profile/`), without renumbering; staff with `vehicle.manage` can replace a battery or driver without a request. Needs DSCC's word.
- (Audit W8.1) `OWNER_INFO_CHANGE` is still seeded active beside `OWNER_CHANGE`; `move_ward` formats with today's number format; `_apply_driver_change` locks the vehicle before the driver (rule 16); a service whose fee is inactive is filed free without `FEE_PENDING_DSCC`.
- (Audit W8.1) A duplicate plate or card request ends `READY_FOR_COLLECTION` and no handover can close it (P3.5/W7.2).

- (W8.2, 2026-11-30) `compliance/jobs.py` `LIFE_WARNING_DAYS = (90, 30)` is fixed in the code; make it a rule or a setting.
- (W8.2) `registration.suspended` templates saved by an earlier seed are stale (no `{{ reason }}`, wrong Bangla word); a data migration or a per-event reset would fix existing databases without overwriting edited templates.
- (FX2) `frontend/playwright.config.ts` has `retries: 1`, so `make e2e` can hide a flaky spec (the green runs above used `--retries=0`); decide whether to set it to 0.
- (FX2) Time each e2e spec, find the independent ones and run those in parallel only if the same tests still pass; today all run one at a time.

- ~~R5.2 must switch the plate PDF to the new number~~ done in R5.2 (`fleet/plates.py` removed).
- Fee band boundary (more than 2 passengers = the 4-passenger fee) should come from `core_regulatory_rule`; DSCC to confirm. (found in R5.1)

- `apps/core/tests/test_settings.py::test_settings_module_imports[prod]` and `test_email_mailpit_and_gmail_modes` fail on a machine whose `.env` has `EMAIL_MODE=mailpit` (they read the real environment; fails without the R4.2 changes too). Make them set `EMAIL_MODE` explicitly. (found in R4.2)
- The dev stack must run from this checkout: a second clone `dscc-erickshaw-kilo` once owned the containers and the dev database (its stale `finance 0008_mushak63` was dropped). (R4.2)

- **R4.2:** revenue by fee, by channel, arrears and the KPI revenue (`reports/`) now include VAT; split fee revenue from VAT collected. **P4.3:** `finance.tax.refund_breakdown` does not know earlier partial refunds: bound the cumulative refund per invoice.

- **R3.1:** register `ChassisMaster`, `Battery` and `ChassisImportBatch` in the Django admin (read-only) if the team wants it.

- ~~P1.1 BaseModel for `iam.User`, extensions migration~~ done/decided in P1.1 (see above).
- **P7.1:** GDAL 3.6.2 in `python:3.14-slim-bookworm` triggers `gis.W001` (silenced in `base.py`); move to a newer base image or accept. Run `check --deploy` and gunicorn/`prod.txt` image (not exercised in P0.2).
- **Frontend env:** the `frontend` service gets only `VITE_*` variables (see `docker-compose.yml`); add any new `VITE_*` there and in `src/vite-env.d.ts`.
- **P1.2:** `<Can>` / route guards and menu filtering by `permission` (already on each `menu.ts` item); `/iam/me/` returns empty `permissions`/`scopes` until then. Role/permission checks replace the coarse `IsStaffUser`/`IsCitizenUser`.
- **P10.1:** CI must run the frontend gate in Node 22 (`npm ci`, `lint`, `format:check`, `typecheck`, `test`, `build`); e2e uses the Playwright image `mcr.microsoft.com/playwright:v1.65.1-noble` (large pull: cache it). pre-commit frontend hooks skip when the container is not running, so CI is the hard gate. ESLint is pinned at 9.x (jsx-a11y), TypeScript at 5.9 (typescript-eslint/openapi-typescript): revisit.
- **P10.1:** the e2e job needs Docker with **host networking** (Linux runner) and Keycloak/Mailpit on `EMAIL_MODE=mailpit`; `make e2e` needs `make seed-dev-users` first (dev users) and `KEYCLOAK_ADMIN_CLIENT_SECRET`/`DEV_SEED_PASSWORD` in the env. Backend tests run with `--ds=config.settings.test` forced (the container env `DJANGO_SETTINGS_MODULE=config.settings.dev` would otherwise win).
- **P1.2:** user administration creates Keycloak users through `apps/iam/keycloak_admin.py` (`create_user`, `set_required_actions`, `assign_realm_role` already exist). `iam_login_event` is filled by the beat task `iam.sync_login_events` (user agent is not available from Keycloak events). Assigning realm roles uses the user's own role mappings (backend-admin has no `view-realm`).
- **P1.2:** audit the auth paths: `KeycloakJWTAuthentication` logins and account-linking events are not in `core_audit_log` yet (the table and `audit.record` exist since P1.1).
- **P7.1:** production must set `KEYCLOAK_AUTOPROVISION_STAFF=false`, never run `seed_dev_users`, verify no user has `mfa-exempt-e2e`, replace the realm's `sslRequired=external`/HTTP redirect URIs with the HTTPS public URL, and review that a staff SSO session reused by the citizen client is refused (`account_type_mismatch`, covered by a test).
- **Gmail verification:** run `make kc-config` with `EMAIL_MODE=gmail` to send Keycloak's codes through Gmail (human verifies delivery; Keycloak is currently left on Mailpit).
- **P1.2:** `src/shared/api/schema.d.ts` is still a placeholder; P1.1 uses small hand-written types in `features/audit/types.ts` and `shared/files/`. Run `make api-types` and switch them over when RBAC endpoints arrive.
- **Keycloak realm file:** `infra/keycloak/realm/realm-dscc.json` is generated-style export JSON with explicit flow IDs for the two custom flows (client flow overrides need them); the builtin object IDs were stripped so it imports next to any other realm. Edit it carefully (validate with a throwaway import) and keep secrets/SMTP/users out of it.
- **P10.1:** the MinIO image build takes ~17 min cold; CI must cache it (BuildKit/gha cache) or publish a prebuilt image to a registry, otherwise every e2e run pays it. (The Keycloak realm import is already checked by `smoke-p0.4.sh`.) The Keycloak image (`infra/keycloak/Dockerfile`) downloads the provider JAR from Maven Central at build time.
- **P7.1/P7.3 (decide before P7.1):** MinIO upstream is archived (no security fixes). Accept the risk or move to a maintained S3-compatible store (new ADR).

## Open questions for DSCC

- [ ] Final ward → zone mapping and the 4 official colours (the project ships SAMPLE zones, wards, colours, admin zones, routes, roads and slow areas: see ADR-016)
- [ ] Zone quotas (Rule 3)
- [ ] Annual fitness: DSCC centre or partner workshops?
- [ ] Fees for duplicate plate/Blue Book, transfer, late renewal
- [ ] Refund policy (window, refundable fee codes)
- [ ] Merchant accounts per channel; Rocket integration route (direct or via SSLCommerz)
- [ ] Official copy of S.R.O. 392-Law/2026
- [ ] Data retention periods; hostnames, TLS certificates, backup storage, production SMTP; existing offline registration records for import
- **P1.1 follow-ups:** (a) `FILE_PURPOSE` access is staff-only upload; citizen uploads (P3.x) need a per-purpose rule. (b) Audit write-failure alerting and DB grants: P7.1. (c) Moveable 2026 holidays (Eid etc.) must be added by the human or via P1.4. (d) Audit list endpoint has no `ordering`/search params beyond the filters. (e) The dev DB holds one `minio-check.pdf` test file from verification.
- **P1.2 follow-ups (remaining):** (a) Citizen uploads need their own `file.upload` rule (P3.x). (b) Each E2 run leaves one disabled Django user and one custom role in the dev DB (assignments are history). (c) Keycloak stays; replacing it for development is the human's decision. (d) `validate_ids` and the zone/ward pickers: done in P1.3.
- **P1.2 follow-up fixes (done):** offices list readable with `page.users`; auth events audited (account provisioning, email linking, refused sign-ins once per account and reason per 10 min).
- **P1.3 follow-ups (remaining):** (a) Area-code immutability hook (`geo.services.register_area_code_check`) is wired but does nothing until P3.4. (b) Map tiles need internet (public OSM server, dev only; production needs its own tile provider, ADR-012). (c) The e2e leaves inactive test roads and audit rows in the dev DB (now hidden by default in the lists). (d) Admin zones have no boundaries yet.
- **P1.3 follow-up fixes (done):** layer lists hide inactive rows by default ("show inactive" switch, inactive chip) and the form has an Active switch; admin zones can be created, renamed and switched off (API + Geography tab, audited); the frontend image was rebuilt with `npm ci` against the new lockfile.
- **P1.4 follow-ups:** (a) The four undecided fees (`DUP_PLATE`, `DUP_BLUE_BOOK`, `TRANSFER`, `LATE_RENEWAL`) stay inactive until DSCC sets amounts; `RENEWAL_GRACE_DAYS`, refund rules and `REFUNDABLE_FEE_CODES` are also pending DSCC decisions (Settings → Rules). (b) `calendar.affected_deadlines()` returns an empty list until workflow deadlines exist (`TODO(P3)`). (c) Moveable 2026 holidays are still to be entered by a person (Settings → Calendar or CSV). (d) A rule/fee version that started today can only be changed from tomorrow; a wrong same-day entry needs a super admin back-dating. (e) Rule and fee names are stored in the database; changing seeded wording later needs an admin edit (seeds never overwrite). (f) Fee amounts are not yet used by anything (billing is Phase 4).

---

# Progress logs (kept up to date after every message, sub-phase and phase)

> Standing rule (from the human): after **each of the 5 messages** of a sub-phase, say what was done and what to do next; after **each sub-phase** update TODO.md + STATUS.md (this file's sections below, too) and give the final report; after **each phase** also tag it. Never write P2.x files before the plan is approved.

## A. What has been done so far (changes by sub-phase)

| Sub-phase | Main changes | Commits / tag |
| --- | --- | --- |
| P5.2 Dashboard | activity/pipeline/zone endpoints, revenue gate, `features/dashboard` (tiles + drawer + list pages, zone cards/map, echarts charts with summaries, inbox, feed, zone dashboard), `shared/charts`, E12, scan timezone fix | see `git log` (Refs: P5.2) |
| P5.1 Status & KPIs | `ops_field_scan` + `record_scan`, `rpt_vehicle_status` view (SQL/Python parity test), `rpt_kpi_daily` matview + refresh, Q1–Q13 selectors, KPIs, drill-downs, trends, map summary, `/reports/` API, cache, `kpi_benchmark` | see `git log` (Refs: P5.1) |
| P4.1 Invoices & cycles | Invoices + PDF + words, application-stage invoice behind `FEE_PAID`, fitness fee gate on inspection completion, cycles 2–12 with reminders/OVERDUE/waive, fitness expiry + end-of-life jobs, `make simulate-days`, dues/invoice API, Dues & invoices page, cycle timeline, citizen Dues, notification data, E10 | see `git log` (Refs: P4.1) |
| P3.6 Notifications | `apps/notify` (templates, rules, messages), data-driven subscriber, audiences, whitelisted contexts, restricted template engine, send/retry/resend, Gmail caps, mock SMS, API, bell + notifications page + Settings → Notifications, E9; Phase 3 complete | see `git log` (Refs: P3.6), tag `phase-3` |
| P0.1–P0.5 Foundation | Monorepo, 11-service Docker stack, backend skeleton (health, error envelope, `iam.User`), Vite/React shell (3 themes, bn/en), Keycloak login (staff + passwordless citizen, TOTP, lockout), local quality gate `make ci` | tag `phase-0` |
| P1.1 Core framework | Rules/calendar/numbering/files/audit, Audit-log page, `FileUpload`; ADR-014/015 | `6d79c81` `23f3bb6` `70981c3` |
| P1.2 RBAC | 81 permissions, 11 roles, zone/ward scoping, Keycloak-backed user admin, users/roles/offices/login-history screens | `0197f73` `5a6e0b8` `8d94e60` (+ fixes `7d17161`) |
| P1.3 Geo masters | 4 zones, 75 wards, routes/roads/slow areas (SAMPLE data), derived boundaries, Leaflet map, Settings → Geography; ADR-016 | `75f0a63` `5de5174` `0efcfca` (+ fixes `ae9db32`) |
| P1.4 Rules, fees & calendar | Versioning engine (ADR-017), fee table + seed + `get_fee`, rule/fee/calendar services and APIs, NID WARN/BLOCK switch, Settings hub/Rules/Fees/Calendar (+ CSV import), `is_super_admin` on `/iam/me/` | `0bb969d` `ec23960` `179f9db` `4dce1c2`, tag `phase-1` |
| P2.1 Person registry | NID crypto (`core/pii.py`), person/owner/driver/document/training models, audited services, POST NID lookup, reveal with reason, NID verification modes, Owners/Drivers/Add person/person pages | see STATUS.md |
| P2.2 Vehicles & garages | Manufacturers/models, vehicles (normalised unique chassis/motor, photos with history, DRAFT), ownership/garage/driver-assignment history with DB exclusion constraints, garages/charging points/parking areas with ward detection, vehicle and garage screens, fleet masters page | see STATUS.md |
| P2.3 Assisted entry wizard | `workflow_application/_document/_event`, draft + step validation + flags + atomic submit services, drafts/applications API and operator wizard lookups, six-step counter wizard with autosave/resume, My drafts, application list/detail, acknowledgement print view | see STATUS.md |

Test totals at the last green `make ci`: see STATUS.md (P2.4: backend 700+, frontend 295, e2e profiles/fleet green; `shell.spec.ts` and occasionally `person.spec.ts` flake under load).

## B. Gaps (open, not fixed yet)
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

## C. Fixes made (after review or during verification)

- P2.3 (during build/verify): receipt field saved on blur and swallowed the first "Save and continue" click (no save on blur now); drivers step could send an already-taken shift after a day driver was added; submit raced a draft refetch (404 redirect won over the confirmation page); a submitted application's old draft URL showed a raw 404 (now redirects to the read-only page); blank/bad ids in step data crashed lookups (now "unknown"); a saved new person's NID could not be re-sent unchanged (server restores it by last four digits).

- P2.2 (during build/verify): a driver assignment back-dated before the age rule took effect failed the rule lookup (now checked on the later of start and today); Bangla duplicate message contained the English word "chassis" (separate bn/en labels); the garage form asked for an override reason even outside every ward (now only when a ward was detected); ruff/mypy nits in migrations naming.

- P2.1 (during build/verify): empty `PII_*` keys in the dev `.env` found by the e2e (generated with `gen-secrets.sh`; production now refuses to start without them); circular import `pii` ↔ `exceptions` (late import); wrong page title on the person page; reverse migration run on the dev DB dropped two synthetic e2e persons (use a scratch DB next time).

- P0.1: second review fixed smoke wait, Makefile guards, profile comment.
- P1.2 (`7d17161`): offices list readable with `page.users`; auth events audited; e2e Keycloak screen-order handling.
- P1.3 (`ae9db32`): inactive layer rows hidden with switch/chip and an Active switch; admin-zone write API + "Admin zones" tab; frontend image rebuilt with `npm ci`; toast lost after remount (`mutateAsync`); colour contrast rounding.
- P3.5 (during build): `select_for_update` with a nullable join (`select_related`) failed on Postgres (use `of=("self",)`); the nightly-scan hook and OPEN states did not count RETURNED applications; the Bangla window in the letter used ASCII digits (fixed); the rank rule means the e2e officer cannot decide an appeal they rejected.
- P3.3 (during build): e2e found the task `countersign` action missing from the permission map (403) and the completed form hiding measured values; E5 cancel click hit a document Reject button (scoped to the decision panel); two timed-out e2e runs leaked role grants on the e2e officer (ended)
- P1.4 (during build): versioning overlap bug found by the randomized test (edit ordering); calendar year heading printed "২,০২৬" (thousands separator) found by a UI test; fee names aligned in the dev DB ("(দুই যাত্রী)"); React set-state-in-effect lint fixed with keyed remounts.

## D. "You check" — manual tests for the human (tick when done, note the date)

**P5.2 (sign in as the admin, then as a zone officer and a user without revenue access):**
- [ ] `/officer/`: headline, seven tiles, zone map and cards, four charts, alerts; click "Legally eligible": drawer with vehicles; "View all" opens the full list with the same filters
- [ ] Set the period to "Last 30 days" and pick a zone card, reload: both stay (they are in the URL); Reset clears them
- [ ] Switch Bangla/English and DSCC/Light/Dark: charts and digits follow; each chart has a summary and "Show data"
- [ ] "Open zone" on a card: ward table and top garages; as a zone officer you can open only your zone
- [ ] As a user without `page.revenue`: no revenue tile, no revenue or channel chart
- [ ] Leave the tab in the background for a minute: no extra requests (auto-refresh is paused); come back: numbers refresh

**P5.1 (restart `worker` and `beat`; sign in as the admin and as a zone officer):**
- [ ] `GET /api/v1/reports/questions/?period=today` (browser or `curl` with a token): Q1–Q13 each with definition and source; Q13 shows observed, active and "GPS not enabled" separately; Q11 says interim
- [ ] Same call with `period=month&op_zone=<zone id>`: Q1 equals the zone's registered vehicles; as a zone officer you only ever see your zone
- [ ] In `make shell`: `from apps.ops.services import record_scan` then scan a registration inside and outside its zone: observed goes up, the out-of-zone scan counts in Q9 and appears in `drilldown/out_of_zone/`
- [ ] `make refresh-kpis` then `GET /reports/trends/?metric=applications&period=30d`
- [ ] Check disk space and disk health on the host before any heavy benchmark

**P4.1 (restart `worker` and `beat`; set `EMAIL_MODE=mailpit`):**
- [ ] Counter: submit an application, then Dues & invoices → All invoices: one invoice ৳১০,১০০ (form + registration), PAID by the receipt number; open its PDF (Bangla and English words)
- [ ] Citizen: finish an online application: the payment step shows ৳১০,১০০; "Pay (test mode)" submits it; the Dues tab is empty afterwards
- [ ] Inspector: start an inspection: the fitness fee panel shows ৳১,০০০ and completing is refused until "Pay (test mode)"
- [ ] Vehicle profile → Dues: arrears and the 12 cycle boxes (cycle 1 compliant, the rest later)
- [ ] On a throwaway DB copy only: `make simulate-days DAYS=330` then look at cycle 2 (invoice ৳৫,০০০, reminder mails in Mailpit); `DAYS=400` makes it Overdue and the vehicle not eligible
- [ ] Waive an overdue cycle as the tax officer (`cycle.waive`): its invoice is cancelled and the vehicle becomes eligible again if it has a valid fitness certificate

**P3.6 (restart `worker` and `beat`; set `EMAIL_MODE=mailpit` for these checks unless you are testing Gmail):**
- [ ] Submit an application for an owner with an email: Mailpit (http://localhost:8025) shows a Bangla "জমা হয়েছে" email with the DSCC header and footer; the reviewers' bell shows a new unread item; opening it goes to the application and clears it; "Mark all as read" clears the rest
- [ ] Switch a citizen's language to English: their next emails and in-app messages are in English
- [ ] Settings → Notifications → Templates: edit `application.approved`, watch the preview change; type `{{ nid }}` and see it refused; save, approve an application, the email shows your wording
- [ ] Event rules: switch the `APPLICANT` rule of `application.approved` off: nothing is sent; on again: sent
- [ ] Stop Mailpit (`docker compose stop mailpit`), trigger an event: the delivery log shows it retrying, then FAILED after the 5th try; start Mailpit and press Resend: sent, still one row
- [ ] Set `EMAIL_MAX_PER_MINUTE=2`, trigger four emails: two go out, two wait and go out a minute later
- [ ] **Real Gmail** (`EMAIL_MODE=gmail`, app password): one real email arrives, check spam, Bangla renders, and the daily cap warning appears near 90%

**P3.5 (restart `worker` and `beat`; sign in as an officer, approver, admin and a citizen):**
- [ ] Give one owner five registrations (or declared registrations); submit a 6th: it is flagged red; at final approval the approver must tick "I have reviewed the NID limit warning" and add a comment, and the breakdown (registered / approved / open / declared / other-CC) is shown.
- [ ] Settings → Rules: set `MAX_REG_PER_NID` mode to BLOCK: a new application of that owner is refused at the owner step with "N/5"; an already-submitted one cannot be approved ("NID limit" gate). Set it back to WARN.
- [ ] After 02:00 (or run `workflow.nid_limit_scan`): Owners → "Over the NID limit" lists owners above the limit.
- [ ] Set a zone quota equal to its registrations: the next final approval is refused ("Zone quota is full").
- [ ] Reject an application at the final step (both reasons, 20+ characters): the officer page shows the rejection letter PDF (Bangla correct, appeal deadline 10 working days); the notice date is 7 working days.
- [ ] As the citizen: the rejected application shows the letter, the deadline countdown and the appeal form (grounds + files); file it; a second appeal is not offered; the outcome and decision letter show after the decision.
- [ ] Appeals (admin or a senior role): a peer approver sees "not senior"; the admin overturns: the application is back at final approval for a different approver; or upholds: final.
- [ ] Registration page: Transfer ownership (new owner by id at the counter, consent upload), Request duplicate (plate / Blue Book), Cancel registration; the citizen starts the same from "My e-rickshaws" (buyer by NID only).
- [ ] After a transfer: same plate and number, new owner, old owner's past ownership, new Blue Book number; after a duplicate plate the old QR answers REVOKED; after a cancel the verify answer is REVOKED and the next plate in the zone does not reuse the number.
- [ ] DSCC to confirm: the authority named for appeals, the fee for transfer/duplicates, whether `officer` may start transfers and cancellations, and the appeal decider role.

**P3.4 (stack on the rebuilt image: `docker compose build backend && docker compose up -d backend worker beat`; sign in as reviewer / inspector / traffic / approver / an officer):**
- [ ] Walk an application to the final approval; the application page shows "Registration" with the plate (white Bangla text on the zone colour), the QR, number `DSCC-ER-YYYY-NNNNNN`, valid until 12 years minus a day.
- [ ] Stop the worker (`docker compose stop worker`), approve an application: it stays APPROVED with "Retry issuance"; start the worker or press Retry and see it become ISSUED.
- [ ] Registrations (sidebar): search `গ-০০০১` and `GA-0001`; filter eligible / status; the vehicle opens.
- [ ] As an officer: plate PDF, print sheet (one A4 page, two copies, dashed cut lines), Blue Book PDF (garage and charging, masked NID), Regenerate documents, Re-issue QR with a reason.
- [ ] Set `QR_VERIFY_BASE_URL` to your LAN IP and `BIND_HOST=0.0.0.0`; scan the plate QR with a phone: it opens the verify URL (the page itself arrives in P6.1; the API `/api/v1/public/verify/<token>/?s=…` answers VALID). Change one character of `s`: `signature_valid=false`.
- [ ] After Re-issue QR the old QR answers REVOKED.
- [ ] Open the certificate PDF of that vehicle after Regenerate: registration number and QR present.
- [ ] Settings → Geography: try to change the area code of a zone that has a registration: refused.
- [ ] Citizen (phone width): "My e-rickshaws" shows the plate, status, QR, Blue Book and plate downloads.
- [ ] Global search (Ctrl K) finds the vehicle by plate in Bangla and English.
- [ ] DSCC to confirm: plate size, plate artwork/lettering, Blue Book layout, who may print plates.
- [ ] Generate the real QR key (`infra/scripts/gen-secrets.sh`) into `.env` and back it up.

**P3.3 (after `make seed && make seed-dev-users`; inspector / traffic / citizen):**
- [ ] Inspector: on a task at the Inspector step press "পরিদর্শন শুরু করুন"; horn 45 dB shows "অনুত্তীর্ণ হবে"; complete → defect notice PDF lists the horn in Bangla and English.
- [ ] Press "পুনঃপরিদর্শন শুরু করুন", pass with horn 38 dB; the certificate waits for countersignature.
- [ ] Traffic: "প্রতিস্বাক্ষর ও অনুমোদন করুন" on the task; certificate becomes valid for a year minus a day; refuse another with a reason and see the re-inspection path.
- [ ] Open both PDFs: Bangla correct, all Schedule IV items present, registration no. blank.
- [ ] Citizen: the application shows the defects and the notice download.
- [ ] Tablet width: inspection form buttons easy to tap.

**P3.2 (after `make seed-dev-users`; sign in as reviewer / inspector / traffic / approver / approver.senior):**
- [ ] `/approvals`: Mine / Unclaimed tabs, deadline chips in words, sidebar count badge.
- [ ] Task review: Approve before verifying documents shows the gate message; verify the documents; approve.
- [ ] Reject at a non-final step (explained) and at the final step (both reasons 20+ characters).
- [ ] Ask a clarification; answer it as the citizen; the task's deadline moves.
- [ ] Return an application; as the citizen add a document and resubmit; it restarts at the same step.
- [ ] Escalate as `approver` to `approver.senior`; it shows in their inbox and in the history.
- [ ] Settings → Approval policies: enter a bad gate or role, see the live problems, save a valid edit.

**P3.1 (http://localhost:8080/citizen/, phone-sized window or a phone on the LAN):**
- [ ] Sign up a new citizen, complete the profile with a `999…` NID; the four tabs fit without scrolling.
- [ ] Run the 5-step wizard at 390 px; check the sticky bottom buttons and progress bar; try "I will drive it myself".
- [ ] Confirm, see the test-mode Pay page (৳১০০), pay, read the decision date and timeline.
- [ ] Withdraw before review; identity fields are greyed out after submit.
- [ ] A second citizen using the same NID sees the neutral message.

**P2.4 (http://localhost:8080/officer/):**
- [ ] Open an e-rickshaw: badges, "Not registered" (or the registration and status once issued), Fitness/Dues sections, owner and driver links work, garage map pin.
- [ ] Print the vehicle page (A4, no sidebar, printed-by line).
- [ ] Driver page: issue a card, re-issue with a reason, open the PDF and read the Bangla.
- [ ] One-zone officer on an owner with vehicles elsewhere: "+N অন্য অঞ্চলে", no rows from other zones.
- [ ] Ctrl/⌘+K: search a Bangla name, a chassis, a driver number, a full NID; arrows + Enter.

**P1.4 (do these in the browser at http://localhost:8080/officer/):**
- [ ] Settings → Fees: change a fee from a future date, read the summary, confirm; today's price must stay; then delete the scheduled version.
- [ ] Settings → Rules: change a rule value from a future date; read the NID-limit card Bangla text for WARN and BLOCK.
- [ ] Settings → Calendar: mark a future holiday; try a past date (must be locked); import a small CSV with one bad line (nothing must import).
- [ ] Read the Bangla wording of the new Settings screens and dialogs.
- [ ] Give DSCC the list of the four undecided fees.

**P2.1 (browser, http://localhost:8080/officer/; creating needs `person.create`, e.g. `officer@dscc.local` / `operator@dscc.local`):**
- [ ] Add a person with an NID typed in Bangla digits; tick "driver"; confirm a `DSCC-DRV-…` number and a masked NID.
- [ ] Add the same NID again: the "already registered, open existing" card appears.
- [ ] Reveal the NID: needs a 10+ character reason, shows 30 s, masks again; check Audit log for `VIEW_SENSITIVE`.
- [ ] As a user without `person.view_full_nid`: no reveal button; mobile masked.
- [ ] Upload an NID copy, verify it, then "Verify NID".
- [ ] Read the Bangla wording of the new screens; **back up `PII_ENCRYPTION_KEY` and `PII_HASH_PEPPER` from `.env`**.
- [ ] Start a fresh reviewer session for P2.1 (mandatory, PII).

**P2.2 (browser, http://localhost:8080/officer/; creating needs `vehicle.manage` / `garage.manage`, e.g. `officer@dscc.local`):**
- [ ] Add an e-rickshaw: pick an owner, type a chassis number with spaces/dashes (shows normalised); the same chassis again warns live and saving is refused.
- [ ] Upload photos in the six slots and replace one.
- [ ] Assign a day and a night driver, then a third: read the Bangla conflict message.
- [ ] Add a garage by clicking the map: the ward note shows; assign it as primary garage; "garage owner is vehicle owner" badge.
- [ ] Settings → Manufacturers & models: read the sample badges and the Bangla wording.
- [ ] Start a reviewer session for P2.2.

**P2.3 (browser, http://localhost:8080/officer/; counter users need `application.create_counter`, e.g. `operator@dscc.local`):**
- [ ] Applications → New counter application → NEW; enter an NID in Bangla digits and a new owner; leave after the vehicle step and resume from "My drafts" (it must reopen at the zone step).
- [ ] Choose a zone, add a garage by coordinates, add a day driver (the owner) and a night driver (new person), upload the documents, enter the receipt number.
- [ ] Review: summary correct in Bangla and English; Submit disabled until the declaration is ticked; after Submit read the number and decision date; print the acknowledgement.
- [ ] As a zone approver (e.g. `approver.z1@dscc.local`) open the application: read-only; as an officer of another zone: not visible.
- [ ] Start a reviewer session for P2.3.

**Earlier sub-phases (still open):**
- [ ] P0.4: Keycloak login-code mail through Gmail (`EMAIL_MODE=gmail`, `make kc-config`, register a citizen, check the inbox).
- [ ] P1.2: review the Bangla permission and role names; sign in as a non-admin dev user and check the menu shows only allowed pages.
- [ ] P1.3: look at Settings → Geography (map, ward move, colour contrast); replace SAMPLE data when DSCC supplies it.
- [ ] Set the GitHub default branch to `master` and protect it.

## E. Logs

| Date | Sub-phase | Message | Outcome / what to do next |
| --- | --- | --- | --- |
| 2026-11-20 | P1.4 | 1 Plan → 2 Build → 3 Verify → 4 Commit | All green, committed, pushed, `phase-1` tagged; next: start P2.1 (plan only) |
| 2026-11-20 | P2.1 | 1 Plan | Plan approved (6 decisions listed in the plan) |
| 2026-11-20 | P2.1 | 5 Final report | Reported; P2.2 plan started (plan only, no files until approval) |
| 2026-11-21 | P3.3 | 1 Plan | Plan approved (refusal = revoke + re-inspection without engine change; gates and countersign orchestration in workflow; `limit_rule` column; 6 decisions in the plan); next: Message 2 Build on "go" |
| 2026-11-21 | P3.6 | 1 Plan | Plan approved (notify above workflow/fleet/iam; data-driven subscriber per catalogue event; audiences as in the prompt plus a small `PERMISSION:<code>` extension for admin alerts; whitelisted contexts, no NID/mobile; backoff 1/5/15/60/240 min; Gmail guard via Redis counters; SMS mock to Mailpit; Gmail itself untestable here → manual check); next: Message 2 Build on "go" |
| 2026-11-21 | P3.6 | 2 Build | Built, uncommitted: notify models+migration 0001, catalogue (whitelisted contexts), audiences, restricted template rendering, send/retry/resend, Gmail guard, mock SMS, seeds (32 templates, 22 rules); API (templates, rules, meta, delivery log, `/notify/me/`, `/citizen/notifications/`); bell + notifications page + Settings → Notifications; e2e E9 passes. Backend notify 28 tests, frontend notify 10 tests. NOTE: `.env` has `EMAIL_MODE=gmail`, so dev runs sent a few real emails to `@example.com` addresses through the Gmail account; e2e/Verify must run the stack with `EMAIL_MODE=mailpit`. Full suites running at time of writing |
| 2026-11-21 | P3.5 | 4 Docs + commit | Docs (DATABASE, BUSINESS_RULES, API, RBAC, TESTING, SECURITY note, ADR-031), tracking, `make ci`, commit and push; next: Message 5 final report |
| 2026-11-21 | P3.5 | 3 Verify | migrations reversible, lint clean, backend 906, frontend 381; Done-when 1–6 shown (WARN flag + ack, BLOCK refusal, one of two parallel issuances wins, quota gate, rejection letter + appeal + rank rule + overturn, transfer, cancel + verify REVOKED + serial retired); letters viewed (Bangla digits fixed). Uncommitted; next: Message 4 |
| 2026-11-21 | P3.5 | 2 Build | Built on master, not committed: `workflow/limits.py` (NID + quota checks, locks person→zone→vehicle, scan), mock inter-CC registry, fleet counter, gates `NID_LIMIT_OK`/`QUOTA_AVAILABLE` (migration workflow/0004) + approver acknowledgement, issuance re-check, nightly scan task + owners filter, rejection letters + deadlines, `Appeal` model/services/API (workflow/0005, rank rule, overturn reopens the final step excluding the rejecter), requests/effects for TRANSFER / DUPLICATE_PLATE / DUPLICATE_BLUE_BOOK / CANCEL (+ fleet `transfer_ownership`, `registration_services`), iam grants migration 0006, UI (appeals, request dialog, citizen appeal, acknowledgement), E8. Tests: backend 906 (before the last small changes), frontend 381, e2e E5/E6/E8 green. Gaps: no API/UI to record `declared_regs_other_cc`; e2e covers no NID WARN/BLOCK (needs 5 registrations or rule edits); owner profile has no breakdown banner. Next: Message 3 Verify on "go" |
| 2026-11-21 | P3.5 | 1 Plan | Plan approved (decisions: new types started from the registration by counter and citizen with one short form each; appeals need strictly higher rank and `appeal.decide` is also granted to `admin`; limit/quota as gates on the final step + re-check under person/zone locks at issuance; counting now includes live registrations); next: Message 2 Build on "go" |
| 2026-11-21 | P3.4 | 4 Docs + commit | Docs (DATABASE, BUSINESS_RULES, API, SECURITY, ADR-030, README), tracking, `make ci`, commit and push; next: Message 5 final report |
| 2026-11-21 | P3.4 | 3 Verify | migrations reversible, lint clean, frontend 368, backend 858 + 2 test-isolation fixes (geo registry restore; Celery flag race in the threaded test), suite time cut by switching auto-issuance off in tests; Done-when 1–7 shown, plate/sheet/Blue Book/certificate viewed (sheet fixed to one page); E5+E7 green. Uncommitted; next: Message 4 |
| 2026-11-21 | P3.4 | 2 Build | Built on master, not committed: fleet models (registration, status history, QR token, Blue Book) + compliance `AnnualCycle` (migrations fleet/0004, compliance/0002-0003), `fleet/{plates,qr,bluebook,documents}.py`, `compliance/eligibility.py` + public verify, `workflow/issuance.py` (atomic issue, PDFs after commit, regenerate, reissue QR, subscribers), registrations API, retry-issuance, citizen vehicle docs, plate search, profile blocks (registration/fitness/eligibility now filled), UI (panel, card, list, citizen cards), E5+E7 green, `segno` added (backend image rebuilt). Gaps: driver-card QR not done. Next: Message 3 Verify on "go" |
| 2026-11-21 | P3.4 | 1 Plan | Plan approved (issuance orchestrator in workflow, eligibility + public verify in compliance because fleet sits below them; `segno` dependency; plate size 300x150 flagged; only NEW/REGULARISE; QR key via gen-secrets, I do not touch `.env`); next: Message 2 Build on "go" |
| 2026-11-21 | P3.3 | 4 Docs + commit | Docs, tracking, `make ci`, commit and push; next: Message 5 final report |
| 2026-11-21 | P3.3 | 3 Verify | backend 817, frontend 359, lint clean, migrations reversible; Done-when 1–5 shown, both PDFs viewed as images. Uncommitted; next: Message 4 |
| 2026-11-21 | P3.3 | 2 Build | Built on master, not committed: compliance models/seeds/services/selectors/documents/API, workflow gates `INSPECTION_PASSED`+`FITNESS_COUNTERSIGNED` (migration `workflow/0003`), `countersign` task action, citizen inspection endpoints, `features/fitness` UI, locales, E6 + E5 updated. Tests: backend 816+1, frontend 359+, e2e E5/E6 green. e2e caught two real bugs (task `countersign` 403 missing from permission map; completed form hid measured values) — fixed. Open: profile API `fitness` slot still null (UI reads certificates directly). Next: Message 3 Verify on "go" |
| 2026-11-21 | Change | Logo + optional NID | DSCC logo in the UI; NID optional for person/wizard/Add e-rickshaw (flag `NID_MISSING`, gate `NID_PRESENT`, similar-people hint); backend + frontend tests; separate commits |
| 2026-11-21 | P3.2 | 4 Docs + commit | Docs, tracking, `make ci`, commit and push; next: Message 5 final report |
| 2026-11-21 | P3.2 | 3 Verify | backend 780 passed, lint clean, migrations reversible; Done-when 1–6 shown on a scratch DB; E5 green; full e2e 27/29 (`person`, `rbac` flake under load, both pass alone). Uncommitted; next: Message 4 |
| 2026-11-21 | P3.2 | 2 Build | Built blocks A–F: core.events, approval models/migration, engine+gates+SLA, task/policy/clarification API, inbox/review/policy-editor/citizen UI, seeds + dev users; backend engine/API/citizen tests, frontend 338, e2e E5 passes alone. Uncommitted; next: Message 3 Verify |
| 2026-11-21 | P3.2 | 1 Plan | Plan approved (resubmission = documents and notes only; IN_REVIEW on first officer action; 6 decisions listed); next: Message 2 Build on "go" |
| 2026-11-21 | P3.1 | 4 Docs + commit | Docs, tracking, `make ci`, commit and push; next: Message 5 final report |
| 2026-11-21 | P3.1 | 3 Verify | lint clean; Done-when 1–6 shown on a scratch DB; E4 green; full e2e 26/28 (`applications` and `person` flaked under load, both pass alone). Uncommitted; next: Message 4 |
| 2026-11-21 | P3.1 | 2 Build | Built blocks A–D: workflow online rules, `apps/citizen` (services, selectors, API, throttles), mobile-first citizen portal reusing the P2.3 steps via a mode context, E4 e2e passes alone. Backend 732+ / citizen 32 tests, frontend 317. Uncommitted; next: Message 3 Verify |
| 2026-11-21 | P3.1 | 1 Plan | Plan approved (drivers optional online only; no iam migration; shared step components with a mode prop); next: Message 2 Build on "go" |
| 2026-11-21 | P2.4 | 4 Docs + commit | Docs, tracking, `make ci`, commit and push (hashes in STATUS); next: Message 5 final report; `phase-2` tag after approval |
| 2026-11-21 | P2.4 | 3 Verify | lint/types clean; migration reverse OK; scratch-DB Done-when checks OK; e2e profiles+fleet green alone; full e2e run: person/shell flaky under load. Uncommitted; next: Message 4 |
| 2026-11-21 | P2.4 | 2 Build | Built blocks A–D (PDF engine + driver card, timeline + search, profile endpoints, frontend, e2e spec written, not yet run). Backend 700 tests, frontend 295. Uncommitted; next: Message 3 Verify on "go" |
| 2026-11-21 | P2.4 | 1 Plan | Plan approved (card history table chosen; 7 decisions listed in the plan); next: Message 2 Build on "go" |
| 2026-11-21 | P2.3 | 5 Final report | Reported; waiting for "start P2.4" (plan only) |
| 2026-11-21 | P2.3 | 4 Docs + commit | Docs, tracking, `make ci` green, committed and pushed; next: Message 5 final report, then start P2.4 (plan only) |
| 2026-11-21 | P2.3 | 3 Verify | Verify commands, Done-when 1–6, make ci, full e2e (25/26; only the known shell.spec flake), visual check done; next: Message 4 (docs, commit) on approval |
| 2026-11-21 | P2.3 | 2 Build | Built (models, services, API, wizard UI, tests, e2e E3); all green locally; not committed; next: Message 3 Verify on approval |
| 2026-11-20 | P2.3 | 1 Plan | Plan approved (7 decisions listed in the plan); next: Message 2 Build on "go" |
| 2026-11-20 | P2.2 | 5 Final report | Reported; waiting for "start P2.3" (plan only) |
| 2026-11-20 | P2.2 | 4 Docs + commit | Docs, tracking, `make ci` green, committed and pushed; next: Message 5 final report, then start P2.3 (plan only) |
| 2026-11-20 | P2.2 | 3 Verify | Verify commands, Done-when 1–6 (+ DB-level constraint refusals), make ci, e2e 25/25, visual check done; fixed Bangla duplicate message and the ward-override reason rule; next: Message 4 (docs, commit) on approval |
| 2026-11-20 | P2.2 | 2 Build | Built (models, services, API, UI, tests, e2e); all green locally; not committed; next: Message 3 Verify on approval |
| 2026-11-20 | P2.2 | 1 Plan | Plan approved (7 decisions listed in the plan); next: Message 2 Build on "go" |
| 2026-11-20 | P2.1 | 4 Docs + commit | Docs, tracking, `make ci` green, committed and pushed; next: Message 5 final report, then start P2.2 (plan only) |
| 2026-11-20 | P2.1 | 3 Verify | Verify commands, Done-when 1–7, make ci, e2e, visual check done; fixed a wrong page title; next: Message 4 (docs, commit) on approval |
| 2026-11-20 | P2.1 | 2 Build | Built (crypto, models, services, API, UI, tests, e2e); all green locally; not committed; next: Message 3 Verify on approval |

(Detailed history: `STATUS.md` session log, `CHANGELOG.md`, `git log`.)
| 2026-11-21 | P3.6 | 3 Verify | lint clean; notify backend 28 tests, frontend 392; E9 green; walkthrough on dev DB: bn email in Mailpit, disabled rule → 0 messages, SMTP down → FAILED after 5, resend one row, 32 templates scanned (no NID-like digits) |
| 2026-11-21 | P3.6 | 4 Docs + commit | Docs (ARCHITECTURE §5b table, DATABASE, API, SECURITY §5b, RBAC, UI_GUIDE, TESTING, README, CHANGELOG), TODO/STATUS, `make ci`, commits, tag `phase-3` |
| 2026-11-21 | P4.1 | 1 Plan | Plan approved (invoices + lines from the fee table; application-stage invoice replaces the JSON form-fee gate; counter receipt no. records the invoice PAID until P4.2; fitness invoice blocks inspection completion, staff mock-pay; cycles 2–12 generator, status, reminders, fitness expiry, economic-life jobs with explicit `today` and `make simulate-days`; dues API/UI; notification templates as data); next: Message 2 Build on "go" |
| 2026-11-21 | P4.1 | 2 Build | Built, uncommitted: `finance_invoice`/`_line` (+ backfill of paid dev applications), invoices service + amount in words + PDF, application-stage invoice replacing the JSON form-fee gate (counter receipt = PAID), request invoices, fitness invoice that blocks completion, annual cycles 2–12 (generator, status, reminders, waive), fitness expiry + end-of-life jobs, `simulate_days`, dues API (`/compliance/dues/`, not `/finance/dues/`), invoices API, citizen dues, notification data, Dues & invoices page, cycle timeline, fee panel, citizen Dues tab; e2e E10. Backend suite and full e2e re-run pending |
| 2026-11-21 | P4.1 | 3 Verify | lint clean; frontend 405; e2e E5/E6/E8/E9/E10 green; 400-day simulation (rolled back) showed cycle 2 opening 2027-09-22 with ৳৫,০০০, reminders 60/30/7, OVERDUE 2027-11-22, not eligible; invoice PDF viewed; migrations reversible; E5 inbox pagination finding |
| 2026-11-21 | P4.1 | 4 Docs + commit | Docs (DATABASE, BUSINESS_RULES, ARCHITECTURE, API, UI_GUIDE, TESTING, README, CHANGELOG), TODO/STATUS, `make ci`, commits |
| 2026-11-21 | P5.1 | 1 Plan | Plan approved. Decision (human): skip P4.2/P4.3 for now; revenue/Q11 interim from paid invoices in one module (`reports/revenue.py`), labelled as interim; `ops_field_scan` lands here; matview holds flow metrics, stock KPIs are live from `rpt_vehicle_status`; parity test SQL vs Python eligibility; benchmark on a scratch DB; next: Message 2 Build on "go" |
| 2026-11-21 | P5.1 | 2 Build | Built, uncommitted: `ops_field_scan` + `record_scan` (zone, 20 m restricted-road buffer, results, idempotent); views `rpt_vehicle_status` and `rpt_kpi_daily` (flows; stock live); filters/periods incl. FY; selectors for Q1–Q13, KPIs, drill-downs, trends, map summary; interim revenue module; API under `/reports/`, 60 s cache with event invalidation, beat refresh every 15 min, `make refresh-kpis`; `kpi_benchmark` on a scratch DB. 39 ops+reports tests pass (incl. SQL-vs-Python parity). Full suite and full-size benchmark pending |
| 2026-11-21 | P5.1 | 3 Verify | 40 ops+reports tests green; found the first benchmark measured empty answers (permissions not seeded) and the first view too slow (2.5 s at 10k): rewrote the view with hash joins, one-pass stock aggregate, last-seen table, scope fast paths → KPIs ≈ 160 ms at 10-20k; full-size run aborted by a host disk I/O fault; human said no further testing |
| 2026-11-21 | P5.1 | 4 Docs + commit | Docs (DATABASE §14, BUSINESS_RULES §8, API, ARCHITECTURE, TESTING, README, CHANGELOG), TODO/STATUS, `make ci`, commits |
| 2026-11-21 | P5.2 | 1 Plan | Plan approved: echarts only (no echarts-for-react), lazy-loaded wrapper with text summaries; new `/reports/activity|pipeline|zone/{code}` endpoints; revenue hidden from users without `page.revenue`/`report.revenue` (P5.1 gap fixed here); filters in the URL; zone dashboard + generic drill-down list page; e2e is E12; next: Message 2 Build on "go" |
| 2026-11-21 | P5.2 | 2 Build | Built, uncommitted: backend `/reports/activity|pipeline|zone/{code}` + revenue gate (P5.1 gap fixed) + `windows` in kpis; frontend `features/dashboard` (filters in URL, KPI tiles, drill-down drawer and list page, zone cards and map card, echarts-based charts with text summaries and data tables, inbox, activity feed, zone dashboard), `shared/charts`, `dashboard` locale, routes/menu; e2e E12 passes on the real stack; 17 dashboard vitest + 9 backend dashboard tests; screenshots of 3 themes × 2 languages × desktop/phone taken and viewed. Pipeline drawn as horizontal bars (funnel labels were unreadable). Full suites pending |
| 2026-11-22 | P5.2 | 3 Verify | frontend 423, backend 1045 (2 midnight-rollover flakes pass alone; 1 real UTC-vs-Dhaka bug in `record_scan` fixed); tile numbers = Q endpoint for 3 filter sets; e2e E12, approvals, fitness, billing green; shell e2e updated (placeholder numbers gone); screenshots 3 themes × 2 languages × 2 widths taken, 4 inspected |
| 2026-11-22 | P5.2 | 4 Docs + commit | Docs (API, UI_GUIDE §8, TESTING, CHANGELOG), TODO/STATUS, `make ci`, commits |
| 2026-11-22 | P5.3 | 1 Plan | Plan approved: `leaflet.markercluster` + `leaflet.heat` only (small hooks, no wrappers); server-side bbox/zoom simplification and caching; new `/reports/map/{heat,scans,locate}/`, `/geo/garages/{id}/vehicles/`, `label_point` in the map summary; badges equal dashboard numbers; dashboard map card gets click-to-filter; e2e is part of E12; benchmark small (2,000 vehicles / 300 garages / 20,000 scans) in a scratch DB after a disk check; next: Message 2 Build on "go" |
| 2026-11-22 | P5.3 | 3-4 Verify, docs | Full backend + vitest green, e2e map spec; screenshots fixed popup width and badge overflow; benchmark skipped by the human; docs, `make ci`, commits |
| 2026-11-22 | P5.3 | 2 Build | Backend: bbox/zoom/simplify/cache on layer GeoJSON, `reports/map.py` (heat, scans, locate), garage vehicles, `label_point`, `windows` and ward `observed` in map summary, `map_benchmark` command (not yet run), 12 backend tests. Frontend: `features/map` (page, 8 layers, control, legend, search, garage drawer), `map` locale, route/menu, dashboard card click-to-filter, vitest (32 pass), e2e `map.spec.ts` passes. Next: Message 3 Verify |


## Planned: R07 — payment rules revision (human-initiated, not yet defined)

- [ ] Prompt and scope to be written by the human; it changes the payment rules described in `ABOUT.md` ("Payments as they work today"). Start from tag `snapshot-2026-11-24-pre-R07` (commit `a4919ea`).
- **Likely touch points:** `apps/finance/payments.py` (gate and flows), `finance_payment` constraints, fee table / invoice rules, citizen Pay page, `docs/integrations/PAYMENTS.md`, ADR-024.
- **Gaps carried in:** no real merchant adapter; receipt e-mail has no PDF attachment; reversal does not call the provider; e2e E11 not run; `make ci` stops at the missing `pre-commit`.
