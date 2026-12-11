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
| notify | event names, templates, rules, matrix, email/in-app/SMS, push placeholder. **X8.2** (ADR-X64, ADR-X65, ADR-X66): the **real SMS gateway** (`integrations/sms/providers.py` — the outcome contract `SmsResult` with `OK`/`PROVIDER_FAULT`/`PERMANENT`/`RETRY`, a form-encoded POST so the key is never in a URL, the key never logged), the **outbox** (`SmsMessage`, the migration `notify/0005`; the Celery task retries with a back-off and never sends twice), the **short texts** (85 English sentences in one place: `sms_texts.py`; the seed gives every e-mail event the SMS channel and never overwrites an edited text — `Template.is_edited`, the migration `notify/0006`), the **SMS log** (`/notify/sms-messages/`, `notification.sms_log_view`; the phone in full, a code as "OTP (hidden)", no resend) and the **one-time code** at registration (by SMS or e-mail as the citizen chooses) |
| reports | status view, KPIs, dashboard, map data, report builder and exports. **X5.5** (ADR-X46): the fixed reports `manufacturer-production` and `chassis-registrations` (`manufacturing/selectors.py`: `model_production`, `chassis_registrations`) and the builder dataset `MODEL_LICENCES`; the CHASSIS dataset gained the registration and owner columns. **The X5 audit** (ADR-X49): those reports and the `MODEL_LICENCES` dataset are the DSCC's and the manufacturers' only — the audience is the organisation, not the permission, because the rows carry the NIDs (a Police caller gets 200 with no rows); only a current sale is a sale; a MANUFACTURER scope filters the organisation id. **ADR-X50**: the production row carries the model's own status beside the licence's, each with its own filter. **X8.1** (ADR-X60, ADR-X61, ADR-X62): the **catalogue of the thirteen pre-built reports** (`catalogue.py`: `REPORTS`, a tuple of `ReportSpec` — the key, the number, the titles in both languages, the permissions, the filters, the columns and the builder) with the two endpoints `GET /reports/fixed/reports/` and `GET /reports/fixed/reports/{key}/` and the export `POST /reports/fixed/reports/{key}/export/` (`ReportExport.report_key` + `ReportExport.filters`, the migration `reports/0006`); the **seven common filters** (the period with its range, the zones, the wards, the module and the status — all part of the filter's identity); `report_modules.py` derives the module per row (an application by its type, a licence by its kind, a fee by its code) |
| licensing | **X3.1** the shared licence record of every module: `Licence` (6 kinds) + `LicenceEvent`; numbers/validity from settings (`numbers.py`), `services.issue/suspend/reinstate/cancel/use_quota`, nightly `licensing.daily` (expiry, reminders), base PDF, QR target `LICENCE`; the manufacturer licence lives here (ADR-X31: the maker row's number/date are a mirror kept by `sync_manufacturer_licence`) |
| licensing (X3.3) | appointments (`appointments.py`: places, slots with a locked `booked` counter, exams and visits, history) and scored checklists (`checklists.py` + pure `scoring.py`: immutable template versions, runs, limits read at signing, PDF); `seed_checklist_templates` |
| licensing (X3.4) | committees (`committees.py`: seats, rounds opened by a `COMMITTEE` stage, votes, quorum, chair decision, secretary work), minutes PDF; `make simulate-committee` (dev) |
| manufacturing | **X5.1** (ADR-X41): BUET-approved speedometer master; the manufacturer licence form (company, owners with sealed NIDs, model) kept in `Application.form_data["sections"]` and registered with `licence_apps.register_form`; **X5.2** (ADR-X42): `manufacturing/issue.py` makes the company, licences, approved model and `manufacturer_admin` login in one transaction (Keycloak account last, undone on failure); officer endpoint or, with `MFR_ISSUE_STEP_ENABLED` off, the task `manufacturing.issue_licence`; `licensing/gates.py` (`VISIT_DONE`, `CHECKLISTS_PASSED`). **X5.3** (ADR-X43): company applications (`company_apps.py`, `model_form.py`, `model_issue.py`, `portal_views.py`: renewal, new model, quota increase; `licensing.raise_quota`, `register_renew_hook`); the company is `form_data["licence"]["organisation_id"]`; model chain submit → verification → `COMMITTEE_MODEL` → issue; the portal's direct model creation and `model.review` are gone |
| driving | **X6.1** (ADR-X51, ADR-X52): the **learner permit** module, and **X6.3** (ADR-X54): the **driving licence** — `issue.py` (the idempotent issuer, the closing of the learner permit, the fee that must stand). `application_form.py` (the personal and address sections, registered with `licence_apps.register_form`), `services.py` (the age check from `Person.date_of_birth`, the minimum age `DL_MIN_AGE`), `views.py` (the counter entry — a `channel=COUNTER` application, the counter being the **model default** of the channel — the staff options and the citizen options, the verification screen, the permit), `urls.py`. The chain is `SUBMIT → LEARNER_FEE (DL_LEARNER) → VERIFICATION → ISSUE` — the one licence whose fee comes **after** the submit. `LICENCE_KIND[DRIVING_LICENCE] = LEARNER` (90 days); the per-NID limit kind stays `DRIVING`. The exam (X6.2) and the DRIVING licence (X6.3) are built |
| garage | **X7.1** (ADR-X56): the **garage and charging point licence** application and its verification — `application_form.py` (the module **owns** its form: the request ticks, the premises, the garage, the charging point, the safety; registered with `licence_apps.register_form`), `services.py` (the form rules, the ward from the pin, the override reason), `views.py` (the staff and citizen options, the counter entry, the verification panel), `urls.py`. The chain is `SUBMIT → VERIFICATION (licence_verification_officer, gate DOCS_VERIFIED) → SITE_VISIT (garage_inspector) → DECISION (cro) → LICENCE_FEE → ISSUE`. The per-NID limit kinds are `GARAGE` and/or `CHARGING` (the module registers its own rule, `licence_apps.register_limit_kinds`). **X7.2** (ADR-X58): the **licences and the places** — `issue.py` (the module owns its issue: one application may issue two licences (`GARAGE`, `CHARGING`, 12 months) and create the two geo places with them; one transaction, idempotent; the fee must stand, `GAR_FEE_NOT_PAID`), `renewal.py` (the place follows the licence's last day, inside the renewal's transaction), `expiry.py` (the module's `garage.licence_expired` event; the expired garage is hidden from the pickers and its vehicles are flagged), `site_visit.py` (the inspector's list; the shared X3.3 appointment and checklist panels), `kinds.py` (the checklist kinds by the ticks). The fee lines (`GAR_LIC`, `CHG_LIC`) come from `engine.register_fee_lines`. **X7.3** (ADR-X59): the **licence decides** — `geo/licensing_view.py` (`is_licensed`, `licence_status`; the place's columns are only a mirror), `geo/licensing_adoption.py` (the demo places' own licences, the marker `GEO_PLACE:<KIND>:<id>`, idempotent, reversible), `geo/place_services` (the garage's licence columns are not writable) and `geo/place_views` (`GarageViewSet.creatable` is False — `GARAGE_CREATION_RETIRED`). The picker offers only **licensed, not-full** garages; the registration step refuses an unlicensed one (`GARAGE_LICENCE_INACTIVE`, neutral for a citizen) and `fleet.services.assign_garage` refuses it too |
| citizen | citizen portal API (own records only) · ops: field scans, QR resolutions |

Outside systems only through `backend/integrations/` (`payments`, `sms`, `nid`, `intercc` = the national NID hub: HTTP when `HUB_ENABLED`, in-memory mock otherwise); mock is the default. `nidmock/` is a separate mock NID service (Compose profile `nidmock`) on its own port (X10.2, default `:8030`, served at `/`, admin `/admin/`; `/nidmock/…` on the portals 302s there): the portal and the mock national hub (app `hub`, `/api/v1/hub/report|totals/`, cities DSCC/DNCC/CCC by `seed_hub`). Only NID **hashes** (`NATIONAL_NID_PEPPER`) and counts go to the hub.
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
- **Permissions:** `iam/registry.py` (147 permissions, 24 default roles — X10.1 merged the Reviewer `verification_officer` into `officer`, `registry.RETIRED_ROLES`, ADR-X82; a role carries **default zones** that only pre-fill an assignment, the zones stay on `UserRole`; only the super admin edits `super_admin`/`dscc_admin` (`services/_common.assert_can_manage_role`); the tested role matrix is `iam/role_matrix.py`, generated into `docs/RBAC.md` with the permission → API list; each permission, settings group and menu item names a **module** of `core/modules.py` (X3.5, ADR-X35); generated list in `docs/RBAC.md`) → `seed_permissions`, `seed_roles --add-missing`; count test `iam/tests/test_admin_api.py`. Scoping: `iam/scoping.py` (`scope_queryset`, `ScopedQuerySetMixin`, `organisation_queryset`).
- **Notify:** a new event needs `notify/event_names.py`, `catalogue.py` (whitelisted values) and `defaults.py`, bn + en; a completeness test enforces it. `seed_templates`.
- **Events:** `core.events.emit`; subscribers run after commit and may be asynchronous.
- **PDFs:** `core.pdf.render` + `backend/templates/pdf/` (WeasyPrint, Noto Sans Bengali).
- **Numbers:** `core/numbering.py` (inside a transaction; row-locked sequences; `pattern_number` renders `{CITY}`/`{YYYY}`/`{SEQ:n}` patterns from settings, X3.1). **Working days:** `core.calendar`.
- **QR:** `fleet/qr.py`: opaque token, link `{OFFICER_BASE_URL}/q/<token>`, resolved only for signed-in staff; targets VEHICLE, OWNER, LICENCE (`qr_services.target_token`).
- **Chassis and garage in Form-1 (X2.2, ADR-X25):** a chassis and a garage are only picked, never typed (`workflow/steps.py`); a driver is optional. A citizen finds a chassis with `POST /citizen/chassis/` (number + sale code, or buyer NID; one neutral answer; `CHASSIS_LOOKUP_RATE`); `fleet/chassis_services.claim`, `set_sale`, `claim_token`. **X5.4** (ADR-X44): `fleet/quota.py` (one model-licence place per manufacturer chassis), `fleet/sales.py` (sale, one-time code stored as a hash, invoice PDF), `fleet/protection.py` (freeze after wrong checks or a duplicate number; unfreeze), `compliance/serials.py` (parts match at the first inspection). `fleet` sorts before `licensing`/`iam`: a fleet migration must not depend on theirs (`quota_licence_id` is a plain UUID).
- **Files:** `core/files.py` (`upload`, `register_access_rule`, `can_access`); stored in MinIO. **Audit:** `core.audit.record` on every write.
- **PII:** `core/pii.py`: NID stored encrypted + hash + last 4. Revision X: no masking (`AGENTS.md` §5, ADR-X01, built in X2.1): display with `pii.plain_nid`; stored JSON (audit rows, form data, Blue Book snapshots) keeps a NID sealed (`pii.seal`, key `nid_sealed`); the audit log hides only `audit.SECRET_KEYS`. Secrets always stay hidden.

### Auth and portals
Keycloak realm `dscc` (`infra/keycloak/`); backend `iam.authentication`. Staff: password + TOTP. Citizens: email or mobile + password, one-time code for sign-up and reset. Two origins: citizen `:8080`, officer `:8090/officer/` (also `/field/`, `/q/`); Keycloak `:8081`, Mailpit `:8025` — **defaults**: every published port comes from `.env` and empty address lines are built from them (X10.2, ADR-X83; `make ports`; `scripts/check_ports.py` in `compose-check` refuses a literal `localhost:<port>`). Super admin `admin@dscc.local` can act as a manufacturer or citizen (audited). Passwords live in `.env`: never print them.

### Public homepage (H1) — `homepage/`
A **static** site (no framework, no build step, no third-party host; ADR-X67) served by the same nginx container: the citizen origin's root (`/`) serves it, `/citizen/` and `/api/` keep their own routes. `homepage/index.html` + `homepage/pages/*.html` are shells; `js/site.js` builds the shared header/menu/footer, loads `content/{bn,en}.json` (the texts) and `content/{faq,fees,notices,services,contact}.json` (the data) and fills `[data-i18n]`. Bangla by default; the choice is in `localStorage` (wrapped in `try`/`catch` — the page works without it). `homepage/config.js` is **generated at container start** by `infra/nginx/10-homepage-config.sh` (envsubst → the `homepage-out` volume) from the six `HOME_*` variables and is never hand-edited (ADR-X68). Links inside the site are **relative**, so the same files work at `/` and at `/erickshaw/` (ADR-X69); the apps' prefix is the build variable `VITE_BASE_PATH` (the Vite `base`, the router `basename` and the OIDC redirect URIs). `docs/DEPLOY_SPECTRUMBD.md` lists every prefix setting; `make up-prefix` simulates it locally.

### Frontend (`frontend/src/`)
Entry apps `apps/{officer,citizen,field}` (officer home `shared/layout/HomeGate.tsx`: without `page.dashboard` the first allowed page, else the 403 page, X10.1; officer menu: `apps/officer/menu.ts`, grouped by module; landing pages `/modules/<module>` with counts from `reports/modules.py`; settings tabs by module); code per module in `features/`; shared UI in `shared/` (`api/client.ts`, generated `api/schema.d.ts`, `auth/Can.tsx`, `components/`, `files/`, `i18n/format.ts`, `map/`). Strings in `locales/{bn,en}/<namespace>.json`, both always. After an API change: `make api-types`.

### Make targets
`up`, `ports`, `e2e-ports`, `migrate`, `makemigrations`, `seed`, `seed-dev-users`, `lint`, `fmt`, `test-be`, `test-fe`, `e2e`, `ci`, `api-types`, `setup-dev`, `nidmock-up`, `simulate-application` and `simulate-days` (**write to the dev database**). Scheduled jobs: 21 beat entries in `config/settings/base.py` (from every minute to nightly).

### Tests
Backend: `backend/apps/<app>/tests/` (+ `backend/conftest.py`, which turns off automatic issuance, rejection letters and notification subscribers unless a test is marked). Frontend: `*.test.tsx` beside the code. Browser: `frontend/e2e/` (read its README).
Targeted: `docker compose exec backend python -m pytest <paths> -q -p no:cacheprovider`. `make ci` is the gate (about 16–18 min, 8 pytest workers, full speed on mains); it does not run e2e. After changing permissions, roles, routes, models or choices: `make docs-gen` (`make ci` checks the generated doc sections, X1.5).

### Known traps
- Production (`docker-compose.prod.yml`) passes settings one by one: a new setting the backend reads must be added there (`scripts/check_prod_env.py` fails `make ci` otherwise). On a server set `COMPOSE_PROJECT_NAME`: the file's default is `dscc-prod`. The VM cannot reach its own public address (test with `curl --resolve`).
- One pytest session at a time. Tell review and audit subagents not to run tests.
- **The backend suite is order-dependent (found 2026-12-06).** The whole suite gave `28 failed, 3353 passed, 11 errors`; every failing file **passes in isolation**. The failures are in `apps/person` (16), `apps/iam` (12) and `apps/workflow` (1) — shared state leaking between the apps. **Do not trust a red result until the leak is found** (bisect with `-p no:randomly`), and **never edit a source file while a suite runs**: `apps/reports` was edited mid-run on 2026-12-06 and its result had to be thrown away. This is X9.1's first task.
- **The e2e suite is thin**: 30 spec files, but 19 hold a single test. The deep chains (the manufacturer's committee stage, the driving exam's fail/retake/pass, a case filed by QR, the licensing engine's committees) have **no** coverage. The homepage (H1) is the exception — 11 specs.
- Which checks to run: `AGENTS.md` §10a (documents only → `make hygiene` + link check; reuse green results; `make ci` once; e2e only when the app or test setup changed).
- Do not commit while tests run: temporary `backend/.coverage.*` files were once committed (now ignored).
- `make e2e` is one spec at a time and writes to the dev database; it needs `COUNTERSIGN_SAME_OFFICER_ALLOWED` on locally (never on a server). Sign-up routes allow 60 an hour per address (`OTP_MAX_PER_IP_PER_HOUR` does not raise this), so space full runs out.
- Restart `worker` and `beat` after changing rules, jobs or subscribers.
- `EMAIL_MODE=gmail` sends real mail; use `mailpit` for tests. The daily e-mail cap (`EMAIL_MAX_PER_DAY`, 400) applies to Mailpit too: after many test runs in a day, mail stays queued until 00:01 and `notifications.spec.ts` fails.
- `.tools/`, the git hook and running containers keep absolute paths (this bit us after a folder rename; fixed 30 Nov). If the checkout folder is renamed: `make up` from the new folder, and rebuild `.tools/` (move it away, then `make setup-dev`).
- Never edit a committed migration without asking (hard rule 12).
- **Demo data (X10.4):** `seed_demo` (`core/demo_data/`, compose profile `demo`, `make demo-seed`); demo mobiles `013000…` are never texted while `ALLOW_DEMO_SEED` is on; citizen accounts are made by an on-commit task before the seed reaches them.
- **Help assistants (X10.5, split in X14, ADR-X102/X103):** `apps/assistant` — `CitizenEngine` and `OfficerEngine` (`engine.py`) behind `Engine` (`reply.py`), banks `data/qa_{bn,en}.json` (same ids, answers hold placeholders, never typed values), `matcher.py`. Citizen: `POST /assistant/citizen/message/` (visitor = public only; own records via `intents_citizen.py`; `identifiers.py` + `guard.py` refuse anything about anybody else). Officer: `POST /assistant/officer/message/` (`assistant.use`; `lookups.py` uses each page's permission and scope and writes `assistant.lookup` audit rows). `AssistantLog` never keeps officer text. `GET /assistant/unanswered/` (`assistant.view_log`). Widget `frontend/src/features/assistant`; homepage `homepage/js/assistant.js`. Add a question: MANUALS.md §22.
- **UI styles (X12.1, ADR-X104):** `classic | nothi | poth` as `<html data-ui>`; palettes in `shared/theme/tokens.css`, element rules in `shared/style/ui-styles.css` (keyed on `data-slot`, never matches classic), fonts per style in `shared/style/fonts/`. Shown: `?ui=` (tab) > the user's `iam_user.ui_style` > `UI_STYLE_DEFAULT` (settings group *appearance*, public `GET /core/appearance/`). `make e2e-style STYLE=…`. Layouts are still classic (X12.3 on).
- **Starter data (X9.2):** `core/management/commands/seed_starter.py` loads the demo data set through the real workflow (`make seed-starter`; dev only; ADR-X80).
- **Next step (X9.4):** `apps/citizen/next_actions.next_action(app)` is the only place that says what happens next (list, tracker, dashboard, officer panel, e-mails); API field `next_step`. A new `ApplicationState` needs a row in `STATE_MAP` (a test fails otherwise).
- **Citizen accounts (X9.3):** officer page `/citizen-accounts`, backend `apps/citizen/account_admin*.py`, routes `/api/v1/iam/citizen-accounts/`. Keycloak first, DB second, undo on failure (ADR-X78); the realm needs `editUsernameAllowed=true` (`make kc-config` on an existing server). Audience `ACCOUNT_HOLDER` for its four events.
- Do not pass a `migrations/` folder to `ruff format`: the exclude does not apply to explicit paths.
- An app that sorts before `iam` must not depend on a `licensing` migration: reversing `iam` past 0019 then fails (X4.1). Only a fresh test database shows it (`--create-db`); a reused one may have lost the Committee organisation. A migration changed before its commit also leaves reused test databases stale: run once with `--create-db`.
- Older documents can claim more than the code does: check `docs/reports/DISCOVERY-1-state.md` and `DISCOVERY-2-code.md` (30 Nov 2026), then the code.
- **One branch, `master`** (2026-12-07): `puku` was fast-forwarded into `master` and deleted (tag `pre-review`); ADR-X45 is reversed. Handoff entries below that say `puku` are history.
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
### 2026-12-13 01:00 — account unknown — X12.5 done: poth officer screens
- State: done (ADR-X108). `features/poth/`: `PothDashboard` (`StatRow` = `kpiItems`, `TransitLine` from `GET /reports/pipeline/?service=`, `MyTasks`, `ZoneLines`), `PothInbox` + `TaskPane` (split view, `?selected=&view=&type=&step=&q=&page=`, keys J K A R in `shortcuts.ts` press the bar's `data-action` buttons), `FacetShell` + `useFacetCounts` (one `page_size=1` request per choice) on vehicles, owners, drivers, licences. `DecisionPanel` buttons carry `data-action`. Backend: read-only task filters `step`, `state=OPEN`, `due_on`.
- Last commit: see `git log` (Refs: X12.5).
- Changed: `frontend/src/features/{poth,approvals,dashboard,vehicles,person,licences}`, `shared/components/DataTable.tsx` (`hiddenColumns`), `ui-styles.css`, locales, `e2e/style/poth-process.spec.ts`, `e2e/workflow-helpers.ts` (`reachFinalApproval`), `backend/apps/{workflow/approval_views.py,reports/dashboard.py,reports/views.py}`.
- Next: `/subphase X12.6` (citizen portal and homepage in nothi and poth, Sonnet). Owed: independent ★ reviews of X12.2, X12.5 (end of X12) and X14.
- Open questions: none.
- Traps: "all" in the poth inbox means `state=OPEN`, never the history; a facet writes the page's own filter state (never its own query); hidden columns apply only under poth; Playwright poth specs run only with `E2E_STYLE=poth` and one at a time; the keyboard spec can hang a whole `make e2e-style` run for 10 min if the shared e2e officer has stale state, so rerun it alone first (`docker compose --profile e2e run --rm -e E2E_STYLE=poth e2e e2e/style/poth-process.spec.ts`). Never pgrep `make ci` from a monitor (it matches itself).

### 2026-12-12 23:59 — account unknown — X12.4 done: nothi officer screens
- State: done (ADR-X107). Nothi branches on `useUiStyle()` in `DashboardPage` (`Ledger`, `MyDesk`, `ZoneBars`, `InkBars`, `lib/lede.ts`, `lib/kpiItems.ts` shared with `KpiRow`), `TaskReviewPage`, `ApplicationDetailPage` (`features/nothi/FileView.tsx`: `FileHead`, `FileFolder`, `NoteSheet`, `DecisionBox`; `stepOf.ts`), `LicenceAppReviewPage` (file head), and `FilterSentence` on vehicles, owners/drivers (`PersonListPage`) and licences. Frontend only.
- Last commit: see `git log` (Refs: X12.4).
- Changed: `frontend/src/features/{nothi,dashboard,approvals,applications,licenceApps,licences,person,vehicles}`, `shared/charts/tokens.ts` (`--chart-main`), `shared/components/PlateBadge.tsx`, `ui-styles.css`, locales, `e2e/style/nothi-process.spec.ts`.
- Next: `/subphase X12.5` (poth officer screens, ★, Opus suggested; in-session `phase-reviewer`). Owed: independent ★ review of X12.2 (end of X12) and of X14.
- Open questions: none.
- Traps: nothi components never own an action (wrap the page's own panel or state). The approving button reads "স্বাক্ষর করে পাঠান" in nothi only (the nothi e2e uses that name). The file view opens on the inspection tab when the step has an inspection gate.

### 2026-12-12 23:30 — account unknown — X12.3 done: shells for nothi and poth
- State: done (ADR-X106). `OfficerLayout` / `CitizenLayout` are wrappers: classic code unchanged (moved into `Classic…Layout`), `NothiOfficerLayout`, `PothOfficerLayout`, `CitizenShell`. One menu: `shared/layout/officerShell.ts` `useOfficerGroups`. `ShellDrawer` (sheet), `OfficerNav`, palette `pages` prop, `shared/i18n/banglaCalendar.ts`. Frontend only.
- Last commit: see `git log` (Refs: X12.3).
- Changed: `frontend/src/shared/layout/*`, `shared/auth/UserMenu.tsx` (`compact`), `GlobalSearch.tsx`, `ui-styles.css` (shell hooks), locales `common`, `e2e/style/shell.spec.ts`, `e2e/helpers.ts`.
- Next: `/subphase X12.4` (done since). Owed: independent ★ review of X12.2 (end of X12) and of X14.
- Open questions: none.
- Traps: never build a second menu per style; the new frames have two `navigation` landmarks (use `.first()` in e2e). A drawer's opener must be the `SheetTrigger` or focus is not returned. Locale strings must not name the city (`{{cityShort}}`).

### 2026-12-12 20:00 — account unknown — X12.2 done: the appearance editor
- State: done (ADR-X105). `core_appearance_theme` (draft / published / archived; only differences from the built-in look are stored), `core/theme_tokens.py` (token rules, 14 contrast pairs, CSS writer), `theme_services/selectors/views`, public `GET /public/appearance.css` (ETag, `no-cache`), editor `/settings/appearance` (`features/appearance`). Permissions `appearance.manage` (action) and `appearance.publish`. `make check-theme` (in `make ci`) keeps the server's built-in values equal to `tokens.css`.
- Last commit: see `git log` (Refs: X12.2).
- Changed: `backend/apps/core/theme_*.py`, `models.py`, migration 0019, `iam/registry.py`, `frontend/src/features/appearance/`, `shared/style/fonts/loaders.ts` (replaces per-style font modules), `tokens.css` (`--font-size-base`), three `index.html`, `scripts/check_theme_defaults.py`, `Makefile`.
- Next: `/subphase X12.3` (shells for nothi and poth). Owed: independent ★ review of X12.2 at the end of X12, and of X14.
- Open questions: none.
- Traps: a new token needs a `TokenDef`, a default per style in `DEFAULTS` and `tokens.css` (the check fails otherwise). `muted`/`ink`/`accent` are held against `bg`, `soft` and `surface`: a mid-grey page background is refused. Tests that publish need a readable page colour.

### 2026-12-12 07:30 — account unknown — X12.1 done: style framework
- State: done. `classic | nothi | poth` (ADR-X104): `data-ui` on `<html>`, token blocks in `tokens.css`, element rules in `shared/style/ui-styles.css`, fonts per style (dynamic import), Appearance settings, public `GET /core/appearance/`, `iam_user.ui_style` via `/iam/me/preferences/`. `make ci` green (3909 / 894), `make e2e` 81, `make e2e-style` classic / nothi / poth.
- Last commit: see `git log` (Refs: X12.1).
- Changed: `core/appearance.py`, settings registry, `iam` (model, migration 0024, serializers, views, services), `frontend/src/shared/style/`, `tokens.css`, base components (`data-slot`), `Makefile` (`e2e-style`), three `index.html`.
- Next: `/subphase X12.2` (★ Appearance editor, writes CSS everyone loads). Owed: independent ★ review of X14.
- Open questions: none.
- Traps: `iam.services` must import `core.appearance` inside the function (import cycle through DRF authentication). A new font package needs `npm install` in the frontend container. The citizen e2e needs an empty `storageState`, else the officer's SSO signs it in.

### 2026-12-11 22:40 — account unknown — X14 done: two assistants
- State: done. Citizen and officer assistants are separate endpoints and engines (ADR-X103). `make ci` green (backend 3897 / 4 skipped / 93.73 %, frontend 877, build); `make e2e` 79 passed.
- Last commit: `afe0a43` feat(assistant) (Refs: X14).
- Changed: `apps/assistant` (`identifiers.py`, `guard.py`, `lookups.py`, two engines), shared selectors in `fleet` and `workflow`, widget, homepage, docs. No migration.
- Next: `/subphase X12.1` (started in the same session at the human's word). Owed: the independent ★ review of X14 in a fresh session (`Refs: X14 review`).
- Open questions: none.
- Traps: do not edit any file while `make ci` runs (pre-commit counts a change during a hook as a failure). `mypy` once read `Manufacturer.models` as the module after new imports; `fleet/models.py` now imports `OneToOneField` by name.

### 2026-12-11 21:15 — account unknown — X10.7 tooling built; live checks pending
- State: in progress. `make sms-preflight`, `SMS_ONLY_TO`, `docs/SMS_TEST_CHECKLIST.md`, three fixes (CHANGELOG `[X10.7]`). `make ci` green (3863 / 876); `make e2e` 78 passed, `licensing.spec.ts` fixed and re-run alone (green).
- Last commit: see `git log` (Refs: X10.7).
- Next: the human types the key into `.env` (with `SMS_PROVIDER=sendmysms`, `SMS_ONLY_TO=<own mobile>`), `docker compose up -d`, `make sms-preflight`, then the 8 checks; record in `docs/reports/sms-live-test.md`, tick X10.7, close X10.
- Open questions: should the two Bangla SMS (set-password link, contact-changed notice) become English? Judge on a phone.
- Traps: `make e2e` now refuses a stack that is not on `SMS_PROVIDER=mock` (put `mock` back and `up -d` first). The dev stack was on the mock with no key on 2026-12-11.

### 2026-12-10 01:30 — account unknown — progress made visible (docs only)
- State: documents only. `STATUS.md` has a new "Progress at a glance" table (web: Revision X 38/38 + X10 6/7; mobile: 7/16 built, M2.1 gate open); `mobileapp/STATUS.md` has "What works today"; the stale "mobile not started (0/16)" row is corrected; `TODO.md` carries one progress line.
- Last commit: see `git log` (the commit after `aece7cb`). Checked: `make mobile-check` green (107 tests). The VM still runs `b38798a`.
- Next: `/subphase X10.7` (web) or `/m-subphase M2.1` (finish its gate, then M2.2).
- Traps: the mobile app is in `mobileapp/` on `master`; `origin/mobileapp` (one docs commit saying "build on branch mobileapp") was deliberately not merged.

### 2026-12-10 00:50 — account unknown — X10.5 checked against its prompt and completed
- State: done. The three gaps are built (contact link on the fallback, homepage FAQ chat `homepage/js/assistant.js`, officer screen *Assistant questions*). **`make ci` green as one command** (backend 3851 / 4 skipped / 93.74 %, frontend 876, build) and **`make e2e` 79 passed**.
- Last commit: see `git log` (Refs: X10.5). Changed: `engine.py` fallback, `features/assistant` (page, link handling), homepage files, `.pre-commit-config.yaml` (the human's PNG exempt from the 2 MB hook), docs.
- Next: `/subphase X10.7` (Sonnet). The human: X10.5 manual tests, the X10.6 manual tests on the VM.
- Traps: dev database: the four sample garages were set to capacity 200 so the e2e specs find a free place (the specs drain places on repeat runs). The human's staged `docs/images/erickshaw.png` and `docs/prompts/X10.4-demo-seed-profile.md` stay uncommitted.

### 2026-12-09 06:10 — account unknown — X10.6 done and deployed
- **Live (demonstration):** `https://spectrumbd.net/erickshaw/` on the VM, folder `/opt/dscc`, Docker project `dscc-erickshaw`; facts and commands in `DEPLOY.md` (top). The human asked the AI to deploy (ADR-X101) and set the keys on the server themselves.
- **Done:** guide, `infra/vm/`, `scripts/vm/`, `make up-rehearsal` / `e2e-prefix`; production bugs fixed (above all `PUBLIC_BASE_URL` never reached the backend). `make ci`, `make e2e` green.
- **Open:** X10.6 manual tests in `TODO.md`; VM backups and boot unit not installed; next X10.7.
- **Left alone:** the human's staged `docs/prompts/X10.4-demo-seed-profile.md` and `docs/images/erickshaw.png`. Throwaway volumes `dscc-rehearsal_*`, `dscc-seedtest_*` are kept (the human's choice).

### 2026-12-09 21:00 — account unknown — X10.5 done
- State: X10.5 done and committed. Backend 3848 passed (93.74 %), frontend 872 passed, build ok, lint/migrations/docs/homepage checks ok; `make hygiene` fails only on the human's staged `docs/images/erickshaw.png` (6 MB, limit 2 MB), so `make ci` as one command could not pass: its other gates were run one by one. `make e2e`: 7 specs fail with "no licensed garage with a free place" (dev DB garages full: 14 of 15 at capacity), the assistant, shell, rbac and homepage specs pass.
- Last commit: see `git log` (Refs: X10.5).
- Changed: new app `backend/apps/assistant` (migration `0001_assistant_log`), permission `assistant.view_log` (162 permissions), settings `ASSISTANT_*`, widget in both layouts (5 rem bottom room so the button never covers the footer), ADR-X102, MANUALS §22, CHANGELOG `[X10.5]`.
- Next: `/subphase X10.7` (Sonnet); the human first decides about the PNG and the full dev garages.
- Traps: the matcher reads the banks and synonym files in `apps/assistant/data/`: a new question needs both languages and a sample (MANUALS §22); a typed fee in an answer fails a test. The human's staged `docs/images/erickshaw.png` and `docs/prompts/X10.4-demo-seed-profile.md` stay uncommitted.

### 2026-12-09 04:45 — account unknown — X10.4 done; X10.6 started
- State: X10.4 done (`make ci` 3694 / 860, 93.67 %; `make e2e` 76). X10.5 skipped by the human. X10.6 in progress, **uncommitted** (STATUS "In progress"), its tests not run.
- Last commit: 07df831 docs(audit): X10.3 block A6
- Changed: `seed_demo` (`apps/core/demo_data/`), `seed_org_admins`, compose profile `demo`, ADR-X97/X98, heavy make targets at full speed.
- Next: `/subphase X10.6` (scratch drafts of the backend fixes and the rehearsal are outside git; rewrite from STATUS if gone).
- Open questions: whether to commit the human's edit of the X10.4 prompt; whether the VM facts will be pasted by the human (the AI does not log in).
- Traps: throwaway volumes `dscc-seedtest_*` still exist (ask before removing). Prod `docker-compose.prod.yml` is standalone, not an override. The X10.4 tests do not run on-commit tasks.

### 2026-12-09 — account unknown — X10.3 done (block A6 finished)
- State: done. `make migrate && make seed` nothing new; `make ci` green (backend 3681 passed, 4 skipped, coverage 93.61 %; frontend 860; build ok) on `6c39a58`; `make e2e` 76 passed, then 76 passed again (0 skipped, 0 flaky). Tag `x10.3-audited`.
- Last commit: `6c39a58` test(e2e): X10.3 A6 — workflow 1, online application to handover
- Changed: docs only — `docs/reports/audit-X10.3.md` (A6 runs, remaining risk), `frontend/e2e/workflows/README.md`, TODO, STATUS, CHANGELOG.
- Next: `/subphase X10.4` (Sonnet). The human: manual walk of workflows 1, 6, 8, 9 (X10.3 §9).
- Open questions: none.
- Traps: the human's `docs/prompts/X10.4-demo-seed-profile.md` (counts raised: 40 owners, 40 drivers, 80 chassis, 40 vehicles) and `docs/images/erickshaw.png` stay uncommitted and untouched; X10.4 should read the edited prompt.

### 2026-12-09 — account unknown — X10.3 block A6 in progress (workflow specs)
- State: 12 of the 13 workflows have green specs, each run alone (map: `frontend/e2e/workflows/README.md`). New: `workflows/registration-services.spec.ts` (3), `workflows/homepage-to-application.spec.ts` (13). Extended: `driving-exam` (4, 8: licence case + reversal reopens), `manufacturer` (7: quota increase decided, second model approved), `garage` (9: charging licence, suspension hides it), `notifications` (10: SMS log). `make ci` / `make e2e` not run for A6 yet.
- Uncommitted on purpose: `frontend/e2e/citizen-apply.spec.ts` step 11 (workflow 1: book → issue → Blue Book and card PDF → handover code → COLLECTED) is red: the dev database has no card signatory (`CARD_NO_SIGNATORY`). Set one in Settings (card signatory), re-run `docker compose --profile e2e run --rm e2e npx playwright test e2e/citizen-apply.spec.ts --retries=0`, then commit it.
- Dev data: the fresh walk's MANUFACTURER committee retired and MLA-2026-000002's open round cancelled (the human chose this); dev setting `COUNTERSIGN_SAME_OFFICER_ALLOWED` is on.
- Next: `/subphase X10.3` (Opus) to resume A6: workflow 1 → `make migrate && make seed` → `make ci` → `make e2e` twice → manual walk of workflows 1, 6, 8, 9 → report A6 section, CHANGELOG, tag `x10.3-audited`, `/handoff`.
- Traps: the human's `docs/prompts/X10.4-demo-seed-profile.md` and `docs/images/erickshaw.png` stay uncommitted and untouched.

### 2026-12-09 02:20 — account unknown — X10.3 fixes of blocks A2–A5, super admin models page
- State: every high and medium finding of blocks A1–A5 is fixed and committed; `make ci` green (backend 3681 passed, 4 skipped, coverage 93.61 %; frontend 860). `make e2e` not run (block A6); `homepage.spec.ts` 11 passed alone; `make nginx-test` ok.
- Last commits: `85e2c94` (A2), `f987fe1` (super admin opens `/officer/manufacturer/models`: the act-as header now also goes to `/manufacturing/portal/`), `5077b97` (A3–A5).
- Changed: licence fees must stand at issue/renewal (`licence_apps.assert_fees_stand`, flag `APP_FEE_REVERSED`); per-NID CHARGING counted and the garage ticks decide; places count only with a live licence; learner permit counts under DRIVING; garage licences carry the ward; revenue report states; `sms-test`; prod `/assets/` fallback; front-proxy doc uses the HTTPS ports.
- Next: `/subphase X10.3` block A6 (Opus): the 13 workflow specs in `frontend/e2e/workflows/`, `make e2e` twice, the browser walk, tag `x10.3-audited`.
- Traps: `docs/prompts/X10.4-demo-seed-profile.md` (the human's edit) and `docs/images/erickshaw.png` are still uncommitted; a full `make ci` takes about 30 minutes on this laptop now (3681 tests).

### 2026-12-08 21:20 — account unknown — X10.3 block A1 (audit of X0–X2)
- State: block A1 done and committed, except X0 and the browser exit checks. `make ci` green (3660 passed, 4 skipped, coverage 94 %; frontend 857). `make e2e` not run.
- Last commit: `8bffb41` fix(app): X10.3 audit block A1
- Changed: NID refused in any API search query; counter-money scope and unique receipt number; garage licence at approval and issue; buyer-NID claim needs a verified link; hub told of licence changes, one count per thing; Blue Book refresh; SMS prefix from the city code. ADR-X94–X96.
- Next: `/subphase X10.3` (block A2, X3). Report: `docs/reports/audit-X10.3.md`.
- Open questions: do paper receipt books restart each year (ADR-X96)?
- Traps: `.env` still sets `SMS_SENDER_PREFIX=DSCC`; `docs/prompts/X10.4-demo-seed-profile.md` (the human's edit) and `docs/images/erickshaw.png` are uncommitted; a numeric search text of 10, 13 or 17 digits is refused on every list.

### 2026-12-08 03:59 — account unknown — X10.2 (ports from `.env`, mock NID portal on 8030)
- State: done and committed. `make ci` green (backend 3590 passed, 4 skipped, coverage 93.59 %; frontend 843 passed; build ok); `make e2e` 74 passed; `make e2e-ports` 35 passed; nidmock 37 passed.
- Last commit: `dee1cb6` feat(infra): ports from .env and the mock NID portal on its own port
- Changed: addresses built from the port variables (empty line in `.env` = localhost + port); `make ports`, `make e2e-ports`, `scripts/check_ports.py` in `compose-check`; nidmock published on `NIDMOCK_PORT`, served at `/`, new UI; ADR-X83; DEPLOY §20.
- Next: `/subphase X10.3` (audit blocks A1–A6, one session each). The X10.1 ★ independent review is still owed at the end of phase X10.
- Open questions: none.
- Traps: a literal `localhost:<port>` in code now fails `make ci` (mark a fallback "default port"); an existing `.env` may hold old address lines that win over the ports (`make ports` warns; the human's has `PUBLIC_BASE_URL`); `docs/images/erickshaw.png` and `logo.png` are untracked, the human's, for X10.8.

### 2026-12-08 03:00 — account unknown — X10.1 ★ (roles, zones, menus, RBAC tests)
- State: done and committed. `make ci` green (backend 3590 passed / 4 skipped, coverage 93.59 %, frontend 843, build); e2e `rbac-custom-role` and `rbac` green.
- Last commit: `39144f2` docs: X10, X10.8 and X11 prompts… (before the X10.1 commit)
- Changed: Reviewer `verification_officer` merged into `officer` (migrations `iam/0022`, `iam/0023`, `workflow/0020`, `notify/0007`, reversible via audit-row ledgers); role default zones; role editor (organisation, search, deactivate, admin roles locked to the super admin); `HomeGate`; `iam/role_matrix.py` + generated RBAC.md sections; police API root closed; copy-from bug fixed; ADR-X82; MANUALS §2A. The human kept ADR-R-022.
- Next: `/subphase X10.2`. At the end of phase X10: the independent ★ review of X10.1 (fresh session).
- Open questions: none.
- Traps: tests that need "a role without right X" must not use `officer` any more (it holds the reviewer's rights): use `licence_verification_officer`. An existing server needs `make migrate`, then `seed_roles --add-missing`, `seed_policies`, `seed_templates`. Format and mypy-check new test files before `make ci` (hygiene and lint stop the gate).

### 2026-12-08 00:51 — account unknown — audit of Phase X9 (tag `phase-X9-audited`)
- State: done. `make ci` green (backend 3541 passed / 4 skipped, coverage 93.59 %, frontend 831, build); e2e not re-run (no browser code changed).
- Last commit: `fb00746` docs: Phase X9 audit report (before this handoff)
- Changed: audit report `docs/reports/audit-phase-X9.md`; a test that prod/base never read `SIGNUP_MAX_PER_IP_PER_HOUR` from the environment; ADR-X81; stale counters fixed; follow-ups in TODO.md "New from the X9 audit". No product bugs found.
- Next: `/catchup`. Revision X is 36/36; open work is the follow-ups above and the human's manual tests (X9.1-X9.4). Optionally regenerate `docs/reports/SYSTEM_INVENTORY.md`.
- Open questions: none.
- Traps: `make ci` hygiene fails (and the whole gate stops) when ruff-format changes a file: format new test files before running it. `.env` needs `SIGNUP_MAX_PER_IP_PER_HOUR=300` (dev only) before repeat e2e runs.

### 2026-12-07 — account unknown — X9.2 (also: X9.3 independent review fixes, X9.4 gap closing)
- State: X9.2 done (self-review); `make ci` result in STATUS. X9.3 reviewed independently (fixes `494ac11`); X9.4 gaps closed (`69c0296`).
- Last commit: see `git log` (Refs: X9.2)
- Changed: `core/management/commands/seed_starter.py` (`make seed-starter`, compose profile `starter`; idempotent, dev only; ADR-X80), `MANUALS.md` §21 (seven roles), README/ABOUT/DEPLOY, `.gitignore` (`*.local.txt`).
- Phase X9 closed 2026-12-08 (`2325b88`, tags `phase-X9`, `revision-X`; `make ci` green, `make e2e` 69 passed twice).
- Next: `/audit-phase X9` in a fresh session; the human's manual tests (TODO.md). `.env` has `SIGNUP_MAX_PER_IP_PER_HOUR=60`: set 300 (dev only) before repeat e2e runs.
- Traps: a garage cannot be created by hand, so the seed uses the licensed demo garages (5); chassis numbers are stored normalised (look them up with `fleet.services.normalise_serial`); a model has 2 or 4 seats; the committee has no members until a user holding the seat permission is seated.

### 2026-12-07 — account unknown — X9.4
- State: done (self-review). `make ci` result in STATUS.
- Last commit: see `git log` (Refs: X9.4)
- Changed: `citizen/next_actions.py` (one next-action function, ADR-X79), tracker `progress` and `waiting_for`, `GET /citizen/actions/`, citizen box/card/tracker, officer waiting panel.
- Next: X9.2 (`docs/prompts/X9.2-starter-data-manuals-docs.md`), then the phase: `/phase-done X9`.
- Traps: the new field is `next_step`; `next_action` stays the old `{bn, en}` sentence.

### 2026-12-07 — account unknown — X9.3
- State: done (independent ★ review pending; X9.1 review also pending). Tests: see CHANGELOG [X9.3].
- Last commit: see `git log` (Refs: X9.3)
- Next: X9.4 (`docs/prompts/X9.4-citizen-status-next-steps.md`). Run `make kc-config` on any existing Keycloak; local `.env` needs `SIGNUP_MAX_PER_IP_PER_HOUR=300` for repeat e2e runs.

### 2026-12-07 — XR-6 done: the XR pass is closed (tag `xr-reviewed`)
- State: done. `make ci` green (backend 3446 passed, coverage 93.67 %, frontend 820); `make e2e` 62 passed, 1 red (`licensing.spec.ts`, owner X9.1). Report `docs/reports/review-XR-6.md`.
- Changed: `infra/scripts/parallel-lint.sh` (no `pipefail`: dash), e2e helpers and five specs (`chooseCodeChannel`, `signInCounterOwner`, exam slots, QR route, licensing citizen step), docs.
- Next: `/clear`, then `/subphase X9.1` (Opus; first the licensing spec's citizen flow and the seed garages' places).
- Traps: the sign-up routes allow 60 requests an hour per address (do not run the full e2e more than twice an hour); about ten full runs fill the 60 places of the three seed garages (capacity of the sample garages was raised to 200 on the dev DB); never edit files while `make ci` runs (the hygiene hook fails). Standing rule: every heavy run uses the whole machine, through `make` or `full-speed.sh` (AGENTS.md §10a).

### 2026-12-07 — XR-5 done: H1 reviewed
- Done: review of the homepage and prefix work, `docs/reports/review-XR-5.md` (PASS WITH FIXES, 8 fixed).
- Changed: `ApplyChooserPage` (`?kind=`), `homepage/js/site.js` (track card), `infra/nginx/{test.sh,10-homepage-config.sh,dev.conf.template,nginx.prod.conf.template}`, `docker-compose.prod.yml` (`VITE_API_BASE`), `docs/DEPLOY_SPECTRUMBD.md` §4.
- Gotcha: after a checkout that replaces `homepage/`, the nginx bind mount goes stale (empty folder, `/` is 404): `docker compose up -d --force-recreate nginx`.
- Next: XR-6 (full `make ci` + `make e2e`, tag `xr-reviewed`).

### 2026-12-07 — account unknown (env unset) — XR-4 done: X8.1, X8.2 ★ reviewed, X8 audited
- State: done, PASS WITH FIXES; X8.2 ★ independent review done (`phase-reviewer`). Touched apps 729 passed; ruff, mypy clean on touched files. `make ci` runs in XR-6.
- Last commit: 91b1e41 fix(garage): review X7.1–X7.3 (the commit before this review)
- Changed: `notify/sms.py` (`_scrub`, alert clock + lock), `iam/otp.py` (issue under a per-contact lock), `notify/services.py` (no SMS message when off), `integrations/sms/__init__.py` + `config/settings/prod.py` (`SMS_ALLOW_MOCK`, https, provider name), `reports/services.py` (Bangla XLSX/CSV headings); reports `review-XR-4.md`, `audit-phase-X8.md`.
- Next: `/clear`, then `/subphase XR-5` (Sonnet; review H1).
- Open questions: register `SMS_ENABLED_<EVENT>` settings (84, or one list)? See the report's Deferred list.
- Traps: production now needs `SMS_ALLOW_MOCK=true` for the mock SMS (a demo install); a code in `is_otp` rows is erased after sending, so the SMS log cannot show it by design.

### 2026-12-07 03:41 — account unknown (env unset) — XR-2 done: X6.1 ★, X6.2, X6.3 reviewed
- State: done, PASS WITH FIXES; the X6.1 ★ independent review is done (`phase-reviewer`). Touched apps 1710 passed; driving vitest 11; lint clean.
- Last commit: cce1dcc test(driving): review XR-2 — regression tests, ADR-X77, the report
- Changed: 16 bugs fixed (counter entry atomic, driving age at create, retake booking/state, attempt lock, exam date, exam scope, translated outcome, legacy card validity `licensing/0009`); ADR-X77; `test_xr2_review.py` (17); RBAC section regenerated. Report `docs/reports/review-XR-2.md`.
- Next: `/clear`, then `/subphase XR-3` (Sonnet; review X7.1–X7.3).
- Open questions: none. Deferred items: TODO "New from XR-2" (QR for mapped cards, Blue Book, NID DOB mismatch, possible double SMS — check in XR-4).
- Traps: an under-age driving application is now refused at create — a test that needs the submit's refusal must correct the DOB after the creation. The migration-reverse case for `licensing` now goes back to `0007`.

### 2026-12-07 — account unknown (env unset) — XR-0 done: the test-suite leaks verified fixed
- State: done (documents only; `make hygiene` green). 831 tests passed (leak guards, iam, notify, person, reports).
- Changed: `docs/reports/review-XR-0.md` (new), `TODO.md`, `STATUS.md`, `CHANGELOG.md`. No code: the fixes were already in `4fd2ea5` and the X8.2 test file.
- Next: `/clear`, `/subphase XR-1` (Sonnet; review X5.5 and the X5 audit's four fixes).
- Traps: `apps/workflow` and the full suite were not re-run (XR-6 does `make ci`).

### 2026-12-07 02:39 — account unknown (env unset) — XR housekeeping: back to master, XR / X9.3 / X9.4 planned
- State: done (documents only; `make hygiene` green, relative links checked).
- Last commit: `8e8cb54` docs: back to master; XR review, X9.3, X9.4 planned (`Refs: XR`).
- Changed: `puku` was fast-forwarded into `master` and deleted by the human (tag `pre-review`); `AGENTS.md` §8/§10, `CLAUDE.md`, the five commands, `STATUS.md`, `TODO.md` and this file now say `master`; ADR-X45 marked superseded. `X_PLAYBOOK.md` Part C has the XR row, X9.3 (#37) and X9.4 (#38), the new order (… X8.2 → XR-0…XR-6 → X9.1 → X9.3 → X9.4 → X9.2), X9.2 needs X9.4; Part D's X9 exit check extended; `X_PLAYBOOK_ADDITIONS.md` removed. `TODO.md` lists XR-0…XR-6, X9.3, X9.4. `/subphase`, `/where`, `/audit-phase` know XR-<n> (block n of `docs/prompts/XR-review-puku-work.md`), X9.3, X9.4; Revision X count is now /38.
- Next: `/clear`, `/catchup`, then `/subphase XR-0` (Sonnet; test-suite leaks #2 and #3, `docs/prompts/X9.1-PLAN.md` §6).
- Open questions: `.claude/settings.json` still allows `git push origin puku` and denies force-pushes to `puku` only by name (the generic `git push --force`/`-f` denials cover `master`); the human may want the allow rule changed to `git push origin master` — not edited here (it changes the agent's own permissions).
- Traps: older handoff entries, reports and prompts that say `puku` mean `master` now. XR blocks are not counted in the 38.

### 2026-12-06 04:00 — account unknown (env unset) — H1 and the Phase M pack committed and pushed; the suite is order-dependent
- State: **H1 committed** (`d0363c8`, `Refs: H1`, 50 files, 4263 insertions) and **pushed** to `origin/puku`, together with **X8.2** (`9ab4928`) and the **Phase M pack** (`790ea62`, `Refs: M`). The Phase M pack is **documentation only** — the officer app's fifteen documents, the eleven prompts under `mobileapp/docs/prompts/` and the four Kilo Code commands (`.kilo/commands/`) — because the Flutter project is created in M0.1 by the human, in Kilo Code, with the Flutter toolchain, `adb` and a phone. **No application code comes with it.**
- Last commit: `790ea62` (`docs(mobile): the Phase M pack`). The branch `puku` is pushed and in step with `origin/puku`.
- Changed: **the X9.1 prompt was rewritten** (`docs/prompts/X9.1-end-to-end.md`) so it can be handed to **another session or another model**: it now names the ten modules and the chain each spec must walk, the rules for the specs (one seeded user per spec, wait on the outcome, the Node-library constraint), the current state of both suites, and the order-dependence below as the **first** task.
- **The finding that matters: the backend suite is order-dependent.** The whole suite ran in Docker — `28 failed, 3353 passed, 4 skipped, 11 errors` in 1h28m. **Every failing file passes in isolation** (each was re-run alone and is green), so the failures are **shared state leaking between the apps**, not broken code: `apps/person/tests/test_x26_nid_limits.py` (10), `apps/person/tests/test_nid_check.py` (6), `apps/iam/tests/test_keycloak_admin.py` (1 failed + 11 errors) and `apps/workflow/tests/test_services.py` (1). **Until the leak is found and fixed, a red suite cannot be told apart from a real regression** — that is X9.1's first task, and the fix must be the **leak** (a fixture that is not cleaned up, a cache that is not reset, a setting written into the database and not restored), **not** a `beforeEach` that wipes the database, which would only mask it.
- **The e2e suite is thin**: 30 spec files, but **19 hold a single test**. The deep chains — the manufacturer's committee stage, the driving exam's fail/retake/pass, a case filed by QR, the licensing engine's appointments and committees — have **no** coverage at all. The homepage is the exception (11 specs).
- Docs: `TODO.md` (the "Findings of 2026-12-06" block, the Phase M block, the X9.1 rewrite note, the top summary), `CHANGELOG.md` (the `[M pack]` and `[Tests]` entries), `STATUS.md` (the `make ci` row, the next-to-do, the session log), `ABOUT.md` and `README.md` (the status paragraphs, the homepage and SMS rows), `CONTEXT_CLAUDE.md` (this entry and the two new traps), `docs/prompts/X9.1-end-to-end.md` (rewritten).
- Verified: the **11** homepage Playwright specs and the **3** two-ports specs pass **against the running stack** (after the commit); every route answers 200 and an unknown path answers 404; the four security headers and the CSP are present; the runtime `config.js` renders from the template; `ruff`, `ruff format` and `mypy` clean over 831 source files; `makemigrations --check` clean; the frontend **128 files / 812 tests** pass with the typecheck, ESLint and `format:check` clean; `make check-docs`, `make homepage-check` and `make compose-check` green; pre-commit `--all-files` green.
- Next: **fix the order-dependence**, then re-run `apps/reports` (it was edited — the mypy `UUID` fixes — **while** the suite was running, so its result is not valid). After that, X9.1's deep specs, one module at a time.
- Open questions: the **human's manual tests** (H1's look on a laptop and on a phone, the comparison with `rickshaw.gov.bd` — the reference site **could not be opened** from this environment; the language switch; the four cards while logged out; the sign-in tab; the prefix simulation); the **official logo and the emblem** for `homepage/assets/` (placeholders); the **X8.2 manual tests** and the **sendmysms.net credentials** the human types into `.env` (**never** into the chat); the deferred `/audit-phase X8`, X9.2 and the independent reviews (X8.2 ★ and X6.1 ★).
- Traps: **never edit a source file while a suite runs** — it invalidates the result (it happened on 2026-12-06 with `apps/reports`); Docker's file-bind-mounts track the **inode**, so replacing a file with the Write tool leaves the container holding the **old** copy — `docker compose up -d --no-deps --force-recreate <service>` is the fix; the backend's `/bin/sh` is **dash** and the frontend image has only busybox's shell, so a script that must run in both is POSIX `sh`; `docker compose exec` takes no `-v` (use `run --rm -T -v`); a bridge-network container cannot reach a port published on `127.0.0.1` — `--network host` can; **only one pytest process at a time**.

### 2026-12-06 02:10 — account unknown (env unset) — H1 built: the public homepage
- State: **H1 built** — the **public homepage** in `homepage/`: nine static pages (home, services, fees and rules, notices, FAQ, contact, address, sign in, 404), Bangla by default with an English switch, one shared shell built by `js/site.js`, the content in `homepage/content/*.json`, the fonts bundled, the icons inline SVG, **no framework, no build step, no third-party host**. ADR-X67 (static files, not an app), ADR-X68 (the configuration is generated at container start, never hand-edited), ADR-X69 (one set of files serves `/` and `/erickshaw/`). The X8 phase audit, X9.1, X9.2 and the independent X8.2 review stay **deferred** (the human's decision of 2026-12-05).
- Last commit: the X8.2 commit (`Refs: X8.2`) is the base; the H1 commit follows it (`Refs: H1`).
- Changed: the **citizen origin's root is now the homepage** — the old 302 `/` → `/citizen/` is gone, and `/`, `/index.html`, `/pages/`, `/css/`, `/js/`, `/assets/`, `/content/` and `/config.js` serve `homepage/` while `/citizen/`, `/api/`, `/static/` and the files keep their behaviour; the **runtime configuration** (`config.js`) is generated by `infra/nginx/10-homepage-config.sh` (envsubst → the `homepage-out` volume) from the six `HOME_*` variables; the **production image** copies the homepage and renders the configuration at start-up; the **`VITE_BASE_PATH`** build variable gives the apps their prefix (the Vite `base`, the router's `basename` and the OIDC redirect URIs — one source, so they cannot drift); the **local prefix simulation** (`infra/nginx/prefix-proxy.conf`, `make up-prefix`) and **`docs/DEPLOY_SPECTRUMBD.md`** (the front-proxy example, the 28 prefix settings, the Keycloak client table, the simulation and the **Blockers**).
- **Three bugs found and fixed before the commit:** (1) the homepage's locations would have **lost the security headers** — nginx's `add_header` in a `location` **replaces** the inherited ones, so the four headers now live in `infra/nginx/homepage_headers.conf` and are included in all eight homepage locations; (2) the generated `config.js` was written to `/etc/nginx/conf.d/` (the nginx **configuration** directory) by the image's own envsubst step — it is now written to the `homepage-out` volume by a `10-` entrypoint that runs **before** the image's `20-` step; (3) the two-ports e2e spec still expected the old redirect — updated for that one line, with a note.
- Docs: `CHANGELOG.md` (`[H1]`), `docs/DECISIONS.md` (ADR-X67/X68/X69), `docs/DEPLOY_SPECTRUMBD.md` (new), `.env.example` and `DEPLOY.md` (the `HOME_*` variables and `VITE_BASE_PATH`), `ABOUT.md`, `MANUALS.md` (how an administrator edits a notice, a fee or an FAQ answer), `docs/UI_GUIDE.md` (the theme tokens), `TODO.md`, `STATUS.md`, `CONTEXT_CLAUDE.md`.
- Verified: the link checker (`scripts/check_homepage_links.py`) — nine pages, 43 keys, the two key sets equal, every image has an `alt`, no secret-looking value; the **eleven** homepage Playwright tests and the **three** two-ports tests pass; the frontend **128 files / 812 tests** pass; the frontend **build** is green (`npm run build`, the `tsc` errors in the new spec fixed with `globalThis` — the e2e folder is compiled with the **Node** library, so the DOM names are not in scope); every route answers 200 and an unknown path answers 404; the four security headers and the CSP are present; the screenshots (desktop and 360 px) confirm the look.
- Next: the H1 commit (`Refs: H1`) and the push to `origin puku`. The **human's `make ci` and `make e2e`** are the gate.
- Open questions: the **human's manual tests** (the look on a laptop and on a phone, the comparison with `rickshaw.gov.bd` — the reference site **could not be opened** from this environment, so the layout follows the prompt's description; the language switch; the four cards while logged out; the sign-in tab; the prefix simulation); the **official logo and the emblem** for `homepage/assets/` (placeholders — the prompt puts the official files out of scope); the **X8.2 manual tests** and the **sendmysms.net credentials** the human types into `.env`; the deferred audit, X9.1, X9.2 and the independent reviews.
- Traps: nginx's `add_header` in a `location` **replaces** the inherited headers — the shared ones go in `infra/nginx/homepage_headers.conf` and are `include`d; the nginx image's own envsubst writes into `/etc/nginx/conf.d/` (the configuration directory), so the homepage's `config.js` needs its own entrypoint and its own volume; the homepage's links are **relative** on purpose (they must work at `/` and at `/erickshaw/`) — an absolute path in the markup breaks the prefix; `VITE_BASE_PATH` is **compiled into the bundle**, so a change of the prefix needs a **rebuild**, not a restart; the e2e folder is compiled with the **Node** library (`tsconfig.node.json` has no `dom`), so a spec must not name `window` or `document` — use `globalThis`; the `homepage/` files are **served read-only** in dev (a bind mount) — a change in the content needs no restart, but a change in `config.js` does; **only one pytest process at a time**.
