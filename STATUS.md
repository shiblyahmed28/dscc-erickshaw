# STATUS.md — where the project stands

> Updated at the end of every sub-phase and phase, and before any session stops with unfinished work. Read after `CONTEXT_CLAUDE.md`. Keep it short (session log: last 10). History before Revision X: [`docs/archive/STATUS-before-X.md`](docs/archive/STATUS-before-X.md).

## Now

| | |
| --- | --- |
| Current phase | **X3 Shared licensing engine** (1/5) · progress **`Revision X: 15/36`** · X2 closed and audited (`phase-X2-audited`) |
| Last completed sub-phase | **X3.1** — Licence core ★ (2026-12-02; in-session `phase-reviewer` and independent review: PASS WITH FIXES, all high and medium findings fixed) |
| In progress | Nothing is half built. Development is **localhost only**. |
| **Next sub-phase** | **X3.2 — Licence applications on the workflow engine ★** (`docs/prompts/X3.2-licence-applications.md`, Opus), plan first |
| Git | **one branch, `master`** (tag `pre-X`) · `stash@{0}` kept, local only (TODO.md, X0.1) |
| `make ci` on last commit | **2026-12-02 (X3.1 review fixes): all gates green — backend 2562 passed / 4 skipped, coverage 93.90 %, frontend 685, build green.** `make e2e`: **45 of 45** · `make nidmock-test`: 29 OK (last run X2.6) |
| Before Revision X | W0–W7 built and audited; W8 built and audited (manual tests pending); W9–W11 partly built (rebuilt by X4, X6, X7) |

## Next to-do (top 3, from TODO.md)

- 1. **X3.2 — Licence applications ★** (Opus, plan first).
- 2. The manual test of the vehicle page (Add vehicle: pick a chassis; migrated mode types numbers; ADR-X30).
- 3. The human's manual tests: W8 and W11 lists, X1.1–X1.5, X2.1–X2.6, the audit's three, X0.1–X0.3.

## In progress

**X3.2 in progress (2026-12-02), UNCOMMITTED, backend half built:**
- Done (backend): licence types and kinds, 13 neutral states + tracker text, licence transition table (`workflow/transitions.py`), `workflow/licence_apps.py` (fee-first create, paid hook opens the form, save_form, attach_documents, submit with NID limit and required docs, withdraw), engine decision/completion for licence types, `approvals` REVIEWABLE + resubmit fallback, `licensing/application_issue.py` (ISSUE_LICENCE, idempotent, providers) + `services.renew`, extra NID counter parts (`nid_limits.register_part`), 12 fee codes + seed (fee seed test 29), `LICENCE_DOCS_<TYPE>` settings + document types, licence policies in `seed_policies`, migrations `finance/0019_x32_licence_fee_codes`, `workflow/0018_x32_licence_types_states` (applied on dev DB; seed_fees/settings/policies run), notify type labels, fees page groups. `workflow/tests/test_x32_licence_apps.py`: 31 passed.
- Remaining: API (citizen create/list/detail/form/documents/submit/withdraw under `/citizen/licence-applications/`; officer review endpoint), `make api-types`; frontend officer review page, citizen chooser (4 cards), citizen licence-application page, citizen nav regrouped to 5 tabs; lint/mypy; docs (ADR, CHANGELOG, API, BUSINESS_RULES, DATABASE, TODO, STATUS); full `make ci`; ★ reviewer; e2e; commit `Refs: X3.2`.
- Known gaps to record: dashboards/reports do not count licence applications; rejection letter wording is registration-shaped for licence types.

 Before any test run: `pgrep -af 'fork-session|make ci|pytest'` must show nothing (a daemon-started background Claude session once kept relaunching `make ci`). The e2e sign-up limit is 60 an hour per address and one full run uses about 20: never repeat runs. Docker may need `sg docker -c '…'` in a session started before the group change.

## Completed sub-phases (Revision X; earlier ones in the archive)

| ID | Name | Date | Commit | Review | Notes |
| --- | --- | --- | --- | --- | --- |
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
| X3 Shared licensing engine | in progress (1/5) | — |
| X4 Traffic enforcement | not started (0/2) | — |
| X5 Manufacturer licence and model approval | not started (0/5) | — |
| X6 Driving licence | not started (0/3) | — |
| X7 Garage and charging licence | not started (0/3) | — |
| X8 Reports and notifications | not started (0/2) | — |
| X9 Final check and documents | not started (0/2) | — |

Earlier phases (0–5, R0–R5, W0–W8, W11): see the archive. Tags `phase-0`…`phase-3`, `phase-R2`…`phase-R5`, `phase-W1`…`phase-W7(-audited)`, `phase-W8-audited`, `pre-X`.

## Decisions

- Revision X: ADR-X01…X10, ADR-X-001 and ADR-X25…X31 (X30 staff vehicle create, X31 one licence record; the manufacturer licence's typed number and date are its mirror) (`docs/DECISIONS.md`; X26 counter payments, X27 the Blue Book is refreshed in place with the same number, X28 the city identity is a setting, X29 per-NID limits of every kind and the national hub of hashes and counts). Rule 19 decided 2026-12-01: citizens may see the NID of drivers staff entered (ADR-X24 (8) stands).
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
| 2026-12-02 | X3.1 review | Independent review (fresh `phase-reviewer`): PASS WITH FIXES; expired-suspension bypass on the manufacturer page closed, PDF remade on expiry and quota use, reminder look-back, parent lock in quota use, old number refused up front; L4, L5 in TODO. |
| 2026-12-02 | X3.1 | App `licensing` (Licence, LicenceEvent), numbers/validity from settings, actions, quota, nightly expiry and reminders, QR target LICENCE, base PDF, officer and citizen pages; manufacturer licence moved onto the record (ADR-X31). Reviewer high/mediums fixed; `make ci` 2558/685 green; e2e below. |
| 2026-12-02 | Audit X2 | Pass with deferred items; six read-only auditors; fixed: Blue Book refresh on forwarded/withdrawn cases, public logo naming a person's file, hub settings checks, atomic chassis+sale write, malformed id filter 500; the staff vehicle-create decision taken by the human (option a, ADR-X30) and built: a new vehicle picks an approved chassis, typed numbers only for MIGRATION; final `make ci` and e2e results below. |
| 2026-12-02 | Phase X2 | Closed: exit check met (results reused from `c81e777`; check-docs, check-migrations, hygiene run), tag `phase-X2`. Next: `/audit-phase X2`. |
| 2026-12-02 | X2.6 review | Independent review: PASS WITH FIXES (3 medium fixed: seller reported after a transfer, scan skips hub-down owners, citizen sees no officer limit errors); `make ci` and e2e 45/45 green. |
| 2026-12-02 | X2.6 ★ | NidLimitService (5 kinds), mock national hub in nidmock, portal redesign with 300 records, citizen-wizard upload bug fixed; in-session review fixed; `make ci` green (`6de7d5f`); independent review next. |
| 2026-12-02 | handoff | X2.5 done and pushed (`78767a1`); next: X2.6 ★ (Opus) with a plan first. |
| 2026-12-02 | X2.5 | City identity settings: group `city`, `core/city.py`, `{city}` number token, city object in every PDF/e-mail/SMS/message, public endpoint, frontend variables and logo, two scan tests (ADR-X28); `make ci` (2438 / 675, 93.84 %) and e2e 45/45 green. |
| 2026-12-02 | handoff | X2.3 and X2.4 done and pushed; X2.5 plan approved (no code); tracking updated. |
| 2026-12-02 | X2.4 | Blue Book in Bangla only with fitness, dues, services, cases and fines, accidents; the `records` block is refreshed in place (same number) after 15 event types (ADR-X27); built from the prompt, not the stash; `make ci` (2423 / 665, 93.81 %) and e2e 45/45 green. |
| 2026-12-01 | X2.3 | Counter payments: panel on the application and task screens, search by application no./name/mobile/NID (POST), police-division scope, officer grants, staff receipt rule (ADR-X26); one `World`-factory regression fixed; `make ci` (2410 / 665, 93.81 %) and e2e 45/45 green after a background session that kept launching `make ci` was stopped. |
| 2026-12-01 | X2.2 | Driver optional; chassis and garage only picked; `POST /citizen/chassis/` (number + sale code, neutral, throttled); officer status; old tests moved to the new rules (ADR-X25); `make ci` (2402 / 660) and e2e 44/44 green. |
| 2026-12-01 | X2.1 review | Independent `phase-reviewer` on `dbc9da8`: PASS WITH FIXES (0 high; medium: person-list `?q=` accepts a full NID; citizens see staff-entered drivers' NIDs, needs decision; 8 low). Human: no fixing now, all recorded in TODO. No tests run (docs only). |
| 2026-12-01 | X2.1 | No masking: full NID/mobile/email/address for staff, sealed NIDs in stored JSON, secrets-only audit, reveal and two permissions removed; in-session reviewer PASS WITH FIXES (4 medium) fixed; `make ci` (2385 / 656) and e2e 44/44 green. Independent review due. |
| 2026-12-01 | Phase X1 closed | Exit check met (test results reused from `cc5d144`); tags `phase-X1` and `phase-W-closed`. Manual tests pending. |
| 2026-12-01 | Audit X1 | Pass with deferred items; fixed a citizen self-paid-fee hole and garage, enforcement, alert, report-doc gaps; `make ci` (2373 / 657) and e2e 44/44 green |
