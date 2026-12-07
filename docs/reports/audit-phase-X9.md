# Audit — Phase X9 (Final check and documents)

Started 2026-12-08. Baseline: last green `make ci` at `33d8dd3` (backend 3540 passed / 4 skipped, coverage 93.57 %, frontend 831 passed, build ok); only `*.md` files changed since (reused, not a new run). Order: X9.1 → X9.3 → X9.4 → X9.2.

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred | Result |
| --- | --- | --- | --- | --- | --- | --- |
| X9.1 | 34 | 7 e2e chains (search filing, driving case by QR, registration NID limit, charging point, renewal success, sale-code carry-over, timings) | 0 product | ADR-X81 (decisions on randomised order, TOTP waits, one long spec); prod-ignores-override test | e2e gaps listed in TODO.md | PASS WITH DEFERRED ITEMS |
| X9.3 | 33 | 3 tab tests, temp-password length from realm | 0 (4 low risks) | none (low; in TODO.md) | manual tests (human) | PASS |
| X9.4 | 27 | success message, per-type walks, citizen checkout e2e, licence appointment text | 0 | none (in TODO.md) | SMS next step, manual tests | PASS |
| X9.2 | 23 | manuals 7/12 roles and English-only steps, SYSTEM_INVENTORY | 2 stale counters | STATUS 33/36 → 36/36; CHANGELOG tag note | 5 garages, empty committee (recorded) | PASS WITH DEFERRED ITEMS |

## Auditor findings so far (static, no tests run by auditors)

### X9.2 — GAPS (minor)
- SYSTEM_INVENTORY not regenerated; no mention of `seed_starter`.
- STATUS "Current phase" row still says 33/36 (stale; 36/36 elsewhere); CHANGELOG [X9.2] Gaps still says `/phase-done X9` tag not done, though tags exist.
- Manuals: 7 of 12 roles (recorded human decision); steps English-only, Bangla only as titles (not recorded).
- Seed: garages (5 licensed, recorded), committee without members (recorded); `date.today()` in `_makers`; `_cases` returns 0 silently without police division.

### X9.4 — GAPS (minor)
- No dedicated success-message evidence after a step completes (13); per-type walk-throughs thin (19); e2e uses officer mock payment (21); SMS next step deferred (15); licence VISIT/EXAM_SCHEDULED shows no date/place in `next_action` (check).

### X9.3 — GAPS (minor, all low)
- `_spend_change` runs before validation, so a refused request still spends an hourly change; the rate limit uses Django's cache (exact only on a shared cache).
- `set_temporary_password`, `send_reset_link`, `logout_all`: audit written after the Keycloak call with no compensation.
- Old-email notice goes by `send_mail`, not the notify outbox (no Message row).
- No dedicated tests for the licences/vehicles, payments and cases tabs. Temporary password length from code, not realm policy (meets ≥ 12).
- Manual tests deferred to the human.

## Close (2026-12-08)

- **Fixed:** test that production/base never read `SIGNUP_MAX_PER_IP_PER_HOUR` from the environment (`test_x91_signup_throttle.py`); ADR-X81; stale STATUS counter and CHANGELOG tag note; follow-ups in TODO.md ("New from the X9 audit").
- **No product bugs, no masking or neutral-refusal breach, no secrets found.** No permissions, settings, events or migrations changed.
- **Tests:** before (reused, `33d8dd3`) backend 3540 passed / 4 skipped, coverage 93.57 %, frontend 831 → after: backend 3541 passed / 4 skipped, coverage 93.59 %, frontend 831; build ok; `make ci` green (first run failed only because ruff-format fixed the new test file; re-run green).
- **e2e not re-run:** no browser-facing code changed in the audit; last green runs are recorded in X9.1 (68 + 68) and X9.4.
- **Remaining risks:** the e2e gaps above; manual tests of X9.1–X9.4 still pending with the human; SYSTEM_INVENTORY not regenerated.
