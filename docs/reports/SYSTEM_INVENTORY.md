# SYSTEM_INVENTORY — DSCC E-Rickshaw system as built

> **Read-only inventory taken on 2026-11-30.** Branch **`kilocode`** at `fc60c36` (16 commits ahead of `master` = `9afa9be`: W8.1–W11.1 and three small fixes), **with about 3,200 lines of uncommitted work** (36 modified files + untracked `NEW_DEPLOY.md`, `frontend/src/features/reports/{api/,pages/ReportBuilderPage.tsx,pages/RevenueByPayeePage.tsx,reports.test.tsx,types.ts}`). The human chose to inventory this state, including the W* prompts.
>
> **Supersedes** the inventory of 2026-11-25 (`64cbaa5`, taken on `master` before Revision W). That one is in git history.
>
> **Nothing was changed:** no code, data, migration or config. The commands that were run wrote only test databases, build output and the e2e test rows that `make e2e` always creates.
>
> **Sources:** the .md files, `git log`/tags, the code, the live dev stack (read-only `manage.py shell` counts, `showmigrations`, OpenAPI export), and `make ci` + `make test-fe-ci` + `make build-fe` + `make e2e` run today. Five read-only sub-agents swept the code; their key claims were checked in the code before use.
>
> **Conventions:** where docs and code disagree, the code is trusted and the row is marked **⚠ docs≠code**. Secrets and personal data are not shown; env files and `admin_credentials.md` were **not opened**.

---

## 1. Summary

1. **State:**
   - Phases 0–3, R0–R5 and **Revision W phases W0–W7 are built, closed and audited** (tags up to `phase-W7-audited`).
   - W8.1–W11.1 were built afterwards on `kilocode` in smaller commits, with no green `make ci`, no audit and no tag. W11.1 is partly uncommitted.
   - W12.1/W12.2 are not started. The old P4.3, P5.4/5.5, P6, P8, P9, R6 and R7 prompts are superseded by Revision W.
2. **Works end to end on the dev stack (mock payments):**
   - Citizen sign-up (email or mobile + OTP + password) → **Buy Form (100 BDT, number on payment)** → Form-1 with Bangla PDF.
   - Fitness fee to the treasury → police booking → inspection (manufacturer-vs-applicant comparison) → traffic countersign → Form-4.
   - Registration fee (8,000/10,000 + VAT) → DSCC verification → CRO decision within the 30-working-day clock.
   - Atomic issuance (number, plate, card, Blue Book, login-only QR) → OTP handover → COLLECTED.
   - Also: manufacturer portal and two-step chassis approval, payees with VAT and Mushak-6.3 per payee, refunds, reconciliation, notification matrix, police dashboard and map, two portal ports, police branding. `make simulate-application` reached COLLECTED at the W7 exit.
3. **Architecture:**
   - Django 5.2 / Python 3.14 monolith with 14 apps, **104 tables + 3 views, 106 migrations (none pending), 439 API paths / 550 operations, 125 permissions, 18 roles**.
   - React 19 portals: officer `:8090`, citizen `:8080`, plus a placeholder field app.
   - Keycloak 26.8 (staff password + TOTP; citizens password), Celery (18 beat jobs), MinIO, PostGIS, and a mock NID service.
4. **`make ci` is red:** backend **33 failed** / 2001 passed (coverage 92.61 %). Lint, hygiene, migrations, frontend (628 passed) and the build are green. **`make e2e`: 16 failed / 27 passed.**
5. **Biggest new bug:** since W10.2, **creating, editing or NID-verifying any person who is not a driver returns HTTP 500** (`person/serializers.py:148`). This alone breaks the counter wizard and many e2e specs.
6. **Other regressions from W9.2/W10:**
   - 12 migrations no longer reverse (enforcement seed migration).
   - `purge_demo_data` fails on `person_driver_licence`.
   - The driver-licence endpoint needs a permission that is not registered, so nobody can apply.
   - Several count tests were not moved to the new totals.
7. **⚠ docs≠code:** TODO.md ticks W8.2, W9.1, W9.2, W10.1 and W10.2 as done, but the code is **backend only or partial**:
   - no UI for the W8.1 services (owner, vehicle/battery, driver change), driver licences, enforcement cases, evidence or accidents;
   - the one enforcement page has a dead link and a blank column;
   - no reinstate, no REN- renewal number.
   STATUS.md's lint and test numbers are stale.
8. **Integrations are mock:** all 12 online payment channels go through the mock gateway (8 have no adapter at all), SMS is a mock outbox, push has no provider, NID is a mock portal. Gmail egress fails on the public demo.
9. **Data and personal data:** the dev DB holds synthetic demo data (58 applications, 9 registrations, 52 persons). **2 persons have NIDs that do not start with 999** since `fc60c36` dropped the synthetic-NID rule, so real personal data cannot be ruled out.
10. **Gap check against the new requirements:** 11 of 16 exist, 5 are partial (SMS, payment channels, enforcement UI, report builder uncommitted, post-registration services UI), none missing. Before any redesign: fix the five regressions, commit/merge `kilocode`, correct TODO/STATUS/DATABASE.md, and build the missing UIs.

---

---

## 2. Build status per prompt

Legend:
- **DONE**: built, committed, tests exist.
- **PARTIAL**: built, but parts are missing or uncommitted.
- **NOT STARTED**: nothing built.
- **DONE DIFFERENTLY**: built, but it differs from the prompt text.
- **SUPERSEDED**: the prompt carries "Superseded by Revision W … Do not build"; the status says what replaced it.

Evidence = commit hashes and paths. Where TODO.md/STATUS.md and the code disagree, the code wins and the row is marked **⚠ docs≠code**.

### 2.1 Phases 0–10 (P prompts)

| ID | Title | Status | Evidence | Missing / different |
| --- | --- | --- | --- | --- |
| P0.1 | Repository & Docker stack | DONE | `bd9b81e`, `e1c00e8`, `6b133e1`, `dbcfc52`; `docker-compose.yml`, `Makefile`, `infra/` | MinIO built from source (~17 min cold build, upstream archived) |
| P0.2 | Backend skeleton | DONE | `4c54fc5`; `backend/config/` | – |
| P0.3 | Frontend shell | DONE | `48d9712`; `frontend/src/apps/{officer,citizen,field}` | the `verify` app was removed in R2.2 |
| P0.4 | Keycloak & auth | DONE DIFFERENTLY | `c23c997`, `1b30598`, `bf9dd75`; `infra/keycloak/` | the citizen email-code flow was replaced by username + password (W2.1, ADR-W-016); the flow is still in the realm, unbound |
| P0.5 | Quality gates (local CI) | DONE | `9fd1cb0`; `make ci` | GitHub Actions moved to P10.1; `pre-commit` now installed in `.tools/` (`make setup-dev`) |
| P1.1 | Core framework | DONE | `6d79c81`; `apps/core/` | audit DB grants deferred to P7.1 |
| P1.2 | Identity & access | DONE DIFFERENTLY | `0197f73`; `apps/iam/` | reshaped by W1.1: organisations, role kinds, 18 roles instead of 11, 125 permissions instead of 81 |
| P1.3 | Geo masters | DONE DIFFERENTLY | `75f0a63`; `apps/geo/` | the sample geography was replaced by R1.1 (traced wards) |
| P1.4 | Rules, fees & calendar admin | DONE | `0bb969d`; `core/versioning.py`, `finance/fees.py` | 4 fees still inactive at 0; moveable holidays not entered |
| P2.1 | Person registry | DONE | `94ddf81`, `3b47f65`; `apps/person/` | reviewer session (PII) still marked pending in STATUS.md; no key-rotation command |
| P2.2 | Vehicles & garages | DONE | `4e5c769`; `apps/fleet`, `apps/geo` | – |
| P2.3 | Assisted entry wizard | DONE DIFFERENTLY | `f3196a4`; `workflow/steps.py`, `features/applications` | the counter flow now starts with the W5.2 Buy Form (sell the form, then Form-1); acknowledgement is a print view |
| P2.4 | Profiles 360° | DONE | `067bedb`, `8bfb543`; `fleet/profiles.py`, `features/profiles` | – |
| P3.1 | Citizen apply & track | DONE DIFFERENTLY | `639ad3b`; `apps/citizen` | reshaped by W5.2/W5.3 (buy form, Form-1, tracker) and W2.1 (accounts) |
| P3.2 | Approval engine | DONE DIFFERENTLY | `dbca1e0`; `workflow/engine.py` | extended by W5.1 to stages (PAYMENT/BOOKING/SYSTEM), status history, checks, clock; reviewer session still pending in STATUS.md |
| P3.3 | Fitness & inspection | DONE DIFFERENTLY | `1cf4835`; `apps/compliance` | reshaped by W6 (police divisions, booking, context panel, countersign rules, Form-4) |
| P3.4 | Registration issuance | DONE DIFFERENTLY | `ab942fd`; `workflow/issuance.py` | Ed25519 QR replaced by opaque login-only token (R2.2); number format by R5.1; first plate and card free and OTP handover (W7.2) |
| P3.5 | Limits, rejection & appeals | DONE | `b0b894d`; `workflow/limits.py`, `requests.py`, `appeals.py` | TRANSFER, duplicates and cancel still run on this P3.5 path (W8.1 kept it); `declared_regs_other_cc` has no UI |
| P3.6 | Notifications | DONE DIFFERENTLY | `dd32013`; `apps/notify` | extended by W2.2 (matrix, SMS interface, push placeholder) |
| P4.1 | Invoices & annual cycles | DONE | `ee628ac`, `880dc9c`; `finance/invoices.py`, `compliance/cycles.py` | the print lines on registration/renewal invoices were removed (W0.2/W7.2) |
| P4.2 | Payment channels | PARTIAL | `a4919ea`; `finance/payments.py`, `integrations/payments/` | only mock, counter, pay order and bank slip work; bKash/Nagad/Rocket/SSLCommerz are structure only (`TODO(PAYMENT-DOCS)`); the 8 bank/EkPay/DBBL channels added by W3.1 have no live adapter |
| P4.3 | Finance operations | SUPERSEDED → W3.2 | `af86d92` | refunds, reconciliation and counter day built in W3.2; `finance/mushak.py:438` refund VAT is still 0 (`TODO(P4.3)`) |
| P5.1 | Status view & KPI layer | DONE | `657acba`, `2335d34`; `apps/reports` | full-size benchmark never completed; KPI view rebuilt for the W5.1 states (`reports/0003`) |
| P5.2 | Admin dashboard | DONE | `3024689`, `2bae039` | revenue now comes from payments (W3.2) |
| P5.3 | Map view | DONE | `275fc77`, `92b9a5c` | benchmark skipped by the human |
| P5.4 | Reports | SUPERSEDED → W11.1 | see W11.1 | – |
| P5.5 | Demo data | SUPERSEDED → W12.1 (not started) | – | no `seed_demo` command |
| P6.1 | Scan & verify | SUPERSEDED (no W replacement) | `ops_field_scan`, `record_scan()` only | field PWA is a placeholder ("arrives in P6.1") |
| P6.2 | Enforcement | SUPERSEDED → W10.1 | see W10.1 | – |
| P6.3 | Complaints & accidents | SUPERSEDED → W10.2 (accidents only) | see W10.2 | no complaints; the `CMP` sequence is defined and unused |
| P7.1 | Security hardening | NOT STARTED | – | – |
| P7.2 | Performance | NOT STARTED | – | ⚠ commit `9afa9be` is titled "Phase 7.2 Done" but contains TODO fixes (form-fee reversal, outbox purge, renewal tweaks), not P7.2 work |
| P7.3 | Deployment & operations | PARTIAL | `e8b90c1`, `7fee957`, `6019138`; `docker-compose.prod.yml`, `DEPLOY.md` (§12 Revision W), uncommitted `NEW_DEPLOY.md` | pulled forward (ADR-032); `.12` public demo exists (STATUS.md); no backups/monitoring/restore drill |
| P7.4 | UAT & migration | NOT STARTED | – | – |
| P8.1–P8.3 | AI assistant | SUPERSEDED | `assistant.use` permission only | – |
| P9.1–P9.3 | GPS, geofencing, NID ownership / DNCC | SUPERSEDED | `intercc` mock adapter, `gps.*` permissions only | – |
| P10.1 | GitHub Actions | NOT STARTED | no `.github/` | – |

### 2.2 Revision R (R prompts)

| ID | Title | Status | Evidence | Missing / different |
| --- | --- | --- | --- | --- |
| R0.1 | Adopt revision, purge demo data | DONE | `11a62a3`; `core/management/commands/purge_demo_data.py` | – |
| R1.1 | Colour zones, admin zones, 75 wards | DONE | `e7d8e54`; `geo/management/commands/*` | traced from the PDF zone map; wards 7, 63, 73 by judgement, awaiting DSCC GIS data |
| R1.2 | Areas master | DONE | `b849725`; `geo.Area`, `import_areas` | 632 areas in DB; Bangla names incomplete |
| R1.3 | Addresses and map | DONE | `985cceb`; `geo/address.py`, `features/geo/address/AddressFields.tsx` | area → ward → zone fill works in the form (see §10.4) |
| R2.1 | Staff profile & signatory | DONE | `125e6a1` | only 1 `iam_staffprofile` row, 0 postings in the dev DB |
| R2.2 | Police role & login-only QR | DONE DIFFERENTLY | `1759808`; `fleet/qr*.py`, `ops_qr_resolution` | the single "police" role was split into 7 police roles in a Police organisation (W1.1) |
| R2.3 | Document/photo viewer | DONE | `043b76b`; `DocumentViewer` | – |
| R3.1 | Manufacturer & chassis master | DONE DIFFERENTLY | `4e9a76e`; `fleet/chassis_*` | extended by W4.1/W4.2 (manufacturer portal, batches, two-step review) |
| R3.2 | Chassis selection in applications | DONE | `172695b` | Form-1 search now only approved + licensed chassis (W4.2) |
| R3.3 | Mock NID portal | DONE DIFFERENTLY | `2ff8bcf`, `5619e9e`, `fc60c36`; `nidmock/` | ⚠ `fc60c36` (kilocode, outside any prompt) removed the "NIDs start with 999" rule that every W prompt requires ("Synthetic data only (NIDs start with 999)"); README and `make nidmock-seed` text still say 999 |
| R4.1 | VAT & Tax engine | DONE | `0336568`; `finance/tax.py` | Tax 0 awaits DSCC finance |
| R4.2 | Mushak-6.3 & VAT reports | DONE DIFFERENTLY | `7c2b490`; `finance/mushak.py` | per-payee serials (W3.1); BIN placeholder; refund VAT 0 |
| R5.1 | Number format & Bangla calendar | DONE DIFFERENTLY | `8776e17`; `fleet/numbering_format.py` | stored in `core_setting` (effective-dated since `703ac1e`), not a `fleet_number_format` table |
| R5.2 | Licence plate PDF | DONE DIFFERENTLY | `7936c0c`, `bb540df` | first print free; Form-3 template added (W7.2) |
| R5.3 | Registration card PDF | DONE | `cb751c6` | rules text is a Gazette draft |
| R6.1 | Owner information change | SUPERSEDED → W8.1 | – | `OWNER_INFO_CHANGE` fee is still seeded and active and never charged |
| R7.1 | Seat capacity 2/4 + registration-fee stage | SUPERSEDED → W0.2/W5.1/W7.1 | DB CHECK `fleet_vehicle_capacity_2_or_4`, REG_FEE stage | delivered by Revision W |

### 2.3 Revision W (W prompts, `docs/REVISION_W.md`)

| ID | Title | Status | Evidence | Missing / different |
| --- | --- | --- | --- | --- |
| W0.1 | Clean baseline, data reset, area list | DONE | `4386e3b`, `703ac1e` | – |
| W0.2 | Re-baseline the docs | DONE | `f1c9f8e` | ⚠ DATABASE.md has drifted again since then (§5.6) |
| W1.1 | Organisations, scoped roles, admins ★ | DONE | `c98315d`, `a8c7db4`, tag `phase-W1-audited` | dev DB has leftover `zone_clerk_*` roles |
| W1.2 | Master settings split | DONE | `2695651` | Manufacturer organisation has no settings group (not asked) |
| W1.3 | Police branding, header box, two ports | DONE | `dfda86c`; `shared/layout/OrgBrand.tsx`, `headerDetails.ts`, `infra/nginx/dev.conf.template` | production two-origin setup not tested on a server |
| W2.1 | Citizen accounts ★ | DONE | `512832f` | second-mobile sign-in needs Keycloak changes (W2.1 gap 1) |
| W2.2 | Notification matrix, SMS adapter, push placeholder | DONE | `acc171f`, `d759329` | no seeded SMS/push texts; no push provider |
| W3.1 | Payees and channels ★ | DONE | `5c5617c`, `6b6b095` | channels are mock (no bank adapters) |
| W3.2 | Refunds, reconciliation, day-close ★ | DONE | `af86d92` | refund VAT on Mushak report still 0 |
| W4.1 | Manufacturer portal | DONE | `8af6fcc`, `a690c17`, `6e8d1c6` | – |
| W4.2 | Chassis approval | DONE | `96d1e1d` | no SLA for chassis review steps |
| W5.1 | Workflow engine for the new flow ★ | DONE | `26d06fa`, `8f7dd0d`, `19d5637` | duplicated service-effect block in `engine.complete_application` (§6.3) |
| W5.2 | Buy Form | DONE | `ca1b019` | – |
| W5.3 | Form-1 (Schedule I) + Bangla PDF | DONE | `f2189e9`, `2343c43` (super admin), `8c555b4` | Bangla-only checked on the server only (no client-side hint before save) |
| W6.1 | Police divisions, routing, slots, booking | DONE | `1489d0f` | ward → division map seeded by judgement (`needs_review` on all 75) |
| W6.2 | Inspection, countersign, Form-4 ★ | DONE | `fc88c6a` (⚠ titled "phase w6.1"), `7460cea` | Form-4 is bilingual, not Bangla-only |
| W6.3 | Fitness renewal, police dashboard and map | DONE | `2247b78`, `0b4e19b` | inspection places have placeholder coordinates |
| W7.1 | Registration fee, DSCC verification, CRO ★ | DONE | `741638b` | – |
| W7.2 | Issuance, Form-3, OTP handover | DONE | `bb540df`, `cad6195` | Form-3 checked by text, not against the printed Gazette |
| W8.1 | Services after registration | **PARTIAL** (`[~]` in TODO.md) | `79310c5`; `workflow/service_requests.py` | **(1)** ⚠ **no UI**: nothing in `frontend/src` calls `/fleet/registrations/{id}/service-requests/` or offers OWNER/VEHICLE/DRIVER_CHANGE; **(2)** confirmed defect: battery change drops capacity/voltage/brand and writes history only when a serial is given; **(3)** TRANSFER stays on P3.5 although the prompt title lists it |
| W8.2 | Yearly renewal, dues, suspend/cancel | PARTIAL ⚠ docs≠code (TODO.md says `[x]`) | `dd72c2c`, `c868779` | renewal invoices not linked to a REN- request number; **no reinstate**; `registration.service_done` not catalogued |
| W9.1 | Garage management | PARTIAL ⚠ docs≠code | `eed387b` | built: occupancy, over-capacity flag, block setting (wired, `fleet/services.py:668`, although TODO.md says not wired); **no garage photo upload UI** (the field `geo_garage.photo_file` exists) |
| W9.2 | Driver licence management | PARTIAL ⚠ docs≠code (TODO.md says `[x]`, "Gaps: none") | `0d3c076`, `1e3b22e`; `person/licences.py`, `person_driver_licence` | **backend only**: no page or button calls `apply-licence` or `licence-pdf`; 0 licences in DB |
| W10.1 | Enforcement: Rule 19 cases ★ | PARTIAL ⚠ docs≠code | `94b2748`, `1bb16d1`; `apps/enforcement/` | backend done (10 offence types, cases, evidence, fines → treasury); **frontend is one 116-line list page**: no filing, evidence, settle/forward or fine screens. Bugs: a row click goes to `/enforcement/<case_no>`, which is not a route (404); the title column reads `title_bn/en`, which the serializer does not return (blank). `apps/enforcement/` has **no `__init__.py`** (namespace package). Not reviewed by `phase-reviewer` although ★ (no review line in TODO.md) |
| W10.2 | Accidents, violation history | PARTIAL ⚠ docs≠code | `4b7fb0c`, `02c7058` | backend done; no accident UI; `violation_count`/`accident_count` are never shown in the frontend |
| W11.1 | Reports and report builder | **PARTIAL** (`[~]`, uncommitted) | `7287c24`, `a0d9d56` + uncommitted `reports/*`, `ReportBuilderPage.tsx`, `RevenueByPayeePage.tsx`, `reports.test.tsx` | 4 builder views have no serializer in OpenAPI (§4.11); human checks pending |
| W12.1 | New demo data and demo script | NOT STARTED | – | – |
| W12.2 | Full end-to-end check and audit | NOT STARTED | – | – |

**Summary:**
- **P/R prompts:** 28 of the 41 original and 14 of the 16 R sub-phases are built. The rest are superseded or not started.
- **W prompts:** 19 of 28 are fully done; 7 are partial; 2 are not started.
- **Phase tags** end at `phase-W7-audited`. Nothing from W8 onwards is tagged, audited or merged to `master`.
- **⚠ Docs≠code:** TODO.md ticks W8.2, W9.1, W9.2, W10.1 and W10.2 as `[x]`. The code shows they are backend-only or missing parts. These five were built on `kilocode` in smaller commits, without the ★ review that W10.1 requires and without a `make ci` record.

---

## 3. Work done outside the prompts

### 3.1 Commits without a prompt reference (no `Refs: <ID>`), or with a made-up reference

223 commits in total. Docs-only and plan-approval commits are left out (`860f3e1`, `2b80c46`, `56395f6`, `6a04fb5`, `402d3d1`, `3255eaa`, `42b7894`, `64cbaa5`).

| Commit | What it does | Where | Finished? |
| --- | --- | --- | --- |
| `10b0de6` | DSCC emblem image in sidebar, citizen header and favicon | `frontend/` | yes |
| `3b47f65` | NID optional for officers (person, counter wizard, add owner) | `person/`, `workflow/` | yes |
| `e8b90c1` | Compose-only production stack, self-signed HTTPS, VM guide, `make package` (ADR-032) | `docker-compose.prod.yml`, `infra/`, `DEPLOY.md`, `MANUALS.md` | built; used for the `.12` demo |
| `7fee957` | Second deployment beside an existing one on shifted ports | `DEPLOY.md` §11 | yes |
| `920275d` | "start changing from kilocode": tracking edits when the kilocode tool took over | STATUS/TODO | n/a |
| `fc390f5`, `c51ddbd` | snapshots before R07 and of the 1st demonstration (tags `snapshot-2026-11-24-*`) | tracking, `ABOUT.md` | n/a |
| `7f22a99` | R7 prompt pack (later superseded by Revision W) | `docs/prompts/R7.1…` | docs only |
| `fc88c6a` | titled "phase w6.1" but contains **W6.2** inspection verification (compliance migration 0005, context panel) | `compliance/`, `citizen/` | yes (W6.2 audited) |
| `9afa9be` | titled **"Phase 7.2 Done"** but contains TODO-list fixes: form-fee reversal rollback (`workflow/reversals.py` +127), SMS-outbox purge, renewal job tweaks, booking panel; no P7.2 (performance) work | 36 files | yes |
| `89696a4` | fix the W8.2 prompt filename in TODO/STATUS | tracking | yes |
| `558b43e`, `c54b8ec` | `Refs: counter-application-400`: allow an empty mobile when creating a draft (same message twice, two commits) | `workflow/` | yes |
| `fc60c36` | `Refs: nidmock-remove-999-restriction`: **any 10/13/17-digit NID accepted** by the mock NID portal; removes `ALLOW_ANY_NID` | `nidmock/` | yes. ⚠ It conflicts with the W-prompt rule "Synthetic data only (NIDs start with 999)". Two persons in the dev DB now have non-999 NIDs (§9) |

Earlier (pre-W) commits without a prompt ID that are still in effect: `53b5676` (admin + super admin hold every permission; `seed_admins`), `8559541` (capacity from chassis seats; later reversed by the W0.2 CHECK 2-or-4), `5e4572c` (`seed_roles --add-missing`), `89105ae`, `d8d05cf`, `1e56df3` (fixes).

### 3.2 Features and behaviour that no prompt describes

| Feature | What it does | Where | Finished? |
| --- | --- | --- | --- |
| Super admin "can do everything" + act-as (ADR-W-025) | the designated account is repaired after every migrate, cannot be disabled, acts as a manufacturer or a citizen (`X-Act-As-*`), is exempt from countersign rules | `iam/super_admin.py`, `iam/authentication.py`, `ActAsGate` (frontend) | yes; manual tests S1–S9 pending |
| Public `.12` demo deployment | separate production-style Compose project with Gmail + mock payments on a public server | outside the repo; `NEW_DEPLOY.md` (**untracked**), uncommitted `docker-compose.yml` port variables | ⚠ Gmail SMTP egress times out; not production |
| Mock statement generator | `make mock-statement`, `finance/management/commands/mock_statement.py` | finance | yes (dev) |
| `test_pay_invoice` command | dev mock-pay with a Mushak serial | finance | yes (dev) |
| Dev SMS outbox page | `/officer/dev/sms-outbox` + daily purge | notify | yes (dev only) |
| Sample signatures | `seed_sample_signatures` for the seeded admins | iam | yes (dev) |
| `check_duplicate_phones` | read-only report before `iam 0011` | iam | yes |
| Benchmarks | `kpi_benchmark`, `map_benchmark` | reports | yes |
| Shadcn UI primitives never used | `shared/components/ui/{select,dropdown-menu,separator,card,tooltip}.tsx` | frontend | dead code |

### 3.3 Deviations made inside prompts (differs from the prompt text)

- **W8.1:** the title includes "transfer", but TRANSFER deliberately stays on the P3.5 path; no UI was built for the three new services.
- **W8.2:** "renewal request number linked" was not built (`ApplicationKind.RENEWAL_FEE` / `REN` exists, unused); there is no reinstate after suspend.
- **W9.1:** "photos" listed in scope; there is no garage photo UI.
- **W9.2:** the prompt asks for a new DRIVER_LICENCE request type; the code reuses `ApplicationType.DRIVER_CARD` mapped to kind DRIVER_LICENCE. The "BRTA licence" requirement is a free-text list item, and there is no UI.
- **W10.1/W10.2:**
  - The tables are `enf_*` in an `enforcement` app; DATABASE.md planned `ops_*`.
  - The accident status reuses the case statuses (FORWARDED_TO_COURT).
  - The UI is a single list page.
  - W10.1 is ★ but has no `phase-reviewer` record.
- **W11.1:** built and partly uncommitted; plain `APIView`s without serializers (no OpenAPI bodies).
- **W6.2:** Form-4 is bilingual (the prompt and Schedule IV are Bangla).
- **W6.1:** ward → division map seeded by ward-number bands, all `needs_review`.
- **Number series:** FIT, OWN and DRV request numbers share counters with certificates and profiles (§5.3); no prompt says so.
- **REGULARISE** still uses the old 4-step chain, and GARAGE_LICENCE has no policy (§6.1).
- **W prompts say "Work on `master` only"**: W8.1–W11.1 were built on `kilocode` (STATUS.md: "human-authorized exception").

---

## 4. Architecture as built

### 4.1 Docker Compose (dev, `docker-compose.yml`, project `dscc`)

No override file. Host ports bind to `${BIND_HOST:-127.0.0.1}`; Postgres is always on 127.0.0.1. ⚠ **uncommitted:** the Postgres, MinIO and Mailpit host ports are now read from `*_HOST_PORT` variables (4 new names in `.env.example`).

| Service | Image / build | Host → container | Profiles | Depends on |
| --- | --- | --- | --- | --- |
| db | postgis/postgis:16-3.4 | 127.0.0.1:`${POSTGRES_HOST_PORT:-5433}`→5432 | – | – |
| keycloak-db | postgres:16-alpine | – | – | – |
| redis | redis:7-alpine | – | – | – |
| minio | build `infra/minio` → dscc/minio:RELEASE.2025-10-15T17-29-55Z (from source) | `${MINIO_API_HOST_PORT:-9002}`→9000, `${MINIO_CONSOLE_HOST_PORT:-9001}`→9001 | – | – |
| minio-init | dscc/minio (bucket init) | – | – | minio healthy |
| mailpit | axllent/mailpit:v1.34.0 | `${MAILPIT_UI_HOST_PORT:-8025}`→8025 | – | – |
| keycloak | dscc/keycloak:26.8.2 (`start-dev --import-realm`, email-OTP provider baked in) | `${KEYCLOAK_HOST_PORT:-8081}`→8080 | – | keycloak-db |
| keycloak-config | dscc/keycloak, runs `infra/keycloak/configure.sh` (idempotent) | – | – | keycloak |
| nginx | nginx:1.27-alpine | `${CITIZEN_PORT:-8080}`→80, `${OFFICER_PORT:-8090}`→8090 | – | – |
| nidmock | build `nidmock/` (own DB, runserver :8000) | – | nidmock, app, backend | db |
| backend | dscc/backend:dev (:8000) | – | app, backend | db, redis, minio |
| seed-admins | dscc/backend:dev (one-shot) | – | app, backend | db, keycloak-config |
| worker / beat | dscc/backend:dev (Celery) | – | app, backend | db, redis |
| frontend | dscc/frontend:dev (Vite :5173) | – | app, frontend | – |
| e2e | mcr.microsoft.com/playwright:v1.65.1-noble, host network | – | e2e | nginx |

**Production (`docker-compose.prod.yml`):** db, keycloak-db, redis, minio, minio-init, keycloak (`start --import-realm`, `KC_HTTP_RELATIVE_PATH=/auth`), keycloak-config, one-shot `migrate` → `seed` (`seed_all`) → `bootstrap-admin` / `seed-admins`, backend, worker, beat, mailpit (profile `mailtest`), `web` (dscc/web, built SPA + Nginx). Only `web` publishes ports: 80, 443, 8090, 8453. No nidmock in production. Production refuses `PAYMENT_MODE=mock` unless `PAYMENT_ALLOW_MOCK`.

### 4.2 Nginx and URLs

Dev config: `infra/nginx/nginx.conf`, `dev.conf.template` (envsubst of `CITIZEN_PORT`/`OFFICER_PORT`), `dev_common.conf`. Prod: `nginx.prod.conf.template` + `nginx.prod.common.inc.template` (HTTP→HTTPS except `/healthz`).

- **Citizen origin (`:80` in the container, host 8080):** `/` → 302 `/citizen/`; `/officer/`, `/field/`, `/q/` → 302 to the officer port; `^/citizen` → Vite.
- **Officer origin (`:8090`):** `/` → 302 `/officer/`; `/q/<token>` → 302 `/officer/q/<token>`; `/citizen/` → 302 to the citizen port; `^/(officer|field)` → Vite.
- **Both origins:** `/healthz`; `= /api/v1/fleet/portal/batches/import/` (210 MB body limit); `/api/`, `/admin/`, `/static/` → backend; `/nidmock/` → nidmock; Vite internals (`/@vite`, `/@fs`, `/src`, `/__hmr`).
- **Prod common include:** `/mailpit/`, `/api/`, `/admin/`, `/static/`, `/auth/` → Keycloak, `/<S3 bucket>/` → MinIO (no console).

| What | Dev | Prod |
| --- | --- | --- |
| Citizen portal | http://localhost:8080/citizen/ | https://host/citizen/ |
| Officer portal | http://localhost:8090/officer/ | https://host:8453/officer/ (and /officer/ on 443) |
| Field PWA | http://localhost:8090/field/ (placeholder) | /field/ |
| QR page | :8090/q/<token> → /officer/q/<token> (login required) | same |
| API | :8080/api/v1/ or :8090/api/v1/ | /api/v1/ |
| Django admin | /admin/ on either port | /admin/ |
| OpenAPI | /api/schema/ (drf-spectacular) | same |
| Keycloak | http://localhost:8081 (direct) | /auth/ |
| MinIO API / console | :9002 / :9001 | /<bucket>/ only |
| Mailpit | :8025 | /mailpit/ (profile `mailtest`) |
| nidmock | /nidmock/ on either port | not deployed |

Live dev stack checked today: all 12 running containers healthy (db, keycloak, keycloak-db, redis, minio, mailpit, nginx, nidmock, backend, worker, beat, frontend); the stack mounts this working tree (`dscc-erickshaw-kilocode/backend`).

### 4.3 Keycloak (`infra/keycloak/realm/realm-dscc.json`, `configure.sh`, theme `themes/dscc`)

- **Realm `dscc`:** login with email allowed, self-registration off (citizen sign-up goes through the Django API), reset password on, Remember Me on (configure.sh), `registrationEmailAsUsername=false`. OTP policy TOTP 6 digits. Password policy: length 12, upper, lower, digit, not-username, history 5, change after 180 days. Browser flow `dscc-staff-browser`.
- **Clients:** `officer-portal` (public, PKCE S256, `OFFICER_BASE_URL/officer/*`); `officer-long` (public, PKCE, long police session, Remember Me 30 days; created by configure.sh); `field-app` (public, PKCE, `/field/*`); `citizen-portal` (public, PKCE, `CITIZEN_BASE_URL/citizen/*`); `officer-mobile` (disabled, "future", custom-scheme redirect); `backend-admin` (confidential service account, `kc-admin-api` scope; secret from env). Every public client has the `dscc-api-audience` mapper. Sessions: idle 1800 s; maximum 36000 s for officer/field, 7200 s for citizen.
- **Flows:** `dscc-staff-browser` = cookie OR (username + password, then conditional TOTP unless the user holds realm role `mfa-exempt-e2e`). Staff get required actions `UPDATE_PASSWORD` + `CONFIGURE_TOTP`. `dscc-citizen-email-otp` (username + emailed 6-digit code, TTL 300 s, 3 attempts) is still in the realm but **not bound to any client** (ADR-W-016).
- **Citizen login today:** username (email **or** mobile) + password, through the same `dscc-staff-browser` flow bound on `citizen-portal`. ⚠ The OTP condition is written as "user lacks `mfa-exempt-e2e` → ask TOTP", while configure.sh says the step "never applies" to citizens because they hold no role. This needs a live check (see §10.4).
- **Realm roles:** only `mfa-exempt-e2e` (dev/test). Application RBAC lives in Django.
- **Sync with Django:** DRF `apps.iam.authentication.KeycloakJWTAuthentication` (RS256 via JWKS `apps/iam/keycloak_jwks.py`; checks `iss`, `aud=KEYCLOAK_API_AUDIENCE`, and `azp` must be a known client). `apps/iam/services/__init__.py::resolve_user_from_claims` finds the user by `keycloak_sub`, then by email (links only when the email is verified or both sides are citizens). Otherwise it creates the user: citizens always, staff only when `KEYCLOAK_AUTOPROVISION_STAFF` (dev). User type comes from `azp` (citizen-portal → CITIZEN), and a type mismatch is refused except for the super admin. Outbound calls go through `apps/iam/keycloak_admin.py` (create/update/disable user, required actions, reset, execute-actions email, logout, events). Other paths: `iam/services/users.py`, `iam/services/citizen_accounts.py`, `iam/otp.py`, task `iam.sync_login_events` (60 s), and the commands `seed_admins`, `seed_super_admin`, `bootstrap_admin`, `seed_dev_users`. `X-Act-As-Citizen` / `X-Act-As-Manufacturer` headers let the designated super admin act as another account (audited, ADR-W-025).

### 4.4 Backend Django apps (`backend/apps/`, 14 apps; Django 5.2, DRF, Python 3.14)

| App | Purpose (one line) |
| --- | --- |
| `core` | BaseModel, versioned regulatory rules, settings registry/store (`settings_registry.py`, `settings_store`), working-day calendar, number sequences, files (MinIO), audit log, events bus, PDF engine, PII crypto, links, messages catalogue, purge/seed commands |
| `iam` | User, organisations, roles/permissions registry, scoped role assignments, offices, staff profile/posting, OTP, citizen accounts, Keycloak JWT auth + admin client, login events, act-as |
| `geo` | colour zones (4), admin zones (10), wards (75), areas (632), garages, charging points, parking areas, routes, restricted roads, slow areas, address resolver |
| `person` | person registry with encrypted NID, owner/driver profiles, driver cards, NID checks (mock portal), driver licences (W9.2), documents, training records |
| `fleet` | manufacturers + licence + capacities, approved models, chassis master and batches (two-step review), batteries, vehicles, ownership/garage/driver periods, registrations, status history, Blue Book, QR tokens, plate/card prints, OTP handover |
| `workflow` | applications (all types), stages engine, transition table, gates, checks, decision clock, approval policies/steps/tasks, form purchases, appeals, limits, issuance, services after registration |
| `compliance` | fitness checklist (versioned), inspections and results, fitness certificates (Form-4), annual cycles and renewal jobs |
| `police` | police divisions, ward→division map, inspection places, slots, bookings, police dashboard/map |
| `finance` | fee types, tax setting, invoices + lines, payees, channels, payments, receipts, Mushak-6.3, refunds, reconciliation, counter day |
| `notify` | event catalogue, matrix rules, bilingual templates, messages, SMS outbox (mock), push devices (placeholder) |
| `enforcement` | Rule 19 offence types, cases, evidence, accidents (W10.1/W10.2; `enf_*` tables) |
| `reports` | status view + KPI matview, Q1–Q13 selectors, dashboards, map data, report builder definitions and exports (W11.1) |
| `ops` | field scans, last-seen, QR resolution log |
| `citizen` | citizen-portal API (no models of its own) |

Adapters live in `backend/integrations/` (§4.9). The mock NID portal is a separate Django project in `nidmock/` with its own database.

### 4.5 Celery (`backend/config/celery.py`; beat in `config/settings/base.py:112` `CELERY_BEAT_SCHEDULE`, Asia/Dhaka)

| Beat entry → task | Schedule |
| --- | --- |
| iam.sync_login_events | every 60 s |
| notify.dispatch_due | every 60 s |
| finance.poll_payments | every 300 s |
| police.send_booking_reminders | every 900 s |
| reports.refresh_kpi_daily | every 900 s |
| workflow.resume_stalled_payments | every 900 s |
| workflow.refresh_sla | every 3600 s |
| fleet.expire_licences | every 3600 s |
| compliance.generate_cycles | 01:00 |
| compliance.update_cycle_status | 01:30 |
| workflow.nid_limit_scan | 02:00 |
| compliance.expire_certificates | 02:30 |
| compliance.end_of_life | 02:45 |
| compliance.fitness_renewal_reminders | 03:00 |
| notify.purge_sms_outbox | 04:15 |
| workflow.decision_clock | 07:00 |
| workflow.expire_forms | 07:15 |
| workflow.registration_fee_deadlines | 07:30 |

Other tasks (not on beat): `core.run_event_subscriber` (event bus), `core.ping`, `iam.mark_citizen_email_verified`, `iam.deliver_message`, `iam.create_counter_account`, `notify.send_message`, `reports.generate_export`, `workflow.issue_registration`. `enforcement`, `geo`, `person`, `ops` and `citizen` have no tasks.

### 4.6 Management commands (`backend/apps/<app>/management/commands/`)

- **core:** `seed_all` (all masters), `seed_rules`, `seed_settings`, `seed_calendar`, `purge_demo_data` (dev only: DEBUG + `ALLOW_PURGE`).
- **iam:** `seed_permissions`, `seed_roles` (`--add-missing`), `seed_offices`, `seed_admins`, `seed_super_admin`, `bootstrap_admin`, `seed_dev_users` (DEBUG), `seed_sample_signatures`, `check_duplicate_phones` (read-only).
- **geo:** `seed_geo`, `import_ward_boundaries`, `import_admin_zones`, `import_areas`, `extract_areas_from_map`, `trace_wards_from_pdf`, `rebuild_zone_geometry`, `export_geo_preview`.
- **fleet:** `seed_fleet_masters`, `make_chassis_sample`, `make_manufacturer_sample`.
- **finance:** `seed_fees`, `mock_statement`, `test_pay_invoice` (dev).
- **compliance:** `seed_checklist`, `seed_inspection_centres`, `simulate_days` (dev, writes to the DB).
- **police:** `seed_police` (divisions, places, ward map).
- **workflow:** `seed_policies`, `simulate_application` (dev), `resume_stalled_payments`.
- **notify:** `seed_templates`.
- **reports:** `kpi_benchmark`, `map_benchmark`.
- ⚠ **No `seed_demo`** (W12.1 / P5.5 not built).

### 4.7 Make targets (`Makefile`)

`help`, `up`, `down`, `restart`, `ps`, `logs`, `config`/`compose-check`, `psql`, `kc-psql`, `redis-cli`, `mail-test`, `smoke`, `backup`, `restore` (destructive), `nuke` (destructive, asks), `migrate`, `makemigrations`, `shell`, `createsuperuser`, `kc-config`, `kc-export`, `seed-admins`, `seed-dev-users`, `celery-ping`, `test` (= `test-be` + `test-fe`), `test-be`, `test-fe`, `simulate-application`, `mock-statement`, `nginx-test`, `e2e`, `lint` (`lint-be` + `lint-fe`), `fmt`, `wait-healthy`, `check-migrations`, `test-be-ci`, `test-fe-ci`, `build-fe`, `setup-dev`, `hygiene`, `package`, `prod-config`, `build-images`, `audit`, `ci`, `nidmock-up`, `nidmock-seed`, `nidmock-test`, `nidmock-admin`, `seed`, `simulate-days`, `refresh-kpis`, `purge-demo`, `api-types`.

⚠ `make nidmock-seed` still says "all start with 999", but commit `fc60c36` removed the 999-only rule from the mock portal. There is no `demo-reset` or `seed-demo` target (W12.1).

### 4.8 Frontend portals and pages (`frontend/src/apps/*/routes.tsx`; React 19, Vite 8, Tailwind 4, TanStack Query)

Every officer menu item has `ready: true`, so there are no placeholder routes in the officer portal. "Working" below means a real page backed by an API, judged from the code and not clicked through in this inventory.

| Portal | Route | Page | Status |
| --- | --- | --- | --- |
| Officer `/officer` | `/` | dashboard/DashboardPage | working |
| Officer | `zone-dashboard`, `zones/:code`, `dashboard/list/:kpi` | ZoneIndexPage, ZoneDashboardPage, DrilldownListPage | working |
| Officer | `map` | map/MapPage | working |
| Officer | `applications`, `applications/forms-outside-system`, `applications/drafts/:id[/:step]`, `applications/:id`, `…/submitted`, `…/acknowledgement` | applications/* | working |
| Officer | `approvals`, `approvals/:id` | approvals/InboxPage, TaskReviewPage | working |
| Officer | `appeals`, `appeals/:id` | AppealsPage, AppealDecisionPage | working |
| Officer | `registrations` | registration/RegistrationsPage | working |
| Officer | `fitness`, `fitness/inspections/:id` | FitnessPage, InspectionPage | working |
| Officer | `police/dashboard`, `police/map`, `police/bookings`, `police/slots`, `police/checklist`, `police/setup` | police/*, fitness/ChecklistPage | working |
| Officer | `owners`, `drivers`, `owners/:id`, `drivers/:id`, `persons/new`, `persons/:id[/edit]` | PersonListPage wrappers, profiles/*, person/* | working (no driver-licence UI, see §2 W9.2) |
| Officer | `vehicles`, `vehicles/new`, `vehicles/:id[/edit]` | vehicles/*, VehicleProfilePage | working |
| Officer | `garages`, `charging-points`, `parking-areas` (+ `/new`, `/:id/edit`) | garages/PlacesPage, PlaceFormPage | working |
| Officer | `chassis-review` | chassis/ChassisReviewPage | working |
| Officer | `manufacturer/models`, `manufacturer/chassis`, `manufacturer/import` | manufacturer/* (PortalGate: manufacturer accounts or the super admin acting as one) | working |
| Officer | `revenue`, `payments`, `payments/counter`, `refunds`, `reconciliation`, `counter-day`, `mushak` | finance/* | working |
| Officer | `enforcement` | enforcement/EnforcementPage | working (one page, added in `a0d9d56`) |
| Officer | `reports` | reports/ReportsPage | working (⚠ uncommitted changes) |
| Officer | `reports/new`, `reports/:id`, `reports/:id/run`, `reports/revenue-by-payee` | ReportBuilderPage, RevenueByPayeePage | ⚠ **untracked files** (W11.1 in progress) |
| Officer | `users`, `users/new`, `users/:id`, `roles`, `roles/new`, `roles/:id`, `login-events`, `admin/audit` | users/*, roles/*, audit/AuditLogPage | working |
| Officer | `profile`, `settings/signatory` | MyProfilePage, SignatorySettingsPage | working |
| Officer | `settings`, `settings/{rules,fees,tax,number-format,plate,card,calendar,fleet,geography,offices,chassis,chassis/:id,policies,notifications,notifications/matrix}` | settings hub (DSCC / Police / System tabs) and pages | working |
| Officer | `notifications`, `dev/sms-outbox`, `dev/upload` (DEV) | notify/*, files/DevUploadPage | working / dev only |
| Officer | `q/:token` | qr/QrLandingPage (calls `/api/v1/qr/<t>/resolve/`, then redirects to the profile) | working |
| Officer | `403`, `*` | ForbiddenPage, NotFoundPage | – |
| Citizen `/citizen` (public) | `/`, `register`, `forgot-password`, `set-password`, `auth/callback`, `signed-out` | LandingPage, RegisterPage, ForgotPasswordPage, SetPasswordPage, CallbackPage, SignedOutPage | working |
| Citizen (signed in; RequireAuth + ActAsGate) | `home`, `profile`, `apply`, `apply/:id[/:step]`, `applications`, `applications/:id`, `vehicles`, `dues`, `dues/:invoiceId/pay`, `payments`, `payments/return`, `notifications` | features/citizen/*, finance/*, notify/* | working |
| Field `/field` | `/` | inline ScanScreen: "arrives in P6.1" | **placeholder** |
| QR | – | no separate app; officer route `q/:token`, login required (public verify retired in R2.2) | working |

### 4.9 Integrations (`backend/integrations/`)

| Kind | Implementations | Selected by (env names) | Mock or real |
| --- | --- | --- | --- |
| Payments | `ManualGateway` (COUNTER, BANK/pay order); `MockGateway` for MOCK and every online channel: BKASH, NAGAD, ROCKET, SSLCOMMERZ, EKPAY, JANATA, DHAKA_BANK, BRAC, MTB, COMMUNITY, SHIMANTO, DBBL_NEXUS; live classes `bkash.py`, `nagad.py`, `sslcommerz.py`, `rocket.py` on `_real.py::RealGateway` | `PAYMENT_MODE` (mock/live), `PAYMENT_<CH>_ENABLED` + credentials, `PAYMENT_ROCKET_ROUTE`, `PAYMENT_ALLOW_MOCK` (prod) | **mock only.** The 4 live classes are structure only (every call raises `PaymentDocsRequired`, `TODO(PAYMENT-DOCS)`; refund raises `NotImplementedError`). The other 8 online channels (EkPay, Janata, Dhaka, BRAC, MTB, Community, Shimanto, DBBL Nexus) have **no live adapter**. `scrub.py` masks secrets in stored payloads |
| NID | `MockNidVerifier` (`NID_VERIFY_MODE` off/manual/api); `MockNidPortalChecker` → nidmock HTTP API | `NID_VERIFY_MODE`, `NID_VERIFY_PROVIDER`, `NIDMOCK_URL`, `NIDMOCK_API_KEY`, `NIDMOCK_TIMEOUT_SECONDS`, `NID_MOCK_DELAY_SECONDS` | mock (no Election Commission access; P9.x) |
| SMS | `MockSmsSender` (dev outbox table + copy by email to Mailpit); `bulksmsbd`, `sendmysms` stubs raise `NotConfigured` | `SMS_PROVIDER`, `SMS_OUTBOX_RETENTION_DAYS`, `SMS_TEST_ENGLISH`; sender name in setting `SMS_SENDER_NAME` | **mock** |
| Email | Django SMTP (`config/settings/_email.py`); Keycloak SMTP set by configure.sh | `EMAIL_MODE` (mailpit/gmail), `MAILPIT_SMTP_*`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` | **real SMTP** (dev uses Mailpit; Gmail on the `.12` demo times out, STATUS.md) |
| Push | placeholder channel + `notify_device` table; no provider | – | none |
| Inter-CC | `MockInterCcRegistry` (returns 0 unless set) | none | mock (P9.3) |
| Maps | no backend adapter; Leaflet in `frontend/src/shared/map/`, OSM tiles | `VITE_MAP_TILE_URL`, `GEO_DSCC_BBOX` | real tiles (needs internet) |

### 4.10 Environment variable names (`.env.example`; names only)

- Compose: `COMPOSE_PROJECT_NAME`, `COMPOSE_PROFILES`, `BIND_HOST`, `POSTGRES_HOST_PORT`, `MINIO_API_HOST_PORT`, `MINIO_CONSOLE_HOST_PORT`, `MAILPIT_UI_HOST_PORT`, `KEYCLOAK_HOST_PORT`
- DB: `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, `POSTGRES_PORT`
- Keycloak: `KEYCLOAK_VERSION`, `EMAIL_OTP_PROVIDER_VERSION`, `KC_DB_NAME`, `KC_DB_USER`, `KC_DB_PASSWORD`, `KC_BOOTSTRAP_ADMIN_USERNAME`, `KC_BOOTSTRAP_ADMIN_PASSWORD`, `KEYCLOAK_URL`, `KEYCLOAK_PUBLIC_URL`, `KEYCLOAK_REALM`, `KEYCLOAK_OFFICER_CLIENT_ID`, `KEYCLOAK_CITIZEN_CLIENT_ID`, `KEYCLOAK_FIELD_CLIENT_ID`, `KEYCLOAK_ADMIN_CLIENT_ID`, `KEYCLOAK_ADMIN_CLIENT_SECRET`, `KEYCLOAK_API_AUDIENCE`, `KEYCLOAK_AUTOPROVISION_STAFF`
- Origins: `PUBLIC_BASE_URL`, `CITIZEN_PORT`, `OFFICER_PORT`, `CITIZEN_BASE_URL`, `OFFICER_BASE_URL`, `COUNTER_ACCOUNTS_ENABLED`
- Seeding: `DEV_SEED_PASSWORD`, `SEED_ADMIN_EMAILS`, `SUPER_ADMIN_EMAIL`, `SUPER_ADMIN_PASSWORD`, `SUPER_ADMIN_NAME`
- Redis / S3: `REDIS_URL`, `MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD`, `S3_ENDPOINT`, `S3_BUCKET`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `S3_PUBLIC_ENDPOINT`, `FILE_MAX_MB`
- Email: `EMAIL_MODE`, `MAILPIT_SMTP_HOST`, `MAILPIT_SMTP_PORT`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`
- Django / PII: `DJANGO_SETTINGS_MODULE`, `DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, (`ALLOW_PURGE` commented), `PII_ENCRYPTION_KEY`, `PII_HASH_PEPPER`, `PII_KEY_ID`, `PII_OLD_KEYS`
- Payments: `PAYMENT_MODE`, `PAYMENT_BKASH_{ENABLED,BASE_URL,APP_KEY,APP_SECRET,USERNAME,PASSWORD}`, `PAYMENT_NAGAD_{ENABLED,BASE_URL,MERCHANT_ID,MERCHANT_PRIVATE_KEY,PG_PUBLIC_KEY}`, `PAYMENT_SSLCOMMERZ_{ENABLED,BASE_URL,STORE_ID,STORE_PASSWORD}`, `PAYMENT_ROCKET_{ENABLED,ROUTE}`
- SMS / NID: `SMS_PROVIDER`, `SMS_OUTBOX_RETENTION_DAYS`, `SMS_TEST_ENGLISH`, `NID_VERIFY_MODE`, `NID_VERIFY_PROVIDER`, `NIDMOCK_URL`, `NIDMOCK_API_KEY`, `NIDMOCK_DB_PASSWORD`, `NID_MOCK_DELAY_SECONDS`
- Frontend / geo: `VITE_API_BASE`, `VITE_KEYCLOAK_URL`, `VITE_KEYCLOAK_REALM`, `VITE_MAP_TILE_URL`, `VITE_APP_VERSION`, `GEO_DSCC_BBOX`

Other env files exist in the folder and were **not opened**: `.env`, `.env.prod`, `.env.prod.example`, `.env.staging`.

### 4.11 API (OpenAPI export today, `manage.py spectacular`)

**439 paths, 550 operations.** By module: fleet 67, workflow 60, finance 46, geo 46, citizen 45, iam 30, person 23, compliance 22, reports 21, police 19, notify 18, core 16, enforcement 13, public 8, health 2, qr 1, search 1, schema 1. The generator logs **683 warnings (286 unique) and 41 errors (9 unique)**. All 9 errors are "unable to guess serializer" on plain `APIView`s: `ApiNotFoundView`, `HealthView`, `LiveView`, `MockCheckoutView`, `ExportDownload`, `FinePayView`, `SavedDefinitionDetail`, `SavedDefinitionRun`, `SavedDefinitionShare`. Four of them are the new W10/W11 views, so their request/response bodies are missing from `schema.d.ts`.

---

## 5. Database as built

**Method:** read every `apps/*/models.py`, `enums.py` and the `RunSQL` in migrations, then checked the result against the live dev database (row counts in §9, sequences below). No model file differs from the last commit; the uncommitted changes touch services, views and serializers only.

**Size:** **104 managed app tables**, plus 2 implicit `iam_user_*` M2M tables and 3 SQL views (one of them materialised). **106 migrations, all applied, none pending** (`showmigrations`): core 11, iam 12, geo 6, person 8, fleet 16, compliance 5, workflow 17, finance 16, police 2, enforcement 3, notify 3, ops 3, reports 4. The mock NID portal has its own database with one table (`records_nidrecord`).

**Conventions:**
- Every BaseModel table has a UUID `id` plus `created_at/by` and `updated_at/by` (FK to iam.User, PROTECT). These columns are not repeated below.
- FKs are PROTECT unless marked **CASCADE**; `?` = nullable; `(U)` = unique.
- Postgres extensions: postgis, btree_gist, pg_trgm, unaccent (core/0001).

### 5.1 Tables, fields, foreign keys, constraints, indexes

#### core
| Table | Key fields | FKs | Constraints / indexes |
| --- | --- | --- | --- |
| core_regulatory_rule | code, value JSON, description_bn/en, gazette_ref, effective_from, effective_to? | – | CHECK core_rule_period_valid; IDX (code, effective_from); **EXCLUDE core_rule_no_overlap** (gist code =, daterange &&) |
| core_setting | group, code, value JSON, owner_org (DSCC/POLICE/SYSTEM), effective_from, effective_to?, reason | – | UQ (code, effective_from); CHECK period; **EXCLUDE core_setting_no_overlap** |
| core_working_day | **date PK**, is_working_day, note_bn/en | – | – |
| core_number_sequence | **key PK** (varchar 64), next_value BIGINT | – | no audit columns |
| core_file | bucket, object_key (U), original_name, mime_type, size_bytes, sha256 (idx), purpose | uploaded_by? | – |
| core_audit_log | BIGINT id, at, actor_type, action, entity, entity_id, before/after JSON, ip, user_agent, request_id | actor_user? | IDX entity, (actor, at), at; append-only in the ORM |
| core_eventlog | BIGINT id, code (idx), payload JSON, at | actor? | – |

#### iam
| Table | Key fields | FKs | Constraints / indexes |
| --- | --- | --- | --- |
| iam_organisation | code (U), kind, name_bn/en, header_text_bn/en, is_active | logo_file?, parent→self? | IDX kind |
| iam_office | code (U), name, office_type, address, phone, is_sample, is_active | op_zone?, admin_zone? | – |
| iam_user | UUID id, keycloak_sub (U)?, user_type, email (U), phone, full_name_bn/en, designation_bn/en, rank_bn/en, preferred_language/theme, person_link_verified, is_active, is_staff, is_superuser | organisation (required by CHECK), posting_office?, person O2O? | CHECK **iam_user_has_organisation**; partial UQ citizen phone (CITIZEN, phone ≠ ''); TRIGGER iam_user_org_change_trg |
| iam_loginevent | BIGINT id, at, ip, user_agent, result, source, kc_event_id (U)? | user? | IDX (user, at), (at) |
| iam_otp | UUID id, purpose, channel, target_hash, target_hint, code_hash, ip, expires_at, attempts, consumed_at? | user? | IDX (target_hash, created_at), (ip, created_at) |
| iam_role | code (U), name/description bn/en, rank, is_system, organisation_kind, is_org_admin, is_active | M2M permissions | TRIGGER iam_role_kind_change_trg |
| iam_permission | code (U), module, kind (PAGE/ACTION/FIELD/REPORT), name/description bn/en, is_active | – | – |
| iam_rolepermission | – | role **CASCADE**, permission | UQ (role, permission) |
| iam_userrole | scope_type, scope_ids UUID[], valid_from?, valid_to? | user **CASCADE**, role, granted_by? | CHECK scope consistent (ALL ⇔ no ids), valid period; TRIGGER iam_userrole_kind_trg (the role kind must match the user's organisation kind) |
| iam_staffprofile | employee_id, joining_date, blood_group, emergency contact, nid_encrypted/hash/last4, present address fields | user O2O **CASCADE**, photo_file?, signature_file?, present_area/ward/op_zone? | partial UQ employee_id (≠ ''), nid_hash (not null) |
| iam_posting | designation_bn/en, from_date, to_date?, order_no | user **CASCADE**, office | CHECK period |

#### geo
| Table | Key fields | FKs | Constraints / indexes |
| --- | --- | --- | --- |
| geo_opzone (colour zone) | code (U), zone_number (U), area_code_bn/en (U), name, colour_name/hex/print_code, boundary MultiPolygon?, quota?, quota_approval_ref, effective_from/to, is_sample | – | – |
| geo_adminzone | number (U), name, boundary?, boundary_source | – | – |
| geo_ward | number (U), name, assignment_source, boundary?, boundary_source | admin_zone?, op_zone | CHECK number 1..75 |
| geo_area | name_en, name_bn, aliases text[], location?, source, search_text | ward, op_zone_override?, import_batch? | UQ (ward, lower(name_en)) where name_en ≠ ''; UQ Bangla-only name per ward; CHECK has a name; IDX (ward, active) |
| geo_areaimportbatch / geo_unlistedarea | import log with rollback / officer-typed unknown areas | ward?, area? | – |
| geo_garage | garage_no (U, `GAR-NNNNNN`), name, address, location Point, capacity, has_charging, uses_solar, charging_licence_no/valid_to, status, is_sample | owner_person?, area?, ward, photo_file? | – |
| geo_chargingpoint, geo_parkingarea | name, location, capacity, licence_no/valid_to, operator_name, status | ward | – |
| geo_route, geo_restrictedroad, geo_slowarea | line or polygon geometry, status/reason/kind, speed_limit_kmh | op_zone (route) | – |

#### person
| Table | Key fields | FKs | Constraints / indexes |
| --- | --- | --- | --- |
| person_person | **nid_hash (U)?, nid_encrypted?, nid_last4** (idx), name_bn/en, parents/spouse, date_of_birth, gender, mobile (idx), email, occupation, education, education_other, marital_status, dependants_count, present/permanent address text + structured fields, permanent_is_outside_dscc, nid_verify_status, nid_verified_at | present/permanent ward, area, op_zone?; photo_file?; nid_verified_by? | GIN trigram IDX on name_bn, name_en |
| person_ownerprofile | owner_no (U), declared_regs_other_cc, over_limit_flag, over_limit_flagged_at | person O2O | – |
| person_driverprofile | driver_no (U), blood_group, brta_licence_no/expiry, training_status, card_no (U)?, card_issued_on, card_status | person O2O | – |
| person_drivercard | card_no, version, issued_on, status, status_reason | driver_profile, file? | partial UQ one ACTIVE per driver; UQ (driver_profile, version) |
| person_driver_licence (W9.2) | application_id?, licence_no (U, `DL-YYYY-NNNNNN`), issue_date, expiry_date, status, status_reason | driver_profile, file? | partial UQ one active per driver |
| person_persondocument, person_trainingrecord | doc_type/status/remarks; provider/course/completed_on | person, file | – |
| person_nid_check | application_id?, result, matched/mismatched JSON, provider, checked_at | person, checked_by? | – |

#### fleet
| Table | Key fields | FKs | Constraints / indexes |
| --- | --- | --- | --- |
| fleet_manufacturer | code, name, contact, licence_no, licence_valid_to, address, status, is_sample, is_active | organisation O2O? | UQ upper(code) where code ≠ '' |
| fleet_manufacturer_capacity | seats | manufacturer | CHECK 2 or 4; UQ |
| fleet_approvedmodel | model_name, passenger_capacity, buet_ref, approved_on, status | manufacturer | CHECK 2 or 4; UQ per maker |
| fleet_chassis_batch | batch_no (U, CHB), source_file_name, status, submitted_at | manufacturer, submitted_by? | – |
| fleet_chassismaster | chassis_no (U), motor_no (U), *_raw, model, year, colour, seat_capacity, body_type, dimensions, status (AVAILABLE/RESERVED/USED/BLOCKED), blocked_reason, reserved_by_application_id, approval_status, review_note, verified_at, decided_at, controller_no, speed_limiter_kmh, horn_db, speedometer_fitted, sold_to_nid_hash, claim_code_hash | manufacturer, used_by_vehicle?, import_batch?, batch?, approved_model?, verified_by/decided_by? | CHECK seats 2 or 4, blocked ⇒ reason, used ⇒ vehicle, reserved ⇒ application; IDX (maker, status), approval |
| fleet_chassisphoto, fleet_chassisimportbatch | view, is_current / import log | chassis, file | – |
| fleet_battery | type, capacity_ah, voltage_v, brand, serial_no, purchase_date, weight_kg, count | chassis O2O? | – |
| fleet_vehicle | chassis_no (U), motor_no (U), controller_no, manufacturer_name_text, passenger_capacity, body_colour, manufacture_year, insurance_policy_no, battery_type, battery_count, status, chassis_source, fields_edited_from_master | op_zone?, model?, chassis_master? | CHECK **fleet_vehicle_capacity_2_or_4** (the old "any ≥ 1" from `8559541` is gone) |
| fleet_vehiclebattery | installed_on, removed_on?, reason | vehicle, battery | partial UQ one current battery; CHECK period |
| fleet_vehiclephoto | view, taken_at, is_current | vehicle, file | partial UQ one current per view |
| fleet_vehicleownership | period daterange, acquired_by, application_id? | vehicle, person | **EXCLUDE fleet_ownership_no_overlap** |
| fleet_vehiclegarage | period, is_primary | vehicle, garage | **EXCLUDE fleet_primary_garage_no_overlap** (where is_primary) |
| fleet_driverassignment | shift (DAY/NIGHT/FULL), period, ended_reason | vehicle, driver_person, assigned_by? | **EXCLUDE** vehicle-shift and driver-shift overlap |
| fleet_registration | registration_no (U), application_id?, area_code_bn/en, plate_serial, plate_no_bn (U), plate_no_en (U), first_registered_on, valid_from, valid_until, economic_life_end, status, status_reason | vehicle, owner_person, op_zone | UQ (area_code_bn, plate_serial); partial UQ one live (ACTIVE/SUSPENDED) per vehicle; CHECK valid range |
| fleet_registrationstatushistory | from/to status, reason, case_id?, at | registration, actor? | append-only |
| fleet_qrtoken | target_type (VEHICLE/OWNER), target_id, token (U), issued_at, revoked_at, revoke_reason | registration? | partial UQ one live per registration / target |
| fleet_bluebook | blue_book_no (U), snapshot JSON, issued_on | registration, garage?, file/plate_file/plate_sheet_file?, superseded_by? | – |
| fleet_document_print | doc_type (PLATE/CARD), cycle_no, settings_snapshot, printed_at | registration, invoice?, file | partial UQ (invoice, doc_type) |
| fleet_document_handover (W7.2) | application_id, status, channel, target_hint, started_at, resend_count, wrong_tries, items JSON, other_items, delivered_at, cancel_reason | registration, otp→iam_otp?, started_by, delivered_by? | partial UQ one STARTED, one DELIVERED |

#### compliance
| Table | Key fields | FKs | Constraints / indexes |
| --- | --- | --- | --- |
| compliance_inspectioncentre | name, kind, address, location, is_sample | – | – |
| compliance_checklist / compliance_checklistitem | version (U), effective_from/to, approved_ref / code, names, criteria, is_mandatory, sort_order, measure_unit, limit_rule | checklist | UQ item per checklist |
| compliance_inspection | inspection_no (U, INS), kind, inspected_at, completed_at, result, defects_summary, application_id, needs_reinspection, verification JSON, notes | vehicle, centre, inspector, checklist, invoice?, defect_file? | IDX (vehicle, -inspected_at) |
| compliance_inspectionresult | passed, measured_value, limit_value, remarks | inspection, item, photo_file? | UQ (inspection, item) |
| compliance_fitnesscertificate (Form-4) | cert_no (U, FIT), status, issued_on, valid_until, countersigned_at, refusal_reason, revoked_at, revoke_reason, fee_status | vehicle, inspection O2O, countersigned_by?, revoked_by?, file? | CHECK valid ⇒ dates; IDX vehicle |
| compliance_annualcycle | cycle_no, period_start/end, renewal_due_on, reminders_sent, overdue_notified, waive_reason, status | registration, fitness_certificate?, invoice? | UQ (registration, cycle_no); CHECK range |

#### workflow
| Table | Key fields | FKs | Constraints / indexes |
| --- | --- | --- | --- |
| workflow_application | application_no, type, kind, channel, registration_id?, form_data JSON (holds NID encrypted until submit), state, flags text[], submitted_at, sla_due_on, formally_received_on, legal_due_on, decision_warned_days, decision_overdue_notified, reg_fee_reminded_on, form1_generated_at, decided_at, decision, decision_reason_bn/en, chassis_decision, rejection_notice_due_on, rejection_letter_issued_at, restart_step_no | root_application→self?, applicant_person?, vehicle?, op_zone?, registration_area?, registration_ward?, police_division?, form1_file?, rejection_letter_file?, assisted_by?, policy? | partial UQ application_no (≠ ''); IDX (state, zone), applicant, open SLA (partial), legal due (partial), root |
| workflow_formpurchase (W5.2) | source (ONLINE/COUNTER/PAY_ORDER/LEGACY), amount, remark, bought_at, valid_until | application O2O, invoice? | IDX source |
| workflow_application_status | state, previous_state, note, at | application, step?, actor? | IDX (application, at) |
| workflow_applicationevent | event, actor_type, data, at | application, actor? | IDX (application, at) |
| workflow_check_result | code, status (PASS/WARN/FAIL/SKIPPED), detail, run_at | application | UQ (application, code) |
| workflow_applicationdocument | doc_type, subtype, reference, status, verified_at, remarks | application, file?, verified_by? | – |
| workflow_approvalpolicy | application_type, version, is_active, name | op_zone? | partial UQ one active for all zones / per zone |
| workflow_approvalstep | step_no, name, mode, min_approvals, sla_working_days, gates text[], allow_reject, code, **stage_kind, organisation_kind, fee_code, auto_skip_rule, system_action, entry/done/reject_state** | policy **CASCADE**, role? | – |
| workflow_applicationstep | snapshot of the step + is_final, status, activated_on, completed_at | application, role?, invoice? | IDX (application, step_no) |
| workflow_approvaltask | status, activated_on, due_on, claimed_until, paused_at, paused_days, sla_state, decided_at, comment, limit_warning_acknowledged | application, step, assignee_user/role?, claimed_by/decided_by/excluded_user? | IDX (status, due), (application, status) |
| workflow_escalation, workflow_clarification | reason / question, answer, answer_files | application, task, users | – |
| workflow_appeal | appeal_no (U, APL), subject_type, subject_id, filed_on, deadline_on, grounds, file_ids, decision, decided_at, decision_note | application O2O?, filed_by_person?, users, letter_file? | – |

#### finance
| Table | Key fields | FKs | Constraints / indexes |
| --- | --- | --- | --- |
| finance_payee | code (U: DSCC, GOB_TREASURY), name, bin_number, is_active | organisation? | – |
| finance_channel | code (U), name, kind (WALLET/BANK/CARD/COUNTER/PAY_ORDER), logo, is_online, is_active, sort_order | – | – |
| finance_fee_type | code, name, amount NUMERIC(12,2), passenger_capacity?, gazette_ref, is_active, vat_applicable, tax_applicable, effective_from/to | payee | CHECK amount ≥ 0, period, capacity; **EXCLUDE finance_fee_no_overlap** |
| finance_tax_setting | vat_rate, labels, tax_mode, tax_value, show_tax_when_zero, effective_from/to | – | CHECKs; **EXCLUDE finance_tax_no_overlap** |
| finance_invoice | invoice_no (U), kind, case_id?, issue/due date, subtotal, vat_total, tax_total, penalty, discount, total, paid_total, status, paid_channel, paid_ref, paid_at, cancel_reason | payee, payer_person?, application?, registration?, pdf? | CHECK total, amounts ≥ 0; IDX (status, due), payer, registration |
| finance_invoice_line | code, description, quantity, unit_amount, vat_rate/amount, tax_mode/rate/amount, line_total | invoice, fee_type | CHECK line total |
| finance_payment | payment_no (U), channel, amount, status, gateway_txn_id, reference, idempotency_key, URLs, instructions, failure, paid_at, raw_request/response, bank_name/branch, slip_no/date, verified_at, reversed_at, reverse_reason | invoice, payer_person?, slip_file?, verified_by?, reversed_by? | partial UQ txn id, **one active online payment per invoice**, idempotency key; CHECK amount > 0; IDX (status, paid_at), (channel, paid_at) |
| finance_receipt | receipt_no (U), token (U), issued_at | payment O2O, file? | – |
| finance_mushak63 | serial (U), fiscal_year, seq, issued_at, status, cancel_reason, base/vat/tax/total, supplier_bin, pdf_generated_at | invoice O2O, payee, op_zone?, pdf?, cancelled_by? | UQ **(payee, fiscal_year, seq)**; CHECK total |
| finance_refund | refund_no (U), amount, base/vat/tax parts, reason, status, decided_at, payout_method, payout_ref, paid_out_at | payment, invoice, payee, requested_by/decided_by/paid_out_by? | CHECK amount > 0, parts add up; IDX status |
| finance_recon_batch / finance_recon_line | channel, statement_date, status, line_count, content_hash / row_no, txn_id, amount, status, resolution | file?, organisation? / batch, payment? | IDX line status (no DB unique on content_hash; the service refuses a duplicate) |
| finance_counter_day | day, status, cash_system, cash_counted, difference, totals, closed_at, verified_at | operator, verified_by? | UQ (operator, day) |

#### police (W6.1; default Django table names)
| Table | Key fields | FKs | Constraints / indexes |
| --- | --- | --- | --- |
| police_policedivision | code (U), name, sort_order, is_active | – | – |
| police_policedivisionward | needs_review | division, ward O2O | – |
| police_inspectionplace | name, address, latitude/longitude, is_active | division | – |
| police_inspectionslot | date, start_time, end_time, capacity, is_open | place | UQ time; CHECK capacity > 0, time order |
| police_inspectionbooking | status, proposed_dates date[], note, scheduled_on, start/end time, confirmed_at, reschedule_count, reason, reminder flags | application, division, slot?, place?, confirmed_by?, assigned_to? | partial UQ one open (REQUESTED/CONFIRMED) per application; IDX (division, status) |

#### enforcement (W10.1, W10.2)
| Table | Key fields | FKs | Constraints / indexes |
| --- | --- | --- | --- |
| enf_offence_type | offence_code (U), title/description bn/en, fine_amount, is_active (10 seeded by migration 0002) | – | – |
| enf_case | case_no (U, CASE), subject_type (VEHICLE/DRIVER/OWNER), subject_id, status, fine_amount, filed_at, resolved_at, resolution_note | offence_type, registration?, driver_profile?, owner_person?, police_division, fine_invoice?, filed_by, resolved_by? | CHECK fine ≥ 0; IDX (status, division), subject, filer |
| enf_evidence | sha256, captured_at, description | case, file, captured_by | IDX case (append-only by service) |
| enf_accident | accident_no (U, ACC), accident_date, location, description, status, reported_at, resolved_at, resolution_note | vehicle?, driver_profile?, owner_person?, police_division, related_case?, reported_by, resolved_by? | IDX (status, division), (vehicle/driver/owner, date), filer |

#### notify, ops, reports
| Table | Key fields | FKs | Constraints / indexes |
| --- | --- | --- | --- |
| notify_event | code (U), module, name bn/en, has_context, is_active (79 rows) | – | – |
| notify_eventrule | event_code, audience, channels JSON, is_active | – | UQ (event_code, audience) |
| notify_template | event_code, channel (EMAIL/SMS/IN_APP/PUSH), subject/body bn/en, is_active | – | UQ (event_code, channel) |
| notify_message | event_code, recipient_key, channel, to_address, language, subject, body, link, status, attempts, next_attempt_at, provider_ref, error, sent_at, read_at | event→core_eventlog, recipient_user?, recipient_person? | UQ (event, recipient_key, channel); partial IDX inbox (IN_APP), due (QUEUED) |
| notify_smsoutbox | BIGINT id, to, sender, text (dev mock) | – | purged daily |
| notify_device | platform, token_hash, label, is_active, last_seen_at | user | UQ (user, token_hash) |
| ops_field_scan | BIGINT id, qr_token, source, scanned_at, location, on_restricted_road, result, flags, client_uuid (U) | registration?, scanned_by?, op_zone_at_location? | IDX at, (registration, at), (result, at) |
| ops_registration_last_seen | registration_id PK (CASCADE), scanned_at, result | – | – |
| ops_qr_resolution | BIGINT id, at, token, target_type, result, ip, user_agent | user? | IDX (token, at) |
| rpt_vehicle_status | **VIEW**: registration, plates, zone, ward, capacity, owner, validity, `*_ok` flags, fitness_valid_until, overdue_cycles, arrears, legally_eligible, owner_vehicle_count, driver_count, last_seen | – | reports/0001 |
| rpt_kpi_daily | **MATERIALISED VIEW**: key PK, day, op_zone, apps_*, sla_breaches, revenue_total, revenue_by_channel/fee JSON, scans | – | UNIQUE IDX key; IDX (day, zone); rebuilt in reports/0003 for the W5.1 states |
| rpt_current_ownership | VIEW (vehicle_id, person_id) | – | – |
| reports_report_definition (W11.1) | name bn/en, dataset, columns/filters/period JSON, is_shared | created_by?, organisation? | – |
| reports_report_export (W11.1) | format (XLSX/CSV/PDF), status, expires_at, error | definition?, file?, created_by? | – |

### 5.2 Enums / status values (all `TextChoices`)

- **workflow:**
  - ApplicationType: NEW, REGULARISE, TRANSFER, DUPLICATE_PLATE, DUPLICATE_BLUE_BOOK, CANCEL, DRIVER_CARD, GARAGE_LICENCE, FITNESS_RENEWAL, OWNER_CHANGE, VEHICLE_CHANGE, DRIVER_CHANGE.
  - ApplicationKind: NEW_REGISTRATION, FITNESS_RENEWAL, RENEWAL_FEE, OWNER_CHANGE, VEHICLE_CHANGE, TRANSFER, DRIVER_CHANGE, DRIVER_LICENCE, DUPLICATE_PLATE, DUPLICATE_BLUE_BOOK, CANCEL.
  - **ApplicationState (20):** DRAFT, FORM_BOUGHT, FITNESS_FEE_DUE, FITNESS_FEE_PAID, INSPECTION_SCHEDULED, FITNESS_FAILED, AWAITING_COUNTERSIGN, FITNESS_COMPLETED, REGISTRATION_FEE_DUE, REGISTRATION_FEE_PAID, UNDER_DSCC_VERIFICATION, RETURNED, AWAITING_FINAL_APPROVAL, REJECTED, APPEALED, REGISTERED, READY_FOR_COLLECTION, COLLECTED, CANCELLED, WITHDRAWN.
  - Channel: ONLINE, COUNTER. StageKind: TASK, PAYMENT, BOOKING, SYSTEM. StageOrganisation: DSCC, POLICE, CITIZEN, SYSTEM. CheckStatus: PASS, WARN, FAIL, SKIPPED.
  - FormSource: ONLINE, COUNTER, PAY_ORDER, LEGACY. StepMode: ANY_ONE, ALL, MIN_N. StepStatus: PENDING, ACTIVE, DONE, SKIPPED, CANCELLED. TaskStatus: PENDING, APPROVED, REJECTED, RETURNED, SKIPPED, ESCALATED, CANCELLED. SlaState: GREEN, AMBER, RED.
  - Decision: APPROVED, REJECTED. ChassisDecision: ADD_TO_MASTER, KEEP_MANUAL.
  - DocType: NID_COPY, PHOTO, FEE_RECEIPT, FITNESS_CERT, BUET_CLEARANCE, INSURANCE, OWNERSHIP_PROOF, OTHER. DocStatus: PENDING, VERIFIED, REJECTED.
  - EventType: CREATED, STEP_SKIPPED, SUBMITTED, STEP_APPROVED, RETURNED, CLARIFICATION_REQUESTED, CLARIFIED, ESCALATED, APPROVED, REJECTED, ISSUED, APPEALED, APPEAL_DECIDED, WITHDRAWN, FORM_BOUGHT, COMMENT.
  - Flag: DUPLICATE_CHASSIS, DUPLICATE_MOTOR, OVER_NID_LIMIT, NID_UNVERIFIED, NID_MISSING, AGE_CHECK, QUOTA_FULL, MISSING_FITNESS, CITIZEN_LINK_UNVERIFIED, FEE_PENDING_DSCC, CHASSIS_NOT_IN_MASTER, CHASSIS_UNAVAILABLE, DOCUMENT_BLURRY, FORM_FEE_OUTSIDE_SYSTEM, FORM_FEE_REVERSED.
  - AppealSubject: APPLICATION, CASE. AppealDecision: UPHELD, OVERTURNED.
- **fleet:**
  - VehicleStatus: DRAFT, REGISTERED, SUSPENDED, CANCELLED, END_OF_LIFE. RegistrationStatus: ACTIVE, SUSPENDED, CANCELLED, EXPIRED.
  - ChassisStatus: AVAILABLE, RESERVED, USED, BLOCKED. ChassisApproval: DRAFT, SUBMITTED, VERIFIED, RETURNED, REJECTED, APPROVED. SubmissionStatus: DRAFT, SUBMITTED. ChassisSource: MASTER, MANUAL. ChassisBatchStatus: APPLIED, ROLLED_BACK.
  - ManufacturerStatus: ACTIVE, SUSPENDED. ModelStatus: APPROVED, WITHDRAWN.
  - PhotoView: FRONT, BACK, LEFT, RIGHT, CHASSIS_NO, MOTOR_NO. ChassisPhotoView: FRONT, BACK, LEFT, RIGHT, CHASSIS_PLATE, OTHER.
  - AcquiredBy: NEW, TRANSFER, INHERITANCE, MIGRATION. Shift: DAY, NIGHT, FULL. QrTargetType: VEHICLE, OWNER. BatteryType: LEAD_ACID, LITHIUM_ION, LIFEPO4, OTHER.
  - DocumentPrintType: PLATE, CARD. HandoverStatus: STARTED, DELIVERED, CANCELLED. HandoverItem: PLATE, CARD, BLUE_BOOK.
- **compliance:** CentreKind: DSCC, PARTNER, BUET. InspectionKind: INITIAL, ANNUAL, REINSPECTION, DEFECT_CHECK. Inspection result: PASS, FAIL. CertStatus: PENDING_COUNTERSIGN, VALID, EXPIRED, REVOKED. CycleStatus: UPCOMING, OPEN, COMPLIANT, OVERDUE, WAIVED.
- **police:** BookingStatus: REQUESTED, CONFIRMED, CANCELLED, NO_SHOW, DONE. BookingMode: SLOTS_OR_PROPOSE, SLOTS_ONLY, PROPOSE_ONLY. TaskAssignment: SHARED_QUEUE, LEAST_BUSY.
- **finance:**
  - FeeCode: FORM, REG_2P, REG_4P, RENEW_2P, RENEW_4P, FITNESS, DUP_PLATE, DUP_BLUE_BOOK, TRANSFER, OWNER_CHANGE, VEHICLE_CHANGE, DRIVER_CHANGE, LATE_RENEWAL, PLATE_PRINT, CARD_PRINT, OWNER_INFO_CHANGE, FINE.
  - InvoiceKind: APPLICATION, FITNESS, RENEWAL, REQUEST, MANUAL, FINE. InvoiceStatus: UNPAID, PARTIAL, PAID, CANCELLED, REFUNDED.
  - PayChannel: MOCK, COUNTER, BKASH, NAGAD, ROCKET, SSLCOMMERZ, BANK, EKPAY, JANATA, DHAKA_BANK, BRAC, MTB, COMMUNITY, SHIMANTO, DBBL_NEXUS, PAY_ORDER. ChannelKind: WALLET, BANK, CARD, COUNTER, PAY_ORDER. PayeeCode: DSCC, GOB_TREASURY.
  - PaymentStatus: INITIATED, PENDING, SUCCESS, FAILED, CANCELLED, REVERSED. TaxMode: PERCENT, FIXED. MushakStatus: ISSUED, CANCELLED.
  - RefundStatus: REQUESTED, APPROVED, DENIED, PAID_OUT. RefundMethod: SAME_CHANNEL, BANK_TRANSFER, CASH.
  - ReconStatus: OPEN, RECONCILED. LineStatus: MATCHED, MISSING_IN_SYSTEM, MISSING_IN_STATEMENT, AMOUNT_MISMATCH, DUPLICATE_IN_STATEMENT. LineResolution: NONE, LINKED, EXPLAINED. DayStatus: OPEN, CLOSED, VERIFIED.
- **person:** Gender: MALE, FEMALE, THIRD_GENDER. MaritalStatus: SINGLE, MARRIED, WIDOWED, DIVORCED, SEPARATED. Education: NONE, PSC, JSC, SSC, HSC, DIPLOMA, HONOURS, MASTERS, PHD, OTHER. NidVerifyStatus: UNVERIFIED, MANUAL_VERIFIED, API_VERIFIED, FAILED. NidCheckResult: VERIFIED, PARTIAL, NOT_FOUND, BLOCKED. TrainingStatus: NONE, ENROLLED, COMPLETED. CardStatus: NOT_ISSUED, ACTIVE, LOST, REVOKED. DocumentType: NID_COPY, PHOTO, TRAINING_CERT, MEDICAL, OTHER. LicenceStatus: ACTIVE, SUSPENDED, CANCELLED, EXPIRED.
- **enforcement:** CaseStatus: FILED, SETTLED, FORWARDED_TO_COURT, WITHDRAWN. SubjectType: VEHICLE, DRIVER, OWNER. AccidentStatus: FILED, SETTLED, FORWARDED_TO_COURT, WITHDRAWN ⚠ (it reuses the case statuses; "forwarded to court" for an accident is odd).
- **iam:** UserType: STAFF, CITIZEN. OrganisationKind: DSCC, POLICE, TREASURY, MANUFACTURER, CITIZEN. RoleKind: DSCC, POLICE, MANUFACTURER, SYSTEM. ScopeType: ALL, OP_ZONE, WARD, OFFICE, POLICE_DIVISION, MANUFACTURER. PermissionKind: PAGE, ACTION, FIELD, REPORT. OtpPurpose: SIGNUP, RESET, ADD_CONTACT, SET_PASSWORD, HANDOVER. OtpChannel: EMAIL, SMS. LoginResult: SUCCESS, FAILURE, LOCKED, MFA_FAILED. LoginSource: KEYCLOAK_EVENT, API. OfficeType: HQ, ZONAL, WARD, COUNTER, INSPECTION. Language: BN, EN. Theme: DSCC, LIGHT, DARK.
- **geo:** BoundarySource: OFFICIAL, OSM, DSCC_MAP_TRACED, SAMPLE. GarageStatus: PENDING, APPROVED, SUSPENDED, CLOSED. RouteStatus: DRAFT, APPROVED, SUSPENDED. RestrictedReason: NATIONAL_HIGHWAY, EXPRESSWAY, ELEVATED_EXPRESSWAY, BRT_CORRIDOR, MAIN_BUS_ROUTE, DECLARED. SlowAreaKind: SCHOOL, HOSPITAL, WORSHIP, CROWDED. WardAssignmentSource: MAP_JUDGEMENT, CONFIRMED, MANUAL. AreaSource: MAP_EXTRACT, MANUAL, IMPORT, OFFICER_ADDED. UnlistedStatus: PENDING, ADDED, DISMISSED.
- **notify:** Channel: EMAIL, SMS, IN_APP, PUSH. MessageStatus: QUEUED, SENT, FAILED, PENDING_DEVICE. Device platform: ANDROID, IOS, WEB.
- **ops:** ScanSource: FIELD_APP, CHECKPOINT, DEMO. ScanResult: OK, NOT_ELIGIBLE, OUT_OF_ZONE, REVOKED_QR, UNKNOWN_QR.
- **reports:** DatasetKind: APPLICATIONS, PAYMENTS, INVOICES_DUES, FITNESS, BOOKINGS, VEHICLES, OWNERS, DRIVERS, CHASSIS, CASES, ACCIDENTS. ExportFormat: XLSX, CSV, PDF. ExportStatus: PENDING, READY, FAILED.
- **core:** FilePurpose: PERSON_DOC, APPLICATION_DOC, VEHICLE_PHOTO, EVIDENCE, STAFF_PHOTO, STAFF_SIGNATURE, GENERATED_PDF, IMPORT, REPORT_EXPORT, OTHER. AuditAction: CREATE, UPDATE, DELETE, APPROVE, REJECT, RETURN, ESCALATE, SUBMIT, ISSUE, CANCEL, SUSPEND, REINSTATE, PAYMENT, REFUND, VIEW_SENSITIVE, EXPORT, LOGIN, LOGOUT, CONFIG_CHANGE, IMPORT. ActorType: USER, CITIZEN, SYSTEM.

### 5.3 Number sequences (`apps/core/numbering.py`; one `core_number_sequence` row per key, `SELECT … FOR UPDATE` inside `atomic()`)

- **Yearly series** (`<KEY>-<YYYY>` → `<LABEL>-YYYY-NNNNNN`):
  - Applications by kind: APP, FIT (fitness renewal), REN, OWN, VEH, TRF, DRV, DLC, DPL, DBB, CNL.
  - REG → `DSCC-ER-YYYY-NNNNNN`. Owner `OWN`, driver `DSCC-DRV`.
  - Fitness: INS (inspection), FIT (certificate).
  - Finance: INV, PAY, RCP, REF.
  - Fleet: CHB (chassis batch), BB (Blue Book).
  - Enforcement: CASE, ACC. Appeals: APL. Driver licence: DL.
  - CMP (complaint) is defined and never used.
- **Other series:**
  - `GAR` (not yearly, `GAR-NNNNNN`).
  - `REG-SERIAL`: the global 5-digit plate serial (`fleet/numbering_format.py`).
  - `MUSHAK63-<fy>` (DSCC) and `MUSHAK63-<payee>-<fy>` (treasury).
  - `PLATE-<area>` exists and has no caller.
- **Live rows today (16):** APL-2026, APP-2026, BB-2026, CHB-2026, DRV-2026, FIT-2026, GAR, INS-2026, INV-2026, MUSHAK63-2026-27, MUSHAK63-GOB_TREASURY-2026-27, OWN-2026, PAY-2026, RCP-2026, REG-2026, REG-SERIAL.
- ⚠ **Shared counters (verified in code):** `request_no("FIT")` and `fitness_cert_no()` both use key `FIT-YYYY` and the same `FIT-YYYY-NNNNNN` format. `request_no("OWN")` and `owner_no()` both use `OWN-YYYY` with the same format. `request_no("DRV")` and `driver_no()` share `DRV-YYYY`; only the labels differ (`DRV-` vs `DSCC-DRV-`). Numbers never repeat, but a fitness-renewal application and a fitness certificate (or an owner-change request and an owner profile) look like the same kind of number, and each series has gaps.

### 5.4 Files / storage

- **Bucket:** one private MinIO bucket `S3_BUCKET` (default `dscc-er`), created by `infra/minio/init-buckets.sh` (anonymous access none, app user limited to the bucket).
- **Storage:** Django S3Storage, path-style, no overwrite. Object key `<app>/<yyyy>/<mm>/<uuid>.<ext>`; the extension comes from the detected content, never from the uploaded name.
- **Links:** presigned GET, 300 s (`FILE_URL_EXPIRES_SECONDS`).
- **Limits:** `FILE_MAX_MB` = 5. Types: pdf, jpeg, png, webp; xlsx and csv for purpose IMPORT only. Nginx allows 210 MB on the manufacturer batch import (ZIP of images).
- **Access:** `core.files.can_access` (manufacturers see only their own uploads and chassis pictures). File purposes are listed in §5.2.
- **Dev database:** 382 `core_file` rows.

### 5.5 ER diagram (main tables)

```mermaid
erDiagram
  iam_organisation ||--o{ iam_user : employs
  iam_organisation ||--o| fleet_manufacturer : "is (MANUFACTURER)"
  iam_organisation ||--o{ finance_payee : "receives as"
  iam_user ||--o{ iam_userrole : holds
  iam_role ||--o{ iam_userrole : "granted as"
  iam_role ||--o{ iam_rolepermission : has
  iam_permission ||--o{ iam_rolepermission : in
  iam_user |o--o| person_person : "citizen link"

  geo_opzone ||--o{ geo_ward : contains
  geo_adminzone ||--o{ geo_ward : groups
  geo_ward ||--o{ geo_area : has
  geo_ward ||--o{ geo_garage : located
  geo_ward ||--|| police_policedivisionward : "mapped by"
  police_policedivision ||--o{ police_policedivisionward : covers
  police_policedivision ||--o{ police_inspectionplace : has
  police_inspectionplace ||--o{ police_inspectionslot : offers

  person_person ||--o| person_ownerprofile : "is owner"
  person_person ||--o| person_driverprofile : "is driver"
  person_driverprofile ||--o{ person_driver_licence : holds
  person_driverprofile ||--o{ person_drivercard : holds

  fleet_manufacturer ||--o{ fleet_approvedmodel : makes
  fleet_manufacturer ||--o{ fleet_chassis_batch : submits
  fleet_chassis_batch ||--o{ fleet_chassismaster : contains
  fleet_chassismaster |o--o| fleet_vehicle : "used by"
  fleet_vehicle ||--o{ fleet_vehicleownership : "owned via"
  person_person ||--o{ fleet_vehicleownership : owns
  fleet_vehicle ||--o{ fleet_vehiclegarage : "kept at"
  geo_garage ||--o{ fleet_vehiclegarage : hosts
  fleet_vehicle ||--o{ fleet_driverassignment : "driven by"
  fleet_vehicle ||--o{ fleet_vehiclebattery : fitted

  workflow_application }o--|| person_person : applicant
  workflow_application }o--o| fleet_vehicle : about
  workflow_application ||--o| workflow_formpurchase : "bought form"
  workflow_application ||--o{ workflow_applicationstep : stages
  workflow_applicationstep ||--o{ workflow_approvaltask : tasks
  workflow_application ||--o{ workflow_application_status : history
  workflow_application ||--o{ workflow_check_result : checks
  workflow_application ||--o{ police_inspectionbooking : books
  police_inspectionslot ||--o{ police_inspectionbooking : "slot of"
  workflow_approvalpolicy ||--o{ workflow_approvalstep : defines

  fleet_vehicle ||--o{ compliance_inspection : inspected
  compliance_inspection ||--o| compliance_fitnesscertificate : "Form-4"

  finance_payee ||--o{ finance_fee_type : collects
  finance_payee ||--o{ finance_invoice : "payable to"
  workflow_application ||--o{ finance_invoice : charges
  finance_invoice ||--o{ finance_invoice_line : lines
  finance_fee_type ||--o{ finance_invoice_line : priced
  finance_invoice ||--o{ finance_payment : "paid by"
  finance_payment ||--o| finance_receipt : receipt
  finance_invoice ||--o| finance_mushak63 : "VAT invoice"
  finance_payment ||--o{ finance_refund : refunded

  fleet_vehicle ||--o{ fleet_registration : registered
  fleet_registration }o--|| geo_opzone : "operating zone"
  fleet_registration ||--o{ fleet_qrtoken : QR
  fleet_registration ||--o{ fleet_bluebook : "Blue Book"
  fleet_registration ||--o{ fleet_document_print : "plate/card"
  fleet_registration ||--o{ fleet_document_handover : "OTP handover"
  fleet_registration ||--o{ compliance_annualcycle : "yearly cycles"
  fleet_registration ||--o{ fleet_registrationstatushistory : history
  fleet_registration ||--o{ enf_case : "cases"
  enf_offence_type ||--o{ enf_case : "offence"
  fleet_vehicle ||--o{ enf_accident : accidents
```

### 5.6 Differences from `DATABASE.md` (the code is trusted)

- **Table count:** DATABASE.md §3 says 98 tables; the code has 104 managed tables, 2 implicit M2M tables and 3 views.
- **Tables in code but missing from §3 or named differently:**
  - `enf_offence_type`, `enf_case`, `enf_evidence`, `enf_accident`: the doc plans `ops_offence_type`, `ops_case`, `ops_case_evidence`, `ops_accident`.
  - `police_policedivision`, `police_policedivisionward`, `police_inspectionplace`, `police_inspectionslot`, `police_inspectionbooking`: the doc says `police_division`, `police_division_ward`, `police_inspection_place`, `police_inspection_slot`, `police_booking`. No `db_table` is set.
  - `workflow_formpurchase`: the doc says `workflow_form_purchase`.
  - `fleet_document_handover`: §4.7 still says `fleet_handover` with other columns.
  - `person_driver_licence`: the doc says `person_driverlicence` with `valid_until`; the code has `issue_date`/`expiry_date`/`application_id`.
  - `reports_report_definition`, `reports_report_export` and the view `rpt_current_ownership`: missing.
  - §1 still mentions `telematics_gps_point`, which does not exist.
- **Stale enums in §3.2:**
  - ApplicationState still lists the pre-W5.1 set (AWAITING_PAYMENT, SUBMITTED, IN_REVIEW, APPROVED, ISSUED).
  - ApplicationType lacks FITNESS_RENEWAL, OWNER_CHANGE, VEHICLE_CHANGE, DRIVER_CHANGE.
  - Education is the old list.
  - PayChannel lacks EKPAY…PAY_ORDER.
  - ScopeType lacks POLICE_DIVISION and MANUFACTURER.
  - Notify Channel lacks PUSH.
  - About 40 enums (ApplicationKind, StageKind, FormSource, ChassisApproval, OrganisationKind, RoleKind, the police, enforcement and report enums …) are not listed at all.
  - §4.4 lists ChassisApproval `DISAPPROVED`, which is not in the code.
- **Missing columns:**
  - `workflow_application`: `police_division`, `reg_fee_reminded_on`, `form1_file`, `form1_generated_at` (only in §4).
  - `person_person.education_other`.
  - `geo_garage.photo_file` (migration geo/0006).
- **Constraint and key differences:**
  - `application_no` is a *partial* unique (≠ ''), not plain unique.
  - The Mushak constraint is `finance_mushak_payee_fy_seq` (payee, fy, seq), not `finance_mushak_fy_seq`.
  - The exclusion constraints `core_rule_no_overlap`, `finance_fee_no_overlap` and `finance_tax_no_overlap` and the fleet exclusion names are not documented.
  - Undocumented: the refund CHECKs, `finance_counter_day_unique`, `workflow_formbuy_source`, the iam triggers (only described in prose).
  - BIGINT/natural keys beyond those listed in §1: `core_eventlog`, `ops_qr_resolution`, `iam_loginevent`, `notify_smsoutbox`, `core_working_day`, `core_number_sequence`, `ops_registration_last_seen`, `rpt_*`.
- **Sequences and files:**
  - §3.3 misses CHB, REF, CASE, ACC, APL, DL, GAR, the request prefixes, the per-payee Mushak key and the shared FIT/OWN/DRV counters (§5.3).
  - §3.4 lists pdf/jpg/png uploads; the code also allows webp, and xlsx/csv for imports.

---

## 6. Workflows as built

Sources: `apps/workflow/{enums,engine,transitions,gates,approvals,forms,regfee,clock,reversals,issuance,handover,effects,service_requests,renewals}.py`, `seed_policies.py`, `compliance/`, `police/`, `finance/`, `notify/`. Every status change goes through `transitions.set_state`, which writes `workflow_application_status` and an audit row.

### 6.1 Application types and stage chains

| Type | Kind / number | Chain (seeded policy) |
| --- | --- | --- |
| NEW | NEW_REGISTRATION / `APP-YYYY-NNNNNN` | staged chain of 12 stages (§6.2) |
| REGULARISE | NEW_REGISTRATION / APP | ⚠ the **old 4-step chain** (verification → inspection → countersign → CRO); no payment or booking stages |
| FITNESS_RENEWAL | FIT | fitness fee → booking → inspection → countersign → Form-4 → COLLECTED (`workflow/renewals.py`) |
| OWNER_CHANGE / VEHICLE_CHANGE / DRIVER_CHANGE (W8.1) | OWN / VEH / DRV | SERVICE_FEE (payment) → VERIFICATION (verification_officer) → effect → COLLECTED (`service_requests.apply_service_effect`) |
| TRANSFER | TRF | verification_officer → CRO; effect `effects._transfer` |
| DUPLICATE_PLATE / DUPLICATE_BLUE_BOOK | DPL / DBB | one `officer` step; fee inactive at 0 → flag `FEE_PENDING_DSCC` |
| CANCEL | CNL | officer → CRO; effect `_cancel` |
| DRIVER_CARD | DRIVER_LICENCE / DLC | one `officer` step; licence `DL-…` issued by `person/licences.py` (W9.2) |
| GARAGE_LICENCE | NEW_REGISTRATION | ⚠ **no policy seeded**: a submitted application stays in UNDER_DSCC_VERIFICATION with no tasks |
| (RENEWAL_FEE) | REN | ⚠ kind and prefix exist, **no type maps to it and no REN- application is ever created** (W8.2 gap) |

### 6.2 New registration: statuses, transitions and triggers

**20 statuses:** DRAFT, FORM_BOUGHT, FITNESS_FEE_DUE, FITNESS_FEE_PAID, INSPECTION_SCHEDULED, FITNESS_FAILED, AWAITING_COUNTERSIGN, FITNESS_COMPLETED, REGISTRATION_FEE_DUE, REGISTRATION_FEE_PAID, UNDER_DSCC_VERIFICATION, RETURNED, AWAITING_FINAL_APPROVAL, REJECTED, APPEALED, REGISTERED, READY_FOR_COLLECTION, COLLECTED, CANCELLED, WITHDRAWN. Terminal: REJECTED (until appealed), COLLECTED, CANCELLED, WITHDRAWN.

**Seeded stages (`NEW`; every step ANY_ONE, SLA 5 working days unless stated):**

| # | Code | Kind / organisation | Role | Gates | Entry → done state | Other |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | FORM_FEE | PAYMENT / CITIZEN, fee FORM | – | – | → FORM_BOUGHT | number issued on payment |
| 2 | SUBMIT | TASK / CITIZEN | – | – | – | Form-1 PDF made at submit |
| 3 | FITNESS_FEE | PAYMENT / POLICE, fee FITNESS | – | – | FITNESS_FEE_DUE → FITNESS_FEE_PAID | payee treasury |
| 4 | BOOKING | BOOKING / POLICE | – | – | → INSPECTION_SCHEDULED | |
| 5 | INSPECTION | TASK / POLICE | police_inspector | INSPECTION_PASSED | → AWAITING_COUNTERSIGN | SLA 10; reject → FITNESS_FAILED |
| 6 | COUNTERSIGN | TASK / POLICE | police_countersigner | FITNESS_COUNTERSIGNED | → FITNESS_COMPLETED | SLA 7 |
| 7 | FITNESS_DOCS | SYSTEM | – | – | – | Form-4 + Form-1 re-render |
| 8 | REG_FEE | PAYMENT / CITIZEN, fee REG_BY_SEATS (REG_2P or REG_4P) | – | – | REGISTRATION_FEE_DUE → REGISTRATION_FEE_PAID | starts the 30-working-day clock |
| 9 | VERIFICATION | TASK / DSCC | verification_officer | DOCS_VERIFIED | UNDER_DSCC_VERIFICATION → | allow_reject; auto-skip `STRAIGHT_THROUGH_TO_CRO` (only if NID verified) |
| 10 | FINAL_APPROVAL | TASK / DSCC | cro | FEE_PAID, NID_LIMIT_OK, QUOTA_AVAILABLE | AWAITING_FINAL_APPROVAL → REGISTERED | emits `application.approved` |
| 11 | ISSUANCE | SYSTEM | – | – | → READY_FOR_COLLECTION | |
| 12 | COLLECTION | TASK / DSCC | collection_desk | HANDED_OVER | → COLLECTED | OTP handover |

**Transitions and triggers:**

| From → To | Trigger (who or what) |
| --- | --- |
| new → DRAFT | `forms.start_form`: citizen online, or counter (`application.create_counter`); FORM invoice raised |
| DRAFT → FORM_BOUGHT | paid hook `forms.on_invoice_paid` (online payment; counter cash `forms.sell_at_counter` with paper receipt no.; pay order). Legacy paper form: `forms.mark_legacy_paid` (`form.mark_legacy_paid`, remark ≥ 5 characters, flag `FORM_FEE_OUTSIDE_SYSTEM`, zero-amount FormPurchase) |
| FORM_BOUGHT → FITNESS_FEE_DUE | citizen/counter submits Form-1 (`services.submit_application` → `engine.start_workflow`) |
| FORM_BOUGHT → CANCELLED | job `workflow.expire_forms` (`FORM_EXPIRY_DAYS`, default 0 = off) or form-fee reversal before submit |
| FITNESS_FEE_DUE → FITNESS_FEE_PAID | paid hook `engine.on_invoice_paid`; retried by `workflow.resume_stalled_payments` (15 min) |
| FITNESS_FEE_PAID → INSPECTION_SCHEDULED | police `booking.manage` confirms the booking (`police.services.confirm` → `engine.confirm_booking`) |
| INSPECTION_SCHEDULED → AWAITING_COUNTERSIGN | police_inspector records the inspection (`inspection.record`) and approves the task (gate INSPECTION_PASSED) |
| INSPECTION_SCHEDULED → FITNESS_FAILED | inspector rejects (defect notice PDF) |
| FITNESS_FAILED → INSPECTION_SCHEDULED | new booking confirmed (`approvals.reopen_inspection`); only if `REINSPECTION_ALLOWED`, at most `REINSPECTION_MAX`; fee again if `REINSPECTION_FEE_AGAIN` |
| AWAITING_COUNTERSIGN → FITNESS_COMPLETED | police_countersigner (`fitness.countersign`), countersign rules (§6.5) |
| FITNESS_COMPLETED → REGISTRATION_FEE_DUE | SYSTEM step FITNESS_DOCS, then REG_FEE invoice (due date from `REG_FEE_DEADLINE_DAYS`) |
| REGISTRATION_FEE_DUE → REGISTRATION_FEE_PAID | paid hook; `engine.start_clock` (`DECISION_SLA_WD` = 30 working days) |
| REGISTRATION_FEE_DUE → CANCELLED | job `workflow.registration_fee_deadlines` (needs `REG_FEE_AUTO_CANCEL` and deadline > 0) |
| REGISTRATION_FEE_PAID → UNDER_DSCC_VERIFICATION (or → AWAITING_FINAL_APPROVAL) | the verification stage opens (or is skipped straight-through) |
| UNDER_DSCC_VERIFICATION → AWAITING_FINAL_APPROVAL | verification_officer approves (gate DOCS_VERIFIED) |
| UNDER_DSCC_VERIFICATION / AWAITING_FINAL_APPROVAL → REGISTRATION_FEE_DUE | registration-fee payment reversed (`payment.reverse` → `reversals._registration_fee`) |
| AWAITING_FINAL_APPROVAL → REGISTERED | CRO approves (`registration.approve_final`, gates) |
| any task stage → RETURNED → back to the returning stage | `approvals.return_for_correction`; citizen `approvals.resubmit` (no fee asked again) |
| VERIFICATION / FINAL_APPROVAL → REJECTED | `approvals.reject`; rejection letter PDF (async); refund request raised for a paid registration fee |
| REJECTED → APPEALED → REJECTED / reopened stage | applicant within `APPEAL_WINDOW_WD` (10); `appeal.decide` UPHELD (decider must outrank the rejecter) or OVERTURNED (reopens the rejecting stage, denies open refunds) |
| REGISTERED → READY_FOR_COLLECTION | async subscriber `issuance.on_application_approved` → `issue_registration` |
| READY_FOR_COLLECTION → COLLECTED | collection desk, OTP handover (`registration.handover`, gate HANDED_OVER) |
| DRAFT / FORM_BOUGHT / FITNESS_FEE_DUE / FITNESS_FAILED → WITHDRAWN | citizen `citizen/services.withdraw` |

```mermaid
stateDiagram-v2
  [*] --> DRAFT: start_form (FORM invoice)
  DRAFT --> FORM_BOUGHT: form fee paid (online / counter / pay order) or legacy mark
  DRAFT --> WITHDRAWN: citizen
  FORM_BOUGHT --> FITNESS_FEE_DUE: submit Form-1
  FORM_BOUGHT --> CANCELLED: form expired / fee reversed
  FORM_BOUGHT --> WITHDRAWN: citizen
  FITNESS_FEE_DUE --> FITNESS_FEE_PAID: fitness fee paid (treasury)
  FITNESS_FEE_DUE --> WITHDRAWN: citizen
  FITNESS_FEE_PAID --> INSPECTION_SCHEDULED: police confirm booking
  INSPECTION_SCHEDULED --> AWAITING_COUNTERSIGN: inspector passes
  INSPECTION_SCHEDULED --> FITNESS_FAILED: inspector fails
  FITNESS_FAILED --> INSPECTION_SCHEDULED: re-inspection booked (setting)
  FITNESS_FAILED --> WITHDRAWN: citizen
  AWAITING_COUNTERSIGN --> FITNESS_COMPLETED: traffic countersign
  FITNESS_COMPLETED --> REGISTRATION_FEE_DUE: system: Form-4 + Form-1
  REGISTRATION_FEE_DUE --> REGISTRATION_FEE_PAID: registration fee paid (clock starts)
  REGISTRATION_FEE_DUE --> CANCELLED: deadline job
  REGISTRATION_FEE_PAID --> UNDER_DSCC_VERIFICATION: verification opens
  REGISTRATION_FEE_PAID --> AWAITING_FINAL_APPROVAL: straight-through
  UNDER_DSCC_VERIFICATION --> AWAITING_FINAL_APPROVAL: verification officer
  UNDER_DSCC_VERIFICATION --> RETURNED: return
  UNDER_DSCC_VERIFICATION --> REJECTED: reject
  UNDER_DSCC_VERIFICATION --> REGISTRATION_FEE_DUE: fee reversed
  AWAITING_FINAL_APPROVAL --> REGISTERED: CRO approves
  AWAITING_FINAL_APPROVAL --> RETURNED: return
  AWAITING_FINAL_APPROVAL --> REJECTED: reject
  AWAITING_FINAL_APPROVAL --> REGISTRATION_FEE_DUE: fee reversed
  RETURNED --> UNDER_DSCC_VERIFICATION: resubmit (back to returning stage)
  RETURNED --> AWAITING_FINAL_APPROVAL: resubmit (CRO returned)
  REJECTED --> APPEALED: appeal in window
  APPEALED --> REJECTED: upheld
  APPEALED --> AWAITING_FINAL_APPROVAL: overturned
  REGISTERED --> READY_FOR_COLLECTION: issuance
  READY_FOR_COLLECTION --> COLLECTED: OTP handover
  COLLECTED --> [*]
  CANCELLED --> [*]
  WITHDRAWN --> [*]
```

`transitions.ALLOWED` is wider than the diagram: any in-progress state may go to any in-progress state, so the table guards terminal states but not the order of stages. Only the engine enforces the order.

### 6.3 Approval policies, gates, SLA

- **Policies seeded** (`workflow_approvalpolicy` 12 rows, `workflow_approvalstep` 38 rows): NEW (12 stages above); FITNESS_RENEWAL (stages 3–7); REGULARISE (old 4 steps: verification_officer SLA 5 DOCS_VERIFIED → police_inspector SLA 10 INSPECTION_PASSED → police_countersigner SLA 7 FITNESS_COUNTERSIGNED → cro SLA 5 DOCS_VERIFIED+FEE_PAID+NID_LIMIT_OK+QUOTA_AVAILABLE); TRANSFER (verification_officer DOCS_VERIFIED → cro); DUPLICATE_PLATE, DUPLICATE_BLUE_BOOK, DRIVER_CARD (one officer step); CANCEL (officer → cro); OWNER_CHANGE / VEHICLE_CHANGE / DRIVER_CHANGE (SERVICE_FEE payment → verification_officer). Edited at Settings → Policies (`settings.policies_manage`); `engine.validate_policy_steps` refuses unknown gates.
- **Engine:** the policy is copied onto the application as `ApplicationStep` rows. Steps sharing a number run in parallel. Modes: ANY_ONE / ALL (snapshot of eligible users) / MIN_N. A task is eligible to role + scope (zone, ward or POLICE_DIVISION) + `approval.act`; `dscc_admin` and `super_admin` can act on every task. SLA job `workflow.refresh_sla` (hourly) sets GREEN/AMBER/RED and emits `task.sla_amber` / `task.sla_breached`.
- **Gates (8, `workflow/gates.py`):** DOCS_VERIFIED, NID_PRESENT, FEE_PAID, INSPECTION_PASSED, FITNESS_COUNTERSIGNED, NID_LIMIT_OK (blocks only in BLOCK mode; WARN needs an acknowledgement + comment), QUOTA_AVAILABLE (zone by `ZONE_SOURCE`), HANDED_OVER. They are checked on approve (`GATE_FAILED`).
- **Checks** (`workflow_check_result`): rerunnable application checks (NID, chassis, quota …), shown on the decision panel; "Run the checks again" button.
- **Decision clock:** `workflow.decision_clock` 07:00, warnings at `DECISION_WARN_DAYS` [15, 7, 5] days left; optional escalation `DECISION_ESCALATE_ON_DUE`.
- ⚠ **Code defect:** in `engine.complete_application` the W8.1 service-effect branch appears **twice** (`engine.py` ≈ lines 806 and 822). The second copy cannot be reached. It does no harm today, but it is dead duplicated code.

### 6.4 Events and subscribers (`apps/core/events.py`: logged in `core_eventlog`, dispatched after commit)

| Event(s) | Emitted in | Subscribers other than notify |
| --- | --- | --- |
| application.approved | workflow/engine.py | `issuance.on_application_approved` (async): issues the registration for NEW/REGULARISE, otherwise `effects.effect_for_application` |
| application.rejected | workflow/approvals.py | `rejection.on_application_rejected` (async): rejection letter PDF |
| appeal.decided | workflow/appeals.py | `appeals.on_appeal_decided`: decision letter PDF |
| registration.issued | workflow/issuance.py | `on_registration_issued`: Blue Book, certificate, Form-1 PDFs |
| registration.documents_needed | workflow/effects.py | `on_documents_needed`: regenerate PDFs |
| task.assigned, task.approved, task.claimed, task.escalated, task.reassigned, task.sla_amber, task.sla_breached; application.submitted, .in_review, .returned, .clarification_requested, .clarified, .withdrawn, .fitness_failed, .stage_resume_failed, .form_number_failed, .reg_fee_due_soon, .reg_fee_cancelled, .reg_fee_reversed, .decision_warning, .decision_overdue, .appealed | workflow/* | notify only |
| form.bought, form.expired | workflow/forms.py | notify |
| booking.requested, .confirmed, .rescheduled, .cancelled, .no_show, .reminder_day, .reminder_soon | police/services.py, jobs.py | notify |
| fitness.inspected, .failed, .passed, .countersigned, .revoked, .expired, .renewal_due | compliance/* | notify |
| renewal.due, renewal.overdue; registration.life_ending, .cancelled, .transferred, .suspended, .handed_over, .qr_reissued, .service_done | compliance/cycles.py, jobs.py, fleet, workflow | notify (`registration.service_done` not catalogued, see below) |
| invoice.created, .paid, .cancelled; payment.received, .failed, .mismatch, .reversed | finance | notify |
| manufacturer.licence_expiring, .licence_expired; chassis.batch_submitted, .batch_verified, .batch_reviewed | fleet | notify |
| enforcement.case_filed, _settled, _forwarded, _withdrawn; accident.recorded | enforcement/services.py | notify |
| export.ready | reports/services.py | notify |
| nid_limit.flagged, nid_limit.owner_flagged; scan.recorded; issuance.failed, issuance.documents_failed; rejection.letter_failed; appeal.letter_failed; notify.daily_cap_near | various | notify / none |

Every code in `reports/cache.py INVALIDATING` also drops the report cache (synchronous).

**Paid / reversed hooks** run inside the payment transaction (`finance/invoices.py register_paid_hook`). Paid: Mushak-6.3 issue, form number, payment-stage resume, annual cycle compliance, fine → case SETTLED. Reversed: Mushak cancel, application rollback, cycle rollback.

⚠ **Event gaps (verified):**
- `registration.service_done` is emitted but is **not in the notify catalogue, event names or defaults**. The notify completeness test flags it (TODO.md W8.2).
- Emitted but with no notification rule: `application.fitness_failed`, `application.stage_resume_failed`, `application.form_number_failed`, `issuance.documents_failed`, `rejection.letter_failed`, `appeal.letter_failed`.
- Catalogued but without a default rule (nothing is sent until an admin enables one): `application.clarified`, `.withdrawn`, `.in_review`, `task.claimed`, `task.approved`, `task.reassigned`, `fitness.passed`, `.revoked`, `.inspected`, `nid_limit.owner_flagged`, `registration.qr_reissued`.
- `registration.reinstated` is listed in the report cache but never emitted; there is no reinstate service.

### 6.5 Payment flow

| Fee | When charged | Amount (seed) | VAT 15 % | Payee | Invoice kind |
| --- | --- | --- | --- | --- | --- |
| FORM | buying the form (stage 1, before the application number) | 100 | no | DSCC | APPLICATION |
| FITNESS | stage 3 after Form-1 submit; again on re-inspection if `REINSPECTION_FEE_AGAIN`; fitness renewal | 1,000 | yes | GOB_TREASURY ("Police") | FITNESS |
| REG_2P / REG_4P | stage 8 after countersign, by seats | 8,000 / 10,000 | yes | DSCC | APPLICATION |
| RENEW_2P / RENEW_4P | annual cycle 2–12 opens (none in cycle 1) | 4,000 / 5,000 | yes | DSCC | RENEWAL |
| LATE_RENEWAL | added to an overdue renewal | 0, **inactive** | yes | DSCC | RENEWAL |
| OWNER_CHANGE / VEHICLE_CHANGE / DRIVER_CHANGE | SERVICE_FEE stage (W8.1) | 500 each | yes | DSCC | REQUEST |
| PLATE_PRINT / CARD_PRINT | reprints only (first plate and card free, W7.2) | 100 each | yes | DSCC | MANUAL |
| TRANSFER, DUP_PLATE, DUP_BLUE_BOOK | request | 0, **inactive** (DSCC to decide) | yes | DSCC | REQUEST |
| OWNER_INFO_CHANGE | ⚠ seeded (1,000) but **nothing charges it** (R6.1 leftover, replaced by OWNER_CHANGE) | 1,000 | yes | DSCC | – |
| FINE | enforcement case | per offence; default `ENFORCEMENT_DEFAULT_FINE` 500 | yes | GOB_TREASURY | FINE |

- **Payees:** DSCC and GOB_TREASURY (`TREASURY_FEES` = FITNESS, FINE). One payee per invoice (`INVOICE_MIXED_PAYEES` otherwise). Counter, pay-order and bank-slip payments are recorded by the payee's own operators: `payment.record_dscc` or `payment.record_police`, each together with `payment.record_counter`.
- **Channels** (`finance_channel`, 11 rows):
  - Online: BKASH, EKPAY, JANATA, DHAKA_BANK, BRAC, MTB, COMMUNITY, SHIMANTO, DBBL_NEXUS (card).
  - Offline: COUNTER, PAY_ORDER.
  - NAGAD, ROCKET, SSLCOMMERZ, BANK and MOCK exist in the enum only.
  - Every online channel runs through the **mock gateway** (§4.9).
- **VAT:** `finance_tax_setting` VAT 15 %, Tax 0 % (versioned). Rounded half-up to whole taka per line; rates are copied onto the line.
- **Mushak-6.3:** issued by the paid hook for every fully paid invoice with VAT > 0. Serial `৬.৩-[PAYEE-]FY-NNNNNNN`, gap-free per payee per fiscal year. PDF after commit with a "BIN pending" watermark until the BIN is set. Cancelled on reversal.
- **Receipts:** `RCP-YYYY-NNNNNN` with a QR to a public verify page.
- **Refunds** (W3.2): REQUESTED → APPROVED/DENIED (`finance.refund_decide`, two people) → PAID_OUT. Treasury refunds need `REFUND_ENABLED_TREASURY` (off). A CRO rejection after a paid registration fee raises a refund request automatically.
- **Reconciliation:** CSV statement per channel. Matched by txn id, else reference + amount ± 1 day; unmatched lines are LINKED or EXPLAINED; a duplicate statement is refused (content hash). `make mock-statement` produces test files.
- **Counter day:** OPEN → CLOSED → VERIFIED per operator; a closed day blocks more cash; cash refunds come off the drawer.
- **Online payment jobs:** `finance.poll_payments` every 5 min (query after 2 min, cancel after 60 min).

### 6.6 Fitness flow (police)

- **Divisions:** MOTIJHEEL, WARI, LALBAGH, RAMNA (`seed_police`), one inspection place each (placeholder coordinates). All 75 wards are mapped by ward-number bands with `needs_review` (to be confirmed by Police). Edited with `division.manage`.
- **Routing:** division of the garage's ward, else the registration ward; manual `set_division`; an unmapped ward gives `DIVISION_UNROUTED`.
- **Booking:** slots published by `slot.manage` (date, time, capacity, row-locked). The citizen takes a slot or proposes 1–3 dates (`BOOKING_MODE`). Police `booking.manage` confirm / reschedule / cancel / no-show / claim. `TASK_ASSIGNMENT` SHARED_QUEUE or LEAST_BUSY. Reminders every 15 min (24 h and 2 h before).
- **Inspection** (`inspection.record`): versioned checklist (10 items; 5 Schedule IV items protected). The result is computed on the server from the limits (horn 40 dB, speed 25 km/h, settings for the chassis limits). The inspector context panel shows applicant, booking, documents and a **manufacturer-vs-applicant comparison** (chassis master values vs what was declared) with three ticks (documents, NID, chassis) that must be done before PASS. FAIL → defect notice PDF.
- **Countersign:** `fitness.countersign`. `COUNTERSIGN_SAME_OFFICER_ALLOWED` = false, `COUNTERSIGN_SAME_DIVISION_ONLY` = true; the super admin is exempt. The certificate becomes VALID for `FITNESS_VALIDITY_MONTHS` (12) months; a refusal counts as a revocation.
- **Form-4** (Schedule IV, `templates/pdf/fitness_certificate.html`): produced at pass, at countersign, and at issuance (adds registration number + QR). Citizen sees it if `CITIZEN_CAN_SEE_FORM4`.
- **Fitness renewal** (W6.3): offered from the largest of `FITNESS_RENEWAL_REMINDER_DAYS` [60, 30, 7] before expiry; reminders at 03:00, expiry at 02:30; expired = not legal to operate.

### 6.7 Issuance

- **One transaction** (`workflow/issuance.py`): registration ACTIVE + status history; vehicle REGISTERED; chassis USED; QR token; Blue Book `BB-YYYY-NNNNNN` (snapshot with NID and mobile masked); annual cycle 1; application READY_FOR_COLLECTION. PDFs are made after commit.
- **Numbers:** registration number `DSCC-ER-YYYY-NNNNNN`. Plate number from `fleet/numbering_format.py` (settings `FORMAT`, effective-dated): `[city][sep][zone part][sep][ward 2 digits][sep][global 5-digit serial REG-SERIAL]`, e.g. ঢাকা দক্ষিণ-ক-০৭-০০০০১. Zone part BANGLA_LETTER / ZONE_NUMBER / FIXED / NONE. The zone comes from the garage (`ZONE_SOURCE` = GARAGE) or the owner address.
- **Validity:** `REG_VALIDITY_YEARS` 12, economic life 12 years.
- **Plate PDF:** on request (`registration.print_plate`). Gate: registration ACTIVE + current cycle paid + reprint fee. Template by `PLATE_TEMPLATE`: DSCC (yellow, green band) or FORM3 (Gazette Form-3, white on zone colour, QR). Every print is logged.
- **Registration card:** A6 or CR80, two pages, owner photo, QR, rules text `CARD_RULES_BN` (a Gazette draft).
- **Blue Book PDF:** rendered from the stored snapshot. The citizen downloads card and Blue Book only if `CITIZEN_CAN_DOWNLOAD_CARD` / `_BLUEBOOK` (both off).
- **QR:** opaque 22-character token, URL `{OFFICER_BASE_URL}/q/{token}`. The resolver needs a staff login with `profile.view_via_qr`, is throttled and logs to `ops_qr_resolution`. A reissue revokes the old token.
- **OTP handover:** collection desk sends a code (SMS or email, `iam_otp` HANDOVER), ticks the items and records `fleet_document_handover`. COLLECTED follows.

### 6.8 Renewal cycles, suspend and cancel

- **Annual cycles 1–12** (`compliance/cycles.py`): UPCOMING → OPEN (renewal invoice `max(RENEWAL_REMINDER_DAYS)` before the period; LATE_RENEWAL inactive) → COMPLIANT (paid + covering fitness) / OVERDUE (after due + `RENEWAL_GRACE_DAYS` 0) / WAIVED (`cycle.waive`). Jobs at 01:00 and 01:30. Overdue = flag + notice, no automatic suspension. ⚠ The renewal invoice is **not linked to a REN- request number** (W8.2 gap).
- **Suspend** (W8.2): `registration.suspend` with a reason; history row; QR stays live; `registration.suspended`. ⚠ **No reinstate.**
- **Cancel:** CANCEL application (`registration.cancel`) or the end-of-life job (02:45). Revokes QR, vehicle CANCELLED, assignments ended.
- **Enforcement links:** an open case on a live registration offers suspend/cancel action links (W10.2).

### 6.9 Notifications per event and channel (`notify/defaults.py`, uncommitted changes included)

Channels: EMAIL, SMS, IN_APP, PUSH. ⚠ **No default rule uses SMS or PUSH.** SMS is switched on per cell in the matrix by an admin; push has no provider.

| Event | Recipient → channels |
| --- | --- |
| application.submitted | applicant EMAIL+IN_APP; zone verification_officer IN_APP |
| form.bought, form.expired | applicant EMAIL+IN_APP |
| booking.requested | division staff IN_APP |
| booking.confirmed, .rescheduled, .no_show, .reminder_day, .reminder_soon | applicant EMAIL+IN_APP |
| booking.cancelled | applicant IN_APP; division staff IN_APP |
| application.returned, .clarification_requested, .approved, .rejected; appeal.decided | applicant EMAIL+IN_APP |
| application.appealed | holders of `appeal.decide` IN_APP |
| application.reg_fee_due_soon, .reg_fee_cancelled, .reg_fee_reversed; registration.handed_over | applicant EMAIL+IN_APP |
| application.decision_warning | zone verification_officer IN_APP; zone cro EMAIL+IN_APP |
| application.decision_overdue | zone cro EMAIL+IN_APP; `settings.policies_manage` IN_APP |
| task.assigned, task.sla_amber | task assignees IN_APP |
| task.sla_breached | assignees EMAIL+IN_APP; zone cro EMAIL+IN_APP |
| task.escalated | escalation target EMAIL+IN_APP |
| nid_limit.flagged | zone cro IN_APP |
| registration.issued, fitness.failed, renewal.due, renewal.overdue, fitness.expired, fitness.renewal_due, registration.life_ending, .cancelled, .suspended, invoice.created, payment.received, payment.failed, payment.reversed, enforcement.case_*, accident.recorded | owner EMAIL+IN_APP |
| fitness.countersigned | owner IN_APP |
| registration.transferred | owner and new owner EMAIL+IN_APP |
| payment.mismatch | `reconciliation.manage` EMAIL+IN_APP |
| manufacturer.licence_expiring / _expired | the manufacturer organisation EMAIL+IN_APP; `chassis.manage` IN_APP |
| chassis.batch_submitted / _verified / _reviewed | `chassis.verify` / `chassis.approve` / the manufacturer organisation EMAIL+IN_APP |
| export.ready | requester EMAIL+IN_APP (uncommitted rewrite) |
| issuance.failed | `registration.issue_documents` EMAIL+IN_APP |
| notify.daily_cap_near | `notification.log_view` IN_APP |

Templates: 104 rows (`notify_template`, bn and en per channel); 64 rules; 79 catalogued events. Messages are deduplicated per event × recipient × channel, retried with backoff, and capped daily (Gmail).

---

## 7. Access control as built

Sources: `apps/iam/{registry,models,selectors,scoping,access,super_admin,authentication}.py`, `iam/services/`, `apps/core/permissions.py`, `apps/core/audit.py`, iam migrations 0008–0010.

### 7.1 Organisations, offices, organisation admins

- **Organisations** (`iam_organisation`, W1.1): kinds DSCC, POLICE, TREASURY (payee only, no staff), MANUFACTURER (one organisation per manufacturer), CITIZEN.
  - In the DB (8): CITIZEN, DSCC, POLICE, TREASURY and 4 sample manufacturers (MFR-SAMPLE, MFR-SAMPLE-ELECTRIC, MFR-SAMPLE-ELECTRIC-2, MFR-SIM).
  - Every user must belong to one (CHECK `iam_user_has_organisation`).
- **No departments model.** `iam_office` (HQ / ZONAL / WARD / COUNTER / INSPECTION) is a posting and scope master. 5 offices are seeded (HQ Nagar Bhaban, ZONAL-1..4, SAMPLE). Staff have a `StaffProfile` and a `Posting` history.
- **Role kinds:** DSCC / POLICE / MANUFACTURER / SYSTEM. DB triggers (`iam_role_kind_ok` …) allow a role only for a user whose organisation has the same kind; SYSTEM roles go to DSCC users only.
- **Organisation admins:** `dscc_admin`, `police_admin`, `manufacturer_admin` (`is_org_admin`).
  - Each manages only its own organisation's users and roles (`can_manage_organisation`, `org.user_manage`); rows of other organisations give 404.
  - Two ceilings apply: an admin cannot grant a permission they do not hold, and `super_admin` can be granted only by the super admin.
  - This is the only delegation; there is no per-task or per-person delegation model.
- **Organisation-owned data:** `organisation_queryset()`. The super admin and DSCC see every organisation's rows; Police and manufacturers see their own.

### 7.2 Roles and permissions

**125 permissions** (98 ACTION, 21 PAGE, 4 REPORT, 2 FIELD), all active; registry `iam/registry.py`.
- By module: admin 22, finance 13, person 11, applications 10, registration 10, fleet 10, settings 8, enforcement 7, approvals 5, booking 5, reports 5, dashboard 3, fitness 3, notifications 3, gps 3, garage 2, and one each for assistant, accidents, data_import, intercc, files.
- The settings permissions (`settings.dscc.{registration,citizen,licence}`, `settings.police.{fitness,countersign,assignment,enforcement}`, `settings.system`) are generated from the settings registry.

**18 roles in code** (`DEFAULT_ROLES`, `seed_roles`), plus 6 leftover `zone_clerk_*` roles in the dev DB (from tests/demo; 1 holder each).

| Role | Kind | Org admin | Rank | Perms code / DB | Holders | Notable permissions |
| --- | --- | --- | --- | --- | --- | --- |
| super_admin | SYSTEM | – | 90 | 125 / 125 | 2 | everything; act-as citizen/manufacturer; exempt from countersign rules |
| dscc_admin | DSCC | yes | 80 | 120 / 120 | 3 | all except `settings.police.*`, `settings.system` |
| police_admin | POLICE | yes | 70 | 47 / 47 | 1 | union of police roles + users/roles in the Police organisation, `settings.police.*`, `division.manage` |
| manufacturer_admin | MANUFACTURER | yes | 60 | 11 / 11 | 1 | `page.manufacturer`, `manufacturer.chassis_manage`, own users/roles |
| cro | DSCC | – | 50 | 31 / **30** | 20 | `registration.approve_final`, `registration.reject`, `registration.suspend`, `chassis.approve`, `appeal.decide`, `finance.mushak_cancel` |
| police_countersigner | POLICE | – | 40 | 16 / **13** | 1 | `fitness.countersign`, police dashboard/bookings |
| verification_officer | DSCC | – | 30 | 25 / 25 | 29 | `application.verify_documents`, `application.return`, `application.change_garage`, `chassis.verify`, `person.view_full_nid` |
| police_inspector | POLICE | – | 30 | 22 / **19** | 2 | `inspection.record`, `booking.manage`, `slot.manage`, `violation.record` |
| case_officer | POLICE | – | 30 | 22 / **21** | 0 | `case.manage`, `case.action_fine`, `case.action_suspend`, `accident.record`, `settings.police.enforcement` |
| finance_officer | DSCC | – | 30 | 22 / 22 | 12 | `payment.record_*`, `payment.reverse`, `reconciliation.manage`, `finance.refund_decide`, `cycle.waive`, `report.revenue` |
| officer | DSCC | – | 20 | 35 / **34** | 35 | persons, vehicles, garages, `registration.print_*`, `registration.transfer`, `registration.cancel`, `driver.issue_card` |
| collection_desk | DSCC | – | 15 | 20 / 20 | 0 | `registration.handover`, print, counter payments |
| data_entry_operator | DSCC | – | 10 | 18 / 18 | 57 | `application.create_counter`, `person.create`, `payment.record_counter`, `payment.record_dscc` |
| police_operator | POLICE | – | 10 | 16 / 16 | 0 | `payment.record_police`, bookings, slots |
| manufacturer_user | MANUFACTURER | – | 10 | 5 / 5 | 0 | own chassis |
| police_viewer | POLICE | – | 5 | 9 / 9 | 1 | read owners/vehicles, full NID, QR |
| report_viewer | DSCC | – | 5 | 8 / 8 | 0 | dashboards, `report.operations` |
| auditor | DSCC | – | 0 | 31 / 31 | 0 | every PAGE and REPORT permission, `audit.view`; no write |

- ⚠ **DB ≠ code (dev DB):** the role-permission rows lag the code.
  - cro, officer, case_officer: missing `report.export`.
  - police_countersigner, police_inspector: missing `page.reports`, `report.export`, `report.operations` (added by the uncommitted W11.1 registry change).
  - `seed_roles --add-missing` would fix them; that is a write and was not run.
- **Base set for most roles:** `page.dashboard`, `file.upload`, `staff.edit_own_profile`, `document.view`. Any role with `page.owners` or `page.vehicles` also gets `profile.view_via_qr` (except auditor).
- **`seed_admins`** (`SEED_ADMIN_EMAILS`) grants `dscc_admin` (ALL) plus verification_officer, cro, officer, data_entry_operator and finance_officer.

### 7.3 Zone scoping

- **Where the scope lives:** on the role assignment (`iam_userrole.scope_type` + `scope_ids`, with validity dates). Scope types: ALL, OP_ZONE, WARD, OFFICE, POLICE_DIVISION, MANUFACTURER; ids are validated by a registry (geo, police, iam).
- **Resolution:** `selectors.effective_access` builds, for each permission, the union of scopes from today's valid assignments (ALL wins). It is cached for 60 s with version bumps on change; `super_admin` → ALL.
- **Enforcement:** `scope_queryset(qs, user, perm, scope_paths=…)` and `ScopedQuerySetMixin`. They fail closed: no scope → empty; an unmapped type adds nothing; out-of-scope rows give 404.
- **Used in:** fleet profiles, geo views, police selectors, enforcement selectors, Mushak, report datasets, workflow selectors and approvals.

### 7.4 Citizen vs staff separation

- **Account type follows the Keycloak client:** `azp` = citizen-portal → CITIZEN, otherwise STAFF. A mismatch raises `AccountTypeMismatch` (a staff account on the citizen portal gets "This account cannot be used for this portal"), except for the designated super admin.
- **Creation:** citizens are created on first sign-in; staff only if `KEYCLOAK_AUTOPROVISION_STAFF` (dev).
- **Permission classes:** `IsCitizenUser` on `/api/v1/citizen/` (object-level: own applications only); `IsStaffUser`; `HasPermission` fails closed and needs `permission_map`/`required_permission`. `user_has_permission` is False for citizens.
- **Origins:** the portals are on different origins (8080 citizen, 8090 officer), each with its own Keycloak client.
- **Act-as:** `X-Act-As-Citizen` (citizen API) and `X-Act-As-Manufacturer` (`/fleet/portal/`) for the super admin only; audited `iam.act_as_*` (writes always, reads once per 10 min per target).

### 7.5 Super admin creation

- **`seed_super_admin`** (env `SUPER_ADMIN_EMAIL`, `SUPER_ADMIN_PASSWORD` ≥ 12 characters, `SUPER_ADMIN_NAME`): seeds permissions/roles, creates or resets the Keycloak user (CONFIGURE_TOTP), and creates the Django STAFF user in DSCC with `super_admin` ALL. Audited.
- **`super_admin.ensure()`** runs after every `migrate` and on `docker compose up` (seed-admins service). It re-activates and re-grants the designated account. The account cannot be disabled or have its role ended through the API (ADR-W-025).
- **`bootstrap_admin`** (env `BOOTSTRAP_ADMIN_EMAIL`, `_NAME`, `_PASSWORD`) is the production one-shot first admin. It is still present beside `SUPER_ADMIN_*` (TODO.md asks the human to decide).
- **Dev DB:** 2 holders of `super_admin`. STATUS.md says the former account's role was revoked on the `.12` demo, not here.

### 7.6 Audit and change logging

- **`core.audit.record(...)` → `core_audit_log`** (append-only; ORM blocks update/delete).
  - Each row holds: time, actor user + actor type (USER / CITIZEN / SYSTEM), action, entity, entity_id, before/after JSON, IP (proxy-aware), user agent, request id.
  - PII is redacted from before/after: nid*, password, secret, token, mobile, phone, addresses, mail password.
  - A failed audit write raises only in DEBUG/test (`AUDIT_RAISE_ON_FAILURE`).
- **DB: 4,326 rows.** UPDATE 1979, CREATE 1561, CONFIG_CHANGE 430, PAYMENT 134, VIEW_SENSITIVE 76, APPROVE 56, SUBMIT 36, EXPORT 15, LOGIN 14, ISSUE 13, CANCEL 8, REJECT 2, IMPORT 2.
- **Entities audited:** every write service in iam, core, workflow, fleet, person, finance, compliance, police, enforcement, geo, notify, reports and ops (about 80 entity names), including NID reveals (VIEW_SENSITIVE), act-as, settings and rules (CONFIG_CHANGE), and exports.
- **History tables:**
  - `core_setting` and `core_regulatory_rule` (dated versions + reason/gazette ref; history API).
  - `finance_fee_type` and `finance_tax_setting` (dated versions).
  - `workflow_application_status`, `workflow_applicationevent`, `fleet_registrationstatushistory`.
  - Ownership/garage/driver periods, battery history, `iam_loginevent` (Keycloak events synced every 60 s), `core_eventlog`.
- **UI:** Audit log page `/officer/admin/audit` (`page.audit`, `audit.view`).
- **Gap (known):** Keycloak authentication events go to `iam_loginevent`, not to the audit log.

---

## 8. Master settings and fees as built

Values read from the dev database on 2026-11-30 (read-only queries). Settings live in `core_setting`: versioned by date, registry `apps/core/settings_registry.py`, read with `settings_store.get_value`.
- **Where edited:** Officer portal → Settings hub `/officer/settings` (tabs DSCC / Police / System, generic form `RegistrySettings`).
- **API:** `GET /api/v1/core/settings/` (only the keys the user may change), `POST /api/v1/core/settings/<key>/versions/`, `GET …/<key>/history/`.
- **Permission:** `settings.<owner>.<group>` or `settings.system`.

**Every registry key still has its single default version (from 2026-01-01); nobody has changed a setting yet.**

### 8.1 Settings registry (key · type · current value)

**DSCC · registration** (`settings.dscc.registration`)

| Key | Type | Value |
| --- | --- | --- |
| INPUT_LANGUAGE | BN_ONLY / BN_EN | BN_ONLY |
| DOC_MIN_WIDTH_PX / DOC_MIN_HEIGHT_PX | int | 600 / 400 |
| SIGNATURE_MIN_WIDTH_PX / _HEIGHT_PX | int | 200 / 60 |
| DOC_BLUR_MIN_SCORE | int 0–1000 | 20 |
| NID_OCR_HINT | bool | false |
| CHASSIS_MAX_SPEED_LIMITER_KMH | decimal | 25 |
| CHASSIS_MAX_HORN_DB | decimal | 40 |
| REFUND_ENABLED_TREASURY | bool | false |
| REFUND_REQUIRES_TWO_PEOPLE | bool | true |
| REG_FEE_DEADLINE_DAYS | int | 0 (no deadline) |
| REG_FEE_REMINDER_DAYS | int | 3 |
| REG_FEE_AUTO_CANCEL | bool | false |
| STRAIGHT_THROUGH_TO_CRO | bool | false |
| PLATE_TEMPLATE | DSCC / FORM3 | DSCC |
| ZONE_SOURCE | GARAGE / OWNER_ADDRESS | GARAGE |
| FORM_EXPIRY_DAYS | int | 0 (no expiry) |
| DECISION_WARN_DAYS | list | [15, 7, 5] |
| DECISION_ESCALATE_ON_DUE | bool | false |

**DSCC · citizen** (`settings.dscc.citizen`)

| Key | Type | Value |
| --- | --- | --- |
| CITIZEN_CAN_SEE_FORM4 | bool | true |
| CITIZEN_CAN_DOWNLOAD_CARD | bool | false |
| CITIZEN_CAN_DOWNLOAD_BLUEBOOK | bool | false |
| SERVICE_DOCS_FREE | bool | true |

**DSCC · licence** (`settings.dscc.licence`)

| Key | Type | Value |
| --- | --- | --- |
| DRIVER_LICENCE_REQUIRED_ITEMS | list | [] |
| DRIVER_LICENCE_VALIDITY_MONTHS | int | 12 |
| GARAGE_BLOCK_AT_CAPACITY | bool | false (read in `fleet/services.py:668`; ⚠ TODO.md W9.1 still says "not yet wired": docs ≠ code) |

**Police · fitness** (`settings.police.fitness`)

| Key | Type | Value |
| --- | --- | --- |
| FITNESS_VALIDITY_MONTHS | int | 12 |
| FITNESS_RENEWAL_REMINDER_DAYS | list | [60, 30, 7] |
| NID_AUTO_CHECK | bool | true |
| REINSPECTION_ALLOWED | bool | false |
| REINSPECTION_MAX | int | 1 |
| REINSPECTION_FEE_AGAIN | bool | true |

**Police · countersign** (`settings.police.countersign`)

| Key | Type | Value |
| --- | --- | --- |
| COUNTERSIGN_SAME_OFFICER_ALLOWED | bool | false |
| COUNTERSIGN_SAME_DIVISION_ONLY | bool | true |

**Police · assignment** (`settings.police.assignment`)

| Key | Type | Value |
| --- | --- | --- |
| TASK_ASSIGNMENT | SHARED_QUEUE / LEAST_BUSY | SHARED_QUEUE |
| ESCALATE_ON_SLA | bool | false |
| BOOKING_MODE | SLOTS_OR_PROPOSE / SLOTS_ONLY / PROPOSE_ONLY | SLOTS_OR_PROPOSE |
| BOOKING_REMINDER_DAY_HOURS | int | 24 |
| BOOKING_REMINDER_SOON_HOURS | int | 2 |

**Police · enforcement** (`settings.police.enforcement`)

| Key | Type | Value |
| --- | --- | --- |
| ENFORCEMENT_DEFAULT_FINE | decimal | 500 |

**System** (`settings.system`)

| Key | Type | Value |
| --- | --- | --- |
| CITIZEN_PORT / OFFICER_PORT | int | 8080 / 8090 |
| ADAPTER_SMS_ENABLED / ADAPTER_EMAIL_ENABLED / ADAPTER_PAYMENTS_ENABLED / ADAPTER_NID_ENABLED | bool | true |
| SMS_SENDER_NAME | text | DSCC |
| AUDIT_RETENTION_YEARS | int | 0 |

**Managed settings** are edited on their own pages, not the generic form. Only the three `*_SIGNATORY_USER` keys have a row; the others use code defaults.

| Keys | Permission | Page |
| --- | --- | --- |
| FORMAT, REG_NUMBER_LABEL_BN (registration number format, effective-dated) | `settings.number_format_manage` | `/settings/number-format` |
| PLATE_LAYOUT | `settings.plate_manage` | `/settings/plate` |
| CARD_LAYOUT, CARD_RULES_BN | `settings.card_manage` | `/settings/card` |
| PLATE/CARD/MUSHAK_SIGNATORY_USER, SIGNATORY_TITLE_BN/EN, SIGNATORY_OFFICE_BN/EN | `settings.signatory_manage` | `/settings/signatory` |
| DSCC_BIN, MUSHAK_SUPPLIER_NAME_BN/EN, MUSHAK_SUPPLIER_ADDRESS_BN/EN | `finance.tax_manage` | `/settings/tax` (BIN not set → "BIN pending" watermark) |
| CHASSIS_FIELDS_EDITABLE | `settings.fleet_masters_manage` | `/settings/chassis` |

**Other master pages:**
- `/settings/rules` (`settings.rules_manage`), `/settings/fees` (`settings.fees_manage`), `/settings/tax`, `/settings/calendar`.
- `/settings/policies`, `/settings/geography` (zones, wards, areas, unlisted), `/settings/offices`, `/settings/fleet`.
- `/settings/notifications` and `/matrix` (`notification.manage`).
- Police: `/police/setup` (divisions, ward map), `/police/checklist`.

### 8.2 Regulatory rules (`core_regulatory_rule`, 23 rows; `/settings/rules`, versioned with Gazette reference)

| Code | Current value | Reference |
| --- | --- | --- |
| REG_VALIDITY_YEARS | 12 (from 2026-11-01; 5 before) | S.R.O. 392 (amending S.R.O. 384 Rule 4(5)) |
| ECONOMIC_LIFE_YEARS | 12 | Rule 5(2) |
| MIN_AGE / MIN_DRIVER_AGE | 18 / 18 | Rule 4(1) / DSCC |
| MAX_REG_PER_NID | {mode: WARN, limit: 5} | Rule 4(8) |
| DECISION_SLA_WD | 30 | Rule 4(3) |
| REJECTION_NOTICE_WD | 7 | Rule 4(6) |
| APPEAL_WINDOW_WD | 10 | Rule 4(7) |
| MAX_SPEED_KMH / SLOW_AREA_SPEED_KMH / HORN_MAX_DB | 25 / 15 / 40 | Rules 2(d), 8(4), 8(3) |
| FITNESS_VALIDITY_MONTHS | 12 | DSCC practice ⚠ also a Police setting (both 12) |
| FITNESS_FEE_BEFORE_INSPECTION | true | DSCC practice |
| RENEWAL_REMINDER_DAYS / RENEWAL_GRACE_DAYS | [60, 30, 7] / 0 | DSCC (grace pending) |
| INSURANCE_REQUIRED | false | Rule 4(14) |
| REFUND_WINDOW_DAYS_AFTER_PAYMENT | 30 | pending |
| REFUND_REQUIRES_TWO_PEOPLE | true | internal ⚠ also a DSCC setting |
| REFUNDABLE_FEE_CODES | [REG_2P, REG_4P, RENEW_2P, RENEW_4P] | pending |
| NID_VERIFY_MODE | "manual" | DSCC |
| OBSERVED_WINDOW_HOURS / ACTIVE_WINDOW_DAYS | 2 / 7 | KPI definitions |

Working-day calendar: `core_working_day` 6 exception rows (Friday/Saturday weekend in code). The six fixed 2026 holidays are unverified and moveable holidays are missing.

### 8.3 Fee types (`finance_fee_type`, 17 rows; `/settings/fees`, `settings.fees_manage`, versioned by date)

Tax setting: VAT 15 %, Tax 0 % (PERCENT), from 2026-10-29. All rows are in effect from 2026-10-29 (FORM from 2026-11-03).

| Code | Name | Amount (BDT) | VAT | Payee | Active | When charged |
| --- | --- | --- | --- | --- | --- | --- |
| FORM | Application form fee | 100 | **no** | DSCC | yes | Buy Form, before the application number |
| FITNESS | Fitness inspection fee | 1,000 | yes | GOB_TREASURY | yes | after Form-1 submit, before booking; re-inspection; fitness renewal |
| REG_2P | Registration fee (2 passengers) | 8,000 | yes | DSCC | yes | after countersign, before DSCC verification |
| REG_4P | Registration fee (4 passengers) | 10,000 | yes | DSCC | yes | same |
| RENEW_2P / RENEW_4P | Yearly renewal | 4,000 / 5,000 | yes | DSCC | yes | annual cycles 2–12 |
| LATE_RENEWAL | Late renewal | 0 | yes | DSCC | **no** | overdue renewal (pending DSCC) |
| OWNER_CHANGE / VEHICLE_CHANGE / DRIVER_CHANGE | Service fees | 500 each | yes | DSCC | yes | W8.1 service requests |
| OWNER_INFO_CHANGE | Owner information change | 1,000 | yes | DSCC | yes | ⚠ never charged (superseded by OWNER_CHANGE) |
| TRANSFER | Ownership transfer | 0 | yes | DSCC | **no** | transfer request (pending DSCC) |
| DUP_PLATE / DUP_BLUE_BOOK | Duplicates | 0 | yes | DSCC | **no** | duplicate requests (pending DSCC) |
| PLATE_PRINT / CARD_PRINT | Reprint | 100 each | yes | DSCC | yes | reprints (first print free) |
| FINE | Enforcement fine | per offence (default 500) | yes | GOB_TREASURY | yes | enforcement case |

All rows have `tax_applicable` = true (Tax is 0 %). Gazette references: S.R.O. 384 Schedule II (FITNESS, REG_*, RENEW_*); "DSCC notice 3 Nov 2026" (FORM); "DSCC decision (Revision R)" (service and print fees).

---

## 9. Data currently in the database (dev stack, read-only counts, 2026-11-30)

| Group | Row counts |
| --- | --- |
| Identity | `iam_user` 55 (41 on test domains such as `.local`, 14 on other domains = seeded staff, e2e and sign-up accounts), `iam_organisation` 8, `iam_role` 24 (18 + 6 leftover `zone_clerk_*`), `iam_permission` 125, `iam_rolepermission` 686, `iam_userrole` 170, `iam_office` 5, `iam_staffprofile` 1, `iam_posting` 0, `iam_otp` 29, `iam_loginevent` 412 |
| Geography | `geo_opzone` 4, `geo_adminzone` 10, `geo_ward` 75, `geo_area` 632, `geo_areaimportbatch` 2, `geo_garage` 36, `geo_chargingpoint` 2, `geo_parkingarea` 2, `geo_route` 2, `geo_restrictedroad` 6, `geo_slowarea` 2, `geo_unlistedarea` 0 |
| Police | `police_policedivision` 4, `police_policedivisionward` 75, `police_inspectionplace` 4, `police_inspectionslot` 0, `police_inspectionbooking` 1 |
| People | `person_person` 52, `person_ownerprofile` 36, `person_driverprofile` 47, `person_drivercard` 4, `person_nid_check` 10, `person_driver_licence` 0, `person_persondocument` 0, `person_trainingrecord` 0 |
| Fleet | `fleet_manufacturer` 3, `fleet_manufacturer_capacity` 6, `fleet_approvedmodel` 4, `fleet_chassis_batch` 2, `fleet_chassismaster` 8, `fleet_chassisphoto` 10, `fleet_battery` 2, `fleet_vehicle` 38, `fleet_vehiclebattery` 1, `fleet_vehiclephoto` 21, `fleet_vehicleownership` 38, `fleet_vehiclegarage` 34, `fleet_driverassignment` 41, `fleet_registration` 9, `fleet_registrationstatushistory` 9, `fleet_qrtoken` 10, `fleet_bluebook` 9, `fleet_document_print` 2, `fleet_document_handover` 1 |
| Workflow | `workflow_application` 58, `workflow_formpurchase` 31, `workflow_application_status` 104, `workflow_applicationstep` 244, `workflow_approvaltask` 61, `workflow_check_result` 84, `workflow_applicationdocument` 167, `workflow_applicationevent` 255, `workflow_approvalpolicy` 12, `workflow_approvalstep` 38, `workflow_appeal` 2, `workflow_clarification` 0, `workflow_escalation` 0 |
| Compliance | `compliance_inspection` 15, `compliance_inspectionresult` 150, `compliance_fitnesscertificate` 13, `compliance_annualcycle` 18, `compliance_checklist` 1, `compliance_checklistitem` 10, `compliance_inspectioncentre` 1 |
| Finance | `finance_payee` 2, `finance_channel` 11, `finance_fee_type` 17, `finance_tax_setting` 1, `finance_invoice` 81, `finance_invoice_line` 100, `finance_payment` 70, `finance_receipt` 67, `finance_mushak63` 39, `finance_refund` 0, `finance_recon_batch` 0, `finance_counter_day` 0 |
| Enforcement | `enf_offence_type` 10, `enf_case` 0, `enf_evidence` 0, `enf_accident` 0 |
| Notify | `notify_event` 79, `notify_eventrule` 64, `notify_template` 104, `notify_message` 341, `notify_smsoutbox` 13, `notify_device` 0 |
| Reports / ops | `reports_report_definition` 1, `reports_report_export` 0, `ops_field_scan` 0, `ops_qr_resolution` 2, `ops_registration_last_seen` 0 |
| Core | `core_audit_log` 4,326, `core_eventlog` 495, `core_file` 382, `core_setting` 52, `core_regulatory_rule` 23, `core_number_sequence` 16, `core_working_day` 6 |
| Mock NID portal (own DB) | `records_nidrecord` 1 (starts with 999) |

**What the data is:** synthetic records from `make simulate-application`, e2e runs and hand testing after the W0.1 purge. No enforcement cases, accidents, refunds, reconciliation, driver licences or saved exports exist yet, so those flows have never run on this database.

**Seed and demo commands:**
- **`make seed`** → `seed_all`: rules, calendar, fees + tax, geo (zones, wards, routes), fleet masters (SAMPLE manufacturers/models/places), permissions, roles, offices, policies, checklist, templates, inspection centres, police (`seed_police`), settings defaults.
- **`seed-admins` service:** `seed_admins` (`SEED_ADMIN_EMAILS`) + `seed_super_admin` (`SUPER_ADMIN_*`), on every `docker compose up`.
- **Dev only:**
  - `seed_dev_users`: one dev account per role (`*@dscc.local`); DEBUG only.
  - `seed_sample_signatures`.
  - `make nidmock-seed`: 200 synthetic NID records; the dev nidmock DB now holds 1.
  - `make_chassis_sample` / `make_manufacturer_sample` (Excel + ZIP generators).
  - `import_areas` (630-area list).
  - `make simulate-application` (one application to COLLECTED) and `make simulate-days` (both **write to the dev DB**).
  - `purge_demo_data --yes` (DEBUG + `ALLOW_PURGE`; wipes demo data, keeps masters).
  - `test_pay_invoice`, `mock_statement`.
- **Missing:** `seed_demo` / `make demo-reset` (W12.1), which is referenced in STATUS.md as "must not run without consent".

**Real personal data present? Cannot be ruled out.**
- Of 52 persons, 50 have synthetic NIDs (prefix 999, checked by decrypting in memory, no value printed).
- **2 have NIDs that do not start with 999.** They were entered after `fc60c36` lifted the 999-only rule; whether they are real cannot be told from the data.
- The 14 non-test-domain user accounts include the seeded administrators' real work email addresses (staff, by design, `SEED_ADMIN_EMAILS`) and possibly sign-up tests.
- Nothing is shown here. The owner should check those 2 persons and the citizen accounts.

---

## 10. Quality (run on 2026-11-30 against the live dev stack and this working tree)

### 10.1 Test, lint and gate results

| Check | Command | Result |
| --- | --- | --- |
| Stack health | `make wait-healthy` (first step of `make ci`) | ✅ all 11 services healthy |
| Hygiene | `make hygiene` (pre-commit: whitespace, JSON/YAML, private keys, gitleaks, ruff, prettier, eslint; compose configs) | ✅ all passed |
| Lint | `make lint` (ruff check + format, mypy 614 files, eslint, prettier, tsc) | ✅ clean. ⚠ STATUS.md still says "`make lint` red on 17 mypy findings"; that is out of date |
| Migrations | `make check-migrations` (`makemigrations --check`, `manage.py check`), `showmigrations` | ✅ no changes detected, no pending migrations (106 applied) |
| **Backend tests + coverage** | `make test-be-ci` (inside `make ci`, 52 min) | ❌ **33 failed, 2001 passed, 4 skipped**, 3 warnings; coverage **92.61 %** (gate 80 %: reached) |
| Frontend tests + coverage | `make test-fe-ci` (run separately because `make ci` stopped) | ✅ 100 files, **628 passed**; lines 70.89 % (`src/shared` gate met) |
| Build | `make build-fe` (run separately) | ✅ built |
| **`make ci`** | the single gate | ❌ **exit 2 at `test-be-ci`** (the frontend tests and build were not reached; run separately above) |
| **e2e** | `make e2e` (Playwright, Chromium, 18.7 min; writes test rows to the dev DB) | ❌ **16 failed, 27 passed** |
| OpenAPI | `manage.py spectacular` | ⚠ 41 errors (9 unique, "unable to guess serializer"), 683 warnings |
| Last green `make ci` | STATUS.md | W7 exit, 2026-11-28 at `bb540df` (1940 backend, 625 frontend, 94.27 %). **No green `make ci` exists for anything after W7.2.** The ⚠ W8–W11 commits on `kilocode` were never run through the full gate |

### 10.2 Failing backend tests (33), grouped by cause (all checked in the log and the code)

| Group | Tests | Cause | Introduced by |
| --- | --- | --- | --- |
| **Person API returns HTTP 500** | 8: `person/tests/test_api.py` (7), `workflow/tests/test_optional_nid.py` (1) | `PersonDetailSerializer.get_violation_count` (`person/serializers.py:148-153`) reads `obj.driver_profile`, which raises `RelatedObjectDoesNotExist` for any person who is not a driver. **Creating, editing, looking up or verifying the NID of an owner-only person fails with 500** | W10.2 `4b7fb0c` |
| Date-dependent test | 1: `person/tests/test_services.py::test_age_limits_come_from_the_rules` | *(corrected 2026-11-30; first listed in the group above)* the test helper `born_years_ago` uses `min(day, 28)`, so on the 29th–31st of a month "turns 18 tomorrow" is already 18. Not related to the API error | test code |
| Migrations not reversible | 12: `core/tests/test_migrations_reverse.py` (core-0010, finance-0009/0012, fleet-0012…0015, iam-0010/0011, police-0001, workflow-0007, W1.1 organisations) | rolling back hits `cannot DROP TABLE "enf_offence_type" because it has pending trigger events`. The enforcement data migration (0002 seeds offence types) leaves deferred trigger events, so rolling back any migration that the enforcement app depends on fails | W10.1 `94b2748` |
| `purge_demo_data` broken | 6: `core/tests/test_purge_demo_data.py` (5), `fleet/tests/test_chassis.py::test_purging_demo_data…` | `cannot truncate a table referenced in a foreign key constraint`: `person_driver_licence` references `person_driverprofile` and is not in the purge list | W9.2 `0d3c076` |
| Unregistered permission | `iam/tests/test_registry.py::test_every_code_used_by_a_view_is_registered` | `person/views.py:328` needs `driver.apply_licence`, which is not in `iam/registry.py`; no role can hold it, so **applying for a driver licence is refused for everyone** (`HasPermission` fails closed) | W9.2 |
| Catalogue gap | `notify/tests/test_w22.py::test_every_code_that_is_emitted_is_registered_and_named` | `registration.service_done` is emitted but not in the notify catalogue | W8.1 / W9.2 |
| Counts not moved to the new rule | `finance/tests/test_fees.py`, `test_fee_api.py` (17 fee codes vs 16; FINE added); `iam/tests/test_admin_api.py::test_permission_catalogue` (125 vs 124); `workflow/tests/test_profiles_api.py` (frozen profile keys: `accident_count`/`violation_count` added) | the tests encode the old totals; AGENTS.md §4 requires them to be moved with a reason | W10.1 / W10.2 / W11.1 |

### 10.3 Failing e2e specs (16 of 43)

The causes were **not confirmed** one by one (the inventory only reports); the evidence is from the Playwright output and the backend log.

| Spec | Symptom |
| --- | --- |
| `applications.spec.ts` ×2, `approvals.spec.ts`, `appeals.spec.ts`, `billing.spec.ts`, `fitness.spec.ts`, `fleet.spec.ts`, `profiles.spec.ts` | counter wizard: the "যানবাহন" (vehicle) step heading never appears. The person step does not get past Save. This is consistent with the person API 500 (§10.2) and/or old-flow specs written before the W5.2 Buy Form |
| `auth-citizen.spec.ts` ×4, `auth-guard.spec.ts`, `citizen-apply.spec.ts` | sign-up / code / login flows. The backend log shows 422 on `/api/v1/public/citizen/code/` and 401 on citizen notifications. `auth-guard` still expects "the passwordless citizen login", which was retired by W2.1 (stale spec). STATUS.md reported an OTP per-IP throttle on an earlier run |
| `channels.spec.ts` | mock checkout called with `undefined` (`/finance/mock-gateway/checkout/undefined/` 404) |
| `rbac.spec.ts` | a created role's user does not see the expected page |

STATUS.md (2026-11-28) reported 25 passed / 18 failed. This run: 27 passed / 16 failed. **No e2e spec exists** for W4, W6.x, W7.x, W8–W11 (TODO.md W12.2).

### 10.4 Known risky features (checked specifically)

| Feature | State |
| --- | --- |
| Area → ward → zone auto-fill | ✅ works in code: `AddressFields.tsx:81` (area sets ward), `:109` (zone from area, changed ward flagged); server re-derives in `geo/address.py::resolve_address`. e2e `applications.spec.ts` R1.3 failed, but before reaching this step |
| Citizen login | ⚠ code path complete (sign-up by email or mobile, OTP, password, username = email/mobile). **All 4 citizen-auth e2e specs fail.** The citizen client uses `dscc-staff-browser`, whose TOTP condition ("lacks `mfa-exempt-e2e`") may also match citizens; needs a live check. SMS is mock |
| Payments | ⚠ mock gateway only for every online channel; counter and pay order real; `channels.spec.ts` fails; production refuses mock unless `PAYMENT_ALLOW_MOCK` |
| PDFs in Bangla | ✅ Noto Sans Bengali embedded (`core/pdf.py`) in Form-1, Form-4, plate, card, Blue Book, Mushak, letters. Form-4 bilingual; `plate_form3.html` relies on the OS "Noto Sans" package |
| Map layers | ✅ frontend layer kinds match the backend geojson actions; areas unpaginated by design. e2e map spec not in the failing list |
| QR resolve | ✅ chain consistent: token URL → nginx `/q/` → officer `q/:token` → `/api/v1/qr/<t>/resolve/` (login, `profile.view_via_qr`, throttled, logged) |
| **Person create/edit (new finding)** | ❌ HTTP 500 for every non-driver person (§10.2) |
| **Driver licence apply (new finding)** | ❌ unregistered permission, and no UI |
| **Enforcement page (new finding)** | ❌ row click → 404; title column blank |

### 10.5 TODO / FIXME / XXX in code

No FIXME, XXX or HACK. None in `frontend/src`. Backend:

- `backend/integrations/payments/bkash.py:2`, `nagad.py:2`, `sslcommerz.py:2`, `rocket.py:1,5`: `TODO(PAYMENT-DOCS)` (real adapters need provider docs)
- `backend/integrations/payments/base.py:22`, `_real.py:6,42`: the `PaymentDocsRequired` mechanism
- `backend/apps/finance/mushak.py:438`: `refund_vat = ZERO  # TODO(P4.3)`, refunds exist since W3.2 but their VAT is not in the VAT report
- `backend/apps/finance/tests/test_mushak.py:330`: `TODO(P4.3)` (same)
- `backend/apps/core/calendar_services.py:39`, `backend/apps/core/versioning.py:54`: `TODO(P3)` "fill open deadlines from workflow". Stale: the clock exists, but a calendar change still reports no affected deadlines
- `backend/apps/core/tests/test_files.py:229`: `TODO(P1.2)` citizens upload via their own endpoints

### 10.6 Pending migrations, dead or unused code

- **Pending migrations:** none (`showmigrations`; `makemigrations --check` clean). ⚠ 12 migrations no longer reverse in the test (§10.2).
- **Dead or duplicated code:**
  - The second W8.1 service-effect block in `workflow/engine.py::complete_application` (≈ line 822) is unreachable.
  - Unused shadcn components `shared/components/ui/{select,dropdown-menu,separator,card,tooltip}.tsx`; `features/applications/fixtures.ts` (tests only).
  - Unused number keys `PLATE-<area>` and `CMP`.
  - `ApplicationKind.RENEWAL_FEE` / `REN` has no type.
  - `OWNER_INFO_CHANGE` fee is never charged.
  - Unbound Keycloak flow `dscc-citizen-email-otp`.
  - `/fleet/registrations/{id}/service-requests/`, `/person/drivers/{id}/apply-licence/` and `/licence-pdf/` have no frontend caller.
  - `violation_count`/`accident_count` are never rendered.
  - Stale docstrings in `workflow/plate_print.py` (print lines on invoices) and `workflow/requests.py` ("fees are not billed here (P4)").
- **Packaging:** `backend/apps/enforcement/` has no `__init__.py` (namespace package).

---

## 11. Gap check against the NEW requirements

Judged from the code, including uncommitted changes. Notation: **EXISTS** / **PARTIAL** / **MISSING**. No design and no fixes here.

| # | Requirement | Status | Where (backend · frontend) | What is missing |
| --- | --- | --- | --- | --- |
| a | Organisations DSCC / Police / Manufacturer / Citizen, org admins, settings and permissions split per organisation | **EXISTS** | `iam/models.py` Organisation (+TREASURY), role kinds + DB triggers, `ORG_ADMIN_ROLES`, `iam/services/_common.py`; `core/settings_registry.py` owners DSCC / POLICE / SYSTEM, `settings.<owner>.<group>` permissions · `features/users`, `features/roles`, Settings hub tabs | no settings group for Manufacturer or Citizen (not asked); dev DB role grants lag the code (§7.2) |
| b | Citizen sign-up by email OR mobile with OTP, then password login; SMS adapter | **PARTIAL** | `iam/public_urls.py` (code, signup, password-reset, set-password), `iam/otp.py`, `iam/services/citizen_accounts.py` (Keycloak username = mobile or email), one account per NID; `integrations/sms/` · `apps/citizen/pages/RegisterPage.tsx`, `CodeForms.tsx` | **SMS is mock only** (outbox + email copy); `bulksmsbd`/`sendmysms` raise `NotConfigured`. Sign-in with a second mobile needs Keycloak work. TOTP condition for citizens to be checked live (§4.3). e2e hit the OTP per-IP throttle (STATUS.md) |
| c | Buy Form (BDT 100) before the application; number on payment; officer marks counter/legacy forms paid | **EXISTS** | `workflow/forms.py` (`start_form`, paid hook issues `APP-…`, `sell_at_counter`, `mark_legacy_paid`, report "forms outside the system"), FORM fee 100 no VAT · `ApplyWizardPage.tsx`, officer Sell dialog, `applications/forms-outside-system` | – |
| d | Bangla-only input with a setting; education dropdown; ward dropdown and area → ward → zone auto-fill | **EXISTS** | `core/language.py` + setting `INPUT_LANGUAGE` (BN_ONLY), serializer checks; `person/enums.py` Education (10 + Other); `geo/address.py::resolve_address` · `PersonForm.tsx:280`, `features/geo/address/AddressFields.tsx` (area fills ward and zone, ward editable and flagged) | the Bangla rule is enforced on the server only; the user sees it after Save, not while typing |
| e | Form-1 (Schedule I) and Form-4 (Schedule IV) Bangla PDFs | **EXISTS** (Form-4 bilingual) | `workflow/form1.py` → `templates/pdf/form1.html`; `compliance/documents.py` → `fitness_certificate.html`; `core/pdf.py` embeds Noto Sans Bengali (Regular, Bold) | Form-4 is bilingual, not Bangla-only. `plate_form3.html` uses "Noto Sans" from the OS package `fonts-noto-core` (not bundled) |
| f | Police fitness: divisions, ward → division, slots/booking, inspection with manufacturer-vs-applicant comparison, countersign rules, fitness renewal | **EXISTS** | `apps/police/*`, `workflow/inspection_context.py::comparison`, `compliance/services.check_countersign_rules`, `compliance/renewals.py`, `workflow/renewals.py` · `features/police/pages/*`, `features/fitness/*`, citizen Renew button | ward map by judgement (`needs_review`); inspection-place coordinates are placeholders |
| g | Payee split DSCC vs Police; channels bKash, Janata, Dhaka, BRAC, MTB, Community, Shimanto, DBBL Nexus & card, EkPay, counter, pay order | **PARTIAL** | `finance/payees.py` (DSCC / GOB_TREASURY; FITNESS + FINE to the treasury), payee-gated recording, `finance/channels.py` (all 11 seeded), `integrations/payments/` · payment buttons, counter page | **every online channel is the mock gateway.** bKash/Nagad/Rocket/SSLCommerz are skeletons (`PaymentDocsRequired`); EkPay, Janata, Dhaka, BRAC, MTB, Community, Shimanto, DBBL have **no adapter** and are hidden in live mode. Only counter and pay order are real. The "Police" payee is the GoB treasury (Police only records) |
| h | Automatic routing citizen → police → DSCC verification → CRO; 30-working-day clock after registration fee | **EXISTS** | `seed_policies.py` NEW chain (§6.2), `workflow/engine.py`, `police/services.route`, `workflow/clock.py` (`DECISION_SLA_WD` 30 from the registration-fee payment) | – |
| i | Manufacturer portal, licence, chassis batch upload with images, review → CRO approval, row-level rejection | **EXISTS** | `fleet/manufacturers.py`, `fleet/portal_views.py` (Excel + ZIP of images), `fleet/chassis_import.py`, `fleet/chassis_approval.py` (verify → approve; per-row return/reject) · `features/manufacturer/*`, `ChassisReviewPage.tsx` | no SLA for chassis review; manufacturer admin user is not created with the manufacturer (open decision) |
| j | Notification matrix (event × recipient × channel: email/SMS/in-app/push) with editable bn/en templates | **EXISTS** (push placeholder) | `notify/matrix.py`, `notify_eventrule`, `notify_template` · `NotificationMatrixPage.tsx`, `NotificationSettingsPage.tsx` | no push provider (messages stay PENDING_DEVICE); no default rule uses SMS; 1 emitted event not catalogued, 11 catalogued without rules (§6.4) |
| k | Garage and charging-point management; operating zone from garage | **EXISTS** | `geo/models.py` Garage / ChargingPoint, `geo/place_views.py`, occupancy + over-capacity, `GARAGE_BLOCK_AT_CAPACITY`, `workflow/zones.py` `ZONE_SOURCE=GARAGE` · `features/garages/*` | no garage photo upload in the UI (W9.1 scope); garage licensing kept for later |
| l | Enforcement: Rule 19 cases, violation history, accidents | **PARTIAL** | `apps/enforcement/*` (10 offence types, cases, evidence, fine invoices to the treasury, accidents), `violation_count`/`accident_count` on profiles · only `features/enforcement/pages/EnforcementPage.tsx` (case list) | **no UI** to file a case, add evidence, settle/forward/withdraw, pay a fine, record an accident or see violation history. Two UI bugs (dead row link, blank title column); no `__init__.py` in the app |
| m | Dynamic report builder; separate police dashboard and map | **PARTIAL** | `reports/{datasets,services,views}.py` (11 datasets, saved/shared definitions, XLSX/CSV/PDF exports), `police/dashboard.py` · **untracked** `ReportBuilderPage.tsx`, `RevenueByPayeePage.tsx`; committed `police/pages/DashboardPage.tsx`, `FleetMapPage.tsx` | the builder is **uncommitted**; OpenAPI lacks bodies for the builder views; police dashboard and map exist |
| n | Citizen and officer portals on two ports | **EXISTS** | `infra/nginx/dev.conf.template` (8080 citizen, 8090 officer), `nginx.prod.conf.template` (80/443 + 8090/8453), `core/links.py`, Keycloak client per origin | production two-origin setup not tried on a server; the first prod server block still serves every app (single-origin installs) |
| o | Police branding (logo + "Bangladesh Police (Traffic)") and header user box (name, role, designation, zone, organisation) | **EXISTS** | `shared/layout/OrgBrand.tsx` (police logo), `shared/auth/headerDetails.ts`, `OfficerLayout.tsx`, `/iam/me/` header fields | – |
| p | Post-registration services (owner data, battery, transfer, driver change) with configurable fee; yearly renewal invoices | **PARTIAL** | `workflow/service_requests.py` (OWNER/VEHICLE/DRIVER_CHANGE, fees 500 + VAT in the fee table), `registration_views.py` `service-requests` action, TRANSFER via P3.5 `requests.py`; renewal invoices from cycle 2 (`compliance/cycles.py`) · `RegistrationCard.tsx` (transfer, duplicates, cancel only) | **no UI for owner data, vehicle/battery or driver change** (endpoint unused). The battery change drops capacity/voltage/brand. TRANSFER, DUP_PLATE and DUP_BLUE_BOOK fees are 0/inactive. Renewal invoices are not linked to a REN- request |

**Count:** 11 EXISTS (a, c, d, e, f, h, i, j, k, n, o; e and j with small notes), 5 PARTIAL (b, g, l, m, p), 0 MISSING.

---

## 12. Recommendations (short)

**Reuse as is**
- Core: rules, settings registry, calendar, numbering, files, audit, PII crypto, events, PDF engine with embedded Bangla fonts.
- Organisations, roles and scoping (W1); citizen accounts (W2.1); geo + areas + address resolver.
- Workflow engine with stages, gates, checks and the decision clock (W5).
- Buy Form, Form-1, police booking, inspection and countersign, Form-4 (W5–W6).
- Payees, VAT and Mushak per payee, refunds, reconciliation, counter day (W3).
- Manufacturer portal and chassis review (W4); issuance, plate/card/Blue Book, QR, OTP handover (W7).
- Notification matrix and templates (W2.2).

**Must change before the redesign builds on it**
0. **Fix the five regressions that make `make ci` red** (§10.2):
   - the person serializer 500;
   - enforcement migration reversibility;
   - `purge_demo_data` and `person_driver_licence`;
   - register `driver.apply_licence`;
   - catalogue `registration.service_done`.
   Then move the count tests with a reason, and re-run `make ci` and `make e2e`.
1. **Commit or discard the uncommitted W11.1 work** (~3,200 lines on `kilocode`), then decide how `kilocode` (16 commits, W8.1–W11.1) reaches `master`. Nothing after `phase-W7-audited` is tagged, audited or reviewed.
2. **Fix the tracking:** TODO.md marks W8.2, W9.1, W9.2, W10.1 and W10.2 done, but they are backend-only or missing parts (§2.3); STATUS.md test/lint numbers are stale (§10).
3. **Build the missing UIs** or re-scope them: services after registration (W8.1), driver licences (W9.2), enforcement cases, evidence and accidents (W10.x), and the violation history panels. Fix the two enforcement page bugs and add `apps/enforcement/__init__.py`.
4. **Fix the W8.1 battery-change defect.** Separate the shared number counters (FIT, OWN, DRV) or document them.
5. **Re-sync `DATABASE.md`** (table names `enf_*`, `police_*`, enums, missing columns; §5.6) and run `seed_roles --add-missing` on each database.
6. **Real integrations remain the largest gap:** payment adapters for 12 online channels, an SMS provider, push, and NID. Production must keep refusing mock payments.

**Remove or retire**
- The `OWNER_INFO_CHANGE` fee (superseded by OWNER_CHANGE).
- The REGULARISE old 4-step policy, or bring it onto the staged chain.
- GARAGE_LICENCE without a policy; the unused `PLATE-<area>` and `CMP` sequences.
- The duplicated block in `engine.complete_application`; unused shadcn components.
- The leftover `zone_clerk_*` roles and the retired senior-approver user in the dev DB.
- The unbound `dscc-citizen-email-otp` Keycloak flow (if email-code login is not coming back).
- Stale TODOs `TODO(P3)` in `core/calendar_services.py:39` and `core/versioning.py:54`.

**Risks for the redesign**
- **Personal data:** the mock NID rule was relaxed (`fc60c36`) and 2 persons have non-999 NIDs; the "synthetic only" rule is no longer enforced anywhere.
- **Wide transition table:** `transitions.ALLOWED` lets any in-progress state go to any other; only the engine keeps the order. A new code path that calls `set_state` directly could skip stages.
- **Unverified places:** ward → police division map, inspection-place locations and ward boundaries are judgement or placeholders, awaiting Police/DSCC data.
- **Email:** Gmail egress fails on the demo server; citizen OTP depends on email until an SMS provider exists.
- **Production two-origin setup** (Keycloak issuer, MinIO CORS) has not been tried on a server.
- **Tests:**
  - No green `make ci` since W7.2; e2e has 16 red specs and no specs for W4–W11.
  - The redesign will move many old-flow tests and must not loosen them (hard rule 14).

---
