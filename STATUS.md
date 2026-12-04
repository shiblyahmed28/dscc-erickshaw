# STATUS.md — where the project stands

> Updated at the end of every sub-phase and phase, and before any session stops with unfinished work. Read after `CONTEXT_CLAUDE.md`. Keep it short (session log: last 10). History before Revision X: [`docs/archive/STATUS-before-X.md`](docs/archive/STATUS-before-X.md).

## Now

| | |
| --- | --- |
| Current phase | **X6 Driving licence**, 2/3 · progress **`Revision X: 28/36`** · X5 closed (5/5, tag `phase-X5`) and **audited** (tag `phase-X5-audited`) |
| Last completed sub-phase | **X6.2** — Driving exam: slots, scores, retakes (2026-12-04; the exam after the learner permit: the slot, the three parts' score sheet, the attempt, the retake wait, the attempt cap and the rejection — ADR-X53) |
| In progress | nothing half built. Development is **localhost only**. |
| **Next sub-phase** | **X6.3 — Driving licence issue and lifecycle; retire the driver card** (`docs/prompts/X6.3-driving-licence-lifecycle.md`, Sonnet). The independent X6.1 review (★, a fresh session, ADR-X20/ADR-X38) is still owed. |
| Git | **one branch, `puku`** (ADR-X45; tag `pre-X`) · `stash@{0}` kept, local only (TODO.md, X0.1) |
| `make ci` on last commit | **2026-12-03 (X5.4): all gates green — backend 2967 passed / 4 skipped, coverage 94.14 %, frontend 760, build green.** X6.1 (2026-12-04) ran its own regression in Docker: workflow, licensing, notify, iam, core, manufacturing, person, finance and driving — **2153 passed, 4 skipped**; `ruff` / `ruff format` / `mypy` clean over 782 files; the frontend 122 files / 771 tests passed with typecheck and lint clean; the OpenAPI schema in sync and the generated doc sections up to date. X6.2 (2026-12-04, commit `e0e76a8`) ran `apps/driving` — **60 passed** (25 new for the exam) — the whole frontend suite — **123 files / 775 tests passed** — with typecheck and lint clean; `ruff`, `ruff format` and `mypy` clean over 776 files; `makemigrations --check` clean and the migration `driving/0001` reverses and reapplies; the OpenAPI schema regenerated (the six driving exam paths) and in sync; `make check-docs` green. The **whole backend suite** ran twice: 3062 passed, 4 skipped, **1 failed** — the failure is `test_migrations_reverse.py` (`iam`), a pre-existing parallel collision between two xdist workers reversing the `iam` migrations on the same `--reuse-db` database (the file passes 20/20 alone and the collision reproduces on the pre-X6.2 baseline). Not caused by X6.2; the human's `make ci` is still the gate. `make e2e`: 45 passed, 1 flaky (`approvals.spec.ts`, passed on retry and then 2 of 2 without retries) · `make nidmock-test`: 29 OK (last run X2.6) |
| Before Revision X | W0–W7 built and audited; W8 built and audited (manual tests pending); W9–W11 partly built (rebuilt by X4, X6, X7) |

## Next to-do (top 3, from TODO.md)

- 1. **X6.3** (Sonnet): the driving licence issue and its lifecycle; retire the legacy driver card. It adds the `DL_LIC` fee and the decision step after the exam and sets the licence kind back to `DRIVING`. **The independent X6.1 review** (★, a fresh session, ADR-X20/ADR-X38) is still owed. **Phase X5 is closed and audited** (tags `phase-X5` and `phase-X5-audited`, 2026-12-04; the report is `docs/reports/audit-phase-X5.md`).
- 2. **The human decides:** M1 from X5.2 (the company-e-mail refusal tells a paying applicant which addresses have an account), ADR-X44 point 9 (staff chassis records skip the quota and the part numbers), ADR-X46's two judgement calls (grouping by the approved model; the quota from the licence) and ADR-X50's two (the model's status beside the licence's; a filter for each).
- 3. The human's manual tests: X6.2 (as the examiner: book an exam at a slot, sign the three parts, record the result; fail once and sit the retake; run the attempts out and see the rejection), X6.1 (apply online and at the counter), X5.5, X5.4, X5.3, X5.2, X5.1, X3.x, X2.x, X1.x, W8 and W11 lists (TODO.md). **The human's `make ci` is the gate for the phase** (the X5 audit re-ran the X5.5 apps, not the whole suite).

## In progress

Nothing.

Before any test run: `pgrep -af 'fork-session|make ci|pytest'` must show nothing (a daemon-started background Claude session once kept relaunching `make ci`). The e2e sign-up limit is 60 an hour per address and one full run uses about 20: never repeat runs. Docker may need `sg docker -c '…'` in a session started before the group change.

## Completed sub-phases (Revision X; earlier ones in the archive)

| ID | Name | Date | Commit | Review | Notes |
| --- | --- | --- | --- | --- | --- |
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
| X5 Manufacturer licence and model approval | **done, audited** (pass with deferred items; 5/5; 4 bugs and 1 gap fixed; manual tests pending) | `phase-X5`, `phase-X5-audited` |
| X6 Driving licence | in progress (1/3) | X6.1 (the learner permit) |
| X7 Garage and charging licence | not started (0/3) | — |
| X8 Reports and notifications | not started (0/2) | — |
| X9 Final check and documents | not started (0/2) | — |

Earlier phases (0–5, R0–R5, W0–W8, W11): see the archive. Tags `phase-0`…`phase-3`, `phase-R2`…`phase-R5`, `phase-W1`…`phase-W7(-audited)`, `phase-W8-audited`, `pre-X`.

## Decisions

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
| 2026-12-04 | X6.1 | **Built** (the learner permit): the module `backend/apps/driving` — the form (`personal`, `address`), the age check (`DL_MIN_AGE`, from the person's own date of birth), the per-NID DRIVING limit, the counter entry, the verification screen, the LEARNER permit (90 days, the note, the photo, the QR) and the three notifications. `DRIVING_LICENCE` is re-purposed as the learner permit: the form opens at once and the `DL_LEARNER` fee is invoiced after the submit (the prompt's §4 decision). `apps/driving` 35 passed, the frontend 771 passed, typecheck and lint clean, the OpenAPI schema regenerated. Two bugs fixed on the way (the dead `Flag.AGE_CHECK`, the citizen's unreachable options). The whole suite is still the human's `make ci`. Next: the independent X6.1 review (★), then X6.2. |
| 2026-12-04 | X5 audit | **PASS with deferred items** (tag `phase-X5-audited`): 54 items checked, 1 gap built, 4 bugs fixed (the Police read every manufacturer's NIDs, the closed sale, the MANUFACTURER scope on the wrong column, the unbounded endpoints), the model's status surfaced (ADR-X50), 4 `mypy` errors in the X5.5 code fixed, the X5 migrations now reverse-tested. `apps/reports` + `apps/manufacturing` 203 passed, the migrations 20, the frontend 766, lint clean. The whole suite is still the human's `make ci`. Next: X6.1. |
| 2026-12-04 | Phase X5 | **Phase closed** (tag `phase-X5`): all five sub-phases built. The phase entry in CHANGELOG carries the gaps, the bugs and the manual tests. X5.5 was verified without Docker, so the human's `make ci` is still the gate. Next: the X5 audit in a fresh session, then X6.1. |
| 2026-12-03 | X5.5 | Production against quota, chassis ↔ registration, the `MODEL_LICENCES` dataset, the officer page (ADR-X46). Verified without Docker: `apps/reports` 113 passed, X5.5 16, frontend 765, lint and build green. Next: `/phase-done X5`, then the X5 audit. |
| 2026-12-03 | X5.4 ★ | Quota, part numbers, sale and one-time code, freeze, parts match (ADR-X44); review 0 high / 6 medium. `make ci` 2967/760 green; e2e 45 passed, 1 flaky. Next: X5.5. |
| 2026-12-03 | X5.3 | Company renewal, more models, larger quota from the portal; interim model review retired (ADR-X43). `make ci` 2922/752 green; e2e 40/46 then the 6 fixed and rerun. Next: X5.4. |
| 2026-12-03 | X5.2 ★ | Committee, visit and test, quota, issue and company login (ADR-X42); review 1 high / 4 medium fixed, M1 to the human. `make ci` 2902/749 green; e2e 46/46. Next: X5.3. |
| 2026-12-03 | X5.1 ★ | Manufacturer licence application and BUET speedometer master (ADR-X41); review 5 mediums fixed. `make ci` 2875/743 green; e2e 45/45; `caf0190` pushed. Next: X5.2. |
| 2026-12-03 | X4 audit | Pass with deferred items (`phase-X4-audited`): 1 high, 6 mediums and 8 lows fixed; X4.1 independently reviewed; ADR-X40. `make ci` 2857/736 green; e2e 45/45. Next: X5.1. |
| 2026-12-03 | phase X4 | Closed and tagged `phase-X4`. 266 enforcement, report and record tests, migrations, docs and hygiene run now; `make ci` and e2e reused from `2c4ecaa`. Next: `/audit-phase X4` with the X4.1 review. |
| 2026-12-03 | X4.2 | Accident screens and statuses, history on profiles, inspector panel, police dashboard, datasets (ADR-X39). `make ci` 2843/734 green; e2e 45/45. Next: `/phase-done X4`, audit with the X4.1 review. |
