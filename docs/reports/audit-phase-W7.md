# Audit of Phase W7 (DSCC decision and issuance) — 2026-11-28

**Result: PASS WITH DEFERRED ITEMS.** W7.1 and W7.2 were checked item by item by two independent read-only `subphase-auditor` runs (no tests run by the auditors: two pytest sessions on one test database collide). Every build item exists and is tested. The audit found 13 real defects (2 high, 7 medium, 4 low) and 8 smaller points; every real defect is fixed with a regression test.

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred | Result |
| --- | --- | --- | --- | --- | --- | --- |
| W7.1 Registration fee, verification, CRO | 25 | no Playwright spec; manual tests W7.1-1…6 pending | 8 real: (B1, high) the deadline job could cancel an invoice whose bank slip or pay order was still pending, turning the later success into an unrefundable overpayment; (B2, high) a reversed registration-fee payment left the CRO able to approve (the gate read "the newest application invoice"); (B3) the refund request on a rejection covered only the latest instalment and nothing when a partial refund existed; (B4) a garage change left a claimed task with the old zone's officer; (B5) the zone was not locked before the quota check; (B6) a failed reminder emit lost the reminder; (B7) an overturned appeal did not bring back same-numbered sibling steps; (B8) an empty "Garage" heading for an officer without the permission | all eight | the clock is not reset after a reversal or an overturned appeal (DSCC to decide); straight-through also skips verification after a return (design); a countersign can still fail on an unknown seat count (impossible today: the database allows only 2 or 4 seats); a reversed form-fee payment keeps the application number | PASS |
| W7.2 Issuance, Form-3, handover | 27 | no Playwright spec; manual tests W7.2-1…4 pending; Form-3 not compared with the Gazette | 5 real: (B1) the quota gate at the final approval checked the form's zone while issuance used the `ZONE_SOURCE` zone (approved, then `QUOTA_FULL` at issuance); (B2) handovers of one owner interfered (the newest code of the contact was checked, so one handover could burn or lock another's); (B3) no lock-out of a handover (25 guesses an hour); (B4) handover actions were scoped by the vehicles page, not by `registration.handover`; (B5) applications already on the way could still click the COLLECTION step through | all five | the owner's contact has no "verified" flag (ADR-W-032); zone letter and ward digits may come from different places (ADR-W-032); Form-3 white text relies on zone colours that keep white at 4.5:1 (ADR-016) | PASS |

## Verification
- Baseline: `make ci` at `bb540df` (the W7 close) — backend **1940 passed**, 4 skipped, coverage **94.27 %**; frontend **625**.
- Final `make ci` after the fixes: **all gates passed** — backend **1950 passed, 4 skipped**, coverage 94.28%; frontend **625 passed**.
- Tests before → after: backend 1940 → 1950, frontend 625 → 625; new file `workflow/tests/test_w7_audit.py` (10 tests), one W7.2 test moved to the handover lock rule.
- `make e2e`: **not run** (no specs exist for the W7 paths).

## Fixed in the audit
- **W7.1:** open payments protect an invoice from the job; the `FEE_PAID` gate reads the registration-fee invoice; refund request per instalment; garage change locks the zone and frees claimed tasks; appeal reopening restores same-numbered siblings; the reminder claim is given back on a failed emit; the Garage section appears only with the permission.
- **W7.2:** `workflow/zones.py` shared by the quota gate and issuance; `iam.otp.verify_id` (a handover checks its own code); five wrong tries close a handover (`HANDOVER_LOCKED`); handover scope by `registration.handover`; `seed_policies` gates the running applications' COLLECTION steps.
- Docs: ADR-W-031/032 addendum, this report, TODO follow-ups, CHANGELOG.

## Deferred (needs you, DSCC or a later sub-phase)
- DSCC: whether the 30-working-day clock restarts after a reversed payment or an overturned appeal; one appeal per application; Form-3 against Schedule III; the owner's contact for handover.
- Later: the reversed form-fee payment hook (finance, W11); Playwright specs (W12.2).
- You: manual tests W7.1-1…6 and W7.2-1…4 (TODO.md section C), `make e2e`.

## Remaining risks
- A reversed registration-fee payment re-closes the CRO gate but the application stays at its verification or CRO step with its clock running.
- A bank slip pending on the due date delays the auto-cancel until it is settled.
- The quota count of approved-but-not-issued applications still counts by the application's own zone.
