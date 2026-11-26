# Audit of Phase W3 (Money: payees, channels, refunds, reconciliation) — 2026-11-26

**Result: PASS WITH DEFERRED ITEMS.** W3.1 and W3.2 were checked item by item by independent `subphase-auditor` runs against the committed code. Every build item exists and is tested; no functional bug was found. The findings were documentation drift and one lock-ordering weakness.

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred | Result |
| --- | --- | --- | --- | --- | --- | --- |
| W3.1 Payees and channels ★ | 22 | 2 partial (FINE fee not seeded, stale planning rows in DATABASE.md) | 0 | DATABASE.md planning rows now point to the built tables | FINE → treasury (W10.1); real channel adapters, logos, treasury BIN (DSCC/phase I); manual test; e2e not run | PASS WITH DEFERRED |
| W3.2 Refunds, reconciliation, day-close ★ | 28 | 2 partial (DATABASE.md `organisation` column, RBAC.md W3.2 text) | 1 low: `close_day` locked only if the day row already existed, so two simultaneous closes could both pass | `close_day` creates then locks the row; DATABASE.md and RBAC.md completed | real statement formats (phase I); manual test; e2e not written | PASS WITH DEFERRED |

## Verification
- `make ci` at the W4.1 content (before the audit): backend **1660 passed**, 4 skipped, coverage **94.57 %**; frontend **569 passed**; lint, migrations, build green.
- `apps/finance` on an isolated database: **228 passed**, 4 skipped (after the audit changes).
- Reverse migrations finance 0013 ↔ 0012 and 0012 ↔ 0011 are covered by `core/tests/test_migrations_reverse.py`.
- `make e2e`: **not run** (you declined). `channels.spec.ts` (W3.1) has never run; none was written for W3.2.
- Note: two pytest sessions on one test database collide (duplicate key errors). The auditors' first runs failed for that reason only.

## Fixed in the audit
- `counter_day.close_day`: the row is created, then locked, then checked, so a double close is refused cleanly.
- `DATABASE.md`: W3.1 and W3.2 planning rows replaced by what was built, and `finance_recon_batch.organisation` added.
- `docs/RBAC.md`: who asks, decides and pays out a refund; who imports statements and verifies a counter day.

## Deferred (needs you or a later sub-phase)
- Treasury BIN and address, channel logos (DSCC); real channel adapters and statement formats (phase I).
- FINE fee code → treasury (W10.1).
- Run `make e2e`; add W3.2 e2e. Manual tests of W3.1 and W3.2.

## Remaining risks
- Reversing migration `finance 0012` fails once the treasury and DSCC hold the same Mushak serial in one year.
- `GET /finance/counter-days/?scope=mine` creates the day row and refreshes its totals without an audit record (low).
- The same statement can be imported twice; a second open refund request for one payment is allowed (the cap still holds).
- The dashboard activity feed is not payee-scoped for the Police organisation.
- `submit_bank_deposit` relies on the view for the payee check (the system's counter submission bypasses it on purpose).
