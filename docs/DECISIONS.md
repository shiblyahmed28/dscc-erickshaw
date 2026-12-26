# DECISIONS.md — architecture decision records

Add a new ADR when you change or make a decision that affects more than one module. Format: context → decision → consequences. Never edit an accepted ADR; supersede it.

| ID | Title | Status |
| --- | --- | --- |
| ADR-001 | Stack and version pinning | Accepted |
| ADR-002 | Modular monolith | Accepted |
| ADR-003 | Keycloak authenticates, Django authorises | Accepted |
| ADR-004 | Apps as namespaces instead of Postgres schemas | Accepted |
| ADR-005 | Citizen login by mobile + SMS OTP in Keycloak | Superseded by ADR-013 |
| ADR-006 | Regulated values in data, not code | Accepted |
| ADR-007 | NID protection (encrypt + hash + last4) | Accepted; masking replaced by ADR-X01 |
| ADR-008 | Adapters with mock defaults for all external systems | Accepted |
| ADR-009 | Annual renewal cycle within 12-year registration | Accepted |
| ADR-010 | "Operating now" = observed scans until GPS | Accepted |
| ADR-011 | snake_case JSON and generated TS types | Accepted |
| ADR-012 | Leaflet + OSM; self-hosted tiles for production | Accepted |
| ADR-013 | Citizen login by email one-time code; mail sent through Gmail SMTP | Superseded by ADR-W-016 (login); mail through Gmail stays |
| ADR-014 | Audit write-failure policy | Accepted (P1.1) |
| ADR-015 | Calendar = default weekend rule + exception rows | Accepted (P1.1) |
| ADR-016 | Derived zone boundaries; sample geography policy | Accepted (P1.3) |
| ADR-017 | Versioned configuration (rules, fees, calendar) | Accepted (P1.4) |
| ADR-018 | Python 3.14 as the project runtime | Accepted (verified in P0.2) |
| ADR-024 | AI runtime (Ollama, OpenAI-compatible API) and model tags | To be written in P8.2 |
| ADR-025 | AI model and answer-mode decision from evaluation | To be written in P8.3 |
| ADR-026 | GPS optional; Traccar as protocol gateway | To be written in P9.1 |
| ADR-027 | GPS evidence is reviewable, never an automatic penalty | To be written in P9.2 |
| ADR-028 | Inter-CC exchange: shared exchange hash + signed files before API; no EC/BRTA | To be written in P9.3 |
| ADR-029 | CI is local until Phase 10; `make ci` is the single gate | Accepted |
| ADR-030 | Registration issuance is atomic; PDFs and the QR images are made after commit | Accepted |
| ADR-031 | Limits and quota are checked under row locks in a fixed order; appeals need a strictly higher rank | Accepted |
| ADR-032 | Production stack is one Compose file on a single origin; first admin by `bootstrap_admin` | Accepted |
| ADR-R-001 | Revision R plan: execution order and source of truth | Accepted (R0.1) |
| ADR-R-002 | 4 colour zones as operating zones, 10 administrative zones shown with a tick box | Accepted (R0.1; built in R1.1) |
| ADR-R-003 | Areas master and structured addresses | Accepted (R0.1; built in R1.2–R1.3) |
| ADR-R-004 | QR codes show information only to logged-in staff; the public verify page is retired | Accepted (R0.1; built in R2.2) |
| ADR-R-005 | Police role with all-zone view and full NID shown without a reason prompt | Accepted (R0.1; built in R2.2); masking replaced by ADR-X01 |
| ADR-R-006 | Chassis master and manual-entry flag | Accepted (R0.1; built in R3.1–R3.2) |
| ADR-R-007 | Mock NID portal as a separate service with synthetic data | Accepted (R0.1; built in R3.3); the 999 rule replaced by ADR-X02 |
| ADR-R-008 | VAT and Tax engine | Accepted (R0.1; built in R4.1) |
| ADR-R-009 | Mushak-6.3 as a separate PDF with an unbroken serial | Accepted (R0.1; built in R4.2) |
| ADR-R-010 | Configurable registration number: 2-digit ward + 5-digit global serial | Accepted (R0.1; built in R5.1) |
| ADR-R-011 | DSCC licence plate and registration card layouts, Bangla only | Accepted (R0.1; built in R5.2–R5.3) |
| ADR-R-012 | Owner information change application | Accepted (R0.1; built in R6.1) |
| ADR-R-013 | Ward boundaries traced from the zone-map PDF; geo tracing libraries are dev-only | Accepted (R1.1) |
| ADR-R-014 | Areas: derived effective colour zone, batch rollback by deactivation, openpyxl for Excel | Accepted (R1.2) |
| ADR-R-015 | Chassis master: normalised unique numbers, status lock, delete only while AVAILABLE, rollback deletes | Accepted (R3.1) |
| ADR-R-016 | Chassis selection in applications: seats include the driver, reserve at submit, server-side fill, approver decision | Accepted (R3.2) |
| ADR-R-020 | `admin` holds every permission; seeded administrators from `SEED_ADMIN_EMAILS` | Accepted (2026-11-24) |
| ADR-R-018 | VAT and Tax as built: versioned setting, snapshot on every line, one calculation for quotes and invoices | Accepted (R4.1) |
| ADR-R-017 | Mock NID portal as a separate service; the check stores field names only and is advisory | Accepted (R3.3) |
| ADR-W-001 | Organisations as the new tenancy axis: DSCC, Police, Treasury, Manufacturer, Citizen | Accepted (W0.2; built in W1.1) |
| ADR-W-002 | New registration workflow with automatic hand-offs and stage-based policies | Accepted (W0.2; built in W5.1) |
| ADR-W-003 | Payees and payment channels | Accepted (W0.2; built in W3.1) |
| ADR-W-004 | Request numbers | Accepted (W0.2; built in W5.1) |
| ADR-W-005 | Chassis approval by DSCC verification and CRO | Accepted (W0.2; built in W4.1–W4.2) |
| ADR-W-006 | Handover by one-time code | Accepted (W0.2; built in W7.2) |
| ADR-W-007 | Gazette forms as generated PDFs | Accepted (W0.2; built in W5.3, W6.2, W7.2) |
| ADR-W-008 | Master settings split by organisation | Accepted (W0.2; built in W1.2) |
| ADR-W-009 | Notification matrix and adapters | Accepted (W0.2; built in W2.2) |
| ADR-W-010 | Two portal ports | Accepted (W0.2; built in W1.3) |
| ADR-W-011 | Driver licence management | Accepted (W0.2; built in W9.2); changed by ADR-X05 |
| ADR-W-012 | Enforcement cases and accidents | Accepted (W0.2; built in W10.1–W10.2) |
| ADR-W-021 | Manufacturer portal: licence gate, organisation per manufacturer, capacities, drafts and submission | Accepted (W4.1) |
| ADR-W-022 | Chassis review: two steps on the chassis rows, not the application engine | Accepted (W4.2) |
| ADR-W-033 | Citizens sign in without an authenticator code: a `citizen` realm role on the one shared login flow | Accepted (FX2, D8) |
| ADR-W-032 | Issuance by zone source, the Form-3 plate, free first documents and the OTP handover | Accepted (W7.2) |
| ADR-W-031 | Registration fee deadline, straight-through re-check, garage change, appeal reopens the rejecting step, refund request on rejection | Accepted (W7.1) |
| ADR-W-030 | Fitness renewal: its own chain, window from the reminder setting, ends without a decision; police dashboard and map | Accepted (W6.3) |
| ADR-W-029 | Inspection: three ticks, countersign rules, re-inspection by Police setting, Form-4 with the five Gazette items | Accepted (W6.2) |
| ADR-W-028 | Police divisions, routing and inspection booking | Accepted (W6.1) |
| ADR-W-026 | Form-1: Bangla rule, education list, picture quality, signature, Schedule I PDF | Accepted (W5.3) |
| ADR-W-025 | The super administrator: guaranteed account, acts as a manufacturer and as a citizen | Accepted (2026-11-27) |
| ADR-W-024 | Buy Form: number on payment, the form-fee invoice, legacy paper forms, fee split | Accepted (W5.2) |
| ADR-W-023 | Application lifecycle on the existing engine: statuses, stage kinds, status history, checks, clock | Accepted (W5.1) |
| ADR-W-020 | Seats are passengers: 2 or 4 | Accepted (W4.1) |
| ADR-W-019 | Refunds, statement reconciliation, counter day and revenue from payments | Accepted (W3.2) |
| ADR-W-018 | Payees, the channel master and recording by the payee's operator | Accepted (W3.1) |
| ADR-W-017 | Notification matrix, SMS adapter and push placeholder as built | Accepted (W2.2) |
| ADR-W-015 | Versioned master settings, registry and per-group permissions as built | Accepted (W1.2) |
| ADR-W-014 | Organisation kinds on roles, the role mapping, delegation and the database trigger as built | Accepted (W1.1) |
| ADR-W-013 | Retirements and repo tidy before Revision W | Accepted (W0.2) |
| ADR-W-000 | Clean baseline before Revision W | Accepted (W0.1) |

**Revision X**

| ID | Title | Status |
| --- | --- | --- |
| ADR-X01 | No masking anywhere | Accepted (X0.3) |
| ADR-X02 | Invented but realistic sample data | Accepted (X0.3) |
| ADR-X03 | One shared licensing engine | Accepted (X0.3) |
| ADR-X04 | Per-NID limits with a national hub (mock) | Accepted (X0.3) |
| ADR-X05 | DSCC e-rickshaw driving licence, not BRTA; driver card retired | Accepted (X0.3) |
| ADR-X06 | The committee is an organisation | Accepted (X0.3) |
| ADR-X07 | No manual chassis or garage entry; the citizen chassis check is silent | Accepted (X0.3) |
| ADR-X08 | The driver is optional | Accepted (X0.3) |
| ADR-X09 | City identity is configuration | Accepted (X0.3) |
| ADR-X10 | Two Claude accounts, one repository as the memory | Accepted (X0.3) |
| ADR-X12 | No exceptions to no masking: public receipt page and new-driver NID too | Accepted (audit X0) |
| ADR-X13 | Backend tests use one worker per CPU thread | Accepted (2026-11-30) |
| ADR-X14 | All phases run on account A (changes ADR-X10) | Accepted (2026-11-30) |
| ADR-X15 | Run only the checks a change needs; no daily e-mail cap on Mailpit | Accepted (2026-12-01) |
| ADR-X16 | Throttle rates are environment settings | Accepted (X1.1) |
| ADR-X17 | NID tries have their own throttle; the citizen chassis search needs the whole number | Accepted (X1.1 review) |
| ADR-X18 | Garage places and the approval gate: the points the X1.2 prompt did not settle | Accepted (X1.2) |
| ADR-X19 | Enforcement money: fine versions, one-time invoices, reopening | Accepted (X1.3) |
| ADR-X20 | Two accounts of one person; either one does any work | Accepted |
| ADR-X21 | X1.4 loose ends: retired fee, REGULARISE, failure messages, test roles | Accepted (X1.4) |
| ADR-X22 | Documents generated from code; report access follows the lists | Accepted (X1.5) |
| ADR-X23 | Audit X1 decisions: counter receipts, garage moves, enforcement page | Accepted |
| ADR-X24 | No masking as built: sealed NIDs in stored JSON, secret list, what stays out | Accepted (X2.1) |
| ADR-X25 | Registration changes: driver optional, chassis and garage only picked, silent chassis claim | Accepted (X2.2) |
| ADR-X26 | Counter payments: the panel, the search, the officer's grants, the staff receipt rule | Accepted (X2.3) |
| ADR-X27 | The Blue Book: Bangla only, live sections refreshed in place after every change | Accepted (X2.4) |
| ADR-X28 | The city's identity is a setting: one reader, a number token, a public endpoint | Accepted (X2.5) |
| ADR-X29 | Per-NID limits for every kind through one service; a national hub that knows only hashes and counts | Accepted (X2.6) |
| ADR-X30 | A typed chassis is only for migrated vehicles: the staff vehicle-create API takes a picked chassis for every new vehicle | Accepted (X2 audit) |
| ADR-X31 | One licence record for every module (`licensing.Licence`); the manufacturer's typed licence is its mirror until X5 | Accepted (X3.1) |
| ADR-X32 | Licence applications run on the workflow engine with their own neutral states, fee first outside the chain, and a SYSTEM action that issues the licence | Accepted (X3.2) |
| ADR-X33 | Appointments and scored checklists live in `licensing`, beside the workflow engine: they do not move an application's state; templates are immutable versions and limits are read at signing | Accepted (X3.3) |
| ADR-X34 | Licence committees: a COMMITTEE workflow stage; seats need a committee role, which DSCC and Police users may also hold; the chair's decision acts at once; one active committee per purpose | Accepted (X3.4) |
| ADR-X35 | Modules: ten module codes on every permission, settings group and menu item; the shared licensing engine has its own menu group; the settings hub is for those who may change a setting | Accepted (X3.5) |
| ADR-X36 | Phase X3 audit: a licence signatory setting; withdraw instead of paying the licence fee; the auditor's read-only settings hub; "select all" leaves out master-settings rights | Accepted (X3 audit) |
| ADR-X37 | Cases and fines: one case per offence; the payer is fixed at filing; what an unpaid fine blocks; refunded fines are not billed again; case officers open driving licences | Accepted (X4.1) |
| ADR-X38 | The independent reviews of ★ sub-phases are done at the end of their phase, with the phase audit | Accepted (the human, 2026-12-03) |
| ADR-X39 | Accidents: vehicles, people and photos in their own rows; one chain of statuses; history follows the reader's rights; the inspector sees the vehicle without names | Accepted (X4.2) |
| ADR-X40 | Phase X4 audit: the paying driver's history makes the repeat fine; a fine stops printing only with the block on; narrower zone-officer rights | Accepted (the human and X4 audit) |
| ADR-X41 | The manufacturer licence application | Accepted (X5.1) |
| ADR-X42 | The manufacturer committee, the licence and the company login | Accepted (X5.2) |
| ADR-X43 | Company renewal, further models and larger quotas | Accepted (X5.3) |
| ADR-X44 | Chassis protection: quota, part numbers, sale code, silent check, freeze | Accepted (X5.4) |
| ADR-X45 | The single working branch is `puku`, not `master` | Superseded (the human, 2026-12-07: `puku` merged into `master` and deleted; work is on `master` again) |
| ADR-X46 | The manufacturer's production against quota, and the chassis ↔ registration list | Accepted (X5.5) |
| ADR-X47 | Every test run uses the whole machine (CPU, RAM and shared memory) | Accepted (the human, 2026-12-04) |
| ADR-X48 | The app containers stay without a CPU or memory limit (AGENTS.md §10a) | Accepted (the X5 audit, 2026-12-04) |
| ADR-X49 | The X5.5 reports belong to the DSCC and the manufacturers | Accepted (the X5 audit, 2026-12-04) |
| ADR-X50 | A production row shows the model's status beside the licence's | Accepted (the X5 audit, 2026-12-04) |
| ADR-X51 | `DRIVING_LICENCE` is the learner permit, and its fee comes after the submit | Accepted (X6.1, 2026-12-04) |
| ADR-X52 | The learner permit's note is the prompt's exact text, and the age comes from the register | Accepted (X6.1, 2026-12-04) |
| ADR-X53 | The driving exam comes after the learner permit, and a failed exam does not take the permit away | Accepted (X6.2, 2026-12-04) |
| ADR-X54 | The driving licence closes the learner permit, a disapproval keeps the permit, and the old driver card is retired for new work only | Accepted (X6.3, 2026-12-04) |
| ADR-X55 | The driver's minimum age is the `DL_MIN_AGE` setting, not the gazetted owner's age | Accepted (the X6 audit, 2026-12-04) |
| ADR-X56 | The garage application has its own chain, its own form and its own papers; the generic engine is tested on the types that still carry it | Accepted (X7.1, 2026-12-04) |
| ADR-X57 | A reverse migration deletes its own row with raw SQL, not with the ORM — the ORM's collector asks tables that the teardown has already dropped | Accepted (X7.1, 2026-12-04) |
| ADR-X58 | One garage application may issue two licences; the places are created with them, and the expiry is driven by the place's own last day | Accepted (X7.2, 2026-12-04) |
| ADR-X59 | A garage comes only from a licence; the picker needs a live licence, and the licence decides | Accepted (X7.3, 2026-12-04) |
| ADR-X60 | The revenue trend and the revenue summary read the same rows; the KPI view keeps its own numbers | Accepted (X8.1, 2026-12-04) |
| ADR-X61 | The reports count the licence applications; each chain's clock is read where that chain keeps it | Accepted (X8.1, 2026-12-04) |
| ADR-X62 | The thirteen reports are a catalogue of fixed specs; one export path serves both kinds of export | Accepted (X8.1, 2026-12-04) |
| ADR-X63 | One registry of column labels; the catalogue names the states the status filter narrows to | Accepted (X8.1 review, 2026-12-04) |
| ADR-X64 | A send answers with an outcome, not with an exception: the gateway's fault, a permanent fault and a retry are three different things | Accepted (X8.2, 2026-12-05) |
| ADR-X65 | Every event that sends an e-mail sends a short text too; the texts live in one place and the seed never overwrites an edited one | Accepted (X8.2, 2026-12-05) |
| ADR-X66 | The one-time code at registration comes by SMS or by e-mail, as the citizen chooses; a login code by SMS needs a Keycloak provider and is not built | Accepted (X8.2, 2026-12-05) |
| ADR-X67 | The public homepage is static files, not an app: no framework, no build step, no third-party host | Accepted (H1, 2026-12-05) |
| ADR-X68 | The homepage's configuration is generated at container start, never hand-edited | Accepted (H1, 2026-12-05) |
| ADR-X69 | One set of homepage files serves `/` and `/erickshaw/`: relative links, and the prefix is a build variable for the apps | Accepted (H1, 2026-12-05) |
| ADR-X70 | The order-dependent test suite is fixed before any new spec is written, and the fix is the leak, not a mask | Accepted (2026-12-06) |
| ADR-X71 | The fitness validity has one source: the Police setting, not the rule table | Accepted (2026-12-06) |
| ADR-X72 | A setting shows under the module that reads it | Accepted (2026-12-06) |
| ADR-X73 | A citizen link carries the `/citizen` prefix | Accepted (2026-12-06) |
| ADR-X74 | A citizen may appeal a rejected licence application from the portal | Accepted (2026-12-06) |
| ADR-X75 | A receipt's link carries the public page its QR opens | Accepted (2026-12-06) |
| ADR-X76 | A person's photo may come from their own application's document | Accepted (2026-12-06) |
| ADR-X77 | The driving age is checked at the creation as well as the submit; a sitting closes its booking; the exam date is bounded; a mapped old card keeps its own last day | Accepted (XR-2, 2026-12-07) |
| ADR-X-001 | The start-of-session command is `/catchup` (recorded in X0.2, before the `ADR-X01…` numbering) | Accepted (X0.2) |
| ADR-X120 | Six decisions of the backlog pass: e-mail checked at issue, typed-chassis vehicles voided, new status words, three rules kept | Accepted (2026-12-24) |
---

### ADR-001 Stack and version pinning
**Context:** Team uses React, Django, PostgreSQL. **Decision:** Python 3.12, Django 5.2 LTS, DRF, GeoDjango, Celery + Redis, PostgreSQL 16 + PostGIS 3, Keycloak 26, React + TypeScript + Vite, Tailwind + shadcn/ui, TanStack Query/Table, React Hook Form + Zod, react-i18next, Leaflet, Apache ECharts, WeasyPrint, MinIO. Exact versions pinned in P0.1 (lockfiles) and listed here. **Consequences:** upgrades are deliberate ADR updates.

_Pinned versions (P0.2, installed and tested on Python 3.14.10 in `python:3.14-slim-bookworm`, 2026-11-20):_ Django 5.2.19, djangorestframework 3.18.3, drf-spectacular 0.30.0, django-filter 26.2, django-cors-headers 4.9.0, psycopg[binary] 3.3.9, celery 5.7.0, redis 8.1.0, django-environ 0.14.0, django-storages 1.14.6, boto3 1.44.7, PyJWT 2.15.1, requests 2.34.2, python-json-logger 4.2.0, whitenoise 6.12.0 · dev: pytest 9.2.0, pytest-django 4.14.0, pytest-cov 7.1.0, factory-boy 3.3.3, time-machine 3.6.0, ruff 0.17.6, mypy 2.4.1, django-stubs 6.1.2, djangorestframework-stubs 3.18.2, django-extensions 4.1, ipython 9.18.1 · prod: gunicorn 27.0.1 (installed in the prod image only; not exercised yet) · system: GDAL 3.6.2 (Debian bookworm). **Frontend (P0.3, Node 22 `node:22-alpine`):** react 19.3.1, react-dom 19.3.1, vite 8.3.8, @vitejs/plugin-react 6.3.0, typescript 5.9.3, tailwindcss 4.3.5, radix-ui 1.8.1, react-router 8.5.2, i18next 27.2.2, react-i18next 18.0.3, @tanstack/react-query 5.108.1, @tanstack/react-table 9.3.1, react-hook-form 7.92.0, zod 4.6.7, @hookform/resolvers 7.0.7, lucide-react 1.77.0, sonner 2.0.8, vitest 5.1.1, jsdom 31.0.1, @testing-library/react 16.3.3, @playwright/test 1.65.1, eslint 9.39.5, typescript-eslint 8.73.0, eslint-plugin-jsx-a11y 6.10.2, eslint-plugin-react-hooks 7.1.1, prettier 3.10.1, @fontsource/hind-siliguri 5.3.0, openapi-typescript 7.13.0; **auth (P0.4):** oidc-client-ts 3.5.0, react-oidc-context 3.3.1; shadcn CLI 4.23.0 (components copied into `src/shared/components/ui/`). **Two deliberate non-latest pins:** TypeScript 5.9.3 (typescript-eslint 8.73 requires `<6.1`, openapi-typescript 7.13 requires `^5`; latest is 7.0.2) and ESLint 9.39.5 (eslint-plugin-jsx-a11y 6.10.2 supports ≤9; ESLint 9 is flagged "no longer supported" by npm: revisit when jsx-a11y supports 10). Tailwind v4 is CSS-first. @tanstack/react-table is the new v9 major (installed, first used in P2.x). WeasyPrint is not pinned yet (first used in P3.3; 70.0 has 3.14 wheels).

_Infrastructure images (P0.1, verified to exist 2026-11-20):_

| Service | Image / source |
| --- | --- |
| PostgreSQL + PostGIS | `postgis/postgis:16-3.4` |
| Keycloak database | `postgres:16-alpine` |
| Redis | `redis:7-alpine` |
| Keycloak | `quay.io/keycloak/keycloak:26.8.2`, built into `dscc/keycloak:26.8.2` with the email-OTP provider `io.github.mesutpiskin:keycloak-2fa-email-authenticator:26.7.2-KC26.8.2` (P0.4; SHA-1 verified against Maven Central at image build) |
| Mailpit | `axllent/mailpit:v1.34.0` |
| Nginx | `nginx:1.27-alpine` |
| curl (mail test) | `curlimages/curl:8.11.1` |
| MinIO server + `mc` | built from source, see below |

**MinIO exception (2026-11-20).** MinIO no longer distributes the community edition: `minio/minio` and `minio/mc` do not exist on Docker Hub, quay.io returns 401, `dl.min.io` returns 410, and the GitHub repository `minio/minio` is archived. Decision (project lead): build from the last tagged source releases in `infra/minio/Dockerfile` — server `RELEASE.2025-10-15T17-29-55Z`, client `RELEASE.2025-08-13T08-35-41Z`, Go `golang:1.25-alpine`, runtime `alpine:3.21`, local image `dscc/minio:RELEASE.2025-10-15T17-29-55Z`. Sources are pinned by tag **and verified against commit SHAs** (minio `9e49d5e7…f84a`, mc `7394ce0d…8096`) and the base images by digest, so the build is reproducible; Go caches use BuildKit cache mounts. **Consequences:** the first build takes ~15–20 minutes; the archived upstream receives no security fixes, so before production (P7.1/P7.3) we must either accept this risk, or switch to an actively maintained S3-compatible store (the app only uses the S3 API, so the swap is limited to infra and settings) — this needs its own ADR then.

### ADR-002 Modular monolith
**Decision:** one Django project, apps per module with enforced import direction (ARCHITECTURE.md §2). **Why:** small team, demo timeline, transactional integrity across registration/payment. **Consequence:** module boundaries kept clean so `telematics` or `reports` can be split later.

### ADR-003 Keycloak authenticates, Django authorises
**Decision:** Keycloak handles SSO, MFA, passwords, OTP; Django holds roles, permissions, scopes. User administration happens in the Officer Portal, which calls the Keycloak Admin API. **Why:** custom roles with page/action/field permissions and zone scope are domain data and must be audited with it. **Consequence:** Keycloak realm roles are not used for app permissions.

### ADR-004 Apps as namespaces instead of Postgres schemas
**Decision:** default Django table names `<app>_<model>`; no multiple Postgres schemas. **Why:** Django's multi-schema support is awkward; app prefixes give the same grouping.

### ADR-005 Citizen login by mobile + SMS OTP in Keycloak — *Superseded by ADR-013 (20 Nov 2026)*
**Decision:** citizen client uses a Keycloak authentication flow with phone-number username and an SMS OTP authenticator provider (community extension or a small custom SPI) whose SMS sender calls DSCC's SMS gateway; in dev the code goes to Mailpit/log. **Risk:** extension maintenance across Keycloak upgrades. **Fallback for the demo** if the provider is not ready: citizen login with email OTP or password + TOTP, same client, switchable without app changes.

### ADR-006 Regulated values in data
**Decision:** `core_regulatory_rule` + `finance_fee_type`, both effective-dated, each with a Gazette reference. **Why:** the Rules were amended three days after publication (S.R.O. 392); more changes are likely.

### ADR-007 NID protection
**Decision:** encrypt (AES-256-GCM, key from env/secret store), HMAC-SHA256 hash with pepper for equality search, keep last 4 digits; unmask by permission with audit. **Consequence:** no partial NID search beyond last 4; key rotation procedure in runbook.

**Implementation (P2.1):** stored blob = `key_id (1 byte) ‖ nonce (12) ‖ ciphertext ‖ GCM tag`. `PII_KEY_ID` (1–255) names the current key; `PII_OLD_KEYS="id:base64,…"` keeps older blobs readable, so rotation is: add the new key as current, keep the old one in `PII_OLD_KEYS`, re-encrypt in a data migration, then retire the old key. Changing `PII_HASH_PEPPER` invalidates every `nid_hash` (rehash needs the plain NIDs: do it together with re-encryption). NIDs are normalised to ASCII digits (10, 13 or 17) before hashing. `decrypt` is called only by the reveal service (reason of 10+ characters, `VIEW_SENSITIVE` audit without the number) and by the NID verification service. Lookup is `POST /person/persons/lookup/` so the NID never appears in a URL or access log; the search endpoint never matches a full NID. Production settings refuse to start without the keys; a per-test fixture fails any person test that leaves a plain NID in logs or audit rows.

### ADR-008 Adapters with mock defaults
**Decision:** `PaymentGateway`, `SmsSender`, `NidVerifier`, `InterCcRegistry` protocols; mock implementations are default outside production. **Why:** demo must run offline; credentials arrive late.

### ADR-009 Annual cycle within 12-year registration
**Context:** S.R.O. 392 made registration valid 12 years; Schedule II keeps an annual renewal fee; press reports describe yearly fitness check + renewal. **Decision:** one registration per vehicle for its life; 12 `compliance_annual_cycle` rows; cycle 1 covered by registration; cycles 2–12 need renewal fee + valid fitness. Eligibility requires no OVERDUE cycle.

### ADR-010 "Operating now" definition
**Decision:** until GPS exists, "operating now" = distinct vehicles observed by field/checkpoint scans in the last 2 hours (configurable), always labelled "observed". **Why:** a registration database cannot prove a vehicle is on the road.

### ADR-011 API format
**Decision:** snake_case JSON end to end; TS types generated from OpenAPI (`openapi-typescript`), no hand-written API types.

### ADR-012 Maps
**Decision:** Leaflet with OpenStreetMap data. Public OSM tile servers are for development only (usage policy); production uses a self-hosted tile server or a commercial OSM tile provider configured by `VITE_MAP_TILE_URL`. P5.3 adds `leaflet.markercluster` (garage clusters) and `leaflet.heat` (heat layer), pinned and wrapped in small React components; the map's legend reminds users that production needs its own tile server. Layer endpoints take `bbox` and `zoom` (server-side simplification, 5-minute cache per scope).

### ADR-013 Citizen login by email one-time code; mail through Gmail SMTP
**Context:** DSCC decided (20 Nov 2026) that one-time codes go by email, sent from Gmail, instead of SMS. **Decision:** citizens log in with their email address and a 6-digit code emailed by Keycloak (Keycloak has no built-in email OTP; use the Apache-2.0 community provider `io.github.mesutpiskin:keycloak-2fa-email-authenticator` from Maven Central, with Keycloak pinned to the version that provider build targets; fallback `for-keycloak/email-otp-authenticator`; a custom SPI only with approval — details in P0.4). Staff keep password + TOTP. Keycloak realm SMTP and Django email both send through `smtp.gmail.com:587` (STARTTLS) using a dedicated Gmail/Workspace account with 2-Step Verification and an app password, selected with `EMAIL_MODE=gmail`; dev uses Mailpit. **Consequences:** `iam_user.email` is required for citizens, phone optional; owners without email apply at a counter (assisted channel); Gmail daily sending caps make it a demo/pilot choice — revisit before go-live (P7.3). SMS stays as an optional notification adapter, not used for login.

**Amended in P0.4 (2026-11-20):**
- **Provider:** `io.github.mesutpiskin:keycloak-2fa-email-authenticator:26.7.2-KC26.8.2` (Apache-2.0), the newest build, which targets exactly our Keycloak 26.8.2, so no re-pin was needed. The JAR is downloaded in `infra/keycloak/Dockerfile` and its SHA-1 is checked against Maven Central's `.sha1` (build fails on mismatch). The fallback provider and a custom SPI were not needed.
- **Passwordless works:** the provider ships three authenticators; the citizen flow uses **`email-authenticator-no-enrollment`** ("Email OTP (No Enrollment)", valid for every user with an email) after Keycloak's built-in **Username Form**: flow `dscc-citizen-email-otp` (Cookie → Username Form → Email OTP; code 6 digits, TTL 300 s, 3 attempts, resend cooldown 60 s). Verified in a real browser: no password field, code mail with a Bangla subject in Mailpit, redirect with an authorization code. Keycloak's own "invalid user" message at the Username Form still tells whether an address is known (accepted; the public sign-up endpoint itself answers identically either way).
- **Mail:** the provider sends through the realm SMTP (`emailProviderType=KEYCLOAK`); `keycloak-config` sets Mailpit or Gmail from `EMAIL_MODE`. The code mail subject is "<realm name> — আপনার লগইন কোড": the provider passes only the realm name to the subject, so the code itself is in the body (with validity in minutes via our email-theme templates).
- **Staff flow** `dscc-staff-browser`: Cookie → Username/Password → OTP. The OTP form is required unless the user holds the realm role **`mfa-exempt-e2e`**, which exists only so that automated e2e tests can sign in without a phone. It is assigned only by `seed_dev_users` (DEBUG only); **P7.1 must verify that no production user holds it** (docs/SECURITY.md §9).
- **Keycloak 26.8 Admin API audience check:** service-account tokens need the `kc-admin-api` client scope (assigned to `backend-admin`); the role set stays minimal (`manage-users`, `view-users`, `query-users`, `view-events`), so realm roles are resolved through the user's own role mappings, not `view-realm`.
- **User profile:** `firstName`/`lastName` are optional in the realm user profile (citizens give one name; names live in Django); otherwise Keycloak forces a "Verify profile" step after the code.

### ADR-014 Audit write-failure policy
**Context:** an audit row records who changed what; losing it silently is a compliance gap, but an audit outage must not stop officers working in production. **Decision:** `audit.record()` writes inside a savepoint, so a failed audit insert never poisons the surrounding transaction. The setting `AUDIT_RAISE_ON_FAILURE` decides what happens next: `True` re-raises (default when `DEBUG`, forced in tests, so a missing audit row is a failing test); `False` logs the failure (without PII) and carries on. Production sets `False` until P7.1, where alerting on audit-write failures is added. PII fields (`AUDIT_REDACT_FIELDS`, NID, mobile, addresses) are replaced by `<redacted>` recursively before storing; the client IP is the proxy-appended hop (`TRUSTED_PROXY_COUNT`), not the first `X-Forwarded-For` entry. **Consequences:** every write path calls `audit.record`; the model is append-only (the ORM refuses update/delete; DB grants follow in P7.1).

### ADR-015 Calendar = default weekend rule + exception rows
**Context:** statutory deadlines are in working days (Rule 4(3), 4(6), 4(7)). **Decision:** `core_working_day` stores exceptions only. A date without a row is working unless it is Friday or Saturday (`WEEKEND_DAYS = {4, 5}`); a row sets `is_working_day` true or false (holiday or special working day). `add_working_days(start, n)` counts working days after `start` (for `n = 0` it returns `start` if working, otherwise the next working day). Holidays come from `fixtures/holidays_2026.json` through `seed_calendar`; every entry is flagged `verify` and its note gets "[to verify]" until a human checks it against the official notification. Moveable holidays (Eid, Buddha Purnima, etc.) are not invented: they are added by the administrator (P1.4) or via `seed_calendar --file`. **Consequences:** no yearly pre-population of weekends; each year is cached separately and invalidated on save.

### ADR-016 Derived zone boundaries; sample geography policy
**Context:** the official ward shapes, the ward→zone mapping, zone names/colours and quotas are not available yet (open questions for DSCC), but plates, maps, scopes and reports need geography now. **Decision:** (1) an operating zone's boundary is **derived** — the union of its active wards (`ST_Union`), recomputed by the service whenever a ward moves, changes shape or active state — and is never edited directly, so zone and ward maps cannot disagree; wards move to a zone only through the audited bulk `assign_wards`. (2) The project ships **clearly marked SAMPLE geography** instead of invented-as-official data: a schematic outline split deterministically into 75 contiguous wards, 4 zones with sample names/colours, sample admin zones, routes, restricted roads and slow areas, each with `boundary_source=SAMPLE` and a visible badge; `import_wards` / `import_admin_zones` and the Settings screens replace them without changing ids, so references survive. (3) A zone colour must keep white plate text at ≥ 4.5:1 (WCAG AA) and must not equal a status colour; sample colours that failed (`#E09A00`, `#0F9A9A`) were darkened (`#996600`, `#0B7A7A`) rather than relaxing the rule. (4) Geometry is SRID 4326, Multi* only, valid, and inside `GEO_DSCC_BBOX`. (5) Scope ids (OP_ZONE, WARD, OFFICE) are validated through a registry that `geo` and `iam` fill at start-up, so `iam` never imports `geo`. **Consequences:** every SAMPLE item must be replaced by DSCC data before go-live (listed in the P1.3 report and the open questions); the ward count 75 is a named constant; area codes become immutable once registrations use them (hook wired, enforced from P3.4).

### ADR-017 Versioned configuration (rules, fees, calendar)
**Context:** fees, limits, validity periods and deadlines come from the Gazette and DSCC decisions and change over time; every registration, invoice and deadline was decided under the value in force then. **Decision:** (1) Regulatory rules and fee types are **effective-dated versions** that never overlap (database exclusion constraints on `(code, daterange)`). (2) A version **in effect is never edited**: a change "from a date" closes the version in effect on that date (`effective_to = date`) and inserts the new version until the next scheduled one; a version that started today cannot be replaced the same day. (3) Versions that have not started yet may be edited or deleted (deleting reopens the previous one). (4) **Back-dating** (a start date in the past) is allowed only for a super administrator with a reason and is flagged in the plan and the audit row. (5) Every change needs a Gazette/approval **reference** and a **reason**, and is audited (`CONFIG_CHANGE`, before/after, plan). (6) Changes go through one engine (`core/versioning.py`) used by rules and fees, with a pure **dry run** that tells the user what would change before anything is saved. (7) The working calendar stores only exceptions; **past dates are locked** (deadlines already computed must not shift) except for a super administrator with a reason; an override equal to the normal week is stored as no exception. (8) The fee codes are a fixed enum; the four fees DSCC has not decided seed **inactive** at 0 and cannot be billed until activated by a dated change. **Consequences:** reports and decisions can always be reproduced with the value of their date; a wrong entry in effect is corrected by a new version (or a super-admin back-dated one), never by overwriting; the dry run returns an empty "open deadlines" list until the approval workflow exists (`TODO(P3)`).

### ADR-018 Python 3.14 as the project runtime
**Context:** ADR-001, `AGENTS.md` §6 and the prompts specify Python 3.12. On 2026-11-20 the project lead decided to build on Python 3.14.7, the default on the development machine. **Decision:** the backend targets Python 3.14 (Docker base image, ruff `target-version`, mypy `python_version`, CI interpreter). **Consequences:** at P0.2 every pinned dependency (Django 5.2 LTS, psycopg, GDAL/GeoDjango bindings, WeasyPrint, Celery, django-stubs, PyJWT, etc.) must be verified to install and pass tests on 3.14; any that do not are reported before choosing a workaround or falling back to 3.13/3.12 (which would supersede this ADR). **Verified in P0.2:** every pinned package installs and the backend test suite passes on Python 3.14.10; `AGENTS.md` §6 and the README now say 3.14. Known caveat: Debian bookworm ships GDAL 3.6.2, so Django check `gis.W001` is silenced (revisit in P7.1 or move to a newer base image).

### ADR-029 CI is local until Phase 10; `make ci` is the single gate
**Context:** the original plan put GitHub Actions in P0.5. On 2026-11-20 the project lead decided not to implement CI on GitHub in Phase 0 and to add it later as **Phase 10 (P10.1)**. **Decision:** P0.5 delivers the local gate `make ci` (stack health, hygiene incl. gitleaks and Compose validation, lint and type-check, migration check, backend tests with an 80% coverage gate, frontend tests with a 60% `src/shared` gate, production build) built from small Makefile targets (`wait-healthy`, `hygiene`, `lint-be`, `lint-fe`, `check-migrations`, `test-be-ci`, `test-fe-ci`, `build-fe`, `build-images`, `audit`, `compose-check`). The CI targets exec strictly (they fail when a container is down). Workflows, Dependabot, the PR template and the badge move to P10.1, which must call only these targets, pin third-party actions to a commit SHA and never lower a gate. **Consequences:** until Phase 10 nothing is verified remotely, so `make ci` must be green before every commit; branch protection for `master` (block force pushes and deletion) is documented in the README and set by the human.

### ADR-030 Registration issuance is atomic; PDFs are made after commit
**Context:** approving an application must produce one consistent legal record (number, plate serial, dates, QR, Blue Book snapshot, annual cycle) without ever leaving a half-issued registration, while PDF rendering (WeasyPrint, object store) can fail or be slow. Layering: `fleet` sits below `compliance` and `workflow`, so the orchestration cannot live in `fleet`.
**Decision:** `workflow/issuance.py` issues in **one transaction** (locks application, vehicle and zone; the number sequences roll back with it; idempotent by `application.registration_id`). It runs from the asynchronous `application.approved` subscriber; failure leaves the application APPROVED, emits `issuance.failed` and offers "Retry issuance". PDFs (plate, sheet, Blue Book, certificate back-fill) run in a second step on `registration.issued`; their failure never rolls the registration back and `regenerate` rebuilds them from the stored snapshot. Eligibility and the public verify API live in `compliance` (it may import `fleet`); fleet profiles receive the registration/fitness/eligibility blocks through a provider hook. QR = random 22-character token + Ed25519 signature (key in `QR_SIGNING_PRIVATE_KEY`), `segno` draws the image (pure Python).
**Consequences:** the worker must run the current code and image; tests switch automatic issuance off by default (`@pytest.mark.automatic_issuance` turns it on) and must not run eager Celery tasks in parallel threads (Celery's join-block flag is process-wide).

### ADR-031 Limits and quota under row locks in a fixed order; appeals need a strictly higher rank
**Context:** the per-NID limit (Rule 4(8)) and the zone quota (Rule 3) must hold when several applications are approved and issued at the same time; Rule 4(7) wants an appeal decided by a higher authority.
**Decision:** every check lives in `workflow/limits.py` and is called inside the transaction that decides something, after locking **person → zone → vehicle** in that order (issuance and the transfer effect use the same order, so they cannot deadlock). Submission and final approval use the *decision view* of the count (open and approved applications included, the application itself excluded); issuance uses the *registered-only view*, so of two parallel issuances that would both pass the limit exactly one wins. The mode and limit are read when the check runs. Appeals compare **role ranks**: the decider's highest rank must be strictly greater than the rejecter's; overturn reopens the final step for someone else (`ApprovalTask.excluded_user`), falling back to no exclusion when nobody else qualifies.
**Consequences:** a test with real threads on a real database proves the issuance race; async subscribers must be switched off inside threaded tests (Celery's join-block flag is process-wide); seeded role grants changed through a reversible data migration (`iam/0006`).

### ADR-032 Production deployment: one Compose file, one origin, one published port
**Context:** the dev stack needs source mounts, dev servers and manual `make` steps; the human wants the whole system deployable by `docker compose` alone (pulled forward from P7.3). **Decision:** `docker-compose.prod.yml` (project `dscc-prod`) runs gunicorn, Celery, the built frontend in an nginx image (`frontend/Dockerfile.prod`, build context = repo root) and Keycloak in production mode. Everything is one origin behind nginx: `/api`, `/admin`, `/static` → backend; `/officer|citizen|field|verify` → built apps; `/auth` → Keycloak (`KC_HTTP_RELATIVE_PATH=/auth`, `KC_PROXY_HEADERS=xforwarded`); `/<bucket>/` → MinIO **unchanged, Host kept**, so presigned URLs signed for `PUBLIC_BASE_URL` stay valid (a path prefix would break the signature). Only `web` publishes a port. One-shot services (`migrate`, `seed`, `minio-init`, `keycloak-config`, `bootstrap-admin`) run in order on every `up` and are idempotent; `bootstrap_admin` creates the first super admin from `BOOTSTRAP_ADMIN_*` (temporary password, TOTP enrolment forced) because `seed_dev_users` is DEBUG-only. `VITE_*` values are compiled into the bundle, so changing `PUBLIC_BASE_URL` needs `--build`. Plain-HTTP installs set `DJANGO_SECURE_SSL_REDIRECT=false`/`DJANGO_SECURE_COOKIES=false`, and `keycloak-config` relaxes Keycloak's SSL requirement for non-local `http://` addresses (documented as demo/tunnel only); TLS: the `web` image makes a self-signed certificate at start (volume `webcerts`, port 443, HTTP redirects) so the IP-only pilot has a secure context for Keycloak PKCE; a real domain and trusted certificate go in front (DEPLOY.md §8). `super_admin` is not an approval-step holder; admins are given the chain roles explicitly (DEPLOY.md §6). `EMAIL_MODE=mailpit` is refused in production. **Found while building it:** `packaging` was missing from the prod requirements (kombu's redis transport needs it) and Keycloak answers 503 during realm import although "ready", so `keycloak-config` retries the login. **Consequences:** TLS, encrypted backups with a restore drill, monitoring and the MinIO replacement decision remain in P7.3.

### ADR-R-001 Revision R plan: execution order and source of truth
**Context:** DSCC asked for new features after P0–P4.1 and P5.1–P5.3 were built. **Decision:** `docs/REVISION_R.md` is the source of truth; R sub-phases are inserted before P5.4 in the order P5.3 → R0.1 → R1.1 … R6.1 → P5.4 → P6.1 → P5.5 …; P4.2 and P4.3 (deferred by the human) come back after R4.2 and carry VAT; original prompts have a section 0 "Amendments from Revision R". Work stays on single-branch `master`. All existing data is demo data and is purged (`purge_demo_data`).
**Consequences:** Older docs that conflict are updated in R0.1 (design) and by each R sub-phase (code); no backward compatibility is kept.

### ADR-R-002 4 colour zones as operating zones, 10 administrative zones shown with a tick box
**Context:** The DSCC E-Rickshaw Zone Map has four colour zones (Purple, Green, Blue, Orange) made of the 10 administrative zones (R-D1, R-D2). **Decision:** Operating zones (`geo_op_zone`) = the 4 colour zones (officer scope, plate zone part, dashboards). `geo_admin_zone` (Zone 01–10) stays for display, with a map tick box. Ward → default colour zone by the map; a colour zone can be set per area (R-D3). Ward boundaries start from the public geodash.gov.bd layer and are corrected by tracing the DSCC map (R-D4). The human confirms wards 7, 63, 73.
**Consequences:** Supersedes the SAMPLE zones of ADR-016; the "derived zone boundary" rule is kept (a zone boundary is the union of its areas/wards).

### ADR-R-003 Areas master and structured addresses
**Context:** Zone boundaries follow roads, not wards, so a ward can hold areas of two colours (R-D3, R-D30/31/34/37). **Decision:** New master `geo_area` (ward, name bn/en, colour zone override, active), typed per ward in a text box (bn + en) and importable from Excel; an "Other" area is allowed. Addresses become structured (division/district/…, ward, area); the zone of an address comes from its area; the ward may be changed manually and officers see that it was. The permanent address may be outside DSCC.
**Consequences:** Application, person and garage address fields change in R1.3; the registration number takes its ward digits from the owner's present-address area (R-D9).

### ADR-R-004 QR codes show information only to logged-in staff; the public verify page is retired
**Context:** Citizens must never see another person's data and QR scans by anyone must not reveal personal data (R-D22). **Decision:** The QR opens a login-protected route; phone cameras open the link, then staff/police log in and see the owner and vehicle profile. The public verify API/page (`/public/verify/…`, P6.1 public page) is removed or reduced to a neutral "sign in" answer. Citizens only ever see their own portal. A Flutter officer app (F1) comes later on the same API.
**Consequences:** P6.1 is rescoped (field PWA and scan log stay; no public result page). `docs/API.md` marks the public verify endpoints as retired in R2.2.
**As built (R2.2):** link `{PUBLIC_BASE_URL}/q/{token}` (opaque 22-char token, Nginx redirects to `/officer/q/{token}`); `fleet_qr_token` gained `target_type` VEHICLE/OWNER + `target_id` (registration nullable for owner/card tokens; the Ed25519 signature is dropped); resolver `/api/v1/qr/{token}/resolve/` with `ops_qr_resolution` log; the placeholder `/verify` app is removed. **Sessions (trade-off):** Keycloak cannot limit a longer session to one role. Per the Keycloak admin guide, client session limits can only be *shorter* than the realm's SSO session, and Remember Me lifespans are realm-wide (a forum report also finds client overrides not exact, GitHub issue 21038). So the realm enables **Remember Me with 30-day idle and max**; the other portals (`officer-portal`, `citizen-portal`, `field-app`) cap their client sessions at 30 min idle / 10 h max; police use the separate client **`officer-long`** (same portal, same MFA login flow) which follows the SSO session. Anyone who ticks Remember Me gets a 30-day *SSO* cookie (their tokens on the normal portals stay short); the 30-day behaviour must be confirmed on the real server by the human. `/officer/?long=1` switches a device to `officer-long`.

### ADR-R-005 Police role with all-zone view and full NID shown without a reason prompt
**Context:** Traffic police need the full NID on the roadside (R-D19, R-D20, R-D21b, R-D23, R-D40). **Decision:** New role `police`: all zones, view owner and vehicle profiles (including photos/documents) only, full NID visible without the reveal-reason dialog, staff login + MFA, session 30 days. The full NID is also printed on the registration card. Storage stays encrypted (ADR-007); only the display rule changes.
**As built (R2.2):** the reason prompt is gone for every holder of `person.view_full_nid` (police, admin, approver, reviewer by default; configurable by role); the profile shows the full NID at once with a hide button. **Deviation from "no per-view audit" kept on purpose:** the reveal call still writes one `VIEW_SENSITIVE` audit row (who, "profile view", never the number) because the API is the only door to the decrypted value; remove it if DSCC prefers no trace.
**Consequences:** ADR-007 is amended for display only: the reveal dialog stays for other roles. Reads of the full NID by police are still counted in the access log where one exists; printing the card needs no audit (R-D19).

### ADR-R-006 Chassis master and manual-entry flag
**Context:** The vehicle data should come from the manufacturer's chassis record, not typed freely (R-D23c…R-D28). **Decision:** Master `fleet_chassis` grouped by manufacturer (no manufacturer licence), with battery details (replaceable, history), seat capacity default 3, photos, bulk import from the manufacturer's Excel. A chassis number can never be reused; it is reserved by an application and used on registration. Selecting a chassis fills the vehicle; filled fields are editable only if a setting allows (edits audited). Manual chassis entry is flagged and the approver is asked whether to add it to the master.
**Consequences:** Replaces the free duplicate-chassis flag of P2.3 for records that exist in the master; photos uploaded by the owner are still compared with the manufacturer's photos.

### ADR-R-007 Mock NID portal as a separate service with synthetic data
**Context:** DSCC wants a "Verify NID" check now, but no real Election Commission link exists (R-D30n…R-D32n). **Decision:** A separate mock portal service with its own admin login stores synthetic NID records (all NIDs start with 999; no photo). The `NidVerifier` adapter calls it and returns Verified / Partially matched (with the differing fields) / Not verified. The "Verify NID" button is in the application review checklist, counter entry, person profile and change applications.
**Consequences:** A new compose service is added in R3.3. The real NID adapter stays P9.3 (no EC link).

### ADR-R-008 VAT and Tax engine
**Context:** Fees in the Gazette exclude VAT; DSCC wants VAT added on top, with Tax configurable (R-D1v…R-D4v, R-D34v, R-D12f). **Decision:** VAT (default 15%) and Tax are separate versioned rules in master settings; VAT is added on top of every fee including fines and late fees, rounded to whole taka (1,000 → VAT 150 → 1,150). Tax is a % or a fixed amount, default 0 and hidden when 0 (no legal basis found for 15%; DSCC finance to confirm). All fees, print fees and the change fee are master settings. Refunds include VAT.
**Consequences:** Invoice lines gain VAT/Tax columns (DATABASE.md `[R4.1]`); every fee display shows base, VAT, total. Money stays `Decimal`, NUMERIC(12,2).

### ADR-R-009 Mushak-6.3 as a separate PDF with an unbroken serial

> **Built in R4.2:** the serial is allocated by `core.numbering.next_value("MUSHAK63-<fiscal year>")` inside the transaction that marks the invoice paid (a paid hook), the PDF is made on commit and can be regenerated; the BIN is a `core_setting`, empty until DSCC provides it (watermark). Only invoices with VAT > 0 get one.
**Context:** NBR requires a Mushak-6.3 challan for VAT (R-D5v, R-D6v). **Decision:** A Mushak-6.3 PDF is produced per VAT-bearing payment, separate from the receipt, with DSCC's BIN (a setting until provided) and a gap-free serial from `apps.core.numbering`. No separate credit note for refunds in the demo. VAT reports (period totals) read the same lines.
**Consequences:** The BIN is a blocker for any real use; the demo uses a placeholder flagged on the PDF.

### ADR-R-010 Configurable registration number: 2-digit ward + 5-digit global serial
**Context:** DSCC wants the plate number built from the area's ward and a serial unique across DSCC (R-D8…R-D11). **Decision:** Number = [city prefix] + zone part + 2-digit ward + 5-digit serial (00001–99999, in order of registration, unique across all of DSCC). The separator (default `-`), prefix on/off and the zone part (Bangla letter ক/খ/গ/ঘ, zone number 1–4 or a fixed code) are master settings. Ward digits come from the owner's present-address area snapshotted on the application. The number stays when the owner changes except for a ward change (same serial, new ward digits). All demo data is rebuilt to the new standard.
**Consequences:** Replaces the per-zone plate serial of P3.4; the serial is still taken under `select_for_update` through `apps.core.numbering`.

### ADR-R-011 DSCC licence plate and registration card layouts, Bangla only
**Context:** DSCC wants a plate and a card in its own style (R-D12…R-D18, R-D21…R-D27b). **Decision:** Plate PDF and card PDF (two-sided A6 and CR80, back side = e-rickshaw rules text drafted from S.R.O. 384-Law/2026 as amended, editable) in Bangla only; the top number on the plate and the card's serial are the application number; dates (registration expiry 12 years, renewal expiry, fitness expiry) in English and Bangla calendars chosen in settings; plate colour configurable (default yellow); a circle is left for the physical hologram; an original generic e-rickshaw icon; the full NID on the card; one card per vehicle; printing only after issue and fees are paid, with a new plate and card each renewal year; print fee default BDT 100 + VAT.
**Consequences:** Replaces the SAMPLE plate artwork of P3.4 (`PLATE_SIZE_MM` placeholder).

### ADR-R-012 Owner information change application
**Context:** Owners need to change their details after registration without a transfer (R-D22o, R-D38, R-D39). **Decision:** New application type: the citizen (or an officer) applies with documents; fee BDT 1,000 + VAT; after payment it reaches the officer portal; one officer may claim, update and approve, no inspection (R-D38). The NID cannot change (that is an ownership transfer). A ward change changes the ward digits of the number (R-D10). A new card after the change costs the print fee.
**Consequences:** Uses the approval engine with a one-step policy; the audit row stores before/after of the changed fields (PII redacted).

### ADR-R-013 Ward boundaries traced from the zone-map PDF; geo tracing libraries are dev-only
**Context:** R1.1 asks for the 75 DSCC wards as polygons. The preferred source, the geodash.gov.bd layer, did not resolve from the development machine (DNS failure, also via Google public DNS) on 2026-11-23; the national boundary set the human downloaded instead (OCHA/COD-AB) stops at the city-corporation level and has no wards. **Decision:** All 75 wards are traced from the DSCC zone-map PDF (vector paths read with PyMuPDF, similarity transform to UTM 46N fitted to the 14 graticule ticks, RMS 0.52 m; barriers rasterised and wards assigned by shortest walking distance from their number markers), stored as `boundary_source = DSCC_MAP_TRACED`. The traced GeoJSON is committed as a fixture and loaded by `seed_geo`; the tracing code (`apps/geo/tracing.py`) and its libraries (PyMuPDF 2.1, numpy 2.5.5, scipy 1.18.1) are **dev-only** (`requirements/dev.txt`) and imported lazily, so the production image does not change. `import_ward_boundaries` replaces any ward shape later from official GIS data (`OFFICIAL`). The 4 colour zones and 10 administrative zones are unions of wards; the ward's colour zone is a default that areas may override (R1.2).
**Consequences:** Shapes are accurate to the map's own drawing (about 10-25 m) and ward overlaps are thin slivers; DSCC should replace them with official data when available. `GEO_DSCC_BBOX` default widened to `90.33,23.65,90.53,23.80` because the real outline reaches 90.512 °E.

### ADR-R-014 Areas: derived effective colour zone, batch rollback by deactivation, openpyxl for Excel
**Context:** R1.2 adds areas under wards with an optional colour-zone override, an Excel/CSV import that can be undone, and an Excel draft extracted from the map. **Decision:** (1) The *effective* colour zone is `coalesce(area override, ward default)`, computed in queries, not stored (the prompt's "generated/maintained column" would go stale whenever `assign_wards` moves a ward). An override equal to the ward default is stored as no override. (2) Rollback of an import batch deactivates the areas it created and restores the values it changed; nothing is deleted (AGENTS.md §5.6), and re-importing the same names re-activates them. (3) Excel is read and written with **openpyxl 3.1.5** (+ et-xmlfile 2.0.0), a runtime dependency already planned for reports (P5.4) and imports (P4.3/P7.4). (4) There is no per-ward "Other" row: texts typed under Other go to a queue (`UnlistedArea`) that an officer turns into a real area (`OFFICER_ADDED`) or dismisses; address forms (R1.3) call `area_services.report_unlisted`. (5) Map labels become a draft Excel only; they are never imported automatically.
**Consequences:** `DATABASE.md` differs from the R0.1 sketch (`is_other`, `sort`, stored `op_zone_id`); the prompt and this ADR win (R prompts override older text).

### ADR-R-015 Chassis master: normalised unique numbers, status lock, delete only while AVAILABLE, rollback deletes
**Context:** R3.1 keeps the manufacturers' chassis lists (chassis, motor, battery, photos) and lets staff import them from Excel; a chassis is never reused (R-D27) and R3.2 will select one in an application. **Decision:** (1) Chassis and motor numbers are normalised with the existing `normalise_serial` (upper case, Bangla digits to ASCII, spaces/dashes removed) and are each UNIQUE in the master; a number that is already a `fleet_vehicle` cannot enter the master, so the two tables can never disagree. (2) Statuses AVAILABLE / RESERVED / USED / BLOCKED with database CHECKs (BLOCKED needs a reason, USED a vehicle, RESERVED an application). RESERVED and USED records accept remarks only (service and API refuse everything else, photos included). `reserve/release/mark_used` are services for R3.2; `mark_used` also fits the chassis's initial battery on the vehicle as the first row of its battery history. (3) No hard delete of history: DELETE exists only for an AVAILABLE record nobody used (audited with its snapshot); otherwise staff block it. A batch rollback therefore *deletes* its rows (all must still be AVAILABLE, so no history exists) instead of deactivating them as the area import does, so the numbers can be imported again after a correction. Manufacturers the import created are switched off, not deleted. (4) `chassis.view` is an ACTION permission (the registry reserves the `page.` prefix for PAGE kinds) and has its own sidebar entry, so roles without `page.settings` (reviewer, police) can read the master. (5) Chassis photos reuse the `VEHICLE_PHOTO` file purpose (no new purpose or migration in `core`); access follows `document.view`. (6) The vehicle profile payload is unchanged: the battery history is a separate endpoint, so the frozen profile key sets stay frozen.
**Consequences:** `fleet_chassis` / `fleet_chassis_battery` of the R0.1 sketch are superseded by `fleet_chassis_master`, `fleet_battery` and `fleet_vehicle_battery`; `ChassisMaster.seat_capacity` allows 1-12 while `fleet_vehicle.passenger_capacity` still allows 2 or 4 only, which R3.2 must reconcile when it copies a chassis into a vehicle (see TODO follow-ups).

### ADR-R-016 Chassis selection in applications: seats include the driver, reserve at submit, server-side fill, approver decision
**Context:** R3.2 lets an applicant pick a chassis from the master instead of typing the vehicle, with a manual fallback the approver decides on. The master defaults to 3 seats (R-D25c) but a vehicle may only carry 2 or 4 passengers (Rule 8, database check, fees REG_2P/REG_4P). **Decision (human, 2026-11-24):** (1) Seats include the driver: passengers = seats − 1; only chassis giving 2 or 4 can be selected, others show "seats do not give 2 or 4 passengers". (2) The vehicle is still created at submit, so the chassis is **reserved at submit** under `select_for_update` (a second application fails with `CHASSIS_NOT_AVAILABLE` and its whole submission rolls back; nothing is reserved while a draft), freed on rejection and withdrawal, marked **USED inside the issuance transaction** (which refuses a chassis reserved for another application), and re-reserved when an appeal is overturned (flag `CHASSIS_UNAVAILABLE` if taken meanwhile). There is no EXPIRED application state, so no expiry hook exists. (3) The data is copied from the master **on the server**: the numbers are never taken from the client; with `CHASSIS_FIELDS_EDITABLE` off (default, stored in `core_setting`) typed values for colour, year, capacity, battery and model are ignored, with it on they are accepted and every difference from the master is recorded in `fleet_vehicle.fields_edited_from_master`, audited with before and after and shown to reviewers; the numbers stay locked either way. (4) A manual entry may not match a master number (`CHASSIS_IN_MASTER`), gets the flag `CHASSIS_NOT_IN_MASTER`, and the **final** approval needs an answer: add to the master (choose a manufacturer; a USED record for the vehicle is created) or keep it manual (reason). (5) The chassis search is open to the counter wizard and to citizens (4+ characters, 10 rows, throttled, no battery or photo data) because both need to pick their chassis; it reveals only manufacturer, model, year, colour and status.
**Consequences:** existing workflow tests now pick their chassis from the master by default (`vehicle_new` in the test factories creates one) and exercise the manual path explicitly (`manual=True`); the vehicle profile payload gained `chassis` (origin, manufacturer, edits, the manufacturer's photos).

### ADR-R-017 Mock NID portal as a separate service; the check stores field names only and is advisory
**Context:** R3.3 needs something to stand in for the Election Commission's NID service while DSCC has no access, without putting real people's data anywhere. **Decision:** (1) `nidmock/` is its own Django project with its own database (`nidmock`, user `nidmock`, on the dev Postgres server), own admin login and API key, run as a Compose service behind Nginx at `/nidmock/`; it is not in the production stack. Seeds, imports and every save refuse NIDs that do not start with 999 unless `NIDMOCK_ALLOW_ANY=true`. (2) The main system calls it through `integrations/nid` (`MockNidPortalChecker`, setting `NID_VERIFY_PROVIDER=mock|off`), separate from the older `NidVerifier` used by `NID_VERIFY_MODE=api`, so neither flow changed. (3) `person_nid_check` keeps the result and the **names** of the fields that matched or differed, not their values (they would copy another register's data into ours); the values come back once in the response for the officer's table. (4) Advisory only: no state depends on the result except that VERIFIED fills the existing "NID checked" mark (`API_VERIFIED`) when nothing manual is there; NOT_FOUND, PARTIAL and BLOCKED block nothing. (5) A new permission `person.nid_verify` (operator, reviewer, officer, approver, admin) is used instead of the older `person.verify_nid`, which only the reviewer holds and which records a manual verification. (6) The wizard check before the person exists stores nothing and is throttled (30 a minute).
**Consequences:** the owner-information-change application (R6.1) will reuse `person.services.check_nid`; `docker-compose.yml` gives the db service `NIDMOCK_DB_PASSWORD` (recreating the container once; the data volume is kept); `make nidmock-up` is needed once per machine.

### ADR-R-018 VAT and Tax as built: versioned setting, snapshot on every line, one calculation for quotes and invoices
**Context:** R4.1 adds VAT (default 15 %) and an optional Tax on top of every fee (ADR-R-008 is the decision, this is how it was built). **Decision:** (1) `finance_tax_setting` reuses the fee/rule versioning (ADR-017): a change closes the version in effect and opens a new one from a date, only a super admin back-dates, and an exclusion constraint forbids overlap; the default row (VAT 15, Tax 0) comes from a data migration and from `seed_fees`. (2) One function, `finance.tax.quote_lines`, prices lines for both quotes and invoices, so the figure shown is the figure billed; per line `vat = round(base x rate)` and Tax is a percentage or a fixed amount per unit, HALF_UP to whole taka, all `Decimal`. (3) Each `InvoiceLine` copies the rates, mode, labels and the amounts they gave; `Invoice` keeps `vat_total`, `tax_total` and `show_tax`; database CHECKs tie `line_total` and `total` to the parts, so an issued invoice cannot drift and is never recalculated. (4) `subtotal` stays "fees before VAT and Tax". Revenue figures that sum `paid_total` or per-fee `line_total` **now include VAT**; R4.2 must split fee revenue from VAT collected in its reports. (5) Each fee type has `vat_applicable` and `tax_applicable` (default on) and carries them from version to version. (6) The three new fee codes (`PLATE_PRINT` 100, `CARD_PRINT` 100, `OWNER_INFO_CHANGE` 1,000) are fee-table rows like any other; two rules (`FIRST_ISSUE_PRINT_FEES`, `RENEWAL_INCLUDES_PRINT_FEES`, both true) decide whether the first registration invoice and each renewal invoice add the two print lines (a print fee that is not active is simply skipped). (7) `refund_breakdown(invoice, amount)` splits a refund into fee, VAT and Tax in proportion to the invoice, the fee part taking the rounding remainder, ready for P4.3. (8) Permission `finance.tax_manage` (admin) separates tax rates from `settings.fees_manage`.
**Consequences:** every invoice total in tests and screens now includes VAT; Tax stays 0 until DSCC finance confirms a legal basis (recorded in ABOUT.md); the print lines raise the application invoice from 10,100 + VAT to 10,300 + VAT when the print fees are active.


### ADR-R-020 `admin` holds every permission; seeded administrators

**Context.** The human asked that super admin and admin can do all work and act on roles, and that two named people are always present as administrators after `docker compose up`.
**Decision.** `admin` gets every permission (same set as `super_admin`); `seed_roles` keeps both complete on every run. The segregation rule that kept `admin` away from payments, refunds, invoices and approvals is dropped by this decision (the test that pinned it was replaced). `seed_admins` (a one-shot compose service in dev and prod, `make seed-admins`) creates the people in `SEED_ADMIN_EMAILS` (default: the two addresses) with role `admin`, scope ALL and the approval-chain roles; no password is stored, Keycloak emails a setup link.
**Consequence.** An administrator can both create and approve their own work; audit rows still record who did what. Revisit before go-live if DSCC wants the separation back.

**Addendum (2026-11-24, seat capacity).** The vehicle capacity comes from the chassis seats (seats - 1, minimum 1) with no 2-or-4 limit; fees use two bands (up to 2 passengers, more than 2). Replaces the `CHASSIS_SEATS_UNSUPPORTED` check of R3.2.


### ADR-R-021 Registration number format (R5.1)

**Decision.** The format lives in `core_setting` (audited, in force from the moment it is saved) instead of a separate versioned table: every registration stores the number it was issued with, so a change cannot affect old numbers and the version history is the audit log. One global serial (`REG-SERIAL`), 2-digit ward, Bangla calendar helper in `core/bangla_calendar.py`. Search tokenises the term (script, case and separator ignored) instead of parsing a fixed shape. **Deviation from the prompt:** "versioned" is satisfied by audit rows plus immutable issued numbers, not by effective-dated rows.


### ADR-R-022 Plate printing gate, plate settings, administrators act on every task (R5.2)

**Context.** R5.2 replaces the P3.4 plate (made at issuance) with DSCC's yellow licence plate printed on request; the human also asked that admin and super admin can act on every approval task and that vehicle capacity is no longer limited to 2 or 4.
**Decision.** (1) `fleet_document_print` records each print and the invoice it used (partial unique on the invoice), so a reprint always needs a new payment; the registration and renewal invoices (which already carry `PLATE_PRINT`, R4.1) cover the first print of their year. The service lives in `workflow/plate_print.py` because fleet cannot import compliance or finance. (2) Plate settings live in `core_setting` (group `plate`, permission `settings.plate_manage`, audited); the template is drawn on A5 landscape and scaled to the chosen size. (3) `engine.can_act` returns true for `admin` and `super_admin`, overriding role, zone and named assignee, never the `excluded_user` rule; the inbox lists every open task for them. (4) `fleet.create_vehicle` accepts any capacity of at least 1 (R3.2 intent); only the approved-model master keeps 2 or 4 (DB check `fleet_model_capacity_2_or_4`).
**Consequences.** The old plate sheet and `PLATE_SIZE_MM` are gone; `blue_book.plate_file` and `plate_sheet_file` are no longer written (columns kept for history). An administrator can approve every step of one application (see ADR-R-020).


### ADR-R-023 Registration card as built (R5.3)

**Decision.** (1) Card settings and the rules text live in `core_setting` (groups `card`; keys `CARD_LAYOUT`, `CARD_RULES_BN`), audited, permission `settings.card_manage`; the default rules are code (`fleet/card_settings.DEFAULT_RULES_BN`) until DSCC saves its own, and the API reports `rules_is_draft`. (2) The rules are sanitised with a small stdlib `HTMLParser` allow-list (no new dependency): only `ol ul li p b strong i em br`, no attributes, `script`/`style` dropped with content. (3) The print gate moved into a `PrintKind` (plate or card) in `workflow/plate_print.py`; `card_print.py` adds the data, photo and template. The unique constraint on `fleet_document_print` is now `(invoice, doc_type)`. (4) CR80 is a separate compact layout (not a scaled A6): clipped text and a rules font chosen by estimate (`fit_rules`, minimum 4 pt); the settings page warns when the text cannot fit. (5) `seed_sample_signatures` (development only) draws a generated sample signature for the seeded administrators and makes the first one the plate, card and Mushak signatory.
**Consequences.** The Gazette's 5-year validity (4(5)) is not used: the card prints the 12-year life and annual renewal as decided in Revision R. Rule numbers on the card are DSCC-confirmable text, not code.


### ADR-024 Payments as built (P4.2)

**Context.** DSCC named bKash, Nagad, Rocket, SSLCommerz, bank deposit and the counter; it has no merchant accounts yet and the project must not guess provider APIs.
**Decision.** (1) One `PaymentGateway` interface (`initiate`, `handle_return`, `verify_callback`, `query`, optional `refund`) with `mock`, `manual` and four real adapters; the real ones are structure-only (`TODO(PAYMENT-DOCS)`, `PaymentDocsRequired`) and off unless enabled with credentials; Rocket defaults to routing through SSLCommerz. (2) `finance/payments.py` is the only way to settle an invoice: every path (online, counter, bank, the dev mock, the old `mock_pay` / `record_counter_payment`) creates a `finance_payment` and a receipt and ends in `apply_success`, which calls `invoices._settle` so the paid hooks (Mushak-6.3, cycle recompute, application submission) are unchanged. (3) The browser's return and the callback are hints; `query()` decides. (4) The online payer's return goes through the backend (`/finance/return/{channel}/`), which confirms and then redirects to the page recorded on the payment (own host only). (5) A paid online application invoice submits the application through a paid hook in `citizen/hooks.py`; a submission failure never undoes the payment (savepoint, event `application.submit_after_payment_failed`). (6) Reversal takes the amount back off the invoice, cancels its Mushak-6.3 and re-runs the cycle hook. (7) `Invoice.paid_ref` is now the payment number; the paper receipt number of a counter payment is `Payment.reference`.
**Consequences.** Refunds and reconciliation are P4.3. The receipt e-mail carries a link, not the PDF (no attachment support in notify). The mock checkout and its HMAC are mock-mode only.

### ADR-W-000 Clean baseline before Revision W (W0.1)
- **Purge:** `purge_demo_data` now deletes every garage and the SAMPLE manufacturers, approved models, chassis records and their initial batteries, and restarts every number series at 1 (all numbered rows go with them). Before, it emptied the `GAR` series but kept the sample garages, so the next garage got `GAR-000001` again and counter submit returned HTTP 500. NID checks (R3.3) and staff photo/signature file links were also missing from the purge and blocked it; fixed. `make seed` brings the sample masters back.
- **Area import:** a command `import_areas --file … [--dry-run] [--skip-invalid]` wraps the existing importer. The service stays all-or-nothing for the UI; `skip_errors` exists only for the command line so a reviewed draft with a few bad rows (two repeats, nineteen without a ward) can be loaded and the rest reported.
- **Dev tools:** `make setup-dev` installs `pre-commit` in `.tools/` (git-ignored) instead of the user or system Python, because system `pip install` is blocked on current Debian/Ubuntu (PEP 668) and `pipx` is not always on PATH.
- **`make seed-demo`** is removed until W12.1 creates the `seed_demo` command.

### ADR-W-001 Organisations as the new tenancy axis: DSCC, Police, Treasury, Manufacturer, Citizen (W1.1)

**Context.** DSCC changed the workflow after Phases 0–3 and R0–R5: Bangladesh Police (Traffic) now does the fitness inspection and countersign, manufacturers supply the chassis list, and the Government treasury is a payee. The system had one tenant (DSCC); police was only a role.
**Decision.** Add `iam_organisation` (kind DSCC, POLICE, TREASURY, MANUFACTURER, CITIZEN). Users and roles belong to an organisation kind; a role can only be granted to users of its kind. Each organisation admin manages only its own users and master settings; super admin (seeded from `.env`) does everything. Scopes gain POLICE_DIVISION and MANUFACTURER, and organisation-owned data is filtered by organisation as well as by zone or division. Every change to users, roles and settings is audited.
**Consequences.** Every `ScopedQuerySetMixin` consumer and the policy snapshot must carry the organisation. Persons, geography and the chassis master stay city-wide. Existing roles are mapped (reviewer→verification_officer, approver→cro, operator→data_entry_operator).

### ADR-W-002 New registration workflow with automatic hand-offs and stage-based policies (W5.1)

**Context.** The old flow paid the form and registration fee together at submission and approved in four internal steps. DSCC's new flow is: buy form, Form-1, fitness fee, inspection booking, inspection, countersign, registration fee, DSCC verification, CRO decision, issuance, handover.
**Decision.** The approval engine gets stage kinds PAYMENT (waits for `invoice.paid` of its fee), BOOKING, SYSTEM and TASK (role + organisation) and a new status list (`FORM_BOUGHT … COLLECTED`; `AWAITING_PAYMENT` is removed). Hand-offs between citizen, police, DSCC and CRO are automatic. The 30-working-day clock starts when the registration fee is paid (`formally_received_on`, `legal_due_on`), with warnings at 15, 7 and 5 working days left.
**Consequences.** R6.1, R7.1 and P4.3 are superseded. Demo data is wiped, so no row migration is needed; code paths using the old states are replaced in W5.1.

### ADR-W-003 Payees and payment channels (W3.1)

**Context.** Fees now go to different recipients: DSCC (form, registration, renewal, services) and the Government treasury (fitness fee, fines and the VAT on them). Real gateways are still not available.
**Decision.** `finance_payee` (DSCC, GOB_TREASURY with BIN/VAT details) and one payee per fee type and per invoice; Mushak-6.3 serial per payee and fiscal year. Channel buttons: bKash, EkPay, Janata, Dhaka, BRAC, MTB, Community, Shimanto, DBBL Nexus & Card, Over the counter, Pay order; all use the existing mock checkout until real adapters are written (phase I). Counter and pay-order payments are marked paid by an operator of the organisation that receives the fee (`payment.record_dscc`, `payment.record_police`).
**Consequences.** Refunds are decided by the admin (police refunds off by default), with reconciliation and counter day-close in W3.2; revenue reports read payments, not invoices.

### ADR-W-004 Request numbers (W5.1)

**Context.** Fitness renewal, renewal fee, owner and vehicle data change, transfer, driver change and driver licence are separate requests after registration.
**Decision.** Every request gets its own number `<TYPE>-YYYY-NNNNNN` and a `root_application_id` pointing to the original application; vehicle, owner and driver profiles list all numbers. The application number `APP-YYYY-NNNNNN` is allocated only when the form fee is paid or marked paid (paper forms sold before the system: permission `form.mark_legacy_paid`, remark required, flag `FORM_FEE_OUTSIDE_SYSTEM`).
**Consequences.** The old rule that a number is issued at draft creation ends in W5.2.

### ADR-W-005 Chassis approval by DSCC verification and CRO (W4.1–W4.2)

**Context.** Chassis data was entered by DSCC staff. DSCC wants manufacturers to enter it and DSCC to verify it.
**Decision.** A manufacturer is an organisation with a valid licence and allowed seat capacities (2 and/or 4). Manufacturer users add models and chassis (manual, Excel/CSV, images in a ZIP named by chassis number) and Submit a batch; a DSCC verification officer marks each row Verified, Returned or Rejected; verified rows go to the CRO who approves or disapproves. Only APPROVED, AVAILABLE chassis of manufacturers with a valid licence appear in Form-1. A reserved or used chassis can never be selected again. Misuse protection (`sold_to_nid_hash`, `claim_code_hash`) is kept in mind but not built.
**Consequences.** The R3.1 staff-side import is reused for the manufacturer upload; seat capacity must now be given (SEAT_CAPACITY_DEFAULT retired in W0.2).

### ADR-W-006 Handover by one-time code (W7.2)

**Context.** A plate, card and Blue Book must reach the right owner.
**Decision.** After issuance the registration is Ready for Collection. A collection-desk officer with `registration.handover` starts the handover; a one-time code goes to the owner's verified email or mobile (resend limits as for account OTP); after the owner says it the officer ticks the delivered items; items, officer, time, channel and attempts are logged. All first-issue documents are free. Citizens cannot download the card or Blue Book by default.
**Consequences.** Reuses the OTP service built in W2.1.

### ADR-W-007 Gazette forms as generated PDFs (W5.3, W6.2, W7.2)

**Context.** The Gazette (S.R.O. 384-Law/2026 as amended by 392) defines Form-1 (Schedule I), Form-3 (Schedule III, plate sample) and Form-4 (Schedule IV, fitness certificate).
**Decision.** Form-1 is generated after submission and regenerated with the fitness certificate attached; Form-4 carries the certificate number, date, registration number (blank until registration, then regenerated), chassis number, five checked items, fit-until date, inspector and countersigner blocks; Form-3 is a plate template option (white text on the zone colour, `[City]-[Area code]-[Number]`, "E-RICKSHAW") beside the DSCC yellow plate. All reuse the existing Bangla PDF engine.
**Consequences.** Plate template choice becomes a DSCC setting.

### ADR-W-008 Master settings split by organisation (W1.2)

**Context.** One flat settings area cannot give police and DSCC their own masters.
**Decision.** A settings registry (key, owner organisation, group, type, default, bn/en label and help, permission) drives the UI. Changes are versioned with an effective date and a reason, with history. Three areas: DSCC (fees, VAT flags, deadlines, straight-through, zone source, number format, plate and card, signatory, citizen visibility, notification matrix, areas, garages), Police (fitness fee and payee, divisions and ward map, places and slots, booking mode, task assignment, countersign rules, validity, re-inspection, checklist, offence types and fines, NID auto-check) and System (organisations, ports, adapters, retention, audit). Permissions `settings.dscc.<group>`, `settings.police.<group>`, `settings.system`.
**Consequences.** `core_regulatory_rule` stays for Gazette values; operational choices move to the registry.

### ADR-W-009 Notification matrix and adapters (W2.2)

**Context.** DSCC wants every event to go to chosen recipients on chosen channels.
**Decision.** An event catalogue (every emitted code must be registered; a test enforces it) and an admin-only matrix: event × recipient (applicant/owner, driver, role, organisation) × channel (SMS, email, in-app, mobile push) with bn/en templates. SMS is short, in Bangla (English while testing), sender masked "DSCC", through an adapter with mock now and BulkSMSBD / SendMySMS classes later. Email uses Mailpit, Gmail or SMTP. Push is stored as pending until the mobile app exists.
**Consequences.** Replaces the audience-string rules of P3.6.

### ADR-W-010 Two portal ports (W1.3)

**Context.** Citizens and officers (DSCC, police, manufacturers) should not share one origin.
**Decision.** One `docker compose up` serves the citizen portal on `CITIZEN_PORT` (default 8080) and the officer portal on `OFFICER_PORT` (default 8090); the API and Keycloak are reachable from both, and the Keycloak clients allow only their own origin. Branding comes from the user's organisation: DSCC always, police adds its logo and "বাংলাদেশ পুলিশ (ট্রাফিক) / Bangladesh Police (Traffic)".
**Consequences.** More ports can be added later; the production Nginx template gets two server blocks. Built in W1.3: `apps/core/links.py` (`CITIZEN_BASE_URL`, `OFFICER_BASE_URL`, default `PUBLIC_BASE_URL`); `PUBLIC_BASE_URL` stays the API and payment-callback origin. Production keeps the first server block serving every app (one origin works as before) and adds the officer origin on its own port; switching a real server to two origins needs the Keycloak and file-storage origins checked (a gap).

### ADR-W-016 Citizen accounts: mobile or email, one-time code, password (W2.1)

**Context.** ADR-013 logged citizens in with an emailed code and no password. DSCC wants sign-up with a mobile number or an email, a password, one account per NID, and counter-made accounts.
**Decision.** (1) Sign-up and password reset are Django APIs (`/public/citizen/code|signup|password-reset|set-password/`); the code is 6 digits, valid 5 minutes, 5 tries, resend after 60 s per purpose, 5 codes an hour per contact and per address (settings `OTP_*`); only HMAC hashes are stored in `iam_otp`. (2) Django creates the Keycloak user with the password through the Admin API; username = the mobile as people type it (`01XXXXXXXXX`; stored in Django as `+8801XXXXXXXXX`) or the email, and the realm no longer forces username = email (`registrationEmailAsUsername=false`); the citizen client now uses the same username/password flow as staff (its TOTP step is role-conditional, so it never applies to citizens); the email-code flow and its provider stay in the realm and the image. (3) `iam_user.email` is required and unique, so a mobile-only account gets a reserved-domain placeholder (`m8801…@mobile.dscc.invalid`, never mailed); `iam_user.phone` is unique among citizens. (4) One account per NID is `iam_user.person_id` (one-to-one) plus the neutral refusal of W2.1's predecessor; an officer with `person.verify_nid` can move an account to another person with a reason (audited). (5) A counter application gives its owner an account without a code (task after commit, Keycloak user without a password, one-time set-password link valid 24 h sent by SMS or email; a contact already used by another account is never taken over; the link is sent again on a retry when the first send failed; the contact was typed by the officer and is not proven, so the NID link stays **unverified** until an officer checks the NID copy). Codes and links are delivered by a worker task, so the answer takes the same time whether or not a message goes out. (6) Disposable email domains come from `iam/disposable_domains.txt` (no MX lookup).
**Consequences.** Review of W2.1 (independent): the attempt counter is one conditional update, a lockout is audited, relinking ends the old sessions and is limited to accounts whose present person the officer can see, and a Keycloak 409 on sign-up answers `ACCOUNT_EXISTS`. Logging in by the second contact works only when it is an email (Keycloak signs in by username or email); a mobile added to an email account is stored and used for messages, not for sign-in. Citizens made before W2.1 have no password: they use "Forgot password". The old `/public/citizen-signup/` is removed. SMS goes through the mock sender until W2.2.

### ADR-W-017 Notification matrix, SMS adapter and push placeholder as built (W2.2)

**Context.** An admin must decide per event who is told and on which channel; SMS needs a provider interface; the phone app (later) needs a push channel.
**Decision.** (1) `notify_event` is the catalogue, filled from the code (`catalogue` builders plus the internal events in `event_names.py`) by `seed_templates` and, when a deploy brings a new event, by the matrix itself; a test scans the source for `emit("…")` and fails on a missing code or a missing name. (2) The matrix is a view of `notify_eventrule` (one row per event and recipient kind; the dispatcher is unchanged): kinds are `APPLICANT`, `OWNER`, `NEW_OWNER`, `DRIVERS`, the existing role-in-zone and permission kinds, and the new `ROLE:<code>` (any zone) and `ORGANISATION:<code>`. (3) The matrix needs the new permission `notification.manage` (super admin and DSCC admin only); the older `notification.templates_manage` still edits texts and rules. (4) A channel switched on without a text gets one copied from the event's in-app text (SMS and push: subject and body joined); the admin edits it on the templates page. (5) SMS: interface `send(to, text, sender)`, providers `mock`, `bulksmsbd`, `sendmysms` chosen by `SMS_PROVIDER`; the two real ones are stubs that raise `NotConfigured`, so the message stays queued and is retried; the masked sender is the System setting `SMS_SENDER_NAME` (default DSCC); `SMS_TEST_ENGLISH` writes SMS in English. (6) The mock stores every text in `notify_smsoutbox` (not in `notify_message`: one-time codes and links have no message row) and still mails it to Mailpit as "SMS to +880…"; the page `/dev/sms-outbox` lists it and answers 404 once a real provider is chosen. (7) Push: messages are stored `PENDING_DEVICE` (only for people with an account) and never sent; `notify_device` keeps the device with a hash of its token (the real token column comes with the provider).
**Consequences.** A real SMS or push provider is one class plus configuration (phases I and M). Events of later sub-phases add one builder and one name line. Audit of Phase W2: SMS and push texts are not seeded for the existing events; they are made the first time a cell is switched on (copied from the in-app text, so an SMS may be longer than 160 characters until an admin shortens it). Emits whose code is a variable are listed per file in `event_names.DYNAMIC_EMITS` and guarded by a test. `GET /notify/matrix/` registers a new event on first read (idempotent, no audit row: catalogue data, not a decision).

### ADR-W-029 Inspection: three ticks, countersign rules, re-inspection by Police setting, Form-4 (W6.2)

**Context.** REVISION_W §2 step 6-7: the police inspector sees the application, compares the manufacturer's data with the applicant's entries, checks documents and NID, then passes or fails; a countersigner (rules in Police settings) countersigns; Form-4 (Schedule IV) is made and Form-1 is made again with the certificate; the registration fee stage follows.
**Decision.** (1) `compliance_inspection` gets `verification` (JSON: `documents`, `nid`, `chassis`) and `notes`; an inspection **of an application** cannot PASS until all three ticks are true (`INSPECTION_VERIFICATION_REQUIRED`); a FAIL and an inspection without an application need none. (2) `GET /compliance/inspections/{id}/context/` (built in `workflow/inspection_context.py`) returns application, booking, manufacturer-vs-applicant rows with `match`, documents, NID (masked only) and the violation history (`available:false` until W10). (3) Countersign rules read the Police settings `COUNTERSIGN_SAME_OFFICER_ALLOWED` (default off) and `COUNTERSIGN_SAME_DIVISION_ONLY`; the division is the application's `police_division`, and a `POLICE_DIVISION` scope on `fitness.countersign` must contain it (an ALL scope always does). Task routing (`engine.assignment_covers`) honours the same scope. (4) Re-inspection after FAIL: `REINSPECTION_ALLOWED` (default off), `REINSPECTION_MAX`, `REINSPECTION_FEE_AGAIN`; the police confirming the citizen's new booking reopens the inspection step (`approvals.reopen_inspection`). (5) `FITNESS_VALIDITY_MONTHS` is read from the Police setting on the issue date (the rule-table copy is no longer read). (6) Form-4 prints the **five Schedule IV items** by checklist code (brake system, lighting system, horn, speed controller, chassis and body) even when the checklist has more; the registration number is blank until registration, then the `FITNESS_DOCUMENTS` step makes Form-4 and Form-1 again with the certificate (a PDF failure never blocks the chain; the registration number is filled in by `issuance.regenerate_documents` when the registration is issued). (7) Citizens download Form-4 only when `CITIZEN_CAN_SEE_FORM4` is on and the certificate is valid; each download is audited. (8) The checklist is edited as new versions (`settings.police.fitness`); started inspections keep their version. (9) `compliance.services.simulated_countersign()` lets `workflow.simulation` (one administrator plays inspector and countersigner for `make simulate-application` and tests) skip the countersign rules inside its block only; the Police settings are not touched.
**Consequences.** (a) The human decided (2026-11-27) that the **super administrator is exempt** from both countersign rules (same officer, same division), consistent with ADR-W-025; every countersign is audited under their name; manual test S3 still uses two accounts so the ordinary rules are seen working. (b) A countersigner whose scope is a zone or ward (not a division, not ALL) is refused once the application is routed to a division and `COUNTERSIGN_SAME_DIVISION_ONLY` is on; an application nobody routed yet passes the division rule. (c) After a failure, any `kind` sent with the application is treated as a re-inspection, so the limits and the fee cannot be skipped; the application must belong to the vehicle. (d) A checklist version must keep the five Schedule IV codes, unique codes, known limit rules, and start after the version in force; Form-4 prints the five in schedule order. (e) With `REINSPECTION_FEE_AGAIN` on (default) the re-inspection raises a new FITNESS invoice when the inspector starts it; with it off the first fee covers it.

### ADR-W-028 Police divisions, routing and inspection booking (W6.1)

**Decision.** (1) A new app `police` owns divisions, the ward map, inspection places, slots and bookings (tables `police_*`); the workflow only gains `application.police_division`. (2) Routing: the BOOKING step, when it opens (right after the fitness fee is paid), sets the division from the ward of the vehicle's primary garage (fallback: the registration ward); a ward that is not mapped leaves the application unrouted and the police administrator routes it by hand (audited). (3) The seeded ward map is a judgement, not data: wards are split into four bands by number across the four divisions and every line stays `needs_review` until the police confirm it (the geometry of DSCC's wards to police divisions is not in any document we have). (4) A slot held by a requested booking counts against capacity at once (counted under a lock on the slot row), so the citizen's choice cannot be oversold while the police have not yet confirmed. (5) The first confirmation finishes the BOOKING step through `engine.confirm_booking`; later confirmations (after a no-show or a cancel, the citizen books again) do not touch the engine. (6) Scope: bookings are scoped by the `POLICE_DIVISION` role scope (ALL sees everything; zone and ward scopes see nothing). (7) Reminders are a job every 15 minutes; the two lead times are Police settings (24 h, 2 h), a reminder is sent once per confirmed time and re-armed by a reschedule. (8) `TASK_ASSIGNMENT` is applied to bookings: LEAST_BUSY picks the division's officer with the fewest open bookings (administrators and the super admin are not in the pool); SHARED_QUEUE leaves it for an officer to claim.
**Consequences.** W6.2 reads the confirmed booking (place, date) for the inspection task and marks it DONE; reminders and the booking screens need `seed_police` and the new permissions (`seed_permissions`, `seed_roles --add-missing`). Open: the real ward → division map from the police; officers must be granted a `POLICE_DIVISION` scope (the dev police users have ALL).

### ADR-W-027 Phase W5 audit decisions (2026-11-27)

**Decision.** (1) A bought form whose Form-1 is not submitted counts nowhere: not in a zone's quota use, not in the "in review" figure, not against the per-NID limit (`IN_REVIEW_STATES`, `SUBMITTED_OPEN_STATES`). (2) A form that is not submitted and has no zone yet (a draft or a bought form) is its creator's alone, for all-zone staff too; the report of forms outside the system has its own scope (all-zone: all; otherwise own and the user's zones). (3) A document added after a return follows the same picture rules as Form-1 (a photo and a signature must be images, a size under the minimum is refused, a blurred one flags `DOCUMENT_BLURRY`), is audited, and a new signature makes the Form-1 PDF again. WebP is accepted as a picture. A picture over 40 million pixels is not decoded, and a storage, cache or decoding failure means "not judged". (4) `NID_AUTO_CHECK` is honoured: after the submit commits, the NID service is asked (outside the transaction), the result is shown with the other checks and the person is not marked verified. (5) Withdraw locks the invoice before the application, the order a payment uses. (6) A paid payment stage that did not move on is finished by `workflow.resume_stalled_payments` (every 15 minutes) or the command of the same name. (7) A staged chain (payment, booking, system steps) must contain a deciding step that ends in Registered. (8) Resubmitting a returned application runs the checks again. (9) A paper receipt number takes one form fee; a bank deposit counts as a counter form; the form receipt PDF is made again when the number is issued or the buyer changes.
**Consequences.** A counter operator's sold form is invisible to other staff until Form-1 chooses a zone; DSCC finds it by the report only when it is a legacy form. Remaining (recorded): staff screens for checks, status history and the decision clock; a reversed or refunded form fee does not cancel the number; the profile list of applications is capped at 20; seats default to 4 when unknown (`capacity_of`).

### ADR-W-026 Form-1: Bangla rule, education list, picture quality, signature, Schedule I PDF (W5.3)

**Context.** W5.3 turns the wizard into Form-1 (Schedule I of S.R.O. 384-Law/2026): every Gazette item, the Bangla input rule, an education list, the applicant's battery, quality checks on the uploaded pictures, a signature, and a Gazette-looking PDF at submit. Most of the data model (insurance, chassis search, areas, checks, PDF engine, `INPUT_LANGUAGE` setting) already existed.
**Decision.** (1) **Bangla rule** (`core/language.py`): with `INPUT_LANGUAGE=BN_ONLY` the Bangla fields (name in Bangla, father, mother, spouse, address lines, area-other text, outside-DSCC text; the garage's Bangla name and address) refuse Latin letters; digits and punctuation pass. It lives in `PersonWriteSerializer`, so the wizard, the citizen profile and the staff person screens all enforce it, and the wizard step reports `BANGLA_ONLY` with the field name. (2) **Education** is Schedule I item 9: PSC, Honours and PhD replace Primary and Bachelor (data mapped by a reversible migration), `education_other` holds the text for Other. (3) **Applicant battery** (`applicant_battery.serial_no`, `capacity_ah`) is optional and kept in the vehicle block for the inspection's comparison with the manufacturer's record (W6.2); it is not turned into a `Battery` row here. (4) **Picture quality** (`workflow/upload_quality.py`, Pillow only): type and size are checked at upload; the documents step measures resolution (a size under the setting makes the step invalid, in either orientation) and sharpness (variance of the edge-filtered grey picture on a reduced copy; under `DOC_BLUR_MIN_SCORE` the application gets the warning flag `DOCUMENT_BLURRY`, never a refusal, because a blur score cannot be trusted enough to block a citizen). NID copy and photos get both checks, the signature only the size (its picture is mostly white); a PDF NID copy is not measured; a photo or a signature must be an image. A picture that cannot be read from storage is not judged. Scores are cached by content for an hour. (5) **Signature** is a required document `signature` (an image) for NEW and REGULARISE on both channels; the counter still also takes the signed paper form. (6) **Form-1 PDF** (`workflow/form1.py`, `templates/pdf/form1.html`): addressee, items 1–17, declaration, signature picture and date in Bangla with English hints; made after the submit commits (a failure is logged and never undoes the submission), kept on `Application.form1_file`, made on request when missing, replaced (not edited) when W6.2 attaches the certificate. The **NID is printed masked** (hard rule 2). Item 16 shows the form-fee receipt (or "paper form sold before the system"); the registration fee is paid after the fitness certificate (W5.2), item 17 says the certificate follows the police inspection. The link endpoints are audited document reads. (7) **OCR** of the NID copy stays a setting that is off (`NID_OCR_HINT`): no OCR engine is installed and none is added without a decision.
(8) **Full address and Bangla-only PDF (2026-11-27, requested).** The address input "Full address" (পূর্ণ ঠিকানা, `*_address_line`) is the Bangla text of the house, road and block; the stored address text is built as "full address, area, ওয়ার্ড নং <ward number>" from the selected area and ward (Bangla digits), and that text is what items 7 and 8 of Form-1 print. The Form-1 PDF has no English of its own: labels, declaration, date, age and the signature caption are Bangla; English shows only where the value comes from the data (items 2, 10, 12, 13, 14, and numbers such as the application, insurance and receipt numbers).
**Consequences.** Existing drafts without a signature must add one before submit. A very small phone camera picture (under 600 × 400) is refused; DSCC can lower the limit. The blur score is a heuristic: expect a few false warnings on plain pictures; DSCC can raise or lower `DOC_BLUR_MIN_SCORE` or switch it off with 0. Test fixtures use Bangla text in the Bangla fields because the default setting refuses Latin letters.

### ADR-W-025 The super administrator: guaranteed account, acts as a manufacturer and as a citizen (2026-11-27)

**Context.** The human asked that `admin@dscc.local` can do everything — DSCC, Police, Manufacturer and Citizen — and act on everything, guaranteed by the system, `.env`, docker-compose or the seed. The `super_admin` role already holds every active permission at all-zone scope, decides every approval task and takes the money of both payees. Two things a permission cannot give: the Manufacturer Portal belongs to one manufacturer's organisation, and the Citizen Portal to a citizen account (the portal is decided by the Keycloak client).
**Decision.** (1) **Guarantee.** `SUPER_ADMIN_EMAIL` (`.env`, default `admin@dscc.local`, passed to every backend container by compose; the password is never passed) names the designated account. `iam.super_admin.ensure()` makes it an active DSCC staff user with the `super_admin` role, all zones, no end date; it runs after every `migrate` (`post_migrate`), from the `seed-admins` one-shot at every `docker compose up`, and from `seed_super_admin` even without a password (then Keycloak is not touched; with a password the Keycloak user is created or its password reset as before). A citizen account with that address is never promoted. The API refuses to disable the account, end or narrow its `super_admin` assignment (`SUPER_ADMIN_PROTECTED`). (2) **Manufacturer.** On `/fleet/portal/` the super admin acts as the manufacturer named in the header `X-Act-As-Manufacturer` (without it: 422 `ACT_AS_MANUFACTURER_REQUIRED`); nobody else's header counts. (3) **Citizen.** The citizen client accepts a super admin (any other staff account is still refused, `account_type_mismatch`); on `/citizen/` the authentication class runs the request as the citizen named in `X-Act-As-Citizen` (active citizen accounts only), so every citizen endpoint, payment and upload works unchanged. (4) **Audit.** Every change made while acting as someone is audited under the super admin (`iam.act_as_manufacturer`, `iam.act_as_citizen`); a read once per ten minutes per target. (5) **UI.** The picker lists come from `GET /iam/act-as/citizens/?q=` and `/iam/act-as/manufacturers/` (super admin only); both portals ask who to act as, show a banner with "Stop acting", keep the choice for the browser tab only and send the header on that portal's API only.
**Consequences.** The super admin can see and change a citizen's data and PII as that citizen would; this is why every use is audited and why the account is protected and not shared. The Keycloak citizen flow (code by email) must accept the account: checked by a manual test (TODO.md S6). The designated email is one address; a second super admin is possible but not protected by (1).

### ADR-W-024 Buy Form: number on payment, the form-fee invoice, legacy paper forms, fee split (W5.2)

**Context.** REVISION_W §2 step 2: the citizen saves basic details and buys the form (BDT 100, VAT off by default, any channel); the application number is issued when the fee is paid or marked paid; paper forms sold before the system are marked by an officer with a remark and reported. Until W5.1 a draft had its number at once and the wizard collected the form and registration fee in one invoice before submit.
**Decision.** (1) A draft is created with its basic details (`form_data.basic`: name bn/en, mobile, email; the NID is entered later in Form-1) and an invoice with the `FORM` line only (`billing.ensure_form_invoice`); `application_no` stays empty (unique when set). (2) The **paid hook** `workflow.forms.on_invoice_paid` issues the number, writes a `FormPurchase` row and moves the application DRAFT → FORM_BOUGHT; it runs in a savepoint inside the payment transaction, so a failure never undoes the payment (event `application.form_number_failed`, `forms.retry_number`). Because the number does not depend on a policy stage, it also works for policies that were made before W5.1. (3) Form-1 steps and submit run only from FORM_BOUGHT (`FORM_NOT_BOUGHT` before). The chain starts at submit as before: the FORM_FEE stage finds the purchase and finishes at once without a second invoice (also for a legacy form, which has no invoice); the SUBMIT stage then finishes and FITNESS_FEE_DUE follows. (4) Counter and pay order reuse `finance.payments.record_cash` / `record_pay_order` (payee operator rule, open counter day, duplicate pay-order check); nothing about money is rewritten. (5) **Legacy:** `forms.mark_legacy_paid` needs `form.mark_legacy_paid` and a remark of 5+ characters, creates the application, the number and a `FormPurchase` with source LEGACY, amount 0 and no invoice or payment, and the flag `FORM_FEE_OUTSIDE_SYSTEM`, which the wizard's flag recomputation never removes (`STICKY_FLAGS`). The report `GET /reports/forms-outside-system/` lists them (scope: all-zone scope or the creator; mobile masked). (6) **Fee split (closes W5.1 gap 1):** `billing.application_lines` holds the form fee only; the REG_FEE stage raises its own invoice after the fitness countersign and the Rule 4(3) clock starts when that invoice is paid. The "fee receipt" document of the counter wizard is no longer asked for registration applications (the receipt number is taken when the form is sold). (7) `FORM_EXPIRY_DAYS` (DSCC setting, 0 = never) sets `valid_until` at purchase; the daily job `workflow.expire_forms` (07:15) cancels a bought form whose Form-1 was not submitted by then (history kept; event `form.expired`). (8) The receipt is the finance receipt (Bangla and English on one page), now with the application number; a counter buyer without a person record is shown from the basic details.
**Consequences.** The default for `FORM_EXPIRY_DAYS` stays 0 until DSCC decides a period. A legacy form creates no revenue line, so day-close and reconciliation never see it. The counter creates the draft and takes the money in two calls; the officer screen removes the unpaid draft if the second fails, so no unpaid draft is left behind. The online citizen buys on the payment page or with the test button in mock mode; there is no automatic submit after payment any more (the old `citizen/hooks.py` is removed). Old drafts that already hold a number stay valid but cannot continue until bought (a dev database was reset in W0.1).

### ADR-W-023 Application lifecycle on the existing engine: statuses, stage kinds, status history, checks, clock (W5.1)

**Context.** REVISION_W §2 replaces the old lifecycle (DRAFT, AWAITING_PAYMENT, SUBMITTED, IN_REVIEW, APPROVED, ISSUED…) with twenty statuses and hand-offs across DSCC, the police and the applicant, triggered by payments and bookings. The prompt asks to reuse the P3.2 engine.
**Decision.** (1) **Statuses.** `ApplicationState` has the 20 values of REVISION_W §2, each with bn/en label, a citizen-visible flag and a bn/en next-action text (`STATE_INFO`). Old values map as AWAITING_PAYMENT → DRAFT (with an unpaid form invoice), SUBMITTED / IN_REVIEW → the status of the open stage (UNDER_DSCC_VERIFICATION for rows without a policy), APPROVED → REGISTERED, ISSUED → READY_FOR_COLLECTION (migration `workflow 0009`, reversible). (2) **One writer.** Every status change goes through `transitions.set_state`, which checks the allowed-transition table (`STATE_TRANSITION_INVALID` otherwise: leaving a final status, skipping the decision, going back to a draft) and appends a row to `workflow_application_status` (state, previous state, step, actor, internal note). (3) **Stages on the engine.** A policy step gains `code`, `stage_kind` (TASK, PAYMENT, BOOKING, SYSTEM), `organisation_kind` (DSCC, POLICE, CITIZEN, SYSTEM), `fee_code`, `auto_skip_rule`, `system_action` and the statuses it sets on entering, finishing and failing; `role` is empty for non-officer steps. A PAYMENT step reuses an invoice of the application that already carries its fee (paid or not), else raises one; it finishes once in the finance paid hook (`engine.on_invoice_paid`, under a row lock; a second call finds it done). A BOOKING step finishes by `engine.confirm_booking` (W6.1 builds the booking). A SYSTEM step runs a registered action (`FITNESS_DOCUMENTS` now records the event, W6.2 makes the PDFs; `ISSUANCE` finishes when issuance reports back). An applicant step (`SUBMIT`) is done once the application is submitted. Officer TASK steps keep claim, gates, SLA, return, reject and appeal unchanged. (4) **NEW_REGISTRATION policy** (`seed_policies`, versions the old NEW policy): FORM_FEE → SUBMIT → FITNESS_FEE → BOOKING → INSPECTION (`police_inspector`) → COUNTERSIGN (`police_countersigner`) → FITNESS_DOCS (system) → REG_FEE (by seats) → VERIFICATION (`verification_officer`, auto-skip rule STRAIGHT_THROUGH_TO_CRO) → FINAL_APPROVAL (`cro`) → ISSUANCE (system) → COLLECTION (`collection_desk`, which therefore holds `approval.act` and `page.approvals`). (5) **Straight-through.** The verification step is skipped only when the DSCC setting `STRAIGHT_THROUGH_TO_CRO` is on and every stored check is PASS or SKIPPED. (6) **Checks.** A registry (`checks.py`, `@check("CODE")`): AGE, NID_LIMIT, CHASSIS_FREE, DUPLICATE, NID_MOCK, DOC_QUALITY run at submit; the latest result per code is stored in `workflow_check_result` (no NID in the detail). They inform officers and the auto-skip and never block (the submit already refuses what the rules forbid). NID_MOCK reads the person's verification mark; it does not call the NID service at submit. Officers' own verification ticks stay separate. (7) **Clock (Rule 4(3)).** `formally_received_on` = the day the registration fee is paid, `legal_due_on` = + `DECISION_SLA_WD` working days (rule, 30). The daily job `workflow.decision_clock` warns at `DECISION_WARN_DAYS` (15, 7, 5) and, with the new DSCC setting `DECISION_ESCALATE_ON_DUE` (default off), raises the overdue alarm; each notice once per application; the clock is watched while DSCC owes the decision. (8) **Request numbers.** `kind` (NEW_REGISTRATION and ten service kinds) sets the number prefix (`APP`, `FIT`, `REN`, `OWN`, `VEH`, `TRF`, `DRV`, `DLC`, `DPL`, `DBB`, `CNL`; `<PREFIX>-YYYY-NNNNNN` from `core.numbering.request_no`); `root_application` links a later request to the vehicle's original application. (9) **Withdraw.** The applicant may withdraw until the fitness fee is paid (DRAFT, FORM_BOUGHT, FITNESS_FEE_DUE). (10) **Reports.** KPI "in review" counts every status between submit and the decision; "approved" = REGISTERED, READY_FOR_COLLECTION, COLLECTED (`reports 0003` rebuilds the view). (11) **Simulation.** `workflow/simulation.py` (and `make simulate-application`) pays through the mock, confirms bookings, passes inspections and approves tasks: tests and development only, refused outside mock payment mode.
(12) **Review fixes.** The paid hook runs inside the payment's transaction, so its stage work runs in a savepoint: a failure never undoes the payment; the step stays ACTIVE, `application.stage_resume_failed` is logged and `engine.resume_payment_step` retries it (idempotent). A payment step prefers a PAID invoice of its fee over an unpaid one. The clock counts from the day the registration-fee invoice was paid, even when the stage opens later. REGISTERED is reachable only from AWAITING_FINAL_APPROVAL or UNDER_DSCC_VERIFICATION (a chain that ends at verification), READY_FOR_COLLECTION only from REGISTERED. A failed inspection (reject at the inspection step, `reject_state` FITNESS_FAILED) is not the DSCC decision: no letter, the inspection and later steps stay PENDING with `restart_step_no` set so W6.2's re-inspection can reopen the chain there; the applicant may withdraw a FITNESS_FAILED application. Audit: every status change (`workflow.application_status`), every finished payment/booking/system/applicant step (`workflow.application_step`), each run of the checks (`workflow.check_result`, codes and outcomes only) and the clock start; officer tasks keep their decision audit. Every status is citizen-visible today (the flag exists so a status can be hidden later). The tracker returns `clock.sla_days` from the rule, so no screen text carries "30".
**Consequences.** Until W5.2 and W7.1 split them, the online wizard and the counter still take the form fee and the registration fee in one invoice before submit, so the REG_FEE stage finds it paid and finishes at once (the clock still counts from that payment day). Booking, the inspection screens, Form-1/Form-4 PDFs and the OTP handover are later sub-phases: their stages exist and are completed by the helpers above. A clarification question no longer has a status of its own (the application stays at its stage).

### ADR-W-022 Chassis review: two steps on the chassis rows, not the application engine (W4.2)

**Context.** Submitted chassis must be verified by DSCC officers and then approved by the CRO, per row or per batch (REVISION_W §3). The prompt allowed reuse of the workflow engine "if practical".
**Decision.** (1) The approval engine (`ApprovalPolicy`/`ApprovalTask`) is built around an application with its documents, SLA clock and applicant, so it is not used. The review is two states of `fleet_chassis_master.approval_status`: SUBMITTED → (verification officer) VERIFIED | RETURNED | REJECTED, and VERIFIED → (CRO) APPROVED | REJECTED ("Disapprove"). (2) The two steps are the permissions `chassis.verify` and `chassis.approve` (page `page.chassis_review`), given by default to `verification_officer` and `cro`; any role can be given them in Roles and permissions, so who reviews is configurable. (3) A decision works on named rows (all must be waiting at that step, or nothing changes) or on a whole batch (the rows waiting at that step; others stay). Return, reject and disapprove need a written reason, kept on the row (`review_note`). (4) RETURNED rows go back to the manufacturer, who edits and submits again (the review stamps are cleared). REJECTED and DISAPPROVED are final: the number stays on record and is never reused (R-D27). (5) Verified rows reach the CRO at once (event `chassis.batch_verified` to holders of `chassis.approve`); the manufacturer is told of every decision (`chassis.batch_reviewed`); a submission now notifies holders of `chassis.verify`. (6) Form-1 search and the pick by id (`unselectable_reason`, `reserve_chassis`) accept only APPROVED chassis; an AVAILABLE one also needs its manufacturer ACTIVE with a valid licence; RESERVED, USED and BLOCKED ones are listed but cannot be picked.
**Consequences.** No SLA or escalation on chassis review (not asked for). Reviewers do not see photos in a large view (thumbnails only in the data; the page shows the count). A second decision step cannot be added by configuration; a third state needs a migration.

### ADR-W-021 Manufacturer portal: licence gate, organisation per manufacturer, capacities, drafts and submission (W4.1)

**Context.** Manufacturers enter and submit the chassis DSCC will verify and the CRO approve (REVISION_W §3). Each manufacturer is a company with its own people and must never see another's data.
**Decision.** (1) A manufacturer is created with a licence number and an expiry date (both required), its own **organisation** (kind MANUFACTURER, code `MFR-<code>`) and the seat counts it may build (2 and/or 4, `fleet_manufacturer_capacity`); a manufacturer made by the staff Excel import has no licence or organisation until a licence is recorded on it (then both are made). (2) Chassis can be added and submitted only while the licence is valid and the manufacturer is ACTIVE; an hourly idempotent job (`fleet.expire_licences`) suspends the expired ones and notifies their users and DSCC (`manufacturer.licence_expired`); re-activating needs a new valid date. (3) A manufacturer user finds the manufacturer from the **organisation of the user**; every portal query filters by it (another manufacturer's record is 404, DSCC staff and citizens get 403). The portal roles hold the new `page.manufacturer` and `manufacturer.chassis_manage`; they no longer hold `chassis.view` (the staff chassis pages). (4) Chassis are saved as DRAFT in a batch (`fleet_chassis_batch`, `CHB-<year>-<serial>`), by hand or by an Excel/CSV list plus one ZIP of pictures named `<chassis_no>_<view>.jpg` (views front, back, left, right, plate; names normalised like chassis numbers). The import is all-or-nothing, has a dry run, and refuses a ZIP with too many entries or over 200 MB. Rows carry their own `approval_status` (DRAFT → SUBMITTED; VERIFIED, RETURNED, REJECTED, APPROVED are set by W4.2); records DSCC adds itself are APPROVED at once. (5) A chassis is submitted only when every detail and the five pictures are there; DRAFT/RETURNED rows can be edited, DRAFT ones deleted. Only APPROVED chassis can be picked in Form-1, and DSCC staff do not see a manufacturer's drafts. (6) The speed limiter (25 km/h) and horn (40 dB) limits are settings (`CHASSIS_MAX_SPEED_LIMITER_KMH`, `CHASSIS_MAX_HORN_DB`), not code. (7) `sold_to_nid_hash` and `claim_code_hash` exist, nullable and unused (chassis-misuse protection, later). (8) nginx accepts a 210 MB body on the import endpoint only.
**Consequences.** The first manufacturer users are created by the super admin in Users with the manufacturer organisation; a manufacturer admin then manages the rest. Review, return and approval are W4.2.

### ADR-W-020 Seats are passengers: 2 or 4 (W4.1)

**Context.** ADR-R-016 counted the driver in a chassis's seats (capacity = seats − 1, any number) and the human decision of 2026-11-24 removed the 2-or-4 limit. Revision W prices the registration by the chassis seats (REG_2P / REG_4P) and lets the admin give each manufacturer 2 and/or 4 seats; W4.1 states "CHECK 2 or 4 everywhere: chassis and vehicle".
**Decision.** A chassis's seats are its passengers, 2 or 4, and the driver is not counted; a vehicle's `passenger_capacity` is the same number. The database refuses any other value on `fleet_chassismaster.seat_capacity` and `fleet_vehicle.passenger_capacity` (`fleet_chassis_seats_2_or_4`, `fleet_vehicle_capacity_2_or_4`); the services answer `CHASSIS_SEATS_INVALID` / `CAPACITY_INVALID` first. `passenger_capacity_of(chassis)` is the seats; the manual add-to-master no longer adds one. The fee bands stay (`registration_code`: up to 2 → REG_2P, more → REG_4P).
**Consequences.** Migration `fleet 0013` moves demo records with another number to 2 (1–2) or 4 (the rest); real data does not exist yet. The tests of the old rule were rewritten, not weakened. Supersedes the 2026-11-24 addendum of ADR-R-016.

### ADR-W-019 Refunds, statement reconciliation, counter day and revenue from payments as built (W3.2)

**Context.** DSCC needs to give money back, trust its channel statements, close the counter cash each day, and read revenue from payments instead of invoices (P4.3, superseded, gave the rules).
**Decision.** (1) A refund belongs to one SUCCESS payment, is asked by an operator of the payee, decided by an administrator (`finance.refund_decide`, never the one who asked) and paid out and recorded by a third step (`reconciliation.manage`; never the decider or the requester while `REFUND_REQUIRES_TWO_PEOPLE` is on, default on); the amount includes its share of VAT and Tax (`tax.refund_breakdown`); the sum of all non-denied requests never exceeds the payment; refunding the whole paid amount makes the invoice REFUNDED; the Mushak-6.3 stays issued (no credit note for the demo, R-D6v). The treasury's fees are not refunded while `REFUND_ENABLED_TREASURY` is off (default). (2) A statement is a CSV (txn_id, amount, date, reference) read as text; matching: provider transaction id (amount must agree), then the payment or invoice number in the reference with the same amount within a day; unmatched lines, duplicates, amount differences and our payments the statement lacks are queued; an exception is resolved by linking a payment or by a note; the batch is RECONCILED when none is left; real provider formats wait for onboarding (phase I): `make mock-statement CHANNEL=bkash DATE=…` makes a statement from our payments with two deliberate exceptions. (3) The counter day: per operator and day, the totals by payee and channel (cash, pay order, bank slip), the cash counted, the difference (a note when it is not zero), closed by the operator and verified by a supervisor who is not the operator; a closed day takes no more cash or pay orders from that operator (citizen self-payments and gateway payments are not counter cash and are not affected). (4) Revenue is Σ SUCCESS payments minus refunds paid out, by day, channel, fee and zone; the interim label and flag are removed.
**Review of W3.2 (independent) changed:** a payment with a live refund (asked, approved or paid out) cannot be reversed, and a refund cannot be decided or paid out once its payment is no longer SUCCESS; statements and their lines belong to the importing organisation (the Police do not see DSCC's, nor resolve its lines), and supervisors list only their own organisation's counter days; a link is allowed only on an exception that has no payment (missing in the system, or an amount difference), to a payment no other line holds, and needs a note when the amounts differ; the counter-day lockout also covers cash taken while filing an application, and a bank slip verified later is not counted as the submitting operator's counter money; statements are limited to 5000 rows and 100-character transaction ids.
**Consequences.** Statement files are not stored (only their text is read); a refund is recorded, not sent to a gateway (phase I); partial refunds are possible through the API, the screen asks for the whole remainder.

### ADR-W-018 Payees, the channel master and recording by the payee's operator as built (W3.1)

**Context.** The Government keeps some fees (the fitness fee, fines) and DSCC the rest; each side needs its own invoices, receipts, Mushak serials and its own people to take counter money. The payment page must show every channel.
**Decision.** (1) `finance_payee` holds DSCC and `GOB_TREASURY`; every fee type has a payee (the fitness fee → treasury, all others → DSCC; a fee version made without one keeps the usual one) and every invoice has exactly one, taken from its lines; lines of two payees cannot share an invoice (`INVOICE_MIXED_PAYEES`). (2) `finance_channel` is the master of the 11 buttons (bKash, EkPay, six banks, DBBL Nexus and Card, over the counter, pay order) with kind, logo key, order and an on/off switch; online buttons use the labelled mock checkout (Success/Fail/Cancel/Delay) in `PAYMENT_MODE=mock`, and in live mode are not offered until a real adapter is enabled; the older Nagad, Rocket and SSLCommerz keep working without a master row (hidden from the page). (3) Recording a counter, bank-deposit or pay-order payment needs the old `payment.record_counter` **and** the payee's permission: `payment.record_dscc` for DSCC's fees, `payment.record_police` for the treasury's (403 `PAYEE_OPERATOR_REQUIRED`); services called by the system (the counter submission) are not operator actions and are not checked. (4) Users of the Police organisation see only the treasury's invoices and payments. (5) A pay order is recorded by that operator with number, bank, branch, date and an optional scan, pays the exact balance at once (`PAY_ORDER` channel) and is recorded once per bank and number. (6) Mushak numbers run per payee and fiscal year (DSCC keeps its key and format; another payee's serial carries its code); the supplier printed is the payee (DSCC from the VAT and Tax settings, the treasury from its own row, BIN pending until DSCC gives it). (7) The form fee is no longer subject to VAT by default (seed and, once, the existing demo rows). (8) Receipts and invoice PDFs name the payee in both languages.
**Review of W3.1 (independent) changed three things:** verifying a bank slip, reversing a payment, recording cash and the mock-pay action now all need the payee's permission **inside the services** (the system's counter submission bypasses it explicitly with `enforce_payee=False`); reports of revenue and the Mushak register apply the same payee scope for the Police organisation; the Mushak backfill continues the treasury's own sequence after the numbers its old Mushaks already used, and only the form-fee version in force loses its VAT flag. A pay order's scan can be uploaded on the counter page but stays optional (a paper order may not be at hand), and a reversed pay order cannot be recorded again.
**Consequences.** Real adapters for the new channels are phase I; the logo is a key (a coloured badge with the first letters until DSCC gives brand files); the treasury's BIN and address are DSCC data. Existing issued Mushaks were backfilled to DSCC (or the treasury for fitness invoices); the Mushak unique key became (payee, fiscal year, seq).

### ADR-W-011 Driver licence management (W9.2)

**Context.** DSCC issues a City Corporation driver licence separate from the BRTA licence.
**Decision.** `DL-YYYY-NNNNNN` with a validity setting (default 1 year) and a PDF; no fee now (the fee type exists at 0, inactive); the mandatory requirements are set in DSCC settings and none is mandatory by default. The driver profile lists every vehicle driven, cases and accidents.
**Consequences.** Supersedes the DRIVER_CARD application type for new work.

### ADR-W-012 Enforcement cases and accidents (W10.1–W10.2)

**Context.** Police need to record Rule 19 offences and Rule 18 accidents; the old P6.x prompts are superseded.
**Decision.** Police case officers file cases (offence types from Police settings, fines per offence, payee Government treasury) on a vehicle, driver or owner with evidence; statuses FILED → SETTLED, FORWARDED_TO_COURT or WITHDRAWN; fines are paid through the W3.1 channels. Accidents reach DSCC automatically through the notification matrix. Violation history shows on all three profiles. It is a web feature now; a Flutter mobile app (phase M) will use the same API.
**Consequences.** Refunds and fine payment depend on W3.x.

### ADR-W-013 Retirements and repo tidy before Revision W (W0.2)

**Context.** Revision W makes some Revision R settings meaningless: QR codes no longer carry a signature, first-issue documents are free, seats come from the manufacturer's allowed capacities, and the dev-only senior role existed only to try escalation.
**Decision.** Remove the `QR_SIGNING_PRIVATE_KEY` setting and the `fleet_qrtoken.signature` column; delete the rules `SEAT_CAPACITY_DEFAULT`, `FIRST_ISSUE_PRINT_FEES` and `RENEWAL_INCLUDES_PRINT_FEES` and the code that read them (seats must be given; the registration and renewal invoices carry no print lines; yearly renewals and first plate/card/Blue Book are free; a later reprint is still a paid, gated `PLATE_PRINT` / `CARD_PRINT` invoice from R5.2/R5.3); remove the dev role `senior_approver` and user `approver.senior` from the seeds (tests use a helper role ranked above `approver`); keep `GARAGE_LICENCE` in the enum but hide it from the UI. `claude-code-autopilot/` is untracked and git-ignored; `dist-release/` and `admin_credentials.md` were already git-ignored. Both migrations are reversible (`core/0010`, `fleet/0012`).
**Consequences.** An application invoice is now form + registration fee (+ VAT). Existing `.env` files may still contain `QR_SIGNING_PRIVATE_KEY`; it is ignored. The dev database keeps its old `approver.senior` account until it is deleted by hand.

### ADR-W-014 Organisation kinds on roles, the role mapping, delegation and the trigger as built (W1.1)

**Context.** ADR-W-001 adds organisations. The prompt asked for a database check on role kinds, a mapping of the Revision R roles, delegation to organisation admins and a super admin from `.env`.
**Decision.** (1) `iam_user.organisation` is required for everyone (citizens belong to CITIZEN; `User.save` fills DSCC for staff when none is given). (2) A role has `organisation_kind` DSCC, POLICE, MANUFACTURER or SYSTEM; SYSTEM (super admin) is held by the system owner, DSCC. The rule is enforced in the services and by a PostgreSQL trigger on `iam_userrole`, `iam_user.organisation_id` and `iam_role.organisation_kind` (a plain CHECK cannot span tables). (3) The Revision R role codes are renamed by data migration `iam/0009` (and in the seeds, the policies, the notification audiences and every test); users of police roles move to the Police organisation, and a DSCC account that also held police roles loses those assignments; `officer` and `auditor` stay DSCC roles; new roles `collection_desk`, `report_viewer`, `police_admin`, `police_operator`, `manufacturer_admin`, `manufacturer_user` are added. `dscc_admin` keeps every permission until W1.2 splits the settings groups. (4) Delegation: an organisation admin sees and changes only their own organisation's users and roles (others are 404), creates roles only of their own kind and cannot give permissions they lack; only the super admin creates organisations or edits another kind's roles. (5) Organisation-owned data is filtered by `scoping.organisation_queryset`: the super admin and DSCC see all rows, others only their own organisation's. (6) `SUPER_ADMIN_EMAIL` / `SUPER_ADMIN_PASSWORD` are applied by the one-shot `seed-admins` service (`seed_super_admin`); production keeps `bootstrap_admin`. (7) Seeded DSCC administrators no longer hold the police chain roles; they act on those steps through the administrator override (ADR-R-022), and the e2e helpers skip granting police roles.
**Consequences.** A citizen can never hold a role. Anything that creates users with roles (seeds, test helpers) must put the user in an organisation of the role's kind (`apps.iam.testing.organisation_for_role`). Existing Revision R e-mail local parts such as `reviewer@dscc.local` are unchanged. `POLICE_DIVISION` scopes cannot be granted until W6.1 supplies the divisions.

### ADR-W-015 Versioned master settings, registry and per-group permissions as built (W1.2)

**Context.** REVISION_W §7 splits master settings into DSCC, Police and System areas, each changed from a date with a reason and only by its own admin. `core_setting` was a flat key-value table with unique codes and a handful of readers.
**Decision.** (1) `core_setting` becomes the versioned table (`owner_org`, `effective_from`, `effective_to`, `reason`; `code` repeats; no two versions of a code overlap, enforced by an exclusion constraint). (2) `core/settings_registry.py` defines every generic key (type, default, choices, bounds, labels, group, permission); a new key is one line there. (3) `core/settings_store.py` reads (`get_value(code, on)`, `row(code, on)`); `core/settings_services.change_setting` changes a registry key from a date (today or later, never the past) by reusing `core/versioning`, with a dry run and a `CONFIG_CHANGE` audit row; the version in effect is closed, never edited, except that a version starting today may be corrected the same day. (4) The existing structured settings (number format, plate, card, signatory, BIN, chassis fields) keep their own pages and permissions but now read and save through the store (`save_current`: from today); they are listed in the registry as `managed`. (5) Permissions: one per group (`settings.dscc.registration|citizen|licence`, `settings.police.fitness|countersign|assignment`, `settings.system`); the API shows a caller only the settings they hold the permission for (others are absent, a 404 on their URL). (6) `dscc_admin` loses the Police and System settings (it still holds everything else); `police_admin` gets the Police ones and not `page.settings`; org admin roles receive new default permissions on every seed. (7) The hub shows a DSCC, Police and System tab, each only when the user may change something in it.
**Consequences.** `Setting.objects.update_or_create(code=...)` no longer works: use the store. Later sub-phases add keys in the registry (one line) and read them with `get_value`. The port and adapter keys are recorded and audited now; W1.3 and the adapter sub-phases act on them. Audit of Phase W1: the reason is optional for registry changes (the field is always offered and stored, audited); making it mandatory for regulated keys is a policy choice for DSCC. `FITNESS_VALIDITY_MONTHS` exists both as a registry key and as the regulatory rule of the same meaning; W6.x must read one of them and drop the other (see TODO follow-ups).

### ADR-W-030 Fitness renewal, police dashboard and map (W6.3)

**Context.** REVISION_W §2: before the fitness certificate ends the owner is told to pay the fitness fee and book an inspection; the same inspection and countersign give a new Form-4; an expired fitness means the vehicle may not operate. The police get their own dashboard and map, cut by division. The prompt leaves open how a renewal fits the application engine, how early it may start, and what an expired vehicle may still do.

**Decision.** (1) `ApplicationType.FITNESS_RENEWAL` (kind `FITNESS_RENEWAL`, number `FIT-YYYY-NNNNNN`, `root_application` = the vehicle's original application). Its chain (`seed_policies`) is FITNESS_FEE → BOOKING → INSPECTION → COUNTERSIGN → FITNESS_DOCS: the W5.1 police stages reused as they are, no DSCC step and no decision. When the last stage ends the application goes `FITNESS_COMPLETED → COLLECTED` (a new allowed transition) with `decision APPROVED`; nothing is registered, issued or collected and the owner is told by the existing `fitness.countersigned` message. (2) It never counts against the owner's NID limit or a zone quota (`limits`, `selectors.open_applications_of`, the zone usage in Form-1 exclude the type). (3) Window: a renewal may start from the largest value of the Police setting `FITNESS_RENEWAL_REMINDER_DAYS` (default 60, 30, 7) days before `valid_until` and at any time after it; earlier is `FITNESS_RENEWAL_TOO_EARLY` with the date it opens; one open renewal per vehicle (`REQUEST_OPEN_EXISTS`). (4) Reminders: the job `compliance.fitness_renewal_reminders` (03:00) sends the event `fitness.renewal_due` once per certificate and threshold, only the nearest threshold when days were missed, none while a renewal is open or after the end (the existing `fitness.expired` message follows). (5) Expired is not legal: `eligibility` already needs a VALID certificate, so an expired vehicle is `NO_VALID_FITNESS` until a renewal is countersigned; the renewal itself is allowed while expired. (6) The inspection of a renewal is kind `ANNUAL` (`APPLICATION_KINDS` now includes it) and a failed inspection of an earlier application never turns a new application's first inspection into a re-inspection (`_reinspection_needed` looks only at the application's own inspections when it has one). (7) The new certificate is valid from the countersign day for `FITNESS_VALIDITY_MONTHS`; early renewal does **not** carry over the days left on the old certificate (a policy choice DSCC/Police may change). (8) Police dashboard and map (`page.police_dashboard`, `GET /police/dashboard/`, `GET /police/map/`): every number is cut by the `POLICE_DIVISION` scope (`ALL` sees every division, any other scope type sees nothing); a vehicle belongs to the division of its primary garage's ward; the map pins garages (a vehicle has no position of its own) coloured by the worst fitness state of the live vehicles kept there, draws each division as the union of its wards, and shows inspection places (new `police_inspection_place.latitude/longitude`, both or neither). Cases and fines are not here until W10 (`cases.available=false`).

**Consequences.** DSCC's own renewal fee (RENEW_2P/4P, cycles) is separate and unchanged. KPIs that count applications by decision now include renewals (approved renewals are applications approved); W7 reports may want to split them. A counter renewal needs `page.vehicles` and `application.create_counter`, which only administrators hold today; owners use the citizen portal.

**Audit of Phase W6 (2026-11-27), additions to ADR-W-028, -029 and -030.** (1) A vehicle whose certificates are all revoked may renew (state `NONE`): the renewal is its way back; `FITNESS_RENEWAL_NO_CERTIFICATE` is removed. (2) An early renewal leaves the old certificate VALID until its date; it no longer triggers a renewal reminder or the `fitness.expired` message once a later certificate is valid. (3) An owner may withdraw a fitness renewal whose countersign was refused (nothing waits for the Traffic Division; re-inspection may be off), so a renewal cannot stay open for ever. (4) `start_inspection` refuses an application in `FITNESS_FAILED` (`REINSPECTION_BOOKING_REQUIRED`): after a failure the chain reopens only when the police confirm the citizen's new booking; the `reinspect` shortcut no longer bypasses it. (5) No second booking while an inspection of the application is started and not completed; confirming a booking whose held slot has begun is refused (`SLOT_PAST`); writing an inspection place needs `division.manage` over its division; a PDF failure never undoes a countersign. A suspended registration may still renew its fitness (it cannot operate until reinstated).

### ADR-W-031 Registration fee deadline, straight-through, garage change, appeals, refund request (W7.1)

**Context.** REVISION_W §2 steps 8–10: after the countersign the registration fee (by the chassis seats, + VAT) is due; payment starts the 30-working-day clock and sends the application to DSCC verification, then the CRO. The DSCC settings for a fee deadline, a reminder and an automatic cancel existed since W1.2 but nothing read them; the straight-through setting read results stored at submit; a verification officer could not change the garage; an appeal overturned at the verification step skipped it; a rejection after payment started no refund.

**Decision.** (1) `workflow/regfee.py`: the registration-fee invoice gets its due date from `REG_FEE_DEADLINE_DAYS` (0 = no deadline, nothing acts); the daily job `workflow.registration_fee_deadlines` (07:30) sends **one** reminder when the due date is `REG_FEE_REMINDER_DAYS` away (`application.reg_fee_due_soon`, claimed with a conditional update on `workflow_application.reg_fee_reminded_on`, `workflow 0016`) and, with `REG_FEE_AUTO_CANCEL`, cancels an unpaid application after the due date (state `CANCELLED`, unpaid invoice cancelled, chassis freed, audited, `application.reg_fee_cancelled`); history is kept, a paid or **part-paid** application is never touched by the job (a part-paid invoice holds the applicant's money: an officer decides), one application's failure never stops the rest, and the job locks the invoice before the application like a payment does. The deadline counts calendar days (the 30-day decision clock counts working days). The 30-working-day clock is unchanged (starts when the fee is paid). (2) `billing.capacity_of` no longer guesses 4 seats: with no seats known it raises `REG_FEE_CAPACITY_UNKNOWN` (the database already allows only 2 or 4 seats). (3) Straight-through runs every automatic check again at the verification step and skips a human only when all checks pass or do not apply **and `NID_MOCK` itself passed**: a skipped or failed NID check never skips verification. A verification officer can also run the checks again (`POST /workflow/applications/{id}/recheck/`). (4) Garage change: `application.change_garage` (verification officer, DSCC admin) lets the officer holding the open task pick another **approved** garage with a reason (`POST …/garage/`, options at `GET …/garage-options/`); only while the application is under DSCC verification (the CRO does not change garages); the target must be approved and active and, if it is in another zone, that zone's quota must not be full; the vehicle's garage link is closed and a new primary opened, the vehicle's and the application's operating zone follow the garage (Rule 9(2)), so a garage in another zone hands the application to that zone's officers (an open task named for one officer goes back to the role); audited and shown in the events. The police division is not re-routed: the inspection is already done. (5) An appeal overturned reopens **the step whose officer rejected** (verification or CRO), with a new task excluding that officer, the steps after it waiting again, every change audited (it was a silent `.update()` that always reopened the final step). (6) A rejection (not a failed fitness) after the registration fee was paid asks to give the fee back: `finance.refunds.request_for_rejection` creates a `REQUESTED` refund for the whole payment, requested by the rejecting officer, decided by an administrator (maker-checker unchanged); an overturned appeal denies the still-open request with a note, and a refund of a rejected application cannot be **approved** while the appeal window is open or an appeal is waiting (`REFUND_APPEAL_OPEN`). Fitness, form and other fees are not refunded by this path. (7) The review screen of both DSCC steps shows the decision clock, the automatic checks (with "run again"), the status history and the garage change.

**Consequences.** A garage change can move an application out of the acting officer's zone: they lose sight of it (by design). A reversed form-fee payment still does not cancel the application number (finance hook, later). The registration-fee reminder is one message per application, not a series.

### ADR-W-032 Issuance by zone source, the Form-3 plate, free first documents, the OTP handover (W7.2)

**Context.** REVISION_W §2 steps 11–12 and §3: on approval the system issues the number, plate, card, Blue Book and QR, free at first issue, and fills the registration number into Form-4 and Form-1; an officer hands the documents over with a one-time code. The settings `ZONE_SOURCE`, `CITIZEN_CAN_DOWNLOAD_CARD` and `CITIZEN_CAN_DOWNLOAD_BLUEBOOK` existed since W1.2 but nothing read them; the collection step was finished by a click or a helper.

**Decision.** (1) **Zone source:** issuance takes the zone from `ZONE_SOURCE`: `GARAGE` (default, Rule 9(2)) = the zone of the vehicle's current garage ward, `OWNER_ADDRESS` = the zone of the application's registration ward (each falls back to the other, then to the application's zone). Only the *zone* (letter, colour, quota) follows it; the two ward digits keep their R5.1 rule (the registration area's ward). (2) **Plate template:** DSCC setting `PLATE_TEMPLATE` = `DSCC` (yellow, default) or `FORM3` (Gazette Form-3: white text on the zone colour, `E-RICKSHAW`, `[City]-[Area code]-[Number]` as printed in the registration's plate number, QR); the print and the settings preview use it, and the print's settings snapshot records it. (3) **Free first documents:** the first plate and the first card of a registration need no print fee whatever the fee table says (the Blue Book is never charged); only a reprint pays `PLATE_PRINT` / `CARD_PRINT`, and only when configured. The R5.2 rule that the registration invoice pays for the first print is superseded: a paid print-fee line left on an invoice covers one reprint. (4) **Numbers on forms:** `regenerate_documents` makes the Blue Book and Form-4 again and also Form-1 (new item "নিবন্ধন নম্বর", blank before issuance). (5) **Handover:** permission `registration.handover` (collection desk, DSCC admin); table `fleet_document_handover` (append-only log: items, officer, times, channel, masked contact, resends, wrong tries; one open and one delivered per registration); the code is the new `HANDOVER` purpose of `iam_otp` (same TTL, six digits, five tries, resend after a minute, five an hour as W2.1); an officer chooses EMAIL or SMS (the owner's recorded contact, shown masked), the owner tells the code, the officer ticks plate / card / Blue Book (only printed or existing ones) and others and verifies: the handover is DELIVERED and the COLLECTION step finishes, the application is COLLECTED, the owner gets `registration.handed_over`. A code made for another handover of the same owner is refused. The COLLECTION step carries the gate `HANDED_OVER`, so it cannot be approved by a click; `make simulate-application` and tests use `handover.complete_simulated` (no code, dev only). (6) **Citizen visibility:** the citizen API and portal offer the card and the Blue Book only when `CITIZEN_CAN_DOWNLOAD_CARD` / `CITIZEN_CAN_DOWNLOAD_BLUEBOOK` are on (off by default; error `CITIZEN_DOWNLOAD_OFF`); the plate download is unchanged.

**Consequences.** The owner's contact is the one recorded on the person (a code sent to it proves who holds it); there is no separate "verified contact" flag. A reprint of the plate or card is still charged. Existing plate and card tests were moved to the new rule (first print free, reprint pays).

**Audit of Phase W7 (2026-11-28), additions to ADR-W-031 and ADR-W-032.** (1) The nightly registration-fee job never cancels an invoice that has a payment still on its way (initiated or pending): a later success on a cancelled invoice would be an unrefundable overpayment; a failed reminder gives its claim back. (2) The `FEE_PAID` gate of the CRO reads the **registration-fee invoice itself** (a reversed payment re-opens it and the CRO cannot approve); the 30-working-day clock still counts from the first payment. (3) The refund request on a rejection covers every paid instalment, each for what is left of it (a partial refund already made is deducted). (4) A garage change locks the target zone before the quota check and returns claimed and named tasks to the role. (5) An overturned appeal brings back every cancelled step from the reopened step's number on, siblings included. (6) The handover checks **its own** code (`iam.otp.verify_id`): another code of the same contact is never touched or burnt; five wrong tries in one handover (new codes included) close it (`HANDOVER_LOCKED`) and the officer starts a new one. (7) Handover actions are scoped by `registration.handover`, not by the vehicles page. (8) `seed_policies` also puts the `HANDED_OVER` gate on the COLLECTION steps of applications already on the way. (9) `workflow/zones.py` is the one place that says which zone an application is issued in; the quota gate at the final approval and issuance both use it.

### ADR-W-033 Citizens sign in without an authenticator code (FX2, D8)

**Context.** ADR-W-016 gave citizens username + password and bound `citizen-portal` to `dscc-staff-browser`. Its TOTP step ran for every login **without** `mfa-exempt-e2e` (a negated role condition), so citizens were forced to set up an authenticator after the password and could not sign in. The W2.1 browser tests had not been run.

**Decision.** (1) One flow stays. The TOTP step has two negated role conditions, so the code is asked unless the login holds `mfa-exempt-e2e` **or** `citizen`. A login with neither mark is asked (fail closed). (2) Only citizen code gives `citizen`: sign-up and counter accounts (the account is not kept if marking fails), `seed_dev_users` for its citizen, and the one-off `mark_citizen_logins` for older accounts. (3) A login with an authenticator, or waiting to set up one or a password (`looks_like_staff_login`), is never adopted by a counter account nor marked by the backfill. (4) `seed_super_admin`, `seed_admins`, `bootstrap_admin` and `seed_dev_users` remove the mark when they turn an existing login into staff. (5) `configure.sh` changes a running realm in a fixed order (role, step created disabled, its settings, enable) and fails if the result differs.

**Rejected.** A password-only flow for `citizen-portal`: both portals share the Keycloak SSO cookie, so staff could sign in there with a password and open the officer portal without TOTP.

**Consequences.** A role condition that names a missing role counts as not met, which switches TOTP **off** for everyone: never delete or rename the realm roles `citizen` or `mfa-exempt-e2e`. Nobody may give `citizen` to a staff login by hand (docs/SECURITY.md checklist). The super administrator keeps TOTP, also when acting as a citizen. A citizen who had already set up an authenticator keeps being asked for it.

### ADR-W-034 Renewals: request number, open invoices, reinstatement (FX3, W8.2)

**Context.** The check of W8.2 found: no `REN-` number for a yearly renewal; cancellation left invoices of future years payable; a transfer left the coming year's bill with the old owner; a suspension could not be lifted although the owner's message said it could.

**Decision.** (1) The renewal request number lives on the cycle (`compliance_annualcycle.request_no`, series `REN-YYYY-NNNNNN`), linked to the vehicle's original application through the registration. A renewal is **not** an `Application` row: it has no steps, no officer decision and must not appear in application lists, limits or SLA figures. (2) `cycles.close_cycles` and `cycles.move_future_invoices` are the only places that waive years or move bills (rules in BUSINESS_RULES §4.3). (3) Reinstating uses the same authority as suspending (`registration.suspend`); no new permission. (4) Every nightly compliance job runs one record per transaction: a failure is logged, counted and does not stop the run.

**Consequences.** If DSCC wants renewals to be applications (with their own page and tracker), the number can move to an application later. Years already waived keep their old invoices (no back-fill). Cycles opened before this change have no number.

### ADR-W-035 Services after registration as the W8.1 prompt asks (2026-11-30)

**Context.** W8.1 was first built for counter staff only and left transfer on the P3.5 chain (no fee, verification officer then CRO). The prompt and REVISION_W §3 ask for a fee and DSCC verification only. The human decided to follow them.

**Decision.** (1) `TRANSFER` uses the service chain: fee `TRANSFER` (default 500 + VAT), then one verification step with the gate `DOCS_VERIFIED`. `seed_policies` replaces an older chain with a new version; requests on the way keep their steps. `seed_fees` prices the old "pending" row only if nobody has edited it. (2) The officer sees the old and the requested values; the old ones are stored on the request. (3) An owner or driver change issues a new Blue Book. `SERVICE_DOCS_FREE` decides whether the one reprint of the card (and of the plate after a new number) is free. (4) A ward change formats the plate number again with the same serial and keeps the old one (`fleet_registrationnumberhistory`). (5) Owners ask for the services in the portal; a new driver is named by NID, rate-limited, and the owner is shown only the masked NID until DSCC approves, so the portal cannot be used to turn an NID into a name. (6) With the human's approval, the `__latest__` dependencies of `enforcement 0001` and `0002` were fixed to the versions of their time: they made every later migration of six apps a dependency of an applied migration, so existing databases could not migrate. No table or data changed.

**Consequences.** A transfer no longer has a second officer. The fee of a transfer is billed to the new owner (the applicant, as in P3.5): the old owner who starts it in the portal does not see it there. The refusal messages for a driver named by NID (for example too young, or driving elsewhere) still tell the owner something about that person.

### ADR-W-036 Backend tests run in parallel (2026-11-30)

**Context.** The backend suite ran one test at a time and used one of the laptop's 8 CPU threads; with coverage it took 64 minutes. The human approved changes that make it faster.

**Decision.** (1) `pytest-xdist` 3.8.0 (development only); `make test-be` and `make ci` use every thread (`-n auto --dist worksteal`); each worker has its own test database. `PYTEST_WORKERS=0` turns it off. (2) `libharfbuzz-subset0` in the backend image: WeasyPrint warned that it was missing and fell back to fontTools (the image is also the production image). (3) Browser tests stay at one worker: every spec signs in as the same officer and shares one mailbox, Keycloak session and database. (4) Coverage already used its fast `sys.monitoring` engine: nothing changed there.

**Consequences.** First measurement: 2156 passed, 4 skipped, 16 minutes, coverage 93.60 % (one at a time: 2155 passed, 1 failed on a test since fixed, 4 skipped, 64 minutes, 93.59 %). That run also had `performance` power mode and the new library, so the gain cannot be split between the changes. One clean run does not prove that no test depends on order: such a failure is fixed in the test. A rebuilt image is needed (`docker compose build backend`). The slowest tests are the migration reversal tests (up to 85 s each under load).

**Amendment (2026-11-30).** The human asked that every session use the whole machine for `make ci` and e2e. `make ci`, `make test-be`, `make test-fe` and `make e2e` now run through `infra/scripts/full-speed.sh`, which holds the performance power mode for the run when on mains (`FULL_SPEED=0` turns it off) and passes the exit code on; `make lint` runs the backend and frontend checks side by side. No new dependency. Containers have no CPU or memory limits. The e2e specs stay at one worker until they are shown to be independent.


### ADR-W-037 A manual cancellation keeps its two approvals (2026-11-30)

**Context.** W8.2 says DSCC officers can "suspend or cancel a registration manually with a reason". Suspend is one officer's immediate action. Cancel was already an application: an officer starts it with a reason, an officer approves, then the CRO.

**Decision** (the human's). Cancellation stays an application with two approvals. A cancelled registration cannot be reinstated and its QR stops working, so one person must not be able to do it alone. Suspend stays immediate, because it can be lifted.

**Consequences.** "Manually, with a reason" is met by the officer starting the cancellation; it takes effect when the CRO approves. The same chain serves an owner's own cancellation request.

**Correction (2026-11-30, Phase W8 audit, the human's decision).** "One person must not be able to do it alone" holds only for a person with one of the two roles. A DSCC admin or super admin, who may act on any task, can start a cancellation and approve both steps, and so can a user who holds both the officer and the CRO role. This is kept on purpose; the audit log shows who did each step.

### ADR-W-038 Decisions of the Phase W8 audit (2026-11-30)

**Context.** The independent audit of W8.1 and W8.2 (`docs/reports/audit-phase-W8.md`) found rules the documents did not settle. The human decided four.

**Decision.** (1) A renewal year counts any countersigned fitness certificate that is still valid on the year's first day, or a later one issued during that year. The earlier "issued within N days before the year" window refused certificates renewed on time, because a fitness renewal is timed by the old certificate and not by the registration anniversary. (2) Both counter roles use the services: `officer` gets `application.create_counter`, `data_entry_operator` gets `page.vehicles`. (3) The admin override stays for cancellations: see the correction to ADR-W-037. (4) A change of the owner's name needs an uploaded document that the officer marks verified; address and battery changes need none. (The question put to the human also named parents' names; the service cannot change those, which was said to the human afterwards.)

**Made while fixing, without a question.** The approval checks of a request are fixed by its type in the code and added to whatever its policy step lists, so requests already open are covered and an edit of the policy cannot drop them. Only requests nobody has paid for are withdrawn automatically; money is never dropped by a job.

### ADR-X-001 The start-of-session command is `/catchup`, not `/resume` (2026-11-30)

**Context.** X0.2 and the playbook named the new project command `/resume`. Claude Code has its own `/resume` (reopen an earlier conversation), which was expected to take its place. This was not tried before deciding.

**Decision (the human).** The command is `/catchup` (`.claude/commands/catchup.md`). `README_X.md`, `docs/REVISION_X.md`, `docs/prompts/X_PLAYBOOK.md` and the X0.2 prompt use the new name.

**Consequences.** Every Revision X session starts with `/catchup` and ends with `/handoff`.

### ADR-X01 No masking anywhere (2026-11-30)

**Context.** DSCC wants nothing hidden from its staff.

**Decision (agreed for Revision X, `docs/REVISION_X.md`).** Staff screens, PDFs, reports, exports and the audit log show NID, mobile, email and address in full. The reveal flow and the permissions `person.view_full_nid` and `person.view_mobile` are removed. Secrets (passwords, one-time codes, tokens, keys) stay hidden. NIDs stay encrypted at rest (encrypted + hash) and never go into URLs or cache keys. Citizens see only their own records and every refusal to them is neutral.

**Consequences.** Built in X2.1 (2026-12-01); how the points the prompt left open were settled is ADR-X24. Replaces the display and redaction parts of ADR-007 and ADR-R-005; encryption at rest stays.

**What X2.1 removed (the list).** Helpers `pii.mask_nid`, `pii.mask_optional_nid`, `pii.mask_mobile`, `pii.redact`, `contact.mask`, `notify.serializers.mask_address`, `core.serializers.MaskedField`; the setting `AUDIT_REDACT_FIELDS`; the endpoint `POST /person/persons/{id}/reveal-nid/` with `services.reveal_nid` and the message `REVEAL_REASON_REQUIRED`; the permissions `person.view_full_nid` and `person.view_mobile` (migration `iam 0015` removes every grant and deactivates them); the API fields `nid_masked`, `owner_nid_masked`, `mobile_masked`, `payer_masked` and the inspection context's `nid.masked` (now `nid`, `owner_nid`, `mobile`, `payer_name_bn/en`, `nid.nid`); the masked forms on the Blue Book, Form-1, receipt, invoice and Mushak-6.3 PDFs, the OWNERS report (`nid_last4` column → `nid`), the delivery log, the handover and OTP contact hints, the paper-form report, the duplicate-phone command and the payment scrub of `msisdn`; the frontend `MaskedNid` (now `NidValue` with a copy button) and the `•` check in the person form.

### ADR-X02 Invented but realistic sample data (2026-11-30)

**Context.** Data that looks artificial (a 999 prefix) does not show the system as it will be used.

**Decision (agreed for Revision X, `docs/REVISION_X.md`).** Sample and test data are invented but realistic: NIDs of 10, 13 or 17 digits with no 999 prefix, Bangla names, `01XXXXXXXXX` mobiles, real-looking addresses. Never real people.

**Consequences.** Replaces the 999 rule of ADR-R-007. The mock NID portal already accepts any valid length; its seeded records still start with 999 until new starter data replaces them.

### ADR-X03 One shared licensing engine (2026-11-30)

**Context.** Manufacturer, driving and garage or charging licences need the same record, applications, appointments, checklists and committees.

**Decision (agreed for Revision X, `docs/REVISION_X.md`).** One `licensing` app holds licences, appointments, scored checklists and committees; the modules build on it. Licence applications pay the fee first and run on the existing workflow engine.

**Consequences.** Built in X3. New module apps are separate; existing working code is not moved.

### ADR-X04 Per-NID limits with a national hub (mock) (2026-11-30)

**Context.** Limits must hold across city corporations without sharing personal data.

**Decision (agreed for Revision X, `docs/REVISION_X.md`).** Limits per kind come from master settings (e-rickshaws 5 under Rule 4(8), WARN or BLOCK; one driving, garage, charging point and manufacturer licence, BLOCK). Only NEW and REGULARISE applications count toward the e-rickshaw limit. Each deployment reports counts per NID hash and kind, hashed with a national pepper shared by all cities, to a hub inside the mock NID service. Only hashes and counts are exchanged.

**Consequences.** Counting allowlist in X1.1; hub in X2.6.

### ADR-X05 DSCC e-rickshaw driving licence, not BRTA; driver card retired (2026-11-30)

**Context.** DSCC licenses e-rickshaw drivers itself.

**Decision (agreed for Revision X, `docs/REVISION_X.md`).** One DSCC driving licence per NID: verification, learner permit, exam, fee, issuing officer; the licence says it is not a BRTA driving licence. The driver identity card is retired for new work and old cards stay readable.

**Consequences.** Built in X6. Replaces ADR-W-011 where they differ (it has a fee, an exam and a learner permit).

### ADR-X06 The committee is an organisation (2026-11-30)

**Context.** Manufacturer decisions are made by members from several bodies.

**Decision (agreed for Revision X, `docs/REVISION_X.md`).** A new Committee organisation kind holds outside representatives; members may also be DSCC or Police users. An administrator forms committees with a chairman and a member-secretary; every vote and remark is recorded and the minutes are a PDF; the quorum is a setting.

**Consequences.** Built in X3.4.

### ADR-X07 No manual chassis or garage entry; the citizen chassis check is silent (2026-11-30)

**Context.** Hand-typed chassis and garages bypass approval, and a talking lookup reveals which vehicles exist.

**Decision (agreed for Revision X, `docs/REVISION_X.md`).** No manual chassis entry and no manual garage creation anywhere. A citizen gives the chassis number with a sale code, or is the recorded buyer; the system accepts or refuses without saying why. Repeated failures freeze the chassis (a setting) and alert DSCC and Police. Officers see the full status.

**Consequences.** Manual entry removed in X2.2; sale codes and freezing in X5.4. Replaces the manual-entry flag of ADR-R-006.

### ADR-X08 The driver is optional (2026-11-30)

**Context.** Not every owner has a named driver at registration.

**Decision (agreed for Revision X, `docs/REVISION_X.md`).** An application may have no driver, online and at the counter; the Blue Book and card say "চালক নেই".

**Consequences.** Built in X2.2.

### ADR-X09 City identity is configuration (2026-11-30)

**Context.** Another city corporation should be able to deploy the same software.

**Decision (agreed for Revision X, `docs/REVISION_X.md`).** City name, code, logo and address are settings; "Dhaka South" means DSCC.

**Consequences.** Built in X2.5.

### ADR-X10 Two Claude accounts, one repository as the memory (2026-11-30)

**Context.** Two accounts work on the same laptop, one at a time, and neither remembers the other's session.

**Decision (agreed for Revision X, `docs/REVISION_X.md`).** `CONTEXT_CLAUDE.md` (system map and handoff log), `STATUS.md` and `TODO.md` are the shared memory. Every session starts with `/catchup` and ends with `/handoff`. Account A builds; account B reviews ★ sub-phases and audits phases. One branch, `master`.

**Consequences.** Built in X0.2 (command name: ADR-X-001).

### ADR-X12 No exceptions to "no masking" (2026-11-30)

**Context.** X0.3 left open whether two places outside staff screens stay masked: the public receipt page and the NID a citizen sees for a driver being added. The agent recommended keeping both.

**Decision (the human: "make sure there will be no masking").** Neither stays masked. X2.1 shows both in full. The driver's name stays hidden from the citizen until approval, as now: that is access control, not masking. Secrets stay hidden and NIDs stay encrypted at rest and out of URLs (ADR-X01).

**Consequences.** Anyone holding a public receipt link will see the payer's details without signing in. The citizen sees the full NID that they typed themselves. Built in X2.1; until then the code masks.

### ADR-X13 Backend tests use one worker per CPU thread (2026-11-30)

**Context.** The human asked that test runs use the whole laptop. `pytest -n auto` (ADR-W-036) started 4 workers on 4 cores / 8 threads, because `psutil` makes xdist count physical cores.

**Decision.** `PYTEST_WORKERS ?= logical` in the Makefile (8 workers here). Measured on the full suite with coverage: 781 s against 885–919 s in four runs with 4 workers; 2195 passed, 4 skipped, coverage 94 % in both; average CPU 91 %, peak RAM 16 of 30 GB, no swap. One 8-worker run so far.

**Consequences.** `PYTEST_WORKERS=auto` or `0` still works. Browser tests stay one at a time (shared officer, mailbox and database).

### ADR-X14 All phases run on account A (2026-11-30)

**Context.** ADR-X10 and the playbook give reviews of ★ sub-phases and phase audits to account B.

**Decision (the human).** They use account A for all phases unless they need to change.

**Consequences.** Replaces the account split of ADR-X10; the repository stays the shared memory. Reviews and audits are still required, run on A in a fresh session with the read-only agents, which is less independent than a second account. The X0 exit check "`/catchup` from both accounts" stays pending.

### ADR-X15 Run only the checks a change needs; no daily e-mail cap on Mailpit (2026-12-01)

**Context.** The X0 audit took 1 h 51 min: about 55 minutes waiting for the daily e-mail cap, which also counted Mailpit mail, and two full `make ci` runs although X0 changed no application code.

**Decision (the human approved).** `AGENTS.md` §10a "Which checks to run": documents-only changes (`*.md`, `.claude/`) need `make hygiene` and a link check, not `make ci`; a green result is reused when only such paths changed since the tested commit; nothing is run twice; `make e2e` runs only for app or test-setup changes or when asked. The daily e-mail cap is not applied when `EMAIL_MODE=mailpit` (every other mode keeps it; the per-minute cap stays). Browser sign-up steps fail at once on a 429.

**Consequences.** Changes the gate of ADR-029 for documents-only work. A reused result does not notice changes in data, services or the date. No pre-check of the e-mail limit was added to the browser tests: with Mailpit the cap can no longer block them.

### ADR-X16 Throttle rates are environment settings (X1.1, 2026-12-01)

**Context.** X1.1 asks for API throttles with rates "from settings". The master settings registry holds DSCC, Police and System values that administrators change by date; DRF reads throttle rates from Django settings.

**Decision.** `API_RATE_USER` (600/min), `API_RATE_ANON` (60/min) and `CITIZEN_STEP_RATE` (60/min) are Django settings from the environment (`.env.example`). They are technical protection, not regulated values. The neutral citizen refusal text is a master setting (`CITIZEN_NEUTRAL_REFUSAL_TEXT_BN/EN`, DSCC citizen group). The health endpoints, the public zone list (cached, many citizens behind one address) and the development mock checkout are not throttled.

**Consequences.** Changing a rate needs a restart, not the Settings page.

### ADR-X17 NID tries have their own throttle; citizen chassis search needs the whole number (X1.1 review, 2026-12-01)

**Context.** The independent review of X1.1 found that one step call could test four NIDs, and that the citizen chassis search listed other chassis with their motor numbers and states.

**Decision.** An online step looks up at most two drivers, and a step that sends an NID counts against `CITIZEN_NID_TRY_RATE` (20/hour, environment setting, like ADR-X16). The citizen chassis search needs the exact whole number and returns only a pickable chassis without motor number, status or reason (the human chose to harden it now rather than wait for X2.2).

**Consequences.** Citizens can no longer search by part of a number; X2.2 adds the sale code.

### ADR-X18 Garage places and the approval gate (X1.2, 2026-12-01)

**Context.** X1.2 fixes G4-1 to G4-5 and adds an APPROVED gate. Some cases were not in the prompt.

**Decision.** (1) Places are freed in `workflow.transitions.set_state`, the one way a status changes, only for NEW/REGULARISE and only without a live registration. A cancelled registration frees its place too. (2) An overturned rejection takes the place back; if the garage filled up, the appeal note says to assign another garage on the vehicle page. (3) The gate is implicit on the deciding step (`is_final`), so no policy edit removes it. (4) Capacity 0 means no limit, as before. (5) The garage row is locked after the vehicle row: person → zone → vehicle → garage. (6) A data migration turns the seeded setting value on; a value an administrator saved is kept. (7) Sample garages are approved by the seed, and the dev simulator approves the form's garage as DSCC would.

**Consequences.** A garage typed on a form must be approved by someone with `garage.manage` before the final approval. Test helpers do the same.

### ADR-X19 Enforcement money: fine versions, one-time invoices, reopening (X1.3, 2026-12-01)

**Context.** X1.3 makes the fine money path correct (G5-1 to G5-4). The prompt names an offence VAT flag and also says VAT comes from the fee row; it does not say what forwarding to court does with the fine, where an unregistered vehicle's fine belongs, or what a refund does.

**Decision.** (1) Fines are effective-dated versions (`enf_offence_fine`: fine, repeat fine, VAT flag), changed through `core.versioning` like fees; `enf_offence_type.fine_amount` is gone. A case keeps the version, the amount and whether it was a repeat. (2) Repeat: the same offence code against the same subject (vehicle, driver or owner) within `ENF_REPEAT_WINDOW_DAYS` (365, Police setting); a withdrawn case does not count. A new version's repeat fine defaults to its fine. The unused `ENFORCEMENT_DEFAULT_FINE` setting is removed. (3) VAT goes on a fine only when **both** the FINE fee row (DSCC fee settings) and the offence version (Police settings) allow it; the seeded FINE fee row has VAT and Tax off, and its amount is not used. The invoice is built once from these values (`create_invoice(unit_amounts=…, vat_off=…)`); nothing rewrites it. (4) A vehicle case's invoice carries the registration, so the fine counts in that zone's revenue and arrears. With no registration, the **case** carries the vehicle's application for zone scope, but the invoice does not: application flows (withdrawal, cancel for deadline, "holds money") would cancel or count the fine. (5) Transitions lock the invoice, then the case (the order of a payment and its paid hook). Withdraw: only while no money is held (judged by what was paid minus refunds paid out, so a fine refunded in full may be withdrawn). Manual settle: an unpaid invoice is cancelled; part-paid refuses. Forward to court: an unpaid invoice is cancelled (the court decides the penalty); a part-paid invoice stays open with its money for finance. Every move is refused while a payment is on its way. A fine invoice cannot be cancelled by hand in finance (manual-cancel guard): it is closed through its case. (6) A reversed payment, and a refund paid out (new finance "refunded" hook), put a SETTLED case back to FILED with the event `enforcement.case_reopened`; the owner is told. (7) `case.view` (read-only cases and evidence) for `officer` (who also gets `page.enforcement`) and `cro`; `registration.suspend_for_case` for `cro`. A suspension sent with a `case_id` needs that permission; the case must be readable by the caller, not withdrawn, and about the registration's vehicle; the status history links it. (8) Hard rule 21: `case_officer` no longer holds `settings.police.enforcement`; migration `iam 0013` removes the grant from databases seeded earlier.

**Consequences.** Police administrators set fines from a date on the page "Offences and fines" (Police settings). Fines on vehicles that are not registered yet are not in zone revenue. After a refund the case is FILED with no payable invoice: the officer withdraws or forwards it; billing it again is X4.1's.

### ADR-X20 Two accounts of one person; either one does any work (2026-12-01)

**Context.** ADR-X10 split building (account A) and reviews (account B); ADR-X14 put every phase on account A.

**Decision (the human).** Both Claude accounts are their own. For development they use either one for everything: building, ★ reviews, phase audits and handoffs. No work belongs to an account.

**Consequences.** Replaces ADR-X14 and the account split of ADR-X10. Where a prompt, the playbook, a README or an older entry names "account A" or "account B", read "a session on either account". Claude never asks the human to switch accounts. ★ reviews and phase audits stay required, in a fresh session (`/clear` first, or the other account) with the read-only agents. One session works at a time (shared repository and test database). The repository stays the shared memory, because each account's own memory is private to it: start with `/catchup`, end with `/handoff`. A handoff entry records the account (`DSCC_AGENT_ACCOUNT`, else `unknown`) as a label only.

### ADR-X21 X1.4 loose ends: retired fee, REGULARISE, failure messages, test roles (2026-12-01)

**Context.** The X1.4 prompt names several leftovers and does not settle every detail.

**Decision.** (1) `OWNER_INFO_CHANGE` is a **fee code**, not an application type: it is retired. `fees.get_fee` refuses it even if a row were active, no screen offers it, it cannot be switched on again (`FEE_RETIRED`), and `finance 0018` switches its rows off. Old invoices keep their lines. (2) **REGULARISE** (Gazette Rule 4(13)) uses the same staged chain as NEW (form fee → fitness → countersign → registration fee → DSCC verification → decision → issuance → handover); the old four-step policy is closed and replaced by a new version. Its own document is `vehicle_proof` (required, `OWNERSHIP_PROOF`): proof that the e-rickshaw already on the road is the applicant's, because there is no sale from an approved model. **DSCC to confirm** which papers it wants. (3) The six failure events that notified nobody now go to the staff who can act, by in-app, e-mail and push (REVISION_X §9; no SMS: none is a key event): appeal letter → `appeal.decide`; rejection letter → `registration.reject`; form number, stage resume and issuance documents → `registration.issue_documents`; a fitness failure → the zone's verification officers (the owner already gets `fitness.failed`). The other events without a rule are information, not failures. (4) The prompt asks to move `zone_clerk_*` users to `counter_operator`; **no such role exists**. The counter role is `data_entry_operator` (the role those test roles were copied from): `iam 0014` moves assignments there with their scope and dates and deletes the roles. The browser test now makes `e2e_clerk_*`. (5) The Gazette's Schedule III prints the English word **E-RICKSHAW**, and the bundled Bangla font has no Latin letters: a Latin-only subset of Noto Sans Bold (`NotoSans-Bold-Latin.ttf`, same OFL licence) is bundled for it, so the plate uses no server font. (6) A refund that completes an invoice's total takes exactly the VAT and Tax not yet given back. The Mushak VAT summary's `refund_vat` is the VAT of refunds **paid out** in the period (payout date) on invoices whose document still stands; cancelled documents and overpayments are left out. (7) `TODO(P3)`: working out which open deadlines a calendar or rule change moves was never built; the API still returns an empty list, and the work is a follow-up.

**Consequences.** Applications already on the old REGULARISE chain keep their steps. A server needs `migrate`, `seed_policies` and `seed_templates`.

### ADR-X22 Documents generated from code; report access follows the lists (X1.5, 2026-12-01)

**Context.** The reference documents had drifted. The backend container sees only `backend/`, so a pytest test cannot read `docs/`. The W11.1 audit found reports that opened data the matching screens refuse.

**Decision.** (1) `apps/iam/docgen.py` renders three sections from the code (RBAC: roles and permissions; API: every route with its methods and permission; DATABASE: every managed table with columns and constraints, and every `TextChoices`). `make docs-gen` rewrites them between markers; `make check-docs`, part of `make ci`, fails when one is stale (it passes the file on stdin to `manage.py gen_docs --check`). pytest tests the generator and the check. The generated sections win over hand-written lists. (2) The CASES report shows exactly what the case list shows (`case.manage` or `case.view`), and the ACCIDENTS report needs `accident.record` as the accident API does: `page.enforcement` alone no longer opens either (police inspectors, auditors; the CRO loses the accident report). (3) The BOOKINGS column that showed a database id now shows the application number (the column id `booking_no` stays, so saved reports keep working). (4) A portal transfer checks its files before it looks up the buyer.

**Consequences.** After changing a permission, role, route, model or choice, run `make docs-gen`. An administrator can still grant `case.view` or `accident.record` to any role.

### ADR-X23 Audit X1 decisions: counter receipts, garage moves, enforcement page (2026-12-01)

**Context.** The X1 audit found that a citizen could record their own fee as paid, that the vehicle page could link unapproved garages or future-dated links, and that roles with the enforcement page could not read cases.

**Decision.** (1) A `fee_receipt_no` counts only from a counter filing by a non-citizen; `record_counter_payment` refuses a citizen account. Whether a **staff** user also needs `payment.record_counter` and the payee permission to file with a receipt is **not decided** (today they do not; see TODO). (2) The assign-garage API takes no start date, and the vehicle page links only APPROVED, active garages (a typed form garage is still linked while PENDING and gated at the final approval). (3) Ending an application keeps the vehicle's garage place while another application on that vehicle is open. (4) The enforcement page and menu need `case.manage` or `case.view`; no new grant was made, so police inspectors and auditors no longer see the page.

**Consequences.** The X2.3 counter-payment work should settle point (1) for staff.

### ADR-X24 No masking as built: sealed NIDs, the secret list, what stays out (X2.1, 2026-12-01)

**Context.** ADR-X01 and ADR-X12 say staff see NID, mobile, email and address in full everywhere, including the audit log, while the NID stays encrypted at rest and out of URLs, logs and error messages. The prompt does not say how the audit log can show a full NID without storing it in plain text, nor what to do with stored JSON (form data, Blue Book snapshots), error bodies, the public receipt page or notification texts.

**Decision.** (1) **Sealed NIDs.** JSON that is stored keeps a NID only *sealed*: the AES-256-GCM blob, base64 (`pii.seal`, `pii.unseal`). `audit.record` seals a `nid` value and an `nid_encrypted` blob into `nid_sealed`; `audit.snapshot` does the same; the audit detail endpoint opens it back into `nid`. The same holds for the person summaries in an application's `form_data` (opened by `clean_form_data`) and the owner block of a Blue Book snapshot (opened by `bluebook.display_snapshot` at print time; snapshots made before X2.1 keep their masked text). Display goes through `pii.plain_nid` only. (2) **Secrets.** The audit log hides the keys in the constant `audit.SECRET_KEYS` and any key ending in `_password`, `_secret`, `_token`, `_pepper`, `_api_key`, `_private_key` or `_otp`: passwords, one-time codes and their hashes, tokens, keys, peppers (`NATIONAL_NID_PEPPER` included), signatures, and `nid_hash` (a keyed digest that would allow offline matching with the pepper and tells a reader nothing the full NID does not). No setting can change the list; `AUDIT_REDACT_FIELDS` is gone. (3) **Errors do not echo.** `PERSON_EXISTS` names the existing person (id, name) but no longer carries the NID: the officer just typed it, and rule 2 keeps NIDs out of error messages. (4) **The public receipt page** shows the payer's name in full (it showed initials); it still never adds a NID, mobile or address, which it never showed: no masking is not new disclosure. (5) **Notification texts** keep their whitelist without NID, mobile or address: bodies go through outside SMS and e-mail providers and are kept in the delivery log; staff see these values in full on screens, and the delivery log shows the address in full. (6) **Contact hints.** The OTP and handover `target_hint` is the contact in full (the field grows to 254 characters, `iam 0016`, `fleet 0020`); for sign-up and reset it is what the person typed, so it reveals nothing new. (7) The CR80 card's address is cut at 62 characters for layout, not masking; it stays. The `FIELD` permission kind stays in the enum for later use, with no permission of that kind today. (8) **Citizens (rule 19).** A citizen sees in full only what is in their own applications: the NID they typed for a driver, and for a counter application made for them the drivers staff entered (whose names, mobiles and addresses they already saw). (9) **Robustness.** `pii.plain_nid` and the Blue Book print return an empty NID (with a log line naming the record, never data) when a blob cannot be decrypted, so one damaged row cannot break a list or a PDF. (10) Because a saved driver NID now comes back to the browser and is sent again, the citizen NID-try throttle counts a driver NID only when it differs from those already saved on the draft (ADR-X17 still holds). (11) Persons are a city-wide master: every holder of `page.owners` or `page.drivers`, police roles included, now sees every person's full NID and mobile, as ADR-X01 intends.

**Consequences.** Audit rows, form data and snapshots stay free of plain NIDs (the person test guard now checks every stored NID, not only 999 ones). A lost PII key makes sealed NIDs unreadable in old audit rows too, as with persons. Old audit rows written before X2.1 keep `<redacted>` where personal data was hidden then.

### ADR-X25 Registration changes: driver optional, chassis and garage only picked, silent chassis claim (X2.2, 2026-12-01)

**Context.** `REVISION_X.md` §8.2 and the X2.2 prompt: a driver is optional; the chassis comes only from the approved chassis master; a garage is only picked; a citizen finds the chassis by number and sale code (or as the buyer) without learning anything about other chassis. The sale columns (`sold_to_nid_hash`, `claim_code_hash`) already sat unused on `ChassisMaster`, so no migration was needed.

**Decision.** (1) **Driver optional** on both channels (`DRIVER_REQUIRED` removed); the Blue Book prints "চালক নেই · No driver". Form-1, the card and the plate never had a driver field. (2) **No typed chassis**: a vehicle block without `chassis_master_id` is refused (`CHASSIS_MASTER_REQUIRED` at the counter, the neutral refusal online). REGULARISE follows the same rule: staff add the vehicle's chassis to the master first (the `chassis.manage` screens). The manual path in submit, `needs_chassis_decision` and `add_manual_to_master` stay only for applications and vehicles that already exist (the flag and the approver question cannot arise for a new one). (3) **No typed garage**: `mode: "new"` is refused (`GARAGE_REQUIRED`); submit never creates a garage; `owner_is_garage_owner` is no longer asked (old applications still show it). Pickers list approved, active garages with a free place and show `capacity` and `free_places` (`null` = no limit); officers also get `status`. (4) **Citizen claim**: `POST /citizen/chassis/` with `{chassis_no, sale_code}` (the code travels in the body, never the URL). A match needs an approved, available chassis whose sale record names the citizen: the code's keyed hash equals `claim_code_hash` (`pii.code_hash`, HMAC with the PII pepper and a `code:` prefix, so it never equals a NID hash), or the citizen's own `nid_hash` equals `sold_to_nid_hash`. A chassis with no sale record cannot be claimed. Every failure (unknown, wrong code, not sold, registered, blocked, not approved) returns the same 200 body with the DSCC neutral text; the same hashing and constant-time comparisons run in every case. (5) A success returns a signed **claim token** bound to the citizen and the chassis; the online vehicle step accepts a `chassis_master_id` only with that token, so an id cannot be used without passing the check. (6) **Throttle** `CHASSIS_LOOKUP_RATE` (10/min): one counter per user and one per IP address, every try counts; Compose passes it. (7) **Officer search** returns the full status (approval, sold, buyer person, registered, vehicle, frozen = BLOCKED; X5.4 adds freezing after failures). (8) **Sale record writes**: staff set `sale_code` and `buyer_nid` (write-only, kept as hashes, never audited in plain) through the existing chassis create/update (`chassis.manage`), until X5.4 builds the manufacturer's sale screen; the dev simulator picks a chassis at the counter and needs none. (9) **Rule 19 (decided by the human 2026-12-01):** ADR-X24 (8) stands: a citizen sees the full NID of a driver that staff entered on their counter application; no code change. Existing tests that encoded the old rules (typed chassis, typed garage, a required counter driver, the citizen chassis GET) were moved to the new rules in this sub-phase, not loosened.

**Consequences.** A citizen can register only a chassis whose sale record DSCC staff (or, from X5.4, the manufacturer) has set. No server change is needed beyond `migrate`-less deploy and the new setting. Old applications keep their manual chassis and the approver's add-to-master question.

### ADR-X26 Counter payments: the panel, the search, the officer's grants, the staff receipt rule (X2.3, 2026-12-01)

**Context.** Discovery-2 §A2: an operator saw no way to pay from the application screen; the counter page found only UNPAID invoices by invoice number; the `officer` role could start a counter application but not take money; a police user's division scope matched no invoice. A transfer or duplicate request filed with a counter receipt number marked its fee paid for any staff user (open question from the X1 audit).

**Decision.** (1) **Staff receipt rule (decided by the human, 2026-12-01):** `invoices.record_counter_payment` (the receipt-number path of a request) needs `payment.record_counter` **and** the payee's own permission (`payment.record_dscc` for DSCC fees, `payment.record_police` for the treasury); super administrators pass; a closed counter day still refuses. A user without them gets `PAYEE_OPERATOR_REQUIRED` (403) and the invoice stays unpaid. The system (no user: billing at submit) and the other recording endpoints are unchanged. (2) **Grants:** the `officer` role (the DSCC officer who starts a counter application) gets `page.revenue`, `payment.record_counter` and `payment.record_dscc`; the counter operator (`data_entry_operator`), collection desk and finance officer already had them. Seeding adds them (`seed_roles --add-missing`); no migration. Because the officer now holds `page.revenue`, the four reports tests that used the officer as the user without revenue access use the `cro` role instead. (3) **Invoices of one application:** `GET /finance/invoices/?application=<id>` (all stages, any status); `status=OPEN` means UNPAID and PARTIAL. (4) **Search:** `search` matches the invoice number, the application number, the payer's name (Bangla or English) or mobile; a NID-shaped term is refused in a GET (`SEARCH_NID_USE_POST`) and sent as `POST /finance/invoices/search/ {nid, status}`, matched by the keyed hash on the payer or the application's applicant (the screen uses a mutation, so the number is in no URL and no cache key). Both need `page.revenue`. (5) **Police division scope:** `visible_invoices` also keeps the invoices of applications routed to the user's `POLICE_DIVISION` scopes; a police user still sees only the treasury's invoices. (6) **Screens:** `ApplicationPaymentsPanel` on the application detail and task review screens (shown with `page.revenue`; "Record payment" with `payment.record_counter` and only for a payee the user may record), `RecordPaymentForm` shared with the counter page (cash with receipt, pay order, bank slip, and the test mobile-banking payment in mock mode), receipts printed from the panel, the finance menu item "Counter payment" (`payment.record_counter`). No new permission or setting.

**Consequences.** Tests that filed a paid invoice as a plain staff user now give that user the counter rights (`iam.testing.give_counter_rights`; `World.actor` has them). A role without the payee permission can no longer mark a request paid by typing a receipt number.

### ADR-X27 The Blue Book: Bangla only, live sections refreshed in place after every change (X2.4, 2026-12-02)

**Context.** `REVISION_X.md` §4 wants the Blue Book in Bangla (field names and values, Bangla digits and dates; English only for values stored in English), with cases and fines, "regenerated after every change". Until X2.4 the PDF was bilingual, had no fitness, dues, services or case data, and was rendered from a frozen snapshot made at issue; a new numbered row was made only for issuance, transfer and duplicate. "Frozen snapshot" and "regenerated after every change" conflict, and X2.4 and `REVISION_X.md` do not settle which wins.

**Decision.** (1) The Blue Book **keeps its number**. The snapshot gets a `records` block (fitness, renewals and dues, services history, cases and fines, accidents) that is rebuilt from the records after each event and the PDF is rendered again (`fleet/documents.py` `refresh_blue_book`, one lock on the current book, an audit row, the old PDF stays in the file store). The identity sections (owner, vehicle, garage, drivers) stay as they were printed; a new numbered row is still made only where one was before (issuance, transfer, duplicate, a service that changes the owner or the drivers). (2) The events are `registration.suspended`, `.reinstated`, `.cancelled`, `.service_done`; `enforcement.case_filed`, `.case_settled`, `.case_reopened`; `fitness.passed`, `.failed`, `.countersigned`, `.revoked`, `.expired`; `accident.recorded`; `invoice.paid`, `invoice.cancelled` (`fleet/bluebook_events.py`, asynchronous, ids only, an error is logged and never reaches the caller). Issuance, transfer, duplicates and the other services already regenerate through `registration.documents_needed`, and that path now refreshes the records first. The nightly `renewal.due` / `renewal.overdue` jobs do not refresh (thousands of PDFs for a status word); the book shows the date its data was last refreshed. (3) **Language:** every label is Bangla; names, addresses and offences come from the master `*_bn` fields; dates are Bangla (`date_bn`); a plain number (NID, mobile, seats, year, ward, an amount as "৳ ১,২৩৪.০০") has Bangla digits; a code that carries Latin letters stays as stored (registration, chassis, motor, case, invoice and certificate numbers, the garage number, an e-mail) and so does the model name. Status words come from `fleet/bluebook_labels.py` (a test fails when an enum value has no word). (4) Nothing is masked (ADR-X01). (5) A Blue Book printed before X2.4 has no `records`: it prints a note and gets them on its next event (no back-fill).

**Consequences.** A reader sees today's cases and dues on the book whenever it is opened after an event, and the book number never changes for them. The PDF text of Bengali words cannot be asserted with `pypdf` (it reorders vowel signs), so tests check the Bangla words in the rendered HTML and the digits and codes in the PDF. Tests that expected the English words ("Blue Book", "Garage and charging", "চালক নেই · No driver") were moved to the Bangla rule (`test_issuance.py`, `test_x22_registration.py`). Accident rows appear as soon as `EnfAccident` has them; the accident screens are X4.2.

### ADR-X28 The city's identity is a setting: one reader, a number token, a public endpoint (X2.5, 2026-12-02)

**Context.** "Dhaka South" is DSCC, but the name, the code, the logo and the map centre were fixed in templates, number prefixes, message texts, SMS texts, the status wording and the frontend, so another city corporation could not run the same software. The prompt (X2.5) asks for settings used in PDF headers, e-mails, SMS, number patterns, branding and the map, and a test that fails when a city name is hard-coded.

**Decision.** (1) **Settings:** a DSCC-owned group `city` (permission `settings.dscc.city`, DSCC administrator and super administrator): `CITY_CODE`, `CITY_NAME_BN/EN`, `CITY_SHORT_BN`, `PLATE_CITY_BN/EN`, `CITY_ADDRESS_BN/EN`, `CITY_WEBSITE`, `CITY_HOTLINE`, `CITY_LOGO`, `MAP_CENTER_LAT/LNG`, `MAP_DEFAULT_ZOOM`; the defaults are the values the system always printed (so a running system changes nothing). `PLATE_CITY_EN` is an addition to the prompt's list (the plate also prints an English prefix). The English short name is the code. Validation: the code is 2 to 10 capital letters or digits, names may not be empty, latitude, longitude and zoom have ranges (`SettingDef.pattern`, `required`, and ranges for decimals). (2) **One reader:** `core/city.py` (`get_city`, `fill`, `registration_prefix`, `text_context`, `pdf_context`, `message_values`, `public`, `logo_bytes`). Nothing else names the city. (3) **Numbers:** a `{city}` token in `numbering.next_number`; registration and driver numbers start with the code (`DSCC-ER-…`, `DSCC-DRV-…`); a search term that starts with the registration prefix is read as a registration number. Numbers already issued keep their prefix: only new ones take a changed code. (4) **Plate prefix:** it stays in the existing managed number format (`fleet/numbering_format.py`); `PLATE_CITY_BN/EN` are its defaults and a saved format wins. (5) **Documents:** `core/pdf.render_bytes` gives every PDF a `city` object (names, address, website, logo as a data URI) unless the caller passes its own; the e-mail frame gets the same without the logo; the plate and card use the city's logo, name and website; SMS and OTP texts, `core/messages.py` (`{city_name_*}`, `{city_short_*}`, filled by `message_pair`), the applicant's status wording (`city.fill` in `transitions.label/next_action`), the notification templates (`{{ city_name }}`, `{{ city_short }}` in every message), the Mushak supplier and the signatory office default to the city. The SMS sender is `SMS_SENDER_NAME` or, when empty, the city code. (6) **Logo:** `CITY_LOGO` is an ordinary versioned text setting holding the id of an uploaded image (PNG, JPEG or WebP, at most 2 MB; `city.check_logo`), with the bundled DSCC image as the fallback, also when the file cannot be read. (7) **Public endpoint:** `GET /api/v1/core/city/` (names, contact lines, map, logo link) and `GET /api/v1/core/city/logo/`, without sign-in, cacheable and secret-free, because the sign-in pages need them. (8) **Frontend:** `useCity()` reads it; translated strings use the variables `{{cityName}}`, `{{cityShort}}` and `{{cityCode}}`, whose first values are today's DSCC values (so nothing changes before the answer arrives); `CityProvider` swaps in the server's. The logo, the page brand and the map centre follow it. (9) **Not renamed (out of scope, multi-tenancy):** `OrganisationKind.DSCC`, role and permission names, the payee code `DSCC`, `DSCC_BIN`, the settings group names, the states named `UNDER_DSCC_VERIFICATION`.

**Consequences.** A new city corporation changes settings, not code. A scan test (`core/tests/test_x25_city_scan.py`) fails when a Python string or a template names the city (an allow-list lists the seeds, settings defaults, geo tooling and the organisation and payee default rows with the reason); a vitest scan does the same for the locale files. Notification texts already saved in a database keep their old words (`seed_templates` does not change saved texts); a fresh database gets the city variables. The Form-1 addressee line no longer ends with ", ঢাকা" (the name carries the place). The cover of the Blue Book, the card, the invoice, the receipt and the other PDFs read the city when they are rendered, so an old PDF in the file store keeps what it said.

### ADR-X29 Per-NID limits for every kind through one service; a national hub that knows only hashes and counts (X2.6, 2026-12-02)

**Context.** The per-NID limit counted e-rickshaws only (`workflow/limits.py`), and other city corporations through a stub that always said 0. Revision X adds driving, garage, charging and manufacturer licences with a limit each (X2.6, `REVISION_X.md` §5), and the count must include the other cities without sending them personal data.

**Decision.** (1) **One service:** `person/nid_limits.py`, `NidLimitService.check(person, kind)` and `.reserve(...)` (locks the person row inside the caller's transaction and refuses when the limit blocks; lock order person first, rule 16). Kinds: `ERICKSHAW`, `DRIVING`, `GARAGE`, `CHARGING`, `MANUFACTURER` (`person.enums.NidLimitKind`). Each app registers its **local counter** (`register_counter`): workflow counts e-rickshaws (unchanged X1.1 count), person counts active unexpired driving licences and garages the person owns (approved, pending or suspended); charging and manufacturer licences register theirs with X7 and X5 and count only the other cities until then. `workflow.limits.check_nid` stays as the e-rickshaw view for its existing callers. (2) **Limits:** e-rickshaws keep the regulatory rule `MAX_REG_PER_NID` (Rules page; the prompt's `NID_LIMIT_ERICKSHAW` *is* this rule, not a copy); the others are DSCC settings in group `nid_limits` (`NID_LIMIT_<KIND>` default 1, `NID_LIMIT_<KIND>_MODE` BLOCK or WARN, permission `settings.dscc.nid_limits`, administrators only). (3) **Hub:** `integrations/intercc` (`HttpInterCcRegistry` when `HUB_ENABLED`, the in-memory mock otherwise) with `report(city, nid_hash, kind, count)` and `totals(nid_hash)`. The hash is HMAC-SHA256 with `NATIONAL_NID_PEPPER`, shared by every city and refused when empty or equal to `PII_HASH_PEPPER`, computed from the stored encrypted NID when needed (no new column). The hub identifies the city by its API key and refuses any other field (a name, a NID). Our own city's numbers in the totals are ignored (they are already in the local count); the declared number (`declared_regs_other_cc`) is counted but never reported. (4) **Reports:** after every status change (`transitions.set_state`, after commit) a Celery task `person.report_nid_counts` sends the applicant's (and a transfer's new owner's) counts, retried with backoff while the hub is down; `manage.py hub_sync` reports everyone. (5) **Fail mode:** `HUB_FAIL_MODE=ALLOW` (default) goes on and flags the application `HUB_UNAVAILABLE` (the officer sees it and the approval panel warns); `BLOCK` refuses with `NID_HUB_UNAVAILABLE`. Totals are cached `HUB_CACHE_SECONDS` (30) under a key that is a hash of the national hash. (6) **Citizens** get the neutral refusal (rule 19) and, under WARN, a neutral "an officer will check" line; officers see the counts per part and per city. (7) **Mock hub** inside `nidmock` (app `hub`: cities with hashed API keys, counts, admin totals), demo cities DSCC, DNCC, CCC (`seed_hub`).

**Consequences.** X3.2 onward call `NidLimitService.reserve` for their licence applications. Reports go out after every application status change and every registration status change (`fleet/registration_services.set_status`, which also covers the end-of-life cancellation). Garage changes and the date-based expiry of a driving licence do not report on their own (geo sits below person; an expiry has no event): `hub_sync` or the person's next change sends them, so the hub may briefly hold a count that is too high (the safe side). The officer reads the counts per other city in the refusal or warning text and in the approval panel; the citizen's view drops the counts from the form and turns both limit warnings into one neutral line (`NEEDS_REVIEW`). Other cities report registrations and open applications together, so the issuance view (`registered_only`) also counts another city's open applications, and a declared number may double-count vehicles the hub also knows (as before). The mock hub is given the national pepper only so `seed_hub` can make demo counts; **a real hub must never hold the pepper**. A real national hub needs a contract, keys, the same pepper in every city and one agreed form of the NID (a 13-digit and a 17-digit form of one NID hash differently). Independent review: a transfer also reports the seller (`requested_by`); the nightly owner scan leaves an owner as it is when the hub cannot be asked; after a failed call the hub is not asked again for `HUB_DOWN_SECONDS` (15); a citizen's view of a counter application turns the officer's limit errors into the neutral refusal; `manage.py check` refuses `HUB_ENABLED` with a missing or local pepper.

### ADR-X30 A typed chassis is only for migrated vehicles (X2 audit, 2026-12-02)

**Context.** X2.2 removed the manually typed chassis from the counter and citizen forms, but the staff API `POST /fleet/vehicles/` (`vehicle.manage`) and a PATCH of a DRAFT vehicle still took typed chassis and motor numbers outside the chassis master. The audit asked the human; the human chose option (a).

**Decision.** (1) `POST /fleet/vehicles/` with `acquired_by=NEW` (the default) needs `chassis_master`, the id of an approved, free (AVAILABLE) chassis record; the numbers and every master field come from the record (typed numbers are not read), the vehicle is linked to it (`chassis_source=MASTER`) and the record becomes USED, in one transaction under the record's row lock (`chassis_services.create_vehicle_from_master`). Without it: 422 `CHASSIS_MASTER_REQUIRED`; an unknown id: `CHASSIS_NOT_FOUND`; a used, reserved, blocked or unapproved one: `CHASSIS_NOT_AVAILABLE`. (2) `acquired_by=MIGRATION` (a vehicle that never had a chassis record) keeps typed numbers, and may not name a chassis record. (3) A PATCH may change the numbers of a DRAFT vehicle only if it was migrated; a master-filled vehicle keeps its numbers for ever (R3.2), a vehicle recorded as new gets `CHASSIS_MASTER_REQUIRED`. (4) The service `create_vehicle` is unchanged (the application flow and the tests use it); the rule sits at the API and in `create_vehicle_from_master`. (5) The staff page offers two modes: "new vehicle (pick an approved chassis)" and "migrated vehicle (type the numbers)".

**Consequences.** Tests that created a vehicle with typed numbers through the API now say `acquired_by: MIGRATION` (the typed path), and the PATCH test uses a migrated vehicle: the rule moved, no assertion was loosened. Both e2e specs that add a vehicle through the staff API or page do the same. Open: there is still no way to create a chassis record with a sale code in the staff UI (X5.4).

### ADR-X31 One licence record for every module; the manufacturer licence moves onto it (X3.1, 2026-12-02)

**Context.** Discovery-2 §C5 found four ways of storing "a licence" (manufacturer row fields, `person.DriverLicence`, garage and charging-point fields) and three kinds of expiry handling. X3.1 builds one record for every module; the manufacturer licence already guards the chassis flow (`assert_licence_valid`) and its number and date are typed by an administrator on the manufacturer page until X5 issues licences through applications.

**Decision.**
1. `licensing.Licence` holds every kind (MANUFACTURER, MODEL, LEARNER, DRIVING, GARAGE, CHARGING) with a `LicenceEvent` history; nothing is deleted. A person holds every newly issued licence; MANUFACTURER and MODEL also name the company (organisation). A MODEL licence has a quota and a parent MANUFACTURER licence and is valid while the parent is (no validity of its own). One live (ACTIVE or SUSPENDED) licence per subject and kind, one live company licence per organisation (database constraints).
2. Numbers come from `LICENCE_NUMBER_PATTERN_<KIND>` (`{CITY}`, `{YYYY}`, `{SEQ:n}`; `core.numbering.pattern_number`, one locked series per kind and per year when the pattern has a year); validity from `LICENCE_VALIDITY_<KIND>` (`12M`, `90D`: the last valid day is the day before the same date after that time); reminders at `LICENCE_REMINDER_DAYS`. All are DSCC settings of the group `licence`.
3. **The manufacturer licence.** The data migration `licensing.0002` records each licensed manufacturer's typed number and date as a MANUFACTURER licence (number kept, status ACTIVE or EXPIRED, holder person empty: no applicant is known for old rows; only these adopted rows may lack a person). Until X5 replaces the admin page, the number and date on the manufacturer row stay as a **mirror**: `fleet.services.create_manufacturer`/`update_manufacturer` call `licensing.services.sync_manufacturer_licence` in the same transaction (same number: the end date is copied, an expired licence with a new future date is ACTIVE again; another number: the old licence is CLOSED and a new one recorded). `fleet.manufacturers.licence_valid` needs both the row (active, ACTIVE, number, date) **and** the licence record (valid), so a suspended or cancelled licence stops chassis work and the existing chassis tests keep their meaning.
4. The holder is told of the end through `licence.expiring` and `licence.expired` (nightly `licensing.daily`), so the manufacturer job no longer sends `manufacturer.licence_expiring` / `manufacturer.licence_expired` (their names, templates and builders stay for old log rows); it still suspends the manufacturer row hourly when the mirrored date has passed. The reminder now follows the licence: a suspended *licence* is not reminded (before: a suspended *manufacturer row* was not).
5. Staff see licences with `page.licences` under its scope (WARD and OP_ZONE through the licence's ward; a licence without premises, such as a company or a driver, needs an ALL scope: unmapped fails closed) and their organisation (DSCC and Police see every organisation's licences, a manufacturer only its own). Citizens see only licences they hold; anything else is a neutral 404. The QR target `LICENCE` resolves like a plate (staff with `profile.view_via_qr` get `/licences/<id>`; citizens nothing).
6. `person.DriverLicence` (W9.2) is left as it is: X6 moves the driving licence onto this record. No per-NID counter is registered here: X5 and X7 register MANUFACTURER and CHARGING (X2.6).

**Consequences.** Two fleet tests that asserted the manufacturer events moved to the licence events (`test_manufacturer_portal.py`: the expiry test checks `licence.expired`, the reminder test checks `licence.expiring` and that a suspended licence is not reminded); test fixtures that made a licensed manufacturer straight through the ORM now use `create_manufacturer` (it records the licence). `purge_demo_data` deletes every licence and records the kept manufacturers' licences again. The citizen portal has six tabs instead of five (the test moved with the reason).

### ADR-X32 Licence applications on the workflow engine (X3.2, 2026-12-02)

**Context.** Discovery-2 §C1: the engine's tasks, returns and appeals are generic, but creation, state words, completion and the screens are registration-shaped. X3.2 needs licence applications of four kinds plus renewal on the same engine, fee first, without changing the registration words.

**Decision.**
1. **Types and words.** New types MANUFACTURER_LICENCE, MODEL_APPROVAL, DRIVING_LICENCE, LICENCE_RENEWAL (GARAGE_LICENCE, already a type, gets its own kind); each kind has its number series (MLA, MDA, DLA, GLA, LRA). Thirteen neutral states (APP_FEE_DUE … ISSUED) with their own transition table; RETURNED, REJECTED and WITHDRAWN are shared. ISSUED is final (in `TERMINAL_STATES`).
2. **Fee first, outside the chain.** `licence_apps.create` makes the application in APP_FEE_DUE with only the fee invoice (MFR_APP, MODEL_APP, DL_LEARNER, GAR_APP; a renewal pays the RENEW fee of the licence's kind). A finance paid hook issues the number and opens the form (FORM_OPEN). The policy starts at the submit, so the gate cannot be edited away by a policy and the fee is never a policy stage. With no active fee the form opens at once (as the W5.2 form fee does).
3. **Chains.** `seed_policies` makes one all-zones chain per type: SUBMIT → VERIFICATION (verification officer, DOCS_VERIFIED) → DECISION (CRO) → LICENCE_FEE (MFR_LIC, DL_LIC, GAR_LIC; none for a model or a renewal) → ISSUE (SYSTEM `ISSUE_LICENCE`). The decision is the last DSCC officer task (no REGISTERED state is involved); it records `decision=APPROVED`. An administrator's edited chain is never replaced. X3.3–X3.4 and the modules add appointments, checklists and committee rounds.
4. **ISSUE_LICENCE** (`licensing.application_issue`) calls `licensing.services.issue` (or `renew`), once per application (`Licence.source_application`, or the RENEWED event naming the application). What goes on the licence besides the applicant comes from a provider per type that the module registers (X5–X7); until then the default reads `form_data["licence"]`.
5. **Per-NID limits** are reserved at create and again at submit (`NidLimitService.reserve`, person row locked first). The kinds' local counts gain parts registered by the apps above person (`nid_limits.register_part`): open licence applications (workflow) and active licences (licensing).
6. **Documents.** Licence document types are new `DocType` values; which keys are required is a DSCC setting per type (`LICENCE_DOCS_<TYPE>`), read by the submit and the DOCS_VERIFIED gate.
7. **Screens.** A generic officer review page (applicant in full, form sections, documents with verify/reject, payments panel, history, the open task's approve/return/reject) for every licence type; the approvals inbox and the application detail send licence types there. Citizens get a chooser with four cards (the e-rickshaw registration page moved to `/apply/erickshaw`), a licence-application page (fee first, then documents and submit) and five tabs (Home, Applications, Vehicles and licences, Payments and fines, Profile).

**Consequences.** The registration flow is unchanged; its tests stand. Two tests moved with the new rules: the citizen nav test (five tabs, vehicles and licences together) and the e2e `citizen-apply.spec.ts` (one click on the chooser card first). The approval audit row now records the application's real state after the decision instead of always REGISTERED (the same value for registrations). Reports and dashboards do not count licence applications yet (X8.1); the rejection letter still uses registration wording for licence types (X5–X7 give each module its letter). A licence application has no operating zone (until a module provider sets one, e.g. from the garage's ward in X7), so only officers whose role is held for all zones get its tasks and see it; zone- or ward-scoped officers do not (unmapped fails closed, independent review).

**Decided 2026-12-02 (the human):** zone- and ward-scoped officers **should** handle licence applications. To be built later (TODO.md): an application first needs an operating zone.

**Decided 2026-12-02 (the human):** whoever first opens a licence PDF or a checklist PDF that did not exist yet may keep downloading it afterwards (the file records them as its owner); no change. Committee minutes are different: they have no owner (ADR-X34, X3.4 review), because a seat can end.

### ADR-X33 Appointments and scored checklists (X3.3, 2026-12-02)

**Context.** Discovery-2 §C2/§C3: the police booking and the fitness checklist are bound to police divisions, vehicles and inspections (publishing another fitness checklist would replace the fitness one). X3.3 needs exam and visit appointments and scored checklists for all modules.

**Decision.**
1. **Own models in `licensing`**, reusing the patterns (slot row lock, versioned items and results), not the police or compliance tables. The police booking and fitness checklist are untouched.
2. **Slots** carry a `booked` counter changed only under the slot's row lock, with a database check `booked <= capacity`. Lock order: application → appointment → slots (two slots in primary-key order). A scheduled appointment is one per application and purpose. A closed slot is opened again by its own action (a time is unique per place, so it cannot be published twice). A withdrawn, rejected or cancelled application cancels its scheduled appointments and frees the places (`workflow.transitions.register_end_hook`).
3. **Which purpose and checklist** follows the licence kind: DL exam (slot only) for driving, factory visit and the factory/model-test checklists for manufacturer and model, site visit and the garage/charging checklists for garage and charging. Visits may take a free date.
4. **An appointment or a checklist does not move the application's state** (VISIT_SCHEDULED, EXAM_SCHEDULED, …): the module chains decide that (X5–X7). Both exist only while the application is in progress (submitted up to waiting for issue, the licence-fee wait included; X5–X7 may narrow this).
5. **Checklists.** A template is never edited; publishing makes the next version, and a run keeps its own. Item types yes/no, score, measured number (fixed limits, limit settings, or target ± tolerance setting) and text; pass marks per section and overall, fixed or from a setting. Limits and pass marks are read when the run is **signed** and stored, so a later change never rewrites a result. A signed run is frozen; its PDF is made after the commit. Weights multiply the points.
6. **Who reaches them.** Through the application's scope (a licence application has no zone, so only all-zones holders, as ADR-X32) for DSCC and Police users, or because the user is assigned to its appointment. Places, slots and templates are city-wide masters: changing them needs the permission for all of the city.
7. **Photos** are their own file purpose (`CHECKLIST_PHOTO`, pictures only), readable by whoever may see or fill a run they are on; general document rights do not open them.
8. **New settings** `DL_EXAM_PASS_PERCENT` (60) and `SPEEDOMETER_TOLERANCE_PERCENT` (10); horn and speed limits reuse `CHASSIS_MAX_HORN_DB` and `CHASSIS_MAX_SPEED_LIMITER_KMH`. SMS is sent for the three appointment events (a REVISION_X §9 key event).

**Consequences.** Citizens see no appointment screen yet (they are told by e-mail, SMS, in-app and push); module flows (X5–X7) show them. Default grants go to the verification officer (set and fill) and the CRO (view); the examiner, inspector and committee roles come with X3.4/X3.5.

### ADR-X34 Licence committees (X3.4, 2026-12-02)

**Context.** Discovery-2 §C4: the approval engine had no committee, membership, chair, quorum or minutes (ALL and MIN_N count officer approvals only). REVISION_X §8.1 wants administrators to form committees of Committee, DSCC and Police users whose members vote and whose chair decides.

**Decision.**
1. **Own models in `licensing`** (committee, membership, round, vote, attachment) and a new workflow stage kind `COMMITTEE` (step code `COMMITTEE_DOCUMENTS` or `COMMITTEE_POST_VISIT` gives the round's purpose; no role, no officer task). Only manufacturer-licence and model-approval policies may have one. The seeded chains are unchanged: X5.2 adds the manufacturer stages.
2. **Seats and rights.** New organisation kind and role kind `COMMITTEE`, default roles `committee_member` and `committee_chair` (rank 0, so a seat does not change a person's seniority). A COMMITTEE role may also be held by DSCC and Police users (`role_fits` and the database trigger), because REVISION_X lets them sit. Every action needs the permission and the seat. **A COMMITTEE role gives its holder the permission, never a scope:** what they may open comes from the committee (its rounds, the visits they are put on), so a DSCC or Police user's seat opens nothing else of the city; an ended seat takes them off the scheduled visits and closes the access its assignments gave. **Committee-organisation accounts are managed, and committee roles granted, by the super admin and the DSCC administrator** (the human's decision, 2026-12-02): the City Corporation runs the committees, so its administrators (with `org.user_manage`) treat that organisation's accounts as their own, password reset included. They see the committee roles but only the super admin edits them. Police and manufacturer administrators are unchanged: a police user may hold a seat, but a committee role is given, changed or ended only by the super admin or a DSCC administrator, even when the police administrator sits on a committee. Any DSCC user with `page.users` or `page.roles` (the auditor too) can now see the Committee accounts and committee roles; changing them needs `org.user_manage`.
3. **One active committee per purpose**, so a round has one committee without a choice. A round with none waits and is taken by the next active one.
4. **Every sitting member votes**, the chair and the member-secretary too. Quorum is whole members of those sitting now; a vote of someone who left is kept and not counted. Members and votes are stored with the decision, and the minutes print that.
5. **The chair's decision acts at once** (finish, reject or return), through the same code as an officer's. The chair writes one reason; a rejection shows it in both languages. "Close the round" is the member-secretary freezing the minutes' papers afterwards. The majority is the choice with the most votes. The factory visit is set only from the application's latest round of an active committee, and moving it keeps officers who are not of the committee, and the place when none is given.
6. **Appeals** against a committee's refusal reopen the stage as a new round of the committee active now (there is no single officer to exclude); the chair counts as the rejecting person for the rank rule.
7. **The deciding stage** of a licence chain is its last TASK or COMMITTEE stage that is not the applicant's. A licence chain saved through the policy API must have the shape the engine can run: it starts with the applicant's `SUBMIT`, somebody decides, the licence fee (where the type has one) is paid after the decision, it ends with one `ISSUE_LICENCE` stage from awaiting issue, and its stages take only licence statuses.
8. **Dev tool** `simulate_committee` (needs `PAYMENT_MODE=mock`) puts a synthetic application into a round, because no screen can before X5.2.

9. **Officers who may open the application see each member's vote before the chair decides** (the human's decision, 2026-12-02: intended).
10. **Retiring a committee ends its seats** (the human's decision, 2026-12-02; built): its members keep no access to past rounds, documents or minutes and leave its scheduled visits; restoring it seats nobody again. A committee with open rounds still cannot be retired; a round decided but not yet closed by then stays "decided".

**Consequences.** X5.2 adds the stages to the manufacturer chains, the quota the chair sets and the issue. A policy editor control for committee stages does not exist (policies are seeded or made through the API).

### ADR-X35 Modules in the menu, settings and roles (X3.5, 2026-12-02)

**Context.** REVISION_X §4 organises the menu, the settings tabs and the permissions by module. Permissions already had a finer `module` field; the menu had four groups; the settings had one tab per owner.

**Decision.**
1. **Ten module codes** in `core.modules`: the nine of REVISION_X §4 and `licensing` for the shared engine. The permission field `module` now carries them (an existing server re-runs `seed_permissions`; no migration).
2. **The shared licensing engine has its own menu group, "Licensing".** REVISION_X says it is "used by the three above" and names no group; listing its six pages under Manufacturer, Driving and Garage would triple them.
3. **Dashboard, zone dashboard and map** stay on top and belong to the `reports` module. An item's module is its group's; a permission's module may differ (committee management is a licensing permission on an Administration page).
4. **A module's landing page has no permission of its own**: each figure asks the permission and scope of the list it links to, and each link the page's permission.
5. **Settings tabs are modules.** Only who may change a master setting (REVISION_X §3) finds module tabs with fields; the single pages `page.settings` guards (rules, fees, geography, offices …) are unchanged. _Changed by ADR-X36: `page.settings` alone opens the hub again, read-only._
6. **Licensing roles** of REVISION_X §10 are seeded with the licensing engine and application pages only; X4–X7 add the module rights, and no approval chain names the roles yet.
7. **Confirmed 2026-12-02** (the human left the open points to the builder's judgement): the separate Licensing group stays; the auditor keeps read access to the single settings pages (`page.settings`: rules, fees, geography, offices), a read-only exception to the wording of REVISION_X §3, since an auditor's work is to read and every change still needs an administrator's right.

**Consequences.** The Driving licence module has permissions but no page until X6, so its menu group is not shown.

### ADR-X36 Decisions of the Phase X3 audit (2026-12-03)

**Context.** The audit of X3 (`docs/reports/audit-phase-X3.md`) found gaps the documents did not settle; the human chose each.

**Decision.**
1. **Licence signatory.** A new setting `LICENCE_SIGNATORY_USER` (group `signatory`, like plate, card and Mushak) names the officer who signs every licence PDF; without it, whoever issued by hand. A licence issued after a paid fee has no issuer, so it printed unsigned before.
2. **Unpaid licence fee.** The applicant may withdraw in `LICENCE_FEE_DUE` (the unpaid invoice is cancelled and the per-NID place freed). No deadline job.
3. **Auditor.** Who holds `page.settings` opens the settings hub and finds the read-only page cards; the module tabs with fields stay for who may change a setting.
4. **Select all.** On the Roles page it never ticks or clears a right that changes master settings (`SETTINGS_ANY`); those are ticked one by one.

**Consequences.** Without asking, the audit also: counted `page.licences` with `page.owners` and `page.vehicles` for `profile.view_via_qr` (a licence profile is a profile; the police side comes with X4.1); made a right held only through a committee seat not count for the permission ceiling; and took a per-NID place for the renewal of a lapsed licence and for an overturned appeal. Tests that encoded the old rules were moved (the QR role list, three signatory selectors, the settings menu item).

### ADR-X37 Cases and fines: filing, payer, blocks (X4.1, 2026-12-03)

**Context.** REVISION_X §8.5 and the X4.1 prompt give the payer rules and the screens, but not how several offences are stored, what exactly an unpaid fine blocks, or what X1.3 left open (a refunded fine, a part-paid fine sent to court, the 7-day due date, two unused permissions).

**Decision** (builder's judgement; the human may change any of them).
1. **One case per offence.** The screen takes several offences and files them together, all or none; each has its own number, invoice and settlement. The money rules of X1.3 stay as they are.
2. **Subjects.** `DRIVING_LICENCE` (a `DRIVING` licence only; its holder pays) joins VEHICLE, DRIVER and OWNER.
3. **The payer is fixed at filing** and stored on the case (`owner_person`, `payer_role`), with the vehicle's owner of that day beside it (`vehicle_owner_person`). With `ENF_DRIVER_PAYS_WHEN_IDENTIFIED` on, the identified driver pays the whole fine (nothing is divided) and the owner is only told. The identified driver may be any driver profile through the API; the screen offers the vehicle's assigned drivers.
4. **Citizens** see a case when they pay it, owned the vehicle at filing, or are the identified driver. Only the payer gets the invoice and receipts; only the vehicle owner is told who else pays. Officers' notes, photos and names are not sent.
5. **`ENF_UNPAID_FINE_BLOCKS_SERVICES`** refuses *new* requests: owner, vehicle and driver changes, transfer, duplicate, cancellation, fitness renewal and the driving-licence renewal. A vehicle is blocked by the cases about it whoever pays; a driving licence by its own cases and by every fine its holder owes as a driver. **Paying an annual renewal fee is never blocked** (it is money owed to the City Corporation), and a request already under way goes on.
6. **A refunded fine is not billed again**: the case is FILED with no payable invoice, and the case officer withdraws it or sends it to court. A part-paid fine sent to court stays payable.
7. **Due date and reminders** are settings: `ENF_FINE_DUE_DAYS` (7), `ENF_FINE_REMINDER_DAYS` ([3, 0] before), `ENF_FINE_OVERDUE_REMINDER_DAYS` ([1, 7] after).
8. **SMS** goes to the payer only, for a filed case and a due fine (REVISION_X §9); the informed owner gets in-app, e-mail and push.
9. **Case officers open driving licences:** `violation.record` opens the profile of any `DRIVING` licence (not the list, not the PDF), because a licence has no premises a police division scope could reach.
10. `case.action_suspend` and `case.action_fine` were never enforced and are removed (145 → 143 permissions).
11. **A scanned plate** opens the vehicle profile for whoever can see it; a `violation.record` holder who cannot (a police division scope reaches no vehicle) is sent to the filing form instead. Profile access is not widened.
12. **Zone-scoped filing officers** are offered vehicles of their zones only: no licences or persons in the search, since filing about them needs a division or ALL scope.
13. **No foreign key from a case to its licence:** `subject_id` holds it, as for a vehicle, and `licence_no` stores the number. (A dependency of `enforcement` on `licensing` also breaks reversing `iam` past 0019.)
14. **Repeat fine:** a driver filed from their profile and from their driving licence is the same driver. _Extended by ADR-X40 (1)._

**Consequences.** Existing servers run `migrate`, `seed_settings` and `seed_templates`; a notification data migration adds push and the SMS to the payer's rules and updates unedited filed-case texts. X6 builds the driving licences these cases point at.

### ADR-X38 Independent reviews at the end of each phase (2026-12-03)

**Context.** ADR-X20 required each ★ sub-phase to have an independent review in a fresh session before the next one started. After X4.1 the human asked to build further before reviewing.

**Decision** (the human's, 2026-12-03).
1. A phase is built completely first. Then, in a fresh session, `/audit-phase` runs **and** the independent review of each ★ sub-phase of that phase (`phase-reviewer`). Both are done before the next phase starts. No session asks for a review between two sub-phases of one phase.
2. This includes X4.1: X4.2 is built next, then X4 is closed and audited and X4.1 reviewed.
3. Unchanged for every sub-phase: its Verify section, `make ci`, and for ★ sub-phases the in-session `phase-reviewer`, with its high and medium findings fixed before the commit.

**Consequences.** A flaw found at the audit may mean reworking later sub-phases of the same phase. This wins over ADR-X20 and over any older text in the playbook, the prompts or `.claude/commands` that asks for a review before the next sub-phase.

### ADR-X39 Accidents and enforcement records (X4.2, 2026-12-03)

**Context.** W10.2 stored one vehicle, driver and owner on the accident, with the case statuses. X4.2 asks for several vehicles, people, injuries, photos, a police station, its own statuses and history wherever people look.

**Decision** (builder's judgement; the human may change any of them).
1. **Rows, not columns:** `EnfAccidentVehicle` (a registered vehicle with that day's owner and the identified driver, or another vehicle in words), `EnfAccidentPerson` (a person of the register or a typed name; role, injury) and `EnfAccidentFile`. Existing rows were copied over; no NID is typed.
2. **Statuses** move only REPORTED → UNDER_INVESTIGATION → CLOSED or FORWARDED, with the new permission `accident.manage` (case officer, police and DSCC administrators). Old FILED, SETTLED, WITHDRAWN and FORWARDED_TO_COURT became REPORTED, CLOSED, CLOSED and FORWARDED.
3. **Who reads accidents:** `accident.record`, `accident.manage` or `case.view`, each in its scope (division, or a zone officer by any involved vehicle).
4. **Notices:** `accident.recorded` is raised once per registered vehicle (its owner, the identified driver and its zone), so a zone officer hears once per vehicle. A status change tells nobody; it refreshes the Blue Books.
5. **History panels** show what the reader may read anywhere else. A person's panel counts the cases they pay, owned the vehicle of or drove in, so one driver is one across profile, licence and vehicle. **The inspector's panel** shows the inspected vehicle's records whatever their case rights, without any name.
6. **Dashboard:** "this month" is the calendar month; unpaid fines are the open invoices of the division's cases; the five most frequent offences.
7. **Datasets:** CASES adds offence, payer, payer type, payment status, ward and zone; its ward filter is where the offence happened, else (older cases) the registration's ward. ACCIDENTS follows the list's reading rights and lists every plate.

**Consequences.** The accident API no longer has `vehicle`, `driver_profile` or `owner_person` on the accident; it has `vehicles`, `people` and `files`. Existing servers run `migrate`, `seed_permissions`, `seed_roles --add-missing` and `seed_templates`.

### ADR-X40 Decisions of the Phase X4 audit (2026-12-03)

**Context.** The audit of X4 and the independent review of X4.1 (`docs/reports/audit-phase-X4.md`) found behaviour the documents did not settle.

**Decision.**
1. **Repeat fine (the human's choice).** When a driver pays, only that driver's earlier cases of the offence count, from any vehicle, profile or licence; another driver's never do. When the owner (or nobody in particular) is the subject, the vehicle's or owner's history counts as before.
2. **Printing.** Traffic fines are not counted among the invoices that stop a plate or card from being printed; with `ENF_UNPAID_FINE_BLOCKS_SERVICES` on, an unpaid fine about the vehicle stops it.
3. **Zone-scoped officers** name only a vehicle's own driver in a case and do not open driving licences.
4. **A person's "unpaid" figure** on a history panel is what that person is to pay; a vehicle's is all its cases'.
5. **Accidents:** the register's owner on the day wins over one named in the request; the drivers offered are those assigned on the day of the accident.
6. **Locks:** filing a case holds the vehicle's registration (not the vehicle), the order requests and transfers use.

### ADR-X41 The manufacturer licence application (X5.1, 2026-12-03)

**Context.** `REVISION_X.md` §8.1 lists the form, the papers and the checks. The licence application engine (X3.2) had no module form, nothing yet makes a company out of an application (X5.2), and the chain had no committee stage.

**Decision** (builder's judgement; the human may change any of them).
1. **The form stays on the application** (`form_data["sections"]`: company, owners, model) until X5.2 creates the company, the factory and the model. A module registers `clean` (on save, partial) and `check` (at submit and resubmit, complete) with `licence_apps.register_form`. A director's NID is stored sealed.
2. **Speedometer snapshot.** The model section copies the maker, model and BUET approval number of the picked speedometer, so a later change of the master does not rewrite a submitted application. Submit checks again that it is still listed.
3. **Chain:** submit → document check (`licence_verification_officer`) → committee documents round → licence fee → issue. An X3.2 manufacturer chain nobody edited (version 1, no `updated_by`, the seeded steps and roles) is replaced by a new version; an edited one is kept. The module form and the required papers are checked inside `approvals.resubmit`, so every resubmission meets them (the citizen's two calls and the staff one).
4. **Papers** only a manufacturer carries are `OTHER` documents with a subtype (no new document type); the driver's papers are not offered to a manufacturer. A `LICENCE_DOCS_MANUFACTURER_LICENCE` setting nobody changed gets a new version with the §8.1 list.
5. **Seats** are 2 or 4, as everywhere (the fleet constant, ADR-W-020); speed limiter and horn limits come from the settings.
6. **Issue waits.** With no company to give the licence to, the issue stage leaves a manufacturer application in `AWAITING_ISSUE` until X5.2 registers its provider.
7. **Open online now.** The citizen's manufacturer card starts an application.

**Consequences.** Existing servers run `migrate`, `seed_permissions`, `seed_roles --add-missing`, `seed_settings`, `seed_policies`. X5.2 must register the issue provider and finish the applications that wait. The X3.2 test that ran a manufacturer application to `ISSUED` is replaced by one that stops at `AWAITING_ISSUE`.

### ADR-X42 The manufacturer committee, the licence and the company login (X5.2, 2026-12-03)

**Context.** `REVISION_X.md` §8.1 and the X5.2 prompt: committee review, factory visit, model test, vote, the chair's quota, the licence fee, then the manufacturer organisation, licences, approved model and portal login. The documents did not say which address the company login uses, who records that a visit took place, or what happens to the applications X5.1 left waiting.

**Decision.** Point 1 is the human's; the rest is the builder's judgement and the human may change it.
1. **The company login uses the company contact e-mail** of the application form. It must not belong to any account: the form refuses a used one with a neutral message, and the DSCC officer can correct it at the issue step. The citizen account and the company account stay separate. *Known cost (review of X5.2):* although the text is neutral, an applicant who paid the fee can try addresses and learn which have an account; the form has the citizen step rate limit. The human may instead have the address checked only at issue. *Builder's reading:* the officer may give another address only when the company one cannot be used.
2. **Chain:** submit → document check → committee documents round → committee post-visit round (state `UNDER_COMMITTEE_REVIEW`; `VISIT_SCHEDULED` while a factory visit is booked) → licence fee → issue. `seed_policies` replaces the X3.2 and X5.1 chains nobody edited.
3. **Gates on approval only** (`VISIT_DONE`, `CHECKLISTS_PASSED`): a factory visit is done, and the newest signed factory and model-test checklists pass, signed by members of the deciding committee, on or after that visit and after the last return; no visit may be left booked. The chair may reject or return at any time.
4. **The member-secretary records the visit** (done or not held, from its day) on the round page: committee seats hold no `appointment.schedule`, and the gate needs the visit marked done.
5. **Quota** is set with the final approval and kept on the round. An application whose chain never asks for it (already past an X5.1 chain's committee, or decided by an officer) gets it from the issuer; one still in an X5.1 documents round gets it from the chair, because that round is its final step.
6. **Papers added after a committee return** are checked by the same committee; there is no second officer verification.
7. **Issue** is one transaction (organisation, manufacturer, company licence, approved model, model licence, login), with the Keycloak account made last and removed if making the login fails. It refuses while the licence fee is reversed or refunded. It never runs inside the payment transaction: an officer with `manufacturer.issue_licence` issues, or, with `MFR_ISSUE_STEP_ENABLED` off, a task queued after the payment commits. If the task cannot issue (a used e-mail), the application waits and the issuers are told.

**Consequences.** Existing servers run `migrate`, `seed_permissions`, `seed_roles --add-missing`, `seed_settings`, `seed_policies`, `seed_templates` and restart the worker. Two X5.1/X3.4 test expectations move to the new rules (CHANGELOG `[X5.2]`). The quota is stored on the model licence; the chassis batch does not enforce it until X5.4.

### ADR-X43 Company renewal, further models and larger quotas (X5.3, 2026-12-03)

**Context.** `REVISION_X.md` §8.1 and the X5.3 prompt: manufacturers renew yearly, apply for more models and more quota from their portal, and the interim direct model creation with DSCC approve/reject (X1.1 S3) is retired. The documents did not say who the applicant of a company application is, what "quota increase" adds, or who in the company may apply. All points are the builder's judgement; the human may change them.

**Decision.**
1. **The company applies, not a person** (the holder sees a model application in the citizen portal but cannot change it). The application's `applicant_person` is the holder of the company licence (empty for a licence recorded from the administrator's data), and the company is identified by the organisation in the application's licence data. New permission `manufacturer.apply`, given to `manufacturer_admin` only; `manufacturer_user` reads.
2. **Fee first, online only** (`MODEL_APP`, `MFR_RENEW`): the portal offers the checkout channels, not bank deposit.
3. **Model chain:** submit → document check (`licence_verification_officer`) → one committee round → issue; no licence fee. `seed_policies` replaces the unedited X3.2 officer chain, and a model-approval chain without a committee step is refused. A model test must pass for a new model; the factory visit and factory checklist are required only when `MODEL_APPROVAL_REQUIRES_VISIT` is on (read when the gate runs). Committee members reach the checklists of their committee's applications.
4. **Quota increase** is a model approval on an existing model licence: the chair's number is **added** to the quota; the model test is required only if a committee member starts one; the same documents are asked; a licence closed because its quota was used opens again.
5. **Names:** a company cannot apply for a model it already holds a licence for. A model row without a licence (administrator-made or left from before) is reused and gets the licence.
6. **Renewal** extends by one validity from the day after the old last day, or from today when the licence has lapsed (X3.1), copies the new date to the manufacturer record and reactivates a company **only** if it was suspended by expiry (`fleet_manufacturer.suspended_for_expiry`), never an administrator's suspension.
7. **Retired:** the portal's direct model creation, `/fleet/model-review/` and the permission `model.review` (`iam/0021` removes its role grants). Models still pending become `WITHDRAWN` (`fleet/0023`). Administrators keep `/fleet/models/`.
8. **Closing on a used quota** is the licensing core (X3.1); chassis batches start consuming it in X5.4, which must also decide about models that have no model licence.

**Consequences.** Servers run `migrate`, `seed_permissions`, `seed_roles --add-missing`, `seed_settings`, `seed_policies`, `seed_templates` and restart the worker. The X1.1 S3 tests are removed with the rule (`fleet/tests/test_x11_models.py`); what still holds is checked in `manufacturing/tests/test_x53_company.py` and the manufacturer portal tests.

### ADR-X44 Chassis protection: quota, part numbers, sale code, silent check, freeze (X5.4, 2026-12-03)

**Context.** `REVISION_X.md` §8.2 and the X5.4 prompt. The documents did not say when a chassis takes a quota place or gives it back, what happens to a model without a model licence, what "frozen" blocks, which failed checks count, or when a duplicate number is detected. All points are the builder's judgement; the human may change them.

**Decision.**
1. **Quota:** a manufacturer's chassis takes one place on the model licence when it is entered (typed or imported), under the licence lock. The place is given back when a draft is deleted, a draft moves to another model, or the chassis is finally rejected; a returned chassis keeps it. A draft made before X5.4 takes its place when submitted. Records DSCC staff create or import take none.
2. **No valid model licence, no chassis** (`REVISION_X.md` §8.2.1), also for models an administrator made without one. Submitting needs the model licence and the company licence still valid.
3. **Part numbers** (motor, controller, battery, speedometer) and the chassis plate photo are required for manufacturer entry only; they can be corrected on a draft but not removed.
4. **One sale at a time**, by a one-time code or by the buyer's NID. Recording again closes the earlier sale (history stays). The code is returned once with the invoice PDF; only its keyed hash is stored, the PDF is never stored, and a reprint has no code. A new code stops the old one.
5. **Frozen** is a flag beside the status (`frozen_at`): a frozen chassis cannot be claimed, picked, reserved, sold, deleted or issued. Only `chassis.unfreeze` (never a manufacturer user) lifts it, with a reason; failures before the unfreeze are not counted again.
6. **Failed checks:** every refused citizen check writes one attempt row, also for numbers that do not exist or are already frozen, so they run the same queries (the one check that freezes writes more and may answer a little later). It counts only against a **free** (AVAILABLE) approved chassis whose code and buyer NID both did not match: a right code on a chassis that is otherwise unavailable is not an attack, and a stranger must not be able to stall a reserved application. `CHASSIS_FAILED_ATTEMPTS_FREEZE` failures within `CHASSIS_FAILED_WINDOW_HOURS` freeze it and emit `chassis.suspicious_attempt`.
7. **Duplicate number:** detected when an application is submitted (the point where another vehicle with the same chassis or motor number is found); the chosen chassis is frozen. The draft vehicle an earlier application left for the same chassis record does not count.
8. **Parts match** is asked at the inspection of a new vehicle's application, for the numbers on record only. A pass needs every one answered "matches"; a failure needs no answers, as with the W6.2 ticks; a mismatch fails the inspection and emits `chassis.mismatch`.

9. **Staff records are outside the manufacturer rules** (points 1 and 3): the chassis DSCC staff create or import takes no quota and needs no part numbers. A staff change of `sale_code` or `buyer_nid` closes the manufacturer's sale record. *For the human to confirm:* `REVISION_X.md` §8.2 does not name this exemption.
10. **Defect notice:** it names a part that did not match, never the recorded number (the owner reads it).
11. **Locks:** chassis row, then company licence, then model licence. The duplicate freeze is part of the submit transaction: a submit that fails later rolls it back and the next try freezes again.

**Consequences.** Servers run `migrate`, `seed_permissions`, `seed_roles --add-missing`, `seed_settings`, `seed_templates` and restart the worker. Existing tests that pass an application's inspection now answer the part numbers; tests that added manufacturer chassis now give a model licence and the part numbers. Known cost: anyone who knows an approved chassis number can freeze it with wrong codes (`REVISION_X.md` §8.2.3 asks for exactly this); the citizen check stays rate limited.

### ADR-X45 The single working branch is `puku`, not `master` (2026-12-03)

> **Superseded 2026-12-07 (the human):** `puku` was fast-forwarded into `master` and deleted (tag `pre-review`). `master` is the single working branch again; `AGENTS.md` §8 and the commands say so. The text below is history.

**Context.** `AGENTS.md` §8 has said since the start that all work happens directly on `master`, and every command in `.claude/commands/` checks the branch name and pushes to `origin master`. The human now works on the branch `puku` and uses it for the whole session and afterwards. At the time of the decision `puku`, `master`, `origin/master` and `origin/puku` all pointed at the same commit (`0d1a2ce`), so nothing was lost by the change.

**Decision.**
1. **`puku` is the single working branch.** `master` stays as it is and is not used for new work. The rule of one branch (no feature branches, no merge, no pull request) is unchanged; only the name changes.
2. **The commands follow the branch.** `.claude/commands/{catchup,subphase,handoff,audit-phase,phase-done}.md` check `git branch --show-current` against `puku` and push to `origin puku`; `.claude/settings.json` allows `git push origin puku` and keeps the force-push denials for it.
3. **The documents state the branch.** `AGENTS.md` §8 and §10 and `CLAUDE.md` name `puku`; older text about `master` in other documents is history, not the rule.
4. **Remote default branch is untouched.** `origin/master` still points at the same commit; this decision changes only which branch the project works on. Renaming the remote's default branch was considered and rejected as a larger change to a shared remote.

**Consequences.** A session that finds itself on `master` is on the wrong branch: stop and tell the human rather than switching branches. Phase tags (`phase-X<n>`, `phase-X<n>-audited`) are unchanged and still carry the `puku` commits. No code, migration or data changes.

### ADR-X46 The manufacturer's production against quota, and the chassis ↔ registration list (X5.5, 2026-12-03)

**Context.** The X5.5 prompt asks DSCC and the manufacturers to see production against quota and to see which registration number went to which chassis. The documents did not say how a chassis is counted against a model, where the quota numbers come from, or what happens to a model that has no model licence. All points are the builder's judgement; the human may change them.

**Decision.**
1. **Grouped by the approved model.** A row is one (manufacturer, model) pair. The grouping key is `ChassisMaster.approved_model` (the real foreign key), not the free-text `ChassisMaster.model` field, which a staff entry can spell differently from the model record. A chassis with no approved model belongs to no model row.
2. **The quota comes from the licence, never from the chassis count.** `quota_total`, `quota_used` and `quota_remaining` are read from the newest MODEL licence of the manufacturer (ADR-X44: a chassis DSCC staff create or import takes no quota place, so the chassis count is not the used quota). The chassis counts (`chassis_created`, `chassis_approved`, `chassis_sold`, `chassis_registered`, `chassis_frozen`) are the database's own counts and are shown beside the licence numbers, not mixed with them. A quota that is spent is a licence fact; a chassis that exists is a chassis fact.
3. **A model without a licence still appears**, with an empty quota (`null` for the three quota numbers, an empty licence number and status). A model an administrator made is real production and must not vanish from the report; a report that hid it would hide the very rows that need attention. The row shows a blank quota, never a zero — a zero quota and no quota are different facts.
4. **`chassis_sold` counts a current sale only** (`ChassisSale.is_current`); an older, closed sale does not count. **`chassis_registered` counts a chassis that has a vehicle** (`used_by_vehicle`); the registration number itself is not required for the count. **`chassis_frozen` counts `frozen_at` being set.**
5. **One row per model, no fan-out.** The counts are grouped in the database with `COUNT(DISTINCT ...)` over filtered counts, so a chassis with several sale history rows is still one chassis.
6. **Scoping.** The DSCC sees every manufacturer; a manufacturer sees only the rows of its own organisation. The two permissions (`report.operations` and `page.manufacturer`) are alternatives (any one of them is enough), because the manufacturer has no operations permission and the prompt asks for both audiences on the same report. *Amended by the X5 audit:* holding one of the two permissions is necessary but not sufficient — see ADR-X49.
7. **The MODEL_LICENCES dataset in the report builder** is the same rows with the same scoping; the CHASSIS dataset keeps its four existing columns with their ids and their values (a saved definition keeps working) and gains the new columns beside them.
8. **The NIDs are shown in full** to the staff who may read the report (`pii.plain_nid`): the owner NID and the buyer NID are never masked and never go into a URL, a log line or a cache key (Revision X §3).
9. **The model's own status belongs to the row.** A production row carries the approved model's status (`model_status`) beside the licence's status; the two answer different questions and each has its own filter. *Added by the X5 audit:* see ADR-X50.

**Consequences.** The report builder needs no new permission, so the permission count stays 149 and no role changes. A model licence that is renewed keeps the same row (the newest licence wins). A model with no licence shows `—` in the quota columns. The chassis ↔ registration list is the same scoping: a manufacturer sees its own chassis only.

### ADR-X47 Every test run uses the whole machine (2026-12-04)

**Context.** The human asked that `make ci`, `make e2e`, the test targets and the reruns use the full CPU and RAM of the machine. The laptop has 8 CPU threads and 30 GB of RAM, with no cgroup quota of its own. ADR-W-036 and ADR-X13 had already put the backend suite on one xdist worker per thread, and `full-speed.sh` already switched the CPU into performance mode. Three gaps were left.

**Decision.**
1. **Vitest takes every core.** Vitest 5 sets `maxWorkers` to `availableParallelism() - 1`, leaving one of the eight threads idle on purpose. `frontend/vitest.config.ts` sets `maxWorkers` to the full count. Measured: 7 workers before, 8 after (counted through `VITEST_POOL_ID`), 121 files and 765 tests green, duration unchanged (about 77 s).
2. **The app containers stay without a CPU or memory limit.** AGENTS.md §10a says it in one line: "no container has a CPU or memory limit, so do not add one". A limit is also the wrong tool: xdist reads the CPU count through `psutil.cpu_count(logical=True)` and vitest through `os.availableParallelism()`, and both respect a container's quota, so any quota below the machine's core count would mean fewer workers than the machine has cores. The one thing that is added is `shm_size: 2g` for backend, worker, beat, frontend and e2e — that is the size of `/dev/shm`, not a limit, and Docker's 64 MB default is too small for PostgreSQL and for Chromium in the e2e container. The production compose file is left alone: it runs the app, not the tests.
3. **The independent lint checks run side by side.** `ruff check`, `ruff format --check` and `mypy` are three separate commands, as are `eslint`, `prettier --check` and `tsc`. `infra/scripts/parallel-lint.sh` runs them together and fails if any one of them fails. The script waits for every job and collects every exit code: the shell's own `wait` returns only the status of the last job, which would let a failing first check pass the gate.
4. **`make ci` and the other gates run in performance mode for their whole run.** `test-be-ci`, `test-fe-ci` and `build-fe` now go through `full-speed.sh` themselves, so they are also in performance mode when they are run on their own and not through `make ci`. `full-speed.sh` prints the CPU threads and the RAM it may use.

**The browser tests stay at one worker.** Every spec signs in as the same e2e officer and shares one inbox, one mailbox, one Keycloak session and one database (ADR-W-036). Running them side by side would make them trip over each other, so `workers: 1` in `frontend/playwright.config.ts` is left as it is. This is a correctness limit, not a resource limit.

**A flake that the extra worker exposed.** `OfficerLayout.test.tsx` failed once in the first run with all eight workers: Testing Library waits 1 s for `findBy*`, and the jsdom setup of eight files at once can pass that. `src/test/setup.ts` now sets `asyncUtilTimeout` to 5 s. A broken element still never appears, so a real failure is still a failure; only the wait grows.

**Consequences.** `make lint` is faster: the slow `mypy` and `tsc` no longer wait for the fast linters. `make ci` keeps its meaning — the same gates, the same order, the same failure. Three consecutive full frontend runs are green. `APP_SHM_SIZE` in `.env` changes the shared memory; the CPU and the memory of the containers are not capped.

### ADR-X48 The app containers stay without a CPU or memory limit (2026-12-04)

**Context.** ADR-X47 set `cpus: 8` and `mem_limit: 8g` on the app containers, with the reasoning that the numbers equal the host's own limits and therefore throttle nothing. The X5 audit found that AGENTS.md §10a already said the opposite in one line: "no container has a CPU or memory limit, so do not add one". The reasoning was sound but the rule is the rule, and a limit is the wrong tool anyway: xdist reads the CPU count through `psutil.cpu_count(logical=True)` and vitest through `os.availableParallelism()`, and both respect a container's quota, so any quota below the machine's core count means fewer workers than the machine has cores — the opposite of what ADR-X47 wanted.

**Decision.** The CPU and the memory limits are removed. The app containers have none, as before. `shm_size: 2g` stays: that is the size of `/dev/shm`, not a limit on what a container may use, and Docker's 64 MB default is too small for PostgreSQL and for Chromium in the e2e container.

**Consequences.** ADR-X47 stands in every other part: vitest still takes every core, the lint checks still run side by side, and the CI targets still run in performance mode. Only the two limit lines are gone.

### ADR-X49 The X5.5 reports belong to the DSCC and the manufacturers (2026-12-04)

**Context.** ADR-X46 scoped the X5.5 reports with `report.operations` (the DSCC) or `page.manufacturer` (the manufacturer), "any one of them is enough". That was written as if `report.operations` were a DSCC permission. It is not: it is the generic "run fleet and zone reports" permission, and the Police roles `police_inspector`, `police_countersigner` and `case_officer` hold it too. A Police user therefore passed the permission check, the scope fell back to "everything" (`ALL` is the default scope of a user role assignment), and the fixed reports answered 200 with **every manufacturer's rows** — including the owner's and the buyer's NID in full. The X5.5 prompt asks for the reports to the DSCC and the manufacturers only ("Reports (DSCC, all manufacturers; manufacturer, own only)"), and Revision X §3 asks every query to be scoped. The `CHASSIS` dataset had the same shape: it was already readable by the Police roles holding `chassis.view`, and X5.5 added the NID columns to it.

**Decision.**
1. **The audience is an organisation, not a permission.** A caller of the DSCC organisation sees every manufacturer; a caller of a manufacturer organisation sees only its own rows; **everybody else gets no row at all** — including a Police user holding `report.operations`. The permission still decides whether the endpoint may be called; the organisation decides what it may see. Both conditions must hold.
2. **The same rule for the builder.** The `MODEL_LICENCES` dataset follows the same audience. The `CHASSIS` dataset keeps its four columns from before X5.5 (`chassis_no`, `make`, `model`, `status`) readable for whoever could read them before — a Police user keeps them — but its X5.5 columns that carry the NIDs (`owner_nid`, `buyer_nid`) are empty for everyone outside the two audiences. The other X5.5 columns (the model, the sale date, the registration number, the owner name, the zone, the ward) stay: they are facts about a chassis, not personal data.
3. **Only a current sale is a sale.** `manufacturing.selectors._current_sales` took the newest sale row and kept it even when it was closed (`is_current = False`), while `reports.datasets._chassis_extra` took only the current one. Clearing the sale code closes the sale without a successor, so the chassis ↔ registration list showed a sale date and a buyer NID for a chassis the `CHASSIS` dataset showed as unsold. Both take the current sale now, and a chassis with no current sale has no sale date and no buyer NID in either place.

**Consequences.** No permission, role, setting or count changes: the permission count stays 149 and no role changes. The `POLICE` organisation's reach over the DSCC's manufacturer records is now nil, which is what the prompt asked for. The refusal is not an error — the endpoint answers 200 with no rows, because the caller has the permission but is not part of the audience; a caller without the permission still gets 403. The regression tests are in `apps/reports/tests/test_x55_audit_regressions.py`.

### ADR-X50 A production row shows the model's status beside the licence's (2026-12-04)

**Context.** ADR-X46 groups the X5.5 production rows by the approved model and reads its quota from the MODEL licence. The row carries two statuses, and they are not the same thing: the licence's own status (`licence_status`) and the model's status (`model_status`: `PENDING`, `APPROVED`, `REJECTED`, `WITHDRAWN`). A model may be withdrawn while its licence is still active, and a licence may lapse while its model is still approved. The X5 audit found that `manufacturing.selectors.model_production` emitted `model_status`, but it reached nobody: the `MODEL_LICENCES` dataset did not copy it, the fixed report's table had no column for it, and no filter reached it. A withdrawn model was therefore indistinguishable from an approved one in every production view.

**Decision.**
1. **`model_status` is a column of the production row.** It is copied into the `MODEL_LICENCES` dataset, shown in the fixed production report's table (with its Bangla and English labels), and carried in the row of the fixed endpoint. The two statuses are shown apart, in two columns, because they answer two different questions.
2. **Each status has its own filter.** The builder's dataset accepts `status` (the licence's) and `model_status` (the model's) as two separate filters. A filter the dataset cannot apply is still refused, never ignored (ADR-X46), and the new filter does not open the door to the ones a production row never carried (`op_zone`, `ward`).

**Consequences.** A saved definition that names only the earlier columns keeps working: the new column is added beside them, and a saved definition without it still runs. The permission count stays 149 and no role, setting or fee changes. The filter panel of the builder offers the model status as a drop-down, since the values are a closed list of the enum. The regression tests are in `apps/reports/tests/test_x55_audit_regressions.py`.

### ADR-X51 `DRIVING_LICENCE` is the learner permit, and its fee comes after the submit (2026-12-04)

**Context.** `DRIVING_LICENCE` existed before X6.1 as a *fee-first* licence application: X3.2 pre-wired it, and the seeded chain was the generic `SUBMIT → VERIFICATION → DECISION → LICENCE_FEE → ISSUE` with the `DL_LIC` fee, which was billed at the creation. The X6.1 prompt asks for the **learner permit**: the applicant applies, is verified, and receives a permit that says it is for learning only; the exam (X6.2) and the driving licence itself (X6.3) come later. The prompt's §4 Decisions table settles the one thing that differs from every other licence: the learner fee is paid **after** the submit, not before the form opens. The human was asked and chose to re-purpose the existing type rather than to add a second one, so that the per-NID DRIVING limit, the counters and the application numbers stay one thing.

**Decision.**
1. **`DRIVING_LICENCE` is the learner permit application.** The chain is `SUBMIT → LEARNER_FEE (PAYMENT, the `DL_LEARNER` fee) → VERIFICATION (TASK, `licence_verification_officer`) → ISSUE (SYSTEM, a `LEARNER` licence)`. X6.2 inserts the EXAM stage between the verification and the issue; X6.3 adds the `DL_LIC` fee, the decision stage and sets the kind back to `DRIVING`. Both extend the chain in place; neither re-purposes the type again.
2. **The form opens at the creation and the fee is invoiced after the submit.** This is the one exception to fee-first: the applicant writes their form first, and the `DL_LEARNER` invoice is raised by the chain's own payment stage when the submit has been accepted. `LICENCE_FEE[DRIVING_LICENCE]` therefore no longer names a fee, and `DL_LIC` stays in the fee table for X6.3.
3. **The kind of the licence issued is `LEARNER`**, and its validity is the setting's `LICENCE_VALIDITY_LEARNER` (90 days). The per-NID limit kind stays `DRIVING`, so the learner permit counts against the same limit the driving licence will count against later — one NID, one open driving application.
4. **The counter is a channel, not a second application type.** The counter entry creates the same application with `channel=COUNTER` and `assisted_by` set; the form, the age check, the documents and the chain are the citizen's own. The payment is taken from the panel of X2.3 (`payment.record_counter`), never from the counter screen.

**Consequences.** The number of application types, permissions, settings and fees does not change: three settings are added (`DL_MIN_AGE`, `DL_REQUIRE_EDUCATION`, `DL_REQUIRE_TRAINING`), no permission is added (`application.create_counter` and `page.applications` already exist), no model is added (the permit is a `licensing.Licence` of the kind `LEARNER`) and no migration is needed. The applicant's own screen shows the learner fee through the generic fee panel: the state is `LICENCE_FEE_DUE`, which the panel already reads. X6.2 and X6.3 extend the seeded chain and must keep the fee-after-submit shape until the `DL_LIC` fee arrives.

### ADR-X52 The learner permit's note is the prompt's exact text, and the age comes from the register (2026-12-04)

**Context.** Two things in the X6.1 prompt are worded exactly, and both are worth keeping exactly. The first is the note the permit must carry, in Bangla and in English: "শুধুমাত্র শেখার জন্য; রাস্তায় যাত্রী পরিবহন করা যাবে না" / "For learning only; passengers may not be carried on the road." The second is the minimum age (18, from the `DL_MIN_AGE` setting). The tempting shortcut for the age is the NID: a Bangladeshi NID carries the date of birth in its digits, so no date of birth would have to be asked for. But the NID is not a reliable date of birth (it is issued from other data, it may be transcribed wrongly, and the digits are not the person's own record), and `Person.date_of_birth` is already mandatory in the register and already asked for at sign-up. The DOB is the applicant's own business; the licence form does not carry it.

**Decision.**
1. **The permit's note is the prompt's text, word for word.** `licensing.documents.NOTES[LicenceKind.LEARNER]` holds that Bangla and that English, and the permit PDF renders both. The `LEARNER` permit says, in both languages, that it is for learning only and that passengers may not be carried.
2. **The age is checked against `Person.date_of_birth`, never against the NID's digits.** `driving.services.age_of` uses `Person.age_on(today)`; `DL_MIN_AGE` (18) is read from the settings at use time, never hard-coded. A refusal is one neutral line (`DL_TOO_YOUNG`) that says the minimum age and nothing else about the person.
3. **The age flag is raised where it survives.** `Flag.AGE_CHECK` is raised on the application when the form is saved, not when the submit is refused: the submit's refusal rolls back everything the submit itself wrote, so a flag raised there would never reach the officer. The save commits, so the flag is there for the officer to read.
4. **The date of birth is not in the form.** The `personal` section carries the name, the parents' names, the mobile, the e-mail and the blood group; the DOB comes from the register, which the portal asks for at sign-up and the counter entry asks for on paper.

**Consequences.** The citizen's form has two sections (`personal` and `address`) and no DOB field. An applicant whose register record is missing a date of birth is treated as under age and refused with the neutral message — a gap in the register is not a licence. The counter entry asks for the date of birth (it has to: the person may not be registered yet) and stores it in the register, so the citizen's own later application reads the same value.

### ADR-X53 The driving exam comes after the learner permit, and a failed exam does not take the permit away (2026-12-04)

**Context.** X6.1 issues the **learner permit** at the end of its chain (`SUBMIT → LEARNER_FEE → VERIFICATION → ISSUE`), and ADR-X51 says that X6.2 and X6.3 "extend the chain in place". The X6.2 prompt, however, sketches the exam *between* the verification and the issue, and the shared workflow machinery assumes that reading: `ISSUED` is terminal for every licence chain, and the policy validator (`engine._check_licence_chain`) demands that the issuing step be the last step of the chain. Two things pull against each other. The first is the rule the prompt also states — the applicant may sit the exam **only while the learner permit is valid** — which the permit-issued-first order satisfies and the exam-first order does not (there would be no permit to be valid yet). The second is the money: a retake must not cost the applicant another learner fee, which the permit-first order also satisfies, because the fee has already been paid once and the exam itself is free. The human was asked and chose both: the exam comes after the permit, and a refusal at the exam is not the loss of the permit.

**Decision.**
1. **The chain is `SUBMIT → LEARNER_FEE → VERIFICATION → ISSUE (the LEARNER permit) → EXAM`.** The permit is issued first and held while the applicant sits the exam. A retake costs nothing: no fee is raised between the permit and the exam.
2. **`ISSUED` is not terminal for the driving chain alone.** `workflow.transitions.can_move_for` lets a `DRIVING_LICENCE` application leave `ISSUED` for `EXAM_SCHEDULED`, `EXAM_PASSED` or `EXAM_FAILED`; every other licence type still ends at `ISSUED`. The policy validator was made type-aware in the same way: it now checks the issuing step against the step before it, so a chain that continues after the issue is valid for the driving type only.
3. **The exam stage waits for a time.** The EXAM step has no entry state: the application stays `ISSUED` (the permit is held) until the examiner books a slot, and only then does it become `EXAM_SCHEDULED`. A state that said "scheduled" before any time had been given would be a lie.
4. **When the attempts run out the application is rejected and the permit stays valid.** Failing the exam three times (the `DL_MAX_ATTEMPTS` setting) rejects the application, not the permit: the learner permit runs to its own expiry. Failing to pass the driving test does not stop someone learning to drive, and the applicant may apply again later. The rejection is the end of *this* application, not of the person's road to a licence.
5. **Every rule is a setting, and the signed sheet freezes its mark.** `DL_RETAKE_WAIT_DAYS` (7), `DL_MAX_ATTEMPTS` (3), `DL_MISSED_COUNTS_AS_ATTEMPT` (on) and `DL_EXAM_PASS_PERCENT` (60, X6.1's) are read from the master settings at use time. The pass mark that decides a result is the one the **signed score sheet** carries, so changing the setting afterwards never rewrites a result that has already been given.

**Consequences.** The driving chain is the only licence chain that continues after the issue, and the only one that has a task stage after a licence exists — so the `ISSUED`-is-terminal rule and the policy validator now both take the application type into account. The exam's mechanics are the X3.3 engine's, not new: the exam centre is an `AppointmentPlace` with the purpose `DL_EXAM`, the time is an `AppointmentSlot` taken under a row lock (so two examiners cannot both take the last place), and the marks are a `ChecklistRun` of the seeded `DL_EXAM` template with its three parts (written, oral, practical). The one new model is `DrivingExamAttempt` (`driving/0001`), the record of a sitting, which the rules read. The examiner's screen shows the rules in force, the booking and the attempts; the applicant's own page for the exam is X6.3's.

### ADR-X54 The driving licence closes the learner permit, a disapproval keeps the permit, and the old driver card is retired for new work only (2026-12-04)

**Context.** X6.3 closes the loop X6.1 and X6.2 opened: the applicant who passed the exam pays the `DL_LIC` fee, an issuing officer approves or disapproves with a reason, and the **DRIVING licence** (five years) is issued with its photo, its QR and the note that says it is not a BRTA licence. Three questions came out of that, and the human was asked about each.

The first is what happens to the **learner permit** once the driving licence exists. Both are licences of the same person; leaving the permit `ACTIVE` would mean two live driving documents, and the "one live licence per subject and kind" rule does not catch it because the permit has no subject — it is the holder's, not a vehicle's. The second is what a **disapproval** by the issuing officer means. ADR-X53 already settled the shape of a failure at the exam: it rejects the application, but the permit stays valid, because failing the driving test does not stop someone learning to drive. The third is the old **driver card** — the W9.2 system (`ApplicationType.DRIVER_CARD`, the `person_driver_licence` table, `apply_driver_licence`, `issue_driver_licence`, the `DRIVER_CARD` policy, the `DRIVER_LICENCE_REQUIRED_ITEMS` settings and the `apply-licence/` endpoint). The driving licence replaces it, but the cards already issued are real documents in people's hands.

**Decision.**
1. **The driving licence closes the learner permit.** `ACTIVE → CLOSED`, with the reason `DL_SUPERSEDED_BY_DRIVING_LICENCE`, a `CLOSED` event and an audit row. The permit is not deleted and not cancelled: it stays **readable** — in the citizen's licence list, on the driving licence's page, and in its own PDF, which then says it is closed — because it is the record of what the holder did between the learner stage and the licence. The driving licence is the only live one.
2. **A disapproval rejects the application; the learner permit stays valid.** The same shape as ADR-X53: the reason is recorded on the rejection, the applicant is notified, and they may apply again later. The permit runs to its own expiry; the rejection ends *this* application, not the person's road to a licence. A cancellation would have been the wrong word — the permit is not cancelled, the application that follows the permit is.
3. **The old driver card is retired for new work; the old data stays readable.** The `DRIVER_CARD` type cannot be started (`APPLICATION_TYPE_RETIRED` from `workflow.licence_apps.create`, `DRIVER_CARD_RETIRED` from `person.licences.apply_driver_licence`), its policy is **closed, not deleted** (`seed_policies` deactivates the policies of the retired types), and the frontend's type pickers lose the entry. What stays: the `person_driver_licence` table and its rows, the `licence-pdf/` endpoint that serves the old cards, the driver profile's list of them, and the settings that were validated against them. The `DriverProfile` **model is kept** — it is the driver profile the new system links to; only the `DriverLicence` model and the `DRIVER_CARD` type are retired.
4. **The tests move with the behaviour.** The W9.2 tests that protected *applying for a card* and *the card being issued* protected behaviour that no longer happens, so they were superseded by the driving licence's own tests (`apps/driving/tests/test_x63_driving_licence.py`) and removed from `apps/person/tests/test_licence.py`. The tests that protected what *stays* — the old rows are readable, the profile lists them, the old PDF is served, the expiry helper still computes — were kept and rewritten against the retirement. No test was weakened to make a change pass.

**Consequences.** The driving chain is now the only chain that **issues twice**, and it is the only one whose application carries two licences. The issuer therefore finds its licence by **kind**, not by `source_application` alone (`application_issue.issue_for_application` returns the first licence it finds, which would be the permit); the same issuer serves both issue stages and decides by asking the application whether it already holds a permit. The policy validator was made type-aware again: a driving chain may have two issuing steps, and the steps between them must be exactly the exam, the licence fee and the decision. The `DL_LIC` fee must stand before the licence is issued, exactly as the learner fee must stand for the permit (`DL_FEE_NOT_PAID`). Two settings govern the new life: `DL_RENEWAL_REQUIRES_MEDICAL` (on) makes the medical certificate a required paper of a driving licence renewal, and `DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT` (off) refuses the assignment of a driver without a valid driving licence when it is on.

### ADR-X55 The driver's minimum age is a setting, not the gazetted owner's age (2026-12-04)

**Context.** The X6 audit found two different minimum ages in the system, both called "the
minimum age", and nothing in the docs said why they are two. There is the **regulatory rule**
`MIN_AGE` (`core_regulatory_rule`, effective-dated, gazetted — Rule 4(1)), read through
`core.rules.int_("MIN_AGE", today)`; it is the age an **owner** of an e-rickshaw must be
(`person.services.assert_owner_eligible`, `workflow.checks`, `workflow.requests` — the owner
change on a vehicle). And there is the **setting** `DL_MIN_AGE` (18, the group
`settings.dscc.driving`), read through `driving.services.minimum_age()`; it is the age the
**applicant of a driving licence** must be. Both numbers happen to be 18 today, which is why the
divergence was invisible until the audit asked where each one comes from.

They are two different subjects. The owner is the person the vehicle is registered to; the driver
is the person who drives. A city may set a different age for a driver than the Rules set for an
owner — that is a city decision, made in the settings, without a gazette notification — and the
city may also change the driver's age without touching the gazetted owner rule. Reading the
driving licence's age from `MIN_AGE` would make the Rules' owner age silently govern the driver,
and a Gazette amendment to the owner rule would change who may hold a driving licence.

**Decision.**
1. **The driving licence's age is the `DL_MIN_AGE` setting**, read at use time from the
   `settings.dscc.driving` group — the same shape as every other limit of the module
   (`DL_MAX_ATTEMPTS`, `DL_RETAKE_WAIT_DAYS`). It is **not** the regulatory rule `MIN_AGE`.
2. **The two numbers stay separate and are never reconciled automatically.** A setting that
   drifts from the rule is a deliberate act by the city, and the docs name both so that a reader
   is not left guessing which one governs.
3. **The age is always the person's own date of birth** (`Person.date_of_birth`, through
   `Person.age_on`), never the NID's digits — this part of ADR-X52 stands and is unchanged.

**Consequences.** The driving module depends on `settings_store`, not on `core.rules`, so a
gazetted change to `MIN_AGE` does not move the driving licence's age and a change to `DL_MIN_AGE`
does not move the owner's age. The `DL_TOO_YOUNG` refusal names the minimum it applied and
nothing else about the person, as before. A city that wants the driver's age to follow the Rules
must change the setting as well — the docs (`docs/BUSINESS_RULES.md`, §"the driving licence")
name both numbers side by side so the gap is visible.

### ADR-X56 The garage application has its own chain, its own form and its own papers; the generic engine is tested on the types that still carry it (2026-12-04)

**Context.** X7.1 built the garage and charging point licence application. The generic
machinery X3.2 built — the fee-first `create`, the free-form section save, the documents from
the `LICENCE_DOCS_*` settings, the per-NID limit of one kind, the generic chain
(`SUBMIT → VERIFICATION → DECISION → LICENCE_FEE → ISSUE`) — was tested on the **garage**
licence application, because it was the one licence type with no module of its own. X7.1
changed three of those things at once, and the generic tests were riding on all of them.

The **chain**: a garage application does not end at a CRO's decision and a licence. It goes to
a **site visit** (the garage inspector looks at the premises), and only then to the decision,
the licence fee and the licences — and REVISION_X §8.4 puts the visit, the CRO's decision and the
licences in **X7.2**. X7.1's "done when" is "a garage+charging application reaches the
site-visit stage". So the chain for X7.1 is `SUBMIT → VERIFICATION (licence_verification_officer,
gates DOCS_VERIFIED) → SITE_VISIT (garage_inspector)`, with **no issuing step** and **no licence
fee** yet — the `GAR_LIC` fee belongs to X7.2, where the licence is issued.

The **form**: the garage application carries the gazetted facts of Rules 11, 14 and 15 (the
premises pin, the ownership or rent deed, the capacity, the chargers, the legal electricity
connection and the meter, the solar and net metering, the Government's approval, the fire
safety, the battery storage and disposal), and the **ticks** (`wants_garage`, `wants_charging`)
decide which parts of it are asked for. The generic engine's free-form section save (`{"dummy":
{"ok": true}}`) has nothing to say about that, and the module needs to own the form so the
frontend and the backend agree on it.

The **papers**: the garage's own papers (the four photos, the electricity meter, the
Government's approval) join the list, and the charging station's papers are required **only**
when the charging tick is on — before the form is filled the tick is unknown, so both sets are
required.

The **limits**: the garage application may take a place of the **garage limit** and/or the
**charging limit** — one application, two kinds of limit. The generic engine reserves one kind
per type (`NID_KIND`).

**Decision.**
1. **The garage application gets its own chain** (`SUBMIT → VERIFICATION → SITE_VISIT`), seeded
   by `seed_policies._garage_chain()` and dispatched from `_licence_chain()` for
   `GARAGE_LICENCE`. The generic X3.2 chain it replaces is recorded in `_OLD_CHAINS`, so the
   shape of what was superseded is not lost. The policy validator (`engine._check_licence_chain`)
   learned to accept a chain that ends at a site visit with **no** issuing step (`ends_at_visit`)
   and to skip the licence-fee check for it — the `GAR_LIC` fee is X7.2's business.
2. **The garage module owns its form** (`apps/garage/application_form.py`): the sections, the
   per-section fields, the ticks and the rules that follow from them. The engine still owns the
   save, the submit, the documents and the state; the module owns *what* is saved.
3. **A module that needs more than one limit kind registers its own rule**
   (`licence_apps.register_limit_kinds`). The garage application registers a callback that
   answers with the kinds its ticks ask for (`GARAGE`, `CHARGING`, or both), and the engine
   reserves each of them in turn — the first one that blocks refuses. A type with no rule keeps
   the one kind of `NID_KIND`. The counter of open applications (`open_applications_counter`)
   counts a registered type's applications only for the kinds their own ticks ask for.
4. **The generic engine's tests ride on the types that still carry the generic engine.** The
   free-form application and the generic chain are tested on the **`LICENCE_RENEWAL`** type
   (it has no module form and no licence fee of its own — the renewal fee is paid first), and
   the chain that issues a licence is tested on the **manufacturer**, with the generic X3.2
   shape seeded for it in the test (the way `apps/manufacturing/tests` does it). The garage's
   own rules are tested in `apps/garage/tests`. **Nothing was weakened** (AGENTS.md rule 14):
   the same rules are still checked, on a type that still has them; the garage-specific
   expectations moved to the module that owns them.
5. **The papers of a charging point are required only when the charging tick is on.**
   `required_documents.wants_charging_of(application)` answers `None` before the form is filled
   (both sets required), `True` when the charging tick is on (both sets) and `False` when it is
   off (the charging station's own papers are dropped). The `DOCS_VERIFIED` gate on the
   verification step therefore refuses a garage-only application that carries a meter copy as if
   it were required.

**Consequences.** The garage application reaches the **site visit** — the prompt's "done when" —
and the visit, the CRO's decision, the `GAR_LIC` fee and the licences are X7.2's work; the
`SITE_VISIT` step has **no** entry state, so the application waits in `AWAITING_ISSUE` ("the
DSCC has it now") until the inspector books the date. The garage module is registered in the
API router and in the settings, owns its namespace in the frontend (`garage.json` in Bangla and
English) and has its own menu item and route for the counter entry. The garage's **per-NID
limits** are the garage and charging counters that X2.6 and TODO.md said were missing for
charging — `person.nid_limits` now registers a `CHARGING` counter (`person.counters.charging`).
The `ChargingPoint` model gained an `owner_person` column (`geo/0008`), because the charging
point's owner is the applicant of the licence and the hub report needs to name them.

The generic engine keeps its generic shape; it is simply no longer the garage's engine. A
reader of `apps/workflow/tests/test_x32_licence_apps.py` will find the module form imported from
the garage module and the generic chain seeded by the test itself — both are deliberate, and the
module's own tests are where the garage's rules live.

### ADR-X57 A reverse migration deletes its own row with raw SQL, not with the ORM (2026-12-04)

**Context.** X7.1's whole backend suite failed three cases of
`apps/core/tests/test_migrations_reverse.py`: `iam-0010`, `iam-0011` and the W1.1 organisation
reverse. All three died with `relation "licensing_licence" does not exist`.

The failure had been seen before in the X6.2 and X6.3 runs and was recorded there as "a
pre-existing parallel collision between two xdist workers reversing the `iam` migrations on the
same `--reuse-db` database". **That diagnosis was wrong.** The failure reproduces with **no other
worker running** — it is deterministic, not a race. It is also **not** caused by X7.1: the same
three cases fail on the pre-X7.1 tree.

The real cause is in `apps/iam/migrations/0019_x34_committee_organisation.py`. Its reverse
(`remove`) deleted the committee organisation with `org.delete()`. Django's ORM delete is not a
plain `DELETE`: it builds a **collector** that walks the references of the row across **every**
app's historical models, so it can honour the `PROTECT` on the foreign keys that point at it. For
an `iam.Organisation` those references live in `licensing` (a manufacturer's licences),
`finance` (a treasury's payees and fees), `fleet`, `reports` and `workflow`.

Every one of those apps depends on an iam migration **later** than `0019` — `licensing/0001`
depends on `iam/0016`, `finance` on `iam/0011`, `fleet` on `iam/0011`, `reports` on `iam/0012`,
`workflow` on `iam/0011`. When the `iam` migrations are reversed past `0019`, Django **must**
unapply those apps first — their tables are dropped — and only then run `iam/0019`'s reverse. The
collector then asks `licensing_licence`, a table that no longer exists, and the reverse dies.

**Decision.**
1. **The reverse deletes its own row with raw SQL**, scoped to the app's own table
   (`DELETE FROM iam_organisation WHERE id = %s`). Nothing outside `iam` is touched, and nothing
   outside `iam` can still point at the organisation: those tables are gone by the time this
   reverse runs.
2. **The test is not weakened.** AGENTS.md rule 14 forbids weakening or deleting a test to make
   it pass. The test still reverses and re-applies; it now passes because the bug is fixed. The
   three cases were verified alone: `3 passed`.
3. **The general rule this establishes**: a reverse **data** migration that deletes a row must not
   use the ORM's `delete()` when other apps may already have been unapplied. A data migration
   runs in the middle of a graph teardown, and the collector's assumption — that every referenced
   table is still there — does not hold there.

**Consequences.** The `iam` migrations reverse and re-apply cleanly, and the reversibility test
covers the `iam` app again (it had been failing since W3.4). The other `iam` data migrations
were checked for the same pattern and are safe: `iam/0014`'s reverse is `noop`, and the remaining
`.delete()` calls are on the `RolePermission` and `UserRole` join tables, which no other app
references.

The X6.2 and X6.3 session logs' diagnosis of this failure is wrong and is corrected here and in
`STATUS.md`. The general lesson for the audit phases: a failure that "reproduces on the
pre-baseline" is **not** thereby a parallelism artefact — it was worth running the single failing
case alone, which takes four minutes and settles it.

### ADR-X58 One garage application may issue two licences; the places are created with them, and the expiry is driven by the place's own last day (2026-12-04)

**Context.** X7.1 built the garage and charging point licence *application* and left the
licences to X7.2. Three things in X7.2 have no answer in the machinery X3.2 built.

The first is the **one application, two licences**. A garage application may tick
`wants_garage`, `wants_charging` or both (REVISION_X §8.4: a garage **and/or** a charging
point). The workflow engine, however, assumes one licence kind per application: the issuing
step issues the licence the type's `LICENCE_KIND` names, and the chain validator
(`engine._check_licence_chain`) wants one issuing step and one licence fee. The fee codes
exist (`GAR_LIC`, `CHG_LIC`, and the renewals `GAR_RENEW`, `CHG_RENEW`), but a single fee
column on a step cannot carry two lines.

The second is the **places**. The geo `Garage` and the geo `ChargingPoint` are the subjects of
the licences — the licence's QR resolves to the place, and the place is what the registration
form picks (X7.3). The licences of other modules have a subject that already exists (a
vehicle, a person, a chassis); the garage module has to **create** its subject, from the
form the applicant filled (the premises pin, the ward, the capacity, the number of chargers),
and the two places are created by **two** applications of the same form.

The third is the **expiry**. REVISION_X §8.4 item 5 wants three things when the licence ends:
the garage is hidden from new applications, the vehicles linked to it are flagged on the
officer lists, and the owner is notified. The first two are **reads**, and they must be right
even if the nightly `licensing.daily` job has not run yet — an expired garage offered in a
picker is a licence issued in the past.

**Decision.**

1. **One application may issue two licences, and the engine asks the module for the fee
   lines.** `engine.register_fee_lines(type, callback)` lets a module say which lines a payment
   step raises; `engine.fee_lines_of(app, step)` asks the module first and falls back to the
   step's single `fee_code`. The garage module registers `kinds.fee_lines`, which answers with
   `GAR_LIC` and/or `CHG_LIC` — one line each, quantity one — from the application's ticks. The
   **one invoice** carries both lines (the prompt's own requirement: "one invoice with lines
   `GAR_LIC` and/or `CHG_LIC`").
2. **The module owns the issue.** `application_issue.register_issuer(GARAGE_LICENCE,
   issue.on_issue_stage)` — the module issues the licences of the kinds its ticks ask for, in
   order (the garage first, then the charging point), each with its own subject (the place),
   its own number and its own validity (`LICENCE_VALIDITY_GARAGE` and
   `LICENCE_VALIDITY_CHARGING`, 12 months each). The issue is **one transaction**: a failure
   anywhere leaves neither a licence nor a place behind. It is **idempotent**: an application
   that already has its licences and its places gets them back unchanged.
3. **The licence fee must stand.** A payment reversed or refunded after the fee moved the
   application on stops the issue (`GAR_FEE_NOT_PAID`). This is the same rule the driving and
   the manufacturing issuers follow; it is what stops a licence being issued against money that
   came back.
4. **The two places are created with the licences, and the garage carries the charging point's
   licence.** `geo.place_services.create_place` makes the `Garage` (with the capacity the
   applicant declared) and the `ChargingPoint` (with the number of chargers), both moved to
   `APPROVED`. The licence's **subject** is the place; the place carries its licence's number
   and last day in its own columns. A garage that also has a charging point carries the
   charging licence's number and last day in its two charging columns — that pair of columns
   **is** the link between the two places (there is no foreign key between them).
5. **The place's `licence_valid_to` is the mirror of the licence's last day, and it drives the
   expiry.** The renewal hook (`services.register_renew_hook`) writes the renewed licence's
   last day back onto the place (and onto the garage's charging columns for a charging
   renewal), so the place and the licence never drift. The **hiding** and the **flagging**
   read the **place's** column, not the licence's: `geo.selectors.pickable_garages` offers
   only the garages whose `licence_valid_to` is not past, and `fleet.selectors.vehicle_queryset`
   annotates each vehicle with the last day of the licence of the garage it is linked to
   today, which `fleet.serializers.VehicleListSerializer` turns into the flag
   ("গ্যারেজ লাইসেন্সের মেয়াদ শেষ"). A **date-driven** design is why the hiding and the
   flagging are right even before the nightly job has expired the licence row itself.
   (X7.3 widened the hiding: **the licence decides**, not the mirror column — see ADR-X59
   point 3. The mirror keeps its date-driven part, and the licence's status answers the
   rest.)
6. **The owner is told through the module's own event.** The generic `licence.expired` event
   already reaches the holder; the garage module listens to it and emits
   `garage.licence_expired`, whose message names the garage. The licences of the other modules
   are left alone (the subscriber checks the kind).
7. **The gate failures are shown before the click.** The CRO's decision waits for the site
   visit and the checklists (`VISIT_DONE`, `CHECKLISTS_PASSED`). The review payload now
   carries `gate_failures` — the gates that do not hold yet, with bn/en text — so the
   officer's screen says **why** the approval is closed instead of only refusing it.

**Consequences.** One application that ticks both ends with **two licences** and **two
places** (the prompt's "done when"), and a garage-only application with one of each. The
renewal of either kind extends the licence and the place with it. The garage that has ended is
hidden from the pickers, its vehicles are flagged on the officer lists, and its owner is told.

The engine grew two small hooks (`register_fee_lines`, `fee_lines_of`) and the module grew
its own issuer, its own renewal hook and its own expiry listener — the same shape the
manufacturer and the driving modules already have. A garage whose licence has ended is
**hidden, not deleted**: its own record and its vehicles' records stay readable, because a
licence in people's hands is a fact, not a row to be swept away.

### ADR-X59 A garage comes only from a licence; the picker needs a live licence, and the licence decides (2026-12-04)

**Context.** X7.3 wires the garage licence into the registration and onto the map. Three
things had no answer.

The first is **where a garage comes from**. REVISION_X §2 item 6 says "no manual garage
creation anywhere", and ADR-X58 made the garage module create its places as the **subject** of
its licences. But the geo API still had a `POST /geo/garages/` that made a garage row by
hand, and the officers' screen still had a "new garage" button. A garage made that way has
**no licence**, so under §8.6 it cannot be picked — a row nobody can use, made by a screen
that invites people to make it.

The second is **what the picker reads**. ADR-X58 point 5 made the hiding **date-driven**: the
place carries `licence_valid_to`, the mirror of its licence's last day, and the picker offers
only the garages whose mirror is not past. That is right before the nightly `licensing.daily`
job has expired the licence row — but it is **only** about the date. A licence that was
**suspended** or **cancelled** still had a future last day, so the garage stayed in the
picker. The mirror column cannot answer that question: it holds a date, not a status.

The third is **the licence's number**. G4-6 asks for the "approval number" the garage used
to carry. There is no such column anywhere in the system, and the licence's number is the
thing that stands in its place — but only if it is actually **shown** where the officers
would look for it: the garages list, the registration picker, the officer's garage options
and the map.

**Decision.**

1. **No manual garage creation, anywhere.** `GarageViewSet.creatable` is `False`; the
   endpoint refuses a hand-made row with `GARAGE_CREATION_RETIRED` (403). The officers' screen
   loses the "new garage" button for the garage kind (the charging point and the parking area
   keep theirs — the rule names the **garage**). A garage is created only by the licence
   application, so the licence's holder, the place's owner and the place's status are decided
   in one place instead of three.
2. **The licence columns are the mirror of the licence and are not writable by hand.** The
   garage's own `licence_no` / `licence_valid_to` and its two charging columns leave
   `place_services.FIELDS` and the write serializer: they are written by the licence module
   (`garage.issue`) and kept in step by the renewal hook (`garage.renewal`). The charging
   point and the parking area keep their typed licence columns — the rule is about the
   garage.
3. **The licence decides, not the mirror column.** `geo.licensing_view` reads the **licence**
   for a place: `licence_status` (ACTIVE / SUSPENDED / EXPIRED / CANCELLED / CLOSED / NONE)
   and `is_licensed` (ACTIVE **and** valid today). The picker filters on it
   (`live_licence_filter`, an `Exists` subquery correlated to the garage), so a garage with no
   licence, a suspended licence, a cancelled licence or an expired one is out of the picker
   **even when its mirror column still shows a free day**. The mirror column keeps its
   date-driven hiding (ADR-X58 point 5) — the two rules answer two different questions and
   both hold.
4. **The write path refuses it too, not only the picker.** A typed `garage_id` cannot slip
   past a hidden garage: `workflow.steps.validate_zone_garage` raises
   `GARAGE_LICENCE_INACTIVE`, and `fleet.services.assign_garage` refuses to link a vehicle to
   a garage that holds no live licence. The fleet link reads the licence on **today**, not on
   the link's start: a backdated link still needs a garage that is licensed now. The citizen's
   refusal stays **neutral** (rule 19) — the licence's state is not theirs to learn.
5. **The licence's number is shown where the approval number was.** The garages list has a
   licence column (the number and a chip for a non-active status), the registration picker
   shows the number beside the garage, the officer's garage options carry `licence_no` and
   `licence_valid_to`, the citizen's garage list carries them too, and the map shows the
   licence's number in the marker tooltip and the free places beside it. The map colours the
   markers by the licence's status: a licensed garage keeps the zone colour, a suspended one
   is amber, an expired or unlicensed one is grey.
6. **The demo places get demo licences.** The demo garages and charging points that the seed
   made by hand would otherwise be unusable (no licence → not pickable), so the data
   migration `geo.0010` gives them one — a demo owner (a garage licence needs a **person** as
   its holder), a number from the settings, a validity of 12 months, an `ADOPTED` event and a
   QR. The migration and the seed share one module (`geo.licensing_adoption`), written
   against an app registry so the migration can pass its historical models and the seed the
   live ones. It is **idempotent** (the `GEO_PLACE:<KIND>:<id>` reference is the marker) and
   **reversible** (the reverse removes exactly those licences and puts the places' mirror
   columns back). Only the **sample** places are adopted: the places that came in through the
   field-data import are real places of the city, and they earn their licence through the
   licence application.

**Consequences.** A garage that an officer made by hand is no longer possible, so the demo
data had to be brought in line with the rule — a migration that says so on its face. The
licence became the single source of truth for a place's standing, and the place's columns its
mirror: one fact, read from one place. The picker hides more than it did (a suspended garage
disappears before the nightly job would have expired it), and that is the point — a suspended
licence is a garage DSCC has stopped, and offering it in a registration form is offering a
licence that is not standing.

Two old tests asserted the retired behaviour (a hand-made garage through the API). They were
**updated to the new truth, not weakened**: the zone-scope rule (hard rule 3) is still tested
on the garage's **move**, and the retired create is tested as retired.

The full backend suite then found eight more, all from the same new fact — **a garage carries a
licence**, and a garage licence needs a **person** as its holder. The test builder that makes a
garage now makes it a licence and a holder; three things came out of that, and all three are
fixed **at the source** rather than in the tests:

- the builder made the licence's holder **the garage's owner** when the test named no owner. The
  holder is the licence's alone now — the garage keeps whatever owner the test chose (the tests
  that check "the picked garage keeps its own owner" check exactly that).
- the builder's licence started **today**, so a test that travels back in time (the SLA and the
  clock tests do) found the garage unlicensed. The licence is backdated, the way the world's
  maker licence is backdated (X3.1, ADR-X31).
- the world's garage had no owner and so could hold no licence. It has a garage owner of its
  own now, and the tests that counted people were updated to the new truth.

One more question came out of it: **does a closed garage still count against its owner's garage
limit?** It does — the **licence** counts, in its own part of the breakdown, because the limit is
about the licences a person holds (X2.6, X3.2). The place's own status is a separate part of the
same count. The test now says so, rather than leaving it unsaid.

### ADR-X60 The revenue trend and the revenue summary read the same rows; the KPI view keeps its own numbers (2026-12-04)

**Context.** X8.1 asks for the thirteen prebuilt reports, and the first thing it asks for is a
fix: *"Fix revenue trend vs summary consistency (same source, VAT rules, refunds)"*.

The two numbers were never the same number, and they could not be:

- the **revenue summary** (Q11, the reports' revenue, the revenue page) reads the **payments**
  (`finance_payment`, status `SUCCESS`, dated by `payment.paid_at`) and takes the **refunds paid
  out** off (`finance_refund`, status `PAID_OUT`, dated by `refund.paid_out_at`). A payment is
  spread over its invoice's fee lines in proportion to their totals (`revenue._split_by_fee`),
  so a partly paid invoice shows the share that was paid.
- the **revenue trend** (the dashboard's chart) reads the `rpt_kpi_daily` **materialised view**.
  Its `paid` CTE sums the **invoices'** `paid_total` — the whole invoice, never taking a refund
  off — and its `fees` CTE counts only `status = 'PAID'` invoices and adds up the whole
  `line_total`, not the paid share.

So the two differed by **exactly the refunds** and by **the part payments**, and the same
question — "how much money came in today?" — had two answers on two screens, neither of them
wrong about its own source and both of them called "the revenue".

**Decision.**

1. **The revenue trend reads the same rows the summary reads.** `revenue.daily_totals(user, f,
   permission)` returns the payments of each day minus the refunds paid out on that day, and
   `selectors._flow_by_day` returns it for the `revenue_total` column instead of reading the
   view. The trend is therefore the sum of the summary, day by day, and **the two cannot
   disagree** — not by a bug, not by a rounding, but by construction.
2. **The KPI view is left alone.** It still backs the other KPIs (the applications, the scans,
   the breaches) and still carries its own invoice-level revenue for the **history**. Rewriting
   its SQL would mean a new materialised view, a new migration, and the migration-reversibility
   test to re-argue. The view's revenue stays where it is; the **trend** simply stops reading it.
3. **The rule is general, not a special case for "today".** The old `_flow_by_day` mixed the two
   sources — the view for the days before today, the live rows for today — so the seam was the
   day boundary. The revenue column now reads one source for **every** day of the period, and
   the other columns keep their split. A payment made **yesterday** and a refund paid out
   **today** land on their own days, in both numbers.
4. **The refunds are dated by their own payout day, not by the payment's day.** The summary
   already did this; the trend now does too, because it reads the same rows. A refund paid out
   tomorrow does not take anything off today's revenue.
5. **The permission is the one that opens the revenue.** The trend uses the first of
   `report.revenue` / `page.revenue` the user holds, the same way the fixed revenue report does
   (`revenue.by_payee_channel`), so a zone-scoped revenue reader gets the zone's money and not
   the city's.

**Consequences.** The revenue chart and the revenue summary are now the same figure by
construction, and the test that says so is in `apps/reports/tests/test_x81_revenue_consistency.py`
— it asks for a refund, pays it out, and asserts that the two numbers still agree.

The cost is that the revenue trend is no longer free: it reads the payment and refund tables
rather than one pre-computed row per day. For the periods the dashboard draws (a day, a week, a
month) that is a small, indexed query; for a whole financial year it is more work than the view
gave, and the view is still there for the long history if it is ever needed. **The summary was
already reading the same tables**, so the dashboard's revenue number now costs what the summary
already cost — which is the price of the two being the same number.

One thing this does **not** do: it does not make the **view** right. The view's revenue is still
the invoices' `paid_total` with no refunds taken off, and its fee split is still the whole
`line_total` of the paid invoices. That is now the view's own definition, used for the KPI
history, and the reports read the payments. If the two ever need to agree again, the view is
the thing to change — not the summary.

### ADR-X61 The reports count the licence applications; each chain's clock is read where that chain keeps it (2026-12-04)

**Context.** ADR-X32 left a debt with its own words: *"Reports and dashboards do not count
licence applications yet (X8.1)."* X8.1 pays it. The exclusion was in two places — the
applications dataset (`rows_applications`) and the dashboard's queryset (`application_qs`) — and
both had the same reason: the licence chain's **state words** are not the registration chain's,
so a bucket written for registrations would call every licence application "not in review" and
every licence decision "not approved".

**Decision.**

1. **The licence applications count.** The exclusion goes. `application_qs` and
   `rows_applications` return every application, of both chains.
2. **The buckets know both vocabularies.** `in review` is the registration chain's
   `IN_REVIEW_STATES` **and** the licence chain's `LICENCE_IN_PROGRESS_STATES`; `approved` is
   `REGISTERED` **and** `READY_FOR_COLLECTION`/`COLLECTED` **and** the licence chain's `ISSUED`.
   A licence application that reached `ISSUED` is approved; a licence application at
   `EXAM_PASSED` is in review.
3. **Each chain's clock is read where that chain keeps it.** The registration chain writes
   `Application.sla_due_on` at the submit (W5.1). The licence chain sets no such column — its
   deadline is the **open task's** `due_on` (the step's SLA working days). The report reads
   both and calls the result the **effective deadline**: the application's own when it has one
   (the whole application's clock), the open task's otherwise (the current stage's clock). A
   clock breach is an effective deadline before today, in either chain.
4. **The task's cached `sla_state` is not read.** It is refreshed by the nightly job
   (`workflow.engine.refresh_sla`), so it can be a day behind the day the report shows. The
   report compares the deadline with today itself, so it is always fresh.
5. **The dashboard's registration pipeline stays registration-shaped.** `dashboard.pipeline`
   counts `NEW` and `REGULARISE` through the registration's roles (verification officer,
   inspector, countersigner) — it is the registration funnel, and the licence chains have their
   own stages. The X8.1 report "pipeline and clock breaches" is a separate dataset.
6. **The KPI view keeps its own numbers.** `rpt_kpi_daily`'s `apps` CTE counts every
   application with a `submitted_at`, so the applications trend already included the licence
   ones. Its `approved` and `breaches` CTEs still know only the registration's words — but
   nothing reads those two columns (the live KPI does), so the view is left alone rather than
   migrated for a number nobody shows. The rule of ADR-X60 applies here too: **the report reads
   the rows; the view is the view's own business.**

**Consequences.** A licence application now shows in the applications report, in the dashboard's
"in review" and "approved" numbers, and in the clock-breach drill-down — with its real deadline,
not a blank.

The cost is a second vocabulary in the reports. A reader of `selectors.py` now sees two sets of
state words and must know which chain a state belongs to. That is the price of counting the
licence applications at all, and it is paid in one place (`OPEN_FOR_SLA`, `APPROVED_STATES`)
rather than in each query.

The two chains' numbers are also on different clocks now: the registration's is the whole
application's deadline from the submit, the licence's is the current stage's from the task's
activation. A licence application can therefore be "in review" long after its registration
counterpart would have breached. That is the truth of the two chains, not a report's artefact —
the licence chain's stages really do have their own SLAs.

The tests are in `apps/reports/tests/test_x81_licence_applications.py`: a licence application is
counted, its state lands in the right bucket, and its open task's deadline makes it a clock
breach.

### ADR-X62 The thirteen reports are a catalogue of fixed specs; one export path serves both kinds of export (2026-12-04)

**Context.** X8.1 asks for thirteen ready-made reports with filters and exports, and the
report **builder** (W11.1) already exists for a saved definition. Three things had no answer.

The first is **how thirteen reports are held**. Thirteen endpoint functions with thirteen
permission checks and thirteen filter lists would drift — a report would keep a filter another
had dropped, or a permission would be checked in one place and not the other. The builder's
saved definitions are the opposite: a caller's own key, columns and filters, held in a table.

The second is **what an export of a fixed report is**. The export machinery is built for a
saved `ReportDefinition`: the worker re-reads the definition and writes the file from its
dataset. A fixed report has no definition row, so either it gets a parallel path (a second
queue, a second worker branch, a second download check) or it is made to look like one.

The third is **what "no masking" means for an export**. `REVISION_X.md` §3: the staff see the
NID, the mobile, the email and the address in full — everywhere, and an export is a file that
leaves the system, so it must not be the one place the numbers are softened. But the file also
travels by e-mail, and a file sitting in the object store outlives the session that made it.

**Decision.**

1. **One catalogue of fixed specs.** `apps/reports/catalogue.py` holds `REPORTS`, a tuple of
   `ReportSpec`: the key, the number (the prompt's order), the title and the description in
   both languages, the permissions that open it, the filters it accepts, the columns in order,
   the export formats and the builder. The list endpoint, the run endpoint, the permission
   check, the export and the screen all read that one row — so a report's permission, its
   filters and its columns cannot drift apart. The catalogue is **code, not data**: these
   thirteen are the system's reports, and a caller's own is the builder's.
2. **One endpoint, keyed.** `GET /reports/fixed/reports/` lists the reports the caller may
   run; `GET /reports/fixed/reports/{key}/` runs one. A report's builder is a pure function of
   `(user, filters)` — the scoping is inside the builder, so a report cannot forget it.
3. **The common filters are the seven.** `period` (with `from` and `to`), `op_zone`, `ward`,
   `module` and `status` — the same list for every report, and the report's own `filters` say
   which of them it offers. The filters are part of the filter's **identity**, so the cache
   key and the echo of the filters carry them (ADR-X61's rule for the module extends to the
   status).
4. **A report knows its own module.** The registrations report is the registration module's,
   the driving licences report is the driving module's — so asking for another module's rows
   gives an **empty** report, not a search across every table. The reports that span modules
   (the revenue ones, the pipeline) narrow by **the row's own** module. This was a real
   defect: only eight of the thirteen applied the filter, so the common filters did not
   narrow every report.
5. **One export path for both kinds of export.** `ReportExport` gains `report_key` and
   `filters`; exactly one of `definition` and `report_key` is set. The worker branches on
   which is set and builds the file; the queue, the poll, the download and the purge job need
   no second path. The filters travel with the row, so the file is built from **the same rows
   the screen showed** — the export is a snapshot of the screen, not a re-run with today's
   data.
6. **The report's own permission opens its export, not just `report.export`.** Checked in
   three places: at the queue, at the build and at the download. A caller who **loses** the
   revenue permission cannot still fetch a revenue export they queued earlier — the download
   is refused because the report may no longer be run, not because the row is not theirs.
7. **The export has no masking.** The rows are the rows. `REVISION_X.md` §3 says the staff
   see the full NID, mobile, email and address everywhere; softening a file would make the
   file the exception, and a report that cannot be read is not a report. The export lives for
   `EXPORT_KEPT_FOR` and the purge job removes it.
8. **A report with no rows cannot be exported.** `EMPTY_EXPORT` — a file with a header and
   no rows is not a report, and the screen shows "no rows" instead. `REPORT_TOO_LARGE` past
   `EXPORT_MAX_ROWS`, for the same reason: a file nobody can open is not an export.
9. **The screen is generic.** One page, one filter bar and one export panel serve all
   thirteen; the report's own `columns` and `filters` decide what is shown and what is
   offered. A new report needs a new spec row, not a new page — the thirteen are the reports
   the officers asked for, and the thirteenth to the hundredth should not cost a page each.

**Consequences.** A report is one row in `REPORTS`, and everything about it — the list, the
run, the permission, the export and the screen — reads that row. The price is that a report's
columns are a **contract with the screen**: the frontend's `MONEY_COLUMNS`, `DATE_COLUMNS`
and `COUNT_COLUMNS` sets decide how a value is formatted, so a new column must be added
there to be formatted right. That is a deliberate place for the rule to live: one file, one
list, and a value with no rule is shown as it comes.

The export's permission is checked three times, and the download check is the one that
matters: it is the only check that happens **after** the caller may have changed. The cost is
a download that fails with a 404 rather than a 403 when the caller has lost the report's
permission — the row exists, but the caller may not know it does.

The empty export is refused. A caller who asks for a report with no rows and wants a file
gets a refusal instead of an empty sheet; the screen's "no rows" is the answer. The cost is
one more error code, and the gain is that nobody sends an empty file to a committee.

### ADR-X63 One registry of column labels; the catalogue names the states the status filter narrows to (2026-12-04)

**Context.** X8.1's independent review found two things the code read did not show.

The first is the **export's headings**. The saved definitions' datasets carry their own
`(bn, en)` labels, but a **fixed** report's columns have no dataset — so the export headed every
column with the English column id in **both** languages. A Bangla PDF whose headings were in
English: the file's own title was in Bangla and its column heads were not.

The second is the **status filter**. It was a free-text box. The officer had to guess the
spelling of a state, and a wrong guess was not an error — it was **every row**, because the
filter simply did not match. A filter that fails open is worse than no filter.

**Decision.**

1. **One registry of column labels.** `apps/reports/labels.py` holds `LABELS`: a column id and
   its `(bn, en)` label. The datasets and the fixed reports both read it — the datasets' own
   label wins where they have one (the chassis sheet's `model_name` is the *approved model*, the
   model-licence sheet's is the *model*), and the registry fills the rest. So there is **one**
   place a column's name lives, and a new column cannot be half-translated.
2. **A column the registry does not know still exports.** The fallback is the column id in a
   readable form, in both languages — so a new column never breaks an export, and a missing
   label is a cosmetic gap, not a crash.
3. **The catalogue names the states each report may be narrowed to.** `ReportSpec.status_options`
   holds the states, read from **the domain's own enums** (`RegistrationStatus`,
   `ApplicationState`, `CertStatus`, `LicenceStatus`, `CycleStatus`, `InvoiceStatus`,
   `ChassisStatus`, `GarageStatus`, `CaseStatus`) — not a hand-typed list that would drift.
   `GET /reports/fixed/reports/` hands them to the screen, and the filter bar shows them as a
   **list**. A report that names its states cannot offer a filter that quietly shows everything.
4. **The money tiles are formatted as money.** The totals tiles showed the raw string
   (`"64250.00"`) while the table below showed `৳ ৬৪,২৫০` — the same screen, the same number,
   two ways. The tiles now go through the same formatter as the cells. One name means two
   things (`overdue` is a **count** in the registrations report and a **sum of money** in the
   fines report), so the tile is formatted by the **value's own shape** — the backend sends
   money as a decimal string and counts as a number.

**Consequences.** The registry is one more file to keep in step with the columns, and a column
added to a report but not to the registry falls back to an English heading in both languages —
which the tests catch (`test_the_headings_of_every_fixed_report_are_translated`). That is the
price of the registry being honest: it says what is translated, and the test says what is not.

The status options are the enums' values, so a new state appears in the filter bar the day the
enum grows — which is right: the report *does* filter by it. The price is that the list is
longer than a free-text box's hint, and the officer scrolls. That is the better trade: a wrong
guess used to show everything.

### ADR-X64 A send answers with an outcome, not with an exception (2026-12-05)

**Context.** The SMS sender's contract was `send(to, text, sender)` — it either returned `None`
or raised. The stub raised `NotConfigured("SendMySMS is not set up yet (phase I)")`, and every
real failure was the same kind of thing to the caller: an exception. But the failures are **not**
the same to the system:

* the **key is wrong** or the **account has no credit** — nothing will ever work, and retrying
  makes it worse (and costs nothing, but spams the gateway);
* the **phone number is wrong** or the **message is blank** — retrying sends exactly the same
  wrong message again;
* the **network is down** or the gateway answered **HTTP 500** — the same message sent a minute
  later will very likely work.

One exception cannot tell those three apart. A caller that retries everything retries a wrong
key; a caller that gives up on everything loses a message because a cable was cut. The prompt
asks for exactly this distinction, and the table of provider answers is given in it.

**Decision.**

1. **A send answers with an outcome.** `integrations/sms/base.py` gains `SmsOutcome` — `OK`,
   `PROVIDER_FAULT`, `PERMANENT`, `RETRY` — and `SmsResult` (the outcome and the provider's own
   words). `send()` keeps its three-argument shape, so the two callers that already existed keep
   working, but it **returns** the result instead of raising on a provider fault.
2. **`NotConfigured` stays an exception.** It is a *programming* fault (the environment is not
   set up), not a message that failed to go out. It must not be confused with a provider fault.
3. **The gateway's answers are mapped by their own words**, not by their shape: a wrong key or no
   credit → `PROVIDER_FAULT`; a wrong number or a blank message → `PERMANENT`; a network error, a
   timeout, a non-JSON answer or an HTTP 5xx → `RETRY`. The provider's own text is kept in the
   row, so the officer can read what the gateway said.
4. **The row is written before the gateway is called.** The outbox row carries the status, the
   attempts and the provider's answer, so a message that never arrives can be seen, retried and
   explained — and the retry is **idempotent**: the row is locked while it is sent and the status
   leaves `PENDING` only after the answer, so two workers cannot both send.
5. **A provider fault stops the retrying and tells the administrator** — at most once an hour,
   so one broken key does not fill the inbox. A permanent failure is not retried. A `RETRY` is
   retried with a back-off (1, 5, 15 minutes), up to `SMS_RETRY_MAX`.
6. **The key never leaves the body of the request** and never reaches a log. The adapter logs the
   event, the outbox id and the status — never the key and never the body.

**Consequences.** The sender is no longer "call it and hope": every path knows whether to try
again, and the operator can read the gateway's own words in the log. The price is a wider
contract — a caller that ignores the result sends a message whose fate it does not know. The two
callers (`apps/notify/sms.py` and the `sms_test` command) both read it, and the tests cover each
outcome.

The mapping is by the provider's **words**, so a new wording from sendmysms.net would fall
through to `RETRY` — the safe default (a message is sent twice at worst, never lost). The
mapping table is a single function, so a new wording is one line.

### ADR-X65 Every event that sends an e-mail sends a short text too (2026-12-05)

**Context.** The system sent e-mail to a citizen and, for a handful of key events, a text
message. The gap was that a citizen who does not read e-mail hears nothing: an application
approved by e-mail is invisible to them. The prompt asks for a text next to **every** e-mail
event — 84 of them — and that **overrides** REVISION_X §9, which had the text only for the key
events.

Three things make that hard.

1. **A text is charged by the character** (60 including the `DSCC:` prefix), and an e-mail body
   is far too long. Every event needed its own short text — 84 texts, each with the right
   variables.
2. **The texts are edited by an administrator** (the template editor exists and the matrix lets
   a channel be switched on). A seed that overwrites an edited text destroys the administrator's
   own words on the next deploy.
3. **The old texts were in two places.** `notify.defaults` held the e-mail and in-app texts and,
   for 20 events, the text message too. Splitting the texts across two files makes "does every
   event have a text?" a question no one can answer by reading one file.

**Decision.**

1. **`apps/notify/sms_texts.py` is the one place the texts live** — a dictionary of the event
   code and the short English text. `notify.defaults` keeps the rules and the e-mail and in-app
   texts; the text messages moved out of it. A test asks the question directly: *every event that
   sends an e-mail has a text* (and *every event whose rule sends a text has one*).
2. **The text is English, for both languages.** The gateway carries ASCII only for now, and a
   Bangla message costs more. The Bangla column of the SMS template holds the English text, and
   an administrator can replace it when the gateway grows Unicode.
3. **Two rules the texts follow.** *A number is never cut*: the cut happens at a word boundary and
   keeps every run of digits whole, so an application number, an amount or a date is never broken
   (a cut number is a number the citizen cannot type). *No link in a text*: the citizen opens the
   portal, and a link would be cut and would stop working.
4. **`Template` gains `is_edited`**, set when the template editor saves a change. The seed then
   **never** overwrites an edited row — it uses `get_or_create`, so a row it did not write is
   left alone too, and `--reset` overwrites it on purpose.
5. **The seed adds the SMS channel to the rules that already carry the e-mail** — the recipients
   who get the e-mail are the ones who get the text — and it **only adds**, never removes, so an
   administrator's own choice of channels survives a re-run. The seed is idempotent: a second run
   changes nothing.
6. **The per-event switch** `SMS_ENABLED_<EVENT>` (default on, and the master `SMS_ENABLED`) lets
   the administrator turn one event off, or all of them, without touching the environment.
7. **The limit is a setting** (`SMS_MAX_CHARS`, 60), not a constant, and the test renders every
   text with `catalogue.sample_values` and asserts the limit holds — the prefix included.

**Consequences.** Every e-mail event now sends a text too, so a citizen hears about an
application, a fee, a licence and an expiry whichever channel they read. The price is **84 texts
to keep true** — and the test that renders them all is what keeps them true.

The text is **short**, so it cannot say everything: a long reason is cut at a word boundary, and
the detail is in the portal. That is the trade the character limit forces, and the e-mail still
carries the whole story.

The **reason** an officer wrote when an application was sent back is free text, so it is the one
value that cannot be known in advance. When the message does not fit, the reason gives way: it is
shortened to the room that is left — cut at a word boundary, never inside a number — so the
application number always survives, and the whole reason stays in the e-mail, in the app and in the
portal. The shortening happens when the message is written, because only then is it known how much
room the rest of the text leaves.

The texts are English while the rest of the system is bilingual, which is a wart until the
gateway speaks Unicode. It is recorded as a gap, and the Bangla column is there for the day.

### ADR-X66 The one-time code at registration comes by SMS or by e-mail, as the citizen chooses (2026-12-05)

**Context.** The sign-up screen asked for a contact and **guessed** the channel from what was
typed (`contact.classify`): an e-mail address got an e-mail code, a phone number got a code by
SMS. The prompt asks for an **explicit** choice — a radio, SMS or e-mail — and the chosen
channel is what the code travels by. Two things made that more than a radio button.

1. **Only one code may be live.** The prompt says a new code invalidates the old one. The code
   did not do that: `otp.verify` took the newest row, so the older one was only *shadowed*. An
   older code that had been "replaced" still verified, as long as it had not expired.
2. **A login code by SMS is a different thing.** Keycloak's citizen flow
   (`dscc-citizen-email-otp`, bound to no client) uses the built-in
   `email-authenticator-no-enrollment` — e-mail only. Adding a SMS option at **login** needs a
   custom Keycloak authenticator provider, and `infra/keycloak/providers/` is empty.

**Decision.**

1. **The citizen chooses the channel at registration**, and the choice is stored on the code
   (`Otp.channel` already existed). Only the chosen channel is used; the other one is not sent
   as well. The answer is the same whether or not the account exists.
2. **A new code kills the older one.** `otp.issue` marks the older open rows of the same purpose
   and contact as used, so a code that was replaced cannot verify.
3. **The code is hashed** (`PII_HASH_PEPPER`), compared with `hmac.compare_digest`, valid
   `OTP_TTL_MINUTES` (10) minutes, locked after `OTP_MAX_ATTEMPTS` (5) wrong tries, not re-sent
   before `OTP_RESEND_SECONDS` (60), and limited to `OTP_MAX_SMS_PER_PHONE_PER_HOUR` (5) per
   phone per hour (and `OTP_MAX_PER_IP_PER_HOUR` per address).
4. **The code is never stored in plain text anywhere.** The outbox row of a code message is
   marked `is_otp`, and the SMS log shows *"OTP (hidden)"* — never the code. The row keeps the
   text so a retry can go out, but a code cannot be read off the screen of somebody who walks
   past it.
5. **A login code by SMS is NOT built, and the gap is recorded.** The prompt says not to build a
   workaround, and a custom Keycloak provider is not a workaround — it is the real thing, and it
   is a separate piece of work. The registration code is built; the ADR and the gap say exactly
   what a login code would need (a Keycloak authenticator provider in `infra/keycloak/providers/`
   that sends through our own gateway).

**Consequences.** The registration code now reaches the citizen by the channel they chose and by
no other, and a replaced code is dead rather than shadowed. The staff login is untouched —
Keycloak password and TOTP, as before.

The price is the gap: a citizen who registers by SMS and forgets their password **cannot** get
a code by SMS at the Keycloak login screen — only by e-mail. Until a Keycloak provider is built,
the "forgot password" path asks for the e-mail. This is recorded in `TODO.md` and in the gap
list, not hidden.

### ADR-X67 The public homepage is static files, not an app: no framework, no build step, no third-party host (2026-12-05)

**Context.** The DSCC e-Rickshaw system had no public face: whoever opened the citizen origin was
sent straight to the citizen portal, and a visitor who only wanted to know the fees, the notices
or the office hours had to sign in to find out. The H1 prompt asks for a government-portal style
**public homepage** in the spirit of `rickshaw.gov.bd`, and it is explicit about the technology:
plain HTML, CSS and a little JavaScript, **no framework, no build tool, no external CDN**, in a
new folder `homepage/`, served by the existing nginx container.

**Decision.**

1. **The homepage is static files.** `homepage/index.html`, `homepage/pages/*.html`,
   `homepage/css/site.css`, `homepage/js/site.js`, `homepage/assets/` and `homepage/content/*.json`
   are served by the nginx container that already serves the apps. There is **no npm package** for
   the homepage, no bundler, no framework and no build step: the files that are in the repository
   are the files that are served.
2. **No third-party host.** The fonts (Noto Sans Bengali, Regular and Bold) are **bundled** in
   `homepage/assets/fonts/`; the icons are inline SVG written for this project; the map on the
   address page is an **OpenStreetMap link**, not an embedded tile layer. A Playwright test
   collects every request the page makes and fails if any of them leaves the site's own host — so
   a "just add a CDN script" shortcut cannot slip in later.
3. **One shell, written by one script.** The top bar, the header, the menu and the footer are
   built by `js/site.js` from one template and injected into `<div id="site-header">` and
   `<div id="site-footer">`, so a page never repeats the markup and a change to the menu is one
   change. The pages themselves are shells: a skip link, the two mount points, `<main>`, the
   content scripts and the two `<script>` tags.
4. **The content is data, not markup.** Every visible string lives in `homepage/content/bn.json`
   or `en.json` and is pulled in with `data-i18n`; the FAQ, the notices, the fees, the services and
   the contact details are their own JSON files. An administrator changes a notice or a fee by
   editing a JSON file, never by touching code (see `MANUALS.md`).
5. **No cookies and no tracking.** The homepage sets no cookie, collects nothing and sends
   nothing. The only thing it stores is the language choice, in `localStorage`, and it works
   without it (the write is in a `try`/`catch`, and the page falls back to Bangla).
6. **The security headers are the nginx ones.** `X-Content-Type-Options`, `Referrer-Policy`,
   `X-Frame-Options` and a `Content-Security-Policy` that allows only same-origin scripts, styles,
   fonts and images (`img-src 'self' data:`) are added by nginx, not by the page. Because nginx's
   `add_header` in a `location` block **replaces** the inherited ones, the four headers live in
   `infra/nginx/homepage_headers.conf` and every homepage location includes that file — otherwise
   the locations that set their own `Cache-Control` would lose the headers.

**Consequences.** The homepage costs almost nothing to serve (static files, gzip on, the fonts
cached for seven days) and it cannot break the apps: it shares the nginx container but not a
single route with them. It is also **not** editable from the browser — a change to the menu, a fee
or a notice needs a deploy, which is the honest answer for a demonstration portal with no CMS.

The price: the homepage has no search, no live data and no forms of its own (every form lives in
a portal), and the two languages are maintained by hand, so a translator's change is a pull
request. The placeholder logo and the emblem have to be added by the human — the prompt puts the
official logo files out of scope.

### ADR-X68 The homepage's configuration is generated at container start, never hand-edited (2026-12-05)

**Context.** The homepage has to know three things it cannot know by itself: the path it is
served under, the URL of the citizen portal and the URL of the officer portal. In development
those are `http://localhost:8080/citizen/` and `http://localhost:8090/officer/`; in production
they are under `https://spectrumbd.net/erickshaw/`. Writing them into the HTML would mean a
different copy of the site for each environment.

**Decision.**

1. **`homepage/config.js` is generated when the container starts** and is **never edited by
   hand**. The template is `homepage/config.template.js`; the entrypoint script
   `infra/nginx/10-homepage-config.sh` runs `envsubst` over it and writes the result to
   `/etc/nginx/homepage-out/config.js`, which nginx serves at `/config.js`. Every value has a
   default, so a missing variable falls back to the development value instead of emptying a
   field.
2. **The variables are environment variables**, in the `.env` file like everything else:
   `HOME_BASE_PATH`, `HOME_CITIZEN_URL`, `HOME_OFFICER_URL`, `HOME_SIGNUP_PATH`,
   `HOME_APPLY_URL_TEMPLATE` and `HOME_DEFAULT_LANG`. They are documented in `.env.example` and
   `DEPLOY.md`.
3. **The nginx image's own `envsubst` step is not used for this file.** That step writes into
   `/etc/nginx/conf.d/`, which is the nginx *configuration* directory — a `config.js` there would
   be served at a path that no location matches. The dedicated entrypoint script writes to the
   `homepage-out` volume instead, and a named `location = /config.js` serves it. The script is
   numbered `10-` so it runs **before** the image's `20-envsubst-on-templates.sh`.
4. **The generated file is served with `Cache-Control: no-cache`**, while the static assets get
   seven days. A stale `config.js` would send a visitor to the wrong portal.

**Consequences.** One build of the homepage serves every environment, and changing a URL is a
change in `.env` and a restart — not a rebuild and not an edit. The trade-off is that the
homepage's behaviour now depends on six environment variables: a mistake in `HOME_CITIZEN_URL`
breaks the registration cards, and the Playwright spec is what catches it (it checks the card
hrefs against the configured URLs).

The generated `config.js` is a **build product, not a source file**: it is not in the repository
and `scripts/check_homepage_links.py` skips it (it checks the template instead), so a stray
hand-edit cannot quietly disagree with the environment.

### ADR-X69 One set of homepage files serves `/` and `/erickshaw/`: relative links, and the prefix is a build variable for the apps (2026-12-05)

**Context.** In production the whole system is served under `https://spectrumbd.net/erickshaw/`
(the citizen portal at `/erickshaw/citizen/`, the officer portal at `/erickshaw/officer/`, the
API at `/erickshaw/api/v1/` and Keycloak at `/erickshaw/auth`), while in development it sits at
the root. The homepage must work in both places, and the two React apps must work in both places
too — otherwise a citizen who signs in from the production homepage lands on a broken app.

**Decision.**

1. **The homepage's own links are relative.** `css/site.css`, `js/site.js`, `pages/faq.html` and
   the rest are written without a leading slash, and the pages live in one folder tree, so the
   same files resolve at `/` and at `/erickshaw/` with no rewriting. Only the links that leave the
   homepage — to the citizen portal, to the officer portal — are absolute, and they come from
   the generated `config.js` (ADR-X68).
2. **The prefix is one build variable for the apps: `VITE_BASE_PATH`.** It sets three things
   that must never drift apart, all from the same source: the Vite `base` (`vite.config.ts`), the
   router's `basename` (`src/shared/mountApp.tsx`) and the OIDC redirect and post-logout URIs
   (`src/shared/auth/oidcConfig.ts`). The value is compiled into the bundle, so a change of the
   prefix needs a **rebuild** — that is written on the Dockerfile and in `docs/DEPLOY_SPECTRUMBD.md`.
3. **`VITE_API_BASE` and `VITE_KEYCLOAK_URL` stay separate variables.** The API base and the
   Keycloak URL are read by the backend and by the apps independently, so they can move at
   different times; the table in `docs/DEPLOY_SPECTRUMBD.md` lists every one of them.
4. **The container answers at `/` internally.** The front proxy on the VM decides whether it
   strips the prefix or keeps it; the documented example keeps it and passes `/erickshaw/` on, so
   the nginx locations inside the container match the same paths the browser asked for. The
   **local simulation** (`infra/nginx/prefix-proxy.conf` and `make up-prefix`) does the same, so
   the human can test the prefix without touching the VM.
5. **Small, obvious cases were fixed; bigger ones were recorded as blockers.** The Vite `base`
   was the one blocker that was a *build* problem and it is fixed by `VITE_BASE_PATH`. The rest —
   Django's `FORCE_SCRIPT_NAME`, `USE_X_FORWARDED_HOST`, `SECURE_PROXY_SSL_HEADER`, the cookie
   `Path`, Keycloak's `KC_HOSTNAME` and `KC_HTTP_RELATIVE_PATH`, the client's redirect URIs and
   web origins, the CORS and CSRF origins, the QR and e-mail links — are all **configuration**, and
   the table in `docs/DEPLOY_SPECTRUMBD.md` gives the value for each. The ones that would need a
   code change are listed under **Blockers** in that file and in `TODO.md`.

**Consequences.** The homepage is written and shipped once. The cost is that the production
deployment has more moving parts than the development one, and that the prefix must be decided
**before** the image is built — a mistake there means a rebuild, not a restart. `docs/DEPLOY_SPECTRUMBD.md`
is the checklist that makes this visible: it lists all 28 places the prefix matters, with the
value each one must have and the check that proves it.

The prompt for H1 says to work on `master`; the standing instruction for this repository is to
work on `puku`, and the human's decision of 2026-12-05 kept that. The homepage therefore lives on
`puku` like every other piece of work.

### ADR-X70 The order-dependent test suite is fixed before any new spec is written, and the fix is the leak (2026-12-06)

**Context.** The whole backend suite ran on 2026-12-06 in Docker:

```
28 failed, 3353 passed, 4 skipped, 2 warnings, 11 errors in 5284.47s (1:28:04)
```

Every failing file **passes in isolation** — `apps/person/tests/test_x26_nid_limits.py` (10),
`apps/person/tests/test_nid_check.py` (6), `apps/iam/tests/test_keycloak_admin.py` (1 failed + 11
errors) and `apps/workflow/tests/test_services.py` (1) were each re-run alone and are green. The
cause is therefore **not** broken code: it is **shared state leaking between the apps** — a fixture
that is not cleaned up, a cache that is not reset, a setting written into the database and not
restored.

**Decision.**

1. **The leak is fixed first, before any new spec is written.** A red suite is untrustworthy: a
   failure cannot be told apart from a real regression, so every later result — a new spec's, a
   bug fix's — is judged against noise. X9.1 therefore begins with the leak, not with a spec.
2. **The fix is the leak, not a mask.** A `beforeEach` that wipes the database would make the
   suite green while leaving the leak in place, and the leak would then surface in production,
   where no test runs. The polluting test is found by bisecting the app list (`-p no:randomly`) and
   the offending state is cleaned at its source. The guard is a test that fails when the leak is
   put back.
3. **The suite must be order-independent.** It must pass with `-p randomly` and with
   `-p no:randomly`, and the same files must pass together and alone. That is the definition of
   "done" for this work.
4. **No test is weakened to get there** (AGENTS.md rule 14). If an expectation is genuinely wrong,
   it is updated to the new, more specific truth, with a docstring naming the ADR that governs it.
5. **The X9.1 prompt was rewritten** to name the ten modules, the chain each spec must walk, the
   rules for the specs and the state of both suites, so the work can be handed to **another
   session or another model** without rediscovery.

**Consequences.** X9.1 starts with a day of diagnosis instead of with a browser spec. The e2e
suite's thinness (30 spec files, but 19 hold a single test; the deep chains have no coverage at
all) is now explicit in the prompt rather than discovered module by module. And the e2e specs are
written to the same standard: **one seeded user per spec, no shared state between specs, and a
wait on the outcome rather than on a timeout** — a `waitForTimeout` in a spec is a defect, and a
spec that fails twice is a real fault, not a flake to retry.

### ADR-X71 The fitness validity has one source: the Police setting, not the rule table (2026-12-06)

**Context.** ADR-W-015 (W1.2) said that `FITNESS_VALIDITY_MONTHS` existed **twice** — as a
settings-registry key (POLICE / `fitness`, 12 months) and as a regulatory rule
(`core_regulatory_rule`) — and that one of the two had to go. W6.2 decided which one: the
**Police setting** is read (`settings_store.get_value("FITNESS_VALIDITY_MONTHS", issued_on)` in
`compliance/services.py`), and the rule-table copy was **left in place, dead**. It was not merely
redundant: the rule editor offered it, so a super administrator could change a copy that had no
effect at all and believe the fitness validity had moved.

**Decision.** The rule-table copy goes. (1) `FITNESS_VALIDITY_MONTHS` is removed from
`core/rule_schemas.py` and from `core/fixtures/regulatory_rules.json`, so the rule editor no
longer lists it and the rule table refuses the code with `RULE_UNKNOWN`. (2) The **Police master
setting** stays the single source; the certificate's `valid_until` is `issued_on` + that setting
− 1 day, read on the issue date. (3) `docs/BUSINESS_RULES.md` §2 records the retirement in the
"retired" row, so the seed table and the settings registry do not drift apart again.

**Consequences.** The rule table holds only the values the Gazette or a DSCC decision fixes
**and** that the code reads through `rules.get(...)`. The fitness validity moves from the DSCC
rule list to the police admins' settings page, where the police can actually change it — and
where it is audited with a reason like every other setting. The guards are
`apps/core/tests/test_rule_services.py` (the code is not a rule) and
`apps/compliance/tests/test_fitness.py` (the validity follows the setting).

### ADR-X72 A setting shows under the module that reads it (2026-12-06)

**Context.** The X3 audit found a medium: *"some settings sit in an unexpected module tab (refund
switches and chassis limits under Registration, driving-exam settings under Licensing)"*. The
module of a setting is not decoration — it decides the **tab** the setting shows under and the
**permission** that may change it (`settings.<owner>.<group>`), so a setting in the wrong group is
governed by the wrong people.

The audit named three. One was already fixed: the driving-exam settings moved to the `driving`
group in X6.1/X6.2 (`DL_EXAM_PASS_PERCENT` in migration `0017_x62_exam_pass_percent_group.py`).
The other two were still wrong.

**Decision.** The chassis limits move to the **Manufacturer** module and the refund switches to the
**Finance** module — the modules whose code reads them.

1. The **chassis limits** (`CHASSIS_MAX_SPEED_LIMITER_KMH`, `CHASSIS_MAX_HORN_DB`,
   `CHASSIS_FAILED_ATTEMPTS_FREEZE`, `CHASSIS_FAILED_WINDOW_HOURS`, `CHASSIS_SALE_CODE_LENGTH`)
   are read by `manufacturing/application_form.py`, `manufacturing/views.py`,
   `fleet/submissions.py`, `fleet/protection.py` and `fleet/sales.py` — the Manufacturer module.
   They get the group `chassis` (`settings.dscc.chassis`).
2. The **refund switches** (`REFUND_ENABLED_TREASURY`, `REFUND_REQUIRES_TWO_PEOPLE`) are read by
   `finance/refunds.py` — the Finance module. They get the group `refund`
   (`settings.dscc.refund`).
3. **Only the group moves.** The value, the type, the default, the reason and everything an
   administrator saved are untouched: a group is a UI grouping, and the code reads every one of
   these settings by its key. Migration `0018_x91_settings_module_tabs.py` moves the stored
   `core_setting.group` column, exactly as `0017` did for the driving-exam pass mark.
4. The two new groups come with **their own permissions**, because a group's permission *is* its
   group name. Both land in `dscc_admin` (which holds every permission but the Police and System
   ones) and in `super_admin`.

**Consequences.** The settings hub now shows the chassis limits under Manufacturer and the refund
switches under Finance — with the people who use them. The value of a setting is no longer
confined to a tab chosen by accident. The guards are `apps/core/tests/test_settings.py` (each
setting is in the module that reads it; the moved values are unchanged; the new groups have a
permission in their module) and `apps/iam/tests/test_registry.py` (the permission of a group sits
in the group's module).

### ADR-X73 A citizen link carries the `/citizen` prefix (2026-12-06)

**Context.** TODO.md H.4 (3) said: *"The receipt verify link has no route. `PUBLIC_BASE_URL/receipt/<token>`
is put in the citizen's receipt SMS/e-mail, but neither nginx nor the frontend has that route —
the link 404s."* That was found in the W1 audit and never fixed.

The gap was **not** only a missing frontend page. The citizen SPA is mounted under the **`/citizen`
basename** (`frontend/src/apps/citizen/main.tsx` → `mountApp('/citizen', …)`), nginx proxies only
`^~ /citizen(/|$)` to it (`infra/nginx/dev.conf.template`), and Keycloak registers the citizen
client's redirect URI as `{CITIZEN_BASE_URL}/citizen/*` (`infra/keycloak/configure.sh`). The
backend, however, built the receipt's link from `PUBLIC_BASE_URL` alone:

```python
return f"{str(settings.PUBLIC_BASE_URL).rstrip('/')}/receipt/{token}"
```

So the QR on **every receipt PDF** pointed at a URL nginx does not serve. Measured on the running
stack: `GET /receipt/<token>` → **404**, `GET /citizen/receipt/<token>` → **200**.

`apps/finance/receipts.py` was the **only** place in the backend that bypassed
`apps/core/links.py`. Every other citizen link already used the right shape:
`iam/otp.py:328`, `finance/documents.py:44`, `finance/payment_views.py:382`,
`citizen/payment_views.py:85` and the ten `notify/catalogue.py` call sites.

**Decision.** A link to a page of the citizen portal carries the **`/citizen`** prefix, and is built
from `links.citizen_base()`.

1. `finance/receipts.verify_url` returns `{CITIZEN_BASE_URL}/citizen/receipt/{token}`.
2. `core/links.portal_base` sends `/receipt/...` to the **citizen** origin, like `/citizen/...`.
   It used to send it to the public origin.
3. `PUBLIC_BASE_URL` stays what its name says: the origin of the **API** and of the payment
   callbacks. It is not the origin of a portal page.

**Consequences.** The QR on every receipt PDF now opens a page that exists, and the link follows
the citizen origin when the citizen portal runs on its own (W1.3, ADR-W-010). The guards are
`apps/finance/tests/test_payments.py` (the link, the QR built from it, and the citizen origin) and
`apps/core/tests/test_links.py` (the classification). The frontend test
`frontend/src/features/finance/receipt.test.tsx` mounts the **real** citizen routes with the
**real** basename, so a wrong path now fails the test — the old test mounted the page on a route of
its own and passed while production 404ed.

### ADR-X74 A citizen may appeal a rejected licence application from the portal (2026-12-06)

**Context.** The X3 audit found a medium: *"Citizens cannot appeal a rejected licence application
online (the notice tells them to appeal; only a counter filing works)."* It was deferred to X9.1
as TODO.md H.4 (5).

The chain below the citizen's entry point was **already licence-aware**. The `REJECTED` state is
shared with the registrations (`workflow/enums.py`: *"RETURNED, REJECTED and WITHDRAWN are
shared"*), `letters.appeal_deadline` reads no kind of application, and `appeals.file_appeal` has
no registration assumption — its two registration-specific steps (`_reserve_chassis_again`,
`_take_garage_again`) are conditional and do nothing for a licence application. The X3.2 fix
`6976ca2` even added the licence-specific `licence_apps.reserve_again` to the overturn path.

The chain broke in exactly **two** places:

1. `citizen/selectors.py` — `my_applications` excludes `LICENCE_TYPES`, because the licence
   applications have their own endpoints and pages (X3.2). The citizen's *own* appeal went
   through that lookup, so `GET/POST /citizen/applications/<licence-pk>/appeal/` answered
   **404** — the application was invisible before the appeal logic ever ran.
2. `frontend/src/features/licenceApps/pages/LicenceApplicationPage.tsx` — the licence
   application's page had no appeal block at all.

**Decision.** The citizen's **appeal** reaches every application of their own; only their
**list** keeps the licence applications apart.

1. `citizen/selectors.py` gains `my_appealable_applications` and `get_appealable_application` —
   the same ownership rule, without the licence exclusion. `my_applications` is unchanged, so the
   citizen's list still shows the licence applications in their own section.
2. `citizen/views.py` — `AppealView` and `CitizenLetterView` look the application up through the
   new selector. The rejection letter is reachable for the same applications, because the appeal
   page shows it.
3. The frontend renders the existing, generic `CitizenAppeal` component on the licence
   application's page, exactly as `ApplicationDetailPage` does for a registration.

**Consequences.** A rejected licence application is appealed from the portal, on the same deadline
and with the same officer decision as a registration — the counter filing stays available but is
no longer the only way. `MANUALS.md` §12 describes the citizen flow, and it is now true for the
licence applications too. The guards are `apps/citizen/tests/test_licence_appeal.py` (the appeal,
the list still apart, another person's application still not found, the rejection letter) and
`frontend/src/features/licenceApps/licenceApps.test.tsx` (the appeal form on the licence page).

### ADR-X75 A receipt's link carries the public page its QR opens (2026-12-06)

**Context.** ADR-X73 fixed the receipt QR's **URL**. It left the page itself unreachable by
anyone but a QR scanner: the receipt's token lived only inside the QR **matrix** in the PDF (a QR
is a picture of the URL, not the URL in text), and no endpoint handed the URL out.

`GET /finance/receipts/{id}/pdf/` returned only the **signed file link** to the PDF — a short-lived
link for the payer's own download. The `payment.received` notification carried the receipt
**number** but no link (`apps/notify/catalogue.py`, `PAYMENT_VARS`). So the public receipt page
(`GET /public/receipts/{token}/`, ADR-X12) had exactly one caller: a scanner.

**Decision.** The receipt's own link carries **both** links, because they are two different things
for two different readers:

1. `url` — the signed link to the PDF (the officer's or the payer's download). Unchanged.
2. `verify_url` — the **public** page the receipt's QR points at, the very URL the QR encodes
   (`receipts.verify_url`, ADR-X73). It needs no login (ADR-X12), so it is safe to hand out
   beside the PDF link.

**Consequences.** A payer who has the receipt can open the page without a scanner, and the e2e
spec walks the real path: pay → read the receipt's link → open the page in a browser that has
never signed in → read the summary. The guard is
`apps/finance/tests/test_payments.py::test_the_receipt_link_carries_the_public_page_its_qr_opens`
and the spec is `frontend/e2e/receipt-page.spec.ts`.

### ADR-X76 A person's photo may come from their own application's document (2026-12-06)

**Context.** The driving licence's issue stage prints the applicant's photo on the permit and on
the licence (`apps/driving/issue.py::_put_photo_on_person`). The photo is not uploaded to the
person directly: it comes from the **application's** own photo document — the file the counter or
the citizen uploaded with the application, whose `purpose` is `APPLICATION_DOC`.

`apps/person/services.py::copy_photo_from_application` copied that document onto the person by
calling the public `add_document`, which looks the file up with
`File.objects.filter(pk=file_id, purpose=FilePurpose.PERSON_DOC)`. An `APPLICATION_DOC` file is
not a `PERSON_DOC` file, so the lookup found nothing and the copy raised `DOCUMENT_NOT_FOUND` —
**every** time. The learner permit could therefore never be issued: the ISSUE_LICENCE stage
failed on the photo copy, and the whole driving chain stopped at the permit.

The X6.1 audit's own regression test had passed for the **wrong reason**: its fixture made the
photo file with `purpose="PERSON_DOC"`, a shape the upload path never produces. The test proved
the copy works on a file the application could never carry.

**Decision.** The copy links the file it is **given**; it does not look one up.

1. `apps/person/services.py` gains `_link_document` — the internal path that attaches a file the
   caller has already established belongs to the person (it was uploaded for them, or it is their
   application's own document). It checks the `doc_type`, stamps the actor and records the audit
   row, exactly as `add_document` does.
2. `add_document` keeps its lookup and its `PERSON_DOC` purpose check — it is the **public** path,
   where the caller names a file id and the purpose is the guard.
3. `copy_photo_from_application` goes through `_link_document`, because the file is the
   application's own photo, not a file the caller chose by id.

**Consequences.** The learner permit can be issued, and the photo on it is the photo the applicant
actually sent. The guards are
`apps/person/tests/test_services.py::test_the_photo_of_an_application_is_copied_onto_the_person`
(the copy happens, the right file and `doc_type`; a second copy returns `None`) and
`test_the_photo_copy_refuses_a_rejected_photo` (a rejected photo is not copied). The X6.1 audit
fixture now makes the file the way the upload makes it — `purpose="APPLICATION_DOC"` — so the
audit test would fail without this fix.

**Open.** `apps/person/tests/test_services.py` and
`apps/driving/tests/test_x6_audit_regressions.py` **error together** when run in one pytest
session and **pass alone**. That is a leak between them, of the same shape as the old leaks
#1/#2/#3 (H.3), and it must be found before the suite is called green.

### ADR-X77 The driving age is checked at the creation as well as the submit; a sitting closes its booking; the exam date is bounded; a mapped old card keeps its own last day (XR-2, 2026-12-07)

**Context.** The XR-2 review of X6.1–X6.3 (`docs/reports/review-XR-2.md`) found four places where
the built behaviour and the rules disagreed. The review prompt (`docs/prompts/XR-review-puku-work.md`
§6.2) asks for "minimum age and per-NID limit at create **and** submit"; the age was checked at the
submit only (ADR-X52), so an under-age application held the person's DRIVING place. A recorded
exam left its booking `SCHEDULED`, so the retake could not be booked (`APPOINTMENT_EXISTS`) and a
retake booking left the application `EXAM_FAILED`. The examiner's exam date was taken on trust. And
`licensing/0008` gave every mapped W9.2 driver card the five years of a new DRIVING licence and
copied `ACTIVE`, so a card that ended in 2025 was valid to 2029.

**Decision.**
1. **The age is checked when the application is started** (`licence_apps.register_form(…,
   eligible=…)`, driving's `services.assert_person_eligible`) **and again at the submit and the
   resubmit** (the register may change in between). ADR-X52's flag at the save stays for a date of
   birth corrected after the creation. The counter entry is **one transaction**: a refusal leaves no
   person, no application and no per-NID place behind.
2. **A recorded sitting ends its booking `DONE`** (the score sheet's own appointment, or the one
   booked for that day); a booking in the future cannot be closed by an attempt. A retake booking
   moves the application to `EXAM_SCHEDULED`; a booking that ends without an attempt returns it to
   `EXAM_FAILED` when there was one before. The application row is locked first by every exam write.
3. **The exam date is today or a day in the past that is not before the learner permit began**
   (`DL_EXAM_DATE_INVALID`); the rules are judged on that day as well as today.
4. **A mapped old card keeps its own `expiry_date`, and a card whose day has passed is `EXPIRED`**
   (`licensing/0009_xr2_legacy_card_validity`; `0008` is committed and not edited, AGENTS.md rule 12).
   The mapped rows still have no QR token and serve the old card's PDF (a follow-up).

**Consequences.** Tests that started an under-age application to test the submit's refusal now
correct the register's date of birth after the creation (`test_x61_*`, `test_x6_audit_regressions`);
the counter test that expected 201 for a child now expects 422 and nothing left behind. The
migration-reverse case for `licensing` goes back to `0007` (back to `0008` was a no-op).

### ADR-X78 Keycloak is the source of truth for a citizen's sign-in; the officer's changes go to Keycloak first, then the database (X9.3, 2026-12-07)

- **Context.** An officer may change a citizen's mobile, e-mail or username, lock the account, or set a password. The username, e-mail, password and "enabled" flag live in Keycloak; Django mirrors the e-mail and the phone.
- **Decision.** Every such change calls Keycloak **first**, re-reads the user when the username changed (a silent no-op is an error), then writes the database in one transaction. If the database step fails, the Keycloak change is undone and the officer gets a 503; the account is never left half changed. A mobile account's username is the local mobile (`01…`), so a mobile change changes the username, and the new contact is marked "verified by officer" (named in the audit row). The old contact is told that the sign-in changed (no new contact in the text). A reason is required for a login change, a lock and an unlock.
- **Temporary password** (super administrator only; `dscc_admin` lacks `citizen_account.set_password`): 16 random characters, set as temporary in Keycloak (a change is forced at the next sign-in) and every session is ended. It is shown once, in a `no-store` response, and is never stored, logged or audited. The usual way is the one-time reset link, which any holder of `citizen_account.reset_password` may send.
- **Realm change.** Keycloak refuses any username change while `editUsernameAllowed` is false, so the realm sets it to true (`realm-dscc.json`, `configure.sh`). Citizens have no account page that edits their username; only the `backend-admin` client does, and each change is audited. A per-officer hourly cap (`CITIZEN_ACCOUNT_CHANGES_PER_HOUR`, default 60) limits mistakes and abuse.
- **Review fixes (2026-12-07).** `change_login` holds the account row lock from before the Keycloak call to the end of the database write (an overlapping change waits; an undo cannot overwrite a committed change). A failed undo writes an audit row `citizen_account_undo_failed`. The realm's user-profile `username` attribute is editable by administrators only (`edit: ["admin"]`, `configure.sh` and the realm JSON), so a citizen cannot rename themselves in the Account Console.
- **Search.** A NID search is a POST body (hard rule 2); the list GET never takes a NID, and the CSV export has no NID filter.

### ADR-X79 One next-action function for every application (X9.4, 2026-12-07)

- **Context.** The citizen saw the next step in several places, each with its own words (the state wording in the tracker, the licence pages' own text, a status line in the list).
- **Decision.** `citizen/next_actions.next_action(app)` is the only place that decides what happens next, from the workflow state, the open invoice and the inspection booking. It returns a code, the bn/en title and text, a button with a portal path, the amount and due day, the appointment, and `blocking_party` (CITIZEN, DSCC, POLICE, COMMITTEE, NONE). The sentence is `STATE_INFO`'s (one source for the words); the table in BUSINESS_RULES maps every state. The API field is **`next_step`** (not `next_action`) because `next_action` already carries the old `{bn, en}` sentence on the tracker and the licence pages and many tests and screens read it; `next_step` is on the citizen list rows, the tracker (citizen and officer) and `GET /citizen/actions/`. The tracker's steps gain `progress` (DONE, CURRENT, PENDING, SKIPPED, FAILED) and the tracker gains `waiting_for` (party and since when).
- **E-mails.** The e-mail of the events that change what the citizen has to do ends with "Next step: …" (the same sentence). The text message keeps its 60 characters and does not carry it. Templates an administrator already edited keep their text.
- **Out of scope.** No policy or step changed; no estimated completion dates.

### ADR-X80 The starter data goes through the real workflow, in development only (X9.2, 2026-12-07)

- **Context.** The demo needs a small realistic data set; the old `seed_demo` was removed and a hand-written insert would skip every rule (numbers, fees, limits, audit).
- **Decision.** `seed_starter` builds the vehicles with the same service calls and simulation helpers as `simulate_application` (`workflow.services`, `workflow.simulation`), stopping each application at a different step; licences come from `licensing.services.issue`, cases from `enforcement.services.file_case`, makers and chassis from the fleet services. Each part looks for what it made before (NID hash, normalised chassis number, committee name, case subject) and skips it, so a second run adds nothing. It refuses to run unless `DEBUG` and `PAYMENT_MODE=mock` (rule 18). It uses only the garages that hold a live licence, because a garage cannot be created by hand (X7.3). The sale codes are shown once, in a git-ignored local file. The compose service is opt-in (profile `starter`): `make up` does not load demo data.
- **Not done.** A sixth garage (it would need a whole licence application per garage), committee seats (they need users holding the seat permission).

### ADR-X81 How the X9.1 end-to-end suite meets order independence and TOTP (phase X9 audit, 2026-12-08)

- **Context.** The X9.1 brief asked for a randomised-order backend run and said a `waitForTimeout` is a bug.
- **Decision.** (1) `pytest-randomly` is not added (rule 13); order independence is proved by the leak guards (`test_x91_leak_guards.py`) and by `-n 0` against the parallel run. (2) Two 31 s waits stay (`auth-totp.spec.ts`, `manufacturer.spec.ts`): Keycloak refuses a TOTP code used twice, so the next 30 s window is the only correct wait. (3) The manufacturer chain stays one long spec because each stage needs the previous stage's data.
- **Consequence.** A randomised run and the slowest-ten timings remain optional follow-ups (TODO.md).

### ADR-X82 One Officer, default zones on the role, and who edits the admin roles (X10.1, 2026-12-08)

- **Context.** X10.1 asks for the human's role list (Reviewer and Officer as one role), custom roles with zones, menus that follow the permissions, and a test that proves it. The prompt's table also says the Admin has "no finance or approval actions", which contradicts ADR-R-022 (administrators act on every approval task), on which the e2e chains rely.
- **Decision.** (1) `verification_officer` is merged into `officer`: `officer` holds the union of both roles' rights and the reviewer's rank (30); the data migrations `iam/0023` (assignments copied with the same scope and validity, the reviewer role deactivated, never deleted), `workflow/0020` (policy steps, application steps, tasks) and `notify/0007` (`ZONE_ROLE:` audiences) write their ledger into one audit row each, so the reverse undoes exactly what they did. A retired role cannot be switched on again (`ROLE_RETIRED`); `registry.RETIRED_ROLES` names it. (2) **Zones stay on the assignment** (`iam_userrole.scope_type` / `scope_ids`); a role carries only **default zones** (`iam_role.default_scope_type` / `default_scope_ids`, migration `iam/0022`) that pre-fill a new assignment and may be narrowed. (3) **The human kept ADR-R-022 (2026-12-08):** `dscc_admin` keeps every right except the Police and System settings and still acts on every task; the "no finance or approval" line of the prompt is not built. (4) Only the super admin edits the `super_admin` and `dscc_admin` roles (`assert_can_manage_role`; `assert_can_see_role` keeps the old reach for copying); with the permission ceiling, no administrator widens their own role. (5) The dashboard is the permission `page.dashboard`: the officer home (`HomeGate`) sends a user without it to their first allowed page (a committee member to the committee work) and a user with no page to the 403 page. (6) A copy made with "start from an existing role" and an edited list keeps the list as sent (before, the server added the copied rights back; found by the X10.1 e2e). (7) The tested role matrix lives in `apps/iam/role_matrix.py` and is generated into `docs/RBAC.md` §10 (the backend container does not mount `docs/`); the endpoint walk (`iam/tests/test_x101_rbac.py`) allows only a documented list of public and signed-in self-service operations; `GET /api/v1/police/` (the router's browsable root) was removed. `docs/RBAC.md` also gets the generated "permission → API operations" section.
- **Consequences.** `workflow/0020` moves policy and application steps (the shared definition the inbox and the dashboard read) but only **open** tasks: a finished task keeps its role (hard rule 6). An assignment of an inactive role reads `ENDED`, and the Roles list leaves the retired role out. 24 default roles (was 25). Tests that named the reviewer now name `officer`; tests that used the reviewer as "a role without right X" use `licence_verification_officer`, which still lacks it. An existing server needs `make migrate` (the merge) and then `seed_roles --add-missing`, `seed_policies`, `seed_templates`.

### ADR-X83 Ports from `.env`, and the mock NID portal on its own origin (X10.2, 2026-12-08)

- **Context.** X10.2: changing a port in `.env` must be enough, and the mock NID portal moves from `/nidmock/` on the portals to its own port.
- **Decision.** (1) Compose is the one place that builds addresses: an address line left empty in `.env` is `http://localhost:<its port>`; a filled line wins (LAN, proxy, HTTPS). `make ports` reads the resolved configuration and warns about a local address that names another port. (2) The prompt's names `MAILPIT_UI_PORT`, `MINIO_CONSOLE_PORT`, `DB_HOST_PORT` (and `MINIO_API_PORT`) are the new variables; the old `*_HOST_PORT` names stay as fallbacks so an existing `.env` keeps working. (3) `nidmock` is **published directly** (no nginx server block) and served at `/`; nothing proxies it, so it no longer trusts `X-Forwarded-Host` or `X-Forwarded-For`, and its session and CSRF cookies have their own names (ports of one host share cookies). (4) Nginx answers 302 for the old `/nidmock/` path on both portals; remove it in a later revision. (5) The record page's "verification history" is the hub's latest report per city and kind for that NID; the hub keeps no log of single checks, and none was added. (6) "No hard-coded port" is enforced by `scripts/check_ports.py` (part of `make compose-check`): a literal `localhost:<published port>` needs the words "default port" or "internal port" on its line. (7) The nidmock tests moved to the new addresses.
- **Consequence.** Production is unchanged. `DEPLOY.md` §20 lists what an existing development `.env` needs.

### ADR-X84 The garage inspector and the driving examiner decide their own stage (manual testing, 2026-12-08)

The garage chain's `SITE_VISIT` stage names `garage_inspector` and the driving chain's `EXAM` stage names `dl_examiner`, but neither role held `approval.act` or `page.approvals`, so only an administrator could finish them. Both roles now hold the two rights; `engine.can_act` still limits them to tasks of their own role and area. The X10.1 role matrix listed `approval.act` as a "must not" of `dl_examiner`: that row recorded the old grant, not a rule, and now says the examiner must not verify documents. A test requires every role a default policy names to hold both rights. Existing servers receive them from `seed_roles --add-missing` (part of the one-shot `seed`).

### ADR-X85 Manufacturer users never read the city dashboard (manual testing, 2026-12-08)

A manufacturer's login is scoped `ALL` and holds `page.dashboard`, so a private company read the city's registered and eligible counts per zone, the application pipeline and recent registration numbers. The dashboard endpoints (KPIs, questions, map summary, trends, activity, pipeline, drill-down, revenue by payee) now refuse any user of a manufacturer organisation, whatever a role grants. The permission stays: the report builder uses it, and each of its datasets has its own permission and narrows a manufacturer to their own company (X5.5). The officer home sends a manufacturer to "Licence and models".

### ADR-X86 Dashboard holders read the zone and ward lists (manual testing, 2026-12-08)

`GET /geo/op-zones/`, `/geo/op-zones/geojson/` and `/geo/wards/` needed `page.map` or `page.settings`, but the dashboards call all three for their filters and map, so most staff roles had an empty zone filter and a map without boundaries. `page.dashboard` and `page.zone_dashboard` now open these three reads (zone-scoped by that permission, as before); writing and the other layers are unchanged.

### ADR-X87 Three fixes from the browser walk of every workflow (manual testing, 2026-12-08)

(1) **Report cache audience.** Dashboard, zone and map answers were cached by the `page.dashboard` scope alone, so a user without revenue rights was served the revenue another user had loaded within the 60 seconds, and two users with different map or zone-page scopes shared an entry. The key now carries the scope of each cached page and, only for those who may read revenue, the revenue permission's scope. (2) **A new person takes the account's contacts.** A citizen who signed up by e-mail and filled the profile had no e-mail and no mobile on the person record, so the handover code could not be sent. A person *created* from a profile now takes the proved e-mail or mobile when none is typed; linking an existing person changes nothing, and older records are not back-filled (the owner adds a contact under Profile). (3) **The driving applicant's next step.** The chain passes `ISSUED` and `LICENCE_FEE_DUE` twice (ADR-X53); while only the learner permit exists the citizen is told to wait for the exam (not "done"), the first fee is called the learner permit fee (not "approved"), and a booked exam shows its date and place.

### ADR-X88 The human's answers to the manual-testing questions (2026-12-08)

(1) **The police verify nothing of DSCC's.** Any open task used to give the right to mark documents verified, so the police inspector could. Documents, NID, citizen link, re-run of the checks, garage change and registration area are refused to every police user (`approval_selectors.verifying_task_for`); the review page hides the controls (`can_verify`). DSCC staff keep what they had, also while a police stage is open. (2) **Police may open any licence application,** with NID and details: kept. (3) **The garage inspector may keep the driving exam access** that the shared `checklist.fill` and `appointment.schedule` give: kept. (4) **The police inspector reads cases** (`case.view`: read only, within their division or zone), so the cases they file appear on the vehicle profile; the same right shows them accidents and opens the case and accident reports (two tests moved to a countersigner as "a role without the right"). (5) **The garage site visit comes before its approval:** `VISIT_DONE` and `CHECKLISTS_PASSED` are implicit gates of the `SITE_VISIT` step, so they hold for applications already open and a policy edit cannot remove them; a failed checklist is answered by return, reject or a new visit. The test that approved the stage without a visit moved to this rule. (6) **The registration fee is not free:** the line "নিবন্ধন ফি-মুক্ত (তফসিল-২)" left the Blue Book cover.

### ADR-X89 Bangla-only papers and the driver profile that follows the application (the human, 2026-12-08)

(1) **Every generated PDF is Bangla:** labels and values print in Bangla; a value stored only in English prints as stored. This replaces "Bangla with English beside it" (X3.1) for the licences, cards, certificates, letters, invoices, receipts, Mushak-6.3, minutes, checklists and the report PDF. Excel and CSV exports, e-mails and screens are unchanged. The Gazette Form-3 plate keeps its printed word "E-RICKSHAW". (2) **No "not a BRTA driving licence" line** on the driving licence or learner permit (replaces REVISION_X §7 for the paper; the notification texts are unchanged). (3) **Garage and charging point licences print the premises** (name, address, ward, zone, capacity) **and the owner** (name, parents, NID, mobile, address). (4) **A driver profile is created when a driving licence application is submitted,** and by no other screen: person creation, "register as driver", a registration application and a driver change no longer make one. A vehicle's driver is named without a profile (the human's choice); enforcement and accidents can identify only a driver who has one. Profiles that exist without a submitted application stay, marked with a warning (the human's choice; history is never deleted). The profile lists the person's driving licence applications. Demo data (`seed_starter`) still creates profiles for its sample drivers. (5) **Blue Book:** it already lists every case filed on the registration or its vehicle; no change. Stored papers are made again with `manage.py remake_pdfs`; receipts, invoices and letters already issued stay as issued.

## ADR-X90 — No outside licensing agency is named in the system (2026-12-08)

**Status:** accepted (the human, 2026-12-08). **Changes** REVISION_X §7 and ADR-X89.

The SMS, e-mail, in-app and push messages, the screens, the public homepage and the papers name no
outside licensing agency; the "not a … driving licence" sentence is gone everywhere. The optional
outside licence number and expiry leave the screens, the API and the setting "Mandatory items for
the driver licence". Their two database columns are only renamed (`other_licence_no`,
`other_licence_expiry`), so nothing recorded is lost. A data migration cleans the stored message
templates and settings. Older decisions, revision documents and migrations keep their wording as
history. Messages already sent stay as sent.

## ADR-X91 — Zone limits are optional; changes from the fresh-database walk (2026-12-08)

**Status:** accepted for the zone default (the human, 2026-12-08); the rest are fixes.

1. **Every role covers all zones by default.** Limiting a user to a zone or ward is an optional choice of the administrator. The seeded roles already did so (a test now holds it). The development users `officer@`, `reviewer@`, `approver@`, `inspector@` and `traffic@`, which were seeded for zone Z3, now cover all zones; `approver.z1@` keeps one zone as the example of the optional limit. `test_seed_dev_users` moved to this rule.
2. **Naming a driver stays optional** in registration, on both channels (unchanged; the counter wizard now says so).
3. **Drivers page:** "Add person" is gone from Driver profiles. A driver profile comes only from a driving licence application (ADR-X89), so the button added nobody to that list. `PersonListPage.test` moved to this rule.
4. **A decided task:** a user without "view all" cannot open a task after deciding it. The page now says the task is finished and links to the inbox, instead of showing an error. Who may see what is unchanged.

## ADR-X92 — Open questions of the fresh-database walk (2026-12-08)

The human asked for best judgment on five questions.

1. **Factory visit and document round.** The visit may be booked at any time (X3.4), but it is marked done, and the factory checklists are started, only after the committee has approved the documents (`VISIT_BEFORE_DOCUMENTS`).
2. **Inspection before the booked day: unchanged (allowed).** No written rule forbids it, and a vehicle that arrives early would otherwise be turned away.
3. **Lost plate or Blue Book:** the police GD number is compulsory (`REQUEST_GD_REQUIRED`); a damaged one needs none.
4. **Licence status changes:** the holder is told of a suspension, reinstatement or cancellation (e-mail, SMS, in-app; company users e-mail and in-app) with the reason, and the portal shows the reason of a suspended or cancelled licence. A closed licence sends nothing: its replacement has its own notice.
5. **Mushak-6.3 serial: unchanged.** One series per payee is the design; the format with the payee code is still for the treasury to confirm.

## ADR-X93 — TEMPORARY: inspections on any date, for demonstrations (2026-12-08)

The human cannot wait for future dates while showing a whole workflow. One System setting, `DEMO_ANY_INSPECTION_DATE` (default off), lets past or present times be booked and a visit be finished before its day. The production settings ignore it (`DEMO_DATES_POSSIBLE = False`, hard rule 18). `/iam/me/` tells the screens. To be switched off, or removed, before go-live.

## ADR-X94 — Drivers and garage changed on the vehicle page update the current Blue Book (2026-12-08)

The human's decision (X10.3 audit). A direct staff change of drivers or garage on the vehicle page rebuilds those two sections of the current Blue Book and makes its PDF again, under the **same number**. The other identity sections stay as issued (ADR-X27). A driver-change **request** still issues a new book, unchanged.

## ADR-X95 — "I am the buyer" needs a verified account link (2026-12-08)

X10.3 audit, approved by the human. An account is linked to a person by typing a NID and a date of birth, so an unverified link no longer opens a chassis recorded to that buyer's NID: the sale code is needed until an officer verifies the account. The screens say so.

## ADR-X96 — One paper receipt number pays one invoice per payee (2026-12-08)

X10.3 audit, approved by the human. A counter payment whose receipt number is already on a successful counter payment of the same payee is refused (`RECEIPT_NO_USED`); before, only the form fee was checked. **Open:** if paper receipt books restart each year, limit the check to the fiscal year.

## ADR-X97 — Seeded administrators: a temporary password, set once (2026-12-09)

X10.4. The super admin (`SUPER_ADMIN_*`), the DSCC admin (`DSCC_ADMIN_*`) and the police admin (`POLICE_ADMIN_*`) are made from `.env` when the stack starts. Their password is **temporary** (Keycloak asks for a new one and for TOTP at the first sign-in) and an existing account keeps the password its owner chose. With `DEMO_KEEP_PASSWORDS=true` the password is permanent and every start sets it to the `.env` value again. `seed_super_admin --reset-password` sets it once more. The realm refuses a password the account has had before (`passwordHistory`), so a kept password that is already there is left in place and only the forced change is lifted; a password its owner replaced cannot be put back (X10.6). This replaces the part of ADR-W-001 under which every start reset the super admin's password.

## ADR-X98 — The demo data set: real services, quiet, and safe numbers (2026-12-09)

X10.4. `seed_demo` (compose profile `demo`) builds the data through the services the screens use, stage by stage, each unit in one transaction, and skips what it already made, so an interrupted run is resumed by running it again.

- **Nothing is sent** while it runs. Demo mobiles must look real, so they all start `013000`, and a demonstration install with a real SMS gateway never texts that block. Demo e-mail addresses use the reserved `.example` domain.
- **Refused** on a production build unless `ALLOW_DEMO_SEED=true`, and without `PAYMENT_MODE=mock`.
- **`--reset`** deletes records only on a development build and only when every person in the database is a demo person; history is never deleted piece by piece (rule 6).
- **Written directly** (no service shortens a validity): the end date of two fitness certificates and one garage licence, so that some renewals are due.
- **Not in the base stack:** BUET speedometer approvals. There is no official list to load, and inventing one would put false approvals on a real server; the demo set makes its own.

## ADR-X99 — The mock NID portal may run in a production-style install (2026-12-09)

The human's decision (X10.6): the deployment on the VM includes the mock NID portal, for demonstration, until a real NID service exists. It is **opt-in** (`COMPOSE_PROFILES=nidmock` with `NID_VERIFY_PROVIDER=mock`; the default is `off`), refuses to start without its own three secrets, runs with debug off and is published on the server's loopback only. This is an exception to hard rule 18 for this one tool; it holds invented records only. Remove it before real citizens use the system.

## ADR-X100 — The deployment under a path prefix, beside an earlier demo (2026-12-09)

X10.6. One stripping front proxy to the stack's HTTPS port (`infra/vm/nginx-spectrumbd.conf`); the application keeps answering at `/`. Signed file links are made for the path the file store sees and then given the prefix. The number of trusted proxies is a setting (`TRUSTED_PROXY_COUNT`). `docker-compose.prod.yml` stays a standalone file (the prompt's two-file command would merge the development stack into production). The local proof is a production build behind nginx 1.18 on a `.test` domain (`make up-rehearsal`, `make e2e-prefix`), not part of `make ci`. Every setting the backend reads must be passed by the production file or be named in `scripts/check_prod_env.py` (in `make ci`). Keycloak's STARTTLS follows `EMAIL_USE_TLS`. On the VM the new system runs as its own Compose project (`dscc-erickshaw`) beside the 2026-11-28 demo, which is not touched; removing that demo is the human's decision. `ALLOW_DEMO_SEED` stays on while demo records exist, because it also stops real texts to invented numbers.

## ADR-X101 — The first VM deployment is by IP address and ports, made by the AI (2026-12-09)

The human's decision, replacing X10.6's "the AI never logs in": deploy to 36.255.69.12 in `/opt/dscc`, reached as `:8080`/`:8443` (citizen), `:8090`/`:8453` (officer) and `:8030` (mock NID, public over plain HTTP, against ADR-X99's loopback default), with the demo data, Gmail and sendmysms. The domain setup of ADR-X100 stays available. Secrets were generated on the server; the human entered the mail and SMS keys there.

The same day the human moved it to `https://spectrumbd.net/erickshaw/` (no certificate warning), as ADR-X100 describes, still in `/opt/dscc`. The portal ports are no longer public; 8030 stays.

## ADR-X102 — The help assistant is a rule engine behind an interface (2026-12-09)

X10.5. **Decision:** the citizen and officer help chat answers without any AI model. `apps/assistant` has an `Engine` interface (`reply.py`) and one implementation, `RuleEngine`, chosen by the setting `ASSISTANT_ENGINE` (`rule`). A later engine (for example one that calls a language model) is another class behind the same interface and the same API; nothing in the views, the log or the widget would change.

**How it answers:** the message is normalised (NFC, case, Bangla digits to ASCII, light English and Bangla stemming, spelling variants and transliterations from `data/synonyms.json`, stop words), turned into concept tokens and matched with an idf-weighted overlap blended with a `difflib` ratio against two banks, `data/qa_bn.json` and `data/qa_en.json` (140 entries each, the same ids). A score under `ASSISTANT_MIN_CONFIDENCE` (45) gives an apology, three suggested questions and the hotline. An entry may be a **task**: a handler reads the user's own data through the services and selectors the pages use (`citizen.selectors`, `finance.selectors`, `workflow.search`, `approval_selectors`, `reports.selectors`), so zone scope and permissions are the pages' own (rules 3 and 19).

**Values are never typed (rules 1 and 21):** a fee, a limit, a validity or a reminder day in an answer is a placeholder (`{fee:REG_4P}`, `{rule:…}`, `{setting:…}`, `{nid_limit}`, `{city}`…) filled when the answer is built; a value that cannot be read becomes a neutral phrase, never a remembered number. A test fails if an answer types an amount.

**The log is not the audit log:** `AssistantLog` keeps the intent, confidence, matched id, language and audience of each question. The text is kept **only** when the question was not understood **and** holds no run of ten or more digits (also split by spaces or dashes) and no e-mail address; so no NID, phone number or application number is ever stored. A chat question changes no business record, so there is no audit row (rule on write paths concerns records of the system, not this counter); the report behind `assistant.view_log` lists the unanswered questions so administrators can add entries to the bank.

**Alternatives rejected:** a hosted model (cost, a person's data leaving the system, and no way to guarantee a fee quoted is the fee in force); an embedding model in the container (a dependency and memory for a bank of this size). **Consequence:** the bank is edited as JSON by a developer (MANUALS.md §22); an administrator screen for it is out of scope.

## ADR-X103 — Two assistants; officer access is portal access (2026-12-11)

X14. **Decision:** the citizen assistant and the officer assistant are two engines behind two endpoints (`POST /assistant/citizen/message/`, `POST /assistant/officer/message/`), each with its own audience of bank entries and its own set of data tools. The shared `/assistant/message/` is removed (every caller ships with this repository: the portals and the homepage). `Engine.answer(message, user, lang, context, tools)` is the interface: a later officer engine (X15) is given the same tools and so cannot read more than the officer may. `ASSISTANT_ENGINE` now chooses the officer engine only; the citizen engine stays rule-based.

**Citizen:** two lines of defence (hard rule 19). (1) No data tool takes an identifier from the message to find anything: each reads the signed-in citizen's own records. (2) `identifiers.py` finds anything that looks like a NID, mobile, application, registration, plate, chassis or licence number; unless every one of them is part of the caller's own records, or when the message asks about a relative's or another person's records or for a list of people, the answer is one fixed sentence ("আপনার নিজের আবেদন ছাড়া অন্য কারও তথ্য দেওয়া যায় না।"). Only the caller's own data is read to decide, so a number that exists and one that does not get the same words after the same database reads. A person's **name** cannot be recognised reliably; such a message is answered from the caller's own data or the public bank, which holds nothing about anybody.

**Officer:** the officer's access equals their portal access, record by record: person (`page.owners`/`page.drivers`, city-wide master as the person pages are; their vehicles in scope, the rest only counted; licences, cases and dues each behind the page's own permission), vehicle (`page.vehicles`/`page.fitness`/`page.enforcement` and each scope; part of a number or an owner's name only within `page.vehicles`, as the vehicle list and the global search do, otherwise the whole number), application (as the application page), licence (as the licence page). Data is shown in full (ADR-X01). Each lookup writes an audit row (`VIEW_SENSITIVE`, entity `assistant.lookup`, the kind of query, the record's id, found / none / denied), never the typed text. An officer's message is never stored in `AssistantLog` either.

**Alternatives rejected:** one engine with an audience switch (one mistake in a shared handler list would give a citizen an officer's tool); letting the citizen engine look an identifier up and compare the owner (the lookup itself would tell by its time whether the record exists).

## ADR-X104 — UI styles are an attribute and a token set; the choice is saved on the account (2026-12-11)

**Context.** X12 adds two designed styles (nothi, poth) next to today's look, selectable by DSCC (default), by each user, and by `?ui=` for demonstrations. Classic must not change.

**Decision.**
- A style is `<html data-ui>` plus a block of the same semantic tokens the components already use; a skin (`data-skin`) belongs to classic only, so under nothi and poth the skin blocks are overridden token by token and the `dark:` variant is switched off in CSS (`:not([data-ui='nothi'], [data-ui='poth'])`). Shape and type of the base elements are CSS keyed on `data-slot`, unlayered, and written so that no selector can match classic.
- Settings `UI_STYLE_DEFAULT`, `UI_STYLE_USER_SWITCH`, `UI_STYLES_ENABLED` (group *appearance*, permission `settings.dscc.appearance`, so an administrator can grant it to a custom role). The default must always be in the list: checked when either is changed, against the value in force at the start date and every later scheduled version, with both settings locked in one order (`core/appearance.py`). A stored combination that no longer fits (a role edit through the admin) is answered as the first style on offer.
- The public config is its own endpoint `GET /core/appearance/` (not a key in `/core/city/`, whose exact key set is tested); it is anonymous and cacheable for 60 s.
- The user's choice is `iam_user.ui_style` (empty = follow the default), read and written with `/iam/me/preferences/`, audited as `UPDATE iam.user` (language and theme changes are now audited the same way), validated against the settings. It is not a field of `/iam/me/` (that response is an exact shape in a test). `localStorage` and `sessionStorage` only cache it for the first paint; the server value wins after sign-in.
- Fonts come from `@fontsource` packages (the only new dependencies, allowed for fonts by the prompt) and are imported dynamically per style, so a classic user downloads none.
- `?ui=` is kept in `sessionStorage` (this tab, surviving the Keycloak redirect) and may show any known style, enabled or not: it is a demonstration tool; the user's own pick clears it.

**Consequences.** A style removed from the list disappears from the switch and users who had it fall back to the default without any data change. Adding a fourth style means: its id in `UI_STYLES` (backend and `styles.ts`), a token block, a font module, a locale name and a preview picture.

## ADR-X116 — The X13 audit: alarms go to the roles of a setting, a replacement plate gates the handover, and what stays out (2026-12-13)

**Context.** `/audit-phase X13` (five fresh auditors, one per sub-phase; it also stands as the independent ★ review of X13.1 and X13.2) found a setting that did nothing, a way round the handover gate and a few smaller faults.

**Decision.**
- `TAG_ALERT_ROLES` decides who is told of a cloned, tampered or foreign tag: a new notification audience `TAG_ALERT` (the holders of those roles, in any zone) replaces the fixed `ROLE:cro` and `ROLE:police_admin` in the defaults of `tag.clone_suspected`, `tag.tamper_open` and `plate.mismatch`. The default value of the setting is the same two roles, so nothing changes until an administrator edits it.
- A **replacement** plate order gates the handover like a new one: a duplicate plate cancels an unfitted new order and orders a replacement, and the registration must still pass the three-way check before it is handed over. (A duplicate after the handover is never asked again: the handover has already happened.)
- A check of a **blocked or retired** plate alerts (`plate.mismatch`): a lost or replaced plate back on the road is exactly what the alarm is for. A plate on order is no longer listed as an "old plate".
- A reader is registered **for the administrator's own organisation** only (the super admin may name another); a foreign id was creating the reader and then failing with a 500, the credential lost.
- The Tags page opens on `tags.view`, so the CRO (allocations), the collection desk (plates) and the police administrator (readers) now hold it too; they could not reach their own tab before.
- A chip counted against one model's quota is not fixed to a chassis of another model (`CHIP_MODEL_MISMATCH`).
- The alarms report finds the zone of a clone or tamper alarm, and of a blocked chassis chip, through the tag's bound object (the alarm names only the UID).
- A UHF EPC or TID is capped at 48 characters (the event column); a longer one is refused by the API and cut on the ingest path, never a server error.

**Not done, and why.** (1) Only `chassis.chip_mismatch` has an e-mail text and only `watch.hit` can be texted to duty officers: the other alarms are in-app (the prompt's "e-mail, SMS per setting" is met for the two events that reach people away from a desk; the rest is a follow-up). (2) A manufacturer's install taps the chip **before** the line is matched to the maker, so a genuine foreign chip's counter advances; closing it needs the chip's UID before the check (a design change). (3) The first install tap accepts any pass under `TAG_TAMPER_POLICY=WARN`; the inspection is fail-closed anyway. (4) The e2e is a reader spec and a chip spec; there is no plate-desk spec and no run of the tag specs under nothi and poth. (5) A key file readable by group or other only logs a warning.

**Consequences.** A role added to `TAG_ALERT_ROLES` is told of every alarm; an event added later with this audience follows the setting for free.

## ADR-X119 — The public homepage is server-driven: a shared draft, immutable published versions, fees by code only (2026-12-13)

**Context.** X10.8 turns the H1 homepage (static pages and JSON files edited in git) into a site DSCC staff edit themselves: pages, blocks, pictures and notices, with a draft, a preview, a publish and a way back. Nothing in the public site may become a way to put a wrong fee, a script or a stranger's data in front of the public.

**Decision.**
- **Draft = the working tables, publish = a snapshot.** `HomePage`, `HomeBlock`, `HomeNotice`, `HomeMedia` and `HomeSite` are the one shared draft. Publishing freezes them as a JSON snapshot in `HomeVersion` (never edited, never deleted). The public site reads only the latest snapshot. `has_unpublished_changes` compares the working copy with the latest snapshot, ignoring row ids, so there is no dirty flag to get out of step. Restore copies a snapshot back into the working tables (it publishes nothing). Same pattern as the X12.2 appearance editor.
- **Fees by code, never by amount.** A block stores fee **codes** (`finance_fee_type`); the amount is read through `finance.fees.get_fee` when the page is served (60 s cache, dropped on publish). The validator refuses `amount`, `price` and `amount_text` keys, unknown codes and fine codes. This keeps rules 1 and 21: the editor cannot type a number.
- **Rich text is an allowlist** (`sanitise.py`, stdlib `html.parser`): paragraphs, bold, italics, lists, headings 3-4 and links to `http(s)`, `mailto`, `tel`, a path or an anchor. `javascript:`, `//host` and backslash links are dropped. The shell cleans it again in the browser. No dependency was added.
- **Media is checked on the way in** (`core.files.upload`, Pillow re-encode, EXIF stripped, 24M pixel cap, size from the setting `HOMEPAGE_IMAGE_MAX_MB`). A picture needs alt text in both languages, a PDF a title. A file is public only if it is in the latest snapshot, or the caller holds a preview token for the draft.
- **Preview** is a Django-signed token (salt `homepage.preview`, 15 minutes) passed as `?preview=`; it shows the draft and is never cached.
- **Public status check** `POST /public/application-status/`: throttled per IP (`HOMEPAGE_STATUS_RATE`); it answers only when application number **and** mobile both match, with at most a timeline of titles and dates and the next step. Every failure is the same `{found:false}` with status 200, so it cannot be used to learn whether a number exists (rule 19).
- **Two permissions** in module Administration: `homepage.manage` (edit the draft, preview) and `homepage.publish` (publish, restore). Every write is audited (`homepage.*`) and takes one advisory lock so two editors cannot interleave a publish.
- **The shell** (`homepage/`) stays static: one `index.html`, hash routes (`#/`, `#/p/<slug>`, `#/signin`) so the same files work at `/` and `/erickshaw/` with no server rewrite, bundled fonts, no third-party request, `config.js` and the prefix as before. The old `pages/*.html` URLs redirect (301, relative target) to the hash routes.

**Consequences.** Numbers in running text (age, five per NID, pass mark, validity) are still words an editor owns; making them placeholders from the rules tables is a follow-up (TODO). A new block type means: an enum value, a validator in `blocks.py`, a renderer in `selectors._render_block`, a drawing in `homepage/js/app.js`, a form in the editor. The old `content/*.json` (faq, fees, notices, services, contact) are gone; the shell's own words stay in `content/bn.json` and `en.json`.

## ADR-X118 — Chassis protections are nine settings behind one module; an unknown chassis is allowed only by a switch and always flagged (2026-12-13)

**Context.** X16: DSCC wants to run the chassis check with some or all protections off (sale code, freezes, quota, parts, licence validity, inspection serials, chip) and, optionally, to accept a chassis number the master does not have. A switch scattered over twelve call sites would be read twelve ways inside one transaction.

**Decision.**
- Nine BOOL settings in the registry, group `chassis`: eight `CHASSIS_PROTECT_*` (default on) and `CHASSIS_ALLOW_UNKNOWN` (default off). They are changed with the ordinary dated, audited setting API; the permission is the existing `settings.dscc.chassis` (the prompt's `settings.chassis.edit` is this permission, no new one is added).
- `fleet/chassis_policy.py` is the only reader. `read()` takes one snapshot; `pinned()` holds it for a whole transaction (submit, claim) so one request never mixes two policies. A grep test fails if another module reads these keys.
- Never switchable: uniqueness of chassis and motor numbers, a USED chassis, an existing freeze, a rejected or reserved chassis, the audit trail. A freeze already set stays; a switch only stops new ones.
- "Turn all protection off" is one transaction: each switch gets its own setting version and audit row, plus one summary audit row (`CHASSIS_PROTECT_ALL`), and one announcement; there is deliberately no "turn all on".
- A change of any watched key emits `chassis.protection_changed` (e-mail and in-app to the holders of `settings.dscc.chassis` and `chassis.manage`) and shows a banner on the settings page and the officer dashboard while anything is off.
- An unknown chassis is entered by the applicant or the counter operator (`manual` block of the vehicle step), creates a vehicle with `chassis_source=MANUAL`, no reservation, flag `CHASSIS_NOT_IN_MASTER` (list, detail, verification, inspection, approval, Form-1 line, report 18). The inspector's "chassis" tick is the physical check; the final approver must answer add-to-master (existing X-R3.2 decision) or give a reason to keep it manual. `Vehicle.model_name_text` stores the typed model name.
- Citizens always get the neutral refusal (rule 19): a chassis that exists but is not free, or a number held by a vehicle, never differs from "not found" **in the claim**. With the unknown-chassis switch on, the step cannot be neutral by design: a number nobody holds is accepted with the flag, a held one is refused neutrally, so the step is a bounded existence check (the step throttle, and every typed number is audited as `fleet.chassis_lookup` without the number). With the sale code off, every claim is audited too.
- With the quota off the count never goes past the licence's total (`licensing_quota_not_over` is a database constraint): `quota.count_without_limit` counts the places that remain and leaves `quota_licence` empty for the rest.

- The "components" switch waives the part numbers and the plate photo at entry **and** at submit (`missing_for_submit`). The policy view is closed to manufacturer users (`page.manufacturer` was removed from it); the manufacturer entry form reads one boolean, `components_required`, from `GET /fleet/portal/me/` so it stops asking for the parts when they are waived (nothing else of the policy reaches the portal). The audit also moved the plate-fitting chip tap and the inspection page's part questions (`serial_checks`) behind their switches.

**Consequences.** A new protection is a `SWITCHES` entry, a registry line and a place in the module. Gaps (recorded in TODO): a vehicle created for a typed chassis stays after a rejection or withdrawal and holds its numbers (a later manufacturer entry of the same number then meets a duplicate); an off duplicate switch emits no `chassis.suspicious_attempt`; a future-dated switch change is not announced when it starts. The quota counter under-counts when the switch is off and the licence is full; reports of "used quota" are then a lower bound.

## ADR-X117 — Photos are normalised when attached, in place; documents embed only decodable, cropped images (2026-12-13)

**Context.** X17: the owner's photo was missing or wrong on the printed card. Reproduced and found: (1) `card_print` read at most 3 MB and embedded what it got; the upload limit is 5 MB and phone photos are 3–8 MB, so a larger photo was cut off, and WeasyPrint switches Pillow's `LOAD_TRUNCATED_IMAGES` on for the whole process when it is imported, so the cut picture "decoded" and printed with a grey lower part and no error; (2) EXIF rotation was never applied (the card's `object-fit` box was also unreliable); (3) the photo was looked up by the application's applicant, so after a transfer the current owner had none, and the first match was not tied to this registration's own application; (4) the photo size was never normalised. The demo seed's photos were 2.6 KB placeholder PNGs, so no demo ever showed the fault.

**Decision.**
- `apps/core/photos.py` is the one helper. `normalise_stored` replaces the bytes of a PHOTO or SIGNATURE file **in the same `core_file` row** (new object key, mime `image/jpeg`, new size and hash; audited with the old key) at each point where the document type becomes known: the Form-1 documents step (every save), `approvals.add_document`, `licence_apps.attach_documents`, `person.add_document` (PHOTO) and the officer's owner-photo upload. The row keeps its id, so no reference changes. Normalising at the upload endpoint was not possible: a file is uploaded before it is given a document type. The original object is deleted unless `KEEP_ORIGINAL_UPLOADS`.
- Normalising happens on **write** only (a step saved, the draft submitted, a document attached), never in the validators, which also run on a GET (they only check, read-only, that the picture decodes). The row is locked while it is rewritten and the original object is deleted **after the commit**, so a submission that rolls back keeps the applicant's original. A PDF is refused as a photo (`DOCUMENT_NOT_IMAGE`).
- The card takes the first **readable** candidate photo (`selectors.card_photo_candidates`), so an unreadable application photo never hides a good one the officer uploaded; `card-status` reports `has_photo` only for a readable one. The officer's upload must be their own, unused `PERSON_DOC` file (a file id is never enough to re-encode somebody else's papers).
- HEIC stays refused by the upload type check (no `pillow-heif`: no new dependency). Both bytes of the picture rule (blur, size) run on the normalised file.
- Printing reads with a hard limit, checks that the bytes decode with truncated-image loading **switched off** for the check (a lock guards the process-wide flag), crops from the centre to the printed box and embeds a JPEG with explicit mm size. Failure is `CARD_PHOTO_UNREADABLE`, never a PDF with an empty box. The driver ID card and the licence PDFs use the same helper.
- The box is cropped to its own proportion (24:30 in A6, 13:16 in CR80), not a fixed 3:4: the prompt forbids changing the card layout.
- No `subject` (OWNER / DRIVER) column and no migration for it: a registration application carries owner photos only (the drivers step has no photo document), checked in `required_documents`. Rejected documents, the NID copy and other types are excluded in the selector.
- "Upload owner photo" creates the owner's verified person photo document (choice 3), not a document on the closed application, because only a returned application accepts documents.
- `card.reprint_defect` is held by the super administrator only (added to `DSCC_EXCLUDED`); `fleet_document_print` gets `reprint_of` and `reprint_reason` (migration `fleet/0026`).
- Not in the code and not decided here: the Blue Book PDF prints no photo, so it needed no change.

**Consequences.** A new document that prints a photo calls `photos.embed_jpeg_uri`. A new place that attaches a PHOTO calls `photos.prepare`. A storage error while normalising is "not judged" (as the quality check), so a missing object is found at print time instead.

## ADR-X115 — Smart plates and chips: four reports in the existing catalogue, one `watch.hit` message, and no hardware result without hardware (2026-12-13)

**Context.** X13.5 closes the phase: the people who run the plates, the chips and the readers need numbers, the police need to be told when a reader flags something, and the manuals must say how each role does its part.

**Decision.**
- **Reports 14 to 17 join the pre-built catalogue** (`apps/reports/catalogue.py`, read side in `apps/tags/reports.py`): chips per manufacturer and model against the model's quota (allocated, handed over, installed, verified, waiting); plates per zone (ordered, bound, fitted, old plates and those past the deadline); mismatches, clones, tamper and blocked tags per day and zone; reader activity and the watch events each raised. They follow the catalogue's rules: one key, one permission list, XLSX/CSV/PDF export, labels in `reports/labels.py`. The catalogue's count guard moves from 13 to 17 (the thirteen of X8.1 keep their order and numbers); the "every report filters by a status" guard now covers the thirteen, because the four new reports are counts per model, zone, day and reader and have no row state.
- **Scope.** Chips follow the manufacturer rule of report 10 (a manufacturer sees its own, DSCC staff the ones in scope). Plates and alarms follow the caller's zone scope for `report.operations` or `tags.view`; a scoped officer never sees an alarm that cannot be placed in their zones. Readers follow the reader registry (own organisation, super administrator all) and the watch list's own scope for the events. No row holds a key, a MAC, a NID or a credential.
- **`watch.hit`** is sent once for each **new** watch event (a repeat inside the window is one more read, not one more message). It goes in-app and by e-mail to the police inspectors and in-app to case officers of the event's police division, and in-app to the police administrator; the duty officers (`WATCH_DUTY_ROLES`) are texted only for the reasons in `WATCH_SMS_RULES` (none by default, so a new system sends no text until the police choose). The text names the reason and the registration or tag, never a key. A staff member's SMS number is the phone on their account (staff have no person record).
- **No hardware claim.** The acceptance test for real chips is a procedure in `docs/HARDWARE.md` (10 chips per kind); `docs/reports/hardware-acceptance.md` is written only by a person who ran it. Nothing in the build says real chips were tested.

**Consequences.** The reports hub gains four rows without a new screen. Texting police on a flag is opt-in per reason, which keeps the SMS bill and the alert fatigue in the police administrator's hands.

## ADR-X114 — UHF readers: one signed credential per reader, counts-only answers, a watch list that only a person closes (2026-12-13)

**Context.** X13.4 lets UHF readers (handheld on a patrol, fixed at a garage gate or a road) send what they read. A reader is a small device on a street; its credential can be taken, and a tag's EPC alone can be copied by anyone with a reader. The system must raise alerts on what it reads without letting a copied EPC, a stolen credential or a replayed request hide a problem or clear one.

**Decision.**
- **One credential per reader** (`tags_reader.secret_enc`, encrypted with `pii.encrypt`). It is generated by the server, **shown once** in a `Cache-Control: no-store` response when the reader is made or its credential is rotated, and never again: not in a list, a later response, an audit row, a log or an error. This is the same kind of exception as the temporary password (ADR-X9.3) and the sale code (X4): a secret the human must copy once. `reader_sim` never prints it.
- **Vendor-neutral adapter** (`integrations/readers`): `ReaderAdapter` protocol; `GenericHttpAdapter` reads a JSON body `{"reads": [...]}`. A vendor gateway is a new adapter, not a change of the engine (rule 10).
- **HMAC-SHA256 over `<reader>.<timestamp>.<sha256(body)>`**, headers `X-Reader-Id`, `X-Reader-Timestamp`, `X-Reader-Signature`. Refused if older or newer than `READER_MAX_AGE_SECONDS` (60). Every failure answers the same generic `READER_AUTH_FAILED` (401); the "timestamp too old" answer is given only **after** the signature has been proven, so a stranger learns nothing about a reader. A signed request seen twice is refused (`READER_REPLAYED`, 409; unique (reader, signature hash)). Rate limit per reader (`READER_RATE_PER_MINUTE`, 429) and per IP.
- **Counts only.** The reader gets `received / stored / duplicates / hits`, never a reason or a rule, so a device in the field learns nothing about what was flagged.
- **A read is proven only when the tag answered its challenge** (X13.1 `verify_uhf`). An unauthenticated read is stored and may raise an alert, but it is marked "not proven" and **never clears, closes or downgrades** anything. A copied EPC therefore cannot answer for a vehicle.
- **Rules** (Police settings, all on by default): unknown tag (only when the EPC starts with `READ_EPC_PREFIX`, so a supermarket tag is ignored), blocked tag, fake tag (bad TAM or TID mismatch), registration not in force, fitness expired, unpaid fines at or above `ENF_READ_ALERT_MIN_DUE`, moved plate (handheld readers only: the plate was read without its body tag within `READ_PAIR_WINDOW_SECONDS`; with `READ_PAIR_NEEDS_PROOF` the partner must be proven), and same tag too far apart in too little time (`READ_CLONE_MIN_KM`, `READ_CLONE_MAX_SPEED_KMH`; position is the read's GPS, else the reader's pin).
- **The watch list**: repeats of the same rule for the same registration, tag or UID inside `WATCH_DEDUPE_MINUTES` merge into one event. **Only a person closes an event** (acknowledge, dismiss with a required note, or open a case through the existing filing page); no later read does. The list follows the user's scope (zone, or police division of the reader).
- **Permissions**: `tags.manage_readers` (register, rotate, disable), `page.watch` (see the list), `watch.manage` (act).
- **Dev tools** (`reader_sim`) run only when the tag simulator is enabled (rule 18).

**Consequences.** A stolen credential can send reads for one reader until it is rotated, but cannot read anything back and cannot clear an alert. A reader that is stolen is disabled in one click. One TagEvent is still written per read by the X13.1 engine (volume and retention follow-up).

## ADR-X113 — Smart plates: the registration carries the tags, the plate is fitted only after a three-way check, and a mismatch alerts but freezes nothing (2026-12-13)

**Context.** X13.3 puts an NFC chip and a UHF tag on every new number plate (and an optional UHF sticker on the body), so a plate can be told from a copy and from a plate swapped from another vehicle. The plates are made by a maker outside the system; the desk must know which tags go with which registration, bind them when the plate arrives, and prove at fitting that plate, QR and chassis agree.

**Decision.**
- **The plate object is the registration.** A plate tag is bound as `BoundType.PLATE` with the registration's id; the body sticker as `BoundType.BODY` with the vehicle's id. A replacement plate keeps the registration; the old tags are blocked, never reused (hard rule 6).
- **`PlateOrder` is the unit of work** (`PLO-YYYY-NNNNNN`): kind NEW or REPLACEMENT; status ORDERED → BOUND → FITTED (or CANCELLED). It holds the drawn tags, a snapshot of the live vehicle QR token, the maker's print file (PDF with the QR and the tag UIDs/EPC) and the server-produced `fit_check`. At most one open order per registration and one non-cancelled NEW order per registration (partial unique constraints).
- **Tags come from personalised stock** (`skip_locked`, in one transaction with the order). No stock: the desk's order is refused (`PLATE_NO_STOCK`); the automatic order simply makes none and the desk orders by hand later. A simulated tag counts as stock only while the simulator is on.
- **Binding when the plate arrives** needs the QR, the plate NFC tap and the UHF read, and all must be the tags ordered; each is verified by the X13.1 engine with the registration as the expected object. Anything else binds nothing.
- **The three-way check at fitting** (`plates.fit`): the QR resolves to this registration; the plate NFC verifies against it with tamper closed; the chassis chip verifies against the vehicle's chassis, **required only when the chassis has a chip** (X13.2, fail closed). A photo of the fitted plate is required. A failed leg is not final (the officer may try again) but alerts; a tap that proves nothing is a retry and alerts nothing (the same retry reasons as chassis chips).
- **The gate.** While a NEW order is ORDERED or BOUND, the handover refuses (`PLATE_THREE_WAY_REQUIRED`): the plate cannot be handed over before it has been fitted and checked. A registration with no order is an old plate and is not gated, so nothing already issued is stranded. A replacement plate's fitting is not gated (the owner already holds the vehicle).
- **When it starts is configuration** (rule 21): `SMART_PLATE_FROM` (empty = off), `PLATE_BIND_AT` (ISSUANCE or HANDOVER), `BODY_TAG_REQUIRED`, `SMART_PLATE_DEADLINE` (the date after which an old plate is "due"; the desk's list of old plates flags it). The `registration.issued` event subscriber orders in ISSUANCE mode; `handover.start` orders in HANDOVER mode.
- **Levels of a plate check** (`CheckLevel`): QR only ("RFID was not checked" is always said), QR + plate NFC, QR + plate NFC + chassis chip. The chip alone never raises the level. A QR that is out of the officer's scope is answered like an unknown QR.
- **Duplicate plate.** `workflow.effects._duplicate_plate` re-issues the QR, then `plates.replace_for_duplicate` blocks the old tags, cancels open orders and orders new tags (a REPLACEMENT order) when smart plates are on. If no stock is left the old tags stay blocked and the desk orders by hand.
- **Alerts without freezing.** Real mismatches (not retries) emit `plate.mismatch`, in-app only, to the CRO and the police admin, never to the citizen. Nothing is frozen on a plate mismatch (the plate can be fixed at the desk; the chassis freeze of X13.2 stays for the inspection).
- **Permission** `tags.plate_desk` (module registration) for the desk and the CRO; checking a plate needs `tags.verify`. Vehicle scope applies (`scope_vehicles`).
- **Neutral to citizens.** No plate endpoint is open to a citizen and nothing a citizen reads names a tag, a reason or a failed leg.

**Consequences.** Plates already issued stay old until replaced or until the deadline policy is acted on by the corporation. The UHF challenge answer is still the X13.1 test scheme until X13.4. The officer app tap (M7.1) and a browser test of the plate desk (the dev simulator endpoint only drives chassis chips) are open gaps.

## ADR-X112 — Chassis chips: the quota bounds the chips, a chip is installed once on a number, and the server judges the check (2026-12-13)

**Context.** X13.2 puts a chip on every chassis a manufacturer builds, so an inspector can tell the real chassis from a relabelled one. The chip comes from DSCC stock, goes to the manufacturer within the model licence's quota, is installed with a first tap, and is checked again at the fitness inspection and on the road. The X5.4 quota and freeze are reused.

**Decision.**
- **Allocation is bounded by the MODEL licence's `quota_total`, counted separately from `quota_used`.** Chips allocated to one licence never exceed its total, whatever the manufacturer has entered so far; entering a chassis still takes its quota place as before (X5.4). The licence row is locked first (licence, then allocation, then chips: the lock order of rule 16 is not touched), and stock is taken with `SELECT … FOR UPDATE SKIP LOCKED`, so two allocations at once never share a chip.
- **A chip is issued with a chassis number, or the manufacturer gives it once.** `CHASSIS_NUMBER_ASSIGNED_BY_DSCC` (default on) makes DSCC generate N numbers from `CHASSIS_NUMBER_PATTERN` (`{MFR}`, `{MODEL}`, `{YYYY}`, `{SEQ:n}`); a number already used by a chassis, a vehicle or another line is skipped. **Chassis numbers are stored normalised (upper case, no dashes or spaces: BUSINESS_RULES §9), so the printed number has no dashes either.** One chip per chassis number is a partial unique constraint.
- **The allocation is a signed hand-over:** `PREPARED` (DSCC's paperwork, chips still in stock) → `HANDED_OVER` (chips `ISSUED`) → `RECEIVED` (the manufacturer signs; only now may a chip be installed). The PDF lists chip UID, chassis number and a QR per row and carries both signatures. A prepared allocation is not shown to the manufacturer.
- **Install = the first tap, checked like any other** (the X13.1 engine), plus a photo of the plate with the chip (the organisation's own upload). The chip must be on a **received allocation of this manufacturer**; another maker's chip and a chip that does not exist give the same `CHIP_NOT_FOUND`. A failed first tap installs nothing. The chip is tied to its `ChassisMaster` when the chassis is entered (`fleet.submissions.add_chassis` calls `chips.attach`), or at once when the chassis already exists. "Has a chip" is a live tag bound to the chassis, so no fleet column was added.
- **`create_chassis` is the one door.** The chip requirement, the tie to an installed chip and the reservation of a number DSCC gave to another maker are done in `fleet.chassis_services.create_chassis`, so the form, the manufacturer's file import and the DSCC entry are all covered (the in-session review found the import paths bypassed it). A chassis whose chip was installed but never tied still counts as chipped, so its check says `NOT_BOUND`, fails and freezes (fail closed).
- **A chip is required to enter a chassis** only when `CHASSIS_CHIP_REQUIRED` is on **and** `CHASSIS_CHIP_REQUIRED_FROM` holds a date on or before the model's approval date (an empty date means not yet; models approved earlier are unaffected). The default is date empty, so nothing changes until DSCC has chips in stock.
- **The inspection check is produced by the server and final.** At a fitness inspection of a chassis that has a chip, the inspector taps it (`POST /compliance/inspections/{id}/chip-check/`). The server verifies the tap with the chassis as the expected object and stores the outcome in `Inspection.verification["chassis_chip"]`; `record_verification` rejects that key, so a client cannot write a pass. A recorded **fail freezes the chassis** (`FreezeReason.CHIP_MISMATCH`, no second alert from the freeze) and raises `chassis.chip_mismatch` to the chassis officers and the Police; `complete_inspection` then fails the inspection. A pass needs a recorded PASS **and a closed tamper loop whatever `TAG_TAMPER_POLICY` says** (a chip that reports nothing or an open loop fails). A tap that proved nothing (unreadable address, a repeat of the same tap, keys not configured, a garbled block, an unknown key id, a plate's chip tapped by mistake) is only answered, so the inspector taps again; a slip must not freeze a chassis. **Deviation from the prompt's wording:** a replayed tap is a retry, not a failure. A recorded result is never overwritten in the same inspection; the next inspection checks again.
- **Neutral to the owner.** The defect notice and the citizen's inspection answer carry one line, "a problem was found at the inspection; contact the office", never the chip, the reason or the freeze. Only staff see the reason (`reason_text`), and the notification has no owner audience.
- **Roadside check.** Any officer with `tags.verify` may tap the chip from the vehicle profile; the vehicle must be in their scope (`scope_vehicles`). A real mismatch or clone alerts (the notice says the chassis was not frozen) but **freezes nothing** (the owner keeps working; DSCC decides).
- **Replacement.** The manufacturer asks (one open request per chip); DSCC decides with a reason. Approval blocks the old chip, takes a fresh one from stock for the same line and chassis number, and the manufacturer installs it again; a replaced chip on a chassis that exists is bound when installed.
- **Permissions:** `tags.allocate` (DSCC chassis officers: allocate, hand over, decide replacements; the CRO has it) and `tags.install` (the two manufacturer roles; receive, install, ask). `tags.verify` is granted to the police inspector and the CRO for the inspection and the roadside check. The portal answers only for the user's own manufacturer (`maker_of`; a super administrator acts as one).
- **Dev simulator endpoint** `POST /tags/simulator/` (`tags.manage_batches`) makes fake chips and taps and stands in for the install on an existing chassis, for the browser test and the demo. It is refused unless `TAG_SIMULATOR_ENABLED`, which the production settings refuse to start with (rule 18).

**Consequences.** DSCC must have chips in stock before it sets the cut-over date; an allocation larger than the stock is refused, not partly filled. A chip damaged in the field is replaced by a request, never by moving a chip. The chassis freeze from a chip failure needs an officer to lift it (existing unfreeze, with a reason). A chassis entered by a DSCC officer (not the manufacturer portal) is not checked for a chip at entry: the manufacturer's flow is where the chip is installed; the inspection check still needs the chip to be bound.

## ADR-X111 — Smart plates and chips: keys are diversified, the counter is the clone detector, nothing is trusted from the server alone (2026-12-13)

**Context.** X13 puts an NFC chip in the chassis and a chip in the number plate, so an inspector can tell a real plate from a copied one. The chips are NXP NTAG 424 DNA (NFC) and UHF chips with a challenge answer. The first sub-phase (X13.1) is the security core: keys, registry, verification, simulator. Binding to chassis and plates comes in X13.2 and X13.3.

**Decision.**
- **Only `cryptography` primitives, checked against published vectors.** AES-CMAC is RFC 4493 (4 vectors), key diversification is NXP AN10922, and the secure dynamic messaging (SDM) read-out is NXP AN12196 (the vector with all-zero keys: the encrypted block `EF963FF7…` decrypts to UID `04DE5F1EACC040`, counter 61; the session MAC key is `CMAC(file key, SV2)` and the MAC is the bytes at odd positions of the CMAC). The tests contain these vectors; there is no home-made AES. Test keys exist only while `TAG_SIMULATOR_ENABLED` is on, and a `TEST-…` key id is refused when it is off (rule 18).
- **Address on the chip:** `https://<host>/t/<chassis|plate>?k=<key id>&p=<encrypted UID+counter, 32 hex>&s=<tamper letters>&m=<MAC, 16 hex>`. The MAC covers the text from the tamper letters to the `m=` marker; with no tamper letters it covers nothing but the session key still binds UID and counter. `k` names a key set, so keys can be rotated: a new batch uses the new id, old chips keep working while their id stays in the file.
- **Per-chip keys by diversification.** The master key never reaches a chip. Each chip's file key is `CMAC(master, 0x01 ‖ UID ‖ "DSC" ‖ system id)`, with one system id per kind (`DSCC-CHASSIS`, `DSCC-PLATE-NFC`, `DSCC-PLATE-UHF`, `DSCC-BODY-UHF`), so reading one chip reveals nothing about another and a chassis key cannot verify a plate. The UID is unknown before the encrypted block is decrypted, so a shared `meta` key per key id decrypts it (this is the NXP design).
- **The counter is the clone detector.** The same counter again is a REPLAY (a reload or a pasted link: refused, never blocks). A counter lower than the last seen, a wrong MAC or a wrong UHF answer for a known chip is a clone alarm: the tag is blocked when `TAG_CLONE_ACTION` is `BLOCK` (default) or only flagged when `FLAG`. A jump beyond `TAG_COUNTER_MAX_JUMP` only flags. The first tap of a chip is never a jump. **Trade-off:** an insider with an old link can block a real tag (a denial of service); the alarm and the reason are in the history, unblocking needs `tags.block` and a reason, and `FLAG` switches the blocking off.
- **Tamper loop:** an open loop fails the check or only warns, by `TAG_TAMPER_POLICY` (FAIL by default).
- **UHF:** a read without the challenge answer is IDENTIFIED, never PASS. A **wrong** answer, or a known EPC read with another TID (a copied EPC), fails the read and raises the alarm but **never blocks**, whatever `TAG_CLONE_ACTION` says: a TID can be read over the air and an answer can be garbled by the radio, so blocking on it would let a stranger block a genuine plate (review of X13.1). A check that names only objects the chip is not bound to (a chassis context on a plate chip) fails with `CONTEXT_MISMATCH` instead of passing unchecked. The challenge answer in X13.1 uses a documented test-vector scheme (AES-128 of the challenge and the TID tail), not the ISO 29167-10 framing; the real framing is a recorded gap until the hardware acceptance test.
- **Supplier flow:** the encoding file is AES-256-GCM encrypted (key derived from a per-supplier secret by HKDF, the header is authenticated data, no key is inside the file) and the manifest the supplier returns is HMAC-signed and imported once (SHA-256 of the file, so a repeat changes nothing). The production settings refuse the simulator unless a demo install also sets `TAG_ALLOW_SIMULATOR=true` (the same two-switch pattern as `SMS_ALLOW_MOCK`). Keys come from a file named by `TAG_KEYS_FILE`, readable by the backend only, never from the database, a log, an audit row or an error.
- **History:** `TagEvent` rows are append-only (save and delete raise); every verification, good or bad, is one row, and every state change also writes the audit log. One live tag per kind per chassis or plate is a partial unique constraint.
- **Permissions:** `tags.view`, `tags.manage_batches`, `tags.block` and a fourth, `tags.verify` (the prompt named three), so an inspector's check and the administration of batches can be granted apart. Role grants for inspectors and police come in X13.2.

**Consequences.** A new kind of chip needs a system id, a template and a verifier branch. Rotating a key is a new key id and a new batch; retiring an id breaks every chip that uses it, so an id leaves the file only after its chips are retired. The check can only be as good as the chip: a chip that is not read through SDM (a plain UID) proves nothing and is shown as identification only.

## ADR-X110 — A full-style test run sets the default look; the first visit waits for the answer (2026-12-13)

**Context.** X12.7 requires the whole browser suite in each style. The specs are written by role and label, so the only thing they need is for every page to be drawn in the style. Setting `?ui=` in every `goto` would change every spec, and specs that open their own browser contexts would miss it. A first visit with no cached answer also drew classic and then swapped, which remounted the page (the sign-in callback, the sign-up form).

**Decision.** `make e2e-style … FULL=1` writes `UI_STYLE_DEFAULT=<style>` and `UI_STYLE_USER_SWITCH=false` through the settings store, runs the specs and restores both in an `EXIT` trap; it is a development tool (it needs the backend container and its shell) and never runs on a server. The specs that test the switching itself skip under a non-classic full run. `UiStyleProvider` renders nothing for at most 1.5 s on a first visit with no cache and no `?ui=`, so the first paint is already the right look.

**Consequences.** A new spec needs no style code unless a style changes what it looks at (then it uses a role or label that all styles share, or `FULL_STYLE`). A failure of the appearance API costs a first visitor 1.5 s of blank page, then the page draws in the fallback look.

## ADR-X109 — The homepage chooses its style in a first script, and the journey is the tracker drawn differently (2026-12-13)

**Context.** X12.6 gives the citizen portal and the static public homepage the two designed styles. The homepage has no build step, a strict CSP (same-origin scripts, styles and connections) and must not flash the wrong style.

**Decision.** `js/ui.js` runs first in every page (synchronously, no inline script) and sets `data-ui`, then adds `css/<style>.css` and the published `appearance.css`. The style is `?ui=` (sessionStorage for the tab), else the administrator's default from the appearance API (same origin; a failure leaves the configured one), else `HOME_UI`. The two stylesheets are written against the homepage's own tokens and map the shared ones (`--bg --surface --ink --line --radius --signal --top`), so a published look overrides them. In the portal the home branches on `useUiStyle()` (allowed by the prompt §0.5), and the journey is `Journey` over the same `TrackerStep`s the classic list shows; no new request and no new rule.

**Consequences.** A new homepage style is a stylesheet and a name in `ui.js`. The page shows `HOME_UI` for a moment when the administrator's default differs.

## ADR-X108 — The Path inbox is a split view over the same panels; the numbers behind it are the existing queries (2026-12-12)

**Context.** X12.5 needs a list-and-detail inbox, a transit line of the pipeline and registers with facets, without a new action, permission or data rule.

**Decision.** `InboxPage` is a wrapper (classic list or `PothInbox`). The detail (`TaskPane`) reuses the review page's panels and wraps the existing `DecisionPanel` / `HandoverPanel`; the keys press that panel's own buttons (`data-action`), so a move the API refuses is refused the same way. The state is in the URL. The transit line comes from `GET /reports/pipeline/?service=`, which adds per-step counts to the pipeline (scoped through `selectors.application_qs`, cached per service) and the inbox gained a read-only `step` filter; no write path changed. A facet writes the page's own filter state and its counts are `page_size=1` requests of the same list with the other filters kept, so a count is always the list's own number.

**Consequences.** No new permission. One request per facet choice: acceptable for zones, wards, statuses; a counting endpoint is the follow-up if a facet grows long.

## ADR-X107 — Nothi screens are branches on the style, with shared data and unchanged actions (2026-12-12)

**Context.** X12.4 sets the officer dashboard, the review and application files and the register filters in the nothi look. The prompt allows per-style JSX only for named pages, and forbids new actions or changed business logic.

**Decision.** A page that is allowed to differ reads `useUiStyle()` and renders a nothi branch beside its classic one; the data comes from the same hooks and, where two views list the same numbers (`KpiRow`, `Ledger`), from one function (`kpiItems`), tested equal. A nothi component never owns an action: the decision box wraps `DecisionPanel`, the filter sentence drives the page's own `draft`/`apply` state, the folder tabs wrap the sections the page already had (an empty one is not shown). The only text that differs is the approving button ("স্বাক্ষর করে পাঠান"). The file view opens on the tab that holds the step's work (inspection) so the officer does not hunt for it. Charts get their colour from `--chart-main` (ink in nothi), not from `--brand`, so the style's brand red stays for what needs a look.

**Consequences.** A new page in the file view is a list of tabs and a side. A check that "classic is unchanged" is the existing classic test suite, which passes without edits.

## ADR-X106 — Nothi and poth have their own frames, one menu, chosen by a wrapper (2026-12-12)

**Context.** X12.3 gives nothi and poth their own officer and citizen frames. Classic must not change, and a role must see the same menu in every style.

**Decision.** `OfficerLayout` and `CitizenLayout` are wrappers that read `useUiStyle()` and render `ClassicOfficerLayout` (the old code, moved), `NothiOfficerLayout` or `PothOfficerLayout`. All three read the menu through `useOfficerGroups()` (`visibleGroups(OFFICER_MENU, …)`), so permissions, organisation kind and hidden items are decided once; a test renders each style for two roles and compares the linked pages. Poth's module tabs and sub-header tabs are the menu's groups and the active group's items, and the whole list is in its drawer. The palette finds pages through an optional `pages` prop, so classic's search is untouched. The citizen's links (`citizenNav.ts`) exist only in the new frames (classic has none) and show for a signed-in citizen. The drawer is the sheet component (a dialog: focus trap, Escape, focus return). Widths: poth 820 px, nothi 900 px (as the prompt says).

**Consequences.** A new menu item appears in all three frames with no further work; a new frame is one more wrapper branch. Moving the classic code did not change it: its tests pass unchanged.

## ADR-X105 — The look is data an administrator edits, but only validated values reach CSS (2026-12-12)

**Context.** X12.2 lets DSCC recolour each style. Free CSS would be an injection route and a way to ship unreadable pages, so the editor must offer values, not text.

**Decision.**
- A published look stores only what differs from the built-in values (`compact`), so a later change to a built-in colour reaches every style nobody overrode it in. Saving a draft and publishing take a per-style advisory lock.
- A look is a fixed list of tokens, each with a type (`theme_tokens.TOKENS`): a `#RRGGBB` colour (stored upper case), a whole radius 0–18, a font id from the bundled list (the font stacks live on the server; the browser never sends a family name), text size `normal|large`. Unknown tokens are refused. The same check runs on save, on publish and again when the CSS is written.
- Publishing is gated by WCAG contrast (`PAIRS`). A pair whose two colours both equal the style's built-in values is exempt, so the gate never blocks a look the system already ships (classic's amber), but every edit of either colour is held to the minimum. A draft may be anything valid; only publish checks.
- Storage: `core_appearance_theme` rows (draft, published, archived). One published row per style and one draft per author and style are database constraints; versions are numbered at publish. Publish locks the draft and the current row, archives the old, and clears the CSS cache after commit. Restore only creates a draft.
- Delivery: `GET /public/appearance.css`, anonymous (colours and fonts only), `Cache-Control: public, no-cache` with an ETag, so a browser asks every time and gets a 304; a publish is therefore visible immediately. Selectors raise specificity (`html:root[data-ui='poth']`) so they win over `tokens.css` whatever the load order; classic edits the `dscc` skin only. No nginx proxy cache is added (deviation from the first idea; one more moving part for a 304 that is already cheap).
- The defaults live in two places (server `DEFAULTS`, `tokens.css`); `make check-theme` keeps them equal.

**Consequences.** A new token means: a `TokenDef`, a default per style, a CSS variable the components use, and the preview. A new font means: bundled package, loader, entry in `FONTS`.

## ADR-X100b — Partial collection, clock restart, CSP and Bangla SMS (2026-12-22, X18-T7)

The human decided, during X18: (1) a registration may be collected with only the Blue Book and is then partly collected; the plate and card follow in a later handover (`handover.collection()`; one delivered handover per registration is no longer unique). (2) The 30-working-day decision clock stops when a registration-fee payment is reversed and starts again with the next payment, and restarts from the decision day when an appeal is overturned. (3) The Content-Security-Policy of the React apps is written but not enforced by default: the System setting `SECURITY_CSP_MODE` (OFF, REPORT_ONLY, ENFORCE) is read by nginx through `auth_request`; a down backend means no policy. (4) Text messages stay English unless an administrator turns on `SMS_SEND_BANGLA`; the Bangla words are the SMS channel's `body_bn` in Settings → Notifications. (5) No second approver for fee changes. Consequences: `test_w72.py` moved to the new rule on this decision (hard rule 14 is kept: the old test encoded the rule that changed).

## ADR-X107b — The first manufacturer administrator, hidden statuses, files of a failed transaction, a production check (2026-12-22, X18-T8)

The human decided: (1) **the company's first administrator** is made together with the manufacturer, with a set-password link sent to the company e-mail (`create_manufacturer(create_admin=True)`; the Keycloak account has no password; nothing is made if the e-mail is missing or taken). (2) **A filter for the statuses a citizen sees**: the DSCC master setting `CITIZEN_HIDDEN_STATES` (a list of status codes; empty by default). A citizen sees the last visible status in its place, in the tracker and its history. A status where the citizen must act (a draft, a fee due, a return, a rejection, the collection, the issue, an appeal) cannot be hidden (`transitions.NEVER_HIDDEN`). The officer sees the real status. (3) **An object stored in a transaction that rolls back is deleted** at once (`core/files.discard_objects`), not by a nightly sweep. Consequences: B-015 shows the six "orphans" that prompted this were a wrong integrity rule; the hardening stays. T8 also adds a production settings check to `check --deploy` (`dscc.P001` to `P007`) and three list indexes.

## ADR-X120 — Six decisions of the backlog pass (2026-12-24)

The human decided each, one at a time:
1. **Company e-mail (M1 of X5.2).** The manufacturer form accepts any contact address; the issue checks it, and the issuer gives another login there. A refusal on the form told a paying applicant which addresses have an account (hard rule 19). `MFR_COMPANY_EMAIL_UNUSABLE` is removed; this replaces the form check of ADR-X42.
2. **Speedometer tolerance** stays in the Licensing settings tab: moving it would change who may edit it.
3. **ADR-X44 point 9** stands: a chassis DSCC staff create or import takes no quota and needs no part numbers or photo.
4. **Counter cash** stays the exact balance; no part payment.
5. **A vehicle made for a typed chassis** is voided when its application is withdrawn or cancelled, and after a rejection once no appeal can bring it back (window closed, or the appeal upheld; `workflow/typed_vehicles.py`, run with `workflow.expire_forms`). Nothing is deleted: the vehicle becomes `CANCELLED`, its numbers get a `~` suffix, `*_no_raw` and the audit row keep them.
6. **Status words.** No new states. A driving application holding only the learner permit reads "Learner permit issued, exam to come"; a garage application waiting for its visit reads "Waiting for the site visit" (`citizen/next_actions.state_label`).

**Consequences.** Tests that encoded the form refusal moved to the new rule (hard rule 14 kept). A lapsed rejection from before this change is voided by the next daily run.

## ADR-X121 — CloudXino is the SMS provider (2026-12-25)

**Decision (the human):** text messages go through CloudXino (`sms.cloudxino.com`); sendmysms.net is not used any more. The API key and the API secret come from `.env`.

- `CloudXinoSender` replaces `SendMySmsSender`, which is **removed**, with its settings `SMS_API_USER` and `SMS_HTTP_METHOD`. New: `SMS_API_SECRET`, and `SMS_SENDER_ID` (optional, an approved sender id). An old `SMS_PROVIDER=sendmysms` stops a production start with a message instead of sending nothing in silence.
- The outcomes of ADR-X64 stay, but they now follow the vendor's **error codes**, not its words. A used-up daily limit counts as the provider's fault (the administrator is told); a rate limit is tried again. An unknown code follows the HTTP status.
- `202` means queued, not delivered. "Sent" in the SMS log keeps its meaning: the gateway accepted the message. The vendor's delivery reports (callbacks) are not used: no one asked for them and they need a public address.
- The key goes only to an `https://` address of `cloudxino.com`, so a URL left over from the former provider is refused instead of receiving the new key.
- The name shown on the phone is the sender id of the CloudXino account. The setting `SMS_SENDER_NAME` is only what the SMS log shows.

## ADR-X122 — What the review of X16 and X17 settled (2026-12-25)

- A card belongs to the person it was printed for. A transfer keeps the registration, so only a print made after the present ownership began is given to the owner. (ADR-X117, X17 §3.8)
- The card prefers a **verified photo of the person given after the registration**, then the application's photo as before. Without this a wrong picture could never be corrected.
- A licence or driver card is not made when a photo exists but cannot be fetched. The brief of X17 (3.6 and 5) names the licence; the code had kept a placeholder box.
- The newest photo counts on a licence: the photo sent with an application replaces an older one of the person, and one given after the application is kept. The card and the licence now choose alike (X17 brief, 3.6).
- A chassis check says how it was passed. One that needed only the number is worth nothing once the sale code is required again: the switch is also DSCC's answer to abuse. Drafts already submitted are not touched.
- The question "does the stamped number match" for a typed chassis is not one of the switches: nothing else checks that number.
- A chip that is tapped counts, also with the chip switch off. The switch removes the duty to tap, not the meaning of a bad result (as at the inspection, ADR-X118).

## ADR-X123 — What the walk of the workflows and the open items settled (2026-12-26)

Decided by the agent on the human's instruction "use your best judgement"; each can be reversed.

- **The quota of a chassis is counted when it is entered**, not again when a draft is submitted: a chassis entered while the quota was off can still be submitted.
- **A match on the motor number alone** is reported as `MOTOR_EXISTS_IN_MASTER`, without naming the chassis.
- **A duplicate plate or Blue Book is handed over like the first one**: at the desk, with the owner's code, to the present owner (B-073). If the first plate was never handed over, both handovers are needed (G-019).
- **A licence renewal is offered from the first reminder day** (B-074), and the citizen's home names a fitness or a licence that is about to end.
- **No question can be put to a licence applicant**: such an application has no page to answer on, so the officer returns it for correction instead.
- **The fitness fee of a repeat inspection stays as raised** when the re-inspection starts.
- **The seller sees only the number and the date of a transfer**, not the buyer.
- **The SHA-256 of an upload is not shown** to people; it stays in the audit log.
- **A renewed fitness certificate runs from the day of the countersignature.** Renewing early costs the days left on the old one (G-020: DSCC may want it to run from the old end date).
- **The public pages say "mobile banking"**, not the names of payment companies: which ones are on is a setting.
- **The driving licence issuing officer reads the signed score sheet** (`page.checklists`, read only; B-096): the officer decided without seeing the marks. An existing server gets it with `seed_roles --add-missing`.
- **A statement row of another payee** (for example the treasury's fitness fee in a bKash statement a DSCC officer imports) is `OTHER_PAYEE`: named, nothing to resolve, and nothing of that payment is shown (B-094).

## ADR-RD-01 — DSCC Ride: sign-in, riders and drivers (2026-12-26, RD1.2)

- **The app has its own accounts and its own tokens; it never opens a portal.** A person signs in with a code sent to the mobile. The access token is a JWT of 15 minutes, signed with a key of its own (`RIDE_JWT_SIGNING_KEY`, required in production) for the audience `ride`. The refresh token is random, stored only as a hash, bound to the phone and new at every use; an old one used again ends the whole session. Each request also needs an open session, so a block counts at once. Rejected: Keycloak accounts for riders (a password and a portal account for every passenger).
- **The account row is locked first** by a refresh, a sign-out, a block and a deletion, so none of them misses a token another one is just making.
- **An account is linked to a Person only by the code of the driving licence.** The register needs a birth date and a gender, and a mobile number alone proves neither, so none is found or created by mobile.
- **The owner's consent** is a link between a driver and a vehicle, given with a code to the owner's mobile. It names the owner: after a sale it is worth nothing. It ends by its days, by the owner (portal or counter) or by an officer. It is closed, never deleted.
- **Leaving does not undo a decision.** When an account is deleted its driver row is closed with the state it had; the same person comes back suspended or refused, also under another mobile or a renewed licence. One person drives under one account.
- **A refusal about an e-rickshaw gives its plain reason** (not registered, held, not fit, unpaid fines, area), as the specification asks. This is an exception to hard rule 19: only somebody who proved a driving licence sees it, five tries an hour, each kept as a count. An unknown licence and a wrong birth date get one neutral answer.
- **Five wrong tries lock a step for an hour**, per account and per licence or vehicle. The lock on a licence can be caused by somebody else; that is accepted, because the birth date must not be guessed from many accounts.
- **Codes per address:** the app counts apart from the portals (100 an hour in code, against 5), because mobile operators put many phones behind one address. The limits per telephone are the same.
- **Zones:** an officer limited to some zones sees and decides on a driver who has an open consent for an e-rickshaw there (any such zone may suspend), and sees and ends only the consents of these zones. Riders belong to no zone, so only a permission for the whole city shows them.
- **Kept after a deletion:** the licence of a former driver, the consents and the audit log (hard rule 6). Mobile, name, e-mail, contacts, phones and sessions go.

## ADR-RD-02 — DSCC Ride: trips, the search for a driver, and the realtime service (2026-12-26, RD1.3)

- **The search runs in Celery tasks, not in a loop inside the socket service.** A round locks the trip, offers it, and orders the next round; a decline by the last one asked orders it at once. A sweep every 30 seconds picks up a search whose task was lost. So a restart of any service loses nothing, and a round that runs twice does no harm.
- **The database decides who gets a trip:** the row lock of the trip, and unique constraints (one trip under way per rider, driver and e-rickshaw; one open offer per driver; nobody asked twice for a trip). The extra Redis lock of the specification is left out: it would add a second truth without closing a gap.
- **An accepted trip goes to ARRIVING by itself.** For a booking the driver taps "on my way".
- **`ride-rt` is the same code served by uvicorn** (Channels, Redis between processes): one group per account, which hears about its trips as a rider and as a driver.
- **The token comes in the `Authorization` header or the first message, never in the address** (the specification had `?token=`): addresses are written into the logs of every server on the way.
- **Positions touch Redis only;** the database gets one point in ten seconds during the ride. The number of the other side is shown from acceptance to the end of the ride, the PIN only to the rider.
- **The fare of a quote is always fixed;** `RIDE_FARE_FIXED_AT_REQUEST` = off has no effect yet (`rideapp/TODO.md`).
- New dependencies: `channels`, `channels-redis`, `uvicorn`, `websockets` (no web socket server was in the stack).

## ADR-RD-03 — DSCC Ride: push (2026-12-26, RD1.3)

- Firebase, off by default (`FCM_ENABLED`), only while the account has no open socket. The message names what to fetch (kind, ids, state): never a person, a place or a number. A token Firebase no longer knows is removed. With push off, the reminder of a booking is a text message.

## ADR-RD-04 — DSCC Ride: maps and distance (2026-12-26, RD1.1)

- **Road distance comes from our own OSRM server** (Compose profile `ride`, road data built once by `make osrm-prepare` from the public OpenStreetMap extract of Bangladesh). No start or destination of a person goes to an outside company. The bicycle profile is used: the nearest to the roads and the speed of an e-rickshaw.
- **It is optional.** Without `OSRM_URL`, or when the server does not answer in 2 seconds, the distance is the straight line × `RIDE_ROAD_FACTOR` and is marked approximate. A fare is never refused because a server is down.
- A distance is kept for 10 minutes by coordinates of five decimals (about a metre), an estimate for 30 seconds.
- **The homepage offers a list of landmarks, not a map:** quicker on a cheap phone, and the page keeps its strict content policy with no outside host.
- Rejected: a paid map service (cost, and people's trips leave the country), a routing table in PostGIS (more to keep up than OSRM).

## ADR-RD-05 — DSCC Ride: tariff, settings and permissions (2026-12-26, RD1.1)

- **The tariff is a table of versions, not settings:** it needs a draft, a second person and a start date, and a quote points at its version. It is the same for the whole city; a zone differs only by its multiplier, so a person limited to some zones does not see the tariff pages.
- **`ride.settings.edit` of the specification is `settings.dscc.ride`**, the permission every settings group has. It also covers landmarks and service areas.
- **Money is `NUMERIC(12,2)`** (hard rule 7), not the `(10,2)` of the prompt.
- **An approval names the draft it read** (`seen` = its `updated_at`); a draft changed since answers 409.
- **Limits that catch a slip of the keyboard stay in code** (multipliers 0.5 to 5, 250 m for "near a landmark"); they set no fare.
- **An approval of a start in the past takes effect at the approval.**
- **`RIDE_SERVICE_AREAS` empty means every active area.** Three limits the specification leaves open became settings: `RIDE_MIN_M`, `RIDE_MAX_PARTY`, `RIDE_AVERAGE_SPEED_KMH`.
- **The public fare stores nothing** and has its own throttle per address (`API_RATE_RIDE_FARE`, 20/min).
