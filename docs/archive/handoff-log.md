# Older handoff entries (moved unchanged from CONTEXT_CLAUDE.md)

### 2026-12-04 14:30 — account unknown (env unset) — X6.3 built: the driving licence and the retirement of the old card
- State: **X6.3 built and committed** — the DSCC e-rickshaw **driving licence** itself: the `DL_LIC` fee and the issuing officer's decision after the exam, the licence with its photo, QR and note, the learner permit's closing, the renewal, the suspend/reinstate/cancel, the assignment rule — and the retirement of the legacy W9.2 driver card. `Revision X: 29/36`; the next sub-phase is **X7.1**. X6.1 is a ★ sub-phase: an **independent review is still owed** (ADR-X38).
- Last commit: see `git log -1` on `puku` (the X6.3 commit, `Refs: X6.3`), pushed to `origin/puku`.
- Changed: `backend/apps/driving/issue.py` (the driving issuer — idempotent, the `DL_LIC` fee must stand, the learner permit closed); the driving chain's tail in `seed_policies.py` (the fee, the `dl_issuing_officer`'s decision, the second issue) and `deactivate_retired_policies` (the retired types' policies are **closed, not deleted**); `workflow/required_documents.py` (`documents_of(app)` — the papers now follow the licence **kind**, so a driving renewal needs the medical certificate); `workflow/licence_apps.py` (`DRIVER_CARD` retired); `person/licences.py` (`apply_driver_licence` refused); `fleet/services.py` (`assign_driver` and the assignment rule); `fleet/profiles.py` and `profile_serializers.py` (`driving_licence` on the driver summary); `licensing/checklists.py` (**the L4 fix**); `workflow/engine.py` (**the chain-validator fix**); the two new settings; the event `driving.licence_issued`; the frontend (the driving licence section on the driver's profile page, the `DRIVER_CARD` type removed from the type pickers).
- Verified: `apps/driving` **113 passed** (27 new for X6.3) with `apps/person`, `apps/licensing` and `apps/workflow` — **450 passed** together; the **whole backend suite** **3078 passed, 4 skipped, 1 failed** — the failure is `test_migrations_reverse.py` (`iam`), the **pre-existing parallel collision** between two xdist workers reversing the `iam` migrations on the same `--reuse-db` database (the file passes alone and the collision reproduces on the pre-X6.3 baseline); `ruff`, `ruff format` and `mypy` clean over 814 files; `makemigrations --check` clean (**no new migration**); the frontend **123 files / 775 tests passed** with typecheck, lint and `format:check` clean; `make check-docs` green. The human's `make ci` is still the gate.
- Next: `/clear`, `/catchup`, then `/subphase X7.1` (the garage and charging point licence: the application and the verification).
- Open questions: the ADR-X54 judgement calls (the permit closes; a disapproval rejects the application and the permit stays valid); the issuing officer has no screen of their own (the shared review page); the citizen has no page of their own for the licence or the renewal.
- Traps: `licensing.services.close()` is the **public** way to close a licence (the permit's closing) — do not reach for `_locked` or `_event` from another module. The retired types live in `workflow.enums.RETIRED_TYPES` — one list, imported where it is needed, not redefined. The driving chain has **two** issuing steps, so `engine._check_licence_chain` must work from the **first** issue — before, only a chain with exactly one issuing step was accepted and the driving policy was refused (`POLICY_INVALID`). `application_issue.issue_for_application` finds the licence by `source_application`; with two licences on one application that lookup is ambiguous, so the driving issuer filters by **kind**. `licensing.services.renew()` extends `valid_until` **in place** and leaves `valid_from` as the issue day (the X3.2 semantics) — a test that expects a shifted start is wrong. The retirement is enforced in **three** places (`workflow.licence_apps.create`, `person.licences.apply_driver_licence`, the policy seed); the frontend type pickers no longer offer `DRIVER_CARD` but the notify label stays so old messages still render. `apps/person/licences.py` is the **legacy W9.2 driver card** — it is retired for new work; do not build on it. `except BusinessRuleError, ConflictError:` in `driving/exam.py` is **valid Python 3.14** (PEP 758) — do not "fix" it. **Only one pytest process at a time** — check `ps aux | grep "[p]ytest"` before a run. The remote is **`origin`**, not `puku` — `git push origin puku`.

### 2026-12-04 10:40 — account unknown (env unset) — X6.2 built: the driving exam
- State: **X6.2 built, committed and pushed** — the driving exam, which comes **after** the learner permit (ADR-X53). Nothing half built. `Revision X: 28/36`; the next sub-phase is X6.3. X6.1 is a ★ sub-phase: an **independent review is still owed** (ADR-X38).
- Last commit: `e0e76a8` feat(driving): the driving exam — X6.2 (before it `023e43e` chore(handoff): X6.1 committed and pushed), pushed to `origin/puku`.
- Changed: the new `backend/apps/driving/exam.py` (the attempt and the rules that read it), `models.py` (`DrivingExamAttempt`), `exam_views.py`, `exam_serializers.py`, `gates.py` and the migration `driving/0001`; the chain gains the EXAM stage (`SUBMIT → LEARNER_FEE → VERIFICATION → ISSUE → EXAM`); `workflow/transitions.py` gains `can_move_for` (the driving chain alone may leave `ISSUED`) and `engine._check_licence_chain` became type-aware; `licensing/enums.py` gains `is_open_for_work` (the score sheet and the appointment may be opened while the permit is held); three settings (`DL_RETAKE_WAIT_DAYS` 7, `DL_MAX_ATTEMPTS` 3, `DL_MISSED_COUNTS_AS_ATTEMPT` on); the event `driving.exam_result`; the frontend (the examiner's screen `driving/DrivingExamPage`, the API layer, the `driving/exam` route and the `nav:item.drivingExam` menu entry, the `exam` i18n section in both languages).
- Verified: `apps/driving` **60 passed** (25 new for the exam); the whole frontend suite **123 files / 775 tests passed**, typecheck and lint clean; `ruff` and `mypy` clean over 776 files; the OpenAPI schema regenerated (the six driving exam paths) and in sync; the generated doc sections (RBAC, API, DATABASE) up to date. The whole backend suite ran twice: **3061 passed, 4 skipped, 2 failed** and then **3062 passed, 4 skipped, 1 failed** — the failures are always `test_migrations_reverse.py` (`iam`), a **parallel collision** between two workers reversing the `iam` migrations on the same database while the other worker queries `licensing_licence` (the same file passes 20/20 when run alone and on the pre-change tree); which of the two `iam` cases trips varies with the worker scheduling, so it is a race and not a deterministic failure. The human's `make ci` is still the gate.
- Next: `/clear`, `/catchup`, then `/subphase X6.3` (the driving licence issue and its lifecycle; retire the legacy driver card).
- Open questions: the ADR-X53 judgement calls (the exam after the permit; the rejection that keeps the permit); the citizen's own page for the exam is X6.3's; the score sheet is the shared checklist screen.
- Traps: `ISSUED` is terminal for **every** licence chain, so the driving chain needed a type-aware transition and a type-aware policy validator — do not relax the rule for the others. The EXAM step must have **no** entry state: the application stays `ISSUED` until a slot is booked, or the state would claim "scheduled" before any time was given. `checklists._open_application` and `appointments._open_application` use `licensing.enums.is_open_for_work`, which admits the driving chain in `ISSUED`. The pass mark that decides a result is the one the **signed** sheet carries, not the live setting. `purge_demo_data` must list every transactional model, or the truncate fails on a foreign key. **Only one pytest process at a time** — a regression run launched while the full suite was running (both on the same `--reuse-db` database) produced 6 phantom failures (all `purge_demo_data` and policy-seed tests, which truncate shared tables); re-run alone, all 6 pass. Check `ps aux | grep "[p]ytest"` before every run. `Model.refresh_from_db()` returns **`None`** (it mutates in place) — a test that asserts on its result gets a `TypeError`. A threaded DB test needs `django_db(transaction=True)`, or the other connection cannot see the uncommitted rows. `manage.py gen_docs <section>` reads the document from **stdin** and writes to **stdout** — passing a file path gives the confusing "expected exactly one BEGIN GENERATED" error; use `make docs-gen` (and `make check-docs`), which also note that the container's `/app` is the **backend** directory only, so the repo root's `docs/` is not mounted in the container. Docker needs `sg docker -c '…'` in a session started before the group change. The remote is **`origin`**, not `puku` — `git push origin puku`.

### 2026-12-04 06:50 — account unknown (env unset) — X6.1 committed and pushed (★ review due)
- State: **X6.1 built, committed and pushed** — the DSCC e-rickshaw **learner permit**, online and at the counter. Nothing half built; the tree is clean. `Revision X: 27/36`; the next sub-phase is X6.2. X6.1 is a ★ sub-phase: an **independent review is still owed** (ADR-X38) — the human's `make ci` and the two manual tests (apply online → verify → permit; apply at the counter as `data_entry_operator` → take the payment → permit) are the outstanding gates.
- Last commit: `9e43c8d` feat(driving): the learner permit — X6.1 (before it `24c5476` chore(handoff): Phase X5 audited)
- Changed: the X6.1 commit itself — the new `backend/apps/driving` app, the chain `SUBMIT → LEARNER_FEE (DL_LEARNER) → VERIFICATION → ISSUE`, the settings group `settings.dscc.driving` (`DL_MIN_AGE`, `DL_REQUIRE_EDUCATION`, `DL_REQUIRE_TRAINING`), the permission `application.create_counter` for the counter, the three notifications, the frontend (the citizen's driving form, the officer's NID-check and permit panels, the counter page, the `driving` menu group and route, the `driving` i18n namespace), and the docs (API, RBAC, business rules, UI guide, security, inventory, decisions ADR-X51/X52, changelog, status, TODO).
- Verified: `apps/driving` 35 passed; a regression over workflow/licensing/notify/iam/core/manufacturing/person/finance/driving — **2153 passed, 4 skipped**; `ruff`, `ruff format` and `mypy` clean over 782 files; the frontend 122 files / 771 tests passed, typecheck and lint clean; the OpenAPI schema in sync; the generated doc sections (RBAC, API, DATABASE) up to date. **The whole backend suite and `make e2e` were not run to the end** — the human's `make ci` is still the gate.
- Next: `/clear`, `/catchup`, then the **independent X6.1 review** (the ★ gate), then `/subphase X6.2` (the driving exam; note the follow-up L4 in TODO.md — the exam pass rule must live in the template per section, not only in `DL_EXAM_PASS_PERCENT`).
- Open questions: the ADR-X51 and ADR-X52 judgement calls (the fee timing, the permit note's exact words); the counter page does not take the payment (the X2.3 panel does); the staff menu group holds only the counter entry (the verification is the shared review page).
- Traps: `counter_operator` does not exist — the counter role is `data_entry_operator` (ADR-X21 item 4). The DOB is `Person.date_of_birth`, never derived from the NID digits. The minimum-age rule code is `MIN_AGE`, not `OWNER_MIN_AGE`. `apps/person/licences.py` (`apply_driver_licence`, the `DRIVER_CARD` type) is the **legacy W9.2 driver card**, a parallel system X6.3 retires — do not reuse it. `Flag.AGE_CHECK` must be raised at the **save**, not the submit: the submit's refusal rolls back its own writes. The citizen cannot read the staff options endpoint (it needs `page.applications`) — there is a citizen endpoint of its own. Docker needs `sg docker -c '…'` in a session started before the group change; `make test-be` fails without it. Two orphaned pytest runs from an earlier session deadlocked the shared `--reuse-db` test database — check `ps aux | grep "[p]ytest"` before a run. The remote is **`origin`**, not `puku` — `git push origin puku`.

### 2026-12-04 05:20 — account unknown (env unset) — X6.1 done (★ review due)
- State: **X6.1 built and committed** — the DSCC e-rickshaw **learner permit**, online and at the counter. `DRIVING_LICENCE` is re-purposed from X3.2's fee-first DRIVING licence to the learner permit (ADR-X51). The exam (X6.2) and the DRIVING licence (X6.3) are out of scope. `Revision X: 27/36`; the next sub-phase is X6.2.
- Last commit: see `git log -1` on `puku` (the X6.1 commit, `Refs: X6.1`).
- Changed: a new backend app `backend/apps/driving` (the form sections, the age check, the counter entry — the first `channel=COUNTER` caller — the verification screen, the permit); the chain `SUBMIT → LEARNER_FEE (DL_LEARNER) → VERIFICATION → ISSUE` (the fee comes **after** the submit — the one exception to fee-first); `LICENCE_KIND[DRIVING_LICENCE] = LEARNER`; the settings group `settings.dscc.driving` (`DL_MIN_AGE` 18, `DL_REQUIRE_EDUCATION`, `DL_REQUIRE_TRAINING`) and the permission `settings.dscc.driving`; three notifications (`driving.fee_due`, `driving.returned`, `driving.approved`); the frontend (the citizen's driving form, the officer's NID-check and permit panels, the counter page, the `driving` menu group and route, the `driving` i18n namespace).
- Verified: `apps/driving` 35 passed; a regression over workflow/licensing/notify/iam/core/manufacturing/person/finance/driving — **2153 passed, 4 skipped** (the X3.1 licence note assertion and the notify `DYNAMIC_EMITS` list were fixed first); `ruff`, `ruff format` and `mypy` clean over 782 files; the frontend 122 files / 771 tests passed, typecheck and lint clean; the OpenAPI schema in sync; the generated doc sections (RBAC, API, DATABASE) up to date.
- Next: `/clear`, `/catchup`, then `/subphase X6.2` (the driving exam; note the follow-up L4 in TODO.md — the exam pass rule must live in the template per section, not only in `DL_EXAM_PASS_PERCENT`).
- Open questions: the ADR-X51 and ADR-X52 judgement calls (the fee timing, the permit note's exact words); the counter page does not take the payment (the X2.3 panel does); the staff menu group holds only the counter entry (the verification is the shared review page).
- Traps: `counter_operator` does not exist — the counter role is `data_entry_operator` (ADR-X21 item 4). The DOB is `Person.date_of_birth`, never derived from the NID digits. The minimum-age rule code is `MIN_AGE`, not `OWNER_MIN_AGE`. `apps/person/licences.py` (`apply_driver_licence`, the `DRIVER_CARD` type) is the **legacy W9.2 driver card**, a parallel system X6.3 retires — do not reuse it. `Flag.AGE_CHECK` must be raised at the **save**, not the submit: the submit's refusal rolls back its own writes. The citizen cannot read the staff options endpoint (it needs `page.applications`) — there is a citizen endpoint of its own. Docker needs `sg docker -c '…'` in a session started before the group change; `make test-be` fails without it. Two orphaned pytest runs from an earlier session deadlocked the shared `--reuse-db` test database — check `ps aux | grep "[p]ytest"` before a run.

### 2026-12-04 02:44 — account unknown (env unset) — Phase X5 audited
- State: **Phase X5 closed, audited and tagged `phase-X5-audited`** (pushed). Every sub-phase is PASS; the audit report is `docs/reports/audit-phase-X5.md`. 54 items checked, 1 gap built, 4 bugs fixed; 8 deferred items (all listed in the report). Nothing half built; `Revision X: 26/36`.
- Last commit: `473167d` docs: Phase X5 audit report (before it `c548a4b` fix(reports): audit Phase X5 — X5.5 gaps and bugs)
- Changed: the X5.5 reports are the DSCC's and the manufacturers' only — the Police roles hold `report.operations`, so holding it was enough and the scope fell back to "everything": they read every manufacturer's owner and buyer NIDs (ADR-X49). A closed sale is no longer a sale; a MANUFACTURER scope filters the organisation id, not the manufacturer id; the two endpoints cap at 1000 rows; the approved model's own status is now a column and a filter of the production row (ADR-X50). Four `mypy` errors in the X5.5 code are fixed. The X5 migrations (`fleet/0021`–`0023`, `iam/0020`) now run backwards and forwards again.
- Verified: `apps/reports` + `apps/manufacturing` 203 passed, `test_migrations_reverse.py` 20 passed, the frontend 121 files / 766 tests passed, `ruff check` + `ruff format --check` + `mypy apps config` clean, `makemigrations --check` clean. **The whole backend suite and `make e2e` were not run** — the human's `make ci` is still the gate for the phase.
- Next: `/clear`, `/catchup`, then `/subphase X6.1` (★, plan first: `docs/prompts/X6.1-driving-application-learner.md`, Opus).
- Open questions: the ADR-X46 and ADR-X50 judgement calls; ADR-X44 point 9 (staff chassis records skip the quota and the part numbers); M1 of X5.2 (the company-e-mail refusal).
- Traps: the X5.5 audience is an **organisation**, not a permission — `manufacturing_makers` in `reports/views.py` and `_makers_of` in `reports/datasets.py` both gate on the organisation kind, and a Police caller gets 200 with no rows (not 403). A MANUFACTURER scope holds **organisation** ids (`iam/apps.py` validates them against `Organisation`), so the filter is `manufacturer__organisation_id`. A run with an unsupported filter answers **422 `REPORT_FILTER_UNSUPPORTED`**, not 400 (400 is the save-time validation). Docker needs `sg docker -c '…'` in a session started before the group change; `make test-be` fails without it.

### 2026-12-04 00:05 — account unknown (env unset) — Phase X5 closed
- State: **Phase X5 closed and tagged `phase-X5`** (pushed). All five sub-phases are built and committed; nothing half built; `Revision X: 26/36`. The phase's gaps, bugs and manual tests are in the CHANGELOG phase entry and mirrored in TODO.md under "New from the close of Phase X5".
- Last commit: `d2fb814` chore: close phase X5
- Changed: X5.5 (production against quota, chassis ↔ registration, the `MODEL_LICENCES` dataset, the officer page; ADR-X46) and the phase close. X5.5 was verified **without Docker**: `apps/reports` 113 passed, the X5.5 file 16 passed, the frontend 765 passed, lint and build green, the migration applies → reverses → applies, the three generated doc sections up to date. The failures that remain need the `minio` or the `db` host and fail the same way on `8333a0b` — no regression. **The whole backend suite was not run to the end** (it is slow without Docker), so the human's `make ci` is still the gate for the phase.
- Next: `/clear`, `/catchup`, then in a fresh session `/audit-phase X5` (with the independent reviews of X5.1, X5.2 and X5.4, ADR-X38); then `/subphase X6.1` (★, plan first).
- Open questions: the ADR-X46 judgement calls (grouping by `approved_model`; the quota from the licence, not from the chassis count); ADR-X44 point 9 (a chassis DSCC staff create takes no quota and no part numbers); M1 of X5.2 (the company-e-mail refusal).
- Traps: the permission map of the two new views is a **tuple** (`report.operations` **or** `page.manufacturer`) — a manufacturer holds no operations permission. `can_access_dataset` must not lean on `chassis.view` (nearly every staff role holds it). `GDAL_LIBRARY_PATH` is a **Django setting**, not an env var, so a local settings module is needed outside Docker. `gen_docs` reads the document on **stdin**: `gen_docs api --check < docs/API.md`, never without the pipe. Two pytest runs sharing one `--reuse-db` test database corrupt each other — run them one at a time. The full backend suite takes well over an hour without Docker.

### 2026-12-03 18:07 — account unknown (env unset) — X5.4 done
- State: X5.4 built, committed and pushed; nothing half built; `Revision X: 25/36`. `make ci` 2967 / 760, coverage 94.14 %. e2e 45 passed, 1 flaky (`approvals.spec.ts`, then 2/2 without retries). In-session `phase-reviewer`: 0 high, 6 medium, 10 low; mediums fixed except the staff exemption (the human decides).
- Last commit: `901926b` feat(fleet): chassis quota, part numbers, sale code and freeze protection
- Changed: model-licence quota per manufacturer chassis, required part numbers and plate photo, sale with one-time code or buyer NID, freeze and unfreeze, parts match at inspection (ADR-X44); permissions `manufacturer.sales`, `chassis.unfreeze`; built on Sonnet.
- Next: `/clear`, `/catchup`, then `/subphase X5.5` (Sonnet); then `/phase-done X5`; then in a fresh session `/audit-phase X5` with the reviews of X5.1, X5.2 and X5.4 (ADR-X38).
- Open questions: ADR-X44 point 9 (staff chassis records skip quota and part numbers) and the other ADR-X44 choices; M1 from X5.2.
- Traps: restart `worker` and `beat` on the dev stack (not done: the new alerts are not delivered until then); a chassis added by a manufacturer in a test needs a model licence and the part numbers (`fleet/tests/chassis_helpers.py`); passing an application's inspection needs `serial_matches` (`all_parts_match`); notification subscribers are off in tests (call `notify.services.handle_event`).

### 2026-12-03 15:49 — account unknown (env unset) — X5.3 done
- State: X5.3 built, committed and pushed; nothing half built; `Revision X: 24/36`. `make ci` 2922 / 752, coverage 94.13 %. e2e: 40 passed, 6 failed on a bug then fixed (`iam/0021`); those five spec files rerun 7/7. Self-review only.
- Last commit: `a2c8a89` feat(manufacturing): company renewal, more models and larger quota
- Changed: company applications in the manufacturer portal (renewal, new model, larger quota), model chain with one committee round, `manufacturer.apply`, interim model review and `model.review` retired (ADR-X43); built on Sonnet.
- Next: `/clear`, `/catchup`, then `/model opus`, `/subphase X5.4` (★, plan first). X5's reviews and audit come after the phase (ADR-X38).
- Open questions: the ADR-X43 choices (builder's judgement) and M1 from X5.2. X5.4 must consume the model licence quota and decide about approved models without a model licence.
- Traps: a retired permission needs a migration that removes its role grants (`seed_roles` never does; otherwise DSCC admins cannot give the role); restart `worker` and `beat` on the dev stack; the X5.3 manual test needs an active committee with purpose "Model approvals".

### 2026-12-03 13:40 — account unknown (env unset) — X5.2 done
- State: X5.2 built, committed and pushed; nothing half built; `Revision X: 23/36`. `make ci` 2902 / 749, coverage 94.13 %; e2e 46/46. In-session `phase-reviewer`: 1 high, 5 medium, 9 low; high, four mediums and three lows fixed. Independent review comes with the X5 audit (ADR-X38).
- Last commit: `f6f58ae` feat(manufacturing): manufacturer committee, factory visit, licence and account
- Changed: post-visit committee round with gates and quota, `manufacturing/issue.py`, `licensing/gates.py`, company login on the company e-mail (ADR-X42, the human's choice), spec `e2e/manufacturer.spec.ts`; built on Sonnet, not Opus.
- Next: `/clear`, `/catchup`, then `/subphase X5.3` (Sonnet).
- Open questions: M1 (TODO "New from X5.2"): the company-e-mail refusal lets a paying applicant learn which addresses have an account; keep it or check only at issue.
- Traps: restart `worker` and `beat` on the dev stack (not done in this session); wrap long targeted pytest runs in `infra/scripts/full-speed.sh` (six apps, 1,703 tests, took 20 minutes without it); `e2e/manufacturer.spec.ts` skips itself while a manufacturer committee is active on the dev database (for example one made for the manual test); the X5.2 manual test is pending.

### 2026-12-03 12:00 — account unknown (env unset) — X5.1 done
- State: X5.1 built, committed and pushed; nothing half built; `Revision X: 22/36`. `make ci` 2875 / 743, coverage 94.12 %; e2e 45/45. In-session `phase-reviewer`: 0 high, 5 medium and 6 lows fixed. Independent review comes with the X5 audit (ADR-X38).
- Last commit: `caf0190` feat(manufacturing): manufacturer licence application
- Changed: new app `manufacturing` (speedometer master, application form), committee stage in the manufacturer chain, resubmission checks inside `approvals.resubmit` (ADR-X41); built on Sonnet, not Opus.
- Next: `/clear`, `/catchup`, then `/model opus`, `/subphase X5.2` (★, plan first).
- Open questions: the ADR-X41 choices for the human. X5.2 must register the issue provider and resume applications already in `AWAITING_ISSUE`.
- Traps: no browser check or spec for the new screens; the X5.1 manual test is pending.

### 2026-12-03 10:45 — account unknown (env unset) — phase X4 audited
- State: audit done (pass with deferred items), tag `phase-X4-audited`; nothing half built or uncommitted; `Revision X: 21/36`. `make ci` 2857 / 736, coverage 94.10 %; e2e 45/45. Session not cleared; the two auditors and the X4.1 reviewer started fresh.
- Last commit: `80e0aa3` docs: Phase X4 audit report
- Changed: ADR-X40 (repeat fine follows the paying driver, the human's choice; fines stop printing only with the block on; narrower zone rights); filing locks the registration, not the vehicle; fixes listed in `docs/reports/audit-phase-X4.md`.
- Next: `/clear`, `/catchup`, then `/model opus`, `/subphase X5.1` (★, plan first). X5's reviews and audit come after the phase (ADR-X38).
- Open questions: ADR-X37 and ADR-X39 choices; lows in TODO "New from the X4 audit". All X4 manual tests pending.
- Traps: do not run `ruff format` on a migrations folder by path (it reformats committed migrations although the config excludes them).

### 2026-12-03 09:40 — account unknown (env unset) — phase X4 closed
- State: phase X4 closed and tagged `phase-X4`; nothing half built or uncommitted; `Revision X: 21/36`. Run now: 266 enforcement, report and record tests, `check-migrations`, `check-docs`, `hygiene`. Reused from `2c4ecaa`: `make ci` 2843 / 734, coverage 94.07 %; e2e 45/45.
- Last commit: `9defe1b` chore: close phase X4
- Changed: phase records only (CHANGELOG `[Phase X4]`, STATUS, TODO).
- Next: `/clear`, `/catchup`, then `/audit-phase X4` **and** the independent review of X4.1 (`phase-reviewer`, `Refs: X4.1`, commit `f812d79`; ADR-X38); then `/model opus`, `/subphase X5.1` (★, plan first).
- Open questions: the ADR-X37 and ADR-X39 choices for the human.
- Traps: all X4 manual tests are pending; no browser spec for the enforcement screens.

### 2026-12-03 09:25 — account unknown (env unset) — X4.2 done (phase X4 all built)
- State: X4.2 built, committed and pushed; nothing half built; `Revision X: 21/36`; phase X4 2/2 built, **not closed**. Self-review. `make ci` 2843 / 734, coverage 94.07 %; e2e 45/45.
- Last commit: `2c4ecaa` feat(enforcement): accidents and enforcement records on profiles and reports
- Changed: accident vehicles/people/photos rows (`enforcement/0008`–`0010`), `accident.manage`, `history.py` + four profile panels, inspector panel, police dashboard, datasets, ADR-X39; upload "Remove" no longer submits a form. Dev database migrated and seeded; `worker` and `beat` restarted.
- Next: `/clear`, `/catchup`, `/phase-done X4`; then in a fresh session `/audit-phase X4` plus the independent review of X4.1 (`Refs: X4.1`, ADR-X38); then `/subphase X5.1` (★, Opus).
- Open questions: ADR-X37 and ADR-X39 choices for the human.
- Traps: not checked by hand in a browser; no browser spec for the enforcement screens. Test paths given to pytest must exist, or it collects nothing (exit 5).

### 2026-12-03 — account unknown (env unset) — reviews move to the end of each phase (ADR-X38)
- State: documents only; nothing half built.
- Last commit: `d94816b` chore(handoff): X4.1 done, independent review due
- Changed: the human decided that ★ independent reviews happen at the end of their phase, with the phase audit (ADR-X38; `AGENTS.md` §10; `TODO.md` "Reviews due at the end of the current phase").
- Next: `/clear`, `/catchup`, `/subphase X4.2` (Sonnet); then `/phase-done X4`; then fresh session: `/audit-phase X4` plus the independent review of X4.1; then X5.1. Do not ask for the X4.1 review before X4.2, although `/catchup` and `/subphase` text still mentions it.
- Open questions: the ADR-X37 choices for the human.
- Traps: as in the X4.1 entry below.

### 2026-12-03 04:55 — account unknown (env unset) — X4.1 done (★ review due)
- State: X4.1 built, committed and pushed; nothing half built; `Revision X: 20/36`. `make ci` 2829 / 729, coverage 94.01 %; e2e 45/45. In-session `phase-reviewer`: 2 high, 3 medium, 7 low, all fixed.
- Last commit: `f812d79` feat(enforcement): file traffic cases, payer rules and the citizen's cases page
- Changed: `/enforcement/new`, `/citizen/cases`, `payers.py`, `filing.py`, `blocks.py` (+ `workflow/blocks.py`), fine reminder job, 5 Police settings, ADR-X37. Dev database migrated and seeded; `worker` and `beat` restarted.
- Next: `/clear`, `/catchup`, then the independent review of X4.1 (X_PLAYBOOK Part B: `phase-reviewer` on `Refs: X4.1`); then `/subphase X4.2` (Sonnet).
- Open questions: the ADR-X37 choices for the human (one case per offence; the block leaves annual renewal payments alone; refunded fines not re-billed). X4.1 was built on Sonnet, not Opus.
- Traps: not checked by hand in a browser, and no browser spec for filing or the citizen page. No dev user has the `case_officer` role: use `police.admin` or `inspector` (zone Z3).

### 2026-12-03 01:42 — account unknown (env unset) — phase X3 audited
- State: audit done (pass with deferred items), tag `phase-X3-audited`; nothing half built or uncommitted; `Revision X: 19/36`. `make ci` 2795 / 724, coverage 94.00 %; e2e 45/45 (tested `442f44c`). The audit ran in the session that closed the phase; the five auditors started fresh.
- Last commit: `df10a0f` docs: Phase X3 audit report
- Changed: ADR-X36 (licence signatory setting, withdraw while the licence fee is unpaid, auditor's read-only settings hub, select-all skips settings rights); per-NID limit on lapsed renewals and appeals; committee rights no longer pass the permission ceiling; fixes listed in `docs/reports/audit-phase-X3.md`.
- Next: `/clear`, `/catchup`, then `/model opus`, `/subphase X4.1` (★, plan first). X4.1 also takes the police side of the licence QR (they can scan it but not open the licence).
- Open questions: online appeal for licence applications and the settings tab placement (TODO, "New from the X3 audit"); DSCC: fresh licence after a suspended one expired? Manual tests pending.
- Traps: `make ci > log; …` reports the last command's status: capture `make ci`'s own exit code. `seed_roles --add-missing` updates every default role although its message names two.

### 2026-12-03 00:14 — account unknown (env unset) — phase X3 closed
- State: phase X3 closed and tagged `phase-X3`; nothing half built or uncommitted; `Revision X: 19/36`. Run now: 269 licensing and module tests, `check-docs`, `check-migrations`, `hygiene`. Reused from `a828683`: `make ci` 2769 / 723, coverage 93.99 %; e2e 45/45.
- Last commit: `19cdfa4` chore: close phase X3
- Changed: phase records only (CHANGELOG `[Phase X3]`, STATUS, TODO).
- Next: `/clear`, `/catchup`, then `/audit-phase X3`; then `/model opus`, `/subphase X4.1` (★, plan first).
- Open questions: none for the next steps. All manual tests of X3 (and earlier) are pending.
- Traps: the X3 parts are proven by separate tests; no one application goes through all of them, and no seeded chain has a committee stage (X5.2).

### 2026-12-03 00:08 — account unknown (env unset) — retired committees end their seats
- State: nothing half built or uncommitted; phase X3 5/5 built, **not closed**; `Revision X: 19/36`. `make ci` 2769 / 723, coverage 93.99 %; e2e 45/45.
- Last commit: `a828683` fix(licensing): retiring a committee ends its seats
- Changed: retiring a committee ends all its seats (screen asks first). The human decided: licence and checklist PDF openers may keep the download right (no change); zone/ward officers should handle licence applications (**build later**, TODO "Decided by the human").
- Next: `/clear`, `/catchup`, then `/phase-done X3`, `/audit-phase X3`; then `/model opus`, `/subphase X4.1` (★, plan first).
- Open questions: none for the next steps. Manual tests pending (X3.4 committee flow, retiring a committee, X3.5 menu and module pages, and earlier).
- Traps: committee minutes stay ownerless on purpose (unlike licence and checklist PDFs). Do not edit files while `make ci` runs its first step.

### 2026-12-02 23:18 — account unknown (env unset) — X3.5 done (phase X3 all built)
- State: X3.5 built, checked and committed; nothing half built. Phase X3 5/5 built but **not closed**, `Revision X: 19/36`. Self-review (not ★). `make ci` 2768 / 722, coverage 93.99 %; e2e 45/45.
- Last commit: `e3484ce` feat(ui): menu, settings and roles organised by module
- Changed: `core/modules.py` (module on permissions, settings groups, menu items); module menu (collapsible) and `/modules/<module>` landing pages (`reports/modules.py`); settings tabs by module, hub for those who may change a setting; five licensing roles (25). No migration; dev DB seeded (`seed_permissions`, `seed_roles --add-missing`).
- Next: `/clear`, `/catchup`, then `/phase-done X3`, `/audit-phase X3`; then `/model opus`, `/subphase X4.1` (★, plan first).
- Decided after the handoff (builder's judgement, at the human's request): the Licensing group stays; the auditor keeps read access to the single settings pages; retiring a committee ends its seats (**to build**: TODO.md "Small fixes", with the licence and checklist PDF ownership). Do those before `/phase-done X3`.
- Open questions: zone-less licence applications (X3.2 M1). Manual tests pending (X3.5 and earlier).
- Traps: no button label may contain "লুকান" (the no-masking e2e check). Editing any file while `make ci` runs its first step fails pre-commit ("files were modified by this hook"). Several full e2e runs today (last 22:49): mind the 60-an-hour sign-up limit.

### 2026-12-02 21:58 — account unknown (env unset) — X3.4 independent review done
- State: independent ★ review of X3.4 (both commits; fresh `phase-reviewer`, session **not** cleared): PASS WITH FIXES (0 high, 3 medium, 10 low); all mediums and four lows fixed, committed. Nothing half built. Phase X3 4/5, `Revision X: 18/36`. `make ci` 2760 / 713, coverage 93.98 %; e2e 45/45.
- Last commit: `64596e1` fix(licensing): X3.4 review
- Changed: DSCC admin reaches a Committee account's profile, signature and logins; committee roles handled only by the super admin and DSCC admins; licence policies must have the engine's shape (`POLICY_LICENCE_*`); minutes owned by nobody; committee list needs all-city scope; actor on cancelled rounds; create-user form preselects DSCC. No migration.
- Next: `/clear`, `/catchup`, then `/subphase X3.5` (Sonnet); after it `/phase-done X3`.
- Open questions: should retiring a committee end its seats (today members keep reading past rounds and NIDs)? Zone-less licence applications (X3.2 M1). Manual tests pending (X3.4 and earlier; committee screens not looked at in a browser).
- Traps: the licence PDF (X3.1) and checklist PDF (X3.3) made on first open are owned by the opener, who keeps the right to download (TODO X3.4 follow-ups). Several full e2e runs today (last about 21:51): mind the 60-an-hour sign-up limit.

### 2026-12-02 21:10 — account unknown (env unset) — X3.4 decisions built (★ review still due)
- State: X3.4 complete and pushed, nothing half built. Phase X3 4/5, `Revision X: 18/36`. The human answered the two open questions: the DSCC admin creates Committee accounts and grants committee roles as the super admin does (built), and officers seeing votes before the decision is intended. `make ci` 2746 / 712, coverage 93.97 %; e2e 45/45.
- Last commit: `2fe7d4c` feat(iam): DSCC administrators manage Committee accounts and grant committee roles
- Changed: `iam.selectors.shared_organisation_ids` and `listed_role_kinds`; DSCC admins see Committee users, that organisation and the committee roles; the role editor is read only for a role of another organisation kind. No migration, no new permission.
- Next: `/clear`, `/model opus`, `/catchup`, then run `phase-reviewer` on **both** commits with `Refs: X3.4` (`a06d7e8`, `2fe7d4c`; tell it not to run tests); commit with footer `Refs: X3.4 review`; then `/subphase X3.5` (Sonnet).
- Open questions: zone-less licence applications (X3.2 M1). Manual tests pending (X3.4 and earlier; the committee screens were not looked at in a browser).
- Traps: a DSCC admin can reset a Committee member's password (intended, ADR-X34): the review should weigh it. A committee role gives permissions without scope: do not "fix" it. Two full e2e runs this evening (about 20:18 and 21:00): mind the 60-an-hour sign-up limit.

### 2026-12-02 20:27 — account unknown (env unset) — X3.4 done (★ review due)
- State: X3.4 built, checked and committed; nothing half built. Phase X3 4/5, `Revision X: 18/36`. In-session `phase-reviewer`: PASS WITH FIXES (1 high, 5 medium, 11 low), high and mediums fixed before the commit. **The independent ★ review in a fresh session is still due** before X3.5. `make ci` 2742 / 711, coverage 93.97 %; e2e 45/45. Built on Sonnet (the playbook suggests Opus).
- Last commit: `a06d7e8` feat(licensing): licence committees with votes, chair decision and minutes
- Changed: committees in `licensing` (ADR-X34), stage kind `COMMITTEE`, organisation and role kind `COMMITTEE`, roles `committee_member`/`committee_chair`, 5 permissions (145), setting `COMMITTEE_QUORUM_PERCENT`, events `committee.*`, screens `/committee`, `/committee/rounds/:id`, `/admin/committees`; approvals reject/return shared with the chair; licence policies can be saved through the API again. Migrations `core/0015`, `iam/0017`–`0019`, `workflow/0019`, `licensing/0004` (dev DB migrated and seeded).
- Next: `/clear`, `/model opus`, `/catchup`, then run `phase-reviewer` on the commit `Refs: X3.4` (tell it not to run tests); then `/subphase X3.5`.
- Open questions: should the DSCC admin also create Committee accounts and grant committee roles (today: super admin only)? Is it intended that officers with `page.applications` see votes before the decision? Zone-less licence applications (X3.2 M1). Manual tests pending (X3.4 and earlier; X3.4 was not looked at in a browser).
- Traps: a committee role gives permissions without scope (`iam/selectors._compute`): do not "fix" it. `register_access_rule` keeps one rule per purpose (X3.4 holds `APPLICATION_DOC`, `PERSON_DOC`, `COMMITTEE_FILE`). The full related-app test set takes over 10 minutes: run it in the background. The e2e sign-up limit: one full run at about 20:18.

### 2026-12-02 19:01 — account unknown (env unset) — X3.3 independent review done
- State: independent ★ review of X3.3 in a fresh session: PASS WITH FIXES (0 high, 4 medium, 11 low); all mediums and five lows fixed, checked and committed. Nothing half built; Phase X3 3/5, `Revision X: 17/36`. `make ci` 2706 / 703, coverage 94.01 %; e2e 45/45.
- Last commit: `17ebbfe` fix(licensing): X3.3 review
- Changed: `appointment-slots/{id}/reopen/` (a time cannot be published twice); the move form drops officers who cannot be assigned; the answer to an appointment write is read unscoped (`selectors.appointment_rows`); places screen edits, with ward and English address; typed checklist numbers are rounded to 2 places before checks (settings are not); an application's end writes a reason code (`APPLICATION_*`).
- Next: `/clear`, `/model opus`, `/catchup`, then `/subphase X3.4` (committees ★, plan first).
- Open questions: zone-less licence applications (X3.2 M1). Lows in TODO under X3.3: L4 matters for X6.2 (the exam pass rule lives only in the template). X3.4 keeps the lock order application → appointment → slot (ADR-X33) and reads the decision-step fallback follow-up (X3.2). Manual tests pending (X3.3 and earlier).
- Traps: `make ci` stops at lint before any test: run `make lint-be` after writing tests (mypy checks them). The e2e sign-up limit: one full run in this session.

### 2026-12-02 — account unknown (env unset) — X3.3 done (★ review due)
- State: X3.3 built, checked and committed; nothing half built. In-session `phase-reviewer`: PASS WITH FIXES (0 high, 8 medium fixed, several lows fixed; rest in TODO). **The independent ★ review in a fresh session is still due** before X3.4.
- Last commit: `968a834` chore(handoff): X3.2 reviewed, X3.3 next (the X3.3 commit follows it)
- Changed: appointments and scored checklists in `licensing` (ADR-X33): places, slots, appointments, versioned templates, runs, PDF; `transitions.register_end_hook`; settings `DL_EXAM_PASS_PERCENT`, `SPEEDOMETER_TOLERANCE_PERCENT`; 6 permissions (140); notify `appointment.*` and audience `ASSIGNED_OFFICERS`; `seed_checklist_templates`; screens `/appointments`, `/appointment-places`, `/checklists`, `/checklist-templates`, panels on the licence review page. Migrations `licensing/0003`, `core/0014`. `make ci` 2696 / 700, coverage 93.97 %; e2e 45/45.
- Next: `/clear`, `/model opus`, `/catchup`, then run `phase-reviewer` on the commit `Refs: X3.3` (tell it not to run tests); then `/subphase X3.4`.
- Open questions: zone-less licence applications (X3.2 M1) still open. Manual tests pending (X3.3 and earlier).
- Traps: Celery's "inside a task" flag is process-wide and not thread-safe: `backend/conftest.py` resets it per test (a threaded test leaked it and broke `test_celery`). X3.4 adds the Committee organisation: `licensing.selectors.STAFF_SIDE_KINDS` limits who can be assigned and reach applications. The e2e sign-up limit: one full run in this session.

### 2026-12-02 14:54 — account unknown (env unset) — handoff after X3.2 (X3.3 next)
- State: X3.1 and X3.2 built, reviewed and pushed; Phase X3 2/5, `Revision X: 16/36`. Nothing half built, no uncommitted work, no test run in progress. Both independent ★ reviews ran with fresh `phase-reviewer` agents in the building session (not cleared), as recorded in STATUS.
- Last commit: `6a60091` fix(licensing): X3.2 review
- Changed this session: ADR-X30 commit pushed after e2e; X3.1 licence core (ADR-X31) and X3.2 licence applications (ADR-X32), each with its review fixes. Details in the entries below and CHANGELOG `[X3.1]`, `[X3.2]`.
- Next: `/clear`, `/model opus`, `/catchup`, then `/subphase X3.3` (appointments and scored checklists ★, plan first).
- Open questions: licence applications have no operating zone, so only all-zones officers handle them (decide whether zone-scoped officers should, and how; TODO X3.2 follow-ups M1). Before X3.3/X3.4 add tasks after DECISION, read the follow-up on the decision-step fallback (the decision is the last non-citizen task of a licence chain). Manual tests pending: X3.1, X3.2 and earlier.
- Traps: `make api-types` can fail just after a backend change while the dev server reloads: retry, then run the frontend `typecheck` (a stale or narrowed type only shows there, and `make ci` stops at lint before the tests). Another database needs `make migrate`, then `seed_permissions`, `seed_roles --add-missing`, `seed_settings`, `seed_templates`, `seed_fees`, `seed_policies` (done on this laptop's dev DB). Five full e2e runs today: mind the 60-an-hour sign-up limit.

### 2026-12-02 — account unknown (env unset) — X3.2 independent review done
- State: independent ★ review of X3.2 (fresh `phase-reviewer`, session not cleared, no tests run by the reviewer): PASS WITH FIXES, 0 high; M2, M3 and lows 7, 8, 9, 12 fixed; M1 (licence applications have no operating zone: only all-zones officers handle them) documented in ADR-X32, BUSINESS_RULES §6d and TODO. Nothing half built.
- Last commit: `e607fb5` chore(handoff): X3.2 done, independent review due
- Changed: renewal-once test; citizen licence-fee pay button and return reasons; a rejected document must be replaced; docs (`ABOUT.md`, `SYSTEM_INVENTORY.md`). `make ci` 2607 / 689, coverage 93.91 %; e2e 45/45.
- Next: `/clear`, `/model opus`, `/catchup`, then `/subphase X3.3` (plan first).
- Open questions: should a zone- or ward-scoped officer handle licence applications (X7 can set the zone from the garage's ward; driving and manufacturer licences have no ward)? Manual tests pending.
- Traps: five full e2e runs today (the last at the end of this session): wait an hour before the next.

### 2026-12-02 — account unknown (env unset) — X3.2 done (★ review due)
- State: X3.2 built, checked and committed; nothing half built. In-session `phase-reviewer`: PASS WITH FIXES (0 high, 5 medium fixed, 3 of 9 low fixed; the rest in TODO). **The independent ★ review in a fresh session is still due** before X3.3.
- Last commit: `5b1806e` feat(workflow): licence applications on the workflow engine
- Changed: licence application types and 13 neutral states (ADR-X32); `workflow/licence_apps.py` (fee first, paid hook, form, documents, submit, withdraw, retry); licence chains in `seed_policies`; `licensing/application_issue.py` (`ISSUE_LICENCE`, providers, `ready_for`) and `services.renew`; 12 fee codes; `LICENCE_DOCS_<TYPE>` settings; `nid_limits.register_part`; API `/citizen/licence-applications/…`, `/workflow/licence-applications/{id}/`; screens: citizen chooser (`/apply`; registration at `/apply/erickshaw`), licence-application page, 5 tabs; officer review page. Migrations `finance/0019`, `workflow/0018`. `make ci` 2605 / 689, coverage 93.91 %; e2e 45/45.
- Next: `/clear`, `/model opus`, `/catchup`, then run `phase-reviewer` on the commit `Refs: X3.2` (tell it not to run tests); then `/subphase X3.3`.
- Open questions: none new. Manual tests pending (X3.2 chooser and fee screen, X3.1, earlier).
- Traps: the citizen manufacturer licence stays closed until X5 registers its provider (`application_issue.register_provider`); per-NID counts now include open licence applications and licence records, so five kinds go to the hub. The e2e citizen-apply spec clicks the chooser card first. Four full e2e runs today: mind the sign-up limit.

### 2026-12-02 — account unknown (env unset) — X3.1 independent review done
- State: independent ★ review of X3.1 (fresh `phase-reviewer`, session not cleared, no tests run by the reviewer): PASS WITH FIXES, 0 high, 2 medium and lows L1, L2, L3, L6 fixed; L4, L5 in TODO. Nothing half built.
- Last commit: `c2739ec` feat(licensing): one licence record for every module (licence core)
- Changed: `licensing/services.py` (`_held_back`: an expired suspension is not lifted by a new number; an old number refused up front; quota use locks the parent first and remakes the PDF), `jobs.py` (expiry remakes the PDF; reminders look back one day), notify labels for the retired manufacturer events. `make ci` 2562 / 685, coverage 93.90 %; e2e 45/45.
- Next: `/clear`, `/model opus`, `/catchup`, then `/subphase X3.2` (plan first).
- Open questions: none new. Manual tests pending (X3.1 and earlier).
- Traps: three full e2e runs today (the last at the end of this session): wait an hour before the next full run (sign-up limit 60 an hour).

### 2026-12-02 — account unknown (env unset) — X3.1 done (★ review due)
- State: X3.1 built, checked and committed; nothing half built. In-session `phase-reviewer`: PASS WITH FIXES (1 high, 3 medium fixed; lows 5 and 6 fixed, 7–9 in TODO). **The independent ★ review in a fresh session is still due** before X3.2.
- Last commit: `bb0dcd3` feat(fleet): staff vehicle create takes a picked approved chassis (ADR-X30) (the X3.1 commit follows it)
- Changed: new app `licensing` (Licence, LicenceEvent; ADR-X31); 12 settings in group `licence` (number patterns, validity, reminder days); `core.numbering.pattern_number`; services issue/suspend/reinstate/cancel/use_quota/sync_manufacturer_licence; nightly `licensing.daily` (01:15); notify `licence.expiring`/`licence.expired`; QR target `LICENCE`; `templates/pdf/licence.html`; permissions page.licences, licence.suspend/reinstate/cancel (134); officer `/licences` list + profile, citizen tab "আমার লাইসেন্স" (six tabs); manufacturer licence moved onto the record (data migration `licensing/0002`, mirror synced by fleet create/update, seed and purge). `make ci` 2558 / 685, coverage 93.90 %, e2e 45/45.
- Next: `/clear`, `/model opus`, `/catchup`, then run `phase-reviewer` on the commit `Refs: X3.1` (tell it not to run tests); then `/subphase X3.2`.
- Open questions: none new. Manual tests pending (X3.1 list/PDF/QR, and earlier).
- Traps: `fleet.manufacturers.licence_valid` needs both the maker row and the MANUFACTURER licence record: a test that makes a licensed maker straight through the ORM gets an invalid one (use `fleet.services.create_manufacturer`). The test `World` backdates its maker's licence 90 days for clock tests. The licence QR token makes `QrToken.objects.count()` include LICENCE rows. A full e2e run was done twice today (start and end of this session): mind the 60-an-hour sign-up limit.

### 2026-12-02 — account unknown (env unset) — audit Phase X2
- State: audit of X2.1–X2.6 done (PASS WITH DEFERRED ITEMS); nothing half built; tests green.
- Last commit: the `fix: audit Phase X2` commit (see `git log`); tag `phase-X2-audited`.
- Changed: Blue Book refresh on forwarded/withdrawn cases and per-book isolation; `check_logo` needs purpose OTHER; hub system checks person.E003/E004/W001; chassis create + sale code atomic; staff vehicle-create takes a picked chassis for NEW, typed numbers only for MIGRATION (ADR-X30, option a chosen by the human); invoice list filter 400 on a bad id; API.md chassis rows. Report `docs/reports/audit-phase-X2.md`; follow-ups in TODO "New from the X2 audit".
- Next: `/clear`, `/model opus`, `/catchup`, then `/subphase X3.1` (plan first).
- Open questions: part payment at the counter; manual tests X2.1–X2.6 pending.
- Traps: the e2e sign-up limit (60 an hour): the audit used one full run, so wait an hour before another.

### 2026-12-02 05:20 — account unknown (env unset) — phase X2 closed
- State: phase X2 closed (exit check met; tests reused from `c81e777`; check-docs, check-migrations and hygiene run now); tag `phase-X2`. Nothing half built.
- Last commit: `c81e777` fix(person): X2.6 review — seller reported, scan safe when the hub is down, neutral citizen view
- Changed: trackers only (CHANGELOG `[Phase X2]`, STATUS, TODO).
- Next: `/clear`, `/catchup`, then `/audit-phase X2`, then `/subphase X3.1` (Opus).
- Open questions: part payment at the counter (X2.3); manual tests X2.1–X2.6 pending.
- Traps: the e2e sign-up limit was nearly used today (two full runs and one single spec): an audit that runs e2e should wait an hour.

### 2026-12-02 05:00 — account unknown (env unset) — X2.6 independent review done
- State: independent ★ review of X2.6 done (fresh `phase-reviewer`, session not cleared, no tests run by the reviewer): PASS WITH FIXES, 0 high, 3 medium fixed, 4 of 8 low fixed, rest in TODO Follow-ups "New from X2.6". Nothing half built.
- Last commit: `8e9faf6` chore(handoff): X2.6 done, independent review due
- Changed: seller reported after a transfer; nightly scan skips owners while the hub is down (`skipped`), `HUB_DOWN_SECONDS`; citizen view turns officer limit errors neutral; automatic NID check warns on hub down; system check `person.E001/E002`. `make ci` (2492 / 677) and e2e 45/45 green.
- Next: `/clear`, `/catchup`, then `/phase-done X2`, then `/audit-phase X2`, then `/subphase X3.1` (Opus).
- Open questions: none new; manual tests pending (X2.3–X2.6 and earlier).
- Traps: two full e2e runs and one single-spec run today: the 60-an-hour sign-up limit is close if another full run follows within the hour.

### 2026-12-02 03:47 — account unknown (env unset) — X2.6 done (★ review due)
- State: X2.6 built, checked and committed; nothing half built. In-session `phase-reviewer`: PASS WITH FIXES (0 high, 5 medium fixed, 10 low: 5 fixed, rest in TODO Follow-ups "New from X2.6"). **The independent ★ review in a fresh session is still due** before `/phase-done X2`.
- Last commit: `6de7d5f` feat(person): per-NID limits for every kind, a mock national hub and the new NID portal
- Changed: `person/nid_limits.py` (`NidLimitService.check/reserve`, 5 kinds, counters registered per app, ADR-X29); settings group `nid_limits` (8 settings, `settings.dscc.nid_limits`, 130 permissions); `integrations/intercc` HTTP adapter + mock; `NATIONAL_NID_PEPPER`, `HUB_*` env (dev on, prod off); Celery `person.report_nid_counts` after every application/registration status change; `hub_sync`; flag `HUB_UNAVAILABLE`; citizens see one neutral `NEEDS_REVIEW` line; nidmock `hub` app (+ `hub/0001`), portal at `/nidmock/` (admin moved to `/nidmock/admin/`, login `/nidmock/login/`), 300 records. Fixed the citizen wizard losing uploads (the X2.3 e2e flake).
- Next: `/clear`, `/model opus`, `/catchup`, then run `phase-reviewer` on the commit `Refs: X2.6` (tell it not to run tests); then `/phase-done X2` and `/audit-phase X2`; then `/subphase X3.1`.
- Open questions: none new. Manual tests pending (X2.3–X2.6 and earlier); the portal and hub admin were never looked at in a browser.
- Traps: `make nidmock-test` is not in `make ci`: run it after any `nidmock/` change. The nidmock container runs `seed_hub` at start (Compose `command`); after a nidmock code change `make nidmock-up`. In dev every NID check may call the hub (HTTP, 3 s timeout, 30 s cache): if nidmock is down, applications get `HUB_UNAVAILABLE`. A full e2e run was done once today plus two single-spec runs: mind the 60-an-hour sign-up limit.

### 2026-12-02 02:30 — account unknown (env unset) — X2.5 done
- State: X2.5 built, checked (`make ci` 2438 / 675, coverage 93.84 %, e2e 45/45, lint clean) and committed; nothing half built. Not ★ (self-review). Phase X2 is 5/6; X2.6 is the last and a ★ sub-phase.
- Last commit: `78767a1` feat(core): the city identity is a setting (name, code, logo, plate prefix, map centre)
- Changed: settings group `city` (13 settings, permission `settings.dscc.city`, 129 permissions); `core/city.py` is the one reader (ADR-X28); `{city}` token in `core/numbering.py`; every PDF gets `city` from `core/pdf.render_bytes`; e-mail, SMS/OTP, `core/messages.py` (`{city_*}` tokens), status wording (`city.fill`), notification defaults (`{{ city_name }}`, `{{ city_short }}`), Mushak, signatory, SMS sender read it; public `GET /api/v1/core/city/` and `/core/city/logo/`; frontend `useCity()`, `{{cityName}}`/`{{cityShort}}`/`{{cityCode}}` in 26 locale files, logo upload in the City settings group. No migration (settings rows).
- Next: `/clear`, `/model opus`, `/catchup`, then `/subphase X2.6` (★ Opus: plan first, then an independent review in a fresh session before X3); then `/phase-done X2` and `/audit-phase X2`.
- Open questions: part payment at the counter (decision, TODO "New from X2.3 and X2.4"); a bare `8801…` mobile in the global search (unchecked); `stash@{0}` kept untouched (decided 2026-12-02); manual tests pending (X2.3, X2.4, X2.5 and all earlier); the City settings page, logo upload and map re-centring were never opened in a browser.
- Traps: **no module may read the database at import time** (a notification sample did; `core/tests/test_x25_city.py` has a guard; check with `python -W error::RuntimeWarning manage.py check`). A text that names the corporation must come from `core/city.py` or the locale variables: `core/tests/test_x25_city_scan.py` and `frontend/src/shared/city/noCityName.test.ts` fail otherwise (enum `_()` labels, seeds, geo tools and the default organisation and payee rows are allow-listed with a reason). A frontend test that compares with a raw locale string uses `cityWords` (`test/utils.tsx`); a test of anything that reads the city through the i18n module cannot rely on `vi.mock('@/shared/api/client')` (the setup loads it first): stub `fetch`. Saved notification texts keep their old words. Before any test run: `pgrep -af 'fork-session|make ci|pytest'` must be empty; the e2e sign-up limit (60 an hour, about 20 per full run) is used up by repeats: never repeat a run.

### 2026-12-02 01:15 — account unknown (env unset) — X2.4 done, X2.5 plan approved
- State: X2.3 and X2.4 built, checked (`make ci` 2423 / 665, e2e 45/45) and committed; X2.5 survey done and its plan approved by the human, **no X2.5 code written**. Nothing half built. Not ★ (self-review).
- Last commit: `e895694` docs(todo): collect every open X2.3 and X2.4 gap in the follow-ups (before it: `8d8def3` X2.4, `4329358` X2.3)
- Changed: X2.3 counter payments (panel on the application and task screens, search by application no./name/mobile/NID by POST, police-division scope, `officer` payment grants, staff receipt rule, ADR-X26); X2.4 Blue Book Bangla only with fitness, dues, services, cases and fines, accidents, `records` refreshed in place with the same number after 15 event types (`fleet/bluebook_*.py`, ADR-X27). No migration in either.
- Next: `/clear`, `/catchup`, then `/subphase X2.5` (Sonnet): the approved plan is in STATUS "In progress".
- Open questions: part payment at the counter (needs a decision, TODO "New from X2.3 and X2.4"); a bare `8801…` mobile in the global search (unchecked); `stash@{0}` kept untouched (decided 2026-12-02); manual tests pending (X2.3, X2.4 and all earlier).
- Traps: **a Claude session started by the Claude daemon (`--fork-session`) kept relaunching `make ci`**; before any test run check `pgrep -af 'fork-session|make ci|pytest'` and that no `pg_stat_activity` rows exist for `test_dscc%`. The e2e sign-up limit is 60 an hour per address and one full run uses about 20: never repeat runs (the used count is in the Django cache key `throttle_signup_ip_<ip>`; do not clear it). `pypdf` cannot check Bengali words: assert them in the rendered HTML, digits and codes in the PDF. `World.actor` holds the counter rights (`iam.testing.give_counter_rights`); a test that needs a refused user uses `person("cro")`. In workflow tests call `seed_police` after `approved()`, not before.

### 2026-12-01 19:09 — account unknown (env unset) — X2.1 independent review done
- State: independent ★ review of X2.1 done (fresh session, `phase-reviewer`, no tests run): PASS WITH FIXES, 0 high, 2 medium, 8 low. The human said **no fixing now**: every finding is in TODO.md Follow-ups → "New in Revision X". Nothing half built.
- Last commit: `89c9738` chore(handoff): X2.1 done
- Changed: TODO.md (review findings, current-sub-phase line), STATUS.md, this entry. No code.
- Next: `/clear`, `/catchup`, then ask the human the rule-19 question below, then `/subphase X2.2`.
- Open questions: **rule 19 / ADR-X24 (8)**: may a citizen see the full NID of a driver staff entered on their counter application? Recommended: no (open sealed NIDs only in blocks the citizen typed). Staff-receipt permission (X2.3). Manual tests pending.
- Traps: `/person/persons|owners|drivers/?q=` still accepts a full NID (lands in access logs and the TanStack cache key) and `test_x21_urls.py`'s docstring claims a refusal no test checks. X2.2 touches `WizardVehiclesView` and the driver steps: settle the low `owner_nid` item and the rule-19 item there.

### 2026-12-01 18:55 — account unknown (env unset) — X2.1 done (★ review due)
- State: X2.1 built, committed and pushed; nothing half built. In-session `phase-reviewer`: PASS WITH FIXES (4 medium), all fixed. The **independent review in a fresh session is still due** (ADR-X20) before X2.2.
- Last commit: `dbc9da8` feat(security): no masking anywhere for staff; NIDs sealed at rest
- Changed: full NID/mobile/email/address for staff everywhere; `pii.plain_nid`, `pii.seal`/`unseal` (`nid_sealed` in audit rows, form_data summaries, Blue Book snapshots); `audit.SECRET_KEYS` (secrets-only audit); reveal endpoint and `person.view_full_nid`/`view_mobile` gone (128 permissions); `NidValue` replaces `MaskedNid`; migrations iam 0015/0016, fleet 0020. ADR-X24. `make ci` (2385 / 656) and e2e 44/44 green.
- Next: `/clear`, `/model opus`, `/catchup`, then run the independent `phase-reviewer` on the X2.1 commit (Refs: X2.1); then `/subphase X2.2`.
- Open questions: staff-receipt permission (X2.3); manual tests all pending (X2.1: profile/Blue Book/export full NID; audit after a password reset shows no secret).
- Traps: never put a plain NID in stored JSON: seal it. Persons are city-wide, so every `page.owners`/`page.drivers` holder (police too) now sees every full NID. Old Blue Book snapshots and audit rows keep their masked values.

### 2026-12-01 17:48 — account unknown (env unset) — phase X1 closed
- State: X1 closed and audited; tags `phase-X1`, `phase-W-closed`, `phase-X1-audited` pushed. Nothing half built.
- Last commit: `75737b7` chore: close phase X1
- Changed: trackers only (phase entry in CHANGELOG, STATUS, TODO; permission count 130 in the map). Test results reused from `cc5d144` (backend 2373 / frontend 657 / e2e 44/44).
- Next: `/clear`, `/model opus`, `/catchup`, then `/subphase X2.1` (★: independent review before X2.2).
- Open questions: the staff-receipt permission (TODO "New from the X1 audit"); DSCC REGULARISE papers; Police fine amounts. Manual tests all pending. Before X2.4: decide `stash@{0}` (TODO, X0.1).
- Traps: X2.1 removes masking: rules 2 and 17 change then; read `AGENTS.md` §5 and ADR-X01/X12 first.

### 2026-12-01 17:45 — account unknown (env unset) — audit X1 done
- State: Phase X1 audited (pass with deferred items), committed, tagged `phase-X1-audited`, pushed. Nothing half built. `/phase-done X1` still not run.
- Last commit: `a28138f` docs: Phase X1 audit report
- Changed: **a citizen could mark their own request fee as paid** (predated X1; fixed in portal, request service and finance); garage gaps (no `start` in assign-garage, vehicle page APPROVED only, shared-vehicle places, new-garage validation, citizen neutrality); duplicate new-driver NID; repeat fine follows; enforcement page needs `case.manage`/`case.view`; alert wording; API generator; stale docs. ADR-X23. `make ci` green (2373 / 657), `make e2e` 44/44.
- Next: `/clear`, `/catchup`, `/phase-done X1`; then `/subphase X2.1` (★, Opus).
- Open questions: should a staff user need counter-payment + payee permission to file a request with a receipt number? (recommended yes; TODO "New from the X1 audit"). DSCC: REGULARISE papers. Police: fine amounts.
- Traps: never edit files while `make ci` runs (hygiene fails). A browser step that assigns a garage from the vehicle page must approve it first.

### 2026-12-01 15:03 — account unknown (env unset) — X1.5 done
- State: X1.5 built, checked, committed and pushed. Nothing half built. All five X1 sub-phases are done; the phase is not yet closed. Not ★; `subphase-auditor` ×3 (W8.1, W8.2, W11.1) + self-review.
- Last commit: `356574c` fix: X1.5
- Changed: portal-transfer NID leak fixed; eight other audit bugs; RBAC/API/DATABASE sections generated (`make docs-gen`, `check-docs` in `make ci`); case/accident reports follow their APIs (ADR-X22); stale docs corrected; W8/W11 manual-test lists and audit follow-ups in TODO. `make ci` green (2354 / 656), `make e2e` 44/44.
- Next: `/clear`, `/catchup`, then `/phase-done X1` (tags `phase-X1`, `phase-W-closed`); after it X2.1 (★, Opus).
- Open questions: DSCC to confirm the REGULARISE papers; Police to confirm fine amounts.
- Traps: after changing a permission, role, route, model or choice run `make docs-gen`, or `make ci` fails at `check-docs`.

### 2026-12-01 14:21 — account unknown (env unset) — X1.4 done
- State: X1.4 (loose ends) built, checked, committed and pushed. Nothing half built. Not ★; self-reviewed.
- Last commit: `f5d6384` fix: X1.4
- Changed: `OWNER_INFO_CHANGE` fee retired; REGULARISE on the NEW chain with required `vehicle_proof`; rules for six failure events; `zone_clerk_*` removed (`iam 0014`, users → `data_entry_operator`; `counter_operator` does not exist); inspection photo 500; refund VAT rounding and Mushak `refund_vat`; Form-3 Latin subset font; e2e fails fast on any sign-up refusal; dead code and `TODO(P3)` removed. ADR-X21. Dev DB migrated, `seed_policies` and `seed_templates` run. `make ci` green (2334 / 656), `make e2e` 44/44.
- Next: `/clear`, `/catchup`, then `/subphase X1.5` (Sonnet); after it `/phase-done X1`.
- Open questions: DSCC to confirm the REGULARISE papers; Police to confirm fine amounts.
- Traps: a browser step that expects a refusal must use a plain click, not `clickSignupButton`. Workflow tests only bill payment stages after `seed_fees` (else they are SKIPPED, NEW too).

### 2026-12-01 12:55 — account unknown (env unset) — X1.3 review done
- State: independent review of X1.3 done, findings fixed, committed and pushed. Nothing half built. Run from the session that built X1.3 (not cleared); the reviewer agent started without that history.
- Last commit: `0fe952c` fix(enforcement): X1.3 review findings
- Changed: refunds of an overpayment no longer count as money given back (finance `record_payout` and enforcement `_net_paid`); VAT-flag test; offence services check `settings.police.enforcement`; ASCII offence codes; filing re-checks the offence under the lock; suspension links only an open case; cases report and case notifications use the application's zone. `make ci` green (2308 / 655), `make e2e` 44/44.
- Next: `/clear`, `/model sonnet`, `/catchup`, then `/subphase X1.4`.
- Open questions: Police to confirm the seeded fine amounts.
- Traps: an OVERPAYMENT payment is SUCCESS but not in `paid_total`; anything summing refunds against `paid_total` must exclude its refunds.

### 2026-12-01 12:21 — account A — X1.3 done
- State: X1.3 (enforcement money, ★) built, checked, committed and pushed. Nothing half built. In-session `phase-reviewer`: PASS WITH FIXES (1 high, 3 medium fixed or recorded). The independent ★ review in a fresh session is still due before X1.4 (ADR-X14).
- Last commit: `ac48a57` feat(enforcement): X1.3
- Changed: `enf_offence_fine` versions (Police settings page `/settings/offences`), repeat fine (`ENF_REPEAT_WINDOW_DAYS`), invoice built once (`create_invoice(unit_amounts, vat_off)`), invoice→case locks, reversal and new refunded hook re-open a case (`enforcement.case_reopened`), manual-cancel guard on fine invoices, `case.view` + `registration.suspend_for_case` (130 permissions), case_officer lost `settings.police.enforcement`. Migrations enforcement 0004–0006, finance 0017, iam 0013 applied to the dev DB; seed_offences/permissions/roles run. `make ci` green (2303 / 655), `make e2e` 44/44. ADR-X19.
- Next: `/clear`, `/catchup`, then review X1.3: `phase-reviewer` on `git log --grep "Refs: X1.3"`, fix high/medium, commit with footer `Refs: X1.3 review`. Then `/subphase X1.4` (Sonnet).
- Open questions: Police to confirm fine amounts (seeded defaults are not from the Gazette). Gaps under X1.3 in `TODO.md`.
- Traps: business-rule errors are HTTP 422, not 400. A fine invoice must never carry the application (application flows would cancel it). `make_driver` returns the person (`.driver_profile` for the profile). Test functions with annotations are type-checked: narrow `fine_invoice` before use.

### 2026-12-01 11:01 — account A — X1.2 done
- State: X1.2 (garage integrity) built, checked, committed and pushed. Nothing half built. Not ★; self-reviewed.
- Last commit: `df2026f` fix(garage): X1.2
- Changed: capacity lock; places freed when an application ends; APPROVED gate at final approval and issuance; pickers offer approved garages with room; photo check and purge; area fields kept; manual ward kept; setting group "garage" (128 permissions). Migrations core 0012/0013, fleet 0019, geo 0007 applied to the dev database; permissions and roles reseeded; sample garages approved. `make ci` green (2267 / 652), `make e2e` 44/44.
- Next: `/clear`, switch to Opus, `/catchup`, then `/subphase X1.3` (★: needs an independent review before X1.4).
- Open questions: none. Gaps under X1.2 in `TODO.md` (no photo upload screen; `cro` cannot approve a typed garage).
- Traps: a typed garage is PENDING, so tests that approve use `approve_garage` (workflow test factories) or `approveGarage` (e2e helpers). Run `make lint` before `make ci`. A text appended to a .md file must not end in a blank line.

### 2026-12-01 09:07 — account A — X1.1 review done
- State: independent review of X1.1 done and its findings fixed, committed and pushed. Nothing half built. The review ran on account A in a session that had built X1.1 (not cleared); the reviewer agent started without that history.
- Last commit: `8d8e0c7` fix(security): X1.1 review findings
- Changed: the missing `drivers` key fix now really works; citizen chassis search needs the whole number; neutral refusals for portal driver change and citizen vehicle picks; no duplicate-vehicle data to citizens; `CITIZEN_NID_TRY_RATE` (ADR-X17); Compose passes the four rates; wizard zone count uses the allowlist. `make ci` green (2245 / 650), `make e2e` 44/44. Containers were recreated.
- Next: `/clear`, `/catchup`, then `/subphase X1.2` (Sonnet; not ★).
- Open questions: none new. Low follow-ups under "New from X1.1" in `TODO.md`.
- Traps: a test that saves an empty value first cannot prove "kept"; give it real data. `ruff --fix` removes fixture imports that lack `# noqa: F401`.

### 2026-12-01 02:48 — account A — X1.1 done
- State: X1.1 built, verified and pushed. Nothing half built, nothing uncommitted. The ★ review in a fresh session is still required before X1.2 (ADR-X14); the in-session reviewer passed it with fixes, all high and medium fixed.
- Last commit: `a0085f5` fix(security): X1.1 — neutral citizen refusals, own-vehicle check, pending models, per-NID allowlist
- Changed: S1–S3 fixed; `LIMIT_COUNTED_TYPES` allowlist (per-NID limit and zone quota); API throttles (`API_RATE_USER/ANON`, `CITIZEN_STEP_RATE`, ADR-X16); permission `model.review` (127); settings `CITIZEN_NEUTRAL_REFUSAL_TEXT_BN/EN` (69); `fleet 0018`. `make ci` green (2227 / 648), `make e2e` 44/44.
- Next: `/clear`, `/catchup`, then review X1.1: run the `phase-reviewer` agent on `git log --grep "Refs: X1.1"`, fix high/medium, commit with footer `Refs: X1.1 review` (also when nothing was found). Then `/subphase X1.2` (Sonnet).
- Open questions: none new. Follow-ups "New from X1.1" in `TODO.md` (citizen vehicle-step chassis hints wait for X2.2).
- Traps: the default API throttles now apply to every DRF view without its own; exempt a public or polled view explicitly. A fixed test NID can collide with `fake_nid` under parallel runs: generate NIDs.

### 2026-12-01 00:18 — account A — Faster checking (ADR-X15)
- State: testing rules committed. **Code change written, not run, not committed** (the human asked for no tests): `backend/apps/notify/guard.py`, `backend/apps/notify/tests/test_notify.py`, `backend/config/settings/base.py`, `frontend/e2e/helpers.ts`, `frontend/e2e/auth-citizen.spec.ts`, `frontend/e2e/README.md`, `README.md`, `docs/SECURITY.md`. They exist only on this laptop; these uncommitted files are expected.
- Last commit: `8043b20` before the rules commit
- Next: when the human allows tests: `docker compose exec backend python -m pytest apps/notify/tests/test_notify.py -q -p no:cacheprovider`, then `make ci` (code change) and, as the browser test setup changed, `make e2e`; commit; restart `worker`; then `/subphase X1.1`.
- Open questions: whether to verify now or together with X1.1.
- Traps: `/subphase` needs a clean tree. The running `worker` still has the old e-mail cap until restarted.

### 2026-12-01 00:10 — account A — Audit X0 finished
- State: X0 built, closed (`phase-X0`) and audited (`phase-X0-audited`): pass with deferred items. Nothing half built, nothing uncommitted. Account "A" is what the human said (`DSCC_AGENT_ACCOUNT` is not set).
- Last commit: `8689327` docs: Phase X0 audit report
- Changed: audit fixes (see `docs/reports/audit-phase-X0.md`); ADR-X12 (no masking, no exception), ADR-X13 (8 pytest workers), ADR-X14 (all phases on account A). `make e2e` 44 of 44.
- Next: `/clear`, `/catchup`, then `/subphase X1.1` on Opus. After it: `/clear` and review X1.1 with the `phase-reviewer` agent (footer `Refs: X1.1 review`) before X1.2.
- Open questions: the three `stash@{0}` changes with no X prompt (decide before X2.4).
- Traps: the daily e-mail cap also counts Mailpit (mail queued until 00:01). Code still masks until X2.1. Only the exact `git push origin master` and `git push origin --tags` are auto-allowed.

### 2026-11-30 23:09 — account unknown — Phase X0 closed, audit in progress
- State: X0 closed (tag `phase-X0`) with one exit check pending: `/catchup` from both accounts. `/audit-phase X0` is half done: fixes committed (`5b4f5c4`, `make ci` green); its full `make e2e` rerun is queued for 00:04 in this session. `docs/reports/audit-phase-X0.md` is **uncommitted, on this laptop only**.
- Last commit: `d0c34ff` chore: close phase X0
- Changed: audit fixes (instructions, push rule: only exact `git push origin master` / `--tags` auto-allowed; ADR-X12 no masking with no exception; false statements; restored TODO items); phase records.
- Next: in the same session, finish the audit after the rerun (report, `STATUS.md`, tag `phase-X0-audited`). If that session is gone: `/catchup`, run `make e2e`, then finish the report. After that `/subphase X1.1` on Opus (★: account B reviews it).
- Open questions: the three `stash@{0}` changes with no X prompt (decide before X2.4).
- Traps: the daily e-mail cap also counts Mailpit (queued until 00:01; `notifications.spec.ts` fails). Code still masks until X2.1: do not remove or add masking before it. `DSCC_AGENT_ACCOUNT` was not set in this session.

### 2026-11-30 22:15 — account unknown — X0.3
- State: X0.3 done, committed and pushed. Nothing half built. Phase X0 is built (3/3) but not closed. Manual tests of X0.1–X0.3 are pending.
- Last commit: `4e26670` docs: Revision X rules, ADR-X01 to X10, old prompts removed
- Changed: `AGENTS.md` rules (2, 17, 19–23), ADR-X01…X10, 64 prompts removed (tag `pre-X`), old playbooks in `docs/archive/`, links and false 999 statements fixed, masking statements marked _(until X2.1)_. `make ci` green (2195 / 4 skipped, frontend 647); no application code changed; `make e2e` not run.
- Next: `/catchup`, then `/phase-done X0`; then `/subphase X1.1` on Opus (★: account B reviews it before X1.2).
- Open questions: for X2.1, what stays hidden outside staff screens (public receipt page, a driver's NID shown to a citizen); the two `stash@{0}` items with no X prompt (decide before X2.4).
- Traps: code still masks until X2.1: do not remove or extend masking before that. The officer sign-in error seen during a stack restart (about 21:52) has not been confirmed fixed by the human. `DSCC_AGENT_ACCOUNT` was not set in this session. The containers now run from the current folder.

### 2026-11-30 21:50 — account unknown — X0.2
- State: X0.1 and X0.2 done, committed and pushed. Nothing half built. Both manual tests are pending (`TODO.md`).
- Last commit: `11e5a7f` docs: shared memory for two accounts; X-aware commands
- Changed: one branch `master` (tag `pre-X`). X0.2: this file, `/handoff`, `/catchup`, X-aware commands and agents, short `TODO.md` and `STATUS.md` (originals in `docs/archive/`), force-push forms denied in `.claude/settings.json`, ADR-X-001. `make lint` green; `make ci` last ran in X0.1 (green); no application code has changed since.
- Next: `/catchup`, then `/subphase X0.3`
- Open questions: the two `stash@{0}` items with no X prompt (payment revenue cards, missing-photo guard on the card): decide before X2.4. Open FX lines are not yet assigned to X sub-phases.
- Traps: the containers were last seen started from the old folder `dscc-erickshaw-kilocode` (run `make up` here before a reboot or Docker restart). `DSCC_AGENT_ACCOUNT` was not set in this session (`~/.claude-acc2`). `stash@{0}` exists only on this laptop. During X0.1 a commit made outside the session picked up temporary test files: do not commit while tests run.

### 2026-12-01 20:55 — account unknown (env unset) — X2.2 done
- State: X2.2 built, checked, committed. Nothing half built. Not ★ (self-review). The human decided rule 19: ADR-X24 (8) stands (citizens may see the NID of staff-entered drivers).
- Last commit: `d029ad0` feat(registration): driver optional, chassis and garage only picked, silent chassis claim
- Changed: no typed chassis or garage (counter and online), driver optional, `POST /citizen/chassis/` (number + sale code or buyer NID, one neutral answer, claim token, `CHASSIS_LOOKUP_RATE`), officer chassis status, pickers show free places, Blue Book "চালক নেই", `owner_nid` needs `page.owners`/`page.drivers`. ADR-X25. No migration. `make ci` (2402 / 660) and e2e 44/44 green.
- Next: `/clear`, `/catchup`, decide the staff-receipt permission (TODO "New from the X1 audit"), then `/subphase X2.3` (Sonnet).
- Open questions: staff-receipt permission (X2.3); `stash@{0}` before X2.4; manual tests pending (X2.2: online without a driver, Blue Book "চালক নেই"; wrong sale code three times, same message).
- Traps: in a session started before the docker group change use `sg docker -c '…'` for docker and make. A citizen can claim only a chassis with a sale record: set it with `sale_code` / `buyer_nid` on the chassis API (X5.4 builds the manufacturer screen). Tests: `vehicle_new(model, claim_user=user)` for an online pick; `zone_garage(zone, garage=…)` picks an approved garage. A typed (legacy) vehicle is built in tests with `make_legacy_manual`.

## The older STATUS.md session-log rows (moved unchanged, 2026-12-04)

These three rows were the oldest in the STATUS.md session log; the log keeps ten.

| 2026-12-03 | X4 audit | Pass with deferred items (`phase-X4-audited`): 1 high, 6 mediums and 8 lows fixed; X4.1 independently reviewed; ADR-X40. `make ci` 2857/736 green; e2e 45/45. Next: X5.1. |
| 2026-12-03 | phase X4 | Closed and tagged `phase-X4`. 266 enforcement, report and record tests, migrations, docs and hygiene run now; `make ci` and e2e reused from `2c4ecaa`. Next: `/audit-phase X4` with the X4.1 review. |
| 2026-12-03 | X4.2 | Accident screens and statuses, history on profiles, inspector panel, police dashboard, datasets (ADR-X39). `make ci` 2843/734 green; e2e 45/45. Next: `/phase-done X4`, audit with the X4.1 review. |
