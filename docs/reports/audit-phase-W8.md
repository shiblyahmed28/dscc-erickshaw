# Audit — Phase W8 (After registration, part 1: W8.1 services, W8.2 renewals and actions)

Started 2026-11-30 on branch `kilocode` (the human-authorised exception to master-only) at `efcaf0a`.

## Result: PASS WITH DEFERRED ITEMS

W8.1 and W8.2 did **not** pass as first checked: the tests were green and the auditors found **5 high** bugs (W8.1: a pending request applied to the wrong owner; a request approvable after its payment was reversed; counter service buttons no default non-admin role could reach. W8.2: an on-time fitness renewal leaving the year overdue; an invoice cancellable while being paid) and many medium ones. All 5 high findings are fixed, and the medium bugs apart from the two deferred below, with tests for the main ones. Two medium findings of W8.1 (the portal-transfer design, B11; data editable without a fee, B13) are design or DSCC questions and are deferred. Both sub-phases stay `[~]` until the human's manual tests.

## Baseline

Taken from the runs made on this code the same day (afterwards only result text in `STATUS.md` and one follow-up line in `TODO.md` changed): `make ci` green (backend 2165 passed / 4 skipped, coverage 93.60 %; frontend 645 passed, 102 files; build green); `make e2e` 44 of 44 with retries off. No failing test. `docs/prompts/HOW_TO_USE.md` has no W8 exit check: the two prompts' "Done when" lines and how the two parts meet are used instead.

## Progress

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred (waiting on DSCC/human) | Result |
| --- | --- | --- | --- | --- | --- | --- |
| W8.1 | 28 | 13 partial or broken | 24 | B1–B10, B12, B14–B20, B26 | B11, B13, B21–B24 (design / DSCC / low) | PASS WITH DEFERRED |
| W8.2 | 28 | 10 partial or broken | 18 | B1–B4, B6–B15, B17, weak tests; B5 kept (decision D3) | B16, B18 (low); end-of-life arrears (DSCC) | PASS WITH DEFERRED |

Auditors: two `subphase-auditor` agents, read-only, no tests (2026-11-30). Their findings were read in the code by the main session before being accepted; nothing was reproduced by running it until its regression test was written.

## Decisions (the human, 2026-11-30)

| # | Question | Decision |
| --- | --- | --- |
| D1 | Which fitness certificate counts for a renewal year (W8.2 B1) | Any countersigned certificate still valid on the year's first day, or a later one issued during that year. No "issued within N days" window |
| D2 | Who uses the counter services (W8.1 B3) | Both: `officer` gets `application.create_counter`; `data_entry_operator` gets `page.vehicles` |
| D3 | Can one person complete a cancellation (W8.2 B5) | Keep the admin override (and, as today, a user holding both roles). ADR-W-037 is corrected; no code change |
| D4 | Evidence for service requests (W8.1 B12) | A change of the owner's or a parent's name needs an uploaded document that the officer marks verified; address and battery changes stay as they are |

## Findings and plan

State: `open` until fixed with a regression test. Severity as the auditor gave it.

### W8.1
| ID | Sev | Finding | State |
| --- | --- | --- | --- |
| B1 | high | A request pending across a transfer is applied to the new owner | fixed |
| B2 | high | A reversed fee payment does not stop approval | fixed |
| B3 | high | No non-admin role reaches the service buttons (D2) | fixed |
| B4 | med | A transfer never reaches done | fixed |
| B5 | med | A transfer whose effect fails after approval is stuck | fixed |
| B6 | med | Cancelling leaves open requests and unpaid invoices (= W8.2 B3) | fixed |
| B7 | med | `requests`, `reissue_qr`, `regenerate`, fitness renewal scoped by the vehicles page (= W8.2 B14) | fixed |
| B8 | med | A new owner may have no owner profile | fixed |
| B9 | med | Driver profile screen shows no request numbers | fixed |
| B10 | med | A portal transfer tells about another person by NID | fixed |
| B12 | med | Name change needs no evidence (D4) | fixed |
| B14 | med | Service verification can ask for a chassis decision | fixed |
| B15 | med | Hollow tests | fixed |
| B16–B20 | low | Citizen state chip; TRANSFER offered where refused; Form-1 for service requests; audit `before`; unaudited fee re-pricing | fixed |
| B26 | low | DATABASE.md / RBAC.md describe the old transfer chain | fixed |
| B11, B13, B21–B24 | med/low | Portal-transfer design (seller cannot see or withdraw, unsolicited invoices, unpaid request blocks printing); same data editable without a fee; `OWNER_INFO_CHANGE` still priced; ward move uses today's number format; lock order in driver change; inactive fee files free without a flag | follow-up (TODO.md), needs a design or DSCC |

### W8.2
| ID | Sev | Finding | State |
| --- | --- | --- | --- |
| B1 | high | On-time fitness renewal leaves the year OVERDUE (D1) | fixed |
| B2 | high | A renewal invoice is cancelled while a payment is on its way (money cannot be refunded) | fixed |
| B3 | med | = W8.1 B6 | fixed |
| B4 | med | A cancelled registration can get a new live QR | fixed |
| B5 | med | One person can cancel (D3: kept; ADR text corrected) | fixed (ADR-W-037 corrected) |
| B6 | med | Finance can cancel a renewal invoice and the year is stuck | fixed |
| B7, B8 | med | Cycle open and recompute without row locks (double billing, stale overwrite) | fixed |
| B9 | med | After a transfer, a begun year's notices go to someone who cannot pay | fixed |
| B10 | low-med | Reminders for a paid year | fixed |
| B11 | med-low | A debt owed after cancellation leaves the officer dues | fixed |
| B12 | low | End-of-life warnings not isolated or claimed | fixed |
| B13 | low-med | In-app and cancellation notices lack the reason | fixed |
| B14 | low-med | = W8.1 B7 | fixed |
| B15 | low | Cycle create/open writes not audited | fixed |
| B17 | low | Police see DSCC renewal invoice numbers on cycles | fixed |
| B16, B18 | low | `CycleTimeline` total 12 fixed; possible lock-order deadlock (suspected) | follow-up |
| tests | med | Weak tests listed by the auditor | fixed |

**Deferred (DSCC):** end of the economic life also waives overdue years and cancels their unpaid invoices (documented in `docs/BUSINESS_RULES.md`; no recorded DSCC decision to forgive arrears).

## Verify (re-run after the fixes)

| Prompt command | Result |
| --- | --- |
| `make migrate` | nothing to apply (the audit added no migration) |
| `make test-be && make test-fe`, `make lint`, `make ci` | all gates green: backend 2195 passed / 4 skipped, coverage 93.63 %; frontend 647 passed (102 files); build green; 19 minutes |
| `make e2e` | 44 of 44 passed, retries off, 6.3 minutes. The first run after the fixes had 43 of 44: `fleet.spec.ts` expected the owner's NID masked for a viewer who is shown it automatically (ADR-R-004) and had been passing by timing; the test now hides it and checks only the mask is left (not an app change) |
| `make simulate-days DAYS=330` (W8.2), in a rolled-back transaction | 27 renewal invoices, all `RENEW_4P` with `REN-` numbers, none in year 1, nothing suspended, one paid; counts unchanged after the rollback |

## Phase-level checks

- **Exit check:** none is written for W8. Used instead: the prompts' "Done when" lines and how the parts meet, covered by tests (services end to end and on profiles; renewal invoices from year 2 only; suspend and cancel with history; a transfer against pending requests and renewal bills; cancellation against open requests, bills, QR and dues).
- **Cross-cutting:** no endpoint and no migration added. Writes are scoped by their own permission; the new job and event code writes audit rows; the one new log line carries a request id only; no regulated value added; 11 new messages exist in Bangla and English; the 25 locale file pairs have the same keys. W8 migrations have reverse SQL (printed with `sqlmigrate --backwards`, not run on the dev database; the reverse-migration test is part of `make ci`).
- **Docs:** brought up to date (`CHANGELOG.md` `[Docs]`).

## Fixed, with commits

- `db8396f` — W8.1: approval re-checks (registration, fee, owner, transfer allowed, name proof), transfers and cancellations end, unpaid requests withdrawn, owner profile for a buyer, scoping by the write's own permission, both counter roles, neutral portal refusal, screens (name proof, driver profile numbers, status chip, Form-1), audit of the fee re-pricing, weak tests.
- `a4a502c` — W8.2: the renewal-year fitness rule, no cancel while a payment is on its way, renewal invoices only waived, no QR for a dead registration, locks in the jobs, notices to the payer with reasons, debts kept on the dues list, police see no DSCC invoice, audit of cycle writes, tests.

Tests before → after: backend 2165 → 2195, frontend 645 → 647, coverage 93.60 % → 93.63 %, browser 44 → 44 (all passing).

## Deferred

- **DSCC:** does the end of the economic life forgive overdue renewal years (today it waives them and cancels their invoices)? May present address, battery and driver change without a fee outside a service (B13)?
- **Design:** the portal transfer (B11): the seller cannot see or withdraw it, the buyer is billed, and an unpaid request blocks printing.
- **Low, in `TODO.md` Follow-ups:** W8.1 B21–B24; W8.2 B16, B18 (suspected lock-order deadlock between payment and waiver, not reproduced); a duplicate request that no handover can close.
- **Human:** the manual tests of W8.1 and W8.2; `/phase-done W8`.

## Left over inside findings marked fixed

- W8.1 B5: a transfer that was **already** stuck before this fix is not repaired, and "retry issuance" still does nothing for a transfer.
- W8.1 B6: rejecting a paid service request raises no refund request by itself; a suspended registration still counts as live, so services and transfers can be filed while suspended (no recorded decision).
- W8.1 B15: there is still no test that a failed apply rolls everything back, or that a rejection leaves the records unchanged.
- W8.2 B3: a fitness renewal that is already **paid** on a cancelled registration is not blocked at booking or inspection (the auditor suspected this; not traced).
- W8.2 B11: a future year paid in advance is waived on cancellation with the invoice still paid; no refund is raised.
- W8.2 tests: no out-of-zone test for reinstate or status history (suspend has one); the officer-notice test checks the default texts, not delivered messages; the day-simulation test still accepts either of two statuses.

## Remaining risks

- Nothing in W8 was looked at in a browser by a person, and there is no browser spec for services or renewals; the 44 specs cover the registration flow around them.
- The auditors ran no tests and nothing they reported was reproduced before it was fixed; each fix has a test that exercises the case.
- The new approval checks apply to requests that were already open: one that can no longer be approved must be rejected by an officer; rejecting does not raise a refund by itself for a service fee.
- Automatic withdrawal and the other event handlers run in the worker: restart `worker` and `beat` after the update.
- An earlier-seeded database keeps its old notification texts.
- The branch is `kilocode`, not `master`; this audit ran ahead of the FX5 merge.
