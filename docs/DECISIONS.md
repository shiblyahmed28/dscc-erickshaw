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
| ADR-007 | NID protection (encrypt + hash + last4) | Accepted |
| ADR-008 | Adapters with mock defaults for all external systems | Accepted |
| ADR-009 | Annual renewal cycle within 12-year registration | Accepted |
| ADR-010 | "Operating now" = observed scans until GPS | Accepted |
| ADR-011 | snake_case JSON and generated TS types | Accepted |
| ADR-012 | Leaflet + OSM; self-hosted tiles for production | Accepted |
| ADR-013 | Citizen login by email one-time code; mail sent through Gmail SMTP | Accepted |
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
