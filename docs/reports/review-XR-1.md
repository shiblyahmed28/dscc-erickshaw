# Review XR-1 — X5.5 Manufacturer reports

Reviewed 2026-12-07 (Sonnet 5.5, `subphase-auditor` + own reading of the code and tests).

| Sub-phase | Items | Done | Partial | Missing | Broken | Fixed | Deferred | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| X5.5 | 13 | 8 | 4 | 0 | 0 | 4 (tests ×3, UI columns) | 1 (fixed-list filters/export → XR-4, X8.1) | PASS WITH FIXES |

## Evidence

- Counts: `manufacturing/selectors.py` `_chassis_counts`, `model_production`; `remaining = quota_total − quota_used` from the MODEL licence (ADR-X46), not from chassis rows.
- Scoping: `reports/views.py` `manufacturing_makers`, `reports/datasets.py` `_makers_of` (organisation gate, ADR-X49). Tests: two-manufacturer isolation, Police gets no rows.
- No literal regulated value; NIDs only in response bodies (GETs without parameters, builder runs are POST); bn/en keys present.
- The four X5-audit fixes: Police NIDs, closed sale, MANUFACTURER scope, model status all have regression tests that fail without the fix. **Fix 4 (row cap) had none.**

## Findings fixed

1. Count test hard-coded values and asserted sold/registered only as 0 → `test_xr1_review.py::test_production_counts_equal_independent_database_counts` compares with independent ORM counts with sold (incl. a closed sale), registered and frozen chassis present.
2. Row cap / `truncated` of the fixed endpoints untested → `test_the_two_fixed_endpoints_cap_their_rows`.
3. No citizen test, no 403 on `chassis-registrations` → `test_a_citizen_and_a_role_without_the_permission_are_refused` (both endpoints, citizen + DSCC role without permission + anonymous).
4. UI: table lacked approved and frozen columns; model status showed the raw code → columns added, status translated (`reports.modelStatusValues`); the screen test moved to the translated label (the old assertion encoded the raw code, which was the defect).

## Deferred

- Filters and export on the two fixed lists: the prompt asks for them; since X8.1 the same data are reports 10 and 11 of the pre-built catalogue (filters, exports). Verify in XR-4.
- A Police caller gets 200 with no rows rather than 403 (ADR-X49, deliberate).
- Registration chosen when a vehicle has several live registrations is unordered (low).

## Tests

`apps/reports` 219 passed (8 warnings); `src/features/reports` vitest 20 passed; ruff, prettier and tsc clean on the touched files.
