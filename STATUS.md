# STATUS.md — where the project stands

> Updated at the end of every sub-phase and phase, and before any session stops with unfinished work. Read after `CONTEXT_CLAUDE.md`. Keep it short (session log: last 10). History before Revision X: [`docs/archive/STATUS-before-X.md`](docs/archive/STATUS-before-X.md).

## Now

| | |
| --- | --- |
| Current phase | **X0 Housekeeping and shared memory** (2/3) · progress **`Revision X: 2/36`** |
| Last completed sub-phase | **X0.2** (2026-11-30): shared memory for two accounts, X-aware commands, shorter trackers |
| In progress | Nothing is half built. Development is **localhost only**. |
| **Next sub-phase** | **X0.3 — Revision X rules in AGENTS and docs, remove old prompts** (`docs/prompts/X0.3-revision-x-rules-cleanup.md`, Sonnet) |
| Git | **one branch, `master`** (tag `pre-X`) · `stash@{0}` kept, local only (TODO.md, X0.1) |
| `make ci` on last commit | **2026-11-30 (X0.1, on `18c2874`): all gates green — backend 2195 passed / 4 skipped, coverage 94 %, frontend 647 passed (102 files), build green; 1108 s.** Not rerun after the cleanup (3 temporary files, 1 `.gitignore` line). `make e2e` last: 43 of 44 (discovery: one sign-up throttle failure) |
| Before Revision X | W0–W7 built and audited; W8 built and audited (manual tests pending); W9–W11 partly built (rebuilt by X4, X6, X7) |

## Next to-do (top 3, from TODO.md)

- 1. The human's manual tests of X0.1 and X0.2 (`make up` from this folder; `/catchup` in the other account).
- 2. X0.3.
- 3. The human's pending manual tests of W8.1 and W8.2.

## In progress (only when a sub-phase is half done)

**No sub-phase is half built.**

## Completed sub-phases (Revision X; earlier ones in the archive)

| ID | Name | Date | Commit | Review | Notes |
| --- | --- | --- | --- | --- | --- |
| X0.2 | Shared memory, X-aware commands, shorter trackers | 2026-11-30 | see `git log` (Refs: X0.2) | self | `/catchup` instead of `/resume` (ADR-X-001); manual test pending |
| X0.1 | Merge kilocode into master, clean the repository | 2026-11-30 | `18c2874`, `aa51aed` (Refs: X0.1) | self: `make ci` green | `kilocode` deleted; tag `pre-X`; `stash@{0}` kept; manual test pending |

## Phases

| Phase | Status | Tag |
| --- | --- | --- |
| X0 Housekeeping and shared memory | in progress (2/3) | — |
| X1 Stabilise | not started (0/5) | — |
| X2 Agreed changes and foundations | not started (0/6) | — |
| X3 Shared licensing engine | not started (0/5) | — |
| X4 Traffic enforcement | not started (0/2) | — |
| X5 Manufacturer licence and model approval | not started (0/5) | — |
| X6 Driving licence | not started (0/3) | — |
| X7 Garage and charging licence | not started (0/3) | — |
| X8 Reports and notifications | not started (0/2) | — |
| X9 Final check and documents | not started (0/2) | — |

Earlier phases (0–5, R0–R5, W0–W8, W11): see the archive. Tags `phase-0`…`phase-3`, `phase-R2`…`phase-R5`, `phase-W1`…`phase-W7(-audited)`, `phase-W8-audited`, `pre-X`.

## Blockers / waiting on DSCC or the human

- **The human:** the pending manual tests (TODO.md).
- **DSCC:** does the end of the economic life forgive overdue renewal years (today: yes); confirm wards 7, 63, 73 and give official boundary data; the BIN; official text of the card rules; Tax = 0; pending fees and holidays. More in TODO.md, "Open questions for DSCC".
- **Not fixable by code alone:** real payment, SMS, push and NID providers (accounts, documents, keys).
- A server running the first W10 code must be updated or stopped (a police user could mark any invoice paid).

## Session log (last 10)

| Date | Sub-phase | What happened |
| --- | --- | --- |
| 2026-11-30 | X0.2 | `CONTEXT_CLAUDE.md`, `/handoff`, `/catchup`; commands and agents know X IDs; TODO and STATUS shortened with exact archive copies; force-push forms denied in `.claude/settings.json`. |
| 2026-11-30 | X0.1 | `master` fast-forwarded, pushed, tagged `pre-X`; `kilocode` deleted. A commit "Starting X" made during `make ci` had picked up three coverage temp files: removed and ignored (the human chose to keep the commit). `docs.zip` deleted; stash kept; git hook rebuilt. |
| 2026-11-30 | Audit W8, docs | Independent audit of W8.1 and W8.2; the human decided four rules (ADR-W-038); fixes with tests (approval re-checks, wrong-owner and reversed-payment holes, on-time renewals no longer overdue, no cancel while paying, job locks). Documentation brought up to date, with manufacturers, garages/charging and driver licences as they are. |
| 2026-11-30 | FX2, W8.2, tooling | Browser tests rewritten for the current flow; W8.2 checked against its prompt and completed (owner renewal numbers, renewal window from the rules, cancel keeps two approvals). `make` test targets now hold performance mode. The sign-up limit (60 an hour) failed one repeat e2e run. |
| 2026-11-30 | W8.1, FX3 G1–G3, tooling | Service requests, renewals and report builder fixed; W8.1 completed against its prompt (transfer 500 + VAT without the CRO, portal requests, reviewer view, ward renumbering, `enforcement` migration dependencies fixed with approval); backend tests now run in parallel (64 → 16 min, ADR-W-036). `make ci` green. |
| 2026-11-30 | FX0–FX1 | Inventory written; plan FX added; W11.1 checkpoint committed; 33 backend failures fixed (person API 500, profile counts, purge, driver-licence permission, notify event, tests); `make ci` green |
| 2026-11-28 | W11.1 public demo | Corrected the target server (details kept outside git), created a separate production-style Compose project with Gmail and mock payments, and left the existing port-80 service and loopback staging intact. Public portal routes return 200; seeded admin roles are correct. Gmail SMTP egress times out, so setup emails and human sign-in/report checks remain pending. |
| 2026-11-27 | W10.2 | Accidents to DSCC, violation history on profiles. `enf_accident` model (ACC-YYYY-NNNNNN, status, related_case), `record_accident` service, `AccidentViewSet` (`/api/v1/enforcement/accidents/`), division-scoped, idempotency keys. `accident.recorded` notification event (event_names, catalogue, defaults → OWNER EMAIL+IN_APP). Violation/accident counts on PersonDetailSerializer, VehicleDetailSerializer, VehicleProfile. Police dashboard `_accidents()` adds accident counts by status cut by division. `EnfCaseSerializer.actions` returns suspend/cancel URLs for open cases against a vehicle with a live registration. 6 tests in `test_accident.py`, ruff clean. Gaps resolved: police dashboard accident figures wired; DSCC suspend/cancel action links on case serializer. |
| 2026-11-28 | W11.1 remediation | Replaced the malformed W11.1 changelog entry; completed builder/fixed-report UI, dataset-specific scopes, export controls, totals, notification coverage, generated API types, and deployment guide. Focused backend tests 31 passed; frontend 628 passed; frontend typecheck and API generation passed. Full lint blocked by 17 mypy errors in untouched fleet/enforcement files; e2e was still running with failures at update time. No commit or deployment yet; target mapping and in-place backup were confirmed. |
| 2026-11-27 | W10.1 | Enforcement: Rule 19 cases, evidence, fines ★. `enforcement` app: `EnfOffenceType` (10 seeded offence types), `EnfCase` (FILED→SETTLED/FORWARDED_TO_COURT/WITHDRAWN), `EnfEvidence` (append-only, sha256). Services: `file_case`, `settle_case`, `forward_to_court`, `withdraw_case`, `attach_evidence`, `invoice_paid_hook` (auto-settles case when fine invoice paid). API: `/api/v1/enforcement/` — offence-types, cases (file/settle/forward/withdraw/attach-evidence), evidence, fines/pay — division-scoped, idempotency keys. Fixed W10.1 gaps: all enforcement error codes registered in messages.py (`PERMISSION_REQUIRED`, `OFFENCE_NOT_FOUND`, `DRIVER_NOT_FOUND`, `OWNER_NOT_FOUND`, `SUBJECT_TYPE_INVALID`, `EVIDENCE_FILE_NOT_FOUND`, `CASE_ALREADY_CLOSED`, `FINE_FEE_NOT_CONFIGURED`); enforcement notification events registered (`enforcement.case_filed/settled/forwarded/withdrawn` in event_names/catalogue/defaults); `payments.settle()` verified. 15 tests in `test_enforcement.py`, ruff clean. |
