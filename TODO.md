# TODO.md — build tracker

Legend: `[ ]` not started · `[~]` in progress · `[x]` done · `[!]` blocked (say why). Detail, dependencies and "done when" checks for every sub-phase are in [`docs/WORKPLAN.md`](docs/WORKPLAN.md).

**Current sub-phase:** P2.1 — Person registry (Phase 1 complete, tagged `phase-1`)
**Milestone M1 (demo):** P0 → P5 + P6.1
**Phase 10 (GitHub Actions CI/CD)** is planned for later (start when the human decides); until then `make ci` is the local gate (ADR-029).

---

## Phase 0 — Foundation

### [x] P0.1 Repository & Docker stack
- [x] Monorepo folders per `docs/PROJECT_STRUCTURE.md`
- [x] `docker-compose.yml`: postgres-postgis, redis, minio, keycloak (+ its own db), mailpit, backend, worker, beat, frontend, nginx
- [x] `.env.example`, `Makefile`, `.editorconfig`, `.gitignore`, pre-commit config
- [x] Health checks for every service
- [x] Version pins recorded in `docs/DECISIONS.md` ADR-001

### [x] P0.2 Backend skeleton
- [x] Django project `config/` with `settings/{base,dev,test,prod}.py`
- [x] Empty apps: core, iam, geo, person, fleet, compliance, workflow, finance, ops, notify, reports, citizen
- [x] DRF, drf-spectacular (`/api/docs/`), django-filter, CORS, Celery wiring
- [x] `/api/v1/health/` (db, redis, s3, keycloak reachability)
- [x] pytest-django, factory_boy, ruff, mypy configured

### [x] P0.3 Frontend shell
- [x] Vite + React + TS; entry points: officer, citizen, field, verify
- [x] Tailwind + shadcn/ui; theme tokens (DSCC/Light/Dark) + footer switch
- [x] react-i18next with `bn` default, `en`; Bangla digit/date/money formatter
- [x] Officer layout (sidebar, top bar, language switch), Citizen layout, 404/403 pages
- [x] Vitest + Testing Library, ESLint, Prettier, Playwright scaffold

### [x] P0.4 Keycloak & authentication
- [x] Realm `dscc` export in `infra/keycloak/realm/realm-dscc.json` (clients: officer-portal, citizen-portal, field-app, backend-admin)
- [x] Staff: password policy + required TOTP; Citizen: email + one-time code (email OTP) flow — see ADR-013
- [x] Keycloak + Django send mail through Gmail SMTP (app password) when `EMAIL_MODE=gmail`; Mailpit in dev
- [x] Backend `KeycloakJWTAuthentication` (JWKS cache, audience, expiry) + user auto-link by `sub`
- [x] Frontend OIDC (Auth Code + PKCE), silent refresh, logout everywhere
- [x] Keycloak events → `iam_login_event`

### [x] P0.5 Quality gates (local CI)
- [x] Makefile quality targets: `wait-healthy`, `lint-be`, `lint-fe`, `check-migrations`, `test-be-ci`, `test-fe-ci`, `build-fe`, `compose-check`, `hygiene`, `build-images`, `audit` (report-only), and `make ci`
- [x] Strict targets: a gate fails when a container is down (no false green)
- [x] Coverage gates: backend `fail_under = 80` (94.9%), frontend `src/shared` 60% lines/statements (66.5%); never lowered
- [x] Gates proven: a temporary failing test turns `make ci` red, a skipped suite trips the coverage gate, a stopped service fails `wait-healthy`
- [x] GitHub Actions moved to Phase 10 (`docs/prompts/P10.1-github-actions-ci.md`, ADR-029); README "Repository settings" for protecting `master`

---

## Phase 1 — Core framework & masters

### [x] P1.1 Core framework
- [x] `BaseModel`, `MasterModel`, `BusinessRuleError` (+ `ConflictError`), error envelope; `core/0001` creates the Postgres extensions
- [x] `core_regulatory_rule` + `rules.get(code, on=date)` with cache; JSON schemas; `seed_rules` (`REG_VALIDITY_YEARS` as two versions)
- [x] `core_working_day` + `calendar.add_working_days()`; `seed_calendar` (6 fixed holidays, all flagged to verify)
- [x] `core_number_sequence` + `numbering.next_number()` (50-thread concurrency test)
- [x] `core_file` + MinIO storage + upload and presigned-URL endpoints (magic-byte type, size, sha256)
- [x] Audit middleware + `audit.record()`; PII redaction; Audit log page; `FileUpload` component; `make seed` runs `seed_all`
- Decision: `iam.User` is **not** moved onto `BaseModel` (it keeps `created_at`/`updated_at`); revisit only if P1.2 needs `created_by`.

### [x] P1.2 Identity & access (RBAC)
- [x] `iam_*` models (+ role rank); offices master (zone links in P1.3); `seed_permissions` from code registry (81 codes); `seed_roles` (11 system roles; `--reset-defaults`); `seed_offices`
- [x] User create / update / enable / disable / reset password / resend setup via the Keycloak Admin API (compensation on failure)
- [x] Custom role builder + permission matrix UI (copy-from, diff before save)
- [x] Role assignment with scope and validity dates (ending an assignment closes its period; nothing is deleted)
- [x] `HasPermission` (fail closed), `ScopedQuerySetMixin`, `scope_queryset`, `/api/v1/iam/me/` (permissions + scopes)
- [x] Frontend `useAccess`, `<Can>`, `RequirePermission`, permission-filtered menu; Users, Roles, Offices, Login history pages
- [x] E2E journey E2 (`e2e/rbac.spec.ts`)
- Decisions: `file.upload` added to the catalogue (not for `auditor`); `/me/` scopes are a list per code; offices list needs `page.settings`, writes `settings.geo_manage`; login events need `audit.view`; one migration `iam/0003_rbac_models`.

### [x] P1.3 Geo masters
- [x] `geo_op_zone` (4 zones, colours, area codes, quota), `geo_admin_zone`, `geo_ward` (75) with derived zone boundaries
- [x] Sample geography (`generate_sample_wards`, `seed_geo`, all marked SAMPLE) + `import_wards` / `import_admin_zones`; admin UI for zone colour (contrast check), quota and ward→zone mapping
- [x] Routes, restricted roads, slow areas (CRUD + GeoJSON endpoints); public `GET /public/zones/`
- [x] Office ↔ zone links; real OP_ZONE / WARD / OFFICE scope validation (registry, `iam` never imports `geo`); zone/ward pickers in the user-role form
- [x] `BaseMap`, `ZoneLayer`, `GeoJsonLayer`; Settings → Geography page (tabs); e2e journey `geo.spec.ts`
- Decisions: one Geography page with tabs; `iam_office` FKs by string reference; `geo_ward.admin_zone` nullable until DSCC gives the list; sample colours darkened to pass 4.5:1 (`#996600`, `#0B7A7A`); bbox `90.33,23.66,90.50,23.78`.

### [x] P1.4 Rules, fees & calendar admin
- [x] `finance_fee_type` (overlap constraint) + `seed_fees` (10 codes: Schedule II, FORM from 2026-11-03, 4 pending inactive) + `get_fee()` / `fee_for_registration` / `fee_for_renewal` lookup
- [x] Versioning engine (`core/versioning.py`): changes close the version in effect and open a new one; versions in effect are never edited; future ones can be edited/deleted; back-dating only for a super admin with a reason; dry run
- [x] Rule and fee change services (reference + reason, schema validation, audit); calendar services (past dates locked, CSV preview-then-commit); `/core/rules`, `/core/calendar`, `/finance/fee-types`, `/finance/fees/quote` APIs; `is_super_admin` on `/iam/me/`
- [x] Settings hub, Rules (schema-driven forms), NID-limit WARN/BLOCK card, Fees, Calendar (12 months, CSV wizard, working-days helper), shared change dialog with dry-run summary; e2e `settings.spec.ts`
- Decisions: a version that started today cannot be replaced today (switch back from tomorrow); CSV import goes through the existing upload (purpose IMPORT); one Settings hub with sub-pages; an override equal to the normal week removes the calendar exception.
- **Phase 1 complete** (P1.1–P1.4); tag `phase-1`.

---

## Phase 2 — Registry

### [ ] P2.1 Person registry
- [ ] `person_person` with NID encryption/hash/mask (10/13/17 digits); owner & driver profiles; driver_no generation; `MIN_DRIVER_AGE` rule
- [ ] Search (NID exact via hash, name trigram, mobile, owner_no, driver_no)
- [ ] NID verification modes (off/manual/api-mock) via `NidVerifier`
- [ ] Person documents upload

### [ ] P2.2 Vehicles & garages
- [ ] Manufacturers, approved models (capacity 2/4)
- [ ] `fleet_vehicle` (+ photos, `op_zone_id` for scoping), ownership history with exclusion constraint; permissions `vehicle.manage`, `settings.fleet_masters_manage`
- [ ] `geo_garage` (+ owner link), charging points, parking; vehicle↔garage assignment
- [ ] Driver assignment (shifts, exclusion constraints)

### [ ] P2.3 Assisted entry wizard (Officer "Add e-rickshaw")
- [ ] Steps: owner (find or create by NID) → vehicle → garage → driver(s) → documents → review
- [ ] Draft save/resume; duplicate chassis/motor/NID warnings inline
- [ ] Introduces `workflow_application`, `_document`, `_event` models; creates a SUBMITTED COUNTER application (approval engine in P3.2)

### [ ] P2.4 Profiles (360°)
- [ ] E-rickshaw profile (all fields in `docs/UI_GUIDE.md` §6)
- [ ] Owner profile (vehicles list, 5-limit meter, garages, drivers, dues)
- [ ] Driver profile (family status, licence, vehicles, history)
- [ ] Timeline component (ownership, assignment, inspections, payments, scans, status)
- [ ] Frozen profile payload contracts; global quick search; driver ID card issue + PDF (`core.pdf` with Bangla fonts)

---

## Phase 3 — Applications & approval

### [ ] P3.1 Citizen portal: apply & track
- [ ] Citizen email-OTP login, profile from NID (safe linking), "My e-rickshaws"
- [ ] Schedule I form (NEW, REGULARISE) reusing P2.3 services, document upload, declaration, form fee (mock pay until P4.2)
- [ ] Application tracking timeline (citizen-safe); withdraw

### [ ] P3.2 Approval engine
- [ ] `core.events` dispatcher + event log
- [ ] Policies & steps (ANY_ONE/ALL/MIN_N, parallel steps, gates), policy snapshot per application
- [ ] Tasks inbox, claim, approve/reject/return/clarify, escalate to higher authority (rank), reassign; citizen clarification reply + resubmission
- [ ] SLA timers (working days), amber/red, breach list
- [ ] Policy editor UI; seed default chains (`docs/RBAC.md` §5)

### [ ] P3.3 Fitness & inspection
- [ ] Checklist versions + items; inspection form (tablet friendly), photo evidence
- [ ] Certificate issue + Traffic countersign; certificate PDF
- [ ] Gates INSPECTION_PASSED + FITNESS_COUNTERSIGNED added to default policies; defect notice + re-inspection

### [ ] P3.4 Registration issuance
- [ ] On final approval: registration_no, plate serial, plate_no_bn/en, dates (12y), ownership row, annual cycle 1
- [ ] Signed QR token; plate artwork PDF (zone colour, white letters)
- [ ] Blue Book PDF (vehicle, owner, zone, garage + charging details)
- [ ] Annual cycle model + cycle 1; eligibility function; minimal public verify API; plate search

### [ ] P3.5 Limits, rejection & appeals
- [ ] Per-NID limit (WARN flag / BLOCK) incl. declared other-CC count; nightly over-limit scan
- [ ] Zone quota check with row lock
- [ ] Rejection letter (bn/en PDF) within 7 working days; refund decision task
- [ ] Appeals (10 working days); TRANSFER, DUPLICATE, CANCEL application types

### [ ] P3.6 Notifications
- [ ] Notify subscriber on `core.events`, audiences, templates bn/en, event rules UI, in-app bell
- [ ] Email via Gmail SMTP (Mailpit in dev) as the primary channel; SMS adapter kept optional (mock) via Celery; delivery log
- [ ] Events wired for every application/payment/registration status change

---

## Phase 4 — Revenue

### [ ] P4.1 Invoices & annual cycles
- [ ] Invoice generation from fee table (application stage FORM+REG, fitness, renewal, transfer/duplicate); invoice PDF with amount in words; arrears; due dates
- [ ] Annual cycle generator (beat), renewal invoices, OVERDUE marking, reminders (60/30/7 days); fitness expiry + economic-life jobs; `make simulate-days`

### [ ] P4.2 Payment channels
- [ ] `PaymentGateway` interface; Mock gateway (success/fail/timeout)
- [ ] Adapters: bKash, Nagad, Rocket, SSLCommerz (sandbox config), Bank/Counter manual entry with slip
- [ ] Idempotent callback/IPN handling, query-before-paid, poller, reversal; receipts PDF; replace all mock-pay paths

### [ ] P4.3 Finance operations
- [ ] Reconciliation upload & matching with channel presets; exception queue with maker/checker
- [ ] Refund decisions (two-person); counter day closing; collections (day/month/FY, channel, fee type, zone) + exports

---

## Phase 5 — Insight (demo milestone)

### [ ] P5.1 Status view & KPI layer
- [ ] `ops_field_scan` model + `record_scan()` (UI/API in P6.1)
- [ ] `rpt_vehicle_status` view (parity with Python eligibility), `rpt_kpi_daily` matview + refresh task
- [ ] Selectors + endpoints answering Q1–Q13 (`docs/BUSINESS_RULES.md` §8), drill-downs, trends, map summary; caching; benchmark

### [ ] P5.2 Admin dashboard
- [ ] KPI tiles with drill-down lists; zone cards; revenue, channel, pipeline charts; inbox; alerts
- [ ] Filters in URL (zone, ward, period, capacity); zone dashboards; activity feed; ECharts wrapper

### [ ] P5.3 Map view
- [ ] Leaflet + OSM; layers: zones, wards, garages, charging, parking, routes, restricted roads, slow areas
- [ ] Per-zone badges (registered / eligible / operating now); heat + recent scans layers; garage clusters; plate search; click-through

### [ ] P5.4 Reports
- [ ] Report registry + catalogue; async PDF (Bangla) / XLSX / CSV exports with expiry; saved (shared to roles) & scheduled reports (email link)

### [ ] P5.5 Demo data
- [ ] `seed_demo`: ~1,500 owners (some at 5, a few above), ~2,000 vehicles, drivers, garages, applications in all states, payments, scans
- [ ] Demo mode (`demo_tick` keeps operating-now live), presenter accounts, `demo-reset` / `demo-check`
- [ ] `docs/demo/DEMO_SCRIPT.md` (bn/en) passes end to end

---

## Phase 6 — Field operations & enforcement

### [ ] P6.1 Scan & verify (part of M1)
- [ ] Public verify page (`/verify/<token>`): plate, zone colour, status, masked owner
- [ ] Field PWA: camera QR scan + manual plate entry, result card, sighting with GPS, checkpoint mode, offline queue + offline signature check + zone snapshot
- [ ] Hardened public verify API; scan log page; out-of-zone alerts; `make dev-https` (mkcert) for phone testing

### [ ] P6.2 Enforcement
- [ ] Violations (Rule 19 list + road/zone rules; penalties configurable, none in Gazette), evidence with hash + view log, confirmation, cases, actions (warning/fine/suspend/seize/release/revoke fitness/cancel)
- [ ] Suspension with auto-reinstatement job; FINE invoices payable online; appeals with effect reversal; repeat offenders; citizen cases

### [ ] P6.3 Complaints & accidents
- [ ] Public complaint form with email code verification; routing (location → plate → HQ); SLA; public status page; convert to violation
- [ ] Accident register (Rule 18) linked to vehicles/drivers/cases; dashboard cards; reports

---

## Phase 7 — Production readiness

### [ ] P7.1 Security hardening
- [ ] Endpoint permission/scope coverage test; blocking audits, Trivy, ZAP; CSP + headers; prod settings; `check_prod_safety`
- [ ] DB roles + append-only grants; PII key rotation; log PII scan; optional ClamAV; retention jobs; privacy/terms + consent
- [ ] Threat model + pentest guide; `docs/SECURITY.md` §9 ticked with evidence
### [ ] P7.2 Performance
- [ ] Perf dataset (50k vehicles, 5M scans); monthly partitions (audit, events, scans); index work; N+1 assertions
- [ ] Gunicorn/Celery queues/PgBouncer; bundle budgets + Lighthouse CI; k6 baseline vs final results
### [ ] P7.3 Deployment & operations
- [ ] Prod/staging compose, prod images, secrets files, TLS (provided/Let's Encrypt), Keycloak prod mode
- [ ] Encrypted backups + WAL archiving + restore drill; monitoring/alerts; GlitchTip; release pipeline, deploy/rollback; runbooks; sizing guide
### [ ] P7.4 UAT, data migration, training & go-live
- [ ] Import framework (templates, validation, preview, commit, rollback, provenance, plate reservation)
- [ ] UAT plan + role scripts + sign-off; Bangla manuals + quick cards; in-app help; go-live + hypercare runbooks

## Phase 8 — AI assistant (later)
### [ ] P8.1 Tool catalogue & query understanding
- [ ] 27 read-only tools over report selectors (scope + PII guards); bilingual normaliser + lexicon; router hints; answer templates; coverage against `docs/ai/eval/questions_v1.yaml`
### [ ] P8.2 Local LLM runtime + Ask panel
- [ ] Ollama (profile `ai`), OpenAI-compatible client, Qwen 2.5 small first; orchestrator with template/llm/hybrid modes and guardrails; Ask drawer with sources, streaming, feedback
### [ ] P8.3 Evaluation & model choice
- [ ] `ai_eval` on 200 bn+en questions (400 prompts), dev/test split, metrics; compare Qwen 2.5 sizes, then Qwen 3.5 9B if needed; ADR-025 decision; nightly regression

## Phase 9 — Integrations (GPS optional; no EC/BRTA)
### [ ] P9.1 GPS (optional, flag `GPS_ENABLED`): device registry, ingestion (HTTP + optional Traccar gateway), partitioned points, live cache, simulator, "tracked" KPI
### [ ] P9.2 GPS (optional): geofence engine (out of zone, outside DSCC, restricted road, speeding), alerts, violation drafts (never auto-penalty), live map, track replay
### [ ] P9.3 NID ownership summary on Owner profile + counter check screen (DSCC records, no EC); signed file exchange with DNCC (hash + count only), API behind flags; EC and BRTA stay disabled

---

## Phase 10 — CI/CD with GitHub Actions (planned; start when the human decides)

### [ ] P10.1 GitHub Actions CI/CD
- [ ] `ci.yml`: `hygiene`, `backend`, `frontend`, `audit`, `images` jobs, each calling the Makefile targets of `make ci` (never different commands); third-party actions pinned to commit SHAs
- [ ] `e2e.yml`: nightly/on demand (Keycloak on Mailpit, `make seed-dev-users`, `make e2e`, artefacts); caching for the MinIO source build, Keycloak and Playwright images
- [ ] Dependabot, pull-request template (AGENTS.md §4 checklist), CI badge, `actionlint`

---

## Follow-ups (found during work, not yet scheduled)

- ~~P1.1 BaseModel for `iam.User`, extensions migration~~ done/decided in P1.1 (see above).
- **P7.1:** GDAL 3.6.2 in `python:3.14-slim-bookworm` triggers `gis.W001` (silenced in `base.py`); move to a newer base image or accept. Run `check --deploy` and gunicorn/`prod.txt` image (not exercised in P0.2).
- **Frontend env:** the `frontend` service gets only `VITE_*` variables (see `docker-compose.yml`); add any new `VITE_*` there and in `src/vite-env.d.ts`.
- **P1.2:** `<Can>` / route guards and menu filtering by `permission` (already on each `menu.ts` item); `/iam/me/` returns empty `permissions`/`scopes` until then. Role/permission checks replace the coarse `IsStaffUser`/`IsCitizenUser`.
- **P10.1:** CI must run the frontend gate in Node 22 (`npm ci`, `lint`, `format:check`, `typecheck`, `test`, `build`); e2e uses the Playwright image `mcr.microsoft.com/playwright:v1.65.1-noble` (large pull: cache it). pre-commit frontend hooks skip when the container is not running, so CI is the hard gate. ESLint is pinned at 9.x (jsx-a11y), TypeScript at 5.9 (typescript-eslint/openapi-typescript): revisit.
- **P10.1:** the e2e job needs Docker with **host networking** (Linux runner) and Keycloak/Mailpit on `EMAIL_MODE=mailpit`; `make e2e` needs `make seed-dev-users` first (dev users) and `KEYCLOAK_ADMIN_CLIENT_SECRET`/`DEV_SEED_PASSWORD` in the env. Backend tests run with `--ds=config.settings.test` forced (the container env `DJANGO_SETTINGS_MODULE=config.settings.dev` would otherwise win).
- **P1.2:** user administration creates Keycloak users through `apps/iam/keycloak_admin.py` (`create_user`, `set_required_actions`, `assign_realm_role` already exist). `iam_login_event` is filled by the beat task `iam.sync_login_events` (user agent is not available from Keycloak events). Assigning realm roles uses the user's own role mappings (backend-admin has no `view-realm`).
- **P1.2:** audit the auth paths: `KeycloakJWTAuthentication` logins and account-linking events are not in `core_audit_log` yet (the table and `audit.record` exist since P1.1).
- **P7.1:** production must set `KEYCLOAK_AUTOPROVISION_STAFF=false`, never run `seed_dev_users`, verify no user has `mfa-exempt-e2e`, replace the realm's `sslRequired=external`/HTTP redirect URIs with the HTTPS public URL, and review that a staff SSO session reused by the citizen client is refused (`account_type_mismatch`, covered by a test).
- **Gmail verification:** run `make kc-config` with `EMAIL_MODE=gmail` to send Keycloak's codes through Gmail (human verifies delivery; Keycloak is currently left on Mailpit).
- **P1.2:** `src/shared/api/schema.d.ts` is still a placeholder; P1.1 uses small hand-written types in `features/audit/types.ts` and `shared/files/`. Run `make api-types` and switch them over when RBAC endpoints arrive.
- **Keycloak realm file:** `infra/keycloak/realm/realm-dscc.json` is generated-style export JSON with explicit flow IDs for the two custom flows (client flow overrides need them); the builtin object IDs were stripped so it imports next to any other realm. Edit it carefully (validate with a throwaway import) and keep secrets/SMTP/users out of it.
- **P10.1:** the MinIO image build takes ~17 min cold; CI must cache it (BuildKit/gha cache) or publish a prebuilt image to a registry, otherwise every e2e run pays it. (The Keycloak realm import is already checked by `smoke-p0.4.sh`.) The Keycloak image (`infra/keycloak/Dockerfile`) downloads the provider JAR from Maven Central at build time.
- **P7.1/P7.3 (decide before P7.1):** MinIO upstream is archived (no security fixes). Accept the risk or move to a maintained S3-compatible store (new ADR).

## Open questions for DSCC

- [ ] Final ward → zone mapping and the 4 official colours (the project ships SAMPLE zones, wards, colours, admin zones, routes, roads and slow areas: see ADR-016)
- [ ] Zone quotas (Rule 3)
- [ ] Annual fitness: DSCC centre or partner workshops?
- [ ] Fees for duplicate plate/Blue Book, transfer, late renewal
- [ ] Refund policy (window, refundable fee codes)
- [ ] Merchant accounts per channel; Rocket integration route (direct or via SSLCommerz)
- [ ] Official copy of S.R.O. 392-Law/2026
- [ ] Data retention periods; hostnames, TLS certificates, backup storage, production SMTP; existing offline registration records for import
- **P1.1 follow-ups:** (a) `FILE_PURPOSE` access is staff-only upload; citizen uploads (P3.x) need a per-purpose rule. (b) Audit write-failure alerting and DB grants: P7.1. (c) Moveable 2026 holidays (Eid etc.) must be added by the human or via P1.4. (d) Audit list endpoint has no `ordering`/search params beyond the filters. (e) The dev DB holds one `minio-check.pdf` test file from verification.
- **P1.2 follow-ups (remaining):** (a) Citizen uploads need their own `file.upload` rule (P3.x). (b) Each E2 run leaves one disabled Django user and one custom role in the dev DB (assignments are history). (c) Keycloak stays; replacing it for development is the human's decision. (d) `validate_ids` and the zone/ward pickers: done in P1.3.
- **P1.2 follow-up fixes (done):** offices list readable with `page.users`; auth events audited (account provisioning, email linking, refused sign-ins once per account and reason per 10 min).
- **P1.3 follow-ups (remaining):** (a) Area-code immutability hook (`geo.services.register_area_code_check`) is wired but does nothing until P3.4. (b) Map tiles need internet (public OSM server, dev only; production needs its own tile provider, ADR-012). (c) The e2e leaves inactive test roads and audit rows in the dev DB (now hidden by default in the lists). (d) Admin zones have no boundaries yet.
- **P1.3 follow-up fixes (done):** layer lists hide inactive rows by default ("show inactive" switch, inactive chip) and the form has an Active switch; admin zones can be created, renamed and switched off (API + Geography tab, audited); the frontend image was rebuilt with `npm ci` against the new lockfile.
- **P1.4 follow-ups:** (a) The four undecided fees (`DUP_PLATE`, `DUP_BLUE_BOOK`, `TRANSFER`, `LATE_RENEWAL`) stay inactive until DSCC sets amounts; `RENEWAL_GRACE_DAYS`, refund rules and `REFUNDABLE_FEE_CODES` are also pending DSCC decisions (Settings → Rules). (b) `calendar.affected_deadlines()` returns an empty list until workflow deadlines exist (`TODO(P3)`). (c) Moveable 2026 holidays are still to be entered by a person (Settings → Calendar or CSV). (d) A rule/fee version that started today can only be changed from tomorrow; a wrong same-day entry needs a super admin back-dating. (e) Rule and fee names are stored in the database; changing seeded wording later needs an admin edit (seeds never overwrite). (f) Fee amounts are not yet used by anything (billing is Phase 4).
