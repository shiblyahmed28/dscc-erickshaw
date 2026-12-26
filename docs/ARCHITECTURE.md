# ARCHITECTURE.md

> **Revision W (2026-11-25):** the system gains an organisation axis (DSCC, Police, Treasury, Manufacturer, Citizen) and the citizen and officer portals run on two ports from one `docker compose up` (W1.1–W1.3, ADR-W-001, ADR-W-010). Everything else below stays as built.

## 1. Shape

A **modular monolith**: one Django project (apps = modules), one React codebase with four entry points, one PostgreSQL/PostGIS database. Keycloak authenticates; Django authorises. Slow work runs in Celery.

```
 Officer Portal   Citizen Portal   Field PWA   Public QR verify      (React, one codebase, 4 Vite entries)
        \              |              |            /
         └──────────── Nginx (TLS, static, rate limits, headers) ────────────┐
                               │ /api                                        │ /auth
                    Django + DRF + GeoDjango ◄──── validates JWT (JWKS) ──── Keycloak 26
                    │   │    │       │                                     (realm: dscc)
             PostgreSQL Redis MinIO  Celery workers + beat
             + PostGIS                │
                                      └── adapters → bKash · Nagad · Rocket · SSLCommerz · Bank
                                                     Gmail SMTP · SMS (opt) · EC NID (opt) · DNCC registry (future)
```

## 2. Module map (backend apps ↔ design modules)

| Design module | Django app(s) | Frontend feature(s) |
| --- | --- | --- |
| M1 Identity & Access | `iam`, `core` (audit) | users, roles, audit |
| M2 Person Registry | `person` (people, owner and driver profiles, driver cards; driver licences, server only, W9.2) | owners, drivers |
| M3 Applications & Approval | `workflow`, `citizen` | applications, approvals |
| M4 Vehicle & Registration | `fleet` (registrations, chassis master, manufacturers, batteries) | vehicles, chassis, registration, manufacturer |
| M5 Fitness & Inspection | `compliance` (inspections, certificates, renewal cycles), `police` (divisions, places, slots, bookings, police dashboard) | fitness, police |
| M6 Zone/Ward/Route & Map | `geo` | map, settings |
| M7 Fees, Dues & Revenue | `finance` | payments, revenue |
| M8 Garage & Ecosystem | `geo` (garages, charging points, parking areas), `fleet` (vehicle–garage links; the manufacturer portal and chassis review) | garages, manufacturer |
| M9 Field & Enforcement | `enforcement` (offence types, cases, evidence, fines; W10), `ops` (QR scans) | enforcement (partly built), field app (placeholder) |
| M10 Dashboard & Reports | `reports` | dashboard, reports |
| M11 Notifications | `notify` | notifications |
| M12 Complaints & Accidents | `enforcement` (accidents: server only, W10.2); complaints not built | — |
| M13 Audit & Compliance | `core` | audit |
| M14 AI Assistant | not built (planned P8) | — |
| M15 GPS & Telematics | not built (optional, P9) | — |

**Status (30 Nov 2026):** the manufacturer modules are built and audited; garages and charging are partly built; driver licences and accidents have no screens (`ABOUT.md`).

Dependency direction (imports allowed only downward; `police` and `enforcement` sit above `compliance` and `fleet`):

```
citizen, reports, assistant
        ↓
workflow → compliance → fleet → person → geo → iam → core
finance  ───────────────┘
ops ────────────────────┘
notify (subscribes to core.events; imports only core)
```

Cross-app calls go through the other app's `services`/`selectors`, never its models' internals or views.

## 3. Authentication & authorisation

```
Browser ──(1) redirect, PKCE──► Keycloak login (+TOTP for staff, emailed code for citizens)
Browser ◄─(2) code ────────────
Browser ──(3) code+verifier──► Keycloak token endpoint ──► access (5 min) + refresh token
Browser ──(4) Bearer access──► Django API
Django  ──(5) verify signature via cached JWKS, iss, aud, exp; map sub → iam_user
Django  ──(6) load roles+permissions+scopes for user (cached 60 s in Redis; busted on change)
```

| Topic | Decision |
| --- | --- |
| Realm | one realm `dscc` (imported from `infra/keycloak/realm/realm-dscc.json`; env-dependent settings applied by the one-shot `keycloak-config` service / `make kc-config`); clients `officer-portal`, `citizen-portal`, `field-app` (public, Standard Flow only, PKCE S256, direct grants off, audience `dscc-api`), `backend-admin` (confidential service account for the Admin API; scope `kc-admin-api`) |
| Staff | flow `dscc-staff-browser`: email + password, then mandatory TOTP (enrolled at first login); `officer-portal` and `field-app` use it; password policy (length 12, history 5, expiry 180 d); lockout after 5 failures for 15 min. Realm role `mfa-exempt-e2e` (dev/test only) skips TOTP; so does `citizen`, held by citizen logins only (ADR-W-033) |
| Citizens | mobile number or email + password through the same `dscc-staff-browser` flow on `citizen-portal`, without TOTP (ADR-W-016, ADR-W-033). Sign-up and reset are Django APIs under `/api/v1/public/citizen/` |
| Mail | Keycloak realm SMTP and Django `EMAIL_*` both use Gmail SMTP (`smtp.gmail.com:587`, STARTTLS, app password) when `EMAIL_MODE=gmail`; Mailpit in dev |
| Token validation | `KeycloakJWTAuthentication`: RS256 signature via cached JWKS (Redis, refetch once on unknown `kid`), `iss` = public URL, `aud` ∋ `dscc-api`, `exp`/`nbf`, `azp` ∈ the three portal clients; the user is linked by `sub`, then by email, and auto-provisioned only for `citizen-portal` (or staff when the dev flag is on) |
| Authorisation | only in Django (`iam_role`, `iam_permission`, `iam_user_role`). Keycloak roles are not used for app permissions. |
| User creation | Officer Portal → Django service → Keycloak Admin API (create user, set temp password, required actions `UPDATE_PASSWORD`, `CONFIGURE_TOTP`) → `iam_user` row |
| Logout | front-channel logout + refresh token revocation |
| Service-to-service | Celery uses internal calls, not HTTP; the Admin API uses the `backend-admin` client credentials |

## 4. Request lifecycle (officer write)

`View` (DRF) → `HasPermission(code)` → serializer validates shape → `services.do_x(actor=…, **data)` inside `transaction.atomic()` → business rules (rules engine, locks) → model writes → `audit.record()` → `core.events.emit()` queued with `transaction.on_commit` (notifications, issuance, refunds subscribe) → response.

## 5. Asynchronous jobs (Celery beat)

| Job | Schedule | Phase |
| --- | --- | --- |
| Generate annual cycles + renewal invoices (`compliance.generate_cycles`) | daily 01:00 | P4.1 |
| COMPLIANT / OVERDUE status + renewal reminders 60/30/7 days (`compliance.update_cycle_status`) | daily 01:30 | P4.1 |
| SLA amber/red + breach notifications | hourly | P3.2 |
| Over-NID-limit scan | daily 02:00 | P3.5 |
| Refresh `rpt_kpi_daily` (`reports.refresh_kpi_daily`, also clears the report cache) | every 15 min | P5.1 |
| Fitness expiry (`compliance.expire_certificates`) | daily 02:30 | P4.1 |
| Economic life end: cancel + 90/30-day warnings (`compliance.end_of_life`) | daily 02:45 | P4.1 |
| Send queued notifications | continuous | P3.6 |
| Payment status polling for pending gateways | every 5 min | P4.2 |
| Suspend manufacturers whose licence has expired and send notices (`fleet.expire_licences`) | hourly | W4.1 |
| Delete expired report exports (`reports.purge_expired_exports`) | see `CELERY_BEAT_SCHEDULE` | W11.1 |
| Scheduled report exports | not built | — |

## 5b. Domain events (P3.2+)

**As built:** `apps/core/events.py` — `emit(code, payload=…, actor=…)` writes `core_event_log` in the caller's transaction and dispatches with `transaction.on_commit` (a rolled-back change emits nothing); `@subscriber(code)` registers a handler (`asynchronous=True` runs it through the Celery task `core.run_event_subscriber` with the logged event id); a failing synchronous subscriber is logged and never reaches the request. Emitted so far: `application.submitted|in_review|returned|clarification_requested|clarified|approved|rejected|withdrawn`, `task.assigned|claimed|approved|escalated|reassigned|sla_amber|sla_breached`.

`core.events.emit(code, payload)` → logged in `core_event_log` → subscribers. Catalogue (extended by later phases): `application.submitted|in_review|returned|clarification_requested|clarified|approved|rejected|appealed|withdrawn`, `appeal.decided`, `task.assigned|claimed|approved|escalated|reassigned|sla_amber|sla_breached`, `fitness.inspected|passed|failed|countersigned|revoked`, `registration.issued|transferred|cancelled`, `issuance.failed`, `nid_limit.flagged`, `nid_limit.owner_flagged`; P4: `invoice.created`, `payment.received|failed`, `renewal.due|overdue`; P6: `case.opened`, `registration.suspended|reinstated`. Subscribers: issuance (P3.4), type effects (P3.5), notifications (P3.6), refunds (P4.3).

### Scans and reports (P5.1)
`scan.recorded` (payload `scan_id`, `registration_id`, `result`) comes from `ops.services.record_scan`, the single place that decides what a scan means (zone at the point, 20 m restricted-road buffer, result precedence: unknown or revoked QR, then out of zone, then not eligible, then OK). `apps/reports` reads `rpt_vehicle_status` (stock numbers, live) and `rpt_kpi_daily` (flows, past days; today is computed live), so every screen, export and later the assistant calls the same selectors. Events that change a number (`registration.*`, `application.*`, `invoice.paid`, `scan.recorded`, `renewal.overdue`, `fitness.expired`) only bump the cache version.

### Invoices and cycles (P4.1)
Events added: `invoice.created`, `invoice.paid`, `invoice.cancelled`, `renewal.due` (payload `threshold` 60/30/7), `renewal.overdue`, `fitness.expired`, `registration.life_ending` (90/30), `registration.cancelled` (reason END_OF_LIFE). All jobs live in `apps/compliance/jobs.py` and take an explicit `today`, so tests and `make simulate-days` run the same code for any date; `finance.invoices` calls registered hooks after a payment (`register_paid_hook`) so compliance recomputes cycles without finance importing it. The vehicle `dues` block and the person `totals` come to the profiles through provider registries (`fleet.profiles`).

### Notifications (P3.6)

`apps/notify` listens to the catalogue above (one asynchronous subscriber per code, registered in `NotifyConfig.ready()`); it sits above workflow/fleet/iam and nothing below imports it. For each event: active `notify_event_rule` rows give audiences and channels, `catalogue.build()` makes a whitelisted context (no NID, no mobile), each audience resolves to recipients (language = `preferred_language`, else `bn`), the active `notify_template` is rendered with a restricted Django engine, and one `notify_message` is created per (event, recipient, channel) (the unique key prevents duplicates). EMAIL and SMS go out through Celery `notify.send_message` with backoff 1, 5, 15, 60, 240 minutes then FAILED; `notify.dispatch_due` (beat, every minute) picks up due QUEUED rows; Gmail is guarded by `EMAIL_MAX_PER_MINUTE` / `EMAIL_MAX_PER_DAY` Redis counters. IN_APP rows are born SENT and read from the bell. Audiences: `APPLICANT`, `OWNER`, `NEW_OWNER`, `DRIVERS`, `TASK_ASSIGNEES`, `TASK_CLAIMANT`, `ESCALATION_TARGET`, `ESCALATION_SOURCE`, `ZONE_ROLE:<role>`, `USER:<id>`, `PERMISSION:<code>`. Adding an event or a P4 notification is data-only (a catalogue builder, a template and a rule). Seeded defaults (`seed_templates`):

| Event | Audience | Channels |
| --- | --- | --- |
| `appeal.decided` | `APPLICANT` | EMAIL,IN_APP |
| `application.appealed` | `PERMISSION:appeal.decide` | IN_APP |
| `application.approved` | `APPLICANT` | EMAIL,IN_APP |
| `application.clarification_requested` | `APPLICANT` | EMAIL,IN_APP |
| `application.rejected` | `APPLICANT` | EMAIL,IN_APP |
| `application.returned` | `APPLICANT` | EMAIL,IN_APP |
| `application.submitted` | `APPLICANT` | EMAIL,IN_APP |
| `application.submitted` | `ZONE_ROLE:reviewer` | IN_APP |
| `fitness.countersigned` | `OWNER` | IN_APP |
| `fitness.failed` | `OWNER` | EMAIL,IN_APP |
| `issuance.failed` | `PERMISSION:registration.issue_documents` | EMAIL,IN_APP |
| `nid_limit.flagged` | `ZONE_ROLE:approver` | IN_APP |
| `notify.daily_cap_near` | `PERMISSION:notification.log_view` | IN_APP |
| `registration.cancelled` | `OWNER` | EMAIL,IN_APP |
| `registration.issued` | `OWNER` | EMAIL,IN_APP |
| `registration.transferred` | `NEW_OWNER` | EMAIL,IN_APP |
| `registration.transferred` | `OWNER` | EMAIL,IN_APP |
| `task.assigned` | `TASK_ASSIGNEES` | IN_APP |
| `task.escalated` | `ESCALATION_TARGET` | EMAIL,IN_APP |
| `task.sla_amber` | `TASK_ASSIGNEES` | IN_APP |
| `task.sla_breached` | `TASK_ASSIGNEES` | EMAIL,IN_APP |
| `task.sla_breached` | `ZONE_ROLE:approver` | EMAIL,IN_APP |

## 6. Integrations (adapter pattern)

```python
class PaymentGateway(Protocol):
    channel: PaymentChannel
    def initiate(self, invoice: Invoice, *, return_url: str) -> InitiateResult: ...
    def verify_callback(self, request_data: dict, headers: dict) -> CallbackResult: ...
    def query(self, payment: Payment) -> QueryResult: ...
```

Same pattern for `SmsSender.send(to, text, lang)`, `NidVerifier.verify(nid, dob, name) -> VerifyResult`, `InterCcRegistry.count_registrations(nid_hash) -> int`. Implementations chosen by settings; `mock` is default outside production.

## 7. Files & documents

- Uploads go to MinIO bucket `dscc-er` under `<app>/<yyyy>/<mm>/<uuid>.<ext>`; private; served through short-lived presigned URLs created by the API after a permission check.
- Generated PDFs (plate, Blue Book, fitness certificate, receipt, rejection letter) rendered by WeasyPrint from `backend/templates/pdf/` with embedded Bangla fonts; stored as `core_file` rows. Implemented in `apps/core/pdf.py` (`render(template, context, …) -> core_file`; fonts Noto Sans Bengali in `backend/static/fonts/`). Timelines are assembled by `apps/core/timeline.py` from sources the apps register (core never imports upward); the vehicle profile gets its applications the same way.

## 8. Internationalisation

- UI strings: react-i18next namespaces; default language `bn`.
- Backend messages (`BusinessRuleError`, emails, SMS, PDFs) carry both languages; the API returns `message_bn` and `message_en`.
- Data: paired `_bn/_en` columns; numbers stored as numbers and formatted at the edge.

## 9. Environments

| Env | Purpose | Data |
| --- | --- | --- |
| dev | local Docker | seed + synthetic demo |
| test | CI | factories only |
| demo | DSCC presentation VM | synthetic demo data |
| staging / prod | P7.3 | real data; backups, monitoring |

## 10. Scaling path (not needed for M1)

Gunicorn workers + more Celery workers first; read replica for reports; partitioned scans/GPS; tile server for maps; extract `telematics` into its own service only if GPS volume demands it.

## Realtime service of DSCC Ride (RD1.3, ADR-RD-02)

`ride-rt` (uvicorn, `config/asgi_rt.py`, port 8001 inside the network) holds the web sockets of the ride app; nginx passes `/ride/ws/` to it. It shares the code, the database and Redis with `backend`. Redis also holds the live positions (GEO set per service area, 60 s) and who is on duty; Celery (`ride.dispatch_round`, `sweep_searches`, `dispatch_bookings`, `remind_riders`, `purge_routes`) turns the clock.

Load check (`make ride-load`, development laptop, 2 processes): see `CHANGELOG.md` [RD1.3].
