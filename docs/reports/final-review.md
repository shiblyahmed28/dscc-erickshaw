# X11 — Final review

Started 2026-12-24 at `dae8271`. This file is the resume point. Left out by the human (2026-12-24): live SMS checks, X15, the rest of the mobile app, RD1 and RD2 (ride app).

**Status words:** OPEN (to fix here) · DECIDE (the human) · FIXED (commit) · DEFERRED (decision, date) · CLOSED (already done or no longer true).
**Evidence:** "code" = read in today's code on 2026-12-24; "lead" = from an older report, still to be confirmed before any fix.

| Block | State |
| --- | --- |
| F0 Inventory | done; decisions asked |
| F1 Test health · F2 Security and money · F3 Workflows · F4 X0–X5 · F5 X6–X10, H1 · F6 Close | not started |

## Inventory

### To fix (no decision needed)

| Id | Item | Area | Severity | Evidence | Block | State |
| --- | --- | --- | --- | --- | --- | --- |
| I-01 | A citizen's chassis claim is not tied to the sale and never expires: it stays good after the sale code is replaced or the chassis is sold to somebody else | fleet, citizen | medium, security | code: `chassis_services.claim_token`, `claim_valid` | F2 | OPEN |
| I-02 | A driver change locks the vehicle before the person, against the lock order (rule 16): possible deadlock with issuance | workflow, fleet | medium | code: `service_requests._apply_driver_change`, `fleet.services.assign_driver` | F2 | OPEN |
| I-03 | A NID or vehicle that becomes known between the step check and the submit may answer a citizen with that record's data | workflow | medium, privacy | lead | F2 | OPEN |
| I-04 | A tag key file that other users can read only logs a warning, also in production | tags | medium, security | code: `tags/keys.py` | F2 | OPEN |
| I-05 | Inspection actions are scoped by the page right, not by the right for the action | compliance | low | code: `compliance/selectors.scope_inspections` | F2 | OPEN |
| I-06 | Adding any person or vehicle by id to an accident from outside the officer's area | enforcement | low | lead | F2 | OPEN |
| I-07 | A refused account change still uses up one of the officer's daily changes; some audit rows are written after the Keycloak call | citizen | low | code: `account_admin._spend_change` | F2 | OPEN |
| I-08 | The company set-up e-mail goes out before the licence issue is committed | manufacturing | low | lead | F2 | OPEN |
| I-09 | Independent review of X16 and X17 owed | fleet, workflow | — | X16 has an audit, X17 has none | F2 | OPEN |
| I-10 | Limits fixed in code against rule 21: shortest rejection reason (20), shortest sale code (6), export kept 24 h | core | low | code | F4 | OPEN |
| I-11 | The driving exam is checked against today, not the slot's day: it can be booked for a day after the learner permit ends | driving | medium | code: `driving/exam.book` | F5 | OPEN |
| I-12 | A charging point's operator is filled with the electricity provider | garage | low, wrong data | code: `garage/issue.py` | F5 | OPEN |
| I-13 | The browser suite retries a failed test once, which can hide a flaky one | tests | medium | code: `playwright.config.ts` | F1 | OPEN |
| I-14 | Frontend unit tests time out at 5 s in a loaded full run | tests | medium | seen 2026-12-24, three runs | F1 | OPEN |
| I-15 | `make nidmock-test` is not part of `make ci` | tests | low | code: `Makefile` | F1 | OPEN |
| I-16 | Known flakes: a random foreign key in `test_x132_chip`, fixed 999 NIDs that can collide, the reader rate test | tests | low | lead | F1 | OPEN |
| I-17 | Unused Keycloak flow `dscc-citizen-email-otp` in the realm file | infra | low | code | F6 | OPEN |
| I-18 | `smoke-p0.1.sh` expects `/` to lead to the officer portal; it is the homepage now | infra | low | code | F6 | OPEN |
| I-19 | `DEPLOY.md` has two sections 20; the boot unit names another folder than the server uses; other guide gaps of the X10.6 audit | docs, infra | low | code | F6 | OPEN |
| I-20 | `docs/RBAC.md` still names the retired role `verification_officer` | docs | low | code | F6 | OPEN |

### Needs the human

| Id | Question | Recommended | State |
| --- | --- | --- | --- |
| D-01 | The vehicle page can link a garage of another zone without moving the operating zone (Rule 9(2)) | refuse it | DECIDE |
| D-02 | The same offence filed twice for one vehicle and one incident is billed as a repeat offence | warn, and let the officer confirm | DECIDE |
| D-03 | Features and design gaps never built (list below) | defer them all | DECIDE |
| D-04 | The backend suite on one worker takes about 6 hours and blocks other test runs | run it overnight, last | DECIDE |

**D-03 covers:** zone-limited officers for licence applications; a citizen Renew screen; map pin and ward pickers; a screen for a driver change that adds a new person; the driver card QR following the current vehicle; a screen for registrations declared in another city; inspection history on profiles; garage photos and occupancy on the list; portal transfer seen by the seller; handover of a duplicate plate; retry of a rejection letter; report grouping, paging and filters; the design gaps of the City File and Path looks; e-mail and SMS for more tag alarms; plate-desk browser spec; full Bangla manuals; the demo data gaps.

### Waiting for DSCC, a provider, a server or hardware

Kept in `TODO.md` §2 and §4: geography, quotas, fees, refund policy, payment, SMS and NID providers, chips and readers, deployment, hand checks.

### Closed: checked, no longer true

| Item | Why |
| --- | --- |
| Garage capacity race | the garage row is locked before the count (`assign_garage`) |
| No mobile in the officer's applicant block for a driving application | the form's number is used |
| The counter set-password link cannot be sent again | staff can send it from the citizen's account page |
| Double cash entry at the counter without a retry key | the invoice is taken only at its exact open balance |
| Police dashboard without accidents | shown |
| `ApplicationPage` title, homepage date and helpline, city adapter switches | fixed earlier |

The low findings of older reviews that are neither above nor in D-03 are design choices or were not re-checked. They stay listed in `docs/archive/TODO-until-2026-12-24.md` and are looked at in F4 and F5.
