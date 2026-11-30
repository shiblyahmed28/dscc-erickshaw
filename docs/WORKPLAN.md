# WORKPLAN.md — phases, sub-phases and workflow

> **History.** The current order and scope are in `docs/REVISION_X.md` §11. Where this file speaks of masking or 999 test NIDs, ADR-X01 and ADR-X02 replace it.

> **Revision W (2026-11-25) replaces the plan below from W0.2.** The remaining work is the 28 W sub-phases in `docs/REVISION_W.md` §9, then Phase 7 (P7.1–P7.4) and the future phases. Superseded and not to be built: R6.1, R7.1, P4.3, P5.4, P5.5, P6.1–P6.3, P8.x, P9.x. The phase table and the M1 demo script below are history.

The build has **11 phases (P0–P10)** and **41 sub-phases**. Each sub-phase is sized for one focused AI-coding session (sometimes two) and ends with a verifiable "done when" check. `TODO.md` tracks status; this file holds the detail.

## 1. Milestones

| Milestone | Contains | Outcome |
| --- | --- | --- |
| **M0 Skeleton** | P0 | Stack runs; login with MFA works; empty bilingual, themed portals |
| **M1 Demo** | P1–P5 + P6.1 | Full registration → approval → plate/QR → payment → dashboard/map → QR scan story with demo data |
| **M2 Pilot** | P6.2–P6.3, P7 | Enforcement, complaints, hardened, deployed on DSCC servers, UAT signed |
| **M3 Smart** | P8 | Natural-language assistant (bn/en) |
| **M4 Connected** | P9 | NID ownership summary + DNCC data sharing; GPS if DSCC adopts it (EC and BRTA not in scope) |
| **M5 Automated** | P10 | The local `make ci` gate runs automatically on GitHub (Actions); started when the human decides |

## 2. Dependency map

```
P0.1 → P0.2 → P0.4 ─┐
P0.1 → P0.3 ────────┼→ P0.5 → P1.1 → P1.2 → P1.3 → P1.4
                    │
P1.x → P2.1 → P2.2 → P2.3 → P2.4
P2.x → P3.1 ┐
P1.2 → P3.2 ┼→ P3.3 → P3.4 → P3.5 → P3.6
P3.4 → P4.1 → P4.2 → P4.3        (P4.2 can start in parallel with P3.5 once P4.1 exists)
P3.x + P4.x → P5.1 ┬→ P5.2 ┐
                   ├→ P5.3 ┼→ P5.5   (P5.5 ideally after P6.1 so the scan scenes work)
                   └→ P5.4 ┘
P3.4 → P6.1   (can run in parallel with P5)
P5.x + P6.1 → [M1 demo] → P6.2 → P6.3 → P7.1 → P7.2 → P7.3 → P7.4 → [M2 pilot] → P8.1 → P8.2 → P8.3 → [M3]
P7.x → P9.3 (NID ownership, DNCC sharing)        P7.x → P9.1 → P9.2 (only if GPS is adopted) → [M4]
P0.5 → P10.1 (GitHub Actions; independent of the product phases, start when you decide; ideally after M1)
```

Safe parallel pairs for two agents: (P0.2 ‖ P0.3), (P2.3 ‖ P2.4 after P2.2), (P3.6 ‖ P4.1), (P5.3 ‖ P5.4), (P6.1 ‖ P5.x).

## 3. Per sub-phase workflow (Develop → Verify → Test → Document)

Every development prompt (written later, one per sub-phase) follows the same shape:

| Step | What the agent does | Output |
| --- | --- | --- |
| 1. Context | Reads AGENTS.md, TODO.md row, this file's sub-phase, linked docs | List of files to touch |
| 2. Plan | Models → services → API → UI → tests; asks if > 10 files | Approved plan |
| 3. Develop | Implements on `master`; commits when the sub-phase's Verify is green | Code |
| 4. Verify | `make lint`, `make test`, migrations forward/back, manual check below | Green checks |
| 5. Test | Unit (services/selectors), API (permissions + scope), UI (components), E2E where listed | Tests |
| 6. Document | TODO.md, CHANGELOG.md, DATABASE.md / API.md / RBAC.md if changed | Docs |
| 7. Report | Format in CLAUDE.md | Hand-off |

A **review pass** (fresh session or second model) checks the sub-phase's commit(s) against AGENTS.md §4 for every sub-phase in P1–P4 (they set foundations everything else builds on).

## 4. Sub-phases in detail

Legend — **Deps**: must be done (committed on `master`) first. **Done when**: the manual acceptance check. **Tests**: minimum automated tests.

### Phase 0 — Foundation

| ID | Scope | Deps | Done when | Tests |
| --- | --- | --- | --- | --- |
| P0.1 Repo & Docker | Folder tree; compose with postgres-postgis, redis, minio (+bucket init), keycloak (+postgres), mailpit, backend, worker, beat, frontend (vite dev), nginx (routes `/officer`, `/citizen`, `/field`, `/verify`, `/api`, `/auth`); `.env.example`; Makefile; pre-commit | — | `make up` → all containers healthy; `curl :8080/api/v1/health/` reachable (stub ok) | compose config validates in CI |
| P0.2 Backend skeleton | `config/settings/*`, 12 empty apps registered, DRF defaults (pagination, error handler, auth placeholder), spectacular, Celery app + sample task, health endpoint checking db/redis/s3/keycloak, logging (JSON) | P0.1 | `/api/docs/` lists health; `celery inspect ping` ok | health endpoint test; settings import test |
| P0.3 Frontend shell | Vite multi-entry (officer, citizen, field, verify); Tailwind + shadcn; theme tokens + footer switch (DSCC/Light/Dark, persisted); i18n bn/en with Bangla digits; Officer layout (sidebar, header, language switch), Citizen layout; router; 403/404 | P0.1 | Switch language and theme on every entry point; reload keeps choice | formatter tests (digits, money lakh/crore, dates); layout render test |
| P0.4 Keycloak & auth | Realm export (clients, roles placeholder, flows); staff TOTP required; citizen email + one-time code flow (ADR-013); realm SMTP = Gmail or Mailpit by env; backend JWT auth class; user auto-provision/link by `sub`; frontend OIDC with PKCE + silent refresh; logout; Keycloak event listener → login events | P0.2, P0.3 | Staff login forces TOTP enrolment; citizen logs in with the emailed code (Mailpit in dev; real inbox when `EMAIL_MODE=gmail`); `/api/v1/me/` returns user | JWT auth tests (valid, expired, wrong audience, unknown sub); e2e login smoke |
| P0.5 Quality gates | Local gate `make ci`: stack health, hygiene (pre-commit + gitleaks + Compose validation), lint/type-check, migration check, backend tests with an 80% coverage gate, frontend tests with a 60% `src/shared` gate, production build; supporting Makefile targets; report-only `make audit`; ADR-029. **GitHub Actions moved to P10.1** | P0.2–P0.4 | `make ci` green; a temporary failing test makes it red | the gates themselves (demonstrated locally) |

### Phase 1 — Core framework & masters

| ID | Scope | Deps | Done when | Tests |
| --- | --- | --- | --- | --- |
| P1.1 Core framework | BaseModel/MasterModel; error envelope + `BusinessRuleError`; regulatory rules + cached getter by date; working calendar + `add_working_days`; number sequences; file upload to MinIO with validation; audit middleware/service with PII redaction; extensions migration | P0.5 | Upload a PDF via API → stored in MinIO, row in `core_file`, audit row written | rules by effective date; working days across holidays; sequence concurrency (2 threads); upload rejects wrong MIME/oversize; audit redaction |
| P1.2 Identity & access | iam models; permission registry in code + `seed_permissions`; default roles; user CRUD through Keycloak Admin API (create, enable/disable, reset password with temporary flag, resend required actions); custom role + matrix UI; role assignment with scope + validity; `HasPermission`, `ScopedQuerySetMixin`; `/me/`; frontend `<Can>`, guarded routes, permission-driven menu; login history page | P1.1 | Admin creates role "zone_clerk" with 3 permissions, assigns to a new user scoped to Zone ক; that user sees only those pages and only Zone ক data | permission checks per kind; scope filter on a sample model; Keycloak client mocked; matrix UI test; e2e: create user + role |
| P1.3 Geo masters | op zones (colour, area code, quota), admin zones, 75 wards with op-zone mapping, routes, restricted roads, slow areas, offices; GeoJSON endpoints; admin screens incl. zone colour picker and ward→zone mapping table | P1.2 | Zone colour changed in admin shows on a test map and in API | geometry validity; ward belongs to one zone; GeoJSON shape |
| P1.4 Rules, fees, calendar UI | Fee table + seed; settings screens for rules, fees, calendar; NID-limit mode switch | P1.1, P1.2 | Changing REG_2P amount with a future effective date leaves today's price unchanged | fee lookup by date & capacity; overlap constraint |

### Phase 2 — Registry

| ID | Scope | Deps | Done when | Tests |
| --- | --- | --- | --- | --- |
| P2.1 Person registry | person model with encryption/hash/mask; owner & driver profiles (driver_no auto); search; NID verify modes; documents; "view full NID" permission + audit | P1.x | Create person, search by NID → found; second create with same NID rejected; masked everywhere unless permitted | encryption round-trip; hash uniqueness; masking in serializers; audit on full-NID view; age calc |
| P2.2 Vehicles & garages | manufacturers/models; vehicle + photos; ownership periods; garages (+owner link), charging points, parking; vehicle↔garage; driver assignments with shift rules | P2.1, P1.3 | Assign two drivers (DAY, NIGHT) to one vehicle; a third DAY assignment is refused | exclusion constraints (ownership, assignment both directions, primary garage); chassis/motor normalisation & uniqueness |
| P2.3 Assisted entry wizard | 6-step wizard with draft resume; inline duplicate/limit warnings; creates COUNTER application | P2.2 | Operator enters a full e-rickshaw in one flow; draft resumes after reload | wizard service tests; e2e happy path |
| P2.4 Profiles 360° | E-rickshaw, owner, driver profile pages with cross-links, badges (owner-driver, owns garage), timeline | P2.2 | Owner with 3 vehicles shows all 3 and the 5-limit meter at 3/5 | selectors; profile render tests |

### Phase 3 — Applications & approval

| ID | Scope | Deps | Done when | Tests |
| --- | --- | --- | --- | --- |
| P3.1 Citizen apply & track | Citizen home; Schedule I form (NEW, REGULARISE) with validation + declaration; documents; form-fee step (mock pay); tracking timeline; clarification reply; withdraw | P2.x, P0.4 | Citizen submits a NEW application and sees it as SUBMITTED with SLA date | form validation (age ≥ 18, capacity 2/4, chassis format); state transitions; e2e citizen flow |
| P3.2 Approval engine | Policy/step models; task generation (serial/parallel, ANY_ONE/ALL/MIN_N); approve/reject/return/clarify; escalate to higher authority; SLA (working days) amber/red; inbox UI; policy editor; default policies seeded | P1.2, P3.1 | Default NEW chain runs Reviewer → Inspector → Traffic → Approver; escalation moves task and logs it | engine unit tests for each mode; gate enforcement; SLA calc; permission/scope on tasks |
| P3.3 Fitness & inspection | Checklist v1; inspection form + photos; certificate + countersign; PDF | P3.2 | Approval blocked until certificate countersigned | inspection pass/fail logic; countersign permission; validity dates |
| P3.4 Issuance | On final approve: numbers, plate (bn/en), dates, ownership, annual cycle 1, QR token (Ed25519), plate PDF, Blue Book PDF; vehicle → REGISTERED | P3.3 | Approved application yields registration, plate PDF in zone colour, QR that resolves to verify API | issuance service atomicity; plate serial per area; QR signature verify; PDF renders Bangla |
| P3.5 Limits, rejection, appeals | NID limit WARN/BLOCK (+declared other-CC); nightly over-limit job; zone quota lock; rejection letter PDF + 7-day rule; refund decision task; appeals (10 days); TRANSFER, DUPLICATE_*, CANCEL types | P3.4 | 6th vehicle: WARN → flagged & approver notified; BLOCK → submission refused | concurrency test for limit & quota; deadline calc; transfer closes/opens ownership periods |
| P3.6 Notifications | `notify.emit`; templates bn/en; event rules UI; email (Gmail SMTP) primary + SMS optional (mock) via Celery; delivery log; all status events wired | P3.2 | Every state change in a test application produces logged messages in the right language | template rendering both languages; audience resolution; retry on failure |

### Phase 4 — Revenue

| ID | Scope | Deps | Done when | Tests |
| --- | --- | --- | --- | --- |
| P4.1 Invoices & cycles | Invoice builder from fee table; annual cycle generator (beat); renewal invoices; OVERDUE; reminders 60/30/7 days | P3.4 | Time-travel test: registration from 2026 shows cycle 2 invoice due on anniversary and becomes OVERDUE after due date | cycle generation; overdue job; invoice totals check |
| P4.2 Payment channels | Gateway interface + mock; bKash, Nagad, Rocket, SSLCommerz adapters (sandbox config, disabled by default); counter/bank manual entry with slip; idempotent callbacks; receipt PDF | P4.1 | Mock success callback twice → one payment, invoice PAID, receipt issued, SMS logged | idempotency; signature validation (mock); partial payment; failure path |
| P4.3 Finance ops | Reconciliation upload/matching; unmatched queue; refund decisions; collections reports | P4.2 | Uploaded CSV statement matches and lists 2 unmatched rows | matching rules; refund permission |

### Phase 5 — Insight

| ID | Scope | Deps | Done when | Tests |
| --- | --- | --- | --- | --- |
| P5.1 Status & KPIs | `rpt_vehicle_status`, `rpt_kpi_daily` + refresh task; selectors for every question in BUSINESS_RULES §8 | P4.x | `GET /api/v1/reports/questions/` returns all 13 answers for a filter | one test per question on fixture data |
| P5.2 Dashboard | KPI tiles + drill-downs, zone cards, charts (revenue trend, channel, pipeline), inbox, alerts, filters, zone dashboards | P5.1 | Matches the approved HTML mockup; every tile opens its filtered list | component tests; e2e drill-down |
| P5.3 Map | Leaflet/OSM; all layers; per-zone badges; heat layer; click zone → zone dashboard | P5.1, P1.3 | Toggling layers works; badges equal dashboard numbers | GeoJSON endpoints; map component smoke |
| P5.4 Reports | Catalogue; PDF/Excel export with Bangla; saved/scheduled reports | P5.1 | Monthly revenue report exports in Bangla PDF and Excel | export tests |
| P5.5 Demo data | `seed_demo` (synthetic, deterministic seed); demo script | P5.2–P5.4 | Demo script §6 runs start to finish | seed idempotency |

### Phase 6 — Field & enforcement

| ID | Scope | Deps | Done when | Tests |
| --- | --- | --- | --- | --- |
| P6.1 Scan & verify | Public verify page/API (rate-limited, masked); field PWA: login, QR scan, status card, record sighting with GPS, offline queue with `client_uuid` | P3.4 | Scanning a cancelled vehicle's plate shows REVOKED; offline scans sync once | verify API masking; dedupe; out-of-zone detection |
| P6.2 Enforcement | Violation rules seed; record violation with evidence (hash); cases; actions incl. suspend (updates registration + history) and fine (invoice); appeals | P6.1, P4.1 | Suspension makes vehicle ineligible on dashboard immediately | action effects; evidence hash; permissions |
| P6.3 Complaints & accidents | Public complaint form; routing by zone; accident register | P6.2 | Complaint about a plate in Zone গ lands in Zone গ queue | routing tests |

### Phase 7 — Production readiness

| ID | Scope | Done when |
| --- | --- | --- |
| P7.1 Hardening | SECURITY.md §9 checklist; dependency audit; ZAP baseline scan; DB grants (audit append-only) | Checklist all ticked; no high findings |
| P7.2 Performance | Partition audit/scans; indexes; k6/Locust load test with 50k vehicles, 5M scans | Targets in DATABASE.md §15 met |
| P7.3 Deployment & ops | `docker-compose.prod.yml`, TLS, backups (encrypted) + restore drill, monitoring/alerts, runbook | Restore drill documented and passed |
| P7.4 UAT & migration | UAT scripts; training material (bn); import tool for existing registrations (CSV template + validation report) | UAT signed; sample import clean |

### Phase 8 — AI assistant

| ID | Scope | Done when |
| --- | --- | --- |
| P8.1 Tools | Typed tool catalogue over reporting selectors, running with caller's permissions/scope | Each BUSINESS_RULES §8 question available as a tool |
| P8.2 Model & UI | Local open model (Ollama/vLLM) with tool calling; Ask panel (bn/en), answers cite tool, filters, as-of time | Panel answers in both languages |
| P8.3 Evaluation | 100-question bn/en eval set; logging to audit | ≥ 90% correct |

### Phase 9 — Integrations (GPS optional; no EC/BRTA)

| ID | Scope | Done when |
| --- | --- | --- |
| P9.1 GPS ingestion (optional) | Feature flag, device registry, HTTP ingest + optional Traccar gateway, partitioned points, live cache, simulator | 200 simulated devices stream; "tracked" KPI non-null; flag off hides everything |
| P9.2 Geofencing & live map (optional) | Debounced geofence events, alerts, violation drafts, live layer, track replay | Leave-zone scenario → one event, alerts, red dot; no auto-penalty |
| P9.3 NID ownership & DNCC sharing | Single ownership summary service, Owner profile card, counter check page, signed file exchange (hash + count), API behind flags | Same count everywhere; tampered DNCC file rejected; no EC/BRTA calls |

### Phase 10 — CI/CD with GitHub Actions (start when the human decides)

| ID | Scope | Done when |
| --- | --- | --- |
| P10.1 GitHub Actions | `ci.yml` (hygiene, backend, frontend, audit, images), `e2e.yml` (nightly/on demand), Dependabot, PR template, badge; **workflows call Makefile targets only**, third-party actions pinned to commit SHAs | `master` pushes run all jobs green; `e2e.yml` green with artefacts; same targets as local `make ci` |

## 5. Estimation guide

Effort is counted in **agent sessions** (one sub-phase ≈ 1–2 sessions + 1 review). M1 = 28 sub-phases; all phases = 41. Plan human review time for every sub-phase; it is the real bottleneck.

## 6. M1 demo script (P5.5 acceptance)

1. Switch language bn ↔ en and theme DSCC → Dark → Light on the dashboard.
2. Citizen logs in with an emailed one-time code, submits a NEW 4-seat application in Zone গ, pays the form fee (mock).
3. Reviewer verifies documents; Inspector records a passing inspection; Traffic countersigns; Approver approves → plate `ঢাকা দক্ষিণ-গ-…`, QR and Blue Book generated; citizen gets an email (Gmail or Mailpit).
4. Citizen pays registration fee via mock bKash; receipt issued; dashboard revenue increases.
5. Same NID applies for a 6th vehicle → flagged (WARN); switch rule to BLOCK → refused.
6. Officer opens the owner profile (all vehicles), e-rickshaw profile (drivers, garage, fitness), driver profile.
7. Field app scans the new plate → ELIGIBLE; scans a cancelled demo plate → REVOKED; scan in Zone ঘ → OUT_OF_ZONE alert on dashboard.
8. Map: toggle layers, click Zone গ → zone dashboard with updated "operating now".
9. Admin creates a custom role and a user with it; log in as that user to show restricted menu.
10. Export the monthly revenue report in Bangla PDF.

## 7. Prompt pack (to be written after approval)

Current prompts are `docs/prompts/X*.md` (index `X_README.md`). The P and R prompt files this work plan refers to were removed in X0.3 (git tag `pre-X`).


---

## Revision R (November 2026 change request)

DSCC requested new features after P0–P4.1 and P5.1–P5.2 were built. Details and decisions: [`docs/REVISION_R.md`](REVISION_R.md). Prompts: `docs/prompts/R*.md`.

| Phase | Sub-phase | Deps | Done when (short) |
| --- | --- | --- | --- |
| R0 | R0.1 Adopt revision, align docs, remove demo data | P5.3 | docs consistent; TODO/STATUS show new order; demo data purged |
| R1 | R1.1 Colour zones, admin zones, 75 wards, boundaries | R0.1 | 4 + 10 zones, 75 wards with geometry |
| R1 | R1.2 Areas master, per-ward text, map extraction | R1.1 | areas editable/importable; draft Excel |
| R1 | R1.3 Structured addresses, area dropdown, map update | R1.2 | ward auto-fill everywhere; admin-zone toggle |
| R2 | R2.1 Staff profile, signatory, fitness names | R1.3 | profiles + signatory settings |
| R2 | R2.2 Police role, 30-day sessions, login-only QR | R2.1 | QR → login → profile; public verify retired |
| R2 | R2.3 Document/photo viewer | R2.2 | inline viewing; profile photos |
| R3 | R3.1 Manufacturer & chassis master | R2.3 | chassis records + Excel import |
| R3 | R3.2 Chassis selection & manual flag | R3.1 | auto-fill; reserved/used; approver dialog |
| R3 | R3.3 Mock NID portal & Verify NID | R3.2 | three outcomes with details |
| R4 | R4.1 VAT/Tax engine | R3.3 | VAT on all fees; settings versioned |
| R4 | R4.2 Mushak-6.3 & VAT reports | R4.1 | separate PDF, unbroken serial |
| — | P4.2 Payments (amended) → P4.3 Finance ops (amended) | R4.2 | as original + VAT |
| R5 | R5.1 Number format & Bangla calendar | P4.3 | configurable number; global 5-digit serial |
| R5 | R5.2 Licence plate PDF | R5.1 | DSCC layout, gating, yearly print |
| R5 | R5.3 Registration card PDF | R5.2 | two-sided A6/CR80, rules page |
| R6 | R6.1 Owner information change | R5.3 | paid change application, single officer |
| — | P5.4 → P6.1 (rescoped) → P5.5 → P6.2 → P6.3 → Phase 7 → Phase 8 → Phase 9 | | as original + amendments |
| F1 | Flutter officer/police app (future) | Phase 7 | prompts written later |
| F2 | Mobile OTP option (future) | Phase 7 | prompts written later |

## Revision W (November 2026 workflow redesign)

Source of truth `docs/REVISION_W.md`; prompts `docs/prompts/W*.md`; ADR-W-001…013. 28 sub-phases in six groups:

| Group | Sub-phases | Result |
| --- | --- | --- |
| W0 Baseline | W0.1 clean baseline and area list (done), W0.2 re-baseline the docs | one consistent contract |
| W1 Organisations | W1.1 organisations and scoped roles ★, W1.2 settings split, W1.3 branding, header, two ports | DSCC, Police, Manufacturer, Citizen tenancy |
| W2–W3 Accounts and money | W2.1 citizen accounts ★, W2.2 notification matrix and SMS, W3.1 payees and channels ★, W3.2 finance operations ★ | email/mobile accounts, payee split, refunds |
| W4–W7 The new flow | W4.1–W4.2 manufacturer portal and chassis approval, W5.1 workflow engine ★, W5.2 buy form, W5.3 Form-1, W6.1–W6.3 police routing, inspection, Form-4, renewal, W7.1 registration fee and CRO ★, W7.2 issuance and OTP handover | Buy Form → Form-1 → fitness → registration → collection |
| W8–W10 After registration | W8.1 services, W8.2 renewals and suspend/cancel, W9.1 garages, W9.2 driver licences, W10.1 enforcement ★, W10.2 accidents and history | services, garages, cases |
| W11–W12 Close | W11.1 reports builder, W12.1 demo data, W12.2 full end-to-end check | demo and audit |

### Where each group stands (30 Nov 2026)

| Sub-phases | State |
| --- | --- |
| W0.1–W7.2 | built, closed and audited (tags to `phase-W7-audited`) |
| W8.1 services, W8.2 renewals and suspend/cancel | built against their prompts and audited (`docs/reports/audit-phase-W8.md`); `[~]` until the human's manual tests; not tagged |
| W9.1 garages and charging | partly built (screens and registers work; capacity, release, photo, approval-number items open) |
| W9.2 driver licence | server only; no screen, no fee, no expiry or renewal |
| W10.1 enforcement ★, W10.2 accidents | partly built; case list and case page only; accidents have no screen; W10.1 has not had its ★ review |
| W11.1 reports | built and its export defects fixed; human checks pending |
| W12.1, W12.2 | not started |

Manufacturers (W4.1, W4.2) are built and audited. Remediation plan FX (`TODO.md`) orders the rest: W9.1, then enforcement, accidents and licences, missing screens, docs and weak tests, merge of `kilocode`, then phase close and audits.

★ = strongest model plus a reviewer session. Future (not built in W): I real integrations, M Flutter mobile app, A AI assistant (old Phase 8 on the new data model), G garage licensing, optional GPS and DNCC sharing, chassis misuse protection.
