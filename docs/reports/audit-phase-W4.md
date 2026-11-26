# Audit of Phase W4 (Manufacturers and chassis) — 2026-11-26

**Result: PASS WITH DEFERRED ITEMS.** W4.1 and W4.2 were checked item by item by independent read-only `subphase-auditor` runs. Every build item exists and is tested. The audit found one real security gap (the Form-1 pick by id skipped the approval and licence rule) and four small ones; all are fixed with tests.

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred | Result |
| --- | --- | --- | --- | --- | --- | --- |
| W4.1 Manufacturer portal | 24 | 1 partial (no manufacturer user created with the manufacturer: recorded, ADR-W-021) | 4 low: a photo file of another organisation could be attached by id; capacity and manufacturer update were two transactions; stale `Manufacturer` docstring; dead annotation in the batch view | all four | user creation with the manufacturer; image content check in the dry run; manual test; e2e | PASS WITH DEFERRED |
| W4.2 Chassis approval | 33 | 1 partial (notification tests only counted events) | 1 important: `unselectable_reason` and `reserve_chassis` checked only the stock status, so a chassis that was not approved, or whose maker's licence had expired, could be picked by posting its id; 1 low: a batch without id gave the id "None" | both; tests for recipients, double decision, the pick rule | SLA/escalation; manual test; e2e | PASS WITH DEFERRED |

## Verification
- `make ci` at the phase close (96d1e1d): backend **1668 passed**, 4 skipped, coverage **94.56 %**; frontend **572 passed**. Final run after the audit fixes: backend **1672 passed**, 4 skipped, coverage **94.62 %**; frontend **572 passed**; all gates green.
- Suites after the fixes (isolated database): fleet, workflow, notify, iam and the reverse-migration test all pass; `test_chassis.py` fixtures now give the test manufacturers a licence because the pick rule requires one.
- `make e2e`: **not run** (you declined). No e2e exists for W2.1 to W4.2.
- The auditors ran no tests (lesson from the W3 audit: two pytest sessions on one test database collide).

## Fixed in the audit
- `fleet/chassis_services.py`: `_not_pickable` (approved, and licensed maker for a new pick) is used by `unselectable_reason` and `reserve_chassis`, so the rule holds for every pick, not only the search. New reasons `CHASSIS_NOT_APPROVED`, `CHASSIS_LICENCE_INVALID` (bn + en texts in the picker).
- `fleet/submissions.set_photo`: the file must be uploaded by the same user or organisation.
- `fleet/views.py`: manufacturer PATCH changes seats and fields in one transaction.
- `review_views.batches`: a row without a batch gives `null`, not `"None"`.
- Stale `Manufacturer` docstring and an unused annotation removed.
- Tests: pick by id refused unless approved and licensed; who is told at each step and the decision text; two reviewers cannot decide the same rows twice; foreign photo refused.

## Deferred (needs you or a later sub-phase)
- A manufacturer admin user created together with the manufacturer (today the super admin adds the first user).
- Manual tests of W4.1 and W4.2; `make e2e` and the missing e2e specs.
- SLA, reminder or escalation for chassis waiting at a review step.

## Remaining risks
- A manufacturer created by the staff Excel import has no licence. Since W4.2 its available chassis cannot be found or picked until a licence is recorded on it (Settings → Manufacturers & models). Record licences before real use.
- The review queue is DSCC-wide (not zone scoped), by design; only holders of `chassis.verify` or `chassis.approve` can see it.
- Rejected (by the verifier) and Disapproved (by the CRO) are the same row state; `verified_by` and `decided_by` tell them apart.
- `ChassisBatch.status` stays SUBMITTED after review; per-row approval status is the truth.
- The import dry run checks image names and sizes, not that the bytes are a picture; a bad picture is caught when the import is applied (and rolled back).
- Approving does not re-check the licence (the pick and the search do).
