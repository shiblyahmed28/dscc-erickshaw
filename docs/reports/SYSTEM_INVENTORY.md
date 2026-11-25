# SYSTEM_INVENTORY — DSCC E-Rickshaw system as built

> Read-only inventory taken on **2026-11-25** on `master` (HEAD `7f22a99`, tags `phase-0…3`, `phase-R2…R5`, `snapshot-2026-11-24-pre-R07`), working tree clean.
> No code, data, migration or config was changed. Sources: the .md files, git history, the running dev stack (introspection through `manage.py shell`, `showmigrations`, OpenAPI export), and the code. Where docs and code disagree, the code is trusted and the difference is marked **⚠ docs≠code**.
> Secrets and personal data are not shown. `admin_credentials.md` exists in the repo folder (git-ignored); it was **not** opened.

---

## 1. Summary

1. **State:** 28 of 41 original sub-phases and 14 of 16 Revision-R sub-phases are built and committed on `master` (single branch). Phases 0–3 and R2–R5 are tagged. Not built: P4.3, P5.4, P5.5, all of Phase 6–10, R6.1, R7.1 (R7 exists only as a prompt pack).
2. **Works end to end (dev stack, mock payments):** counter and citizen application → 4-step approval chain (reviewer → inspector → traffic countersign → approver) with SLA, fitness inspection and countersign, atomic issuance (number `ঢাকা দক্ষিণ-ক-০৭-০০০০১`, opaque login-only QR, Blue Book, annual cycle 1), invoices with VAT and Mushak-6.3, mock/counter/bank-slip payments with receipts, plate and card PDFs (print gated by payment), notifications (email + in-app), dashboards, map, bilingual UI, RBAC with zone scope, audit log.
3. **Architecture:** modular Django monolith (12 apps, 96 tables, 99 permissions, 13 roles, ~325 API paths / 414 operations), React multi-entry frontend behind one Nginx on port 8080, Keycloak 26 (staff password + TOTP; citizen email one-time code), Celery/Redis, MinIO, PostGIS, a separate mock NID service.
4. **Organisation model:** none. There is one tenant (DSCC). "Offices" exist only as a posting/scope master. Police is a *role*, not an organisation; there is no manufacturer or citizen organisation and no per-organisation settings or permissions.
5. **Payments are mock only.** Real bKash/Nagad/Rocket/SSLCommerz adapters are structure-only and raise `PaymentDocsRequired` (`TODO(PAYMENT-DOCS)`). No bank channels, no EkPay/DBBL Nexus, no payee split.
6. **Not present at all** (against the new requirements): Buy-Form step, mobile-OTP signup/password login, Form-1/Form-4 PDFs, Bangla-only input setting, police fitness divisions/slots/booking, manufacturer portal and batch upload, notification matrix with push, enforcement cases/violations/accidents, report builder, police dashboard/branding, two-port deployment.
7. **Quality (run today):** backend 1430 passed / 4 skipped, coverage 94.92 %; frontend 525 passed (lines 71 %); `make lint` clean; `make check-migrations` clean; build OK; **`make ci` exits 2 at `pre-commit: command not found`** (not installed on this host); **`make e2e`: 23 passed, 14 failed** — 7 of them because counter submit returns HTTP 500 (duplicate `garage_no` `GAR-000001`: the `GAR` number sequence was wiped by `purge_demo_data` but sample garages remain), others from stale specs for the retired verify page and from `geo_area` being empty.
8. **Docs≠code found:** number format is stored in `core_setting`, not a versioned `fleet_number_format` table (TODO.md R5.1); vehicle capacity accepts any value ≥ 1 (commit `8559541`) while R-D25c/R7.1 require exactly 2 or 4; role `senior_approver` exists but is undocumented; `make seed-demo` points to a `seed_demo` command that does not exist.
9. **Biggest risks for a redesign:** (a) the approval engine, notification rules and RBAC are single-tenant (role + zone scope) — organisation is a new axis; (b) the application, fee and payment flow assumes *one payer* (DSCC) and *form + registration fee paid together at submission*; (c) the P4.2 payment model has no payee/split; (d) the citizen identity model is Keycloak-email-OTP with no passwords or mobile; (e) 28 sub-phases of docs/ADRs encode the old flow and must be re-baselined.
10. **Reusable as is:** core framework (rules, calendar, numbering, files, audit, PII), person/NID, geo + areas + wards + map, chassis master + import, VAT/Tax + Mushak, invoices/cycles, PDF engine (Bangla fonts), approval engine concepts, notifications engine, profiles, dashboards.

---

## 2. Build status per prompt

Legend: **DONE** = built, committed, tests exist · **PARTIAL** = built but pieces missing · **NOT STARTED** · **DONE DIFFERENTLY** = built but deviates from the prompt text. Evidence = commit hashes (`git log`) and paths.

| ID | Title | Status | Evidence | Missing / different |
| --- | --- | --- | --- | --- |
| P0.1 | Repository & Docker stack | DONE | `dbcfc52`, `bd9b81e`, `e1c00e8`, `6b133e1`; `docker-compose.yml`, `Makefile`, `infra/` | MinIO built from source (ADR-001 exception, ~17 min cold build) |
| P0.2 | Backend skeleton | DONE | `4c54fc5`, `5679afc`; `backend/config/` | `gis.W001` silenced |
| P0.3 | Frontend shell | DONE | `48d9712`, `7cb444f`; `frontend/src/apps/{officer,citizen,field}` | `verify` entry replaced by login-only QR (R2.2); TS 5.9 / ESLint 9 pinned |
| P0.4 | Keycloak & auth | DONE | `c23c997`, `1b30598`, `bf9dd75`; `infra/keycloak/realm/realm-dscc.json` | Gmail leg for Keycloak codes never verified by the human |
| P0.5 | Quality gates (local CI) | DONE | `9fd1cb0`, `32c026f`; `make ci` | GitHub Actions moved to P10.1; `make ci` needs `pre-commit` (missing on host) |
| P1.1 | Core framework | DONE | `6d79c81`, `23f3bb6`; `apps/core/` | audit DB grants wait for P7.1 |
| P1.2 | Identity & access | DONE | `0197f73`, `5a6e0b8`, `7d17161`; `apps/iam/` | Bangla permission names need native review |
| P1.3 | Geo masters | DONE | `75f0a63`, `5de5174`, `ae9db32`; `apps/geo/` | data was SAMPLE; replaced by R1.1 |
| P1.4 | Rules, fees & calendar admin | DONE | `0bb969d`, `ec23960`; `core/versioning.py`, `finance/fees.py` | 4 fees inactive at 0 (DSCC decision); moveable holidays missing |
| P2.1 | Person registry | DONE | `94ddf81`, `57ce36c`, `3b47f65` (NID optional) | reviewer session pending; key rotation command absent (P7.1) |
| P2.2 | Vehicles & garages | DONE | `4e5c769`, `5fad7cc`; `apps/fleet`, `apps/geo` | masters were SAMPLE |
| P2.3 | Assisted entry wizard | DONE | `f3196a4`, `77507c8`, `d8d05cf` | acknowledgement is a browser print view, not a PDF |
| P2.4 | Profiles 360° | DONE | `067bedb`, `8bfb543`, `e0b8fb6` | — |
| P3.1 | Citizen apply & track | DONE | `639ad3b`, `c33aaf8`, `e2c4766`; `apps/citizen` | mock pay replaced by P4.2 mock gateway |
| P3.2 | Approval engine | DONE | `4f86177`, `e2341a0`, `dbca1e0`, `5dd125b`; `apps/workflow/engine.py` | reviewer session pending; `approval.reassign` only super_admin |
| P3.3 | Fitness & inspection | DONE | `1cf4835`, `fc447ce`; `apps/compliance` | no divisions/slots (not in prompt) |
| P3.4 | Registration issuance | DONE DIFFERENTLY | `ab942fd`, `d028689`; `fleet/registration_services.py` | Ed25519 signed QR replaced by opaque token (R2.2); number format replaced by R5.1; driver-card QR open |
| P3.5 | Limits, rejection & appeals | DONE | `b0b894d`, `16ee698`; `workflow/limits.py` | `declared_regs_other_cc` has no UI/API; NID WARN/BLOCK e2e missing |
| P3.6 | Notifications | DONE | `dd32013`, `9134253`; `apps/notify` | Gmail untested; SMS = mock (emails to Mailpit); no push |
| P4.1 | Invoices & annual cycles | DONE | `ee628ac`, `69e2bae`, `880dc9c`, `429e12f`, `86da928` | superseded in part by R4.1 (VAT) and pending R7.1 (fee timing) |
| P4.2 | Payment channels | PARTIAL | `a4919ea`; `apps/finance/payments.py`, `backend/integrations/payments/` | only mock + counter + bank-slip work; bKash/Nagad/Rocket/SSLCommerz are structure only (`TODO(PAYMENT-DOCS)`); reversal does not call provider; receipt email has link, not PDF |
| P4.3 | Finance operations | NOT STARTED | no reconciliation/refund/day-closing models | `finance/mushak.py:409` `refund_vat` stub |
| P5.1 | Status view & KPI layer | DONE | `657acba`, `2335d34`; `apps/reports` | full-size benchmark never completed |
| P5.2 | Admin dashboard | DONE | `3024689`, `42c6de3`, `2bae039` | revenue labelled "interim" until payments |
| P5.3 | Map view | DONE | `275fc77`, `3d1636f`, `92b9a5c` | benchmark skipped |
| P5.4 | Reports | NOT STARTED | officer `/reports` route is a placeholder | no report registry/exports |
| P5.5 | Demo data | NOT STARTED | `make seed-demo` calls a **missing** `seed_demo` command ⚠ | — |
| P6.1 | Scan & verify | NOT STARTED | `ops_field_scan` + `record_scan()` exist (from P5.1); field app is a placeholder screen | no scan UI, no offline queue |
| P6.2 | Enforcement | NOT STARTED | `/enforcement` route is a placeholder; no violation/case models | — |
| P6.3 | Complaints & accidents | NOT STARTED | — | `accident.record` permission exists, no model |
| P7.1 | Security hardening | NOT STARTED | — | — |
| P7.2 | Performance | NOT STARTED | — | — |
| P7.3 | Deployment & operations | PARTIAL | `e8b90c1`, `7fee957`; `docker-compose.prod.yml`, `DEPLOY.md`, `MANUALS.md`, `make package`, `infra/scripts/smoke-prod.sh` | pulled forward (ADR-032); no backups/monitoring/restore drill; prod stack not exercised on the target server |
| P7.4 | UAT & migration | NOT STARTED | — | — |
| P8.1–P8.3 | AI assistant | NOT STARTED | `assistant.use` permission only | — |
| P9.1–P9.3 | GPS / NID ownership / DNCC | NOT STARTED | `intercc` mock adapter only | — |
| P10.1 | GitHub Actions | NOT STARTED | no `.github/` | — |
| R0.1 | Adopt revision, purge demo data | DONE | `11a62a3`, `3255eaa`; `core/management/commands/purge_demo_data.py` | totals x/41 exclude R sub-phases |
| R1.1 | Colour zones, admin zones, 75 wards | DONE | `e7d8e54`; `geo/management/commands/*` | boundaries traced from PDF (≈10–25 m); wards 7, 63, 73 by judgement |
| R1.2 | Areas master | DONE | `b849725`; `geo/models.py` `Area` | draft Excel needs human correction; Bangla names missing |
| R1.3 | Addresses and map | DONE | `985cceb`; `geo/address.py`, `AddressFields` | e2e written, not run; wizard zone step still shows a zone choice; backend does not force an area |
| R2.1 | Staff profile & signatory | DONE | `125e6a1`; `iam/models.py` StaffProfile/Posting | e2e not run |
| R2.2 | Police role & login-only QR | DONE | `1759808`; `fleet/qr_*`, `ops_qr_resolution`, Keycloak `officer-long` | 30-day session unproven on a real server; not restricted to police |
| R2.3 | Document/photo viewer | DONE | `043b76b`; `DocumentViewer` | no viewer in citizen portal |
| R3.1 | Manufacturer & chassis master | DONE | `4e9a76e`; `fleet/chassis_*` | e2e not run |
| R3.2 | Chassis selection in applications | DONE | `172695b`; `workflow` reserve/release | seats include driver (ADR-R-016), later changed (see §3) |
| R3.3 | Mock NID portal | DONE | `2ff8bcf`, `5619e9e`; `nidmock/` | owner-change button waits for R6.1 |
| R4.1 | VAT & Tax engine | DONE | `0336568`; `finance/tax.py` | Tax 0 pending DSCC finance |
| R4.2 | Mushak-6.3 & VAT reports | DONE | `7c2b490`; `finance/mushak.py` | BIN in DB is a placeholder value; `refund_vat` 0 |
| R5.1 | Number format & Bangla calendar | DONE DIFFERENTLY | `8776e17`; `fleet/numbering_format.py` | **⚠ docs≠code:** stored in `core_setting`, not a versioned `fleet_number_format` table |
| R5.2 | Licence plate PDF | DONE | `7936c0c`; `fleet/documents.py`, `templates/pdf/plate.html` | size/artwork unconfirmed |
| R5.3 | Registration card PDF | DONE | `cb751c6`; `templates/pdf/card.html` | rules text is a DRAFT; CR80 fit estimated |
| R6.1 | Owner information change | NOT STARTED | `OWNER_INFO_CHANGE` fee exists; no application type | — |
| R7.1 | Seat capacity 2/4 + registration-fee stage | NOT STARTED | only the prompt (`7f22a99`) | needs engine "payment stage" (see §6, §11) |

**Docs claim done but code disagrees:** only the items marked ⚠ (number-format table, `seed_demo`). No sub-phase ticked `[x]` was found missing its main code.

---

## 3. Work done outside the prompts

### 3.1 Commits without a prompt reference / not belonging to one prompt

| Commit | What | Where | Finished? |
| --- | --- | --- | --- |
| `3b47f65` | NID optional for officers (person, counter wizard) | `person/`, `workflow/` wizard | yes (BUSINESS_RULES §6a) |
| `10b0de6` | DSCC emblem image in sidebar/header/favicon | `frontend/` | yes |
| `89105ae` | Fix: approvals "all" tab empty for ALL-scope users | `workflow/approval_selectors.py` | yes |
| `d8d05cf` | Fix: counter submit with a scanned receipt and no receipt number | `workflow/` | yes |
| `e8b90c1` | Compose-only **production stack**, self-signed HTTPS, `DEPLOY.md`, `MANUALS.md`, `make package`, `smoke-prod.sh`, one-shot `bootstrap_admin` (ADR-032) | `docker-compose.prod.yml`, `infra/`, `DEPLOY.md` | built; not run on target server |
| `7fee957` | Second deployment on shifted ports (DEPLOY.md §11) | docs | yes |
| `5619e9e` | Fix: serve mock NID portal under `/nidmock/` | `nidmock/`, `infra/nginx/nginx.conf` | yes |
| `5e4572c` | `seed_roles --add-missing` | `iam/management/commands/seed_roles.py` | yes |
| `53b5676` | **Admin and super_admin hold every permission**; `seed_admins` from `SEED_ADMIN_EMAILS` (ADR-R-020) | `iam/` | yes; dev default = two named emails |
| `1e56df3`, `155296c` | UI fixes: chassis form hints, link to chassis page | `frontend/` | yes |
| `8559541` | **Vehicle capacity comes from chassis seats; any value ≥ 1 allowed** (DB check `fleet_vehicle_capacity_positive`, migration `fleet/0009`) | `fleet/`, `finance/invoices.py` | yes — **contradicts R-D25c / R7.1 (2 or 4 only)** |
| `2d4eedf` | type fix in tests | tests | yes |
| `920275d` | "start changing from kilocode" — edits STATUS/TODO (a second AI tool, kilocode, was used; its clone had its own R4.2, ignored) | tracking files | n/a |
| `267a59a`, `833e72b` | phase closing chores/tags | tracking | yes |
| `fc390f5` | snapshot before R07 | tracking + `ABOUT.md` "Payments as they work today" | yes |
| `7f22a99` | R7 prompt pack + amendments | `docs/prompts/R7.1…`, `README_R7.md`, `REVISION_PACK_README.md` | docs only |
| many `docs:` / `docs: P<n> plan approved` | plans, trackers | `docs/`, `STATUS.md`, `TODO.md` | yes |

### 3.2 Features / behaviour no prompt describes

| Item | What it does | Where | Status |
| --- | --- | --- | --- |
| Role `senior_approver` (rank 60) | same grants as `approver` (26 permissions), higher rank for appeal/escalation | created by `seed_dev_users` (`approver.senior@dscc.local`) and used in `workflow/tests/test_engine.py`; **not in RBAC.md or `DEFAULT_ROLES`** ⚠ | present in the dev DB only; a dev/test seed, not a product role |
| Administrators act on every approval task (ADR-R-022) | `engine.can_act`, `approval_selectors._role_q` | `workflow/` | yes |
| Seeded administrators also hold the chain roles | needed by the engine | `iam/management/commands/seed_admins.py` | yes |
| `seed_sample_signatures` | dev sample signatures for seeded admins | `iam/management/commands/` | dev only |
| `make_chassis_sample` | generates a sample chassis Excel | `fleet/management/commands/` | dev tool |
| `test_pay_invoice` | pays an invoice from the shell (testing aid) | `finance/management/commands/` | dev tool |
| `simulate-days` | time travel for jobs | `compliance/management/commands/simulate_days.py` | in P4.1 prompt, extended |
| Tooling in repo | `.claude/` (agents `phase-reviewer`, `subphase-auditor`; commands `audit-phase`, `phase-done`, `subphase`, `where`), `claude-code-autopilot/`, `backups/`, `dist-release/` (ignored), `admin_credentials.md` (ignored) | repo root | working files, not product |

### 3.3 Deviations inside prompts (differs from prompt text)

- **R3.2** seats include the driver (3 seats = 2 passengers) → then **8559541** removed the 2-or-4 restriction entirely. R7.1 asks for the opposite (strict 2/4, remove `SEAT_CAPACITY_DEFAULT`; the rule still exists with value 3).
- **P3.4** Ed25519 QR → **R2.2** opaque token + login; `QR_SIGNING_PRIVATE_KEY` unused.
- **P4.1/R4.1** application-stage invoice = FORM + REG_(2P/4P) (+ print-fee lines when `FIRST_ISSUE_PRINT_FEES`) paid together; **R7.1** wants FORM only at submission and REG after Traffic countersign.
- **R4.1** `FORM` has VAT applicable = true in the DB; **R7.1** wants false.
- **R5.1** "versioned format" → implemented as an unversioned JSON setting (`core_setting`, group `number_format`).
- **P0.3** the `verify` Vite entry no longer exists (public verify retired, answers 410).
- **P5.1** revenue is read from paid invoices ("interim", `reports/revenue.py`, `reports/definitions.py`). P4.2 payments now exist, but the reports were **not switched** to `finance_payment`: revenue still reads invoices and is still labelled interim ⚠.

---

## 4. Architecture as built

### 4.1 Docker Compose services (dev, `docker-compose.yml`)

| Service | Image | Host port | Profile | Purpose |
| --- | --- | --- | --- | --- |
| `db` | `postgis/postgis:16-3.4` | 127.0.0.1:5433 | always | main DB (PostGIS, btree_gist, pg_trgm, unaccent) |
| `keycloak-db` | `postgres:16-alpine` | — | always | Keycloak's own DB |
| `redis` | `redis:7-alpine` | — | always | cache, Celery broker, throttles, counters |
| `minio` | `dscc/minio:RELEASE.2025-10-15…` (built from source) | 9002 (S3 API), 9001 (console) | always | private bucket `dscc-er` |
| `minio-init` | same | — | always | creates buckets |
| `mailpit` | `axllent/mailpit:v1.34.0` | 8025 | always | dev mail catcher (UI) |
| `keycloak` | `dscc/keycloak:26.8.2` (custom: email-OTP provider JAR + DSCC theme) | **8081** | always | identity provider, realm `dscc` |
| `keycloak-config` | same | — | always (one-shot) | SMTP/secrets/URLs via kcadm (`infra/keycloak/configure.sh`) |
| `nginx` | `nginx:1.27-alpine` | **8080** | always | single entry point |
| `nidmock` | built from `nidmock/` | via nginx `/nidmock/` | `nidmock`, `app`, `backend` | mock NID portal (own DB + admin) |
| `backend` | `dscc/backend:dev` | via nginx `/api` | `app`, `backend` | Django/DRF/GeoDjango (port 8000 internal) |
| `seed-admins` | `dscc/backend:dev` | — | `app`, `backend` (one-shot) | seeds administrators |
| `worker`, `beat` | `dscc/backend:dev` | — | `app`, `backend` | Celery |
| `frontend` | `dscc/frontend:dev` | via nginx | `app`, `frontend` | Vite dev server (5173 internal) |
| `e2e` | `mcr.microsoft.com/playwright:v1.65.1-noble` | — | `e2e` | Playwright runner |

Volumes: `pgdata`, `kcdata`, `redisdata`, `miniodata`. Production: `docker-compose.prod.yml` (single origin, built apps, one-shot migrate/seed/keycloak-config/bootstrap-admin; `infra/nginx/nginx.prod.conf.template`). Live check this session: 12 containers healthy (`make up`).

### 4.2 URLs and routing (dev)

| URL | Served by | Notes |
| --- | --- | --- |
| `http://localhost:8080/` | Nginx → 302 `/officer/` | |
| `…:8080/officer/` | Vite → officer SPA | staff + police portal |
| `…:8080/citizen/` | Vite → citizen SPA | **same port as the officer portal** |
| `…:8080/field/` | Vite → field SPA | placeholder scan screen (P6.1) |
| `…:8080/q/<token>` | Nginx 302 → `/officer/q/<token>` | QR landing, login required |
| `…:8080/api/…` | Django | `/api/v1/…`, docs at `/api/docs/` |
| `…:8080/admin/`, `/static/` | Django | Django admin |
| `…:8080/nidmock/` | nidmock | own admin login |
| `http://localhost:8081/` | Keycloak (direct port, **not** proxied by Nginx; docs mention `/auth` ⚠ for dev) | realm `dscc` |
| `http://localhost:8025/` | Mailpit UI | |
| `http://localhost:9001/` | MinIO console (S3 on 9002) | |
| `127.0.0.1:5433` | PostgreSQL | |

There is **one** HTTP origin for citizen and officer portals; they differ by path, not by port (gap n).

### 4.3 Keycloak (`infra/keycloak/realm/realm-dscc.json`, applied by `keycloak-config`)

- Realm `dscc`; SSO idle 30 min, max 10 h; Remember Me on; password policy length 12, upper, lower, digit, not username, history 5, expiry 180 d; lockout after 5 failures for 15 min.
- Clients (all public, Standard Flow + PKCE S256, direct grants off): `officer-portal`, `field-app`, `officer-long` (30-day sessions), `officer-mobile` (prepared for Flutter, F1) — all bound to staff flow; `citizen-portal` bound to the citizen flow; `backend-admin` (confidential service account, scope `kc-admin-api`).
- Flows: `dscc-staff-browser` (email + password, then mandatory TOTP; realm role `mfa-exempt-e2e` skips TOTP, dev/test only); `dscc-citizen-email-otp` (username form + emailed one-time code; **no password, no mobile**).
- Citizen sign-up: `POST /api/v1/public/citizen-signup/` creates the Keycloak user + `iam_user`; first login auto-provisions a citizen `iam_user`.
- Sync with Django: `KeycloakJWTAuthentication` (JWKS cache, `iss`, `aud ∋ dscc-api`, `azp`), user linked by `sub`, then email; staff auto-provision only if `KEYCLOAK_AUTOPROVISION_STAFF` (dev). Staff are created from the Officer Portal through the Keycloak Admin API (temp password, `UPDATE_PASSWORD`, `CONFIGURE_TOTP`). Login events flow Keycloak → `iam_loginevent` (Celery `iam.sync_login_events`, 60 s). Authorisation lives only in Django (`iam_role`, `iam_permission`, `iam_userrole`).
- Email: `EMAIL_MODE=mailpit|gmail` (Gmail SMTP with app password; the dev `.env` was found set to gmail by an earlier session → real mail).

### 4.4 Backend apps (`backend/apps/`)

| App | One line |
| --- | --- |
| `core` | base models, rules (`core_regulatory_rule`) with versioning, working calendar, number sequences, files/MinIO, audit, events, PII crypto, PDF engine (WeasyPrint, Noto Sans Bengali), Bangla calendar, `core_setting` |
| `iam` | users (Keycloak-linked), roles/permissions/scopes, offices, staff profile + postings, signatory, login events |
| `geo` | colour (operating) zones, administrative zones, 75 wards, areas, unlisted-area queue, routes, restricted roads, slow areas, garages, charging points, parking areas, GeoJSON |
| `person` | person registry (NID encrypted), owner/driver profiles, driver cards, documents, training, NID checks (mock portal) |
| `fleet` | manufacturers, approved models, chassis master + batteries + photos + import, vehicles, ownership/garage/driver periods, registration + QR tokens, Blue Book, plate/card print, number format |
| `compliance` | checklists, inspections, fitness certificates, annual cycles, eligibility, jobs |
| `workflow` | applications, approval policies/steps/tasks, SLA, gates, clarification, escalation, limits/quota, rejection/appeal, request types |
| `finance` | fee types, tax settings, invoices/lines, payments, receipts, Mushak-6.3, payment gateways wiring |
| `ops` | field scans, QR resolution log, last-seen (no violations/cases yet) |
| `notify` | templates, event rules, messages, bell |
| `reports` | `rpt_vehicle_status` view, `rpt_kpi_daily` matview, selectors for Q1–Q13, dashboard/map endpoints |
| `citizen` | thin citizen-facing API views (no models) |
| `nidmock/` (separate Django project) | mock NID service (`nidmock` DB, 200 synthetic records, API key) |

Not present although planned in PROJECT_STRUCTURE.md: `assistant`, `telematics`.

### 4.5 Celery beat schedule (`CELERY_BEAT_SCHEDULE`)

| Entry | Task | Schedule |
| --- | --- | --- |
| iam-sync-login-events | `iam.sync_login_events` | 60 s |
| workflow-refresh-sla | `workflow.refresh_sla` | 3600 s |
| notify-dispatch-due | `notify.dispatch_due` | 60 s |
| finance-poll-payments | `finance.poll_payments` | 300 s |
| reports-refresh-kpi-daily | `reports.refresh_kpi_daily` | 900 s |
| compliance-generate-cycles | `compliance.generate_cycles` | 01:00 daily |
| compliance-update-cycle-status | `compliance.update_cycle_status` | 01:30 daily |
| workflow-nid-limit-scan | `workflow.nid_limit_scan` | 02:00 daily |
| compliance-expire-certificates | `compliance.expire_certificates` | 02:30 daily |
| compliance-end-of-life | `compliance.end_of_life` | 02:45 daily |

Also async event subscribers (`core.run_event_subscriber`), `notify.send_message` (backoff 1/5/15/60/240 min), issuance/PDF tasks after commit. Planned but absent: scheduled report exports (P5.4), REG-fee reminder jobs (R7.1).

### 4.6 Management commands

`core`: `seed_all`, `seed_rules`, `seed_calendar`, `purge_demo_data` (dev only: needs `DEBUG` + `ALLOW_PURGE`) · `iam`: `seed_permissions`, `seed_roles` (`--reset-defaults`, `--add-missing`), `seed_offices`, `seed_admins`, `seed_dev_users`, `seed_sample_signatures`, `bootstrap_admin` · `geo`: `seed_geo`, `import_admin_zones`, `import_ward_boundaries`, `rebuild_zone_geometry`, `export_geo_preview`, `extract_areas_from_map`, `trace_wards_from_pdf` · `fleet`: `seed_fleet_masters`, `make_chassis_sample` · `compliance`: `seed_checklist`, `seed_inspection_centres`, `simulate_days` · `finance`: `seed_fees`, `test_pay_invoice` · `notify`: `seed_templates` · `workflow`: `seed_policies` · `reports`: `kpi_benchmark`, `map_benchmark`.

### 4.7 Make targets

`up down restart ps logs config psql kc-psql redis-cli mail-test smoke backup restore nuke migrate makemigrations shell createsuperuser kc-config kc-export seed-admins seed-dev-users celery-ping test test-be test-fe e2e lint fmt wait-healthy lint-be lint-fe check-migrations test-be-ci test-fe-ci build-fe compose-check hygiene package prod-config build-images audit ci nidmock-up nidmock-seed nidmock-test nidmock-admin seed simulate-days refresh-kpis purge-demo seed-demo(⚠ broken) api-types`.

### 4.8 Frontend portals and pages

**Officer portal** (`/officer/…`, `frontend/src/apps/officer/routes.tsx`; menu in `menu.ts`):

| Portal | Route | Page | Status |
| --- | --- | --- | --- |
| officer | `/` | Dashboard | built |
| officer | `/zone-dashboard`, `/zones/:code`, `/dashboard/list/:kpi` | Zone dashboard, drill-down | built |
| officer | `/map` | Map (8+ layers, admin-zone tick, area search) | built |
| officer | `/applications`, `/applications/:id`, `/applications/drafts/:id/:step`, `/applications/:id/submitted`, `/applications/:id/acknowledgement` | Application list/detail, 6-step counter wizard, print acknowledgement | built |
| officer | `/approvals`, `/approvals/:id` | Inbox, task review (documents inline, fitness panel, NID check) | built |
| officer | `/appeals`, `/appeals/:id` | Appeals | built |
| officer | `/vehicles`, `/vehicles/new`, `/vehicles/:id`, `/vehicles/:id/edit` | Vehicle list/form/360° profile | built |
| officer | `/registrations` | Registrations list (print plate/card) | built |
| officer | `/owners`, `/owners/:id`, `/drivers`, `/drivers/:id`, `/persons/new`, `/persons/:id`, `/persons/:id/edit` | Persons and profiles | built |
| officer | `/garages`, `/charging-points`, `/parking-areas` (+ `/new`, `/:id/edit`) | Garages & charging & parking | built |
| officer | `/fitness`, `/fitness/inspections/:id` | Fitness | built |
| officer | `/revenue`, `/payments`, `/payments/counter`, `/mushak` | Dues & invoices, payments, counter payment, Mushak-6.3 | built |
| officer | `/users`, `/users/new`, `/users/:id`, `/roles`, `/roles/new`, `/roles/:id`, `/login-events`, `/admin/audit` | Administration | built |
| officer | `/profile`, `/settings/signatory` | My profile, signatory | built |
| officer | `/settings` hub: `rules`, `fees`, `tax`, `number-format`, `plate`, `card`, `calendar`, `geography`, `offices`, `fleet`, `chassis`, `chassis/:id`, `policies`, `notifications` | Master settings | built |
| officer | `/notifications`, `/q/:token` | Notifications list, QR landing | built |
| officer | `/enforcement`, `/reports` | placeholders ("arrives in P6.2 / P5.4") | **not built** |
| officer | `/dev/upload` | dev-only upload demo | dev only |

**Citizen portal** (`/citizen/…`): `/` landing, `/register`, `/auth/callback`, `/signed-out`, `/home`, `/profile`, `/apply`, `/apply/:id/:step` (mobile wizard), `/applications`, `/applications/:id`, `/vehicles`, `/dues`, `/dues/:invoiceId/pay`, `/payments`, `/payments/return`, `/notifications` — all built. Not present: complaints (P6.3), receipts as a separate page (inside payments).

**Field app** (`/field/`): a single placeholder screen "scan" ("arrives in P6.1"). No camera, no offline queue.

### 4.9 Integrations / adapters (`backend/integrations/`)

| Adapter | Implementations | Real or mock |
| --- | --- | --- |
| Payments (`PaymentGateway`) | `mock` (default, hosted checkout Success/Fail/Cancel/Delay), `manual` (counter cash, bank slip with maker-checker), `bkash`, `nagad`, `rocket`, `sslcommerz` | mock/manual work; the four real ones are **structure only**, raise `PaymentDocsRequired`; production refuses the mock unless `PAYMENT_ALLOW_MOCK=true` |
| NID (`NidVerifier`) | `mock` + `MockNidPortalChecker` calling the `nidmock` service | mock only; no real EC adapter |
| SMS (`SmsSender`) | `mock` (sends an email "SMS to +880…" to Mailpit) | mock only; EMAIL/SMS/IN_APP are the only notification channels (SMS not built for real, F2) |
| Email | Django SMTP: Mailpit or Gmail (`EMAIL_MODE`) | real when gmail |
| Inter-CC registry (`InterCcRegistry`) | `mock` returns 0 | mock |
| Maps | Leaflet + OSM tiles (`VITE_MAP_TILE_URL`); no geocoder/routing | public OSM in dev |
| PDFs | WeasyPrint with embedded Noto Sans Bengali / Hind Siliguri | real |

Env variable names that matter (values not shown): `EMAIL_MODE`, `EMAIL_MAX_PER_MINUTE`, `EMAIL_MAX_PER_DAY`, `PAYMENT_MODE`, `PAYMENT_ALLOW_MOCK`, `PII_ENCRYPTION_KEY`, `PII_HASH_PEPPER`, `QR_SIGNING_PRIVATE_KEY` (unused since R2.2), `PUBLIC_BASE_URL`, `KEYCLOAK_*`, `KEYCLOAK_AUTOPROVISION_STAFF`, `DEV_SEED_PASSWORD`, `SEED_ADMIN_EMAILS`, `ALLOW_PURGE`, `NIDMOCK_ALLOW_ANY`, `BIND_HOST`, `COMPOSE_PROFILES`, `VITE_MAP_TILE_URL`, `AUDIT_RAISE_ON_FAILURE`.

---

## 5. Database as built

96 tables in the main DB (12 apps, plus PostGIS system tables) + the separate `nidmock` DB. All migrations are applied: `showmigrations` → admin 3, auth 12, compliance 4, contenttypes 2, core 9, finance 9, fleet 11, geo 5, iam 7, notify 1, ops 3, person 5, reports 2, sessions 1, workflow 7; **0 unapplied**; `makemigrations --check` → "No changes detected".

Conventions seen in every table: UUID `id`, `created_at/by`, `updated_at/by` (BaseModel; `iam_user` is the exception); masters carry `is_active`; paired `*_bn/*_en` columns; money `NUMERIC(12,2)`; ranges as `DateRangeField` with exclusion constraints (raw SQL); PII only as `nid_encrypted` (AES-256-GCM) + `nid_hash` (HMAC-SHA256) + `nid_last4`.

### 5.1 Tables, fields, foreign keys, constraints, indexes

Generated from the live Django model registry (`apps.get_models()`); `→table` = foreign key, `(U)` = unique, `[a|b]` = choices. Audit columns (`created_*`, `updated_*`) and the `id` primary key are omitted. Constraint names beginning `Unique:` / `Check:` are Django constraints (exclusion constraints on date ranges are created by `RunSQL` and appear here as `Unique:` entries only where Django knows them — e.g. `fleet_vehicleownership`, `fleet_vehiclegarage`, `fleet_driverassignment` have raw-SQL exclusion constraints not listed by the ORM).

### App `core`

- **core_audit_log** (AuditLog): at:DateTimeField; actor_user→iam_user; actor_type:CharField[USER|CITIZEN|SYSTEM]; action:CharField[CREATE|UPDATE|DELETE|APPROVE|REJECT|RETURN|ESCALATE|SUBMIT|ISSUE|CANCEL|SUSPEND|REINSTATE|PAYMENT|REFUND|VIEW_SENSITIVE|EXPORT|LOGIN|LOGOUT|CONFIG_CHANGE|IMPORT]; entity:CharField; entity_id:CharField; before:JSONField; after:JSONField; ip:GenericIPAddressField; user_agent:TextField; request_id:CharField
  - indexes: core_audit_entity_idx, core_audit_actor_at_idx, core_audit_at_idx
- **core_eventlog** (EventLog): code:CharField; payload:JSONField; actor→iam_user; at:DateTimeField
- **core_file** (File): bucket:CharField; object_key:CharField(U); original_name:CharField; mime_type:CharField; size_bytes:BigIntegerField; sha256:CharField; purpose:CharField[PERSON_DOC|APPLICATION_DOC|VEHICLE_PHOTO|EVIDENCE|STAFF_PHOTO|STAFF_SIGNATURE|GENERATED_PDF|IMPORT|REPORT_EXPORT|OTHER]; uploaded_by→iam_user
- **core_number_sequence** (NumberSequence): next_value:BigIntegerField
- **core_regulatory_rule** (RegulatoryRule): code:CharField; value:JSONField; description_bn:TextField; description_en:TextField; gazette_ref:CharField; effective_from:DateField; effective_to:DateField
  - constraints: Check:core_rule_period_valid
  - indexes: core_rule_code_from_idx
- **core_setting** (Setting): group:CharField; code:CharField(U); value:JSONField
- **core_working_day** (WorkingDay): is_working_day:BooleanField; note_bn:CharField; note_en:CharField

### App `iam`

- **iam_loginevent** (LoginEvent): user→iam_user; at:DateTimeField; ip:GenericIPAddressField; user_agent:TextField; result:CharField[SUCCESS|FAILURE|LOCKED|MFA_FAILED]; source:CharField[KEYCLOAK_EVENT|API]; kc_event_id:CharField(U)
  - indexes: iam_loginev_user_id_000cc1_idx, iam_loginev_at_b9100e_idx
- **iam_office** (Office): is_active:BooleanField; code:CharField(U); name_bn:CharField; name_en:CharField; office_type:CharField[HQ|ZONAL|WARD|COUNTER|INSPECTION]; address_bn:TextField; address_en:TextField; phone:CharField; op_zone→geo_opzone; admin_zone→geo_adminzone; is_sample:BooleanField
- **iam_permission** (Permission): code:CharField(U); module:CharField; kind:CharField[PAGE|ACTION|FIELD|REPORT]; name_bn:CharField; name_en:CharField; description_bn:TextField; description_en:TextField; is_active:BooleanField
- **iam_posting** (Posting): user→iam_user; office→iam_office; designation_bn:CharField; designation_en:CharField; from_date:DateField; to_date:DateField; order_no:CharField
  - constraints: Check:iam_posting_period_valid
- **iam_role** (Role): is_active:BooleanField; code:CharField(U); name_bn:CharField; name_en:CharField; description_bn:TextField; description_en:TextField; rank:SmallIntegerField; is_system:BooleanField
- **iam_rolepermission** (RolePermission): role→iam_role; permission→iam_permission
  - constraints: Unique:iam_role_permission_uniq
- **iam_staffprofile** (StaffProfile): user→iam_user(U); employee_id:CharField; joining_date:DateField; blood_group:CharField; emergency_contact_name:CharField; emergency_contact_phone:CharField; photo_file→core_file; signature_file→core_file; nid_encrypted:BinaryField; nid_hash:CharField; nid_last4:CharField; present_area→geo_area; present_area_other_text:CharField; present_ward→geo_ward; present_ward_overridden:BooleanField; present_op_zone→geo_opzone; present_address_line:CharField; present_address:TextField
  - constraints: Unique:iam_staffprofile_employee_id_unique, Unique:iam_staffprofile_nid_hash_unique
- **iam_user** (User): password:CharField; last_login:DateTimeField; is_superuser:BooleanField; keycloak_sub:CharField(U); user_type:CharField[STAFF|CITIZEN]; email:CharField(U); phone:CharField; full_name_bn:CharField; full_name_en:CharField; job_role:CharField; designation_bn:CharField; designation_en:CharField; preferred_language:CharField[BN|EN]; preferred_theme:CharField[DSCC|LIGHT|DARK]; posting_office→iam_office; person→person_person(U); person_link_verified:BooleanField; is_active:BooleanField; is_staff:BooleanField
- **iam_userrole** (UserRole): user→iam_user; role→iam_role; scope_type:CharField[ALL|OP_ZONE|WARD|OFFICE]; scope_ids:ArrayField; valid_from:DateField; valid_to:DateField; granted_by→iam_user
  - constraints: Check:iam_user_role_scope_consistent, Check:iam_user_role_valid_period
  - indexes: iam_userrol_user_id_15625d_idx, iam_userrol_role_id_43db3c_idx

### App `geo`

- **geo_adminzone** (AdminZone): is_active:BooleanField; number:PositiveIntegerField(U); name_bn:CharField; name_en:CharField; boundary:MultiPolygonField; boundary_source:CharField[OFFICIAL|OSM|DSCC_MAP_TRACED|SAMPLE]
- **geo_area** (Area): is_active:BooleanField; ward→geo_ward; name_en:CharField; name_bn:CharField; aliases:ArrayField; op_zone_override→geo_opzone; location:PointField; source:CharField[MAP_EXTRACT|MANUAL|IMPORT|OFFICER_ADDED]; import_batch→geo_areaimportbatch; search_text:TextField
  - constraints: Unique:geo_area_ward_name_en_uniq, Unique:geo_area_ward_name_bn_only_uniq, Check:geo_area_has_a_name
  - indexes: geo_area_ward_active
- **geo_areaimportbatch** (AreaImportBatch): file_name:CharField; rows:PositiveIntegerField; created_count:PositiveIntegerField; updated_count:PositiveIntegerField; status:CharField[APPLIED|ROLLED_BACK]; rolled_back_at:DateTimeField; changes:JSONField
- **geo_chargingpoint** (ChargingPoint): is_active:BooleanField; name_bn:CharField; name_en:CharField; ward→geo_ward; location:PointField; capacity:PositiveIntegerField; licence_no:CharField; licence_valid_to:DateField; operator_name:CharField; status:CharField[PENDING|APPROVED|SUSPENDED|CLOSED]; is_sample:BooleanField
- **geo_garage** (Garage): is_active:BooleanField; garage_no:CharField(U); name_bn:CharField; name_en:CharField; owner_person→person_person; address_bn:TextField; address_en:TextField; area→geo_area; area_other_text:CharField; address_line:CharField; ward→geo_ward; location:PointField; capacity:PositiveIntegerField; has_charging:BooleanField; uses_solar:BooleanField; charging_licence_no:CharField; charging_licence_valid_to:DateField; status:CharField[PENDING|APPROVED|SUSPENDED|CLOSED]; is_sample:BooleanField
- **geo_opzone** (OpZone): is_active:BooleanField; code:CharField(U); zone_number:PositiveSmallIntegerField(U); area_code_bn:CharField(U); area_code_en:CharField(U); name_bn:CharField; name_en:CharField; colour_name_bn:CharField; colour_name_en:CharField; colour_hex:CharField; colour_print_code:CharField; boundary:MultiPolygonField; quota:PositiveIntegerField; quota_approval_ref:CharField; effective_from:DateField; effective_to:DateField; is_sample:BooleanField
- **geo_parkingarea** (ParkingArea): is_active:BooleanField; name_bn:CharField; name_en:CharField; ward→geo_ward; location:PointField; capacity:PositiveIntegerField; licence_no:CharField; licence_valid_to:DateField; operator_name:CharField; status:CharField[PENDING|APPROVED|SUSPENDED|CLOSED]; is_sample:BooleanField
- **geo_restrictedroad** (RestrictedRoad): is_active:BooleanField; name_bn:CharField; name_en:CharField; reason:CharField[NATIONAL_HIGHWAY|EXPRESSWAY|ELEVATED_EXPRESSWAY|BRT_CORRIDOR|MAIN_BUS_ROUTE|DECLARED]; geom:MultiLineStringField; authority_ref:CharField; valid_from:DateField; valid_to:DateField; boundary_source:CharField[OFFICIAL|OSM|DSCC_MAP_TRACED|SAMPLE]
- **geo_route** (Route): is_active:BooleanField; op_zone→geo_opzone; code:CharField(U); name_bn:CharField; name_en:CharField; geom:MultiLineStringField; status:CharField[DRAFT|APPROVED|SUSPENDED]; approval_ref:CharField; valid_from:DateField; valid_to:DateField; boundary_source:CharField[OFFICIAL|OSM|DSCC_MAP_TRACED|SAMPLE]
- **geo_slowarea** (SlowArea): is_active:BooleanField; name_bn:CharField; name_en:CharField; kind:CharField[SCHOOL|HOSPITAL|WORSHIP|CROWDED]; geom:MultiPolygonField; speed_limit_kmh:PositiveSmallIntegerField; boundary_source:CharField[OFFICIAL|OSM|DSCC_MAP_TRACED|SAMPLE]
- **geo_unlistedarea** (UnlistedArea): ward→geo_ward; text:CharField; source_ref:CharField; status:CharField[PENDING|ADDED|DISMISSED]; area→geo_area; resolved_at:DateTimeField
- **geo_ward** (Ward): is_active:BooleanField; number:PositiveSmallIntegerField(U); name_bn:CharField; name_en:CharField; admin_zone→geo_adminzone; op_zone→geo_opzone; assignment_source:CharField[MAP_JUDGEMENT|CONFIRMED|MANUAL]; boundary:MultiPolygonField; boundary_source:CharField[OFFICIAL|OSM|DSCC_MAP_TRACED|SAMPLE]
  - constraints: Check:geo_ward_number_range

### App `person`

- **person_drivercard** (DriverCard): driver_profile→person_driverprofile; card_no:CharField; version:PositiveSmallIntegerField; issued_on:DateField; status:CharField[NOT_ISSUED|ACTIVE|LOST|REVOKED]; status_reason:CharField; file→core_file
  - constraints: Unique:person_one_active_card_per_driver, Unique:person_card_version_unique
- **person_driverprofile** (DriverProfile): person→person_person(U); driver_no:CharField(U); blood_group:CharField[A+|A-|B+|B-|AB+|AB-|O+|O-]; brta_licence_no:CharField; brta_licence_expiry:DateField; training_status:CharField[NONE|ENROLLED|COMPLETED]; card_no:CharField(U); card_issued_on:DateField; card_status:CharField[NOT_ISSUED|ACTIVE|LOST|REVOKED]
- **person_nid_check** (NidCheck): person→person_person; application_id:UUIDField; result:CharField[VERIFIED|PARTIAL|NOT_FOUND|BLOCKED]; matched:JSONField; mismatched:JSONField; provider:CharField; checked_by→iam_user; checked_at:DateTimeField
- **person_ownerprofile** (OwnerProfile): person→person_person(U); owner_no:CharField(U); declared_regs_other_cc:PositiveSmallIntegerField; over_limit_flag:BooleanField; over_limit_flagged_at:DateTimeField
- **person_person** (Person): nid_hash:CharField(U); nid_encrypted:BinaryField; nid_last4:CharField; name_bn:CharField; name_en:CharField; father_name:CharField; mother_name:CharField; spouse_name:CharField; date_of_birth:DateField; gender:CharField[MALE|FEMALE|THIRD_GENDER]; mobile:CharField; email:CharField; occupation:CharField; education:CharField[NONE|PRIMARY|JSC|SSC|HSC|DIPLOMA|BACHELOR|MASTERS|OTHER]; marital_status:CharField[SINGLE|MARRIED|WIDOWED|DIVORCED|SEPARATED]; dependants_count:PositiveSmallIntegerField; present_address:TextField; permanent_address:TextField; present_ward→geo_ward; present_area→geo_area; present_area_other_text:CharField; present_ward_overridden:BooleanField; present_op_zone→geo_opzone; present_address_line:CharField; permanent_area→geo_area; permanent_area_other_text:CharField; permanent_ward→geo_ward; permanent_ward_overridden:BooleanField; permanent_op_zone→geo_opzone; permanent_address_line:CharField; permanent_is_outside_dscc:BooleanField; permanent_outside_text:CharField; photo_file→core_file; nid_verify_status:CharField[UNVERIFIED|MANUAL_VERIFIED|API_VERIFIED|FAILED]; nid_verified_by→iam_user; nid_verified_at:DateTimeField
  - indexes: person_name_bn_trgm, person_name_en_trgm
- **person_persondocument** (PersonDocument): person→person_person; doc_type:CharField[NID_COPY|PHOTO|TRAINING_CERT|MEDICAL|OTHER]; file→core_file; status:CharField[PENDING|VERIFIED|REJECTED]; verified_by→iam_user; verified_at:DateTimeField; remarks:TextField
- **person_trainingrecord** (TrainingRecord): person→person_person; provider:CharField; course:CharField; completed_on:DateField; certificate_no:CharField; file→core_file

### App `fleet`

- **fleet_approvedmodel** (ApprovedModel): manufacturer→fleet_manufacturer; model_name:CharField; passenger_capacity:PositiveSmallIntegerField; buet_ref:CharField; approved_on:DateField; status:CharField[APPROVED|WITHDRAWN]; is_sample:BooleanField
  - constraints: Check:fleet_model_capacity_2_or_4, Unique:fleet_model_unique_per_maker
- **fleet_battery** (Battery): chassis→fleet_chassismaster(U); type:CharField[LEAD_ACID|LITHIUM_ION|LIFEPO4|OTHER]; capacity_ah:DecimalField; voltage_v:DecimalField; brand:CharField; serial_no:CharField; purchase_date:DateField; weight_kg:DecimalField; count:PositiveSmallIntegerField; remarks:TextField
- **fleet_bluebook** (BlueBook): registration→fleet_registration; blue_book_no:CharField(U); garage→geo_garage; snapshot:JSONField; issued_on:DateField; file→core_file; plate_file→core_file; plate_sheet_file→core_file; superseded_by→fleet_bluebook
- **fleet_chassisimportbatch** (ChassisImportBatch): file_name:CharField; rows:PositiveIntegerField; created_count:PositiveIntegerField; status:CharField[APPLIED|ROLLED_BACK]; rolled_back_at:DateTimeField; created_makers:JSONField
- **fleet_chassismaster** (ChassisMaster): manufacturer→fleet_manufacturer; chassis_no:CharField(U); motor_no:CharField(U); chassis_no_raw:CharField; motor_no_raw:CharField; model:CharField; manufacture_year:PositiveSmallIntegerField; colour:CharField; seat_capacity:PositiveSmallIntegerField; body_type:CharField; length_mm:PositiveIntegerField; width_mm:PositiveIntegerField; height_mm:PositiveIntegerField; status:CharField[AVAILABLE|RESERVED|USED|BLOCKED]; blocked_reason:TextField; reserved_by_application_id:UUIDField; used_by_vehicle→fleet_vehicle; import_batch→fleet_chassisimportbatch; remarks:TextField
  - constraints: Check:fleet_chassis_seats_1_to_12, Check:fleet_chassis_blocked_has_reason, Check:fleet_chassis_used_has_vehicle, Check:fleet_chassis_reserved_has_application
  - indexes: fleet_chassis_maker_status
- **fleet_chassisphoto** (ChassisPhoto): chassis→fleet_chassismaster; view:CharField[FRONT|BACK|LEFT|RIGHT|CHASSIS_PLATE|OTHER]; file→core_file; is_current:BooleanField
- **fleet_document_print** (DocumentPrint): registration→fleet_registration; doc_type:CharField[PLATE|CARD]; cycle_no:PositiveSmallIntegerField; invoice→finance_invoice; file→core_file; settings_snapshot:JSONField; printed_at:DateTimeField
  - constraints: Unique:fleet_document_print_invoice_once
- **fleet_driverassignment** (DriverAssignment): vehicle→fleet_vehicle; driver_person→person_person; shift:CharField[DAY|NIGHT|FULL]; period:DateRangeField; assigned_by→iam_user; ended_reason:CharField
- **fleet_manufacturer** (Manufacturer): is_active:BooleanField; code:CharField; name_bn:CharField; name_en:CharField; phone:CharField; email:CharField; contact_person:CharField; licence_no:CharField; licence_valid_to:DateField; address:TextField; status:CharField[ACTIVE|SUSPENDED]; is_sample:BooleanField
  - constraints: Unique:fleet_manufacturer_code_uniq
- **fleet_qrtoken** (QrToken): registration→fleet_registration; target_type:CharField[VEHICLE|OWNER]; target_id:UUIDField; token:CharField(U); signature:TextField; issued_at:DateTimeField; revoked_at:DateTimeField; revoke_reason:CharField
  - constraints: Unique:fleet_qr_one_live_per_registration, Unique:fleet_qr_one_live_per_target
- **fleet_registration** (Registration): registration_no:CharField(U); vehicle→fleet_vehicle; owner_person→person_person; op_zone→geo_opzone; application_id:UUIDField; area_code_bn:CharField; area_code_en:CharField; plate_serial:PositiveIntegerField; plate_no_bn:CharField(U); plate_no_en:CharField(U); first_registered_on:DateField; valid_from:DateField; valid_until:DateField; economic_life_end:DateField; status:CharField[ACTIVE|SUSPENDED|CANCELLED|EXPIRED]; status_reason:TextField
  - constraints: Unique:fleet_registration_plate_unique, Unique:fleet_registration_one_live_per_vehicle, Check:fleet_registration_valid_range
- **fleet_registrationstatushistory** (RegistrationStatusHistory): registration→fleet_registration; from_status:CharField; to_status:CharField[ACTIVE|SUSPENDED|CANCELLED|EXPIRED]; reason:TextField; case_id:UUIDField; actor→iam_user; at:DateTimeField
- **fleet_vehicle** (Vehicle): chassis_no:CharField(U); motor_no:CharField(U); controller_no:CharField; chassis_no_raw:CharField; motor_no_raw:CharField; op_zone→geo_opzone; model→fleet_approvedmodel; manufacturer_name_text:CharField; passenger_capacity:PositiveSmallIntegerField; body_colour:CharField; manufacture_year:PositiveSmallIntegerField; insurance_policy_no:CharField; battery_type:CharField; battery_count:PositiveSmallIntegerField; status:CharField[DRAFT|REGISTERED|SUSPENDED|CANCELLED|END_OF_LIFE]; chassis_master→fleet_chassismaster; chassis_source:CharField[MASTER|MANUAL]; fields_edited_from_master:JSONField
  - constraints: Check:fleet_vehicle_capacity_positive
- **fleet_vehiclebattery** (VehicleBattery): vehicle→fleet_vehicle; battery→fleet_battery; installed_on:DateField; removed_on:DateField; reason:CharField
  - constraints: Unique:fleet_vehicle_one_current_battery, Check:fleet_vehicle_battery_period_ok
- **fleet_vehiclegarage** (VehicleGarage): vehicle→fleet_vehicle; garage→geo_garage; period:DateRangeField; is_primary:BooleanField
- **fleet_vehicleownership** (VehicleOwnership): vehicle→fleet_vehicle; person→person_person; period:DateRangeField; acquired_by:CharField[NEW|TRANSFER|INHERITANCE|MIGRATION]; application_id:UUIDField
- **fleet_vehiclephoto** (VehiclePhoto): vehicle→fleet_vehicle; view:CharField[FRONT|BACK|LEFT|RIGHT|CHASSIS_NO|MOTOR_NO]; file→core_file; taken_at:DateTimeField; is_current:BooleanField
  - constraints: Unique:fleet_photo_one_current_per_view

### App `compliance`

- **compliance_annualcycle** (AnnualCycle): registration→fleet_registration; cycle_no:PositiveSmallIntegerField; period_start:DateField; period_end:DateField; renewal_due_on:DateField; fitness_certificate→compliance_fitnesscertificate; invoice→finance_invoice; reminders_sent:JSONField; overdue_notified:BooleanField; waive_reason:TextField; status:CharField[UPCOMING|OPEN|COMPLIANT|OVERDUE|WAIVED]
  - constraints: Unique:compliance_cycle_unique, Check:compliance_cycle_range
- **compliance_checklist** (Checklist): version:CharField(U); effective_from:DateField; effective_to:DateField; approved_ref:CharField
- **compliance_checklistitem** (ChecklistItem): checklist→compliance_checklist; code:CharField; name_bn:CharField; name_en:CharField; criteria_bn:TextField; criteria_en:TextField; is_mandatory:BooleanField; sort_order:PositiveSmallIntegerField; measure_unit:CharField; limit_rule:CharField
  - constraints: Unique:compliance_item_unique
- **compliance_fitnesscertificate** (FitnessCertificate): cert_no:CharField(U); vehicle→fleet_vehicle; inspection→compliance_inspection(U); status:CharField[PENDING_COUNTERSIGN|VALID|EXPIRED|REVOKED]; issued_on:DateField; valid_until:DateField; countersigned_by→iam_user; countersigned_at:DateTimeField; refusal_reason:TextField; revoked_at:DateTimeField; revoked_by→iam_user; revoke_reason:TextField; file→core_file; fee_status:CharField
  - constraints: Check:compliance_valid_cert_has_dates
  - indexes: compliance_cert_vehicle
- **compliance_inspection** (Inspection): inspection_no:CharField(U); vehicle→fleet_vehicle; centre→compliance_inspectioncentre; inspector→iam_user; checklist→compliance_checklist; kind:CharField[INITIAL|ANNUAL|REINSPECTION|DEFECT_CHECK]; inspected_at:DateTimeField; completed_at:DateTimeField; result:CharField[PASS|FAIL]; defects_summary:TextField; application_id:UUIDField; needs_reinspection:BooleanField; invoice→finance_invoice; defect_file→core_file
  - indexes: compliance_insp_vehicle
- **compliance_inspectioncentre** (InspectionCentre): is_active:BooleanField; name_bn:CharField; name_en:CharField; kind:CharField[DSCC|PARTNER|BUET]; address:CharField; location:PointField; is_sample:BooleanField
- **compliance_inspectionresult** (InspectionResult): inspection→compliance_inspection; item→compliance_checklistitem; passed:BooleanField; measured_value:DecimalField; limit_value:DecimalField; remarks:CharField; photo_file→core_file
  - constraints: Unique:compliance_result_unique

### App `workflow`

- **workflow_appeal** (Appeal): appeal_no:CharField(U); subject_type:CharField[APPLICATION|CASE]; subject_id:UUIDField; application→workflow_application(U); filed_by_person→person_person; filed_by_user→iam_user; rejected_by→iam_user; filed_on:DateField; deadline_on:DateField; grounds:TextField; file_ids:JSONField; decision:CharField[UPHELD|OVERTURNED]; decided_by→iam_user; decided_at:DateTimeField; decision_note:TextField; letter_file→core_file
- **workflow_application** (Application): application_no:CharField(U); type:CharField[NEW|REGULARISE|TRANSFER|DUPLICATE_PLATE|DUPLICATE_BLUE_BOOK|CANCEL|DRIVER_CARD|GARAGE_LICENCE]; channel:CharField[ONLINE|COUNTER]; applicant_person→person_person; vehicle→fleet_vehicle; registration_id:UUIDField; op_zone→geo_opzone; registration_area→geo_area; registration_ward→geo_ward; registration_ward_overridden:BooleanField; form_data:JSONField; state:CharField[DRAFT|AWAITING_PAYMENT|SUBMITTED|IN_REVIEW|RETURNED|APPROVED|REJECTED|ISSUED|APPEALED|WITHDRAWN]; flags:ArrayField; submitted_at:DateTimeField; sla_due_on:DateField; decided_at:DateTimeField; decision:CharField[APPROVED|REJECTED]; decision_reason_bn:TextField; decision_reason_en:TextField; chassis_decision:CharField[ADD_TO_MASTER|KEEP_MANUAL]; chassis_decision_reason:TextField; rejection_letter_file→core_file; rejection_notice_due_on:DateField; rejection_letter_issued_at:DateTimeField; assisted_by→iam_user; policy→workflow_approvalpolicy; restart_step_no:PositiveSmallIntegerField
  - indexes: workflow_app_state_zone, workflow_app_applicant, workflow_app_sla_open
- **workflow_applicationdocument** (ApplicationDocument): application→workflow_application; doc_type:CharField[NID_COPY|PHOTO|FEE_RECEIPT|FITNESS_CERT|BUET_CLEARANCE|INSURANCE|OWNERSHIP_PROOF|OTHER]; subtype:CharField; file→core_file; reference:CharField; status:CharField[PENDING|VERIFIED|REJECTED]; verified_by→iam_user; verified_at:DateTimeField; remarks:TextField
- **workflow_applicationevent** (ApplicationEvent): application→workflow_application; event:CharField[CREATED|SUBMITTED|STEP_APPROVED|RETURNED|CLARIFICATION_REQUESTED|CLARIFIED|ESCALATED|APPROVED|REJECTED|ISSUED|APPEALED|APPEAL_DECIDED|WITHDRAWN|COMMENT]; actor→iam_user; actor_type:CharField; data:JSONField; at:DateTimeField
  - indexes: workflow_event_app_at
- **workflow_applicationstep** (ApplicationStep): application→workflow_application; step_no:PositiveSmallIntegerField; name_bn:CharField; name_en:CharField; role→iam_role; mode:CharField[ANY_ONE|ALL|MIN_N]; min_approvals:PositiveSmallIntegerField; sla_working_days:PositiveSmallIntegerField; gates:ArrayField; allow_reject:BooleanField; is_final:BooleanField; status:CharField[PENDING|ACTIVE|DONE|CANCELLED]; activated_on:DateField; completed_at:DateTimeField
  - indexes: workflow_astep_app_no
- **workflow_approvalpolicy** (ApprovalPolicy): application_type:CharField[NEW|REGULARISE|TRANSFER|DUPLICATE_PLATE|DUPLICATE_BLUE_BOOK|CANCEL|DRIVER_CARD|GARAGE_LICENCE]; op_zone→geo_opzone; version:PositiveIntegerField; is_active:BooleanField; name_bn:CharField; name_en:CharField
  - constraints: Unique:workflow_policy_one_active_all_zones, Unique:workflow_policy_one_active_per_zone
- **workflow_approvalstep** (ApprovalStep): policy→workflow_approvalpolicy; step_no:PositiveSmallIntegerField; name_bn:CharField; name_en:CharField; role→iam_role; mode:CharField[ANY_ONE|ALL|MIN_N]; min_approvals:PositiveSmallIntegerField; sla_working_days:PositiveSmallIntegerField; gates:ArrayField; allow_reject:BooleanField
- **workflow_approvaltask** (ApprovalTask): application→workflow_application; step→workflow_applicationstep; assignee_user→iam_user; assignee_role→iam_role; status:CharField[PENDING|APPROVED|REJECTED|RETURNED|SKIPPED|ESCALATED|CANCELLED]; activated_on:DateField; due_on:DateField; claimed_by→iam_user; claimed_until:DateTimeField; paused_at:DateTimeField; paused_days:PositiveSmallIntegerField; sla_state:CharField[GREEN|AMBER|RED]; decided_by→iam_user; decided_at:DateTimeField; comment:TextField; limit_warning_acknowledged:BooleanField; excluded_user→iam_user
  - indexes: workflow_task_status_due, workflow_task_app_status
- **workflow_clarification** (Clarification): application→workflow_application; task→workflow_approvaltask; asked_by→iam_user; question:TextField; answer:TextField; answered_at:DateTimeField; answered_by→iam_user; answer_files:ArrayField
- **workflow_escalation** (Escalation): application→workflow_application; task→workflow_approvaltask; from_user→iam_user; to_user→iam_user; reason:TextField

### App `finance`

- **finance_fee_type** (FeeType): code:CharField[FORM|REG_2P|REG_4P|RENEW_2P|RENEW_4P|FITNESS|DUP_PLATE|DUP_BLUE_BOOK|TRANSFER|LATE_RENEWAL|PLATE_PRINT|CARD_PRINT|OWNER_INFO_CHANGE]; name_bn:CharField; name_en:CharField; amount:DecimalField; passenger_capacity:PositiveSmallIntegerField; gazette_ref:CharField; is_active:BooleanField; note_bn:TextField; note_en:TextField; vat_applicable:BooleanField; tax_applicable:BooleanField; effective_from:DateField; effective_to:DateField
  - constraints: Check:finance_fee_amount_nonneg, Check:finance_fee_period_valid, Check:finance_fee_capacity_valid
  - indexes: finance_fee_code_from_idx
- **finance_invoice** (Invoice): invoice_no:CharField(U); kind:CharField[APPLICATION|FITNESS|RENEWAL|REQUEST|MANUAL|FINE]; payer_person→person_person; application→workflow_application; registration→fleet_registration; case_id:UUIDField; issue_date:DateField; due_date:DateField; subtotal:DecimalField; vat_total:DecimalField; tax_total:DecimalField; show_tax:BooleanField; penalty:DecimalField; discount:DecimalField; total:DecimalField; paid_total:DecimalField; status:CharField[UNPAID|PARTIAL|PAID|CANCELLED|REFUNDED]; paid_channel:CharField[MOCK|COUNTER|BKASH|NAGAD|ROCKET|SSLCOMMERZ|BANK]; paid_ref:CharField; paid_at:DateTimeField; cancel_reason:TextField; note:CharField; pdf→core_file
  - constraints: Check:finance_invoice_total_check, Check:finance_invoice_amounts_nonneg
  - indexes: finance_invoice_status_due, finance_invoice_payer, finance_invoice_registration
- **finance_invoice_line** (InvoiceLine): invoice→finance_invoice; fee_type→finance_fee_type; code:CharField; description_bn:CharField; description_en:CharField; quantity:PositiveSmallIntegerField; unit_amount:DecimalField; vat_rate:DecimalField; vat_amount:DecimalField; tax_mode:CharField[PERCENT|FIXED]; tax_rate:DecimalField; tax_amount:DecimalField; vat_label_bn:CharField; vat_label_en:CharField; tax_label_bn:CharField; tax_label_en:CharField; line_total:DecimalField
  - constraints: Check:finance_invoice_line_total_check
- **finance_mushak63** (Mushak63): invoice→finance_invoice(U); serial:CharField(U); fiscal_year:CharField; seq:PositiveIntegerField; issued_at:DateTimeField; status:CharField[ISSUED|CANCELLED]; cancel_reason:TextField; cancelled_at:DateTimeField; cancelled_by→iam_user; base_amount:DecimalField; vat_amount:DecimalField; tax_amount:DecimalField; total_amount:DecimalField; op_zone→geo_opzone; supplier_bin:CharField; pdf→core_file; pdf_generated_at:DateTimeField
  - constraints: Unique:finance_mushak_fy_seq, Check:finance_mushak_total_check
  - indexes: finance_mushak_issued
- **finance_payment** (Payment): payment_no:CharField(U); invoice→finance_invoice; payer_person→person_person; channel:CharField[MOCK|COUNTER|BKASH|NAGAD|ROCKET|SSLCOMMERZ|BANK]; amount:DecimalField; currency:CharField; status:CharField[INITIATED|PENDING|SUCCESS|FAILED|CANCELLED|REVERSED]; gateway_txn_id:CharField; reference:CharField; idempotency_key:CharField; redirect_url:TextField; return_url:TextField; instructions:TextField; failure_code:CharField; failure_reason:CharField; paid_at:DateTimeField; last_queried_at:DateTimeField; raw_request:JSONField; raw_response:JSONField; bank_name:CharField; bank_branch:CharField; slip_no:CharField; slip_date:DateField; slip_file→core_file; verified_by→iam_user; verified_at:DateTimeField; reversed_by→iam_user; reversed_at:DateTimeField; reverse_reason:CharField
  - constraints: Unique:finance_payment_txn_unique, Unique:finance_payment_one_active_online, Unique:finance_payment_idempotency_unique, Check:finance_payment_amount_positive
  - indexes: finance_payment_status_paid, finance_payment_channel_paid
- **finance_receipt** (Receipt): payment→finance_payment(U); receipt_no:CharField(U); token:CharField(U); issued_at:DateTimeField; file→core_file
- **finance_tax_setting** (TaxSetting): code:CharField; vat_rate:DecimalField; vat_label_bn:CharField; vat_label_en:CharField; tax_mode:CharField[PERCENT|FIXED]; tax_value:DecimalField; tax_label_bn:CharField; tax_label_en:CharField; show_tax_when_zero:BooleanField; gazette_ref:CharField; effective_from:DateField; effective_to:DateField
  - constraints: Check:finance_tax_vat_range, Check:finance_tax_value_nonneg, Check:finance_tax_period_valid, Check:finance_tax_percent_range

### App `ops`

- **ops_field_scan** (FieldScan): registration→fleet_registration; qr_token:CharField; scanned_by→iam_user; source:CharField[FIELD_APP|CHECKPOINT|DEMO]; scanned_at:DateTimeField; location:PointField; op_zone_at_location→geo_opzone; on_restricted_road:BooleanField; accuracy_m:DecimalField; checkpoint_id:UUIDField; result:CharField[OK|NOT_ELIGIBLE|OUT_OF_ZONE|REVOKED_QR|UNKNOWN_QR]; flags:ArrayField; note:CharField; client_uuid:UUIDField(U)
  - indexes: ops_scan_at, ops_scan_reg_at, ops_scan_result_at
- **ops_qr_resolution** (QrResolution): at:DateTimeField; user→iam_user; token:CharField; target_type:CharField; result:CharField; ip:GenericIPAddressField; user_agent:CharField
  - indexes: ops_qr_res_token_at
- **ops_registration_last_seen** (RegistrationLastSeen): scanned_at:DateTimeField; result:CharField[OK|NOT_ELIGIBLE|OUT_OF_ZONE|REVOKED_QR|UNKNOWN_QR]

### App `notify`

- **notify_eventrule** (EventRule): event_code:CharField; audience:CharField; channels:JSONField; is_active:BooleanField
  - constraints: Unique:notify_rule_unique
- **notify_message** (Message): event→core_eventlog; event_code:CharField; recipient_user→iam_user; recipient_person→person_person; recipient_key:CharField; channel:CharField[EMAIL|SMS|IN_APP]; to_address:CharField; language:CharField; subject:CharField; body:TextField; link:CharField; status:CharField[QUEUED|SENT|FAILED]; attempts:PositiveSmallIntegerField; next_attempt_at:DateTimeField; provider_ref:CharField; error:TextField; sent_at:DateTimeField; read_at:DateTimeField
  - constraints: Unique:notify_message_dedup
  - indexes: notify_inbox, notify_due
- **notify_template** (Template): event_code:CharField; channel:CharField[EMAIL|SMS|IN_APP]; subject_bn:CharField; subject_en:CharField; body_bn:TextField; body_en:TextField; is_active:BooleanField
  - constraints: Unique:notify_template_unique

### App `reports`

- **rpt_kpi_daily** (KpiDaily): day:DateField; op_zone_id:UUIDField; apps_submitted:IntegerField; apps_approved:IntegerField; apps_rejected:IntegerField; sla_breaches:IntegerField; revenue_total:DecimalField; revenue_by_channel:JSONField; revenue_by_fee:JSONField; scans:IntegerField; out_of_zone_scans:IntegerField
- **rpt_vehicle_status** (VehicleStatus): vehicle_id:UUIDField; registration_no:CharField; plate_no_bn:CharField; plate_no_en:CharField; op_zone_id:UUIDField; ward_id:UUIDField; capacity:SmallIntegerField; owner_person_id:UUIDField; registration_status:CharField; valid_from:DateField; valid_until:DateField; economic_life_end:DateField; registration_ok:BooleanField; fitness_ok:BooleanField; fitness_valid_until:DateField; overdue_cycles:IntegerField; dues_ok:BooleanField; arrears:DecimalField; legally_eligible:BooleanField; owner_vehicle_count:IntegerField; current_driver_count:IntegerField; last_seen_at:DateTimeField; last_seen_result:CharField

### App `citizen`

Database views (not Django models in the list above): `rpt_vehicle_status` (view, one row per vehicle, SQL-Python parity-tested) and `rpt_kpi_daily` (materialised view, refreshed every 15 min).

### 5.2 Enums / status values (all `TextChoices`, `apps/*/enums.py`)

- **workflow:** ApplicationType `NEW, REGULARISE, TRANSFER, DUPLICATE_PLATE, DUPLICATE_BLUE_BOOK, CANCEL, DRIVER_CARD, GARAGE_LICENCE` · Channel `ONLINE, COUNTER` · ApplicationState `DRAFT, AWAITING_PAYMENT, SUBMITTED, IN_REVIEW, RETURNED, APPROVED, REJECTED, ISSUED, APPEALED, WITHDRAWN` · Flag `DUPLICATE_CHASSIS, DUPLICATE_MOTOR, OVER_NID_LIMIT, NID_UNVERIFIED, NID_MISSING, AGE_CHECK, QUOTA_FULL, MISSING_FITNESS, CITIZEN_LINK_UNVERIFIED, FEE_PENDING_DSCC, CHASSIS_NOT_IN_MASTER, CHASSIS_UNAVAILABLE` · StepMode `ANY_ONE, ALL, MIN_N` · StepStatus `PENDING, ACTIVE, DONE, CANCELLED` · TaskStatus `PENDING, APPROVED, REJECTED, RETURNED, SKIPPED, ESCALATED, CANCELLED` · SlaState `GREEN, AMBER, RED` · EventType `CREATED, SUBMITTED, STEP_APPROVED, RETURNED, CLARIFICATION_REQUESTED, CLARIFIED, ESCALATED, APPROVED, REJECTED, ISSUED, APPEALED, APPEAL_DECIDED, WITHDRAWN, COMMENT` · DocType `NID_COPY, PHOTO, FEE_RECEIPT, FITNESS_CERT, BUET_CLEARANCE, INSURANCE, OWNERSHIP_PROOF, OTHER` · AppealDecision `UPHELD, OVERTURNED` · ChassisDecision `ADD_TO_MASTER, KEEP_MANUAL`. **There is no `REGISTRATION_FEE_DUE` / `REGISTRATION_FEE_PAID`** (R7.1) and no `OWNER_INFO_CHANGE` type (R6.1).
- **fleet:** VehicleStatus `DRAFT, REGISTERED, SUSPENDED, CANCELLED, END_OF_LIFE` · RegistrationStatus `ACTIVE, SUSPENDED, CANCELLED, EXPIRED` · ChassisStatus `AVAILABLE, RESERVED, USED, BLOCKED` · ChassisSource `MASTER, MANUAL` · Shift `DAY, NIGHT, FULL` · AcquiredBy `NEW, TRANSFER, INHERITANCE, MIGRATION` · BatteryType `LEAD_ACID, LITHIUM_ION, LIFEPO4, OTHER` · QrTargetType `VEHICLE, OWNER` · DocumentPrintType `PLATE, CARD` · ModelStatus `APPROVED, WITHDRAWN` · ManufacturerStatus `ACTIVE, SUSPENDED`.
- **compliance:** InspectionKind `INITIAL, ANNUAL, REINSPECTION, DEFECT_CHECK` · Result `PASS, FAIL` · CertStatus `PENDING_COUNTERSIGN, VALID, EXPIRED, REVOKED` · CycleStatus `UPCOMING, OPEN, COMPLIANT, OVERDUE, WAIVED` · CentreKind `DSCC, PARTNER, BUET`.
- **finance:** InvoiceKind `APPLICATION, FITNESS, RENEWAL, REQUEST, MANUAL, FINE` · InvoiceStatus `UNPAID, PARTIAL, PAID, CANCELLED, REFUNDED` · PayChannel `MOCK, COUNTER, BKASH, NAGAD, ROCKET, SSLCOMMERZ, BANK` · PaymentStatus `INITIATED, PENDING, SUCCESS, FAILED, CANCELLED, REVERSED` · TaxMode `PERCENT, FIXED` · MushakStatus `ISSUED, CANCELLED` · FeeCode `FORM, REG_2P, REG_4P, RENEW_2P, RENEW_4P, FITNESS, DUP_PLATE, DUP_BLUE_BOOK, TRANSFER, LATE_RENEWAL, PLATE_PRINT, CARD_PRINT, OWNER_INFO_CHANGE`.
- **geo:** GarageStatus `PENDING, APPROVED, SUSPENDED, CLOSED` · RouteStatus `DRAFT, APPROVED, SUSPENDED` · RestrictedReason `NATIONAL_HIGHWAY, EXPRESSWAY, ELEVATED_EXPRESSWAY, BRT_CORRIDOR, MAIN_BUS_ROUTE, DECLARED` · SlowAreaKind `SCHOOL, HOSPITAL, WORSHIP, CROWDED` · BoundarySource `OFFICIAL, OSM, DSCC_MAP_TRACED, SAMPLE` · AreaSource `MAP_EXTRACT, MANUAL, IMPORT, OFFICER_ADDED` · UnlistedStatus `PENDING, ADDED, DISMISSED`.
- **person:** Gender `MALE, FEMALE, THIRD_GENDER` · Education `NONE, PRIMARY, JSC, SSC, HSC, DIPLOMA, BACHELOR, MASTERS, OTHER` (dropdown exists) · MaritalStatus · NidVerifyStatus `UNVERIFIED, MANUAL_VERIFIED, API_VERIFIED, FAILED` · NidCheckResult `VERIFIED, PARTIAL, NOT_FOUND, BLOCKED` · BloodGroup · CardStatus `NOT_ISSUED, ACTIVE, LOST, REVOKED`.
- **iam:** UserType `STAFF, CITIZEN` · ScopeType `ALL, OP_ZONE, WARD, OFFICE` · OfficeType `HQ, ZONAL, WARD, COUNTER, INSPECTION` · PermissionKind `PAGE, ACTION, FIELD, REPORT`.
- **notify:** Channel `EMAIL, SMS, IN_APP` · MessageStatus `QUEUED, SENT, FAILED`. **ops:** ScanResult `OK, NOT_ELIGIBLE, OUT_OF_ZONE, REVOKED_QR, UNKNOWN_QR`. **core:** AuditAction (20 values), FilePurpose (10 values).

### 5.3 Number sequences (`core_number_sequence`, dev DB)

`APP-2026` (application no. `APP-2026-000007`, issued **at draft creation**), `OWN-2026`, `DRV-2026`, `INS-2026` (inspection), `FIT-2026` (certificate), `REG-SERIAL` (global 5-digit registration serial), `REG-2026`, `BB-2026` (Blue Book), `INV-2026`, `PAY-2026`, `RCP-2026` (receipt `RCP-YYYY-NNNNNN`), `MUSHAK63-2026-27` (per fiscal year, gap-free). Plate/registration number = format from `core_setting.FORMAT` + `REG-SERIAL`.

### 5.4 Files / storage

MinIO bucket `dscc-er`, private, keys `<app>/<yyyy>/<mm>/<uuid>.<ext>`, row in `core_file` (sha256, mime, size, purpose); access only through 5-minute presigned links after `files.can_access`. Generated PDFs (plate, card, Blue Book, fitness certificate, invoice, receipt, Mushak-6.3, rejection/appeal letters, driver card, defect notice) are `core_file` rows with purpose `GENERATED_PDF`. Upload limits: pdf/jpg/png, magic-byte check, 5 MB.

### 5.5 ER diagram (main tables)

```mermaid
erDiagram
    IAM_USER ||--o{ IAM_USERROLE : has
    IAM_ROLE ||--o{ IAM_USERROLE : grants
    IAM_ROLE ||--o{ IAM_ROLEPERMISSION : holds
    IAM_PERMISSION ||--o{ IAM_ROLEPERMISSION : in
    IAM_USER ||--o| IAM_STAFFPROFILE : profile
    IAM_USER }o--o| PERSON_PERSON : "citizen link"
    IAM_USER }o--o| IAM_OFFICE : posting
    GEO_ADMINZONE ||--o{ GEO_WARD : contains
    GEO_OPZONE ||--o{ GEO_WARD : "default colour zone"
    GEO_WARD ||--o{ GEO_AREA : lists
    GEO_OPZONE ||--o{ GEO_AREA : "override"
    GEO_WARD ||--o{ GEO_GARAGE : in
    GEO_AREA ||--o{ GEO_GARAGE : in
    PERSON_PERSON ||--o| PERSON_OWNERPROFILE : is
    PERSON_PERSON ||--o| PERSON_DRIVERPROFILE : is
    PERSON_PERSON }o--o| GEO_AREA : "present/permanent area"
    PERSON_PERSON ||--o{ PERSON_NID_CHECK : checked
    FLEET_MANUFACTURER ||--o{ FLEET_CHASSISMASTER : makes
    FLEET_MANUFACTURER ||--o{ FLEET_APPROVEDMODEL : models
    FLEET_CHASSISMASTER ||--o| FLEET_BATTERY : fitted
    FLEET_CHASSISMASTER ||--o{ FLEET_CHASSISPHOTO : photos
    FLEET_CHASSISMASTER |o--o| FLEET_VEHICLE : "used by"
    FLEET_VEHICLE ||--o{ FLEET_VEHICLEOWNERSHIP : "owned (period)"
    PERSON_PERSON ||--o{ FLEET_VEHICLEOWNERSHIP : owns
    FLEET_VEHICLE ||--o{ FLEET_VEHICLEGARAGE : "garaged (period)"
    GEO_GARAGE ||--o{ FLEET_VEHICLEGARAGE : hosts
    FLEET_VEHICLE ||--o{ FLEET_DRIVERASSIGNMENT : "driven (period, shift)"
    PERSON_PERSON ||--o{ FLEET_DRIVERASSIGNMENT : drives
    FLEET_VEHICLE ||--o{ FLEET_VEHICLEBATTERY : battery_history
    WORKFLOW_APPLICATION }o--|| PERSON_PERSON : applicant
    WORKFLOW_APPLICATION }o--o| FLEET_VEHICLE : vehicle
    WORKFLOW_APPLICATION }o--o| GEO_OPZONE : zone
    WORKFLOW_APPLICATION ||--o{ WORKFLOW_APPLICATIONDOCUMENT : documents
    WORKFLOW_APPLICATION ||--o{ WORKFLOW_APPLICATIONEVENT : timeline
    WORKFLOW_APPLICATION ||--o{ WORKFLOW_APPLICATIONSTEP : "policy snapshot"
    WORKFLOW_APPLICATIONSTEP ||--o{ WORKFLOW_APPROVALTASK : tasks
    WORKFLOW_APPROVALPOLICY ||--o{ WORKFLOW_APPROVALSTEP : steps
    WORKFLOW_APPLICATION ||--o| WORKFLOW_APPEAL : appeal
    FLEET_VEHICLE ||--o{ COMPLIANCE_INSPECTION : inspected
    COMPLIANCE_INSPECTION ||--o| COMPLIANCE_FITNESSCERTIFICATE : certifies
    COMPLIANCE_INSPECTION ||--o{ COMPLIANCE_INSPECTIONRESULT : items
    FLEET_REGISTRATION ||--|| FLEET_VEHICLE : registers
    FLEET_REGISTRATION }o--|| PERSON_PERSON : owner
    FLEET_REGISTRATION }o--|| GEO_OPZONE : zone
    FLEET_REGISTRATION ||--o{ FLEET_QRTOKEN : qr
    FLEET_REGISTRATION ||--o{ FLEET_BLUEBOOK : bluebook
    FLEET_REGISTRATION ||--o{ COMPLIANCE_ANNUALCYCLE : cycles
    FLEET_REGISTRATION ||--o{ FLEET_DOCUMENT_PRINT : prints
    FINANCE_FEE_TYPE ||--o{ FINANCE_INVOICE_LINE : priced
    FINANCE_INVOICE ||--o{ FINANCE_INVOICE_LINE : lines
    FINANCE_INVOICE }o--o| WORKFLOW_APPLICATION : for
    FINANCE_INVOICE }o--o| FLEET_REGISTRATION : for
    FINANCE_INVOICE ||--o{ FINANCE_PAYMENT : paid_by
    FINANCE_PAYMENT ||--o| FINANCE_RECEIPT : receipt
    FINANCE_INVOICE ||--o| FINANCE_MUSHAK63 : "VAT invoice"
    COMPLIANCE_ANNUALCYCLE }o--o| FINANCE_INVOICE : renewal
    OPS_FIELD_SCAN }o--|| FLEET_REGISTRATION : scans
    NOTIFY_EVENTRULE }o--|| NOTIFY_TEMPLATE : "by event_code"
    NOTIFY_MESSAGE }o--|| CORE_EVENTLOG : from
```

### 5.6 Differences from `DATABASE.md`

- **Table names:** the doc uses snake-case-with-underscores (`geo_op_zone`, `geo_admin_zone`, `fleet_chassis_master`, `geo_charging_point`, `fleet_vehicle_battery`); the code uses Django's concatenated names (`geo_opzone`, `geo_adminzone`, `fleet_chassismaster`, `geo_chargingpoint`, `fleet_vehiclebattery`). Same for `workflow_*`, `compliance_*`, `person_*` (`person_ownerprofile`, `person_driverprofile`).
- **Planned in DATABASE.md, not built:** `ops_violation*`, `ops_case*`, `ops_evidence*`, `ops_complaint*`, `ops_accident*`, `telematics_*`, `finance_refund*`, `finance_reconciliation*`, `finance_mushak_challan`, `core_import_batch` (replaced by per-app `*_importbatch`), `person_address` (replaced by inline address columns + `geo_area`), `fleet_print_job` (replaced by `fleet_document_print`).
- **Built, not (or differently) in DATABASE.md §1–17:** `iam_staffprofile`, `iam_posting`, `core_setting` (all new settings: number format, plate, card, signatory, BIN), `geo_area`, `geo_areaimportbatch`, `geo_unlistedarea`, `fleet_chassismaster`, `fleet_battery`, `fleet_vehiclebattery`, `fleet_chassisphoto`, `fleet_chassisimportbatch`, `fleet_document_print`, `fleet_qrtoken` (opaque tokens, `signature` column now unused), `person_nid_check`, `finance_tax_setting`, `finance_mushak63`, `finance_payment`, `finance_receipt`, `ops_qr_resolution`, `ops_registration_last_seen`, `workflow_appeal`, `notify_*`.
- **Not tables the doc promises:** versioned `fleet_number_format` (TODO.md R5.1) does not exist ⚠.
- DATABASE.md §18 (Revision R) is the nearest match to the code.

---

## 6. Workflows as built

### 6.1 Application types and statuses

Types (`ApplicationType`): `NEW`, `REGULARISE` (same chain as NEW), `TRANSFER`, `DUPLICATE_PLATE`, `DUPLICATE_BLUE_BOOK`, `CANCEL`, `DRIVER_CARD`, `GARAGE_LICENCE` (type exists, no flow found). Channels: `ONLINE` (citizen) and `COUNTER` (officer-assisted). `OWNER_INFO_CHANGE` does not exist.

Statuses: `DRAFT, AWAITING_PAYMENT, SUBMITTED, IN_REVIEW, RETURNED, APPROVED, REJECTED, ISSUED, APPEALED, WITHDRAWN`. Flags (non-blocking warnings): see §5.2.

| From → To | Trigger |
| --- | --- |
| (create) → DRAFT | counter operator starts the wizard (`application.create_counter`) or citizen starts "Apply"; the **application number `APP-YYYY-NNNNNN` is issued here** |
| DRAFT → AWAITING_PAYMENT | ONLINE only: citizen "Confirm" when the `FORM` fee is active; nothing (owner, vehicle, garage, drivers) is created yet |
| AWAITING_PAYMENT → SUBMITTED | the application-stage invoice is paid (mock gateway or any P4.2 channel) → `invoice.paid` hook; creates person/vehicle/garage/drivers in one transaction, reserves the chassis, sets `sla_due_on = submit date + 30 working days` |
| DRAFT → SUBMITTED | COUNTER: operator "Submit" (counter receipt number / scanned receipt recorded as paid) |
| SUBMITTED → IN_REVIEW | first officer acts (claim/approve/return/…) |
| IN_REVIEW → RETURNED | a step "Return for correction" (reason) |
| RETURNED → SUBMITTED | applicant adds documents/note and resubmits; the chain restarts at the returning step |
| IN_REVIEW → APPROVED | the last step is approved (`application.approved` event) |
| APPROVED → ISSUED | issuance subscriber succeeds (number, plate, QR, Blue Book, cycle 1, chassis USED); on failure stays APPROVED and emits `issuance.failed` |
| IN_REVIEW → REJECTED | final step (or a step with `allow_reject`) rejects with reason in bn and en (≥ 20 chars each); letter PDF within 7 WD; appeal deadline +10 WD |
| REJECTED → APPEALED | applicant/counter files an appeal while `today ≤ deadline` (once) |
| APPEALED → IN_REVIEW | appeal OVERTURNED by a user whose highest role rank is strictly greater than the rejecter's; the final step reopens as a new task excluding the rejecter; chassis re-reserved |
| APPEALED → REJECTED | UPHELD (final) |
| DRAFT / AWAITING_PAYMENT / SUBMITTED → WITHDRAWN | applicant/counter withdraws (not once IN_REVIEW); chassis released |
| (task) clarification | no status change: the task's SLA clock pauses; the citizen answers; due date moves by the working days waited |
| (task) escalate / reassign | task moves to a strictly higher-ranked role holder / (super_admin only) |

```mermaid
stateDiagram-v2
    [*] --> DRAFT: start (APP-no issued)
    DRAFT --> AWAITING_PAYMENT: ONLINE confirm (FORM fee active)
    AWAITING_PAYMENT --> SUBMITTED: application invoice paid
    DRAFT --> SUBMITTED: COUNTER submit
    SUBMITTED --> IN_REVIEW: first officer acts
    IN_REVIEW --> RETURNED: return for correction
    RETURNED --> SUBMITTED: applicant resubmits
    IN_REVIEW --> APPROVED: last step approved
    APPROVED --> ISSUED: issuance (number, plate, QR, Blue Book, cycle 1)
    IN_REVIEW --> REJECTED: final step rejects (letter, 7 WD)
    REJECTED --> APPEALED: appeal within 10 WD
    APPEALED --> IN_REVIEW: overturned (final step reopens)
    APPEALED --> REJECTED: upheld (final)
    DRAFT --> WITHDRAWN
    AWAITING_PAYMENT --> WITHDRAWN
    SUBMITTED --> WITHDRAWN
    ISSUED --> [*]
    WITHDRAWN --> [*]
```

### 6.2 Approval policies seeded (`workflow_approvalpolicy`, all zones, version 1, active; editable in Settings → Policies)

| Type | Step | Name | Role | Mode | SLA (WD) | Gates |
| --- | --- | --- | --- | --- | --- | --- |
| NEW, REGULARISE | 1 | Document and NID verification | `reviewer` | ANY_ONE | 5 | `DOCS_VERIFIED` |
| | 2 | Technical inspection | `inspector` | ANY_ONE | 10 | `INSPECTION_PASSED` |
| | 3 | Traffic countersign | `traffic_countersigner` | ANY_ONE | 7 | `FITNESS_COUNTERSIGNED` |
| | 4 | Final approval | `approver` | ANY_ONE | 5 | `DOCS_VERIFIED`, `FEE_PAID`, `NID_LIMIT_OK`, `QUOTA_AVAILABLE` |
| TRANSFER | 1 / 2 | Document and NID verification → Final approval | `reviewer` → `approver` | ANY_ONE | 5 / 5 | `DOCS_VERIFIED` / — |
| CANCEL | 1 / 2 | Officer → Final approval | `officer` → `approver` | ANY_ONE | 5 / 5 | — |
| DUPLICATE_PLATE, DUPLICATE_BLUE_BOOK, DRIVER_CARD | 1 | Officer | `officer` | ANY_ONE | 5 | — |

Step modes `ANY_ONE | ALL | MIN_N`, parallel steps (same number), claim lock 2 h, SLA amber at 2 WD / 20 % left, red when overdue (hourly job). The policy is **copied onto each application** (`workflow_applicationstep`). Eligible = role holders whose scope covers the application's zone (`ALL`; `OP_ZONE` by id; `WARD` if the ward lies in the zone; `OFFICE` never) and who hold `approval.act`; admins and super admins can act on any task (ADR-R-022). Escalation needs `approval.escalate` (only `approver`, `admin`, `super_admin`). Gates are registered functions (`workflow/gates.py`): `DOCS_VERIFIED`, `FEE_PAID`, `INSPECTION_PASSED`, `FITNESS_COUNTERSIGNED`, `NID_LIMIT_OK`, `QUOTA_AVAILABLE`, `NID_PRESENT` (optional). **No "payment stage" concept exists** (R7.1): `FEE_PAID` is only a gate on step 4; the registration fee is paid together with the form fee at submission.

### 6.3 Events and subscribers (`core_eventlog`, `core.events.emit`, after commit)

Emitted: `application.submitted|in_review|returned|clarification_requested|clarified|approved|rejected|appealed|withdrawn`, `appeal.decided`, `task.assigned|claimed|approved|escalated|reassigned|sla_amber|sla_breached`, `fitness.inspected|passed|failed|countersigned|revoked|expired`, `registration.issued|transferred|cancelled|life_ending|suspended`, `issuance.failed`, `nid_limit.flagged|owner_flagged`, `invoice.created|paid|cancelled`, `payment.received|failed|reversed|mismatch`, `renewal.due|overdue`, `scan.recorded`, `notify.daily_cap_near`.

Subscribers: **issuance** (on `application.approved`), **type effects** (transfer/duplicate/cancel, P3.5), **notify** (one async subscriber per code, rule-driven), **rejection/appeal letters** (async), **compliance** paid-hook (`finance.invoices.register_paid_hook` → cycle recompute), **Mushak-6.3** (inside the paid transaction), **application payment settle** (`invoices._settle`: AWAITING_PAYMENT → SUBMITTED), **reports cache** version bump, **chassis reserve/release/use** (workflow ↔ fleet). Refund subscriber (P4.3) does not exist.

### 6.4 Payment flow (as built)

| Stage | Fee (before VAT) | When / how |
| --- | --- | --- |
| Application | `FORM` 100 (+ VAT 15 % = 115, `vat_applicable` is **true** in the DB) **and** `REG_2P` 8,000 / `REG_4P` 10,000 (chosen by passengers: ≤ 2 → `_2P`, more → `_4P`) (+ VAT 15 %); plus `PLATE_PRINT` 100 + `CARD_PRINT` 100 (+ VAT) because `FIRST_ISSUE_PRINT_FEES = true` | one invoice (`kind=APPLICATION`); citizen pays at "Confirm" (AWAITING_PAYMENT); counter: invoice recorded paid with a receipt number at submit |
| Inspection | `FITNESS` 1,000 + VAT | invoice when an inspection starts (not for a re-inspection); inspection cannot be completed until paid (`FITNESS_FEE_BEFORE_INSPECTION = true`) |
| Yearly renewal | `RENEW_2P` 4,000 / `RENEW_4P` 5,000 + VAT, plus the two print lines (`RENEWAL_INCLUDES_PRINT_FEES = true`) | cycles 2–12, invoice opened 60 days before the anniversary, due on `period_start` (+ `RENEWAL_GRACE_DAYS` 0) |
| Requests | `TRANSFER`, `DUP_PLATE`, `DUP_BLUE_BOOK` — all **inactive at 0** (flag `FEE_PENDING_DSCC`, no invoice); `LATE_RENEWAL` inactive | at submission when active |
| Owner information change | `OWNER_INFO_CHANGE` 1,000 (+ VAT) — fee exists, **no flow** (R6.1) | — |
| Reprint | print-fee invoice created from the registration screen | plate/card need a paid, unused `PLATE_PRINT`/`CARD_PRINT` line |

- **VAT:** 15 % on every line, rounded half-up to whole taka; **Tax** default 0, hidden at 0; both versioned in Settings → VAT and Tax; rates copied onto each line.
- **Mushak-6.3:** issued in the paying transaction when `vat_total > 0`; serial `৬.৩-২০২৬-২৭-০০০০০০১`, gap-free per fiscal year, BIN from `core_setting` (value present; looks like a placeholder).
- **Channels:** `MOCK` (hosted checkout: Success/Fail/Cancel/Delay), `COUNTER` (cash), `BANK` (slip with bank/branch/slip no./file; maker-checker — verifier ≠ recorder), `BKASH`, `NAGAD`, `ROCKET`, `SSLCOMMERZ` (structure only). Online attempts: one active per invoice; mark paid only after server-side `query()`; idempotent `(channel, gateway_txn_id)`; late-success poller every 5 min; reversal (no provider call); receipts `RCP-YYYY-NNNNNN` + PDF + public receipt verify token.
- **No payee split**, **no refunds**, **no reconciliation**, **no counter day closing** (P4.3).

### 6.5 Fitness flow

Inspector opens an inspection (`INITIAL / ANNUAL / REINSPECTION / DEFECT_CHECK`) at an inspection centre (`DSCC / PARTNER / BUET`); checklist v1 (10 items: 7 + HORN ≤ 40 dB + SPEED_CONTROLLER ≤ 25 km/h mandatory, TYRES optional; measured limits read from rules at completion and stored); PASS → certificate `PENDING_COUNTERSIGN`; **Traffic countersign** (`fitness.countersign`, step 3, role `traffic_countersigner`, ALL zones) → `VALID` (+12 months − 1 day); refusal → `REVOKED` + re-inspection; defect notice PDF; certificate PDF shows the inspector and countersigner names (R2.1). One open inspection per vehicle. Annual fitness: a cycle is COMPLIANT only with a certificate countersigned inside the 60-day window before the cycle.

### 6.6 Issuance (on `application.approved`, one transaction)

Registration number = `[city prefix][sep][zone part][sep][ward 2 digits][sep][serial 5 digits]` (default `ঢাকা দক্ষিণ-ক-০৭-০০০০১`; settings in `core_setting`: prefix on/off, zone part `BANGLA_LETTER|ZONE_NUMBER|FIXED|NONE`, separator, serial digits; serial = global `REG-SERIAL`; ward from the application's registration area, fallback garage ward, then `00`). Dates: valid_from = approval day, valid_until = +`REG_VALIDITY_YEARS` (12) − 1 day, `economic_life_end` = +12 years. Also: ownership row, annual cycle 1, **opaque QR token** (22 chars, `/q/<token>`, login required; vehicle and owner tokens), Blue Book (number `BB-…`, snapshot JSON, PDF), chassis → USED. **Plate and card are not made at issuance**: printed on request (`fleet_document_print`, A5/A4/custom plate; two-page A6 or CR80 card; Bangla only; full NID on the card; gated by active registration + current-cycle invoices paid + one unused paid print line). Card back = DRAFT rules text from the Gazette (editable).

### 6.7 Renewal cycles

`compliance_annualcycle` 1–12 per registration (UPCOMING → OPEN 60 days ahead → COMPLIANT / OVERDUE / WAIVED), reminders 60/30/7 days, nightly jobs for cycles, certificate expiry and economic-life end (cancel + QR revoke at 12 years; 90/30-day warnings). `make simulate-days` time-travels these jobs.

### 6.8 Notifications sent per event (seeded `notify_eventrule`, 31 rules, 50 templates bn/en)

| Event | Audience | Channels |
| --- | --- | --- |
| `application.submitted` | applicant; zone reviewers | EMAIL+IN_APP; IN_APP |
| `application.approved / rejected / returned / clarification_requested` | applicant | EMAIL+IN_APP |
| `application.appealed` | holders of `appeal.decide` | IN_APP |
| `appeal.decided` | applicant | EMAIL+IN_APP |
| `task.assigned` / `task.sla_amber` | task assignees | IN_APP |
| `task.escalated` | escalation target | EMAIL+IN_APP |
| `task.sla_breached` | task assignees; zone approvers | EMAIL+IN_APP |
| `fitness.countersigned` | owner | IN_APP |
| `fitness.failed`, `fitness.expired` | owner | EMAIL+IN_APP |
| `registration.issued`, `.cancelled`, `.life_ending` | owner | EMAIL+IN_APP |
| `registration.transferred` | old owner; new owner | EMAIL+IN_APP |
| `invoice.created`, `payment.received`, `payment.failed`, `payment.reversed` | owner | EMAIL+IN_APP |
| `payment.mismatch` | holders of `reconciliation.manage` | EMAIL+IN_APP |
| `renewal.due`, `renewal.overdue` | owner | EMAIL+IN_APP |
| `nid_limit.flagged` | zone approvers | IN_APP |
| `issuance.failed` | holders of `registration.issue_documents` | EMAIL+IN_APP |
| `notify.daily_cap_near` | holders of `notification.log_view` | IN_APP |

SMS is a no-op mock channel (an email to Mailpit); no push channel. Templates are editable (Settings → Notifications: Templates / Event rules / Delivery log), Gmail guarded by per-minute/day caps.

---

## 7. Access control as built

- **Organisations / departments:** none. `iam_office` (HQ, ZONAL, WARD, COUNTER, INSPECTION; optional op-zone/admin-zone) is a posting and scope master (5 rows seeded); users carry `posting_office`, `designation_bn/en`, and `iam_posting` history (R2.1). No organisation entity, no per-organisation admin, settings or permissions.
- **Roles (dev DB, 13):** `super_admin`(90, all 99 permissions), `admin`(80, all 99), `senior_approver`(60, dev seed only), `approver`(50, 26), `traffic_countersigner`(40, 11), `enforcement_officer`(30, 20), `reviewer`(30, 22), `inspector`(30, 15), `tax_officer`(30, 19), `officer`(20, 33), `operator`(10, 17), `police`(5, 9), `auditor`(0, 26). `citizen` is implicit (no role row; separate `/citizen/*` API namespace).
- **Permissions:** 99 codes (kinds PAGE/ACTION/FIELD/REPORT), catalogue in `apps/iam/registry.py`; per-role grants seeded by `seed_roles`. Highlights: `approver` — approve_final, reject, approval.act/escalate/view_all, appeal.decide, suspend; `reviewer` — verify_documents, return, clarify, nid_verify, view_full_nid, view_mobile; `officer` — create/edit person, vehicle.manage, garage.manage, transfer/cancel, issue_documents, print_plate, driver.issue_card, view_full_nid; `operator` — counter wizard, counter payment; `tax_officer` — finance (invoice, payment record/reverse, reconciliation, refund_decide, waive); `traffic_countersigner` — fitness.countersign (ALL zones); `inspector` — inspection.record, scan.perform, violation.record; `police` — page.dashboard, page.owners, page.vehicles, person.view_full_nid, document.view, chassis.view, profile.view_via_qr, file.upload, staff.edit_own_profile (**no `page.map`**); `auditor` — every PAGE + audit.view, no ACTION.
- **Scoping:** each role assignment (`iam_userrole`) has `scope_type ∈ {ALL, OP_ZONE, WARD, OFFICE}` + `scope_ids` + validity dates; effective scope = union per permission (`ALL` wins); `ScopedQuerySetMixin`/`scope_queryset()`; out-of-scope → 404; creator always sees own applications; persons are a city-wide master; vehicles scoped by `op_zone_id` (or primary garage ward); `/api/v1/iam/me/` returns permissions + scopes for menus only.
- **Citizen vs staff:** `iam_user.user_type`; citizen endpoints under `/api/v1/citizen/*` filter by the signed-in person (object-level 404); staff tokens get 403 there; citizen tokens get 403 on officer endpoints; separate Keycloak clients/flows.
- **Super admin creation:** `bootstrap_admin` (prod one-shot), `seed_admins` (dev/demo; emails from `SEED_ADMIN_EMAILS`, default = two named project-team addresses), `seed_dev_users` (fixed `@dscc.local` accounts, dev only), Django `createsuperuser`. `admin`/`super_admin` auto-receive every new permission on `seed_roles --add-missing`.
- **Audit / change logging:** `core_audit_log` (append-only by convention; DB grants not yet) records CREATE/UPDATE/DELETE/APPROVE/REJECT/RETURN/ESCALATE/SUBMIT/ISSUE/CANCEL/SUSPEND/REINSTATE/PAYMENT/REFUND/VIEW_SENSITIVE/EXPORT/LOGIN/LOGOUT/CONFIG_CHANGE/IMPORT with before/after JSON (PII redacted), actor, IP, user agent, request id; every service write calls `audit.record`; versioned settings changes carry reference + reason; full-NID reveal writes `VIEW_SENSITIVE` (no number in the row); QR resolutions are in `ops_qr_resolution`; Keycloak logins in `iam_loginevent`; `core_eventlog` records domain events. 315 audit rows in the dev DB.
- Session facts: access token 5 min; staff SSO 30 min idle / 10 h; `officer-long`/Remember Me 30 days (any staff, not police-only).

---

## 8. Master settings and fees as built

### 8.1 Regulatory rules (`core_regulatory_rule`, in effect today; edited at Settings → Rules, versioned with date + reference + reason)

| Code | Value | Code | Value |
| --- | --- | --- | --- |
| `MIN_AGE` | 18 | `MIN_DRIVER_AGE` | 18 |
| `MAX_REG_PER_NID` | limit 5, mode `WARN` | `REG_VALIDITY_YEARS` | 12 (from 2026-11-01; earlier row 5) |
| `ECONOMIC_LIFE_YEARS` | 12 | `FITNESS_VALIDITY_MONTHS` | 12 |
| `DECISION_SLA_WD` | 30 | `REJECTION_NOTICE_WD` | 7 |
| `APPEAL_WINDOW_WD` | 10 | `MAX_SPEED_KMH` | 25 |
| `SLOW_AREA_SPEED_KMH` | 15 | `HORN_MAX_DB` | 40 |
| `RENEWAL_REMINDER_DAYS` | [60, 30, 7] | `RENEWAL_GRACE_DAYS` | 0 |
| `OBSERVED_WINDOW_HOURS` | 2 | `ACTIVE_WINDOW_DAYS` | 7 |
| `INSURANCE_REQUIRED` | false | `FITNESS_FEE_BEFORE_INSPECTION` | true |
| `FIRST_ISSUE_PRINT_FEES` | true | `RENEWAL_INCLUDES_PRINT_FEES` | true |
| `NID_VERIFY_MODE` | manual | `SEAT_CAPACITY_DEFAULT` | 3 (R7.1 wants it removed) |
| `REFUND_WINDOW_DAYS_AFTER_PAYMENT` | 30 | `REFUND_REQUIRES_TWO_PEOPLE` | true |
| `REFUNDABLE_FEE_CODES` | REG_2P, REG_4P, RENEW_2P, RENEW_4P | | |

### 8.2 Other settings (`core_setting`, `group`/`code`; defaults are in code when no row exists)

| Group / code | Current | Edited at |
| --- | --- | --- |
| `number_format` / `FORMAT` | default (prefix on "ঢাকা দক্ষিণ"/"Dhaka South", zone part Bangla letter, `-`, 5 serial digits) | Settings → Registration number |
| `number_format` / `REG_NUMBER_LABEL_BN` | default "ই-রিকশা নিবন্ধন নম্বর" | same |
| `plate` / layout | default: yellow `#F7D417`, A5 (A4/CUSTOM possible), label "ই-রিকশা", dates registration/renewal/fitness | Settings → Licence plate |
| `card` / layout + `CARD_RULES_BN` | default sizes A6/CR80, DRAFT Gazette rules text (sanitised HTML subset) | Settings → Registration card |
| `signatory` / `PLATE_SIGNATORY_USER`, `CARD_SIGNATORY_USER`, `MUSHAK_SIGNATORY_USER` | set (one staff user) | Settings → Signatory |
| `mushak` / `DSCC_BIN` | set (placeholder-looking value) | Settings → VAT and Tax (`finance.tax_manage`) |
| `CHASSIS_FIELDS_EDITABLE` | off by default | Settings → Chassis information |
| VAT / Tax (`finance_tax_setting`, versioned) | VAT 15 %, Tax 0 % hidden at 0 (1 row) | Settings → VAT and Tax |
| Working calendar (`core_working_day`) | Fri/Sat weekend + 6 fixed holidays (flagged "verify"; moveable holidays missing) | Settings → Calendar |
| Approval policies | §6.2 | Settings → Policies |
| Notification templates/rules | §6.8 | Settings → Notifications |
| Checklist, inspection centres | v1 (10 items); 1 centre | seeded; no editor for the checklist ⚠ not verified |
| Zones, wards, areas, routes, roads, slow areas | 4 colour zones, 10 admin zones, 75 wards; areas/routes/roads are sample | Settings → Geography |
| Offices | 5 | Settings → Offices |
| Manufacturers / approved models | 2 / 3 (sample) | Settings → Manufacturers & models |

Not configurable (hard-coded): fee band boundary (>2 passengers pay `_4P`), 2-day/20 % SLA amber, claim lock 2 h, serial width limit message, invoice/receipt number formats, Mushak fiscal-year start, reminder cadence for payments.

### 8.3 Fee types (`finance_fee_type`, in effect today, amounts before VAT/Tax)

| Code | Amount (BDT) | VAT | Tax flag | Active | Charged when |
| --- | --- | --- | --- | --- | --- |
| `FORM` | 100 | yes ⚠ | yes | yes | application stage (from 2026-11-03) |
| `REG_2P` | 8,000 | yes | yes | yes | application stage (≤ 2 passengers) |
| `REG_4P` | 10,000 | yes | yes | yes | application stage (> 2 passengers) |
| `RENEW_2P` | 4,000 | yes | yes | yes | each yearly cycle 2–12 |
| `RENEW_4P` | 5,000 | yes | yes | yes | each yearly cycle 2–12 |
| `FITNESS` | 1,000 | yes | yes | yes | at inspection start |
| `PLATE_PRINT` | 100 | yes | yes | yes | added to the application and each renewal invoice (rules), or reprint invoice |
| `CARD_PRINT` | 100 | yes | yes | yes | same |
| `OWNER_INFO_CHANGE` | 1,000 | yes | yes | yes | not billed yet (R6.1) |
| `DUP_PLATE`, `DUP_BLUE_BOOK`, `TRANSFER`, `LATE_RENEWAL` | 0 | yes | yes | **no** | awaiting DSCC amounts |

Tax is applied only when the tax setting is non-zero (currently 0).

---

## 9. Data currently in the database (dev stack, introspected this session)

Row counts of the main tables (zero-row tables omitted):

| Group | Counts |
| --- | --- |
| Identity | `iam_user` 19 (18 staff, 1 citizen), `iam_role` 13, `iam_permission` 99, `iam_rolepermission` 422, `iam_userrole` 29, `iam_office` 5, `iam_staffprofile` 2, `iam_loginevent` 112 |
| Geography | `geo_opzone` 4, `geo_adminzone` 10, `geo_ward` 75, `geo_garage` 3, `geo_chargingpoint` 2, `geo_parkingarea` 2, `geo_route` 2, `geo_restrictedroad` 2, `geo_slowarea` 2, `geo_unlistedarea` 2, `geo_area` **0** ⚠ (no areas imported; address dropdowns have no area list) |
| People | `person_person` 4, `person_ownerprofile` 2, `person_driverprofile` 2, `person_nid_check` 1 |
| Fleet | `fleet_manufacturer` 2, `fleet_approvedmodel` 3, `fleet_chassismaster` 2, `fleet_battery` 1, `fleet_vehicle` 2, `fleet_registration` 2, `fleet_bluebook` 2, `fleet_qrtoken` 2, `fleet_vehicleownership` 2, `fleet_vehiclegarage` 2, `fleet_driverassignment` 2, `fleet_document_print` 1 |
| Workflow | `workflow_application` 7 (2 ISSUED, 5 DRAFT), `…applicationdocument` 10, `…applicationevent` 22, `…applicationstep` 8, `…approvalpolicy` 7, `…approvalstep` 15, `…approvaltask` 8 |
| Compliance | `compliance_inspection` 2, `…fitnesscertificate` 2, `…annualcycle` 4, `…checklist` 1, `…checklistitem` 10, `…inspectioncentre` 1 |
| Finance | `finance_fee_type` 13, `finance_tax_setting` 1, `finance_invoice` 7, `finance_invoice_line` 16, `finance_payment` 2, `finance_receipt` 2, `finance_mushak63` 5 |
| Notify | `notify_eventrule` 31, `notify_template` 50, `notify_message` 28 |
| Core | `core_regulatory_rule` 26, `core_setting` 4, `core_working_day` 6, `core_file` 37, `core_audit_log` 315, `core_eventlog` 51, `core_number_sequence` 12 |
| Reports | `rpt_vehicle_status` 2, `rpt_kpi_daily` 3 |

**Seed / demo commands:** `make seed` → `seed_all` (rules, calendar, fees, geo, fleet masters, permissions, roles, offices, policies, checklist, templates, inspection centres; **not** the administrators, which come from the `seed-admins` compose service); `seed_dev_users` (fixed dev accounts per role); `seed_admins`; `seed_sample_signatures`; `make nidmock-seed` (200 synthetic NID records, own DB); `make_chassis_sample` (Excel generator); `purge_demo_data --yes` (dev-only wipe, keeps masters); `simulate-days`. **`seed_demo` (P5.5) does not exist** although `make seed-demo` points to it.

**Real personal data?** **No.** All 3 persons that have a NID hold synthetic NIDs (prefix 999, checked by decryption without printing any value); the 4th person has no NID. The 18 staff accounts are dev/seed accounts; `seed_admins` uses real e-mail addresses of the project team (staff, not citizens). Citizen data = 1 citizen account created by dev/e2e runs.

---

## 10. Quality (run on 2026-11-25 against the live dev stack)

### 10.1 Test, lint and gate results

| Command | Result |
| --- | --- |
| `make up` | stack healthy (12 containers). Migrations pending: **none** (`showmigrations --plan`: 0 unapplied; `makemigrations --check` → "No changes detected") |
| `make test-be` | **1430 passed, 4 skipped**, 1 warning (WeasyPrint HarfBuzz-Subset deprecation), 20 min 27 s. The 4 skips are real-adapter contract tests waiting for sandbox fixtures (`TODO(PAYMENT-DOCS)`) |
| backend coverage (`make test-be-ci`) | **94.92 %** (21,590 statements, 1,097 missed); gate 80 % reached; 1430 passed in 21 min |
| `make test-fe` | **81 files, 525 tests passed** (54 s) |
| frontend coverage (`make test-fe-ci`) | statements 70.17 %, branches 63.68 %, functions 57.03 %, lines 71.42 % (whole `src`); gate = 60 % lines/statements on `src/shared`: passed |
| `make lint` | **exit 0**: ruff, mypy, eslint, prettier ("All matched files use Prettier code style"), `tsc -b --noEmit` |
| `make check-migrations` | exit 0 ("No changes detected"; `manage.py check`: no issues, 1 silenced) |
| `make build-fe` | exit 0 (built in 2 s; Vite chunk-size warnings only) |
| **`make ci`** | **exit 2 — fails at the hygiene gate: `pre-commit: command not found`** (Compose config checks for dev, prod, app, e2e profiles passed first). Hygiene (pre-commit + gitleaks) therefore did not run on this host; every other gate of `make ci` was run separately and is green (rows above, plus `wait-healthy`) |
| `make e2e` | the Playwright image was pulled this session and the suite ran: **23 passed, 14 failed** (5.9 min). Details below. The backend coverage run (`make test-be-ci`) was running at the same time, so the two "page closed" timeouts may be load-induced; the rest are deterministic |
| OpenAPI export (`manage.py spectacular --validate`) | 325 paths, 414 operations (workflow 52, fleet 45, geo 46, citizen 38, finance 33, iam 24, compliance 20, person 20, core 13, notify 13, reports 11, public 5, health 2, search 1, qr 1). Schema generation: **28 errors (4 unique)** — `LiveView`, `HealthView`, `ApiNotFoundView`, `MockCheckoutView` have no serializer — and 486 warnings (200 unique) |

### 10.2 Failing e2e specs (14)

| Spec | Cause (from the run's logs) |
| --- | --- |
| `appeals`, `approvals`, `billing`, `fitness`, `notifications`, `payments` (6 specs, helper `workflow-helpers.ts:103`) | `POST /api/v1/workflow/drafts/<id>/submit/` returns **HTTP 500**: `IntegrityError: duplicate key … geo_garage_garage_no_key, Key (garage_no)=(GAR-000001) already exists`. The `GAR` number sequence is **missing** from `core_number_sequence` (it was emptied by `purge_demo_data`), while 3 sample garages `GAR-000001…3` remain, so the first new garage collides. Same 500 on `POST /api/v1/geo/garages/` |
| `fleet` | same garage 500 (the form stays on `/officer/garages/new`) |
| `applications` (R1.3 spec, line 206) and `citizen-apply` | the area dropdown has no entries: `geo_area` has **0 rows** (the areas Excel was never corrected/imported); option "ই-টু-ই পাড়া" not found |
| `applications` (line 32), `person` | test timeouts, "page/context closed" (possibly load from the parallel coverage run) |
| `auth-guard` ("public pages stay public") and `shell` ("verify layout shows the token") | **stale specs**: they test the retired public `verify` app (R2.2) |
| `profiles` | expected "—" for fitness, the page now shows "No fitness certificate yet" (text changed in a later sub-phase) |

Specs that passed include `auth-citizen`, `auth-staff`, `auth-totp`, `auth-lockout`, `dashboard`, `geo`, `map`, `rbac`, `settings`, `files-audit`, and the rest of `shell`.

### 10.3 TODO / FIXME / XXX in code (17 hits, none FIXME/XXX)

`backend/apps/finance/mushak.py:409` (`TODO(P4.3)` refund VAT) · `backend/apps/finance/tests/test_mushak.py:330` (same) · `backend/apps/core/calendar_services.py:39`, `backend/apps/core/versioning.py:54` (`TODO(P3)` open deadlines from workflow, never wired) · `backend/apps/core/tests/test_files.py:229` (`TODO(P1.2)`) · `backend/apps/finance/tests/test_payments.py:577`, `test_payment_contracts.py:7,22` · `backend/integrations/payments/{bkash.py:2, nagad.py:2, rocket.py:1,5, sslcommerz.py:2, _real.py:6,42, base.py:22}` (`TODO(PAYMENT-DOCS)`) · `backend/apps/fleet/card_settings.py:8` (comment pointing to TODO.md).

### 10.4 Known broken / unverified features (the ones asked about)

| Feature | State |
| --- | --- |
| area → ward → zone auto-fill | code + unit tests present (`geo/address.py`, `AddressFields`); **unusable in the dev DB: 0 areas**; the R1.3 e2e fails for that reason |
| citizen login | passwordless email OTP through Keycloak works in e2e (`auth-citizen` passes; `citizen-apply` gets past sign-up to the area step); Gmail delivery of Keycloak codes never verified by the human; no mobile/password login |
| payments | mock gateway, counter cash and bank slip work (unit tests, receipts, Mushak); the mock-bKash e2e fails only because of the garage 500; real bKash/Nagad/Rocket/SSLCommerz do not exist; no refunds/reconciliation |
| PDFs in Bangla | rendered in the backend tests (fonts embedded: plate, card, certificate, invoice, Mushak, Blue Book); not visually inspected in this read-only pass; human manual checks of plate/card printing are still listed as pending in TODO.md |
| map layers | `map.spec` passes; layers/badges/search implemented; production needs its own tile server |
| QR resolve | `/q/<token>` → login → resolver (R2.2): unit-tested; the only related e2e still tests the retired verify page; 30-day session unproven on a real server |
| counter application with a new garage | **broken in the current dev DB** (HTTP 500, see §10.2) |

### 10.5 Pending migrations / dead or unused code

- Pending migrations: **none**.
- Unused or retired but still present: `QR_SIGNING_PRIVATE_KEY` setting and `fleet_qrtoken.signature` (R2.2), regulatory rule `SEAT_CAPACITY_DEFAULT` (3) next to a capacity rule that no longer uses it, `make seed-demo` (target without command), application type `GARAGE_LICENCE` and `DRIVER_CARD` policy (no creating flow found), `plates.looks_like_plate/normalise` (R5.1 gap list says unused; not re-verified), fee `LATE_RENEWAL` (inactive), `backend/integrations/nid/mock.py` vs `MockNidPortalChecker` (two mock paths), dev-only `/dev/upload` route, stale e2e specs for the retired verify app.
- Process notes: reviewer sessions still pending for P2.1 (PII, mandatory), P3.2–P3.5, P5.1; host disk was 96 % full earlier, now 66 % (`df /`).
- Because `make e2e` created data, row counts in §9 describe the database **before** the e2e run; the e2e run added test users/applications/garage attempts to the dev DB.

---

## 11. Gap check against the NEW requirements

Legend: **EXISTS** · **PARTIAL** · **MISSING**. Paths are repo-relative. No design, no fixes.

| # | Requirement | Status | What exists (paths) | What is missing |
| --- | --- | --- | --- | --- |
| a | Organisations DSCC / Police / Manufacturer / Citizen, org admins, split master settings and permissions per organisation | **MISSING** | `backend/apps/iam/models.py` `Office` (HQ/ZONAL/WARD/COUNTER/INSPECTION), `Role`, `UserRole` (scope ALL/OP_ZONE/WARD/OFFICE); `police` is only a role (`iam/registry.py`); `core_setting` and `core_regulatory_rule` are global | organisation entity; org-scoped users, roles, settings, rules, fees, policies, templates; org admin role; any query-level org filter |
| b | Citizen signup by email OR mobile with OTP, then password login (username = email or mobile); SMS adapter | **PARTIAL** | email-only signup `POST /api/v1/public/citizen-signup/` (`apps/iam`), Keycloak flow `dscc-citizen-email-otp` (`infra/keycloak/realm/realm-dscc.json`), `backend/integrations/sms/{base,mock}.py` (mock sends an email to Mailpit), `iam_user.phone` | mobile signup/OTP, password step, mobile-or-email username, real SMS gateway; the citizen flow is deliberately passwordless (ADR-013) |
| c | "Buy Form" (BDT 100) before the application; application number on payment; officer marks counter/legacy forms paid | **PARTIAL** | fee `FORM` 100 (`finance_fee_type`, from 2026-11-03); AWAITING_PAYMENT state for ONLINE; counter receipt number/scan accepted at submit (`d8d05cf`); counter payment page `/officer/payments/counter` | no "buy form" step or form-serial before the application; `APP-…` number is issued at **draft creation**, not on payment; no officer action "mark legacy/counter form paid"; FORM and REG are paid together |
| d | Bangla-only input setting; education dropdown; ward dropdown; area → ward → zone auto-fill | **PARTIAL** | education dropdown (`person/enums.py` `Education`, person form); ward + area dropdowns and auto-fill (`backend/apps/geo/address.py` `resolve_address`, `frontend/src/features/geo` `AddressFields`, R1.3); ward override flag + officer correction | **Bangla-only input setting/validation: none** (only a DB constraint `geo_area_ward_name_bn_only_uniq` for area names); `geo_area` has **0 rows** in the dev DB so the area dropdown is empty until imported; e2e for auto-fill never run |
| e | Form-1 (Schedule I) and Form-4 (Schedule IV) Bangla PDFs | **MISSING** | PDF engine `backend/apps/core/pdf.py` with Bangla fonts; templates in `backend/templates/pdf/` (appeal_letter, blue_book, card, defect_notice, driver_card, fitness_certificate, invoice, mushak63, plate, receipt, rejection_letter); acknowledgement is an HTML print view (`frontend/src/features/applications/pages/AcknowledgementPage.tsx`) | `form1`/`form4` templates, generators, download actions; Schedule I data lives in `workflow_application.form_data` JSON |
| f | Police fitness: divisions, ward→division mapping, slots/booking, inspection with manufacturer-vs-applicant comparison, countersign rules, fitness renewal | **PARTIAL** | inspection + versioned checklist + certificate + Traffic countersign (`apps/compliance/`, role `traffic_countersigner`, gate `FITNESS_COUNTERSIGNED`), `compliance_inspectioncentre` (DSCC/PARTNER/BUET), annual renewal needs a new countersigned certificate (cycle COMPLIANT rule) | police divisions, ward→division map, slot/booking model and UI, comparison screen of chassis-master data vs applicant's entry at inspection (master auto-fill exists in `workflow` but no side-by-side), countersign rules beyond one role; police cannot do inspections as an organisation |
| g | Payee split (DSCC vs Police) and channels bKash, Janata, Dhaka, BRAC, MTB, Community, Shimanto banks, DBBL Nexus & card, EkPay, over-the-counter, pay order | **PARTIAL** | `PayChannel` MOCK/COUNTER/BKASH/NAGAD/ROCKET/SSLCOMMERZ/BANK (`apps/finance/enums.py`); bank slip with free-text `bank_name`, `bank_branch`, `slip_no` (`finance_payment`); gateway interface `backend/integrations/payments/base.py`; Mushak per invoice | **payee model / split lines**, per-payee accounts and reports, named bank channels, DBBL Nexus/card, EkPay, pay order; all real gateways are structure-only; invoices have one payer and one beneficiary (DSCC) |
| h | Automatic routing citizen → police → DSCC verification → CRO; 30-working-day clock after the registration fee | **PARTIAL** | configurable chain per application type/zone (`workflow_approvalpolicy`/`step`), role-based tasks, SLA in working days, `DECISION_SLA_WD` 30 | routing across organisations; "police first" step; CRO role; the 30-WD clock starts at **submission** (`sla_due_on`), not after the registration fee (R7.1 unbuilt: no `REGISTRATION_FEE_DUE` state, no payment-stage step concept) |
| i | Manufacturer portal, licence, chassis batch upload with images, review → CRO approval, row-level rejection | **MISSING** | staff-side chassis master + Excel import with dry run/rollback (`apps/fleet/chassis_import.py`, `/officer/settings/chassis`), photos per chassis, `fleet_manufacturer.licence_no` (hidden), permissions `chassis.import/manage` (admin only) | manufacturer user type/organisation/portal, licence workflow, batch submission with image upload, review/approval state machine, per-row rejection (only dry-run validation errors) |
| j | Notification matrix (event × recipient × channel: email/SMS/in-app/push) with editable bn/en templates | **PARTIAL** | `notify_eventrule` (event × audience × channels), `notify_template` (event × channel, subject/body bn+en), UI Settings → Notifications (templates, rules, delivery log), 31 rules / 50 templates (`apps/notify`) | push channel; matrix view per organisation; per-recipient-type toggles beyond audience strings; real SMS |
| k | Garage and charging-point management; operating zone from garage | **PARTIAL** | garages, charging points, parking areas with approval status, ward detection from map pin, vehicle↔garage periods, owner link (`apps/geo`, `apps/fleet/models.py` `VehicleGarage`), pages `/officer/garages`, `/charging-points`, `/parking-areas` | operating zone is derived from the **owner's present-address area** (R-D3/R-D9), not from the garage; no garage licensing flow (type `GARAGE_LICENCE` has no policy); charging-point-per-garage links are flags only |
| l | Enforcement: cases (Rule 19 offences), violation history, accidents | **MISSING** | `ops_field_scan`, `record_scan()` (`apps/ops/services.py`), permission codes `case.manage`, `violation.record`, `accident.record`, `/officer/enforcement` placeholder | violation rules seed (Rule 19), violation/case/evidence/accident models, UI, fines as `FINE` invoices (kind exists), suspension action hooks (registration status history exists) |
| m | Dynamic report builder; separate police dashboard and map | **MISSING** | fixed KPI selectors Q1–Q13 and dashboards (`apps/reports`, `/officer/` dashboard, zone dashboard, `/officer/map`) | report registry/builder, exports (P5.4); police dashboard/map: the `police` role has `page.dashboard` but **not `page.map`** and sees the admin dashboard |
| n | Citizen and officer portals on two different ports | **MISSING** | one Nginx origin `:8080`, path-based (`infra/nginx/nginx.conf`); prod single origin (`infra/nginx/nginx.prod.conf.template`) | second listener/ports, OIDC redirect URIs and CSP per origin, Keycloak client origins |
| o | Police branding (logo + "Bangladesh Police (Traffic)") and header user box (name, role, designation, zone, organisation) | **MISSING** (box partial) | DSCC emblem `docs/dscc.png` / `frontend/src/shared/layout/Brand.tsx`, `Logo.tsx`; user menu in the officer layout; user has `designation_bn/en`, `posting_office` | per-organisation branding/theming, police logo/name; full user box with organisation (no organisation exists; current content of the box not verified in a browser) |
| p | Post-registration services (owner data, battery, transfer, driver change) with configurable fee; yearly renewal invoices | **PARTIAL** | TRANSFER / DUPLICATE_PLATE / DUPLICATE_BLUE_BOOK / CANCEL (`apps/workflow` P3.5; fees inactive at 0), battery replacement with history (`fleet_vehiclebattery`, `POST …/replace-battery`), driver assignment dialogs (periods, shifts), yearly cycles 2–12 with `RENEW_2P/4P` invoices (`apps/compliance/jobs.py`), fee table editable (`/officer/settings/fees`) | owner information change application (R6.1: fee `OWNER_INFO_CHANGE` 1,000 exists, no type/flow); driver change and battery change are not paid applications; renewal invoices still carry print-fee lines (R7.1 says free) |

---

## 12. Recommendations (short)

**Reuse as is:** `apps/core` (rules + versioning, calendar, numbering, files, audit, PII crypto, events, PDF engine with Bangla fonts); `apps/person` (NID encryption, profiles, NID-check adapter); `apps/geo` (4 colour zones, 10 admin zones, 75 wards, areas, address resolution, map layers, garages/charging); `apps/fleet` chassis master, import, batteries, ownership/garage/driver periods with exclusion constraints, QR token scheme; VAT/Tax engine and Mushak-6.3; invoices, annual cycles and jobs; approval engine mechanics (snapshot, modes, gates, SLA, escalation, appeals); notification engine (rules × templates, retry, caps); PDF templates (plate, card, Blue Book, certificate, receipt, invoice); frontend shared components (DataTable, Timeline, FileUpload, DocumentViewer, AddressFields, i18n/format, themes, map); the Makefile quality gates.

**Must change:** (1) add an **organisation** axis to users, roles/permissions, scopes, settings/rules/fees/policies/templates and branding — every `ScopedQuerySetMixin` consumer and the policy snapshot copy are affected; (2) rebuild the **fee/payment flow** around stages (Buy Form → fitness → registration fee after Traffic countersign → renewals) and a **payee/split** model on invoice lines and payments; add the R7.1 states and the "payment stage" step concept; start the 30-WD clock at the fee-paid date; (3) **citizen identity**: email/mobile OTP signup then password login in Keycloak; real SMS adapter; (4) **routing** citizen → police → DSCC → CRO as policies across organisations; (5) police fitness (divisions, slots, comparison), manufacturer portal/batches, enforcement (cases, violations, accidents), report builder, police dashboard/map; (6) reconcile the vehicle capacity rule (2 or 4 per R7.1 vs ≥ 1 in code) and the `SEAT_CAPACITY_DEFAULT` rule; (7) re-baseline revenue reports from `finance_payment` (still invoice-based, "interim"); (8) two origins/ports for the portals.

**Remove or retire:** `QR_SIGNING_PRIVATE_KEY` and `fleet_qrtoken.signature`; the `verify` remnants; `SEAT_CAPACITY_DEFAULT`; the mock-pay shortcuts once real channels exist (`test_pay_invoice`, `PAYMENT_MODE=mock` paths in production images); `make seed-demo` until P5.5 exists; the dev-only role `senior_approver` from docs/seeds if not wanted; stale docs (STATUS/TODO "x/41" totals, `ARCHITECTURE.md` `/auth` route, DATABASE.md table names); `GARAGE_LICENCE`/`DRIVER_CARD` types if unused; `admin_credentials.md`, `dist-release/`, `claude-code-autopilot/` should not live in the product tree.

**Risks for the redesign:**
- Multi-tenancy retrofit touches almost every query and the "persons are a city-wide master" assumption (NID de-duplication across organisations); decide what is shared (persons, geography, chassis master) and what is per-organisation.
- Money: existing invoices, Mushak serials and the gap-free fiscal-year sequence assume DSCC as sole supplier; a payee split changes VAT/Mushak ownership — needs finance/legal input before design.
- Three conflicting fee models exist in docs and code (P4.1 stage fees, R4.1 print fees on invoices, R7.1 corrections); decide the final fee table before touching the engine.
- Real payment gateways are unwritten and untested (no sandbox credentials, provider docs missing, Rocket route unknown) — schedule risk for the "bKash/banks/EkPay" requirement.
- Quality baseline: e2e for R1–R5 was never run, reviewer sessions for P2.1/P3.2–P3.5/P5.1 are pending, `make ci` is not fully green on this host (`pre-commit`), disk I/O faults were reported earlier; run a clean baseline before changing the foundations.
- Keycloak: 30-day sessions cannot be limited to police; a second portal origin and mobile-or-email usernames need realm changes (user profile, authenticators, redirect URIs).
- Legal text and data are DRAFT/SAMPLE in places (card rules, wards 7/63/73, plate size, BIN, Tax), so acceptance depends on DSCC decisions listed in STATUS.md.
