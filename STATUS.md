# STATUS.md — where the project stands

> Updated at the end of every sub-phase and phase, and before any session stops with unfinished work. Read after `CONTEXT_CLAUDE.md`. Keep it short (session log: last 10). History before Revision X: [`docs/archive/STATUS-before-X.md`](docs/archive/STATUS-before-X.md).

## Now

| | |
| --- | --- |
| Current phase | **X3 Shared licensing engine** (4/5) · progress **`Revision X: 18/36`** · X2 closed and audited (`phase-X2-audited`) |
| Last completed sub-phase | **X3.4** — Committees: members, votes, chair decision, minutes ★ (2026-12-02; in-session `phase-reviewer`: PASS WITH FIXES, high and mediums fixed; **independent review in a fresh session due**) |
| In progress | Nothing is half built. Development is **localhost only**. |
| **Next sub-phase** | **X3.5 — Modules in the menu, settings and roles** (`docs/prompts/X3.5-modules-menu-settings.md`, Sonnet), after the independent review of X3.4 |
| Git | **one branch, `master`** (tag `pre-X`) · `stash@{0}` kept, local only (TODO.md, X0.1) |
| `make ci` on last commit | **2026-12-02 (X3.4, committee accounts): all gates green — backend 2746 passed / 4 skipped, coverage 93.97 %, frontend 712, build green.** `make e2e`: **45 of 45** · `make nidmock-test`: 29 OK (last run X2.6) |
| Before Revision X | W0–W7 built and audited; W8 built and audited (manual tests pending); W9–W11 partly built (rebuilt by X4, X6, X7) |

## Next to-do (top 3, from TODO.md)

- 1. **Independent review of X3.4** in a fresh session (`phase-reviewer` on the commit `Refs: X3.4`), then **X3.5 — Modules in the menu, settings and roles** (Sonnet).
- 2. **Decide** (X3.2 review): should zone- or ward-scoped officers handle licence applications (they have no operating zone today)?
- 3. The human's manual tests: X3.4 (a committee of three, `make simulate-committee`, votes, decision, minutes), X3.3 (exam centre slots; a garage checklist with a photo; its PDF; close and reopen a slot; edit a place), X3.2 (chooser, fee screen first), X3.1 (licence list, PDF, QR), the vehicle page (ADR-X30), W8 and W11 lists, X1.1–X1.5, X2.1–X2.6, the audit's three, X0.1–X0.3.

## In progress

Before any test run: `pgrep -af 'fork-session|make ci|pytest'` must show nothing (a daemon-started background Claude session once kept relaunching `make ci`). The e2e sign-up limit is 60 an hour per address and one full run uses about 20: never repeat runs. Docker may need `sg docker -c '…'` in a session started before the group change.

## Completed sub-phases (Revision X; earlier ones in the archive)

| ID | Name | Date | Commit | Review | Notes |
| --- | --- | --- | --- | --- | --- |
| X3.4 | Committees: members, votes, chair decision, minutes ★ | 2026-12-02 | see `git log` (Refs: X3.4) | in-session `phase-reviewer`: PASS WITH FIXES (1 high, 5 medium fixed); **independent review due** | manual test pending; ADR-X34; migrations `core/0015`, `iam/0017`–`0019`, `workflow/0019`, `licensing/0004` |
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
| X3 Shared licensing engine | in progress (4/5) | — |
| X4 Traffic enforcement | not started (0/2) | — |
| X5 Manufacturer licence and model approval | not started (0/5) | — |
| X6 Driving licence | not started (0/3) | — |
| X7 Garage and charging licence | not started (0/3) | — |
| X8 Reports and notifications | not started (0/2) | — |
| X9 Final check and documents | not started (0/2) | — |

Earlier phases (0–5, R0–R5, W0–W8, W11): see the archive. Tags `phase-0`…`phase-3`, `phase-R2`…`phase-R5`, `phase-W1`…`phase-W7(-audited)`, `phase-W8-audited`, `pre-X`.

## Decisions

- Revision X: ADR-X01…X10, ADR-X-001 and ADR-X25…X34 (X34 licence committees, with the human's two decisions of 2026-12-02: the DSCC admin manages Committee accounts too, and officers see votes early; X30 staff vehicle create, X31 one licence record, X32 licence applications on the engine, X33 appointments and checklists; the manufacturer licence's typed number and date are its mirror) (`docs/DECISIONS.md`; X26 counter payments, X27 the Blue Book is refreshed in place with the same number, X28 the city identity is a setting, X29 per-NID limits of every kind and the national hub of hashes and counts). Rule 19 decided 2026-12-01: citizens may see the NID of drivers staff entered (ADR-X24 (8) stands).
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
| 2026-12-02 | handoff | Decided: DSCC admin and super admin both create Committee accounts and grant committee roles (built, `2fe7d4c`); early view of votes intended. `make ci` 2746/712 green; e2e 45/45. Next: independent review of X3.4, then X3.5. |
| 2026-12-02 | X3.4 ★ | Committees (ADR-X34): seats, COMMITTEE workflow stage, votes, quorum, chair decision, minutes, screens. Review high (a seat gave city-wide checklist rights) and mediums fixed; `make ci` 2742/711 green; e2e 45/45. |
| 2026-12-02 | X3.3 review | Independent review in a fresh session: PASS WITH FIXES; slot reopen, departed officer on a move, 500 after leaving an appointment, place edit with ward and English address, five lows; `make ci` 2706/703 green; e2e 45/45. |
| 2026-12-02 | X3.3 | Appointments (slots never overbooked) and scored checklists with PDF (ADR-X33); reviewer mediums fixed; a test-isolation bug from X3.1 found and fixed; `make ci` 2696/700 green; e2e 45/45. |
| 2026-12-02 | handoff | X3.1 and X3.2 built, reviewed and pushed (`6a60091`); next: X3.3 ★ (Opus) with a plan first. |
| 2026-12-02 | X3.2 review | Independent review: PASS WITH FIXES; renewal-once test, licence-fee pay button, rejected documents must be replaced, return reason shown, docs; zone-less licence applications documented (all-zones officers only). |
| 2026-12-02 | X3.2 | Licence applications: neutral states, fee-first gate, licence chains, ISSUE_LICENCE, 12 fees, required-document settings, NID counter parts, citizen chooser and 5 tabs, officer review page (ADR-X32). Reviewer mediums fixed; `make ci` 2605/689 green; e2e 45/45. |
| 2026-12-02 | X3.1 review | Independent review (fresh `phase-reviewer`): PASS WITH FIXES; expired-suspension bypass on the manufacturer page closed, PDF remade on expiry and quota use, reminder look-back, parent lock in quota use, old number refused up front; L4, L5 in TODO. |
| 2026-12-02 | X3.1 | App `licensing` (Licence, LicenceEvent), numbers/validity from settings, actions, quota, nightly expiry and reminders, QR target LICENCE, base PDF, officer and citizen pages; manufacturer licence moved onto the record (ADR-X31). Reviewer high/mediums fixed; `make ci` 2558/685 green; e2e below. |
| 2026-12-02 | Audit X2 | Pass with deferred items; six read-only auditors; fixed: Blue Book refresh on forwarded/withdrawn cases, public logo naming a person's file, hub settings checks, atomic chassis+sale write, malformed id filter 500; the staff vehicle-create decision taken by the human (option a, ADR-X30) and built: a new vehicle picks an approved chassis, typed numbers only for MIGRATION; final `make ci` and e2e results below. |
