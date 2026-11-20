# STATUS.md — live project status and complete workplan

Single place to see **where we are, what was just done, and what comes next**. Updated at the end of every instruction together with `TODO.md` (checkboxes). Detail for each sub-phase lives in `docs/WORKPLAN.md` and `docs/prompts/P<n.m>-*.md`; how to drive each one is in `docs/prompts/CLAUDE_CODE_PLAYBOOK.md`.

Legend: `[ ]` not started · `[~]` in progress · `[x]` done · `[!]` blocked (reason given)

---

## 1. Current position

| | |
| --- | --- |
| **Last updated** | 2026-11-20 (P0.1 done and merged) |
| **Current phase** | Phase 0 — Foundation |
| **Current sub-phase** | P0.1 — Repository & Docker stack (**done**, verified by human, merged into `master`) |
| **Last part worked on** | P0.1 all parts §5.1–§5.9 (git, hygiene, skeleton, Makefile, `.env.example`, compose, init files, smoke test, README/ADR/docs) |
| **Next part** | P0.2 Backend skeleton and/or P0.3 Frontend shell (parallel-safe); P0.2 first needs the Python 3.14.7 ADR agreed |
| **Next sub-phase after that** | P0.2 Backend skeleton (can run in parallel with P0.3); P0.2 needs the Python 3.14.7 ADR |
| **Milestone progress** | M0 1/5 (P0.1 done and merged) · M1 0/28 · overall 1/40 |

## 2. Working agreement (how every instruction is handled)

1. One sub-phase at a time, only when the human gives the instruction. Never start the next one unprompted.
2. Each sub-phase follows the playbook loop: branch → plan mode → kickoff → plan approved → build → verify → docs + commit → report → human check → (review session if marked ★) → merge.
3. **At the end of every instruction I report, in this order:**
   - which **phase and sub-phase** was just worked on, and which **part** (prompt section) was completed;
   - what the **next part** of the same sub-phase is, or the **next sub-phase / phase** if it is finished;
   - the report format from `CLAUDE.md` (Built / Files / Migrations / Checks / Gaps / Next).
4. After every instruction I update **both** `TODO.md` (checkboxes, follow-ups) and this file (status tables, §1 current position, §6 progress log). Both are committed with the work.
5. Rules in `AGENTS.md` are mandatory; conflicts with docs → stop and ask. New decisions → ADR in `docs/DECISIONS.md`.

## 3. Environment and standing decisions

| Item | Value | Note |
| --- | --- | --- |
| OS / shell | Linux, bash | |
| Python | **3.14.7** (human decision, 2026-11-20) | Docs say 3.12 → needs a new ADR and updates to Dockerfile image, ruff/mypy targets and CI at P0.2/P0.5. Verify every pinned package supports 3.14 (Django 5.2, psycopg, GDAL/GeoDjango, WeasyPrint, django-stubs). |
| Node | host v24.19.0; containers use Node 22 LTS per docs | confirm with human at P0.3 |
| Docker / Compose | 29.9.3 / v5.7.1, daemon running | |
| Tools present | git 2.53, pre-commit 4.7, make 4.4, gh 2.46, jq 1.8, mkcert 1.4.4 | nothing missing |
| Git default branch | `master` (docs say `main`) | rename or treat `master` as main — to confirm |
| Gmail app password | human will put it in `.env` themselves | needed for P0.1 check 6 and P0.4; never pasted in chat |
| Object store | MinIO built from source | upstream no longer publishes images (ADR-001 exception); archived upstream = revisit before production |

## 4. Milestones

| Milestone | Contains | Status |
| --- | --- | --- |
| **M0 Skeleton** | P0.1–P0.5 | [ ] |
| **M1 Demo** | P1–P5 + P6.1 | [ ] |
| **M2 Pilot** | P6.2–P6.3, P7 | [ ] |
| **M3 Smart** | P8 | [ ] |
| **M4 Connected** | P9 | [ ] |

Run order: P0 → P1 → P2 → P3 → P4 → P5.1 → (P5.2 ‖ P5.3 ‖ P5.4) → **P6.1** → P5.5 → [M1 demo] → P6.2 → P6.3 → P7.1–P7.4 → [M2] → P8 → [M3] → P9.3 (and P9.1→P9.2 only if GPS adopted) → [M4].

## 5. Complete workplan

Columns: **Branch** · **Needs merged** · **Model** (per playbook) · **★** = fresh-context review mandatory before merge · **Done when** (acceptance) · **Status**.

### Phase 0 — Foundation (M0)

| ID | Sub-phase | Branch | Needs | Model | ★ | Done when | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P0.1 | Repository & Docker stack (infra only: postgis, keycloak(+db), redis, minio, mailpit, nginx; Makefile; `.env.example`; pre-commit; smoke test) | `p0.1-repo-docker` | — | Sonnet | | `make up` → all healthy; `make smoke` PASS; Keycloak console at :8081; Mailpit shows test mail; Gmail send verified by human | [x] done, merged |
| P0.2 | Backend skeleton (Django, 12 apps, `iam.User`, DRF envelope, health, Celery, JSON logs) | `p0.2-backend-skeleton` | P0.1 | Sonnet | | `/api/v1/health/` all ok; `/api/docs/` lists health; admin login; `make test-be` + `make lint` green | [ ] |
| P0.3 | Frontend shell (4 entries, themes, i18n bn/en, layouts, API client, Vitest/Playwright) | `p0.3-frontend-shell` | P0.1 (‖ P0.2) | Sonnet | | `/officer/` matches mockup in 3 themes × 2 languages; choices survive reload; `make test-fe`, build, e2e green | [ ] |
| P0.4 | Keycloak & authentication (staff TOTP, citizen email OTP, JWT auth, OIDC front end) | `p0.4-keycloak-auth` | P0.2, P0.3 | **Opus** | ★ | Staff forced TOTP enrolment; citizen logs in with emailed code; lockout works; login events stored | [ ] |
| P0.5 | CI & quality gates (GitHub Actions, coverage gates, `make ci`, Dependabot, PR template) | `p0.5-ci` | P0.2–P0.4 | Sonnet | | PR shows all checks green; backend ≥ 80%, frontend shared ≥ 60% | [ ] |

Phase 0 exit check: `docs/prompts/HOW_TO_USE.md` §6.6.

### Phase 1 — Core framework & masters

| ID | Sub-phase | Branch | Needs | Model | ★ | Done when | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P1.1 | Core framework (BaseModel, rules, working calendar, numbering, files/MinIO, audit) | `p1.1-core-framework` | Phase 0 | Sonnet | | PDF upload → MinIO + `core_file` + audit row; `make seed` twice is idempotent; human checks holiday list | [ ] |
| P1.2 | Identity & access (RBAC, roles matrix UI, scoped assignments, `/me/`, `<Can>`) | `p1.2-identity-access` | P1.1 | **Opus** | ★ | Custom role + user created in UI; that user sees only permitted pages and own-zone data | [ ] |
| P1.3 | Geo masters (4 op zones, 75 wards SAMPLE, routes, restricted roads, slow areas, offices) | `p1.3-geo-masters` | P1.2 | Sonnet | | Zone colour change shows in admin, test map and API; wards movable | [ ] |
| P1.4 | Rules, fees & calendar admin (versioned config, Schedule II fees, NID-limit WARN/BLOCK) | `p1.4-rules-fees-calendar` | P1.1, P1.2 | Sonnet | | Future-dated REG_2P change leaves today's quote unchanged | [ ] |

Phase 1 exit check: `HOW_TO_USE.md` §7.5. ADR-014 to ADR-017 written in this phase.

### Phase 2 — Registry

| ID | Sub-phase | Branch | Needs | Model | ★ | Done when | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P2.1 | Person registry (NID encrypt/hash/last4, owner & driver profiles, search, verify modes) | `p2.1-person-registry` | Phase 1 | **Opus** | ★ | Create person; same NID → 409; masked everywhere unless permitted; reveal audited | [ ] |
| P2.2 | Vehicles, ownership, garages & driver assignments (exclusion constraints) | `p2.2-vehicles-garages` | P2.1, P1.3 | Sonnet | | DAY + NIGHT drivers ok; second DAY refused | [ ] |
| P2.3 | Assisted entry wizard (counter application, draft resume) | `p2.3-assisted-entry` | P2.2 (‖ P2.4) | Sonnet (Opus for submit tx) | | Full e-rickshaw entered in one flow; draft resumes; SLA skips Fri/Sat + holidays | [ ] |
| P2.4 | Profiles 360° (vehicle, owner, driver, timeline, driver card PDF) | `p2.4-profiles` | P2.2 (P2.3 recommended) | Sonnet | | Owner with 3 vehicles shows all 3 and the 5-limit meter at 3/5 | [ ] |

Phase 2 exit check: `HOW_TO_USE.md` §8.5.

### Phase 3 — Applications & approval

| ID | Sub-phase | Branch | Needs | Model | ★ | Done when | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P3.1 | Citizen portal: apply & track | `p3.1-citizen-apply` | Phase 2 | Sonnet | | Citizen submits NEW application, sees SUBMITTED with SLA date; neutral NID-link refusal | [ ] |
| P3.2 | Approval engine (policies, tasks, gates, SLA, escalation) | `p3.2-approval-engine` | P3.1 | **Opus** | ★ | Default chain Reviewer → Inspector → Traffic → Approver runs; escalation logged | [ ] |
| P3.3 | Fitness & inspection (checklists, certificate, countersign, PDFs) | `p3.3-fitness` | P3.2 | Sonnet | | Approval blocked until certificate countersigned | [ ] |
| P3.4 | Registration issuance (numbers, plate, QR Ed25519, Blue Book, cycle 1) | `p3.4-issuance` | P3.3 | **Opus** | ★ | Approved application → plate PDF in zone colour, QR resolves to verify API | [ ] |
| P3.5 | Limits, rejection, appeals, TRANSFER/DUPLICATE/CANCEL | `p3.5-limits-appeals` | P3.4 | **Opus** | ★ | 6th vehicle: WARN flags, BLOCK refuses; reject → letter → appeal | [ ] |
| P3.6 | Notifications (email primary, SMS optional mock, in-app bell) | `p3.6-notifications` | P3.2 (P3.5 rec.) | Sonnet | | Every state change logs messages in the right language | [ ] |

Phase 3 exit check: `HOW_TO_USE.md` §9.5.

### Phase 4 — Revenue

| ID | Sub-phase | Branch | Needs | Model | ★ | Done when | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P4.1 | Invoices, dues & annual cycles (`make simulate-days`) | `p4.1-invoices-cycles` | Phase 3 | Sonnet (Opus for cycles) | | Cycle 2 invoice due on anniversary, becomes OVERDUE after due date | [ ] |
| P4.2 | Payment channels (mock, bKash, Nagad, Rocket, SSLCommerz, counter/bank) | `p4.2-payments` | P4.1 | **Opus** | ★ | Duplicate mock callback → one payment, invoice PAID, receipt issued | [ ] |
| P4.3 | Finance operations (reconciliation, refunds maker/checker, counter day) | `p4.3-finance-ops` | P4.2 | Sonnet | | Statement CSV matches; 2 unmatched rows listed | [ ] |

Phase 4 exit check: `HOW_TO_USE.md` §10.5.

### Phase 5 — Insight (demo milestone)

| ID | Sub-phase | Branch | Needs | Model | ★ | Done when | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P5.1 | Status view & KPI layer (`rpt_vehicle_status`, Q1–Q13) | `p5.1-kpi-layer` | Phase 4 | **Opus** | ★ | `GET /reports/questions/` returns all 13 answers; SQL/Python eligibility parity | [ ] |
| P5.2 | Admin & zone dashboards | `p5.2-dashboard` | P5.1 | Sonnet | | Matches mockup; every tile drills down | [ ] |
| P5.3 | Map view (Leaflet/OSM layers, zone badges) | `p5.3-map` | P5.1 | Sonnet | | Layers toggle; badges equal dashboard numbers | [ ] |
| P5.4 | Reports (PDF/XLSX/CSV, saved & scheduled) | `p5.4-reports` | P5.1 | Sonnet | | Monthly revenue exports in Bangla PDF and Excel | [ ] |
| P5.5 | Demo data & demo script (run **after P6.1**) | `p5.5-demo` | P5.2–P5.4 (+P6.1) | Sonnet | | `docs/demo/DEMO_SCRIPT.md` runs end to end | [ ] |

Phase 5 exit check (M1 demo): `HOW_TO_USE.md` §11.5.

### Phase 6 — Field operations & enforcement

| ID | Sub-phase | Branch | Needs | Model | ★ | Done when | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P6.1 | Scan & verify (public verify page, field PWA, offline queue; part of M1) | `p6.1-scan-verify` | P3.4, P5.1 | Sonnet (Opus for offline sync) | | Cancelled vehicle shows REVOKED; offline scans sync once | [ ] |
| P6.2 | Enforcement (violations, evidence, cases, suspend/fine, appeals) | `p6.2-enforcement` | P6.1 | **Opus** | ★ | Suspension makes vehicle ineligible on dashboard immediately | [ ] |
| P6.3 | Complaints & accidents | `p6.3-complaints-accidents` | P6.2 | Sonnet | | Complaint about a Zone গ plate lands in Zone গ queue | [ ] |

Phase 6 exit check: `HOW_TO_USE.md` §12.5.

### Phase 7 — Production readiness (M2)

| ID | Sub-phase | Branch | Needs | Model | ★ | Done when | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P7.1 | Security hardening | `p7.1-security` | Phase 6 | **Opus** | ★ | `SECURITY.md` §9 all ticked; no high findings; zero endpoint coverage gaps | [ ] |
| P7.2 | Performance & scalability | `p7.2-performance` | P7.1 | Sonnet (Opus for partitioning) | | Targets in `DATABASE.md` §15 met on 50k vehicles / 5M scans | [ ] |
| P7.3 | Deployment & operations | `p7.3-deploy-ops` | P7.2 | Sonnet | | Restore drill documented and passed; staging deploy + rollback done | [ ] |
| P7.4 | UAT, data migration, training & go-live | `p7.4-uat-golive` | P7.3 | Sonnet | | UAT signed; sample import clean | [ ] |

Phase 7 exit check: `HOW_TO_USE.md` §13.5. Ask DSCC for servers, hostnames, TLS, backup storage, SMTP, retention periods and legacy data when P7.1 starts.

### Phase 8 — AI assistant (M3)

| ID | Sub-phase | Branch | Needs | Model | ★ | Done when | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P8.1 | Assistant tools & query understanding | `p8.1-ai-tools` | Phase 7 | Sonnet | | Every BUSINESS_RULES §8 question available as a read-only tool | [ ] |
| P8.2 | Local LLM runtime (Ollama/Qwen) & Ask panel | `p8.2-ai-runtime` | P8.1 | Sonnet (Opus for orchestrator) | | Panel answers in Bangla and English | [ ] |
| P8.3 | Evaluation & model choice (ADR-025) | `p8.3-ai-eval` | P8.2 | Sonnet | | ≥ 90% overall, ≥ 85% Bangla, 100% safety, 0 PII leaks | [ ] |

### Phase 9 — Integrations (M4; GPS optional; no EC/BRTA)

| ID | Sub-phase | Branch | Needs | Model | ★ | Done when | Status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| P9.3 | NID ownership summary & DNCC sharing | `p9.3-nid-ownership-intercc` | Phase 7 | Sonnet (Opus for signing) | ★ | Same ownership count everywhere; tampered DNCC file rejected | [ ] |
| P9.1 | GPS devices & ingestion (only if GPS adopted) | `p9.1-gps-ingestion` | Phase 7 | Sonnet | | 200 simulated devices stream; flag off hides everything | [ ] |
| P9.2 | Geofencing, live map & replay (only if GPS adopted) | `p9.2-gps-geofence` | P9.1 | **Opus** | | Leave-zone scenario → one event, alerts, no auto-penalty | [ ] |

## 6. Progress log (newest first)

| Date | Phase.Part | What was done | Status change | Next |
| --- | --- | --- | --- | --- |
| 2026-11-20 | P0.1 merge | Merged `p0.1-repo-docker` into `master` (merge commit 0f2ec8c, --no-ff); final report given | P0.1 merged | P0.2 / P0.3 |
| 2026-11-20 | P0.1 docs | Updated PROJECT_STRUCTURE, CHANGELOG, TODO (P0.1 ticked), STATUS; DATABASE/API/RBAC/BUSINESS_RULES unchanged (no facts changed); `make ci` not yet available (P0.5) | P0.1 `[~]` → `[x]` (unmerged) | Merge, then P0.2/P0.3 |
| 2026-11-20 | P0.1 verify | Ran prompt §7 verify commands (all green, incl. down/up persistence); fixed mail-test.sh so a caller-set EMAIL_MODE overrides .env (stops smoke test sending via Gmail); human confirmed Keycloak login, Mailpit and Gmail mail; decision: keep `master` | P0.1 stays `[~]` until merge | Merge P0.1, then P0.2/P0.3 |
| 2026-11-20 | P0.1 §5.1–§5.9 | Built infra stack (8 services healthy), MinIO from source, Makefile, scripts, smoke test (all PASS, survives down/up), docs; 4 feature commits + docs commit on `p0.1-repo-docker` | P0.1 `[ ]` → `[~]` | Human checks, merge, then P0.2/P0.3 |
| 2026-11-20 | Orientation | Read all project docs and P0.1–P0.5 prompts; verified tools (nothing missing); wrote this complete workplan | none | P0.1 plan (waiting for the human's instruction) |

## 7. Open items

**Decisions needed from the human**
- [ ] Python 3.14.7: approve a new ADR and the resulting changes (Docker image, ruff/mypy targets, CI) and the package-compatibility check at P0.2
- [x] Keep `master` as the main branch (decided 2026-11-20); read "main" as "master" in the playbook
- [ ] Node: keep Node 22 in containers (docs) or move to 24

**Human-only tasks coming up:** Gmail app password (P0.1/P0.4) · authenticator app for TOTP (P0.4) · GitHub repo + branch protection (P0.5) · verify 2026 holiday list (P1.1) · keep PII key/pepper and QR signing key safe (P2.1/P3.4).

**Open questions for DSCC:** see `TODO.md` → "Open questions for DSCC".

**Follow-ups found during work:** see `TODO.md` → "Follow-ups".
