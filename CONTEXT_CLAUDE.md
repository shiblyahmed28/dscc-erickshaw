# CONTEXT_CLAUDE.md — shared memory of the two Claude accounts

The human has two Claude accounts, both their own, and uses either one for everything (ADR-X20: "account A/B" in older text means any session). No session remembers another. ★ reviews and audits run in a fresh session. Start with `/catchup`, end with `/handoff`.

**Read order:** this file → `STATUS.md` → current part of `TODO.md` → `docs/REVISION_X.md` (wins over `REVISION_W.md`, older docs and prompts) → the sub-phase prompt. `AGENTS.md` holds the rules.

## System map (keep it ≤ 150 lines; update it when a fact here changes)

### Stack
Django 5.2 + DRF + GeoDjango + Celery (Python 3.14) · React 19 + TS + Vite · PostgreSQL/PostGIS, Redis, MinIO, Keycloak 26, Nginx, Mailpit. Everything runs in Docker Compose (project `dscc`; `docker-compose.prod.yml` for a server). A demonstration build: all data is synthetic.

### Backend apps (`backend/apps/`; API under `/api/v1/<app>/`, mounted in `config/api_router.py`)
| App | Owns |
| --- | --- |
| core | base models, rules, settings, calendar, numbering, files, audit, events, PDF, PII crypto, links, **city identity** (`city.py`, group `city`, ADR-X28: nothing else names the city) |
| iam | organisations, users, roles, permissions, scopes, Keycloak admin, one-time codes, staff profiles, act-as |
| geo | colour and admin zones, wards, areas, roads, garages, charging and parking places |
| person | persons (NID), owner and driver profiles, documents, driver card, driver licence (server only), **per-NID limits of every kind** (`nid_limits.py` `NidLimitService`, national hub, X2.6, ADR-X29) |
| fleet | manufacturers, models, chassis, vehicles, ownership/garage/driver periods, registrations, plate/card/Blue Book (Bangla only; its `records` refreshed in place by events, X2.4), QR, handover |
| workflow | applications, form purchase, approval engine, statuses, appeals, limits, issuance, service requests |
| compliance | inspections, fitness certificates, annual cycles, renewals, eligibility |
| police | divisions, ward map, inspection places, slots, bookings, police dashboard |
| finance | payees, channels, fees, tax, invoices, payments, receipts, Mushak, refunds, reconciliation, counter day |
| enforcement | offence types with dated fine versions (Police settings), cases, evidence, accidents; fine invoices built once, reversal/refund re-opens a case (X1.3). X4.1 (ADR-X37): `payers.resolve` fixes who pays, `filing.py` (options, search, preview), `/enforcement/new`, citizen `/citizen/cases`, `blocks.py` registered with `workflow/blocks.py` (unpaid fine refuses new requests), daily `jobs.remind_fines`. X4.2 (ADR-X39): accidents are `EnfAccident` + `EnfAccidentVehicle`/`Person`/`File` rows, `history.py` (profile panels, `/enforcement/history/`, inspector provider in `workflow/inspection_context`) |
| notify | event names, templates, rules, matrix, email/in-app/SMS, push placeholder |
| reports | status view, KPIs, dashboard, map data, report builder and exports. **X5.5** (ADR-X46): the fixed reports `manufacturer-production` and `chassis-registrations` (`manufacturing/selectors.py`: `model_production`, `chassis_registrations`) and the builder dataset `MODEL_LICENCES`; the CHASSIS dataset gained the registration and owner columns. **The X5 audit** (ADR-X49): those reports and the `MODEL_LICENCES` dataset are the DSCC's and the manufacturers' only — the audience is the organisation, not the permission, because the rows carry the NIDs (a Police caller gets 200 with no rows); only a current sale is a sale; a MANUFACTURER scope filters the organisation id. **ADR-X50**: the production row carries the model's own status beside the licence's, each with its own filter |
| licensing | **X3.1** the shared licence record of every module: `Licence` (6 kinds) + `LicenceEvent`; numbers/validity from settings (`numbers.py`), `services.issue/suspend/reinstate/cancel/use_quota`, nightly `licensing.daily` (expiry, reminders), base PDF, QR target `LICENCE`; the manufacturer licence lives here (ADR-X31: the maker row's number/date are a mirror kept by `sync_manufacturer_licence`) |
| licensing (X3.3) | appointments (`appointments.py`: places, slots with a locked `booked` counter, exams and visits, history) and scored checklists (`checklists.py` + pure `scoring.py`: immutable template versions, runs, limits read at signing, PDF); `seed_checklist_templates` |
| licensing (X3.4) | committees (`committees.py`: seats, rounds opened by a `COMMITTEE` stage, votes, quorum, chair decision, secretary work), minutes PDF; `make simulate-committee` (dev) |
| manufacturing | **X5.1** (ADR-X41): BUET-approved speedometer master; the manufacturer licence form (company, owners with sealed NIDs, model) kept in `Application.form_data["sections"]` and registered with `licence_apps.register_form`; **X5.2** (ADR-X42): `manufacturing/issue.py` makes the company, licences, approved model and `manufacturer_admin` login in one transaction (Keycloak account last, undone on failure); officer endpoint or, with `MFR_ISSUE_STEP_ENABLED` off, the task `manufacturing.issue_licence`; `licensing/gates.py` (`VISIT_DONE`, `CHECKLISTS_PASSED`). **X5.3** (ADR-X43): company applications (`company_apps.py`, `model_form.py`, `model_issue.py`, `portal_views.py`: renewal, new model, quota increase; `licensing.raise_quota`, `register_renew_hook`); the company is `form_data["licence"]["organisation_id"]`; model chain submit → verification → `COMMITTEE_MODEL` → issue; the portal's direct model creation and `model.review` are gone |
| driving | **X6.1** (ADR-X51, ADR-X52): the **learner permit** module, and **X6.3** (ADR-X54): the **driving licence** — `issue.py` (the idempotent issuer, the closing of the learner permit, the fee that must stand). `application_form.py` (the personal and address sections, registered with `licence_apps.register_form`), `services.py` (the age check from `Person.date_of_birth`, the minimum age `DL_MIN_AGE`), `views.py` (the counter entry — the first `channel=COUNTER` caller — the staff options and the citizen options, the verification screen, the permit), `urls.py`. The chain is `SUBMIT → LEARNER_FEE (DL_LEARNER) → VERIFICATION → ISSUE` — the one licence whose fee comes **after** the submit. `LICENCE_KIND[DRIVING_LICENCE] = LEARNER` (90 days); the per-NID limit kind stays `DRIVING`. The exam (X6.2) and the DRIVING licence (X6.3) are built |
| citizen | citizen portal API (own records only) · ops: field scans, QR resolutions |

Outside systems only through `backend/integrations/` (`payments`, `sms`, `nid`, `intercc` = the national NID hub: HTTP when `HUB_ENABLED`, in-memory mock otherwise); mock is the default. `nidmock/` is a separate mock NID service (Compose profile `nidmock`): the portal at `/nidmock/` (admin `/nidmock/admin/`, login `/nidmock/login/`) and the mock national hub (app `hub`, `/api/v1/hub/report|totals/`, cities DSCC/DNCC/CCC by `seed_hub`). Only NID **hashes** (`NATIONAL_NID_PEPPER`) and counts go to the hub.
Layering: `core` is the lowest layer (only dev tools such as `purge_demo_data` and test helpers import other apps); writes live in `services.py`, reads in `selectors.py`; some apps split these into named modules.

### Workflow engine (`workflow/`)
1. Submit copies the active `ApprovalPolicy` for (type, zone, else all zones) onto the application as `ApplicationStep`s (`engine.select_policy`, `start_workflow`).
2. Seeded chains: `management/commands/seed_policies.py` (idempotent; an existing active policy is left alone).
3. Steps have a kind, organisation, optional fee code and auto-skip rule; tasks go to eligible role holders (`engine.eligible_users`).
4. **Every status change** goes through `transitions.set_state` (allowed table + status history).
5. `gates.py` holds named conditions a step needs; apps register their own.
6. A paid invoice advances a payment step (`engine.on_invoice_paid`; stalled ones are retried by a job).
7. Issuance (`issuance.py`) is one transaction with row locks; PDFs are made after commit.
8. `limits.py` counts the zone quota and is the e-rickshaw view of `person.nid_limits` (per-NID limit incl. other cities; hub down → flag `HUB_UNAVAILABLE` or refusal by `HUB_FAIL_MODE`); `set_state` queues a hub report after commit. Lock order: person → zone → vehicle → garage; payments: invoice → application. `transitions.set_state` frees the garage place when a NEW/REGULARISE application ends; final approval and issuance need an APPROVED garage (X1.2).
9. Service requests: `service_requests.py`, `requests.py`; reversals: `reversals.py`. 33 states (13 neutral licence words, X3.2); types in `enums.ApplicationType`.
10. **Licence applications (X3.2, ADR-X32):** `licence_apps.py`: fee first outside the chain (APP_FEE_DUE → paid hook → FORM_OPEN), submit starts the chain SUBMIT → VERIFICATION → DECISION → LICENCE_FEE → ISSUE (`ISSUE_LICENCE` in `licensing/application_issue.py`, providers per type for X5–X7; a module form registers `clean`/`check` with `register_form`; the manufacturer chain is VERIFICATION → COMMITTEE_DOCUMENTS → COMMITTEE_POST_VISIT → LICENCE_FEE → ISSUE; a module takes over the issue stage with `application_issue.register_issuer`); own transition table; staff review page `/licence-applications/:id`. **X6.1 (ADR-X51):** `DRIVING_LICENCE` is the exception — its form opens at the creation and the `DL_LEARNER` fee is invoiced after the submit (the chain's PAYMENT stage); the chain is SUBMIT → LEARNER_FEE → VERIFICATION → ISSUE.
11. **Committee stages (X3.4, ADR-X34):** stage kind `COMMITTEE` (code `COMMITTEE_DOCUMENTS`/`_POST_VISIT`) has no officer task; the chair's decision finishes, rejects or returns it (gates apply to approval only; `committees.register_decision_hook` tells the module; a final manufacturer approval sets `CommitteeRound.quota`; the member-secretary records the visit with `committees.record_visit`). A committee role (organisation and role kind `COMMITTEE`, also held by DSCC/Police users) gives permissions **without any scope**. The super admin and the DSCC admin manage Committee accounts (`iam.selectors.shared_organisation_ids`) and give, change or end committee roles (nobody else, `assert_may_handle_role`); only the super admin edits those roles. A licence policy saved through the API must be submit → decision → fee (if any) → issue (`engine._check_licence_chain`). Account views use `iam.scoping.administration_queryset`.

### Registries and shared services (reuse these; no parallel versions)
- **Settings:** one `SettingDef` in `core/settings_registry.py` (118 now), read with `settings_store.get_value`; versioned by date. `seed_settings`.
- **Regulated values:** `core.rules.get` (`core_regulatory_rule`); fees only via `finance.fees.get_fee` (`finance_fee_type`); versioning `core/versioning.py`. Money is `Decimal`.
- **Permissions:** `iam/registry.py` (147 permissions, 25 default roles; each permission, settings group and menu item names a **module** of `core/modules.py` (X3.5, ADR-X35); generated list in `docs/RBAC.md`) → `seed_permissions`, `seed_roles --add-missing`; count test `iam/tests/test_admin_api.py`. Scoping: `iam/scoping.py` (`scope_queryset`, `ScopedQuerySetMixin`, `organisation_queryset`).
- **Notify:** a new event needs `notify/event_names.py`, `catalogue.py` (whitelisted values) and `defaults.py`, bn + en; a completeness test enforces it. `seed_templates`.
- **Events:** `core.events.emit`; subscribers run after commit and may be asynchronous.
- **PDFs:** `core.pdf.render` + `backend/templates/pdf/` (WeasyPrint, Noto Sans Bengali).
- **Numbers:** `core/numbering.py` (inside a transaction; row-locked sequences; `pattern_number` renders `{CITY}`/`{YYYY}`/`{SEQ:n}` patterns from settings, X3.1). **Working days:** `core.calendar`.
- **QR:** `fleet/qr.py`: opaque token, link `{OFFICER_BASE_URL}/q/<token>`, resolved only for signed-in staff; targets VEHICLE, OWNER, LICENCE (`qr_services.target_token`).
- **Chassis and garage in Form-1 (X2.2, ADR-X25):** a chassis and a garage are only picked, never typed (`workflow/steps.py`); a driver is optional. A citizen finds a chassis with `POST /citizen/chassis/` (number + sale code, or buyer NID; one neutral answer; `CHASSIS_LOOKUP_RATE`); `fleet/chassis_services.claim`, `set_sale`, `claim_token`. **X5.4** (ADR-X44): `fleet/quota.py` (one model-licence place per manufacturer chassis), `fleet/sales.py` (sale, one-time code stored as a hash, invoice PDF), `fleet/protection.py` (freeze after wrong checks or a duplicate number; unfreeze), `compliance/serials.py` (parts match at the first inspection). `fleet` sorts before `licensing`/`iam`: a fleet migration must not depend on theirs (`quota_licence_id` is a plain UUID).
- **Files:** `core/files.py` (`upload`, `register_access_rule`, `can_access`); stored in MinIO. **Audit:** `core.audit.record` on every write.
- **PII:** `core/pii.py`: NID stored encrypted + hash + last 4. Revision X: no masking (`AGENTS.md` §5, ADR-X01, built in X2.1): display with `pii.plain_nid`; stored JSON (audit rows, form data, Blue Book snapshots) keeps a NID sealed (`pii.seal`, key `nid_sealed`); the audit log hides only `audit.SECRET_KEYS`. Secrets always stay hidden.

### Auth and portals
Keycloak realm `dscc` (`infra/keycloak/`); backend `iam.authentication`. Staff: password + TOTP. Citizens: email or mobile + password, one-time code for sign-up and reset. Two origins: citizen `:8080`, officer `:8090/officer/` (also `/field/`, `/q/`); Keycloak `:8081`, Mailpit `:8025`. Super admin `admin@dscc.local` can act as a manufacturer or citizen (audited). Passwords live in `.env`: never print them.

### Frontend (`frontend/src/`)
Entry apps `apps/{officer,citizen,field}` (officer menu: `apps/officer/menu.ts`, grouped by module; landing pages `/modules/<module>` with counts from `reports/modules.py`; settings tabs by module); code per module in `features/`; shared UI in `shared/` (`api/client.ts`, generated `api/schema.d.ts`, `auth/Can.tsx`, `components/`, `files/`, `i18n/format.ts`, `map/`). Strings in `locales/{bn,en}/<namespace>.json`, both always. After an API change: `make api-types`.

### Make targets
`up`, `migrate`, `makemigrations`, `seed`, `seed-dev-users`, `lint`, `fmt`, `test-be`, `test-fe`, `e2e`, `ci`, `api-types`, `setup-dev`, `nidmock-up`, `simulate-application` and `simulate-days` (**write to the dev database**). Scheduled jobs: 21 beat entries in `config/settings/base.py` (from every minute to nightly).

### Tests
Backend: `backend/apps/<app>/tests/` (+ `backend/conftest.py`, which turns off automatic issuance, rejection letters and notification subscribers unless a test is marked). Frontend: `*.test.tsx` beside the code. Browser: `frontend/e2e/` (read its README).
Targeted: `docker compose exec backend python -m pytest <paths> -q -p no:cacheprovider`. `make ci` is the gate (about 16–18 min, 8 pytest workers, full speed on mains); it does not run e2e. After changing permissions, roles, routes, models or choices: `make docs-gen` (`make ci` checks the generated doc sections, X1.5).

### Known traps
- One pytest session at a time. Tell review and audit subagents not to run tests.
- Which checks to run: `AGENTS.md` §10a (documents only → `make hygiene` + link check; reuse green results; `make ci` once; e2e only when the app or test setup changed).
- Do not commit while tests run: temporary `backend/.coverage.*` files were once committed (now ignored).
- `make e2e` is one spec at a time and writes to the dev database; it needs `COUNTERSIGN_SAME_OFFICER_ALLOWED` on locally (never on a server). Sign-up routes allow 60 an hour per address (`OTP_MAX_PER_IP_PER_HOUR` does not raise this), so space full runs out.
- Restart `worker` and `beat` after changing rules, jobs or subscribers.
- `EMAIL_MODE=gmail` sends real mail; use `mailpit` for tests. The daily e-mail cap (`EMAIL_MAX_PER_DAY`, 400) applies to Mailpit too: after many test runs in a day, mail stays queued until 00:01 and `notifications.spec.ts` fails.
- `.tools/`, the git hook and running containers keep absolute paths (this bit us after a folder rename; fixed 30 Nov). If the checkout folder is renamed: `make up` from the new folder, and rebuild `.tools/` (move it away, then `make setup-dev`).
- Never edit a committed migration without asking (hard rule 12).
- Do not pass a `migrations/` folder to `ruff format`: the exclude does not apply to explicit paths.
- An app that sorts before `iam` must not depend on a `licensing` migration: reversing `iam` past 0019 then fails (X4.1). Only a fresh test database shows it (`--create-db`); a reused one may have lost the Committee organisation. A migration changed before its commit also leaves reused test databases stale: run once with `--create-db`.
- Older documents can claim more than the code does: check `docs/reports/DISCOVERY-1-state.md` and `DISCOVERY-2-code.md` (30 Nov 2026), then the code.
- `stash@{0}` is local only and holds work not in `master` (`TODO.md`, X0.1). Never `git stash clear`.

## Handoff log (newest first; keep 30, move older entries to `docs/archive/handoff-log.md`)

Entry template (written by `/handoff`):

```
### <YYYY-MM-DD HH:MM> — account <A|B|unknown> — <sub-phase>
- State: done / in progress (what is half built, are tests red)
- Last commit: <short hash> <subject> (the commit before this handoff)
- Changed: …
- Next: <exact command or prompt>
- Open questions: …
- Traps: …
```

<!-- newest entry goes directly below this line -->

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
