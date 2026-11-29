# Check of W8.1 – W11.1 against their prompts (2026-11-30)

**Result: none of the seven sub-phases is built as its prompt describes. All stay `[~]`.**

- **What this is:** the read-only checking step of `/audit-phase`, one `subphase-auditor` per prompt, on branch `kilocode` (working tree). No tests were run and no code was changed.
- **What this is not:** a `/phase-done` (stopped at step 2: W8.1–W11.1 are `[~]`) or a full `/audit-phase` (needs a clean `master`; `kilocode` is not merged, FX5). No tag was made.
- **Evidence levels:** **[checked]** = confirmed again by reading the code in the main session. **[reported]** = the auditor's reading only; confirm before fixing. Nothing was reproduced in the running app, except one auditor's in-memory openpyxl check (W11.1).

## Verdicts

| Sub-phase | Verdict | Prompt's goal met? |
| --- | --- | --- |
| W8.1 services after registration | BUGS | No: no screens; several flows fail |
| W8.2 renewals, suspend/cancel | BUGS | Partly: the renewal engine is sound; suspend is API-only and one-way |
| W9.1 garage management | BUGS | No: approval number, photo screens, capacity/occupancy screens missing |
| W9.2 driver licence | BUGS | No: no licence is ever issued |
| W10.1 enforcement ★ | BUGS, **2 critical** | No: only a case list screen; authorisation holes |
| W10.2 accidents, history | BUGS | No: DSCC is not told; no screen shows accidents |
| W11.1 report builder | BUGS | No: exports broken or unsafe |

## Fix first: security and money

1. **[checked] W10.1 critical:** `POST /api/v1/enforcement/fines/pay/` (`enforcement/views.py` `FinePayView`) settles **any** invoice with any amount: no FINE-kind, payee, status or visibility check, no Payment row or receipt; `invoices.settle` adds no check and runs the paid hooks. `police_operator` and `police_admin` hold its permission, so a police user can mark a DSCC registration fee paid. Recommendation: remove it; the W3.1 recording services already do this properly.
2. **[checked] W10.1 critical:** the case list/detail query is unscoped (`CaseViewSet.get_queryset`); `scoped_cases` and `EnforcementPermission` are used only by a test, so the "scope by division" test proves nothing about the API. [reported] Evidence and accident views are unscoped too, and filing accepts any division.
3. **[checked] W11.1:** a report export can be downloaded through the generic file route by its uploader with no expiry, and by any non-manufacturer holder of `page.audit` regardless of organisation (`core/files.can_access` has no `REPORT_EXPORT` rule).
4. **[checked] W11.1:** XLSX and CSV cells are not escaped (formula injection from names and other typed text).
5. [reported] W10.1: evidence accepts any file id (no uploader or purpose check); idempotency keys are global across users (cases, fines, accidents).
6. **[checked]** W8.2: `vehicle_dues` / `person_dues` ignore the viewer, so Police users see DSCC dues on profiles (against ADR-W-018).
7. [reported] W9.2: licence requirements can be bypassed (`nid_verified` and other facts come from the client; files unchecked). W9.1 and W8.1/W8.2: garage writes, service requests and suspend are not zone-scoped by the acting permission.

## Core flows that do not work

- **[checked] W9.2:** nothing calls `issue_driver_licence`; the approval stops at REGISTERED. [reported] Apply returns 500 when a file id or date is sent (**[checked]** raw validated data goes into a JSON field); a typo in the required-items setting gives 500.
- **[checked] W9.2:** the licence PDF template has corrupted text (mixed Bangla, Hindi, Arabic, Korean, German).
- **[checked] W10.2 / W10.1:** accident and case notification builders need `application_id`, which their payloads lack, so no message is built. [reported] DSCC is not a recipient of `accident.recorded`.
- **[checked] W8.1:** attaching a file to a service request passes a list where a mapping is read (500); ADD driver calls `assign_driver` before the driver profile exists (fails after payment for a new driver).
- [reported] W8.1: battery change drops capacity, voltage and brand without a serial; duplicate unpaid requests are allowed; OWN/DRV request numbers share sequences with owner and driver numbers.
- **[checked] W8.1 / W9.2:** the per-NID limit excludes only FITNESS_RENEWAL, so a service or licence request counts as a vehicle application.
- [reported] W8.2: no reinstate after suspend (the owner message promises it); cancel leaves invoices open; transfer leaves the bill with the old owner; suspend error says "server error"; Bangla says "delayed" for "suspended".
- [reported] W9.1: capacity block races; places are never freed on cancel or reject; pending garages can reach registration; demo purge fails once a garage has a photo.
- **[checked] W11.1:** PDF headers follow registry order, cells follow the saved order. [reported] XLSX fails on a vehicle ward; joins duplicate rows and inflate totals; several filters are ignored; default period "today" hides dues and stock; the export notification link leads nowhere.
- **[checked] W10.1:** fine amounts are hard-coded in a data migration (hard rule 1); the R19-SIGNAL Bangla title is corrupt.
- [reported] W8.2/W10.1: the `REN-` request is never created (W8.2); after a transfer the previous owner is fined and gets the history (W10.1/W10.2); the inspection screen's history is still the W6.2 stub (W10.2).

## Missing screens

Service requests (W8.1) and their review view; suspend (W8.2); capacity, occupancy, warning, photos, approval number (W9.1); apply, issue, licence PDF and history (W9.2); file case, evidence, case detail, settle, forward, withdraw, fine (W10.1; the list has a blank title column and a row click that 404s); accident entry and history on all profiles (W10.2); several report builder and export recovery parts (W11.1).

## Records that overstate

CHANGELOG/TODO say "Gaps: none" or tick items for W9.1, W9.2, W10.1 and W10.2 that are not built (division scoping, idempotency, photos, warnings). Several tests only check the ORM or the event log and would pass with the rule removed (W9.1 approved-only and zone, W10.1 scope, evidence immutability and idempotency, W9.2 history, W10.2 history and notifications). `docs/API.md`, `DATABASE.md`, `docs/RBAC.md` lag, mostly for W9–W10. Corrections to earlier suspicions: `enforcement/__init__.py` exists; the W9.1 block setting is wired.

## Decisions needed before building

1. Reinstate after suspend: build it (recommended; BUSINESS_RULES says ACTIVE ⇄ SUSPENDED), or change the message and docs.
2. Transfer: keep the P3.5 path (verification + CRO, no fee) or follow the W8.1 prompt (fee, DSCC verification only).
3. W10.1 fine amounts are in a committed migration: move them to configurable data marked pending with a new migration (recommended; editing a committed migration needs your yes, hard rule 12).
4. W8.1: citizen self-service, ward-change renumbering, charging for new documents (`SERVICE_DOCS_FREE` is never read).
5. W9.1: may a pending (citizen-proposed) garage go through to registration?

## Recommended order

Security and money (1–7 above) → core broken flows → missing screens → docs and hollow tests; each fix with a regression test. Then FX5 merge and the full `/audit-phase` per phase.
