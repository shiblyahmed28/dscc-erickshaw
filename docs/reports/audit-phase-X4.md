# Audit of Phase X4 — Traffic enforcement

2026-12-03. Audited tree: `cbfd37e` (code of `2c4ecaa`). **Result: PASS WITH DEFERRED ITEMS.**

How it was run: this session built X4.1 and X4.2 and was not cleared; the two `subphase-auditor` agents and the `phase-reviewer` (the independent review of X4.1 ★, ADR-X38) started fresh and ran no tests. Every high and medium finding was checked in the code before it was fixed.

## Summary

| Sub-phase | Items checked | Gaps | Bugs (high / medium / low) | Fixed | Deferred (lows, to TODO) | Result |
| --- | --- | --- | --- | --- | --- | --- |
| X4.1 audit | 46 | stale docs (API, UI guide, security, inventory) | 0 / 1 / 3 | docs and the medium (same as the review's high) | no-payer vehicle; no vehicle number when unregistered | pass |
| X4.1 independent review ★ | — | — | 1 / 2 / 8 | high, both mediums, 5 lows | second filing as repeat; time before a transfer; reminder catch-up | PASS WITH FIXES |
| X4.2 audit | 32 | tests (zone scope, photos), docs, CHANGELOG "Removed" | 0 / 4 / 8 | all mediums, 3 lows, the test and doc gaps | see TODO "New from the X4 audit" | pass |

No scope item or done-when item of either prompt was missing.

## Verify (both prompts ask for the same commands)

`make ci` and `make e2e`, run once after all fixes (AGENTS.md §10a), cover `make migrate`, the backend and frontend tests and lint:

- `make ci`: all gates passed — backend **2857 passed / 4 skipped**, coverage **94.10 %**, frontend **736**, build green.
- `make e2e`: **45 of 45**.
- Baseline before the fixes (reused, tree `2c4ecaa`): 2843 / 4 skipped, 94.07 %, frontend 734, e2e 45/45. No test failed before or after.

## Fixed

High
1. An unpaid fine, even a previous owner's or a driver's, blocked plate and card printing whatever `ENF_UNPAID_FINE_BLOCKS_SERVICES` said (fine invoices carry the registration).

Medium
2. Filing could deadlock with a service request, transfer or renewal (it held the vehicle while its registration key waited for commit). Now it holds the registration only; a two-thread test fails with "deadlock detected" on the old code.
3. With "the identified driver pays" on, a driver was charged the repeat amount for another driver's offence. **The human decided (2026-12-03): the paying driver's history counts** (ADR-X40).
4. An accident description typed in one language did not show in the other.
5. A driver found by number could not be named as a vehicle's driver, so was not told; only today's drivers were offered.
6. The accidents list showed the first 25 only.
7. A person's "unpaid fines" included fines somebody else pays.

Low
8. Notices stated the fine without VAT or the part already paid. 9. A reminder skipped for a pending payment used up its day. 10. A transfer moved the old owner's violation count to the new owner. 11. A zone officer could name any driver in the preview and open any driving licence. 12. A named owner could override the register's. 13. The accident audit row lacked place, station, time and phones. 14. The accident report left out a vehicle without a plate. 15. X4.1 had reformatted four committed migrations (restored byte for byte).

## Deferred

Nothing waits on DSCC data. Left open as follow-ups (`TODO.md`, "New from the X4 audit"): the lows listed in the table, and no browser spec for the enforcement screens.

## Remaining risks

- None of the X4 screens has been checked by hand in a browser.
- The block setting covers new requests, renewals and printing, not annual renewal payments or requests already under way (ADR-X37).
- X6 brings driving licences into real use: the licence block and the fresh-licence application should be looked at again then.

## Commits

`style(enforcement)` restore of the migrations, `fix(enforcement)` audit fixes (also `Refs: X4.1 review`), and this report.
