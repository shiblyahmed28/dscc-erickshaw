# Audit of Phase X5 — Manufacturer licence and model approval

2026-12-04. Audited tree: `9b91205` (the phase-X5 close) with the tooling commits `f20437c` and `a759618` on top.

How it was run: this session ran the `/audit-phase X5` command. Every sub-phase prompt was read and checked against the code, the tests and the documents; five `subphase-auditor` subagents and three `phase-reviewer` subagents (the independent reviews of X5.1, X5.2 and X5.4 ★, ADR-X38) worked without running tests, and this session ran the suites itself. The sub-phase findings are in the row table below; the details of every fix are in the "Fixed" list.

The X5.5 report was rebuilt during the X5 build session (2026-12-03) and verified outside Docker; this audit re-ran it in Docker and found the four bugs listed below.

Baseline (reused, tree `901926b`, documents only since the tested commit): `make ci` backend 2967 passed / 4 skipped, coverage 94.14 %, frontend 760; `make e2e` 45 passed, 1 flaky.

## Summary

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred (waiting on DSCC/human) | Result |
| --- | --- | --- | --- | --- | --- | --- |
| X5.1 — Manufacturer licence application ★ | 9 | 0 | 0 | 0 | 1 (no demo speedometer seeded); manual test | PASS |
| X5.1 independent review ★ | 1 | 0 | 0 | 0 | manual test | PASS (the in-session review already fixed 5 mediums + 6 lows) |
| X5.2 — Committee, factory visit, licence, account ★ | 12 | 0 | 0 | 0 | 1 (M1, the company-e-mail refusal); manual test | PASS |
| X5.2 independent review ★ | 1 | 0 | 0 | 0 | M1 to the human | PASS (the in-session review already fixed 1 high, 5 mediums, 9 lows) |
| X5.3 — Renewal, more models, quota | 8 | 0 | 0 | 0 | manual test | PASS |
| X5.4 — Chassis protection ★ | 11 | 0 | 0 | 0 | 1 (ADR-X44 point 9, the staff chassis exemption); manual test | PASS |
| X5.4 independent review ★ | 1 | 0 | 0 | 0 | ADR-X44 point 9 to the human | PASS (the in-session review already fixed 6 mediums, 5 lows) |
| X5.5 — Manufacturer reports | 13 | 1 (the model's own status was shown to nobody) | 4 | 5 | manual test | PASS |

Totals: 54 items checked, 1 gap built, 4 bugs fixed, 8 deferred items, every sub-phase PASS.

## Fixed

Every bug below has a regression test. No test was weakened or deleted to make a run green (hard rule 14).

1. **The Police could read every manufacturer's NIDs (HIGH, ADR-X49).** `report.operations` is a generic "run fleet and zone reports" permission that the Police roles (`police_inspector`, `police_countersigner`, `case_officer`) also hold, so holding it was enough to pass the permission check, and the scope fell back to "everything" (`ALL` is the default scope of a user-role assignment). The X5.5 fixed reports answered 200 with **every manufacturer's rows**, including the owner's and the buyer's NID in full. The X5.5 prompt asks for the reports to the DSCC and the manufacturers only. Fixed: the audience is now the organisation (`manufacturing_makers` in `reports/views.py`, `_makers_of` in `reports/datasets.py`) — a caller outside the DSCC and the MANUFACTURER organisations gets no row at all. The `MODEL_LICENCES` dataset follows the same rule, and the `CHASSIS` dataset's NID columns are empty for everyone else while its four earlier columns stay readable. *Test:* `apps/reports/tests/test_x55_audit_regressions.py`.
2. **A closed sale was still a sale (MEDIUM, ADR-X49 point 3).** `manufacturing.selectors._current_sales` kept a closed sale (`is_current = False`) as a fallback, while `reports.datasets._chassis_extra` took only the current one. Clearing the sale code closes the sale without a successor, so the chassis ↔ registration list showed a sale date and a buyer NID for a chassis the `CHASSIS` dataset showed as unsold. Fixed: both take the current sale. *Test:* `test_a_closed_sale_is_not_a_sale`, `test_the_list_and_the_dataset_agree_about_a_closed_sale`.
3. **A MANUFACTURER scope filtered the wrong column (MEDIUM, ADR-X49).** The scope validator in `iam/apps.py` checks a MANUFACTURER scope's ids against `Organisation`, so the scope holds **organisation** ids — but the reports filtered `Manufacturer.pk__in` and `ChassisMaster.manufacturer_id__in`. A DSCC officer with a MANUFACTURER scope therefore saw nothing at all. Fixed: `manufacturer="organisation_id"` and `manufacturer="manufacturer__organisation_id"`. *Test:* `test_a_manufacturer_scope_reaches_its_manufacturer`, `test_a_manufacturer_scope_reaches_the_chassis_dataset`.
4. **The two X5.5 endpoints were unbounded (MEDIUM).** `manufacturing_makers` and `chassis_registrations` returned every row with no cap, unlike the builder's run (`RUN_MAX_ROWS = 1000`). Fixed: both cap at `datasets.RUN_MAX_ROWS` and report `truncated`; the totals still count every row. The dead `limit` parameter of `chassis_registrations` was removed.
5. **The model's own status was shown to nobody (gap, ADR-X50).** `manufacturing.selectors.model_production` emitted `model_status`, but it reached nobody: the `MODEL_LICENCES` dataset did not copy it, the fixed report's table had no column for it, and no filter reached it. A withdrawn model was indistinguishable from an approved one in every production view. Fixed: `model_status` is a column of the dataset and of the fixed report's table, shown beside the licence's status (the two answer different questions: a model may be withdrawn while its licence is still active), and each has its own filter. *Test:* `test_the_production_row_carries_the_model_status`, `test_the_model_status_is_a_column_of_the_model_licences_dataset`, `test_the_model_status_filter_narrows_the_rows`, `test_the_model_status_filter_is_accepted_only_where_it_applies`.

Two smaller defects found in the same pass and fixed with them:

- **Four `mypy` errors in the X5.5 code** (the dict-comprehension value type in `manufacturing/selectors.py`, two `int | str` assignments of the ward number, and a `UUID | None` lookup in a test). The X5.5 code shipped with them and the lint gate had not run on it. Fixed; `mypy apps config` is now clean over 768 files.
- **Two stale docstrings in `fleet/services.py`** that described a pending model state the X5.2 committee no longer has, and an `APPROVED`-only check that is really about a withdrawn or rejected model. Fixed.

## The X5.5 findings that were checked and are not defects

The auditor's list also held three points that turned out to be correct as they stand. They are recorded here so that the next session does not re-open them.

- **A chassis frozen while reserved stays stuck (X5.4 "B1").** Checked with the real fixtures of `apps/fleet/tests/test_x54_chassis.py`: reserve → freeze → `release_for_application` → unfreeze → reserve again all work. No defect.
- **The four `manufacturer.*` events do not declare PUSH (X5.2).** The notification completeness test asks that every *declared* channel has a template; no rule asks that every event declares every channel. PUSH is used by many other events. A style observation, not a defect.
- **The `999`-prefix NIDs in the frontend test fixtures (X5.5).** AGENTS.md rule 20 says "NIDs of 10, 13 or 17 digits (no 999 prefix **required**)" — the prefix is permitted, not forbidden, and it is the established convention across the whole test suite. The X5.5 fixture is consistent with it. Left as it is.

## Deferred

Nothing was invented for any of these; each one waits for the DSCC or for the human.

1. **M1 of X5.2** — the company-e-mail refusal tells a paying applicant which addresses already have an account (ADR-X42).
2. **ADR-X44 point 9** — a staff chassis record skips the quota and the part numbers; the builder's judgement, for the human to confirm.
3. **ADR-X46's two judgement calls** — the production rows are grouped by the approved model, and the quota comes from the licence while the chassis counts come from the chassis rows.
4. **ADR-X50's two judgement calls** (this audit) — the model's status is shown beside the licence's, and each has its own filter.
5. **The manual tests of every sub-phase** — X5.5 (both reports as the DSCC and as the manufacturer, an export of the `MODEL_LICENCES` dataset), X5.4 (the sale code as a citizen, the freeze by wrong codes, the DSCC alert), X5.3, X5.2, X5.1.
6. **No demo speedometer is seeded** (X5.1) — the BUET speedometer master has no seeded example.
7. **No browser spec for the X5.5 officer page** — backend and screen tests only.
8. **`e2e/manufacturer.spec.ts:128-131` skips itself while a committee is active** — the browser suite cannot exercise the committee round unattended.

## Phase-level checks

- **The X5 exit check** (`docs/prompts/X_PLAYBOOK.md` Part D, X5): "A manufacturer goes from application to portal login; models and quota; chassis sale codes; freeze and alert; reports." Every clause is covered by a test: X5.1 (application), X5.2 (portal login), X5.3 (models and quota), X5.4 (sale codes, freeze and alert), X5.5 (reports). The runs of this session: `apps/reports` + `apps/manufacturing` 203 passed; the migration reversibility 20 passed; the frontend 121 files / 766 tests passed; `ruff check`, `ruff format --check` and `mypy apps config` clean.
- **Regression:** the X5.5 and X5.3 migrations now run backwards and forwards again (`apps/core/tests/test_migrations_reverse.py` gained the four X5 cases: `fleet/0021`, `fleet/0022`, `fleet/0023` and `iam/0020`). All 20 cases pass.
- **Cross-cutting rules over the phase's code:** the permission map on every endpoint (no new permission; the count stays 149), the zone scoping of the reports (fixed by the ADR-X49 organisation gate), audit on writes (unchanged), no secret in a log or a response, no NID in a URL, a query string or a cache key (the NIDs of the two reports are in the body only, never masked), the neutral refusals to citizens (X5.2's refusal is the M1 above), no regulated value in the code (the quota comes from the licence, the counts from the database), Bangla and English strings complete (the new model-status labels in both locales), and reversible migrations (now tested for X5).
- **Docs match reality:** `docs/API.md` (the two fixed endpoints, the dataset list, the two statuses of a production row), `docs/BUSINESS_RULES.md` §6d-5 (who sees what, which sale, the two statuses), `docs/UI_GUIDE.md` (the production table and the builder's two status filters), `docs/DECISIONS.md` (ADR-X46 amended, ADR-X49 and ADR-X50 added).

## Test counts

| | Before | After |
| --- | --- | --- |
| Backend, the X5.5 apps (`apps/reports`, `apps/manufacturing`) | 187 | 203 (+16 audit regressions in `test_x55_audit_regressions.py`) |
| Backend, the migration reversibility (`apps/core/tests/test_migrations_reverse.py`) | 16 | 20 (+4 X5 cases) |
| Frontend | 765 | 766 (+1 for the model-status column) |
| `mypy apps config` | 4 errors | 0 |

The whole backend suite and `make e2e` are the human's gate; the last full Docker run was at `901926b` (2967 passed / 4 skipped, coverage 94.14 %, e2e 45 passed, 1 flaky).
