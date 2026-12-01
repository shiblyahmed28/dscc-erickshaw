# Audit — Phase X1 (Stabilise)

Date: 2026-12-01. Baseline commit: `356574c`. **Result: PASS WITH DEFERRED ITEMS.**

`/phase-done X1` had not been run (no tags `phase-X1`, `phase-W-closed`).

Method: one read-only `subphase-auditor` per sub-phase (no tests); the main findings are checked in the code before fixing. X rules of `REVISION_X.md` §3 are checked too.

| Sub-phase | Auditor verdict | Fixed here (commit) | Deferred (TODO "New from the X1 audit" or earlier) | Result |
| --- | --- | --- | --- | --- |
| X1.1 | GAPS (low only) | duplicate new-driver NID (`be41473`) | fixed texts, typed-chassis submit, two races | pass after fixes |
| X1.2 | BUGS (3 medium, 1 partial) | future start, unapproved moves, other application's place, 500 on bad garage, rounded pin, citizen neutrality (`be41473`) | target zone scope (decision) | pass after fixes |
| X1.3 | GAPS (1 medium) | repeat fine follows, enforcement page access (`d9d65ed`), docs | fine due date hard-coded (X4.1) | pass after fixes |
| X1.4 | BUGS (2 medium) | alert wording, unused serializers, retired fee in list (`7b51453`) | letter and number retries; old REGULARISE chain | pass after fixes |
| X1.5 | BUGS (**1 high**) | **citizen self-paid fee** (`809c6f7`), API generator, stale docs (`f312599`) | **staff receipt permission (needs a decision)** | pass after fixes |

## Main finding
**A citizen could record their own request fee as paid** (transfer, or a duplicate with an active fee): the portal passed `fee_receipt_no` to the counter payment, which checked only the operator's cash day. It predates X1 (the P3.5 request path); X1.5's audit found it. Reproduced by a failing API test (invoice PAID, no money), then fixed at three layers. On a server that ran this code, check `finance_payment` for COUNTER payments whose `created_by` is a citizen account.

## Verify and exit check (playbook Part D, X1)
- S1–S3 fixed with regression tests; the per-NID allowlist is in place (X1.1 auditor, code).
- Garage G4 items closed (and the audit gaps above); fines versioned with a reversal hook.
- W8 and W11 ticked with manual-test lists; API, RBAC and DATABASE generated and checked; BUSINESS_RULES corrected.
- `make ci` and `make e2e`: see below. Tags `phase-X1` / `phase-W-closed` are `/phase-done X1`'s (not run).
- Cross-cutting: no NID in logs, URLs or cache keys (grep over the apps); public routes are the intended ones; each audit fix has a regression test.

## Baseline (reused, not re-run: AGENTS.md §10a rule 2)

Tested commit `356574c`; since then only `CONTEXT_CLAUDE.md` changed.
- `make ci`: passed in 982 s; backend 2354 passed, 4 skipped, coverage 94 %; frontend 656 passed; build green.
- `make e2e`: 44 of 44, 332 s.

## After the fixes
- `make ci` green in 972 s: backend 2373 passed / 4 skipped, coverage 94 %; frontend 657 passed (104 files); build and `check-docs` green. `make e2e` 44 of 44 in 332 s. 19 new backend tests and 1 frontend test; each fix had a failing test first where it changed behaviour. Earlier runs: one `make ci` stopped at hygiene because report files were edited while the hooks ran; one browser run failed 1 of 44 (`fleet.spec.ts` assigned a PENDING garage from the vehicle page; it now approves it first). Before the fixes (baseline): backend 2354, frontend 656, e2e 44/44.
- Remaining risks: the staff receipt question; the deferred low findings; the manual tests have not been run.
