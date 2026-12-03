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
| reports | status view, KPIs, dashboard, map data, report builder and exports. **X5.5** (ADR-X46): the fixed reports `manufacturer-production` and `chassis-registrations` (`manufacturing/selectors.py`: `model_production`, `chassis_registrations`) and the builder dataset `MODEL_LICENCES`; the CHASSIS dataset gained the registration and owner columns |
| licensing | **X3.1** the shared licence record of every module: `Licence` (6 kinds) + `LicenceEvent`; numbers/validity from settings (`numbers.py`), `services.issue/suspend/reinstate/cancel/use_quota`, nightly `licensing.daily` (expiry, reminders), base PDF, QR target `LICENCE`; the manufacturer licence lives here (ADR-X31: the maker row's number/date are a mirror kept by `sync_manufacturer_licence`) |
| licensing (X3.3) | appointments (`appointments.py`: places, slots with a locked `booked` counter, exams and visits, history) and scored checklists (`checklists.py` + pure `scoring.py`: immutable template versions, runs, limits read at signing, PDF); `seed_checklist_templates` |
| licensing (X3.4) | committees (`committees.py`: seats, rounds opened by a `COMMITTEE` stage, votes, quorum, chair decision, secretary work), minutes PDF; `make simulate-committee` (dev) |
| manufacturing | **X5.1** (ADR-X41): BUET-approved speedometer master; the manufacturer licence form (company, owners with sealed NIDs, model) kept in `Application.form_data["sections"]` and registered with `licence_apps.register_form`; **X5.2** (ADR-X42): `manufacturing/issue.py` makes the company, licences, approved model and `manufacturer_admin` login in one transaction (Keycloak account last, undone on failure); officer endpoint or, with `MFR_ISSUE_STEP_ENABLED` off, the task `manufacturing.issue_licence`; `licensing/gates.py` (`VISIT_DONE`, `CHECKLISTS_PASSED`). **X5.3** (ADR-X43): company applications (`company_apps.py`, `model_form.py`, `model_issue.py`, `portal_views.py`: renewal, new model, quota increase; `licensing.raise_quota`, `register_renew_hook`); the company is `form_data["licence"]["organisation_id"]`; model chain submit → verification → `COMMITTEE_MODEL` → issue; the portal's direct model creation and `model.review` are gone |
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
10. **Licence applications (X3.2, ADR-X32):** `licence_apps.py`: fee first outside the chain (APP_FEE_DUE → paid hook → FORM_OPEN), submit starts the chain SUBMIT → VERIFICATION → DECISION → LICENCE_FEE → ISSUE (`ISSUE_LICENCE` in `licensing/application_issue.py`, providers per type for X5–X7; a module form registers `clean`/`check` with `register_form`; the manufacturer chain is VERIFICATION → COMMITTEE_DOCUMENTS → COMMITTEE_POST_VISIT → LICENCE_FEE → ISSUE; a module takes over the issue stage with `application_issue.register_issuer`); own transition table; staff review page `/licence-applications/:id`.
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

### 2026-12-03 20:15 — account unknown (env unset) — X5.5 built
- State: X5.5 built, committed (`ce52d9f`) and pushed; nothing half built; `Revision X: 26/36`. Verified **without Docker** (Docker was unusable in this session): a local venv (uv) against the local PostGIS on 5433, `manage.py` with a local settings module (the snap GDAL through `GDAL_LIBRARY_PATH`), `pytest -o addopts="--ds=local_test --reuse-db"`. `apps/reports` 113 passed, the X5.5 file 16 passed, frontend 765 (5 new), lint and build green, the migration applies → reverses → applies, the three generated doc sections up to date. The failures that remain (12 in `apps/manufacturing` / `apps/iam` / `apps/licensing`, 5 in `apps/citizen/tests/test_clarification.py`) need the `minio` or the `db` host and fail **the same way on the parent commit `8333a0b`** — no regression. The whole backend suite was not run to the end (slow without Docker); the human's `make ci` is still the gate.
- Last commit: `ce52d9f` feat(reports): manufacturer production against quota and chassis ↔ registration list
- Changed: two fixed reports (production against quota, chassis ↔ registration), the `MODEL_LICENCES` dataset, the CHASSIS dataset's new columns, the officer page `/reports/manufacturer-production`, `manufacturing/selectors.py` (ADR-X46); no new permission (the count stays 149).
- Next: `/clear`, `/catchup`, then `/phase-done X5`; then in a fresh session `/audit-phase X5` with the reviews of X5.1, X5.2 and X5.4 (ADR-X38); then `/subphase X6.1` (★, plan first).
- Open questions: the ADR-X46 judgement calls (grouping by `approved_model`; the quota from the licence, not from the chassis count); M1 from X5.2; ADR-X44 point 9.
- Traps: the permission map of the two new views is a **tuple** (`report.operations` **or** `page.manufacturer`) — a manufacturer holds no operations permission. `can_access_dataset` must not lean on `chassis.view` (nearly every staff role holds it). `GDAL_LIBRARY_PATH` is a **Django setting**, not an env var, so a local settings module is needed outside Docker. `gen_docs` reads the document on **stdin**: `gen_docs api --check < docs/API.md`, never without the pipe. Two pytest runs sharing one `--reuse-db` test database corrupt each other — run them one at a time.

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

### 2026-12-01 20:55 — account unknown (env unset) — X2.2 done
- State: X2.2 built, checked, committed. Nothing half built. Not ★ (self-review). The human decided rule 19: ADR-X24 (8) stands (citizens may see the NID of staff-entered drivers).
- Last commit: `d029ad0` feat(registration): driver optional, chassis and garage only picked, silent chassis claim
- Changed: no typed chassis or garage (counter and online), driver optional, `POST /citizen/chassis/` (number + sale code or buyer NID, one neutral answer, claim token, `CHASSIS_LOOKUP_RATE`), officer chassis status, pickers show free places, Blue Book "চালক নেই", `owner_nid` needs `page.owners`/`page.drivers`. ADR-X25. No migration. `make ci` (2402 / 660) and e2e 44/44 green.
- Next: `/clear`, `/catchup`, decide the staff-receipt permission (TODO "New from the X1 audit"), then `/subphase X2.3` (Sonnet).
- Open questions: staff-receipt permission (X2.3); `stash@{0}` before X2.4; manual tests pending (X2.2: online without a driver, Blue Book "চালক নেই"; wrong sale code three times, same message).
- Traps: in a session started before the docker group change use `sg docker -c '…'` for docker and make. A citizen can claim only a chassis with a sale record: set it with `sale_code` / `buyer_nid` on the chassis API (X5.4 builds the manufacturer screen). Tests: `vehicle_new(model, claim_user=user)` for an online pick; `zone_garage(zone, garage=…)` picks an approved garage. A typed (legacy) vehicle is built in tests with `make_legacy_manual`.
