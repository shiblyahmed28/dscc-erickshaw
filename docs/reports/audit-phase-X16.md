# Audit of Phase X16 — chassis protection switches (2026-12-13)

Phase X16 has one sub-phase, X16 (committed `ef60d9e`). One `subphase-auditor` pass (read-only, 54 items), then fixes on `master`.

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred | Result |
| --- | --- | --- | --- | --- | --- | --- |
| X16 | 54 (prompt §3.1–3.8, tests, docs, done-when) | 7 | 4 | 10 | 5 | PASS WITH DEFERRED ITEMS |

## What the auditor found and what was done

| # | Finding | Action |
| --- | --- | --- |
| 1 | Inspection page still asked for every part and previewed a FAIL with the serials switch off (`serial_checks` not gated) | **Fixed**: serializer returns no parts when off; regression test `test_with_the_serials_switch_off_the_inspection_page_is_given_no_parts_to_answer` |
| 2 | Plate fitting still demanded the chassis chip tap with the chip switch off (`plates.fit`, `_run_legs`) | **Fixed**; test `test_with_the_chip_switch_off_the_fitting_needs_no_chassis_chip_tap` |
| 3 | Manufacturer entry dialog kept Save disabled without parts/plate photo when waived | **Fixed**: `components_required` boolean on `GET /fleet/portal/me/` (the only policy fact the portal reads; ADR-X118); vitest added; the existing "cannot be saved without parts" test is unchanged and still passes |
| 4 | List chip of the flag was amber, the prompt and the manual say red | **Fixed** (`FlagChips`); vitest `flagChips.test.tsx` |
| 5 | `docs/API.md` still said the policy endpoint needs `page.manufacturer` | **Fixed** |
| 6 | No test for rejecting a typed-chassis application | **Added** `test_the_approver_may_reject_an_application_with_a_typed_chassis` |
| 7 | e2e (a) does not run a whole application to approval; (b) checks the flag by API, not screen by screen | **Deferred** (the unknown path is covered end to end by e2e (b) and the backend suite) |
| 8 | Dependent settings greyed, not indented; no battery fields / maker pick-list in the typed form; report 18 has no maker-text filter; entry/inspection tested one switch at a time | **Deferred** (TODO "X16 gaps") |
| 9 | Event text carries the changed switch and the list now off, not two full lists | **Accepted** (the audit log holds every before/after) |
| 10 | A vehicle made for a typed chassis stays after reject/withdraw; no alert when the duplicate switch is off; future-dated change not announced | **Deferred**, recorded in ADR-X118 and TODO; decision for the human |

Accepted deviations (recorded in ADR-X118): permission `settings.dscc.chassis` (the prompt's `settings.chassis.edit`); ADR number X118; one setting version per switch plus a summary audit row for "Turn all protection off"; the "reject" answer is the ordinary rejection; the quota never passes the licence total (database constraint); the citizen's step is a bounded existence check when unknown chassis are allowed (throttle + audit of every typed number).

## Cross-cutting checks

Single reader (grep test widened to any literal key); never-switchable list tested with every switch off; neutral citizen refusals identical in bn and en; no NID or number in the audit rows of typed lookups; report 18 zone-scoped; new strings in bn and en; migration `fleet/0027` reversible (checked: `migrate fleet 0026` and back); no new permission needed.

## Tests

Before the audit fixes: `make ci` green (backend 4372 passed / 4 skipped, coverage 93.93 %; frontend 1016 passed; build), full `make e2e` 95 passed / 1 skipped / 1 failed (the X17 card-photo spec read a card printed before the X17 fix; fixed, passing).
After the audit fixes: backend 4374 passed / 4 skipped / 1 failed (coverage 93.94 %); the one failure, `apps/compliance/tests/test_x132_chip.py::test_a_garbled_or_foreign_key_address_is_a_retry_not_a_frozen_chassis[foreign_key]` (an X13.2 test, a random foreign key), passes alone and with the plates tests in one process (24 and 62 passed) and passed in the first full run: a flake that does not depend on X16, recorded in TODO. Frontend 1019 passed (155 files), build green. e2e after the fixes: `chassis-switches` 3/3, `fitness`, `chassis-chip`, `tag-readers` pass; `manufacturer` skips (as before, no change).

Baseline-to-after: backend 4372 → 4374 passed (+2 new regression tests, +reject test counted in the run), frontend 1016 → 1019.
