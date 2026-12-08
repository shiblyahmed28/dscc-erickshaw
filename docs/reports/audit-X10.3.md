# Audit X10.3 — X0.1 to X10.2

Prompt: `docs/prompts/X10.3-full-audit.md`. This file is the resume point: one block per session.

| Block | Covers | State |
| --- | --- | --- |
| A1 | X0–X2 | **done except X0 and the browser exit checks** (2026-12-08, base `f68de38`) |
| A2 | X3 | not started |
| A3 (Opus) | X4–X5 | not started |
| A4 | X6–X7 | not started |
| A5 | X8–X9, H1 | not started |
| A6 (Opus) | X10.1–X10.2, browser walk, `make ci`, `make e2e` twice | not started |

## Block A1 (X0–X2)

Method: one read-only `subphase-auditor` per sub-phase for X1.1–X2.6 (no tests); fixes made in the code with regression tests and the touched apps' tests run. **Not done:** X0 (the check was declined in the session) and the browser exit checks of X0–X2 (block A6 walks the workflows).

No high finding. Medium findings:

| # | Sub-phase | Finding | Result |
| --- | --- | --- | --- |
| 1 | X1.2 | Approval and issue ignored a suspended, cancelled or ended garage licence | fixed |
| 2 | X2.2 | Unverified account link opened a chassis by buyer NID | fixed (ADR-X95) |
| 3 | X2.6 | Hub not told when a licence ended | fixed |
| 4 | X2.6 | Driver card (also licensed garage and charging point) counted twice | fixed |
| 5 | X2.3 | Zone-scoped staff could not see or pay fees without a vehicle | fixed |
| 6 | X2.3 | Paper receipt number reusable | fixed (ADR-X96) |
| 7 | X2.3 | Money taken in the zone of the revenue page, not of the counter right | fixed |
| 8 | X2.4 | Blue Book missed new dues, reversals, refunds, overdue years | fixed |
| 9 | X2.4 | Driver or garage changed on the vehicle page not shown | fixed (ADR-X94) |
| 10 | X2.5 | SMS always started "DSCC:" | fixed |
| 11 | X2.5 | Homepage and page titles name the city | deferred to X10.8 (the human) |
| 12 | X2.1 | NID reached the address from several search boxes | fixed |

Fixes are in the commit with footer `Refs: X10.3`. Low findings: TODO.md "New from X10.3 block A1". Remaining risk: those lows; the manual tests; no browser run in this block.

Also found after the block (X8.2, medium, **fixed**): neither Compose file passed the SMS or one-time-code variables on, nor `SMS_ALLOW_MOCK` to production.
