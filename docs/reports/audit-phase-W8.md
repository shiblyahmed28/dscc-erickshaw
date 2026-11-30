# Audit — Phase W8 (After registration, part 1: W8.1 services, W8.2 renewals and actions)

Started 2026-11-30 on branch `kilocode` (the human-authorised exception to master-only) at `efcaf0a`.

## Baseline

Taken from the runs made on this code the same day (afterwards only result text in `STATUS.md` and one follow-up line in `TODO.md` changed): `make ci` green (backend 2165 passed / 4 skipped, coverage 93.60 %; frontend 645 passed, 102 files; build green); `make e2e` 44 of 44 with retries off. No failing test. `docs/prompts/HOW_TO_USE.md` has no W8 exit check: the two prompts' "Done when" lines and how the two parts meet are used instead.

## Progress

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred (waiting on DSCC/human) | Result |
| --- | --- | --- | --- | --- | --- | --- |
| W8.1 | 28 | 9 not done | 24 | in progress | transfer billing design; owner-info fee row | BUGS, fixing |
| W8.2 | 28 | 8 not done | 18 | in progress | end-of-life arrears (DSCC) | BUGS, fixing after W8.1 |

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
| B1 | high | On-time fitness renewal leaves the year OVERDUE (D1) | open |
| B2 | high | A renewal invoice is cancelled while a payment is on its way (money cannot be refunded) | open |
| B3 | med | = W8.1 B6 | open |
| B4 | med | A cancelled registration can get a new live QR | open |
| B5 | med | One person can cancel (D3: kept; ADR text corrected) | open (docs) |
| B6 | med | Finance can cancel a renewal invoice and the year is stuck | open |
| B7, B8 | med | Cycle open and recompute without row locks (double billing, stale overwrite) | open |
| B9 | med | After a transfer, a begun year's notices go to someone who cannot pay | open |
| B10 | low-med | Reminders for a paid year | open |
| B11 | med-low | A debt owed after cancellation leaves the officer dues | open |
| B12 | low | End-of-life warnings not isolated or claimed | open |
| B13 | low-med | In-app and cancellation notices lack the reason | open |
| B14 | low-med | = W8.1 B7 | open |
| B15 | low | Cycle create/open writes not audited | open |
| B17 | low | Police see DSCC renewal invoice numbers on cycles | open |
| B16, B18 | low | `CycleTimeline` total 12 fixed; possible lock-order deadlock (suspected) | follow-up |
| tests | med | Weak tests listed by the auditor | open |

**Deferred (DSCC):** end of the economic life also waives overdue years and cancels their unpaid invoices (documented in `docs/BUSINESS_RULES.md`; no recorded DSCC decision to forgive arrears).
