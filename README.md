# DSCC E-Rickshaw Management System

Digital registration, revenue and zone-wise monitoring of battery-operated rickshaws (e-rickshaws) for **Dhaka South City Corporation (DSCC)**, built on the *Three-Wheeled Low-Speed Battery-Operated Rickshaw (E-Rickshaw) Operation Rules, 2026* (S.R.O. 384-Law/2026, amended by S.R.O. 392-Law/2026).

> Status (25 Dec 2026): **demo build, not for production**. **Revision X is complete (38 of 38 sub-phases), and so are X10 (hardening, demo data, deployment), X12 (three looks), X13 (secure plates, tested with the simulator only), X14, X16, X17 and X18 (the system test).** The final review (X11) is done: every stage of the gate has passed and the full browser suite passed twice in a row on 25 December. Text messages go through CloudXino. The mobile app is 7 of 17 parts built and being worked on. Left out for now: X15 (local AI) and the ride app. What is left before real use: [`TODO.md`](TODO.md) and [`docs/test/HUMAN_CHECKLIST.md`](docs/test/HUMAN_CHECKLIST.md).
>
> **Known open issue (6 Dec 2026):** the full backend suite passes in pieces and **fails when the apps run together** — 28 failures in `apps/person`, `apps/iam` and `apps/workflow`, every one of which passes in isolation. The cause is shared state leaking between the apps, and it is X9.1's first task to fix. The e2e suite is also thin (19 of its 30 spec files hold a single test). `make ci` and `make e2e` have never been run green by a human and remain the gate.

## What it does

| Area | Summary |
| --- | --- |
| **Public homepage** | A **static, government-portal site** (H1): nine pages in `homepage/`, **Bangla by default with an English switch**, the four registration cards and a "track your application" card, services, fees and rules, notices, FAQ, contact, address and a sign-in page. **No framework, no build step, no third-party host** — the fonts are bundled and the icons are inline SVG. The content is JSON, so an administrator edits a file; the configuration is generated when the container starts, so the same files serve `/` in development and `/erickshaw/` in production |
| Registration | Citizen account (email or mobile + code), buy the form, Form-1 in Bangla, fitness fee and police inspection booking, registration fee, DSCC verification, CRO decision, then issuance (number, plate in the DSCC or Gazette Form-3 design, card, Blue Book, QR) and a handover to the owner with a one-time code; online and counter applications follow the same flow |
| Police | Divisions routed by the garage's ward, inspection places and slots, bookings, inspection with a comparison against the manufacturer's data, countersign, Form-4, fitness renewal with reminders, dashboard and map |
| Manufacturers | Licensed manufacturers apply for models and quota and add chassis (by hand, Excel or ZIP); DSCC verifies and the CRO approves them before a citizen can pick the chassis |
| After registration | Owner data, vehicle (battery) and driver changes and ownership transfer (fee, then DSCC verification); yearly renewal from the second year; suspend, reinstate and cancel |
| Garages and charging stations | Garage, charging-point and parking registers on a map, capacity, solar and charging licence fields, optional block of a full garage (partly built: no photo upload, approval number or occupancy on screen) |
| Driver licence | Counter application, one officer approval, licence number and PDF. **Server only: no screen yet, no licence fee** (a driver identity card, with its screen, is separate) |
| Relationships | Registration No. ↔ Vehicle ↔ Owner (NID) ↔ Driver(s) ↔ Zone/Ward ↔ Garage, with full history |
| Compliance | 12-year registration, yearly fitness check + renewal fee, 5-vehicles-per-NID rule (warn or block) |
| Revenue | Fees from a configurable fee table, each with its payee (DSCC or Government treasury); eleven payment buttons (mock until real channels are connected), pay orders, receipts, Mushak-6.3, refunds decided by an administrator, reconciliation, counter day-close |
| Monitoring | 4 operating zones with colours and quotas; OSM map; "operating now" from field scans (GPS optional, later) |
| Administration | Keycloak SSO + MFA, organisation-scoped roles (DSCC, police, manufacturer) with a permission matrix and zone or police-division scopes, DSCC, Police and System settings screens, a notification matrix (email, in-app, SMS), audit log |
| **SMS (X8.2)** | The **real** CloudXino gateway (sms.cloudxino.com): every event that sends an e-mail also sends a short English text (≤ 60 characters). The one-time code at registration arrives by **SMS or e-mail**, as the citizen chooses. The outbox records every message with its status and its retries, a broken gateway tells the administrator at most once an hour, and the SMS log shows the phone in full and a code as "OTP (hidden)" |
| UX | Bangla/English switch, three themes (DSCC default, Light, Dark), responsive |

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | React 19 + TypeScript 5.9 + Vite 8 (Node 22), TanStack Query/Table, React Hook Form + Zod, react-i18next, Tailwind CSS + shadcn/ui, Leaflet, Apache ECharts |
| Backend | Python 3.14, Django 5.2 LTS, Django REST Framework, GeoDjango, drf-spectacular, Celery |
| Auth | Keycloak 26 (OIDC, Authorization Code + PKCE) |
| Data | PostgreSQL 16 + PostGIS 3, Redis 7, MinIO (S3 API) |
| Infra | Docker Compose, Nginx, Mailpit (dev mail); `make ci` is the quality gate (no GitHub Actions in Revision X) |

Exact versions are pinned in `backend/requirements/*.txt` and `frontend/package-lock.json` during Phase 0.1.

## Deploy (production-style, Docker Compose only)

The whole system runs from `docker-compose.prod.yml` with one command, on a server that has only Docker: `cp .env.prod.example .env.prod`, fill it, then `docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build`. It migrates, seeds the masters, creates the first administrator, configures Keycloak and publishes one port. **How to zip, `scp`, use an SSH tunnel, unzip and deploy: [`DEPLOY.md`](DEPLOY.md)**; upgrading a system from before Revision W (new variables, new nightly jobs, what a person must set up): **`DEPLOY.md` §12**. How each feature works for users: [`MANUALS.md`](MANUALS.md).

## Quick start (development)

```bash
git clone <repo-url> dscc-erickshaw && cd dscc-erickshaw
cp .env.example .env                 # defaults work for local dev
infra/scripts/gen-secrets.sh         # optional: prints fresh random secrets to paste into .env
make config                          # validate docker-compose.yml
make up                              # starts infra, plus backend/worker/beat when COMPOSE_PROFILES includes "backend"
make migrate                         # apply migrations (needs the backend profile)
make seed-dev-users                  # dev users in Keycloak + Django (see "Signing in (development)")
make createsuperuser                 # optional: email-based Django admin user -> http://localhost:8090/admin/
make smoke                           # prove the stack works (API docs: http://localhost:8090/api/docs/)
# Later phases:
make seed                            # masters: regulatory rules + working calendar so far (zones, wards, fees, roles come with P1.2–P1.4); safe to repeat
make demo-seed                       # DEV/DEMO ONLY (X10.4): the full demonstration data set (needs DEMO_STAFF_PASSWORD and SUPER_ADMIN_PASSWORD in .env); safe to repeat
make seed-starter                    # DEV ONLY (X9.2): the starter demo data (about 20 vehicles in different states, 10 drivers, 2 makers, a committee, 4 cases); safe to repeat; needs `make seed` and an administrator first
```

`COMPOSE_PROFILES` in `.env` selects the app services: `backend` (P0.2, backend + worker + beat), `frontend` (P0.3), or `app` for all; the default `.env.example` value is `backend`. Backend code is bind-mounted, so edits reload without rebuilding (rebuild with `docker compose build backend` after changing requirements).

The whole system is deployed from `docker-compose.yml`. The first `make up` **builds MinIO from source** (MinIO no longer publishes images; see ADR-001) and takes roughly 15–20 minutes; later starts reuse the image. Keycloak needs about 2–3 minutes to become healthy on a cold start.

### Signing in (development, P0.4)

`make up` also starts the one-shot `keycloak-config` service (SMTP from `EMAIL_MODE`, the `backend-admin` secret, redirect URIs). Then `make migrate && make seed-dev-users` creates:

| User | Portal | How it signs in |
| --- | --- | --- |
| `admin@dscc.local` (Django superuser), `officer@dscc.local` | `/officer/`, `/field/` | password = `DEV_SEED_PASSWORD` from `.env`, then **TOTP**: (app roles: `admin@` = `super_admin`, `officer@` = `officer` for the head office; other dev users include `police@`, `police.admin@`, `inspector@`, `traffic@`, `manufacturer.admin@` and the DSCC work roles, see `seed_dev_users`) at the first login Keycloak shows a QR code; scan it with an authenticator app (Google Authenticator, Aegis, FreeOTP) and enter the code |
| `e2e.officer@dscc.local` | `/officer/` | same password, **no TOTP** (realm role `mfa-exempt-e2e`: dev/test only; used by `make e2e`); app role `dscc_admin` |
| `e2e.police@dscc.local` | `/officer/` | as above, **no TOTP**; the Police side of the browser tests (X11); app role `police_admin` |
| `operator@dscc.local` | `/officer/` | same password and TOTP; app role `operator` limited to the head office |
| `citizen@example.com` or anyone who registers at `/citizen/` | `/citizen/` | email address, then a **6-digit code sent by email** (no password). In dev, open Mailpit at http://localhost:8025 |

Keycloak admin console: http://localhost:8081 (bootstrap admin from `.env`). After five wrong passwords an account is locked for 15 minutes.

**Reports (P5.1):** `make migrate` creates the views; `make refresh-kpis` refreshes the daily KPI view now (it also refreshes every 15 minutes through beat). `docker compose exec backend python manage.py kpi_benchmark --vehicles 10000 --scans 100000` times the report queries on synthetic data in a scratch database.

**Super administrator (W1.1, ADR-W-025):** `SUPER_ADMIN_EMAIL` (default `admin@dscc.local`) is the designated account: after every `migrate` and `docker compose up` it is repaired (active, DSCC staff, `super_admin` role with no end date) and it cannot be disabled from the API. Set `SUPER_ADMIN_PASSWORD` (12+ characters) too and `docker compose up` (the one-shot `seed-admins`) creates the Keycloak user with a temporary password (an existing account keeps its own, unless `DEMO_KEEP_PASSWORDS=true`; ADR-X97); without a password only the database side is repaired. `DSCC_ADMIN_*` and `POLICE_ADMIN_*` make the DSCC and police administrators the same way. The password is never printed. The super admin can do everything, and acts as a manufacturer or a citizen from a picker in the Manufacturer and Citizen portals (audited).

**Seeded administrators:** `docker compose up` runs the one-shot `seed-admins` (migrations, masters, then `seed_admins`): the emails in `SEED_ADMIN_EMAILS` (default `shiblyahmed28@gmail.com`, `sis.sumon@gmail.com`) become `dscc_admin` users (every DSCC permission, all zones, plus the DSCC work roles `cro`, `officer`, `data_entry_operator`, `finance_officer`; X10.1 merged the Reviewer into `officer`). Keycloak emails them a link to set a password and TOTP (Mailpit in dev). `make seed-admins` repeats it.

**Nightly jobs (beat, Asia/Dhaka):** 01:00–02:45 annual cycles, renewal reminders and status, fitness expiry and end of economic life (P4.1); 03:00 fitness-renewal reminders 60/30/7 days before the fitness certificate ends (W6.3); 07:00 the 30-working-day decision clock (W5.1); 07:30 the registration-fee reminder and automatic cancel, when the DSCC settings turn them on (W7.1); every 15 minutes booking reminders, stalled payments, payment polling and notifications. Restart `worker` and `beat` after pulling a release that adds a job. **Dues and renewals (P4.1):** `make seed` is enough. `make simulate-days DAYS=400` runs them for the next 400 days on the dev DB (writes future-dated invoices and sends reminder mail: use `EMAIL_MODE=mailpit`).

**Notifications (P3.6):** `make seed` loads default templates and rules (`seed_templates`, `--reset` restores them); edit them in Settings → Notifications. Restart `worker` and `beat` after a code change. Gmail is capped by `EMAIL_MAX_PER_MINUTE` / `EMAIL_MAX_PER_DAY` in `.env` (the day cap does not apply to Mailpit). Dev and e2e must run with `EMAIL_MODE=mailpit`: with gmail, every event email is really sent.

**Gmail instead of Mailpit:** set `EMAIL_MODE=gmail` plus the app password in `.env`, then run `make kc-config` (Keycloak) and restart the backend (Django); `make mail-test TO=you@example.com` checks Django's side. Switch back with `EMAIL_MODE=mailpit` and `make kc-config`. `make e2e` and `make smoke` expect Keycloak on **Mailpit**.

`make e2e` runs Playwright in Docker on the stack's own network. The browser must reach Keycloak at `http://localhost:8081` (the token issuer), so `infra/e2e/forward.mjs` passes the localhost ports on to the services.

### Frontend (React shell, P0.3)

With `frontend` in `COMPOSE_PROFILES`, `make up` also starts the Vite dev server behind Nginx on **http://localhost:8080** (citizen) and **http://localhost:8090** (officer) (hot reload works through port 8080):

| URL | App |
| --- | --- |
| `/officer/` (also `/`) | Officer Portal (sidebar, language and theme switches) |
| `/citizen/` · `/field/` · `/q/<token>` | Citizen portal · field PWA · QR link (asks for a staff sign-in; the public verify page is retired) |

Source is bind-mounted; `node_modules` lives in a Docker volume. After changing `package.json` run `docker compose exec frontend npm install`. Other scripts: `docker compose exec frontend npm run typecheck|build|coverage`.

### Using Gmail for email

Email defaults to Mailpit (`EMAIL_MODE=mailpit`, nothing leaves your machine). To send real mail (ADR-013):

1. Use a dedicated project Gmail/Workspace account, not a personal one.
2. Turn on 2-Step Verification, then Google Account → Security → **App passwords** → create `DSCC E-Rickshaw`.
3. Edit `.env` yourself: `EMAIL_MODE=gmail`, `EMAIL_HOST_USER=<gmail address>`, `EMAIL_HOST_PASSWORD=<16-char app password>`, `DEFAULT_FROM_EMAIL="DSCC E-Rickshaw <gmail address>"`. Never paste the password into a chat or commit it.
4. Run `make mail-test TO=you@example.com` and check the inbox.

Gmail limits daily sending (roughly 500 recipients/day on free Gmail); fine for the demo, revisit before go-live.

The addresses below use the **default** ports. Every published port is set in `.env` (block "Ports"
in `.env.example`: `CITIZEN_PORT`, `OFFICER_PORT`, `KEYCLOAK_HOST_PORT`, `NIDMOCK_PORT`,
`MAILPIT_UI_PORT`, `MINIO_CONSOLE_PORT`, `MINIO_API_PORT`, `DB_HOST_PORT`). To change one, edit it,
then `make down && make up` (Keycloak's redirects follow, and the active addresses are printed;
`make ports` prints them again and warns about an address line in `.env` that still names the old
port). `make e2e-ports` runs the browser tests on other ports and puts the stack back.

| URL (local, default ports) | What |
| --- | --- |
| http://localhost:8090/officer/ | Officer Portal (officer port, `OFFICER_PORT`) |
| http://localhost:8080/citizen/ | Citizen Portal (citizen port, `CITIZEN_PORT`) |
| http://localhost:8090/field/ | Field app (PWA, officer port) |
| http://localhost:8090/q/<token> | QR link (officer port; asks for the login) |
| http://localhost:8080/api/docs/ | OpenAPI docs (both ports reach the API) |
| http://localhost:8081/ | Keycloak admin console |
| http://localhost:8030/ | Mock NID portal (dev/demo, synthetic data; `NIDMOCK_PORT`; own login, `make nidmock-admin`) |
| http://localhost:8025/ | Mailpit (catches all outgoing email in dev, incl. login OTP codes) |
| http://localhost:9001/ | MinIO console |
| http://localhost:9002/ | MinIO S3 API (app uses `minio:9000` inside the network) |
| 127.0.0.1:5433 | PostgreSQL (localhost only) |

All published ports bind to `BIND_HOST` (default `127.0.0.1`). Mailpit shows login codes and the dev passwords in `.env.example` are guessable, so do not set `BIND_HOST=0.0.0.0` on an untrusted network without changing them.

## Common commands

| Command | Does |
| --- | --- |
| `make up` / `make down` | Start / stop the stack |
| `make logs s=backend` | Tail a service |
| `make shell` | Django shell_plus |
| `make migrate` / `make makemigrations` | Database migrations |
| `make test` | Backend + frontend unit tests |
| `make test-be` / `make test-fe` / `make e2e` | One suite (`test-be` runs in parallel on every CPU thread, `PYTEST_WORKERS=0` for one at a time; `e2e` runs Playwright in Docker against Nginx, one spec at a time) |
| Full speed | `make ci`, `make test-be`, `make test-fe` and `make e2e` hold the CPU's performance mode while they run when on mains power (`infra/scripts/full-speed.sh`; `FULL_SPEED=0` turns it off); your previous power mode comes back. The browser tests need one dev-only setting: [`frontend/e2e/README.md`](frontend/e2e/README.md) |
| `make lint` | ruff, mypy, eslint, tsc, prettier --check |
| `make ci` | **The local quality gate:** stack healthy → hygiene (pre-commit, gitleaks, Compose validation) → lint → migration check → backend tests (coverage ≥ 80%) → frontend tests (`src/shared` ≥ 60%) → production build. Run it before every commit; the stack must be up (`make up`) |
| `make wait-healthy`, `make hygiene`, `make lint-be`/`lint-fe`, `make check-migrations`, `make test-be-ci`/`test-fe-ci`, `make build-fe`, `make compose-check` | The individual `make ci` stages |
| `make build-images`, `make audit` | Build the backend/frontend/Keycloak images; dependency audit (report only until P7.1) |
| `make fmt` | Auto-format both sides |
| `make api-types` | Regenerate `frontend/src/shared/api/schema.d.ts` from OpenAPI |
| `make seed` | Load masters (rules, settings defaults, calendar, fees, geography, roles, sample fleet masters); safe to repeat. `make seed-demo` returns with W12.1 |
| `make setup-dev` | One-time: installs `pre-commit` into the git-ignored `.tools/` venv and its git hook (`make hygiene` and `make ci` need it; works where `pip install` is blocked by PEP 668) |
| `docker compose exec backend python manage.py import_areas --file <xlsx\|csv> [--dry-run] [--skip-invalid]` | Load an area list (the Settings → Areas template); copy the file into the container first (`docker compose cp`). Reports rows, creates, updates and every skipped row with the reason |
| `make kc-config` / `make kc-export` | Re-apply env-dependent Keycloak settings / export the realm for diffing |
| `make up-demo` / `make demo-seed` | Dev/demo only (X10.4): start the stack with the demo data set, or load it on a running stack (`SCALE=0.2` for a small one). `docker compose --profile demo up` does the same; without the `demo` profile no demo data is made. The list of demo logins, registration numbers, QR links and sale codes is written to `backups/demo-sheet.md` (git-ignored; no passwords) |
| `make seed-starter` | Dev only (X9.2): the starter data set through the real workflow (`seed_starter`): ~20 vehicles at different steps, 10 drivers with licences (one learner), 2 makers with models and chassis (two sold with codes, written to the git-ignored `backend/starter_sale_codes.local.txt`), a committee and 4 cases (two fines paid). Idempotent; refuses outside `DEBUG` + `PAYMENT_MODE=mock`. Opt-in compose service: `docker compose --profile starter run --rm seed-starter` |
| `make seed-dev-users` | Dev users in Keycloak and Django (`DJANGO_DEBUG=true` only) |
| `make purge-demo` | Dev only: delete all demo data (people, vehicles, applications, invoices, files, audit), keep masters; asks first (R0.1). W0.1: also removes every garage and the SAMPLE manufacturers, models and chassis, and restarts all number series; run `make seed` afterwards |
| `make simulate-application` | Dev only (W5.1, `PAYMENT_MODE=mock`): files one synthetic counter application and walks it through every status to COLLECTED (the handover is recorded without a code), printing each; `PAUSE=2` waits between steps so the tracker can be watched. Needs a DSCC administrator (`make seed-dev-users`) and the W5.1 policy (`seed_policies`). Writes to the dev database |
| `make simulate-committee` | Dev only (X3.4, `PAYMENT_MODE=mock`): one synthetic model-approval application put into a committee document round, for trying the committee screens before the manufacturer flow exists (X5.2). Form the committee under Administration → Committees. Writes to the dev database |
| `make simulate-days DAYS=340` | Dev only: runs the nightly compliance jobs for the next days (cycles, reminders, expiry). Writes future-dated events to the dev database |
| `make backup` | `pg_dump` to `./backups/` |

## Repository settings (GitHub, one-time, by the repository owner)

Work is committed directly to `master` (no branches or pull requests), so the only protection needed is against accidents. In GitHub: **Settings → Branches → Add branch ruleset** (or **Add classic branch protection rule**), target branch `master`:

1. Enable **Restrict deletions** (block deleting `master`).
2. Enable **Block force pushes** (no history rewriting).
3. Leave **Require a pull request before merging** and **Require status checks** *off* for now.
4. Under **Settings → General**, make sure the default branch is `master`.

Checks run locally with `make ci` before each commit. Revision X has no GitHub Actions (`docs/REVISION_X.md` §2), so "Require status checks" stays off.

## Configuration

All configuration comes from environment variables (`.env`). Key groups:

| Prefix | Examples |
| --- | --- |
| `DJANGO_` | `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_SETTINGS_MODULE` |
| `ALLOW_PURGE` | dev only, default off; `make purge-demo` sets it for one run so `purge_demo_data` may delete demo data (also needs `DJANGO_DEBUG=true`) |
| `POSTGRES_` | `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST` |
| `COMPOSE_` / `BIND_HOST` | `COMPOSE_PROJECT_NAME`, `COMPOSE_PROFILES` (`backend,frontend`), `BIND_HOST` (published-port interface; default `127.0.0.1`, set `0.0.0.0` only for LAN/phone testing) |
| `KEYCLOAK_VERSION` / `EMAIL_OTP_PROVIDER_VERSION` / `PUBLIC_BASE_URL` / `KEYCLOAK_AUTOPROVISION_STAFF` / `DEV_SEED_PASSWORD` | Keycloak image pins (provider suffix `-KC<version>` must equal the Keycloak version), public base URL, **dev-only** staff auto-provisioning (must be `false` in production), dev seed password |
| `KC_` | `KC_DB_NAME`, `KC_DB_USER`, `KC_DB_PASSWORD`, `KC_BOOTSTRAP_ADMIN_USERNAME`, `KC_BOOTSTRAP_ADMIN_PASSWORD` |
| `KEYCLOAK_` | `KEYCLOAK_URL`, `KEYCLOAK_PUBLIC_URL`, `KEYCLOAK_REALM`, `KEYCLOAK_OFFICER_CLIENT_ID`, `KEYCLOAK_CITIZEN_CLIENT_ID`, `KEYCLOAK_FIELD_CLIENT_ID`, `KEYCLOAK_ADMIN_CLIENT_ID`, `KEYCLOAK_ADMIN_CLIENT_SECRET`, `KEYCLOAK_EXTRA_ISSUERS` (development only: extra token issuers for a phone over Wi-Fi, comma separated; production refuses it) |
| `PII_` | `PII_ENCRYPTION_KEY` (base64 of 32 bytes, AES-256-GCM), `PII_HASH_PEPPER` (HMAC for NID search), optional `PII_KEY_ID` (default 1) and `PII_OLD_KEYS` (`id:base64,…` for rotation). Generate with `infra/scripts/gen-secrets.sh`; **back them up**: lost keys mean stored NIDs cannot be read. Production refuses to start without the first two |
| After updating (X2.5) | run `seed_settings`, `seed_permissions` and `seed_roles --add-missing` once (the `city` settings group, the permission `settings.dscc.city` for the DSCC admin). The defaults are today's DSCC values, so nothing changes until an administrator edits Settings → City identity. Notification texts already saved keep their old words; `seed_templates --reset` restores the defaults (it also resets edited texts). |
| After updating (X2.3) | run `seed_permissions` and `seed_roles --add-missing` once: the `officer` role gets `page.revenue`, `payment.record_counter` and `payment.record_dscc` (it starts counter applications and now takes their payments from the application screen). Without it an existing server's officers see no payment panel; a custom role is not changed (give it those permissions in Administration). Since X2.3 a receipt number on a transfer or duplicate request marks the invoice paid only for a user who holds `payment.record_counter` and the payee's permission (ADR-X26). | — |
| After updating (X3.4) | run `migrate`, then `seed_permissions`, `seed_roles --add-missing`, `seed_settings` and `seed_templates` (the one-shot `seed` does it on a server) | — |
| After updating (X4.1) | run `migrate`, then `seed_permissions`, `seed_settings` and `seed_templates`, and restart `worker` and `beat` (a daily fine-reminder job). Police settings → Traffic enforcement has the new fine settings; the defaults keep the owner as payer and block nothing. | — |
| After updating (X4.2) | run `migrate`, then `seed_permissions`, `seed_roles --add-missing` (the new `accident.manage`) and `seed_templates` (the involved-driver notice), and restart `worker` and `beat`. Existing accidents keep their vehicle and get the new statuses. | — |
| After updating (W6 and W7) | run `migrate` (police 0001–0002, compliance 0005, workflow 0014–0016, fleet 0016, iam 0012), `seed_permissions`, `seed_roles --add-missing` (new: `page.police_bookings`, `booking.manage`, `slot.manage`, `division.manage`, `page.police_dashboard`, `application.change_garage`, `registration.handover`), `seed_policies` (adds the FITNESS_RENEWAL chain and the `HANDED_OVER` gate), `seed_settings`, `seed_police` (four divisions, a place each, the ward map marked "to review"), then restart `worker` and `beat`. Police setup is done in the Officer portal by a `police_admin` (ward map, places with latitude and longitude, slots). `docs/reports/audit-phase-W6.md` and `-W7.md` list what was checked | — |
| After updating (W3.1) | run `seed_permissions` and `seed_roles --add-missing` once: the new permissions `payment.record_dscc` (DSCC operators) and `payment.record_police` (police operators) are needed to record counter, bank-slip and pay-order payments; without them recording answers 403. `seed_fees` adds the payees and the channel buttons. |
| Application lifecycle (W5.1) | after pulling run `migrate` (workflow 0008/0009, reports 0003), `seed_settings`, `seed_policies` (the NEW_REGISTRATION chain replaces the old NEW policy, kept as an older version) and `seed_roles --add-missing` (`collection_desk` acts on the collection task); restart `worker` and `beat` for the daily `workflow.decision_clock` job | — |
| Chassis review (W4.2) | after pulling run `migrate`, `seed_permissions` and `seed_roles --add-missing` so the verification officer and CRO get the two review permissions | — |
| Manufacturer portal demo (W4.1) | `docker compose exec backend python manage.py seed_fleet_masters` gives the sample manufacturers a licence and an organisation (the dev `manufacturer.admin@dscc.local` belongs to Sample Motors); `docker compose exec backend python manage.py make_manufacturer_sample --manufacturer "Sample Motors" --out /tmp/mfr` writes `chassis_list.xlsx` and `chassis_images.zip` (10 chassis, five pictures each) to import on the portal. |
| Reconciliation demo (W3.2) | `make mock-statement CHANNEL=bkash DATE=$(date +%F) > /tmp/s.csv` makes a mock statement (two deliberate exceptions) from the payments of that day; upload it on the Reconciliation page. |
| `COUNTER_ACCOUNTS_ENABLED` | `true` (default): a counter application gives its owner a citizen account and a set-password link (W2.1). The code limits (6 digits, 5 min, 5 tries, 60 s resend, 5 an hour per contact and per address) are the `OTP_*` Django settings. |
| `SIGNUP_MAX_PER_IP_PER_HOUR` | **Local development only** (default `60`): sign-up, code and set-password requests per client address per hour. Set `300` in your `.env` to run `make e2e` more than once an hour. Production ignores it and stays at 60. |
| `OTP_MAX_PER_IP_PER_HOUR` | **Local development only** (default `5`): codes per client address per hour. Set `200` in your `.env` to run `make e2e`. Production ignores it and stays at 5. |
| `API_RATE_USER`, `API_RATE_ANON`, `API_RATE_HOMEPAGE`, `CITIZEN_STEP_RATE` | API throttles (X1.1, ADR-X16): per signed-in user (`600/min`), per address for anonymous calls (`60/min`), per address for the public homepage and its pictures (`600/min`, X10.8), and per citizen on Form-1 steps, submit and wizard lookups (`60/min`). A refusal is the neutral 429 `throttled`; health checks are exempt |
| `CITIZEN_NID_TRY_RATE` | Citizen Form-1 steps that send a driver's NID (`20/hour`, per citizen; ADR-X17). Compose passes this and the three rates above to the app containers |
| `CHASSIS_LOOKUP_RATE` | A citizen's chassis number + sale code check (`10/min`, per user and per IP address; X2.2). Every try counts, right or wrong |
| `CITIZEN_PORT`, `OFFICER_PORT`, `CITIZEN_BASE_URL`, `OFFICER_BASE_URL` | Two portal origins (W1.3): the citizen portal on 8080, the officer portal on 8090 by default. Portal links in emails and SMS use the matching base URL; empty = `PUBLIC_BASE_URL` (one origin). QR links use the officer one. Keycloak clients allow only their own origin (`make up` re-runs `keycloak-config`). |
| `PUBLIC_BASE_URL` / QR | The QR on a plate or card encodes `OFFICER_BASE_URL/q/<token>` (`PUBLIC_BASE_URL` when unset), an opaque login-only link (R2.2). For a phone scan on the LAN set `PUBLIC_BASE_URL=http://<LAN-IP>:8080` with `BIND_HOST=0.0.0.0`. (`QR_SIGNING_PRIVATE_KEY` was retired in W0.2; remove it from your `.env`.) |
| `MINIO_` | `MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD` (MinIO admin; the app uses the limited `S3_*` user) |
| `S3_` | `S3_ENDPOINT`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`; `S3_TEST_BUCKET` (development and QA only: a second bucket for the automated tests; empty on a server) |
| `TAG_` | `TAG_KEYS_FILE` (path of the chip master-keys secrets file, empty = no keys; never in git), `TAG_SIMULATOR_ENABLED` (`true` in development, `false` on a system in use) and `TAG_ALLOW_SIMULATOR` (production refuses the simulator unless this is `true`: the demonstration VM only). See `DEPLOY.md` and `docs/SECURITY.md` (X13) |
| `PAYMENT_` | `PAYMENT_MODE=mock|live` (default `mock`: every online channel button opens the built-in mock checkout with Success / Fail / Cancel / Delay; `live` offers only channels with `PAYMENT_<CHANNEL>_ENABLED=true` and credentials), `PAYMENT_BKASH_*`, `PAYMENT_NAGAD_*`, `PAYMENT_SSLCOMMERZ_*`, `PAYMENT_ROCKET_*`, `PAYMENT_CALLBACK_ALLOWED_IPS` (names in `.env.example`; see `docs/integrations/PAYMENTS.md`) |
| `EMAIL_` | `EMAIL_MODE=mailpit\|gmail`, `MAILPIT_SMTP_HOST`, `MAILPIT_SMTP_PORT`, `EMAIL_HOST=smtp.gmail.com`, `EMAIL_PORT=587`, `EMAIL_USE_TLS=true`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` (Gmail **app password**), `DEFAULT_FROM_EMAIL` |
| `SMS_` | **X8.2** — the real gateway: `SMS_PROVIDER=mock` \| `cloudxino` (sms.cloudxino.com; `bulksmsbd` is still a stub), `SMS_API_KEY` and `SMS_API_SECRET` (**typed into the local `.env` by the human, never in the code, the logs or the chat**; sent in headers, so never in a URL or an access log), `SMS_API_URL` (has a default), `SMS_SENDER_ID` (empty: the account's default sender id), `SMS_TIMEOUT_SECONDS`, `SMS_MAX_CHARS=60` (the limit of a short English text), `SMS_PHONE_FORMAT=LOCAL\|E164`, `SMS_SENDER_PREFIX` (default `DSCC: `), `SMS_RETRY_MAX`, `SMS_LOW_CREDIT_ALERT_EMAIL` (who is told when the gateway refuses), `SMS_OUTBOX_RETENTION_DAYS=14` (the mock outbox's rows). The start-up **fails** on a half-configured gateway. A text message is **always English** and carries **no link**; every event that sends an e-mail sends one too, except a recipient who is told for information only. The one-time code at registration arrives by **SMS or e-mail**, as the citizen chooses. The **SMS log** (Settings → SMS log, `notification.sms_log_view`) shows the phone in full and a code as "OTP (hidden)"; `make sms-test PHONE=01XXXXXXXXX` sends one test text and prints the gateway's answer. `make sms-preflight` checks the setup without sending anything, and `SMS_ONLY_TO` limits a live test to the listed numbers ([checklist](docs/SMS_TEST_CHECKLIST.md)). With the mock provider every text is listed on the officer page `/dev/sms-outbox` and mailed to Mailpit as "SMS to +880…". Which events send which channel to whom: Settings → Notification matrix (W2.2). |
| `TRUSTED_PROXY_COUNT`, `PUBLIC_BASE_PATH` | X10.6 production: how many reverse proxies stand in front of the API (1; 2 behind your own proxy), and the path the whole site lives under (empty = the root; compiled into the web apps). See `docs/DEPLOY_VM_GUIDE.md` |
| `NID_VERIFY_MODE` | `off` \| `manual` (default: needs a verified NID copy) \| `api` (mock service until P9.2); `NID_MOCK_DELAY_SECONDS` (default 0.3) |
| `OSRM_URL`, `API_RATE_RIDE_FARE` | RD1.1 DSCC Ride: the address of our own routing server (Compose profile `ride`, after `make osrm-prepare`: about 300 MB to download, 2 GB of disk, 4 GB of RAM; empty = distances are estimated) and the throttle of the public fare box per address (`20/min`) |
| `RIDE_JWT_SIGNING_KEY` | RD1.2 DSCC Ride: signs the app's own tokens. A secret of 32 characters or more, required in production even while the module is off (`infra/scripts/gen-secrets.sh` makes one); development derives one from the Django key. See `docs/SECURITY.md` |
| `RIDE_RT_WORKERS`, `FCM_ENABLED`, `FCM_CREDENTIALS_FILE`, `FCM_CREDENTIALS_HOST_FILE` | RD1.3 DSCC Ride: processes of the web socket service (2), and the optional push through Firebase (off) |
| `HUB_ENABLED`, `HUB_URL`, `HUB_API_KEY`, `NATIONAL_NID_PEPPER`, `HUB_FAIL_MODE`, `HUB_TIMEOUT_SECONDS`, `NIDMOCK_HUB_CITY_KEYS` | X2.6 national NID hub: per-NID counts of other city corporations by NID hash only. Dev: on, the mock hub inside `nidmock` (`make nidmock-seed`); production default off. `NATIONAL_NID_PEPPER` is a secret shared by every city and must differ from `PII_HASH_PEPPER`; `HUB_FAIL_MODE` ALLOW (default) or BLOCK. See `DEPLOY.md` §16 |
| `NID_VERIFY_PROVIDER`, `NIDMOCK_URL`, `NIDMOCK_API_KEY`, `NIDMOCK_DB_PASSWORD` | R3.3 "Verify NID": `mock` (default) calls the mock NID portal in `nidmock/` (synthetic data only, dev/demo, `make nidmock-up`), `off` switches the check off. The API key and DB password have development defaults; change them for anything shared |

Never commit `.env`. Secrets in production come from the server's secret store.

## Documentation map

| File | Read it when |
| --- | --- |
| [`AGENTS.md`](AGENTS.md) | You are an AI coding agent (any vendor): rules, workflow, definition of done |
| [`DEPLOY.md`](DEPLOY.md) | You deploy the system on a server (zip, scp, SSH tunnel, Docker Compose) |
| [`MANUALS.md`](MANUALS.md) | You want to know how each feature works for its users |
| [`CLAUDE.md`](CLAUDE.md) | You are Claude Code (imports AGENTS.md; the repository's skills `/subphase`, `/phase-done`, `/audit-phase`) |
| [`docs/REVISION_X.md`](docs/REVISION_X.md) | The current plan and rules; it wins over everything older |
| [`docs/REVISION_W.md`](docs/REVISION_W.md) | The Revision W workflow: lifecycle, roles, payments and settings, where Revision X does not change them |
| [`docs/reports/`](docs/reports) | Phase audit reports (`audit-phase-W1.md` … `W8.md`), the check of W8.1–W11.1 and the system inventory |
| [`docs/prompts/X_PLAYBOOK.md`](docs/prompts/X_PLAYBOOK.md) | You are the human driving Claude Code: what to type at every step (Revision X) |
| [`TODO.md`](TODO.md) | Picking the next task; tracking progress |
| [`STATUS.md`](STATUS.md) | Where the project stands now: last done, next sub-phase, blockers |
| [`DATABASE.md`](DATABASE.md) | Touching models, migrations, queries |
| [`docs/WORKPLAN.md`](docs/WORKPLAN.md) | Phases, sub-phases, dependencies, per-task workflow |
| [`docs/PROJECT_STRUCTURE.md`](docs/PROJECT_STRUCTURE.md) | Where a file belongs |
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | System design, auth flow, integrations |
| [`docs/BUSINESS_RULES.md`](docs/BUSINESS_RULES.md) | Gazette rules, state machines, KPI definitions |
| [`docs/RBAC.md`](docs/RBAC.md) | Roles, permissions, scopes, approval chains |
| [`docs/API.md`](docs/API.md) | Endpoint conventions and catalogue |
| [`docs/UI_GUIDE.md`](docs/UI_GUIDE.md) | Themes, i18n, page map, components |
| [`docs/SECURITY.md`](docs/SECURITY.md) | PII, auth, hardening checklist |
| [`docs/TESTING.md`](docs/TESTING.md) | Test strategy and verification steps |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | Architecture decision records |
| [`docs/GLOSSARY.md`](docs/GLOSSARY.md) | Bangla/English terms used in UI and code |
| [`CHANGELOG.md`](CHANGELOG.md) | What changed, per sub-phase |

## Legal basis

- Bangladesh Gazette, S.R.O. 384-Law/2026, 29 Oct 2026 — *Three-Wheeled Low-Speed Battery-Operated Rickshaw (E-Rickshaw) Operation Rules, 2026*. The Bangla text prevails (Rule 20).
- S.R.O. 392-Law/2026, notified 1 Nov 2026 — registration validity 12 years (Rule 4(5)); minimum age 18 wording.

Every regulated value (fees, limits, durations) lives in the `core_regulatory_rule` and `finance_fee_type` tables with its Gazette reference, never in code.

## Third-party fonts

PDFs embed Noto Sans Bengali (Regular, Bold) from `backend/static/fonts/`, licensed under the SIL Open Font License 1.1 (text in `backend/static/fonts/NOTO-LICENCE.txt`). New runtime dependency: `weasyprint` (PDF rendering); `pypdf` is for tests only.

## Licence

Proprietary demo for DSCC evaluation. Set the copyright holder and licence terms before any handover.

### Seeding rules and the working calendar (P1.1)

`make seed` runs `seed_rules` (the 22 regulatory rule codes, `backend/apps/core/fixtures/regulatory_rules.json`) and `seed_calendar` for the current year. Both are idempotent: a second run reports `0 created, 0 updated`.

**Official holidays:** `fixtures/holidays_2026.json` holds only the fixed national days (21 Feb, 26 Mar, 14 Apr, 1 May, 16 Dec, 25 Dec), each marked `verify`; the command lists them after every run. Eid, Buddha Purnima, Durga Puja and other moveable holidays are not guessed. To load the official list, copy the format of that file (`year` and an `entries` list of `date`, `note_bn`, `note_en`, `verify`) into a new file under `backend/` and run `docker compose exec backend python manage.py seed_calendar --year 2027 --file /app/holidays_2027.json`; until P1.4 adds the admin page this is how the notification is applied. Weekends (Friday and Saturday) need no rows.

### Geography: sample data and official boundaries (P1.3)

`make seed` runs `seed_geo`: 4 operating zones, 75 schematic wards, 5 administrative zones, and a few routes, restricted roads and slow areas. **All of it is SAMPLE** (names, colours, shapes): it is marked in the data (`boundary_source`) and shown with a "নমুনা" badge. Replace it with DSCC's official data:

```bash
# ward boundaries from a GeoJSON FeatureCollection (matched by ward number, ids are kept)
docker compose exec backend python manage.py import_wards --file /app/wards.geojson --number-field WARD_NO --name-en-field NAME --source OFFICIAL   # or OSM
# administrative zones from JSON {"zones": [{"number", "name_bn", "name_en"}]}
docker compose exec backend python manage.py import_admin_zones --file /app/admin_zones.json --source OFFICIAL
```
Zone colours, names and quotas are edited in **Settings → Geography** (a colour must keep white text at 4.5:1; a quota change needs the approval reference). Zone boundaries are derived from their wards. The DSCC bounding box is `GEO_DSCC_BBOX` (`min_lon,min_lat,max_lon,max_lat`, default `90.33,23.65,90.53,23.80`); geometries outside it are refused. The map uses the public OpenStreetMap tile server in development; set `VITE_MAP_TILE_URL` for production (the public server is for development only, ADR-012). The Map view (`/map`) uses `leaflet.markercluster` and `leaflet.heat`.

### Managing rules, fees and the calendar (P1.4)

Sign in to the Officer Portal and open **Settings & rules** (`http://localhost:8090/officer/settings`). **Rules** (regulated values), **Fees** (Schedule II and DSCC fees) and the **NID-limit** card change *from a date you choose*: the version in effect is closed and a new one starts, so history is kept. Each change needs a Gazette/approval reference and a reason, shows a preview of what will change, and is recorded in the audit log. A version that started today can be changed from tomorrow; only a super administrator can change the past. The **Working calendar** marks holidays and special working days (past dates are locked) and imports a CSV (`date,is_working_day,note_bn,note_en`; nothing is saved until every line is valid). The four fees DSCC has not decided (duplicate plate, duplicate Blue Book, transfer, late renewal) are inactive until you set an amount and activate them. Developers read amounts only through `apps.finance.fees.get_fee()` and rules through `apps.core.rules`.
