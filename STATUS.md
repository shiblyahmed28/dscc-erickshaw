# STATUS.md — where the project stands

> Updated at the end of every sub-phase and phase, and before any session stops with unfinished work. Read after `CONTEXT_CLAUDE.md`. Keep it short (session log: last 10). History before Revision X: [`docs/archive/STATUS-before-X.md`](docs/archive/STATUS-before-X.md).

## Now

| | |
| --- | --- |
| Current phase | **X2 Agreed changes and foundations** (4/6) · progress **`Revision X: 12/36`** |
| Last completed sub-phase | **X2.4** — Blue Book in Bangla with cases and fines (2026-12-02; self-review) |
| In progress | Nothing is half built. Development is **localhost only**. |
| **Next sub-phase** | **X2.5 — City identity settings** (`docs/prompts/X2.5-city-identity.md`, Sonnet) |
| Git | **one branch, `master`** (tag `pre-X`) · `stash@{0}` kept, local only (TODO.md, X0.1) |
| `make ci` on last commit | **2026-12-02 (X2.4): all gates green — backend 2423 passed / 4 skipped, coverage 93.81 %, frontend 665, build green.** `make e2e`: **45 of 45** |
| Before Revision X | W0–W7 built and audited; W8 built and audited (manual tests pending); W9–W11 partly built (rebuilt by X4, X6, X7) |

## Next to-do (top 3, from TODO.md)

- 1. **X2.5 — City identity settings** (`docs/prompts/X2.5-city-identity.md`): the city name, code, logo and address become settings; the Blue Book cover's fixed Bangla city name and the other documents' fixed names move to them.
- 2. X2.6 — per-NID limits, national hub (mock) and the mock NID portal ★ (Opus, independent review).
- 3. The human's manual tests: W8 and W11 lists, X1.1–X1.5, X2.1–X2.4, the audit's three, X0.1–X0.3.

## In progress

Nothing is half built. **X2.5 — City identity settings:** survey done and plan **approved by the human (2026-12-02)**, no code written yet. The approved plan (prompt: `docs/prompts/X2.5-city-identity.md`):
1. New settings group `city` (DSCC owner; new permission `settings.dscc.city` in `iam/registry.py` with grants, seeds and the count tests): `CITY_CODE`, `CITY_NAME_BN/EN`, `CITY_SHORT_BN`, `PLATE_CITY_BN/EN`, `CITY_ADDRESS_BN/EN`, `CITY_WEBSITE`, `CITY_HOTLINE`, `CITY_LOGO` (a file id; the registry has no file type, so a small upload control), `MAP_CENTER_LAT/LNG`, `MAP_DEFAULT_ZOOM`. Defaults are today's DSCC values.
2. One reader `core/city.py` (`get_city()`); a `{CITY}` token in `core/numbering.py` for the registration and driver prefixes (`DSCC-ER-`, `DSCC-DRV-`; existing numbers keep theirs).
3. The plate prefix stays in the existing managed number format (`fleet/numbering_format.py` `NumberFormat`): `PLATE_CITY_BN/EN` become its defaults, a stored format row still wins.
4. `core/pdf.py` adds a `city` object to every PDF context; about 15 PDF templates and `templates/email/base.html` use it; SMS/OTP (`iam/otp.py`), `notify/defaults.py`, `core/messages.py`, Mushak supplier defaults, `fleet/documents.py` `OFFICE_BN`, the OpenAPI title read it; the PDFs use the uploaded logo with the bundled DSCC image as fallback.
5. Public `GET /api/v1/core/city/` (no sign-in, no secrets) for the portals; then `make api-types`.
6. Frontend: `useCity()` feeds `Logo`, `Brand`, the title and the locale strings that name the city; `BaseMap` reads the centre and zoom; a City settings page with the generic form plus a logo upload.
7. Tests: `CITY_CODE=CCC` changes new number prefixes and PDF headers; the Blue Book cover uses the setting; a grep test forbids the city-name phrases ("Dhaka South", "ঢাকা দক্ষিণ", "ডিএসসিসি") in code outside an allowlist (seeds, settings defaults, migrations, tests, geo data) and a literal "DSCC" in user-facing templates and message catalogues.
8. Docs: ADR, UI_GUIDE, API.md, DATABASE.md, README "After updating" row, CHANGELOG, TODO, STATUS.
**Not renamed on purpose** (multi-tenancy is out of scope): `OrganisationKind.DSCC`, role and permission names, the payee code `DSCC`, `DSCC_BIN`, the settings group names. No schema migration (settings rows only); a server needs `seed_settings`, `seed_permissions`, `seed_roles --add-missing`.
Before any test run: `pgrep -af 'fork-session|make ci|pytest'` must show nothing (a daemon-started background Claude session once kept relaunching `make ci`). Docker may need `sg docker -c '…'` in a session started before the group change.

## Completed sub-phases (Revision X; earlier ones in the archive)

| ID | Name | Date | Commit | Review | Notes |
| --- | --- | --- | --- | --- | --- |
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
| X2 Agreed changes and foundations | in progress (4/6) | — |
| X3 Shared licensing engine | not started (0/5) | — |
| X4 Traffic enforcement | not started (0/2) | — |
| X5 Manufacturer licence and model approval | not started (0/5) | — |
| X6 Driving licence | not started (0/3) | — |
| X7 Garage and charging licence | not started (0/3) | — |
| X8 Reports and notifications | not started (0/2) | — |
| X9 Final check and documents | not started (0/2) | — |

Earlier phases (0–5, R0–R5, W0–W8, W11): see the archive. Tags `phase-0`…`phase-3`, `phase-R2`…`phase-R5`, `phase-W1`…`phase-W7(-audited)`, `phase-W8-audited`, `pre-X`.

## Decisions

- Revision X: ADR-X01…X10, ADR-X-001 and ADR-X25…X27 (`docs/DECISIONS.md`; X26 counter payments, X27 the Blue Book is refreshed in place with the same number). Rule 19 decided 2026-12-01: citizens may see the NID of drivers staff entered (ADR-X24 (8) stands).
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
| 2026-12-02 | handoff | X2.3 and X2.4 done and pushed; X2.5 plan approved (no code); tracking updated. |
| 2026-12-02 | X2.4 | Blue Book in Bangla only with fitness, dues, services, cases and fines, accidents; the `records` block is refreshed in place (same number) after 15 event types (ADR-X27); built from the prompt, not the stash; `make ci` (2423 / 665, 93.81 %) and e2e 45/45 green. |
| 2026-12-01 | X2.3 | Counter payments: panel on the application and task screens, search by application no./name/mobile/NID (POST), police-division scope, officer grants, staff receipt rule (ADR-X26); one `World`-factory regression fixed; `make ci` (2410 / 665, 93.81 %) and e2e 45/45 green after a background session that kept launching `make ci` was stopped. |
| 2026-12-01 | X2.2 | Driver optional; chassis and garage only picked; `POST /citizen/chassis/` (number + sale code, neutral, throttled); officer status; old tests moved to the new rules (ADR-X25); `make ci` (2402 / 660) and e2e 44/44 green. |
| 2026-12-01 | X2.1 review | Independent `phase-reviewer` on `dbc9da8`: PASS WITH FIXES (0 high; medium: person-list `?q=` accepts a full NID; citizens see staff-entered drivers' NIDs, needs decision; 8 low). Human: no fixing now, all recorded in TODO. No tests run (docs only). |
| 2026-12-01 | X2.1 | No masking: full NID/mobile/email/address for staff, sealed NIDs in stored JSON, secrets-only audit, reveal and two permissions removed; in-session reviewer PASS WITH FIXES (4 medium) fixed; `make ci` (2385 / 656) and e2e 44/44 green. Independent review due. |
| 2026-12-01 | Phase X1 closed | Exit check met (test results reused from `cc5d144`); tags `phase-X1` and `phase-W-closed`. Manual tests pending. |
| 2026-12-01 | Audit X1 | Pass with deferred items; fixed a citizen self-paid-fee hole and garage, enforcement, alert, report-doc gaps; `make ci` (2373 / 657) and e2e 44/44 green |
| 2026-12-01 | X1.5 | W8.1/W8.2/W11.1 audits; fixed a transfer NID leak and eight other bugs; docs generated from code; `make ci` (2354 / 656) and e2e 44/44 green |
| 2026-12-01 | X1.4 | Retired fee, REGULARISE on the NEW chain, six failure-event rules, zone_clerk roles removed, photo/font/refund-VAT/e2e fixes, dead code; `make ci` (2334 / 656) and e2e 44/44 green |
