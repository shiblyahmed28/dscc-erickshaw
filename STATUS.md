# STATUS.md — where the project stands

> Updated by the agent at the end of **every** sub-phase, at the end of every phase, and before any session stops with unfinished work. A new session reads this file first. Keep it short: replace old content, don't pile it up (the session log keeps only the last 10 entries).

## Now

| | |
| --- | --- |
| Current phase | Revision R — R0 done, R1 done, R2 3 / 3, R3 3 / 3, R4 2 / 2, R5 3 / 3 (tag `phase-R5`) (14 / 16 R sub-phases); Phase 5 — Insight 3 / 5; Phase 4 — Revenue 1 / 3 (P4.2 and P4.3 come back after R4.2) |
| Last completed sub-phase | R5.3 — Registration card PDF (2026-11-24); phases R2, R3, R4, R5 closed (tags `phase-R2`…`phase-R5`) |
| In progress | — |
| **Next sub-phase** | P4.2 — Payment channels (`docs/prompts/P4.2-payment-channels.md`; keep the paid hook path `invoices._settle`; plate/card print rely on it). **Order changed by the human (2026-11-24) so the plate and card PDFs can be demonstrated first:** R5.1 → R5.2 → R5.3 → P4.2 → P4.3 → R6.1 → P5.4. R5.x gating uses the existing invoice paid status (mock pay works); P4.2/P4.3 must keep the paid hook path (`invoices._settle`). |
| Progress | 27 / 41 sub-phases · Phase 0: 5 / 5 · Phase 1: 4 / 4 · Phase 2: 4 / 4 (tag `phase-2`) · Phase 3: 6 / 6 (tag `phase-3`) · Milestone M1 (demo) needs 28 · Phase 10 (GitHub Actions) planned |
| Git | branch `master` (only branch) · P5.3 commits: see Completed table / `git log` (Refs: P5.3) · P5.2 commits: see Completed table / `git log` (Refs: P5.2) · P5.1 commits: see Completed table / `git log` (Refs: P5.1) · P4.1 commits: see Completed table / `git log` (Refs: P4.1) · P3.6 commits: see Completed table / `git log` (Refs: P3.6), tag `phase-3` · P3.5 commits: see Completed table / `git log` (Refs: P3.5) · P3.4 commits: see Completed table / `git log` (Refs: P3.4) · P3.3 commits: see Completed table / `git log` (Refs: P3.3) · P3.2 commits: see Completed table / `git log` (Refs: P3.2) · P3.1 commits: see Completed table / `git log` (Refs: P3.1) · P2.4 commits: see Completed table / `git log` (Refs: P2.4) · P2.3 commits `f3196a4` (workflow) + `77507c8` (ui) + `56d630b` (docs), pushed · P2.2 commits `4e5c769` (fleet) + `5fad7cc` (ui) + `5a1acae` (docs), pushed · P2.1 commits `94ddf81` (person) + `57ce36c` (ui) + `2c68810` (docs), pushed · P1.4 commits: see Completed table, pushed, tag `phase-1` · P1.3 commits `75f0a63` (geo) + `5de5174` (frontend) + `0efcfca` (docs), pushed · P1.2 commits `0197f73` (iam) + `5a6e0b8` (frontend) + `8d94e60` (docs), pushed · P1.1 commits `6d79c81` (core) + `23f3bb6` (frontend) + `70981c3` (docs), pushed · tag `phase-0` |
| `make ci` on last commit | R5.3: `make ci` stops at `pre-commit` (not installed on this host); every other gate green separately: lint (ruff, mypy, eslint, tsc, prettier), migrations check, backend 1375 tests (full run 1374 passed + 1 expectation fixed and re-run green; coverage gate 80% met), frontend 514 tests, build. e2e not run. GitHub Actions does not exist yet (Phase 10, ADR-029) |

## Next to-do (top 3, from TODO.md)

0. P4.2 payment channels; human: check the R5.3 manual tests (A6 double-sided, CR80 proof, correct the DRAFT rules in Settings → Registration card); check the R5.2 manual tests (print plate A5 and scan QR; Settings → Licence plate; as admin approve a task not yours; save Review and Submit with a 5-seat chassis) and upload a signature for one staff user (Users → profile → Signature) so Settings → Signatory has someone to choose; install `pre-commit` on the host for `make ci`; human: check the R4.2 manual tests (`test_pay_invoice --last`, `/officer/mushak`, enter a BIN, regenerate) and check the R4.1 manual tests (VAT from tomorrow, Tax 15 % then 0, an invoice PDF); `make nidmock-up`, `make nidmock-admin`, `make nidmock-seed` and check the R3.1–R3.3 manual tests; confirm the 30-day police session on the server, run `make e2e` (R1.3 specs unrun), correct and import `docs/geo/derived/areas_draft.xlsx` so address forms have areas, view `preview.html`, confirm wards 7, 63, 73; DSCC's BIN later (R4.2)
0. Deployment: `DEPLOY.md` (compose-only prod stack) is built; run `infra/scripts/smoke-prod.sh` on the target server
1. Then R1.2 (areas master), R1.3 (addresses and map). Reviewer sessions for P3.2, P3.3, **P3.4, P3.5 and P5.1 (mandatory)**, P3.6 and P4.1 recommended; P5.2 and P5.3 recommended; then P5.4 — Reports (plan mode first)
2. Human: generate and back up `QR_SIGNING_PRIVATE_KEY` (and the PII keys); rebuild/restart `backend`, `worker`, `beat` on the new image; reviewer sessions for P2.1 (mandatory, PII), P2.2 and P2.3
3. Human: **check the host disk (96% full; Postgres hit an I/O error)**; set `EMAIL_MODE=mailpit` for dev/e2e (your `.env` has gmail, so events send real mail); DSCC decisions (four pending fees, refund/grace rules, moveable holidays, real BUET-approved models and garage registry)

## In progress (only when a sub-phase is half done)

_(nothing in progress)_

## Completed sub-phases

| ID | Name | Date | Commit | Review | Notes |
| --- | --- | --- | --- | --- | --- |
| R5.3 | Registration card PDF | 2026-11-24 | see `git log` (Refs: R5.3) | self-checked (not ★): backend/frontend suites, lint, rendered A6 and CR80 checked; e2e not run | two-page card A6/CR80, card settings + sanitised rules (DRAFT from the Gazette), shared print gate (`PrintKind`), `fleet/0011`, citizen download, sample signatures for admins (dev), ADR-R-023 |
| R5.2 | Licence plate PDF | 2026-11-24 | see `git log` (Refs: R5.2) | self-checked (not ★): backend/frontend suites, lint, rendered image checked; e2e not run; `make ci` stops at missing `pre-commit` | `fleet_document_print`, plate settings + preview, print gate and fee invoice, citizen download of last print, ADR-R-022; also admin acts on every task and vehicle capacity ≥ 1 |
| R5.1 | Number format & Bangla calendar | 2026-11-24 | see `git log` (Refs: R5.1) | reviewer (phase-reviewer, ★) + backend/frontend suites; e2e not run | global serial `REG-SERIAL`, ward digits, format settings page with preview, Bangla calendar, chassis details in the vehicle tab, ADR-R-021 |
| R4.2 | Mushak-6.3 & VAT reports | 2026-11-24 | see `git log` (Refs: R4.2) | reviewer (phase-reviewer, ★) + backend/frontend suites; e2e not run | `finance_mushak63`, gap-free serial per fiscal year in the paid transaction, PDF with BIN-pending watermark, cancel, register, VAT summary, exports, BIN settings, citizen download |
| R4.1 | VAT & tax engine | 2026-11-24 | see `git log` (Refs: R4.1) | **reviewer (phase-reviewer, ★)** + backend/frontend suites; e2e not run | `finance_tax_setting` (versioned), per-fee flags, line snapshot, `finance/tax.py`, print/info-change fees, citizen and PDF breakdown, Settings → VAT and Tax, ADR-R-018 |
| R3.3 | Mock NID portal | 2026-11-24 | see `git log` (Refs: R3.3) | self-checked (not ★): backend/frontend/nidmock suites, lint, live portal calls; e2e not run | `nidmock/` service (own DB, admin, key, import, 200 synthetic records), `MockNidPortalChecker`, `person_nid_check`, `person.nid_verify`, Verify NID button in review, counter step and profiles, ADR-R-017 |
| R3.2 | Chassis selection in applications | 2026-11-24 | see `git log` (Refs: R3.2) | **reviewer (phase-reviewer, ★)** + backend/frontend suites; e2e not run | server-side auto-fill from the chassis master, reserve at submit (row lock), release on reject/withdraw, USED at issuance, editable setting + audited edits, manual-entry flag + approver add-to-master decision, ADR-R-016 |
| R3.1 | Manufacturer & chassis master | 2026-11-24 | see `git log` (Refs: R3.1) | self-checked (not ★): backend/frontend suites, lint; e2e not run | `fleet_chassismaster` (normalised unique numbers, status lock, never reused), batteries + vehicle battery history, photos, Excel import/rollback, `chassis.*` permissions, Chassis information pages, Replace battery, ADR-R-015 |
| R2.3 | Document/photo viewer | 2026-11-24 | see `git log` (Refs: R2.3) | self-checked (not ★): backend/frontend suites, lint; e2e not run | `DocumentViewer`/`DocumentGallery`, inline 5-min links, `document.view` any zone, documents + photos on application/task/profiles |
| R2.2 | Police role & login-only QR | 2026-11-24 | see `git log` (Refs: R2.2) | **reviewer (phase-reviewer, ★)**: high findings fixed (e2e, api-types, session risk documented), medium fixed; backend/frontend suites | opaque `/q/{token}` + resolver + log, public verify 410, police role, full NID without prompt, Keycloak `officer-long`/`officer-mobile`/Remember Me 30 d, `/verify` app removed |
| R2.1 | Staff profile & signatory | 2026-11-24 | see `git log` (Refs: R2.1) | self-checked (not ★): backend/frontend suites, lint; e2e not run | `iam_staffprofile`/`iam_posting`/`core_setting`, two-tier profile edit, signature validation, signatory setting + preview, fitness sign-off names, Keycloak email sync |
| R1.3 | Addresses and map | 2026-11-24 | see `git log` (Refs: R1.3) | self-checked (not ★): backend/frontend suites, lint; e2e written, not run | `resolve_address`, structured person/garage/application addresses, `AddressFields`, registration area snapshot + officer correction + badge, lookups, map admin-zone toggle/labels/area search |
| R1.2 | Areas master | 2026-11-24 | see `git log` (Refs: R1.2) | self-checked (not ★): `make ci` gates, 62 new backend + 7 frontend tests | `geo_area` + text-box editor with diff, Excel/CSV import with rollback, unlisted queue, map-label draft Excel, ADR-R-014, openpyxl |
| R1.1 | Colour zones, administrative zones, 75 wards, boundaries | 2026-11-23 | see `git log` (Refs: R1.1) | reviewer (phase-reviewer) + `make ci` | wards traced from the zone-map PDF (geodash.gov.bd unreachable; RMS 0.52 m), migration geo/0003, `seed_geo`/`import_ward_boundaries`/`rebuild_zone_geometry`/`export_geo_preview`, ADR-R-013, dev-only PyMuPDF/numpy/scipy |
| R0.1 | Adopt revision, align docs, remove demo data | 2026-11-23 | see `git log` (Refs: R0.1) | self-checked: `make ci`, purge tests; docs only otherwise | `purge_demo_data` + `make purge-demo`, ABOUT.md, ADR-R001…R012, Revision R design in DATABASE/BUSINESS_RULES/RBAC/API/SECURITY, TODO order |
| P5.2 | Admin dashboard & zone dashboards | 2026-11-22 | see `git log` (Refs: P5.2) | self-checked: lint clean, frontend 423, backend suite, tile numbers = questions endpoint, e2e E12 + approvals/fitness/billing; **reviewer session recommended** | Activity/pipeline/zone API, revenue gate, dashboard + zone dashboard + drill-down list, echarts wrapper, filters in the URL, scan timezone fix |
| P5.3 | Map view | 2026-11-22 | see `git log` (Refs: P5.3) | self-checked: lint clean, backend suite, vitest 439, e2e map spec; benchmark skipped by the human; **reviewer session recommended** | Map page with 8 layers, badges, heat/scans, plate search, garage drawer, bbox/zoom simplification + cache, dashboard card click-to-filter |
| P5.1 | Status view & KPI layer | 2026-11-21 | see `git log` (Refs: P5.1) | self-checked: lint clean, 40 ops+reports tests, SQL/Python eligibility parity, scope and cache tests; **full-size benchmark not completed (host disk I/O fault); reviewer session mandatory** | Scan table + `record_scan`, status view and KPI matview, Q1–Q13 selectors, `/reports/` API with cache, interim invoice-based revenue, benchmark command |
| P4.1 | Invoices & annual cycles | 2026-11-21 | see `git log` (Refs: P4.1) | self-checked: lint clean, frontend 405, e2e E5/E6/E8/E9/E10, migrations reversible, Done-when 1–5 shown, invoice PDF viewed, 400-day simulation; **reviewer session recommended** | Invoices from the fee table, application-stage invoice behind `FEE_PAID`, fitness fee gate, cycles 2–12 + jobs + `simulate-days`, dues/invoice API and UI, citizen Dues |
| P3.6 | Notifications | 2026-11-21 | see `git log` (Refs: P3.6) | self-checked: lint clean, notify 28 + frontend 392 tests, migration reversible, Done-when shown, E9 green; **Gmail untested; reviewer session recommended** | Data-driven notify subscriber, bilingual editable templates + rules, audiences, whitelisted contexts, retry/backoff/resend, Gmail caps, mock SMS, bell, Settings → Notifications |
| P3.5 | Limits, rejection & appeals | 2026-11-21 | see `git log` (Refs: P3.5) | self-checked: lint clean, backend 906 / frontend 381 tests, migrations reversible, Done-when 1–6 shown, letters viewed, E5/E6/E8 green; **reviewer session mandatory, pending (concurrency, locks, rank rule)** | NID limit + quota checks (gates, ack, issuance locks), nightly scan, rejection letters, appeals (rank rule, overturn reopens final step), transfer/duplicate/cancel from a registration; declared-regs input and NID e2e open |
| P3.4 | Registration issuance | 2026-11-21 | see `git log` (Refs: P3.4) | self-checked: lint clean, backend 858+ / frontend 368 tests, migrations reversible, Done-when 1–7 shown, PDFs viewed, E5+E7 green; **reviewer session mandatory, pending** | Atomic issuance on approval (number, plate serial, dates on the issue-date rules, Ed25519 QR, Blue Book snapshot, cycle 1), PDFs after commit, eligibility + public verify, registrations API/UI, citizen vehicles, plate search; driver-card QR open |
| P3.3 | Fitness & inspection | 2026-11-21 | see `git log` (Refs: P3.3) | self-checked: lint clean, backend 817 / frontend 359 tests, migrations reversible, Done-when 1–5 shown, PDFs viewed, E5 + E6 green; reviewer session pending | Versioned checklist, inspections with limits stored at inspection time, certificate (PENDING→VALID on Traffic countersign), defect notice, gates `INSPECTION_PASSED`/`FITNESS_COUNTERSIGNED`, Fitness UI, task-screen panel, citizen outcome |
| P3.2 | Approval engine | 2026-11-21 | see `git log` (Refs: P3.2) | self-checked: lint clean, backend 780 / frontend 338 tests, migrations reversible, Done-when 1–6 + concurrency shown on a scratch DB, E5 green (`person`/`rbac`/`shell` flake under load); **reviewer session mandatory, pending** | core.events, policy/steps/tasks with snapshot, parallel/ANY_ONE/ALL/MIN_N, gates, SLA job, escalation, clarification pause, inbox/review/policy editor, citizen question and resubmit |
| P3.1 | Citizen portal | 2026-11-21 | see `git log` (Refs: P3.1) | self-checked: lint clean, backend 732+ / frontend 317 tests, Done-when 1–6 shown on a scratch DB, E4 green (`applications`/`person`/`shell` flake under load); reviewer session pending | Citizen API with object-level security, neutral NID-link refusal, mock form-fee payment, mobile wizard reusing the counter steps, citizen-safe timeline |
| P2.4 | Profiles (360°) | 2026-11-21 | see `git log` (Refs: P2.4) | self-checked: lint clean, backend 700+ / frontend 295 tests, migration reversible, Done-when shown on scratch DB, e2e profiles+fleet green (`shell`/`person` flake under load); reviewer session pending | WeasyPrint PDFs with embedded Bangla font, driver card history, timeline registry, `/search/`, frozen profile payloads, three profile pages, GlobalSearch |
| P2.3 | Assisted entry wizard | 2026-11-21 | `f3196a4` `77507c8` `56d630b` | self-checked: `make ci` green, 673+272 tests, e2e 25/26 (incl. E3 `applications.spec.ts`; `shell.spec.ts` flake pre-exists), migration reversible, Done-when 1–6 shown; reviewer session pending | Application/document/event models, draft + step validation + flags + atomic submit (SLA 30 working days), counter wizard with autosave/resume, My drafts, application list/detail, wizard lookups for the operator role; duplicate chassis flagged without a second vehicle |
| P2.2 | Vehicles & garages | 2026-11-20 | `4e5c769` `5fad7cc` `5a1acae` | self-checked: `make ci` green, 628+248 tests, e2e 25/25 (incl. `fleet.spec.ts`), migrations reversible, Done-when 1–6 + DB-level refusals shown; reviewer session pending | Manufacturers/models, vehicles with normalised unique chassis/motor and photo history, ownership/garage/assignment periods with exclusion constraints, garages/charging/parking on the map with ward detection; all seeded masters are SAMPLE |
| P2.1 | Person registry | 2026-11-20 | `94ddf81` `57ce36c` `2c68810` | self-checked: `make ci` green, 568+227 tests, e2e 23/24 (incl. `person.spec.ts`; `shell.spec.ts` flake pre-exists), migrations reversible, Done-when 1–7 shown; **reviewer session mandatory (PII), pending** | NID AES-256-GCM + HMAC + last4, owner/driver profiles with numbers, POST lookup, audited reveal, verify modes, Owners/Drivers/person UI; ADR-007 updated |
| P1.4 | Rules, fees & calendar admin | 2026-11-20 | `0bb969d` `ec23960` `179f9db` | self-checked: `make ci` green, 520+205 tests, e2e 23/23 (incl. `settings.spec.ts`), `migrate finance zero` reversible; reviewer session pending | Versioning engine (ADR-017), fee table + seed + lookup, rules/fees/calendar APIs and Settings screens, NID WARN/BLOCK switch, CSV calendar import |
| P1.3 | Geo masters | 2026-11-20 | `75f0a63` `5de5174` `0efcfca` | self-checked: `make ci` green, 400+157 tests, e2e 22/22 (incl. `geo.spec.ts`), migrations reversible; reviewer session pending | 4 zones, 75 wards, routes/roads/slow areas (all SAMPLE), derived boundaries, scope validation, Settings → Geography; ADR-016 |
| P1.2 | Identity & access (RBAC) | 2026-11-20 | `0197f73` `5a6e0b8` `8d94e60` | self-checked: `make ci` green, 312+131 tests, e2e E2 + full suite, migration reversible; reviewer session mandatory (prompt) and pending | 81 permissions, 11 roles, scoping, Keycloak-backed user admin; Bangla names need native review |
| P1.1 | Core framework | 2026-11-20 | `6d79c81` `23f3bb6` `70981c3` | self-checked: `make ci` green, 192+93 tests, 3 new e2e, real MinIO check, migrations reversible; reviewer session pending | Rules/calendar/numbering/files/audit + Audit log page + FileUpload; ADR-014/015 |
| P0.5 | Quality gates (local CI) | 2026-11-20 | `9fd1cb0` + `32c026f` | self-checked: `make ci` green; failing test → red; coverage gates proven; reviewer session pending | GitHub Actions moved to Phase 10 (ADR-029) |
| P0.4 | Keycloak & authentication | 2026-11-20 | `c23c997` `1b30598` `bf9dd75` `30380cb` | self-checked (lint, 82+58 tests, 17 e2e incl. TOTP and lockout, smoke); reviewer session pending | Provider 26.7.2-KC26.8.2 matches KC 26.8.2; passwordless citizen flow works; Gmail leg for the human |
| P0.3 | Frontend shell | 2026-11-20 | `48d9712` + `7cb444f` | self-checked (lint, 45+29 tests, 6 e2e, smoke, visual check 3 themes × 2 languages, HMR); reviewer session pending | Vite 8 / React 19 / Tailwind 4; TypeScript 5.9 + ESLint 9 pinned for plugin compatibility |
| P0.2 | Backend skeleton | 2026-11-20 | `4c54fc5` + `5679afc` | self-checked (lint, 29 tests, smoke); reviewer session pending | Python 3.14.10 verified; health + error envelope + `iam.User`; no JWT yet |
| P0.1 | Repository & Docker stack | 2026-11-20 | `dbcfc52` + review-2 fixes (see `git log`, Refs: P0.1) | done twice (2nd review fixed: smoke wait, guarded Makefile targets, profile comment) | 8-service stack healthy; smoke test 34 checks; MinIO built from source |

## Phases

| Phase | Status | Tag |
| --- | --- | --- |
| 0 Foundation | done (5/5) | `phase-0` |
| 1 Core & masters | done (4/4) | `phase-1` |
| 2 Registry | done (4/4) | `phase-2` |
| 3 Applications & approval | done (6/6) | `phase-3` |
| R0 Alignment (Revision R) | done (1/1) | — |
| R1 Geography | done (3/3) | — |
| R2 Users, access, documents | done (3/3) | `phase-R2` |
| R3 Vehicle master & identity | done (3/3) | `phase-R3` |
| R4 VAT & Tax | done (2/2) | `phase-R4` |
| R5 Registration numbers & documents | done (3/3) | `phase-R5` |
| R6 Owner information change | not started | — |
| 4 Revenue | in progress (1/3; P4.2/P4.3 after R4.2) | — |
| 5 Insight (M1 demo) | in progress (2/5) | — |
| 6 Field & enforcement | not started | — |
| 7 Production readiness (M2) | not started | — |
| 8 AI assistant (M3) | not started | — |
| 9 Integrations (M4) | not started | — |
| 10 CI/CD with GitHub Actions | planned (P10.1), start when the human decides | — |

## Blockers / waiting on DSCC or the human

- **Revision R (2026-11-23):** waiting on the human: confirm wards 7, 63, 73 and view the ward preview (R1.1; geodash.gov.bd is unreachable, ask DSCC for official GIS data); DSCC's BIN (R4.2, placeholder until then); official text of the e-rickshaw rules for the card back (R5.3, drafted from S.R.O. 384); DSCC finance to confirm Tax = 0 (R-D34v); new total number of sub-phases.
- **Deferred by the human (2026-11-21):** P4.2 Payment channels and P4.3 Finance operations. Until then the system has no real payments: money is recorded only by the mock and by counter receipt numbers, and P5.x revenue is read from paid invoices (interim, labelled as such). Do P4.2 then P4.3 before the demo milestone M1 and before any production use; `phase-4` is not tagged until both are done.

- Human: set GitHub default branch to `master`.
- Human checks done 2026-11-20: Gmail delivery from Django (`make mail-test`, `EMAIL_MODE=gmail`) and Keycloak admin login both OK. **Still open (human):** Keycloak's login-code mails through Gmail (set `EMAIL_MODE=gmail` in `.env`, `make kc-config`, register a citizen, check the inbox); Keycloak is currently configured for Mailpit.
- Human: your local `.env` is not tracked. For P0.4 I appended these keys to it: `PUBLIC_BASE_URL`, `KEYCLOAK_API_AUDIENCE`, `KEYCLOAK_AUTOPROVISION_STAFF=true` (dev only), a generated `DEV_SEED_PASSWORD`, `KEYCLOAK_VERSION`, `EMAIL_OTP_PROVIDER_VERSION`, and set `COMPOSE_PROFILES=backend,frontend`. Add `VITE_KEYCLOAK_REALM=dscc` and `VITE_APP_VERSION=dev` if you want them explicit (defaults apply).

## Decisions taken during build (link the ADR)

- P1.1 / ADR-014, ADR-015: audit write failure raises only when `AUDIT_RAISE_ON_FAILURE` (DEBUG/test), else logs; calendar = Fri/Sat weekend rule + exception rows; `REG_VALIDITY_YEARS` seeded as two versions (5, then 12 from 2026-11-01); `core` must not import `iam` (permissions moved to `core.permissions`); `iam.User` stays off `BaseModel`; client IP = proxy-appended hop; no file names in audit rows.
- P1.2: `file.upload` added to the catalogue (not for `auditor`); `/me/` scopes = list per code + `all_scope_codes`; `HasPermission` lives in core and `iam` registers the checker; removing an assignment closes its period; one migration `iam/0003_rbac_models`; Keycloak kept (user suggested disabling it and re-adding later in a "phase 11": not done, needs a decision).
- P1.3 / ADR-016: zone boundary derived from wards; all geography shipped is SAMPLE and badged; zone colours must keep white text ≥ 4.5:1 (sample Z2/Z4 darkened); scope ids validated via a registry (`iam` never imports `geo`); one Geography page with tabs; `iam_office` zone FKs by string reference; `geo_ward.admin_zone` nullable.
- P1.4 / ADR-017: versions in effect are never edited (change from a date closes and opens); a version that started today is replaced from tomorrow; back-dating only super admin + reason; past calendar dates locked; four undecided fees seed inactive at 0; FORM from 2026-11-03.
- P2.1 / ADR-007: persons are a city-wide master; NID lookup is POST; reveal needs a reason (10+ chars) and is audited; production refuses to start without `PII_ENCRYPTION_KEY`/`PII_HASH_PEPPER`; the e2e officer temporarily gets the `officer` role.
- P2.2: no new permission codes (they existed); garage logic in `geo` with a string FK to person; vehicle ward scope = current primary garage's ward, zone-less vehicles only for ALL scope and creator; exclusion constraints as raw SQL; FULL-vs-DAY/NIGHT in the service under row locks.
- P2.3: a draft is an Application in DRAFT and nothing is created before submit; new persons' NIDs stay encrypted in `form_data` until submit; duplicate chassis/motor is flagged and no second vehicle is created (user decision); NID count via a registered-counter list; creator always sees their own applications; wizard lookups need only `application.create_counter`; acknowledgement = browser print view.
- R0.1 / ADR-R001…R012: Revision R design adopted (4 colour zones + 10 admin zones, areas, login-only QR, police role, chassis master, mock NID, VAT/Tax + Mushak, 2-digit ward + 5-digit global serial, DSCC plate/card, owner info change); `purge_demo_data` is dev-only (needs DEBUG + `ALLOW_PURGE`).
- ADR-018: Python 3.14 as the runtime: verified in P0.2 (all pins install and tests pass on 3.14.10).
- P0.5 / ADR-029: no GitHub Actions in Phase 0; `make ci` is the single local gate (strict targets, coverage gates 80% backend / 60% frontend `src/shared`); workflows, Dependabot, PR template and badge are Phase 10 (P10.1). Total is now 41 sub-phases.
- P0.4: provider `26.7.2-KC26.8.2` for Keycloak 26.8.2 (no re-pin); citizen flow = Username Form + `email-authenticator-no-enrollment`; `mfa-exempt-e2e` role (dev/test only); user-profile names optional; e2e uses host networking; backend tests force `--ds=config.settings.test`. See ADR-013 (amended).
- P0.3: TypeScript 5.9.3 (typescript-eslint and openapi-typescript cap it) and ESLint 9.39.5 (jsx-a11y supports ≤9) instead of the latest majors; Tailwind v4 CSS-first (no tailwind.config.ts); e2e runs in Docker (Playwright image); Vite HMR uses its own path `/__hmr` through Nginx; Nginx `/` redirects to `/officer/`.
- P0.2: `COMPOSE_PROFILES=backend` is the dev default; `backend` does not wait for Keycloak; `gis.W001` (GDAL 3.6.2) silenced.
- ADR-001 exception: MinIO built from source (upstream no longer publishes images); pinned by commit SHA.
- Single branch `master`; published ports bind to `BIND_HOST` (default 127.0.0.1); realm import dir is `infra/keycloak/realm/`.

## Known gaps / follow-ups

- R0.1: totals ("x/41") exclude the 16 R sub-phases until the human sets the new total; RBAC permission names for Revision R are proposals; purged citizens' Keycloak accounts remain.

- P2.3: reviewer session pending; duplicate-vehicle applications need a Phase 3 resolution (link, return, reject); acknowledgement is a print view, not a PDF; no sidebar quick action; abandoned drafts stay in the dev DB.

- P2.2: reviewer session pending; `operator` can create but not list vehicles; all seeded masters are SAMPLE; no ownership transfer (P3.5) or vehicle status transitions yet; the e2e leaves vehicles/persons/a closed garage per run in the dev DB.

- P2.1: reviewer session mandatory and pending; no photo upload in the Add-person form (use a PHOTO document); `admin` role lacks `person.create/edit/verify_nid`; `shell.spec.ts` flaky; key-rotation command/runbook (P7.1); real NID service (P9.2); the dev `.env` PII keys were generated by me (back them up).

- P1.4: four fees (`DUP_PLATE`, `DUP_BLUE_BOOK`, `TRANSFER`, `LATE_RENEWAL`) await DSCC amounts; grace/refund rules pending; moveable holidays to enter; `affected_deadlines()` is a stub until P3; fee amounts unused until Phase 4; reviewer session pending.

- P1.3: every zone/ward/route/road/slow-area/admin-zone/colour is SAMPLE and must be replaced by DSCC data (see ADR-016 and README "Geography"); area-code hook inert until P3.4; map tiles need internet (dev OSM); reviewer session for P1.3 pending. (Inactive rows, admin-zone write UI and the frontend image rebuild were fixed in the P1.3 follow-up commit.)
- P1.2: Bangla names of permissions/roles are my draft (review); zone/ward ids unvalidated until P1.3; offices list needs `page.settings`; auth events not audited; e2e leaves a disabled test user and role per run in the dev DB; reviewer session for P1.2 is mandatory and pending.
- P1.1: the six fixed 2026 holidays are unverified (`verify` flag) and moveable ones are missing; audit-write alerting and DB grants wait for P7.1; frontend uses hand-written API types until `make api-types` gets real endpoints; one leftover `minio-check.pdf` in the dev DB; the full e2e suite was not re-run after P1.1 (only the new spec).
- Not verified by the agent: Keycloak code mails through Gmail (human); a full `make nuke` fresh start (deletes volumes: ask first). The realm import was verified on a fresh throwaway Keycloak; `kc-config` and `seed-dev-users` on the live stack.
- Auth: the code-mail subject cannot contain the code (provider limitation); the Username Form's "invalid user" message reveals whether an address is registered; auth events are not in the audit log yet (P1.1).
- Cold start: MinIO source build ~17 min exceeds the prompt's ~3 min target (accepted exception).
- Frontend: `@tanstack/react-table` is the new v9 major (installed only); ESLint 9 is flagged unsupported by npm (revisit when jsx-a11y supports 10); the Playwright image is ~2 GB (CI cache in P10.1 in P0.5).
- Dev machine: disk I/O saturates during big image pulls/exports and Docker then leaves half-created containers: wait for I/O to settle, then re-run `make up`.
- GDAL 3.6.2 (`gis.W001`) and unexercised prod image: see TODO follow-ups (P7.1).
- Dev machine note: a big image export saturated disk I/O (iowait 70%) and left half-created containers; wait for I/O to settle before re-running `make up`.
- MinIO upstream is archived (no security fixes): decide before P7.1. Cold MinIO build ~17 min: the future CI must cache it (P10.1).
- Nothing is verified remotely until Phase 10: run `make ci` before every commit (stack must be up). e2e stays separate (`make e2e`).
- Per-phase follow-ups are listed in `TODO.md` → Follow-ups (CI-related ones now point to P10.1).

## Session log (last 10)

| Date | Sub-phase | What happened |
| --- | --- | --- |
| 2026-11-24 | Phase R5 | Closed and tagged `phase-R5`. |
| 2026-11-24 | R5.3 | Card built (settings, rules sanitiser + Gazette draft, gate refactor, template A6/CR80, UI, tests); added dev sample signatures for the seeded admins. |
| 2026-11-24 | R5.2 | Plate print built (model, settings, gate, template, UI, tests); fixed capacity 2-or-4 and admin-acts-on-every-task at the human's request; baseline backend run was stopped. |
| 2026-11-24 | R5.1 | Built and reviewed; also chassis details shown in the vehicle tab, capacity from chassis seats, seeded admins. Session closed by the human. |
| 2026-11-24 | Phases R2, R3, R4 | Closed and tagged; also: admin holds all permissions, seeded admins, capacity from chassis seats, order changed to R5.x before P4.2/P4.3. |
| 2026-11-24 | R4.2 | Mushak-6.3 built on master (an unseen kilocode clone had its own R4.2; ignored by the human's decision, its empty table dropped). |
| 2026-11-24 | R4.1 | built tax setting + line snapshot + calculation engine, fee flags, print/change fees, API, settings page, citizen/PDF breakdown; updated ~30 tests for new totals; reviewer; docs |
| 2026-11-24 | R3.3 | built the nidmock service (models, matching, API, import, admin, tests), Compose/Nginx/Make wiring, main-system adapter, model, service, endpoints, Verify NID UI in three places, tests, docs |
| 2026-11-24 | R3.2 | asked the seats question (human: seats include the driver), built fleet/workflow links, server-side fill, reserve/release/used, editable setting, approver decision, UI, tests (found 3 bugs), reviewer, docs |
| 2026-11-24 | R3.1 | built chassis/battery models + migration, services, import/rollback, API, permissions + rule, settings pages, import dialog, battery history, tests (found seat-0 bug), docs |
| 2026-11-24 | R2.3 | inline file links + document.view, viewer/gallery components, wired into application/task/profiles, profile payload documents + header photo, tests |
| 2026-11-24 | R2.2 | built token targets/resolver/log, retired verify, police role, NID display, Keycloak clients + configure.sh, `/q` page, nginx redirect; reviewer found stale e2e, types, session risk; fixed; docs |
| 2026-11-24 | R2.1 | built profile/posting/setting models, services, API, signatory, fitness sign-off, My profile + admin tabs + signatory page, tests, docs |
| 2026-11-24 | R1.3 | resumed an uncommitted backend start; built lookups, garage/citizen/profile fields, map endpoints, `AddressFields`, review panel, map layers/search, tests, docs |
| 2026-11-24 | R1.2 | built areas model/services/API, map-label extraction + draft Excel, Areas and Unlisted tabs, tests, docs; committed |
| 2026-11-23 | R1.1 | geodash unreachable → human chose PDF tracing; built tracing, seed, commands, migration, frontend fields, tests (backend 1084), reviewer, tracking; committed |
| 2026-11-23 | R0.1 | Pre-flight, merged `_merge/`, wrote design sections/ADRs/ABOUT.md, built `purge_demo_data` (fixed TRUNCATE FK limits), ran it after the human's yes, tracking, `make ci`, commit |
| 2026-11-22 | P5.2 | Planned (echarts only, revenue gate), built activity/pipeline/zone API and the dashboard UI, screenshot QA in 3 themes × 2 languages; found a UTC-vs-Dhaka bug in scans around midnight; docs, `make ci`, commits |
| 2026-11-22 | P5.3 | Planned, built map endpoints and the `/map` page, screenshot fixes (popup width, badge overflow), docs, `make ci`, commits |
| 2026-11-22 | (deploy) | Compose-only production stack (`docker-compose.prod.yml`, single origin, one-shot migrate/seed/keycloak-config/bootstrap-admin), `DEPLOY.md` (zip, scp, SSH tunnel), `MANUALS.md`, `make package`, smoke script; found and fixed missing `packaging` dep and Keycloak 503 during import; deployed to the VM with self-signed HTTPS, admin role script in DEPLOY.md §6 |
| 2026-11-21 | P5.1 | Planned (skipping P4.2/P4.3 by decision), built scans/views/selectors/API/cache/benchmark; caught an invalid benchmark and a slow view and fixed both; a host disk I/O fault stopped the full-size run; docs, `make ci`, commits |
| 2026-11-21 | P4.1 | Planned (asked about the counter receipt and the fitness-fee rule), built invoices/cycles/jobs/API/UI/E10; found E5 broken by inbox pagination from leftover e2e tasks; verified with a rolled-back 400-day simulation; docs, `make ci`, commits |
| 2026-11-21 | P3.6 | Planned, built notify (models, rendering, audiences, retry, caps, API, bell, settings UI, E9); found `.env` is on gmail (real mail sent from dev runs); verified on dev DB; docs, `make ci`, commits, tag `phase-3` |
| 2026-11-21 | P3.2 | Planned, asked about resubmission scope, built events/models/engine/API/UI, verified Done-when on a scratch DB, found the inspector/traffic view gap; docs, committed |
| 2026-11-21 | P3.1 | Planned, built citizen services/API/portal, verified on a scratch DB, fixed e2e upload assertion; docs, committed |
| 2026-11-21 | P2.4 | Planned, built (PDF engine, card history, timeline, search, profiles, UI), verified on a scratch DB; fixed search-button name clash, NID cache-key and digit bugs; docs, committed |
| 2026-11-21 | P2.3 | Planned (plan mode), asked the user about duplicate vehicles, built models/steps/services/API/wizard UI/e2e E3; verified Done-when on a scratch DB, `make ci` + e2e green; fixed save-on-blur, shift and submit-race bugs; docs/tracking, committed |
| 2026-11-20 | P2.2 | Planned (plan mode), built models/constraints/services/API/UI/e2e; verified Done-when on a scratch DB, `make ci` + e2e green; fixed Bangla duplicate message and ward-override rule; docs/tracking, committed |
| 2026-11-20 | P2.1 | Planned (plan mode), built crypto/models/services/API/UI/e2e; found empty dev PII keys via e2e; verified Done-when on a scratch DB, `make ci` green; docs/ADR-007/tracking, committed |
| 2026-11-20 | P1.4 | Planned, built versioning engine, fees, rule/fee/calendar services + APIs, Settings UI and e2e; verified Done-when on a scratch DB, `make ci` + e2e green; docs/ADR-017/tracking, committed, tagged `phase-1` |
| 2026-11-20 | P1.3 | Planned (plan mode), built geo models/services/sample generator/seeds, scope-validation registry, API + public zones, Leaflet map and Settings → Geography, e2e; fixed toast/remount race and contrast rounding bug; verified, docs/tracking updated, committed |
| 2026-11-20 | P1.2 | Planned (plan mode), built models/registry/seeds, access + scoping, Keycloak-backed user admin and API, frontend (users, roles matrix, offices, login history, guards), e2e E2; fixed e2e Keycloak screen order; docs/tracking updated, committed |
| 2026-11-20 | P1.1 | Planned (plan mode), built core models/rules/calendar/numbering/files/audit and the audit page + FileUpload, verified (real MinIO, 50-thread numbering, reversible migrations, e2e), docs/tracking updated, committed |
| 2026-11-20 | P0.5 | Plan approved (GitHub Actions deferred to Phase 10); built `make ci` + strict targets + coverage gates, proved them (failing test, skipped suite, stopped service), added P10.1 prompt/ADR-029 and updated docs; committed after approval and tagged `phase-0` |
| 2026-11-20 | P0.4 | Planned (plan mode), built Keycloak image/realm/theme, backend JWT auth + endpoints + login-event sync, frontend OIDC; fixed issues found by real-browser e2e (kc-admin-api scope, user-profile names, token-getter race, preference-sync race, i18n key clash); verified, docs/tracking updated, committed |
| 2026-11-20 | P0.3 | Planned (plan mode), built frontend shell, fixed issues found by e2e/visual check (Vite allowedHosts, HMR path, mobile menu, redirect port), verified, docs/tracking updated, committed |
| 2026-11-20 | P0.2 | Planned (plan mode), built backend skeleton, verified on Python 3.14, docs/tracking updated, committed |
| 2026-11-20 | P0.1 | Second (fresh-session) review: fixed smoke wait, Makefile guards, `.env.example` profile comment; re-ran Verify green; committed with tracking |
| 2026-11-20 | P0.1 | Built, verified, reviewed and fixed; switched to single-branch `master` workflow (v2 docs copied in, uncommitted at this point); pushed `master` |
