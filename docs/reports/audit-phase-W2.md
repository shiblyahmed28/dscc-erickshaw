# Audit of Phase W2 (Accounts & notifications) — 2026-11-26

**Result: PASS WITH DEFERRED ITEMS.** W2.1 and W2.2 were checked item by item by independent `subphase-auditor` runs against the committed code. Every build item exists and is tested; the findings were documentation drift, one hole in a guard test, and e2e coverage.

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred | Result |
| --- | --- | --- | --- | --- | --- | --- |
| W2.1 Citizen accounts ★ | 34 | 3 partial (API.md throttle figure, stale `iam_otp` row in DATABASE.md, e2e specs never run and missing the typed-`01…` sign-in, second-NID and counter-link paths) | 0 | API.md and DATABASE.md corrected | e2e specs run + the three missing paths (needs `make e2e`); automatic re-send of the counter link after exhausted retries; manual tests | PASS |
| W2.2 Notification matrix, SMS, push | 25 | 4 partial (emit-guard blind to variable codes, `fitness.refused` missing, no SMS/PUSH texts seeded, no notify reverse-migration test) | 1 real: `fitness.refused` was emitted but not in the catalogue | `fitness.refused` registered; `DYNAMIC_EMITS` guard + test; reverse-migration test for notify 0003; ADR-W-017 and SECURITY.md notes | seeded short Bangla SMS/push texts (wording with DSCC); outbox purge; manual test (`form.bought` waits for W5.2) | PASS |

## Verification
- `make ci`: green on the final tree — backend **1576 passed**, 4 skipped, coverage **94.87 %**; frontend **551 passed**; lint, migrations, build green. Before the audit: 1574 / 551. (One earlier run showed two workflow SLA tests failing because the run crossed midnight; they pass alone and in the rerun.)
- Reverse migrations: iam 0011 ↔ 0010 and notify 0003 ↔ 0002 pass (`core/tests/test_migrations_reverse.py`).
- `make e2e`: **not run** (you declined). The citizen sign-in specs written in W2.1 have never run.

## Fixed in the audit
- `fitness.refused` registered; `event_names.DYNAMIC_EMITS` lists the files that emit a code held in a variable, and `test_emits_with_a_variable_code_are_known_and_their_codes_registered` fails when a new one appears.
- `docs/API.md` (throttle 60/h) and `DATABASE.md` (`iam_otp` as built); ADR-W-017 and SECURITY.md notes (texts created on first toggle, the outbox shows codes, the matrix registers new events on first read).

## Deferred (needs you or a later sub-phase)
- Run `make e2e`; then add the three missing W2.1 e2e paths (TODO follow-ups).
- Short Bangla SMS and push texts for the existing events (wording with DSCC); purge for the dev-only outbox table; real SMS and push providers (phases I, M).
- W7.2 adds the purpose `HANDOVER` to `iam_otp`.
- Manual tests of W2.1 and W2.2.

## Remaining risks
- The counter set-password link is not re-sent automatically once the delivery task has exhausted its three retries.
- The mock SMS outbox shows one-time codes to anyone with `notification.log_view`; the mock provider must never run in production (the page answers 404 with a real provider).
- Production data may hold duplicate citizen phone numbers: check before applying `iam 0011`.
