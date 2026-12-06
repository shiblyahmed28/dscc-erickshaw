# Review XR-0 — test-suite leaks #2 and #3 (X9.1 part 1)

Reviewed 2026-12-07 (Sonnet 5.5). Source: `docs/prompts/X9.1-PLAN.md` §2 and §9.

| Sub-phase | Items | Done | Partial | Missing | Broken | Fixed | Deferred | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| X9.1 part 1 (leaks #1–#3) | 5 | 5 | 0 | 0 | 0 | 0 (already fixed in `4fd2ea5` and the X8.2 test file) | 0 | PASS |

## Evidence (checked in the code, not taken from the plan)

| Item | Where | Status |
| --- | --- | --- |
| Leak #2: the test DB is flushed once at session start (`--reuse-db` kept rows between runs) | `backend/conftest.py` `_a_clean_database_at_the_start` (session, autouse); commit `4fd2ea5` is an ancestor of `master` | Done |
| Guard for leak #2 | `backend/apps/core/tests/test_x91_leak_guards.py` (passes) | Done |
| Leak #1/#3: `requests.post` removed from the shared module | `apps/notify/tests/test_x82_sms_log.py` uses `monkeypatch`; `pytest_runtest_teardown` hook in `backend/conftest.py` fails any test that leaves `requests.post` changed | Done |
| Probe plugin and container probe files removed | `backend/conftest_leak_probe.py` absent | Done |
| No `beforeEach`-style wipe that would mask the leak | the flush runs once per session, not per test | Done |

## Tests run (one pytest session, parallel, `-n logical --dist worksteal`)

`apps/core/tests/test_x91_leak_guards.py apps/iam apps/notify apps/person apps/reports` → **831 passed, 0 failed, 8 warnings** (3 min 10 s).
This includes `apps/reports`, which the 2026-12-06 suite could not judge (edited while it ran), and the three clusters that failed before (`person`, `iam/test_keycloak_admin.py`).

Not re-run here: `apps/workflow` (about 25 min; the plan records 718 passed after the fix) and the full suite (the plan records 3375 passed, 4 skipped, 0 failed, without `test_migrations_reverse.py`). The full gate is XR-6.

## Gaps / bugs / manual tests

- Gaps: the order-independence proof (`-n 0` on the whole suite, every file alone) is not repeated here; XR-6 runs the full `make ci`.
- Bugs: none open.
- Manual tests: none.
