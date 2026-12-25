# SYSTEM_INVENTORY — DSCC E-Rickshaw system as built

> **Refreshed 2026-11-30 (evening)** on branch **`kilocode`**, after the remediation work of that day: the five regressions fixed (FX1), the browser tests green (FX2), the report builder, service requests and renewals fixed (FX3 groups), W8.1 and W8.2 completed against their prompts, and the **Phase W8 audit** (`audit-phase-W8.md`).
>
> **X1.5 (2026-12-01):** the statements Discovery-1 §5 found wrong in §3–§8 are corrected; the table, enum, role and endpoint lists now point to the sections generated from the code. §1, §1A, §2, §9–§12 and data counts are as of the earlier survey.

>
> **Conventions:** where docs and code disagree, the code is trusted. Secrets and personal data are not shown; env files and `admin_credentials.md` were not opened.

---

## 1. Summary

1. **State:**
   - Phases 0–3, R0–R5 and **Revision W W0–W7: built, closed and audited** (tags up to `phase-W7-audited`).
   - **W8.1 and W8.2: built against their prompts and audited today.** The audit found 5 high and many medium bugs that the earlier tests did not see; the high ones are fixed with tests, and leftovers and deferred items are listed in `audit-phase-W8.md`. The human's manual tests are pending; no tag yet.
   - **W9.1, W9.2, W10.1, W10.2, W11.1: partly built** (§1A and §2.3). W12.1, W12.2: not started.
   - All of this is on `kilocode`; **nothing after `phase-W7-audited` is merged to `master`** or pushed.
2. **Works on the dev stack (mock payments):** the full new-registration lifecycle through handover; the manufacturer portal and chassis review; payees, VAT and Mushak-6.3, refunds, reconciliation; police booking, inspection, countersign and fitness renewal; services after registration and transfer; yearly renewal, suspend, reinstate, cancel; garage, charging-point and parking registers; reports.
3. **Counts (4 Dec 2026, read from the running stack):** 16 local Django apps; 151 base tables in the `public` schema (framework tables included) with 4 views and 1 materialised view; 172 applied migrations; 541 API paths / 662 operations; 154 permissions; 64 roles; 109 settings in the registry. (The earlier counts in this document are from 30 Nov 2026 and are kept for the W-era picture; the **generated** sections — RBAC, API, DATABASE — always win.)
4. **Checks:** `make ci` all gates green (backend 2195 passed / 4 skipped, coverage 93.63 %; frontend 647 passed in 102 files; build green; 19 minutes). Browser tests: 44 of 44 passed, retries off, 6.3 minutes.
5. **Integrations are mock:** online payment channels, SMS, push and the NID service.
6. **Demo data:** synthetic; the browser tests add rows on every run. Two persons with NIDs not starting with 999 were reported earlier; the human has not yet checked them.

---

## 1A. Manufacturers, garages and charging stations, driver licences

Read in the code on 2026-11-30. Plain-language version: `ABOUT.md`.

| Area | Sub-phases | State | Screens |
| --- | --- | --- | --- |
| Manufacturers and chassis | W4.1, W4.2 (R3.1, R3.2 before) | **Built, audited** (`audit-phase-W4.md`: pass with deferred items) | portal: models, chassis, Excel/ZIP import; DSCC chassis review; manufacturer masters |
| Garages, charging stations, parking | P1.3, P2.2, W9.1 | **Partly built** (reopened) | lists, add/edit with map pin, map layers |
| Driver licence | W9.2 | **Server only** (reopened) | none |

### Manufacturers
- **Tables:** `fleet_manufacturer`, `fleet_manufacturer_capacity`, `fleet_chassis_batch`, `fleet_chassismaster`, `fleet_battery`, `fleet_vehiclebattery`.
- **Licence application (X5.1, ADR-X41):** online form (company, owners, first model), BUET speedometer master (`manufacturing_speedometer`, `/manufacturing/speedometers/`, screen `/speedometers`), document check, committee documents round, licence fee; then X5.2 below.
- **Committee to licence (X5.2, ADR-X42):** factory visit, factory and model-test checklists, post-visit committee round with the model quota, licence fee, issue (`/manufacturing/applications/{id}/issue/`, `manufacturer.issue_licence`, setting `MFR_ISSUE_STEP_ENABLED`): organisation, manufacturer, company and model licences, approved model, `manufacturer_admin` login. Browser spec `e2e/manufacturer.spec.ts`.
- **Renewal, models, quota (X5.3, ADR-X43):** `/manufacturing/portal/applications/`, permission `manufacturer.apply`, setting `MODEL_APPROVAL_REQUIRES_VISIT`, portal screens `/manufacturer/models` and `/manufacturer/applications/:id`; the interim model review is removed.
- **Chassis protection (X5.4, ADR-X44):** quota place per chassis, required part numbers and plate photo, sale record with a one-time code or buyer NID and invoice PDF, freeze after wrong checks or a duplicate number (`/fleet/chassis/{id}/unfreeze/`), parts match at inspection. Tables `fleet_chassis_sale`, `fleet_chassis_claim_attempt`; permissions `manufacturer.sales`, `chassis.unfreeze`; events `chassis.suspicious_attempt`, `chassis.mismatch`; settings `CHASSIS_FAILED_ATTEMPTS_FREEZE`, `CHASSIS_FAILED_WINDOW_HOURS`, `CHASSIS_SALE_CODE_LENGTH`.
- **Rules enforced:** licence number and expiry required; add/submit only while valid and ACTIVE; hourly `fleet.expire_licences`; seats 2 or 4; speed-limiter and horn limits (`CHASSIS_MAX_SPEED_LIMITER_KMH` 25, `CHASSIS_MAX_HORN_DB` 40); two-step review (verification officer, then CRO); only approved chassis of a licensed maker can be picked.
- **API:** `/fleet/manufacturers/`, `/fleet/portal/*`, `/fleet/chassis-review/*`, `/manufacturing/portal/*`, `/iam/act-as/manufacturers/`.
- **Roles:** `manufacturer_admin`, `manufacturer_user` (`manufacturer.chassis_manage`), `chassis.verify` (verification officer), `chassis.approve` (CRO).
- **Missing / deferred:** first user not created with the manufacturer; no SLA at the review steps; image content not checked in the import dry run; manual tests; browser tests. The notification links "chassis-review" and "manufacturer" lack the `/officer` prefix (noted, not checked).

### Garages and charging stations
- **Tables:** `geo_garage`, `fleet_vehiclegarage`, `geo_chargingpoint`, `geo_parkingarea`.
- **Built:** garage fields incl. owner, address, ward/zone from the pin, capacity, charging, solar, charging licence number and expiry; approve/suspend/close (`garage.manage`); only approved garages to citizens; occupancy count and over-capacity flag; `GARAGE_BLOCK_AT_CAPACITY` (checked at `fleet/services.py` when a link is made); `ZONE_SOURCE=GARAGE`; charging-point and parking registers (capacity, licence number and expiry, operator, status); GeoJSON map layers.
- **Missing / open (TODO.md G4, G6-3):** capacity check can be passed by two assignments at once and also blocks re-saves; garage links not closed on cancel/reject/withdraw; `photo_file_id` accepted without a check or an access rule, no upload screen, and `purge_demo_data` is reported to fail once a garage has a photo; wizard drops `area`/`area_other_text`/`address_line`; block setting in the wrong settings group with wrong Bangla, and editing drops a ward override; **no approval-number field**; occupancy and warning not shown on screen; licence expiry dates are not acted on (no job or notice reads them).
- **The garage licence (X7.1, ADR-X56):** the `GARAGE_LICENCE` application type now has a **workflow** — the module `backend/apps/garage` (the application and its verification), the chain SUBMIT → VERIFICATION → SITE_VISIT, the fee `GAR_APP`, the module's own form (five sections, the ticks decide which are asked for), the papers (the setting's list plus the garage's own; the charging station's only when the charging tick is on), the per-NID limits `GARAGE` and/or `CHARGING`, the counter entry and the verification panel.
- **The garage licences (X7.2, ADR-X58):** the tail of the chain — SITE_VISIT → DECISION (cro, gates `VISIT_DONE` and `CHECKLISTS_PASSED`) → LICENCE_FEE → ISSUE. The module **owns** its issue: one application may issue **two licences** (`GARAGE`, `CHARGING`, 12 months each) and create **two places** (the geo `Garage` and the geo `ChargingPoint`) with them; the issue is one transaction and **idempotent**. The licence fee is one invoice carrying the lines `GAR_LIC` and/or `CHG_LIC` (`engine.register_fee_lines`); the fee must stand (`GAR_FEE_NOT_PAID`). The **renewal** keeps the place in step with the licence, the **expiry** hides the garage from the pickers and flags its vehicles on the officer's lists, and the inspector has their own list (`/garage/site-visit/applications/`) with the shared X3.3 appointment and checklist panels.
- **The garage licences in the registration and on the map (X7.3, ADR-X59):** the **licence decides** — `geo/licensing_view.py` (`is_licensed`, `licence_status`; the place's `licence_no`/`licence_valid_to` columns are only a **mirror** and are not writable by hand). A garage is created **only** by a licence: `POST /geo/garages/` is refused with `GARAGE_CREATION_RETIRED` (a charging point and a parking area keep their manual creation). The picker offers only **licensed, not-full** garages; the registration step, the counter's garage step and the vehicle's garage link refuse an unlicensed one (`GARAGE_LICENCE_INACTIVE`, **neutral** for an online citizen). The garage list and the map carry the licence number and status where the approval number used to be, and the map colours the markers by the licence status. The **demo** places get their own licences (`geo/0010_demo_place_licences`, `geo/licensing_adoption.py`; the marker `GEO_PLACE:<KIND>:<id>`), so the demo keeps working; the field-data-import places earn theirs through the X7.2 application.
- **Undecided:** may a pending (citizen-proposed) garage reach registration?

### Driver licence
- **Tables:** `person_driver_licence` (0 rows in the dev DB). The identity card is separate (`person_drivercard`, screen exists).
- **Built:** `person/licences.py`: apply (counter; eligibility; `DRIVER_LICENCE_REQUIRED_ITEMS`, default none; one open request and one active licence), one officer step (`DRIVER_CARD` application type, request numbers `DLC-`), issue with number `DL-YYYY-NNNNNN` and PDF (`DRIVER_LICENCE_VALIDITY_MONTHS`, 12). API `POST /person/drivers/{id}/apply-licence/`, `GET …/licence-pdf/`; permission `driver.apply_licence` (officer, data entry operator, DSCC admin).
- **Missing (TODO.md G5-7, G5-8, G6-4):** every screen; citizen application; **licence fee (no fee type exists)**; expiry/suspend/renew (an expired licence's PDF still shows active); zone-limited officers cannot see requests; licence history, past vehicles and cases on the driver profile; labels still say "driver card" in places (ADR-W-011).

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
| P3.5 | Limits, rejection & appeals | DONE | `b0b894d`; `workflow/limits.py`, `requests.py`, `appeals.py` | duplicates and cancel still run on this P3.5 path (TRANSFER moved to fee → verification in W8.1); `declared_regs_other_cc` has no UI |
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
| R6.1 | Owner information change | SUPERSEDED → W8.1 | – | `OWNER_INFO_CHANGE` fee retired in X1.4 |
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
| W5.1 | Workflow engine for the new flow ★ | DONE | `26d06fa`, `8f7dd0d`, `19d5637` | – |
| W5.2 | Buy Form | DONE | `ca1b019` | – |
| W5.3 | Form-1 (Schedule I) + Bangla PDF | DONE | `f2189e9`, `2343c43` (super admin), `8c555b4` | Bangla-only checked on the server only (no client-side hint before save) |
| W6.1 | Police divisions, routing, slots, booking | DONE | `1489d0f` | ward → division map seeded by judgement (`needs_review` on all 75) |
| W6.2 | Inspection, countersign, Form-4 ★ | DONE | `fc88c6a` (⚠ titled "phase w6.1"), `7460cea` | Form-4 is bilingual, not Bangla-only |
| W6.3 | Fitness renewal, police dashboard and map | DONE | `2247b78`, `0b4e19b` | inspection places have placeholder coordinates |
| W7.1 | Registration fee, DSCC verification, CRO ★ | DONE | `741638b` | – |
| W7.2 | Issuance, Form-3, OTP handover | DONE | `bb540df`, `cad6195` | Form-3 checked by text, not against the printed Gazette |
| W8.1 | Services after registration | **DONE, audited** (manual test pending) | `c1c242b`, `db8396f`; ADR-W-035, ADR-W-038 | portal-transfer design and a few low items in `TODO.md` follow-ups; no browser spec; not looked at in a browser |
| W8.2 | Yearly renewal, dues, suspend/cancel | **DONE, audited** (manual test pending) | `91fe43f`, `efcaf0a`, `a4a502c`; ADR-W-034, ADR-W-037 | waiting for DSCC: end of life waives overdue years; no browser spec |
| W9.1 | Garage management | **PARTIAL** | `eed387b` | §1A: photo, approval number, occupancy on screen, freeing places, capacity race |
| W9.2 | Driver licence management | **PARTIAL (server only)** | `0d3c076`, `1e3b22e`; `person/licences.py` | §1A: no screen, no fee, no expiry or renewal |
| W10.1 | Enforcement: Rule 19 cases ★ | **PARTIAL** | `94b2748`, `1bb16d1`; security holes closed 2026-11-30 (FX3-SEC) | case list and case page (settle, forward, withdraw, evidence); **no form to file a case**; fine amounts still in a migration; no case locking; ★ review not done |
| W10.2 | Accidents, violation history | **DONE (X4.2)** | `4b7fb0c`, `02c7058`, `2c4ecaa` | screens, statuses and history panels built in X4.2 (ADR-X39) |
| W11.1 | Reports and report builder | **PARTIAL** | committed; export defects fixed 2026-11-30 (`510ccdf`) | human checks pending |
| W12.1 | New demo data and demo script | NOT STARTED | – | – |
| W12.2 | Full end-to-end check and audit | NOT STARTED | – | – |

**Summary:**
- **P/R prompts:** 28 of the 41 original and 14 of the 16 R sub-phases are built. The rest are superseded or not started.
- **W prompts (28):** 19 closed (W0–W7); W8.1 and W8.2 done and audited, waiting for manual tests; 5 partial (W9.1–W11.1); 2 not started (W12).
- **Phase tags** end at `phase-W7-audited`. Nothing from W8 onwards is tagged or merged to `master`.

---

## 3. Work done outside the prompts

### 3.1 Commits without a prompt reference (no `Refs: <ID>`), or with a made-up reference

Commits as surveyed on 30 Nov 2026 (`git log` has the current list; later commits have a `Refs` line or are handoffs). Docs-only and plan-approval commits are left out (`860f3e1`, `2b80c46`, `56395f6`, `6a04fb5`, `402d3d1`, `3255eaa`, `42b7894`, `64cbaa5`).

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
| Public `.12` demo deployment | separate production-style Compose project with Gmail + mock payments on a public server | outside the repo; the port variables are committed; `NEW_DEPLOY.md` is excluded locally | ⚠ Gmail SMTP egress times out; not production |
| Mock statement generator | `make mock-statement`, `finance/management/commands/mock_statement.py` | finance | yes (dev) |
| `test_pay_invoice` command | dev mock-pay with a Mushak serial | finance | yes (dev) |
| Dev SMS outbox page | `/officer/dev/sms-outbox` + daily purge | notify | yes (dev only) |
| Sample signatures | `seed_sample_signatures` for the seeded admins | iam | yes (dev) |
| `check_duplicate_phones` | read-only report before `iam 0011` | iam | yes |
| Benchmarks | `kpi_benchmark`, `map_benchmark` | reports | yes |

### 3.3 Deviations made inside prompts (differs from the prompt text)

As of X1.5 (2026-12-01):

- **W8.1:** services after registration, TRANSFER included, follow fee → DSCC verification, with counter and portal screens.
- **W8.2:** renewal years get `REN-` numbers; suspend and reinstate exist (a suspension because of a case needs `registration.suspend_for_case`, X1.3).
- **W9.1:** no garage photo upload screen. **W9.2:** the code reuses `ApplicationType.DRIVER_CARD`; the BRTA item is a fixed choice list; no UI. Both are rebuilt by X6 and X7.
- **W10.1/W10.2:** tables are `enf_*` in the `enforcement` app (DATABASE.md planned `ops_*`); case list and case page; no screen files a case; accident statuses reuse the case statuses. Money fixed in X1.3; filing screen, QR entry and the citizen page built in X4.1 (ADR-X37); accident screens, history panels and figures built in X4.2 (ADR-X39).
- **W11.1:** committed, with serializers; audit fixes in X1.5.
- **W6.2:** Form-4 is bilingual (the prompt and Schedule IV are Bangla). **W6.1:** ward → division map seeded by ward-number bands, all `needs_review`.
- **Number series:** new requests use `FTR`, `OWC`, `VEH`, `DRC` (older ones shared counters).
- **REGULARISE** uses the NEW stage chain (X1.4). Licence applications (X3.2) are created through `/citizen/licence-applications/` (fee first).

---

## 4. Architecture as built

### 4.1 Docker Compose (dev, `docker-compose.yml`, project `dscc`)

No override file. Host ports bind to `${BIND_HOST:-127.0.0.1}`; Postgres is always on 127.0.0.1. Committed: the Postgres, MinIO and Mailpit host ports are now read from `*_HOST_PORT` variables (4 new names in `.env.example`).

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
| e2e | mcr.microsoft.com/playwright:v1.65.1-noble, stack network with forwarded localhost ports | – | e2e | nginx |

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
- **Citizen login today:** username (email **or** mobile) + password, through the same `dscc-staff-browser` flow bound on `citizen-portal`. Since ADR-W-033 the OTP step is also skipped for the `citizen` realm role. The OTP condition is written as "user lacks `mfa-exempt-e2e` → ask TOTP", while configure.sh says the step "never applies" to citizens because they hold no role. This needs a live check (see §10.4).
- **Realm roles:** only `mfa-exempt-e2e` (dev/test). Application RBAC lives in Django.
- **Sync with Django:** DRF `apps.iam.authentication.KeycloakJWTAuthentication` (RS256 via JWKS `apps/iam/keycloak_jwks.py`; checks `iss`, `aud=KEYCLOAK_API_AUDIENCE`, and `azp` must be a known client). `apps/iam/services/__init__.py::resolve_user_from_claims` finds the user by `keycloak_sub`, then by email (links only when the email is verified or both sides are citizens). Otherwise it creates the user: citizens always, staff only when `KEYCLOAK_AUTOPROVISION_STAFF` (dev). User type comes from `azp` (citizen-portal → CITIZEN), and a type mismatch is refused except for the super admin. Outbound calls go through `apps/iam/keycloak_admin.py` (create/update/disable user, required actions, reset, execute-actions email, logout, events). Other paths: `iam/services/users.py`, `iam/services/citizen_accounts.py`, `iam/otp.py`, task `iam.sync_login_events` (60 s), and the commands `seed_admins`, `seed_super_admin`, `bootstrap_admin`, `seed_dev_users`. `X-Act-As-Citizen` / `X-Act-As-Manufacturer` headers let the designated super admin act as another account (audited, ADR-W-025).

### 4.4 Backend Django apps (`backend/apps/`, 16 apps; Django 5.2, DRF, Python 3.14)

| App | Purpose (one line) |
| --- | --- |
| `core` | BaseModel, versioned regulatory rules, settings registry/store (`settings_registry.py`, `settings_store`), working-day calendar, number sequences, files (MinIO), audit log, events bus, PDF engine, PII crypto, links, messages catalogue, purge/seed commands |
| `iam` | User, organisations, roles/permissions registry, scoped role assignments, offices, staff profile/posting, OTP, citizen accounts, Keycloak JWT auth + admin client, login events, act-as. The `iam/0019` reverse deletes its own row with raw SQL, because the ORM's collector asks tables that the migration teardown has already dropped (X7.1, ADR-X57) |
| `geo` | colour zones (4), admin zones (10), wards (75), areas (632), garages, charging points, parking areas, routes, restricted roads, slow areas, address resolver |
| `licensing` | licence record of every module (X3.1), issue stage of licence applications (X3.2), appointment places, slots and appointments, scored checklist templates and runs with PDF (X3.3), licence committees, rounds, votes and minutes (X3.4) |
| `person` | person registry with encrypted NID, owner/driver profiles, driver cards, NID checks (mock portal), driver licences (W9.2), documents, training records |
| `fleet` | manufacturers + licence + capacities, approved models, chassis master and batches (two-step review), batteries, vehicles, ownership/garage/driver periods, registrations, status history, Blue Book, QR tokens, plate/card prints, OTP handover |
| `workflow` | applications (all types), stages engine, transition table, gates, checks, decision clock, approval policies/steps/tasks, form purchases, appeals, limits, issuance, services after registration |
| `compliance` | fitness checklist (versioned), inspections and results, fitness certificates (Form-4), annual cycles and renewal jobs |
| `police` | police divisions, ward→division map, inspection places, slots, bookings, police dashboard/map |
| `finance` | fee types, tax setting, invoices + lines, payees, channels, payments, receipts, Mushak-6.3, refunds, reconciliation, counter day |
| `notify` | event catalogue, matrix rules, bilingual templates, messages, SMS outbox (mock), push devices (placeholder) |
| `enforcement` | Rule 19 offence types, cases, evidence, accidents (W10.1/W10.2; `enf_*` tables) |
| `reports` | status view + KPI matview, Q1–Q13 selectors, dashboards, map data, report builder definitions and exports (W11.1); the fixed manufacturer-production and chassis-registration reports and the `MODEL_LICENCES` dataset (X5.5, ADR-X46); the **catalogue of the thirteen pre-built reports** with their exports and the seven common filters (X8.1, ADR-X62) |
| `manufacturing` | BUET-approved speedometer master; the manufacturer licence form, the committee round, the issue step, the company portal applications (renewal, new model, larger quota) (X5.1–X5.3) |
| `driving` | the **learner permit** (X6.1, ADR-X51, ADR-X52): the personal and address form sections registered with `licence_apps.register_form`, the minimum-age check (`DL_MIN_AGE`, from `Person.date_of_birth`), the counter entry (a `channel=COUNTER` application of the same type — the counter is the **model default** of the channel, not the first caller of it), the verification screen and the permit; and the **exam** (X6.2, ADR-X53): the `DrivingExamAttempt` record of a sitting and the rules that read it — the permit must be valid, the retake wait (`DL_RETAKE_WAIT_DAYS`), the attempt cap (`DL_MAX_ATTEMPTS`) and whether an absence counts (`DL_MISSED_COUNTS_AS_ATTEMPT`). and the **driving licence** (X6.3, ADR-X54): the `DL_LIC` fee and the issuing officer's decision after the exam, the DRIVING licence itself (60 months, the photo, the QR, the note), the closing of the learner permit, the renewal (the medical gate, `DL_RENEWAL_REQUIRES_MEDICAL`) and the assignment rule (`DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT`). The legacy W9.2 driver card is **retired** for new work (the old rows stay readable) |
| `garage` | the **garage and charging point licence** application and its verification (X7.1, ADR-X56): the module **owns** its form (the request ticks `wants_garage`/`wants_charging`, the premises with the ward from the pin, the garage, the charging point, the safety) registered with `licence_apps.register_form`, the ward resolution and the override reason, the counter entry (`application.create_counter`), the staff and citizen options and the verification panel (the mock NID portal's result, the missing papers). The chain is SUBMIT → VERIFICATION (licence_verification_officer, gate `DOCS_VERIFIED`) → SITE_VISIT (garage_inspector) → DECISION (cro) → LICENCE_FEE → ISSUE. The per-NID limit kinds are `GARAGE` and/or `CHARGING` (the module registers its own rule). The **licences and the places** (X7.2, ADR-X58): the module owns its issue (`issue.py`, registered with `application_issue.register_issuer`) — one application may issue two licences (`GARAGE`, `CHARGING`) and create the two geo places with them, one transaction, idempotent; the fee lines (`GAR_LIC`, `CHG_LIC`) through `engine.register_fee_lines`; the renewal hook (`renewal.py`) keeps the place in step with the licence; the expiry listener (`expiry.py`) emits `garage.licence_expired`; the inspector's list (`site_visit.py`) with the shared X3.3 panels. The **licence decides** (X7.3, ADR-X59): `geo/licensing_view.py` (the licence's view of a place; the place's columns are only a mirror), `geo/licensing_adoption.py` (the demo places' licences), the retired manual garage creation (`GARAGE_CREATION_RETIRED`) and the picker that offers only licensed, not-full garages |
| `ops` | field scans, last-seen, QR resolution log |
| `citizen` | citizen-portal API (no models of its own) |

Adapters live in `backend/integrations/` (§4.9). The mock NID portal is a separate Django project in `nidmock/` with its own database.

### 4.5 Celery (`backend/config/celery.py`; beat in `config/settings/base.py:112` `CELERY_BEAT_SCHEDULE`, Asia/Dhaka)

_The table below lacks one job: `reports.purge_expired_exports` (daily); 19 in all._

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
| licensing.daily (expiry and reminders, X3.1) | 01:15 |
| compliance.update_cycle_status | 01:30 |
| workflow.nid_limit_scan | 02:00 |
| compliance.expire_certificates | 02:30 |
| compliance.end_of_life | 02:45 |
| compliance.fitness_renewal_reminders | 03:00 |
| notify.purge_sms_outbox | 04:15 |
| workflow.decision_clock | 07:00 |
| workflow.expire_forms | 07:15 |
| workflow.registration_fee_deadlines | 07:30 |

Other tasks (not on beat): `core.run_event_subscriber` (event bus), `core.ping`, `iam.mark_citizen_email_verified`, `iam.deliver_message`, `iam.create_counter_account`, `notify.send_message`, `reports.generate_export`, `workflow.issue_registration`. `geo`, `person`, `ops` and `citizen` have no tasks. `enforcement.fine_reminders` runs daily at 08:00 (X4.1).

### 4.6 Management commands (`backend/apps/<app>/management/commands/`)

_X1.5: also `iam/mark_citizen_logins` and `iam/gen_docs` (`make docs-gen`, `make check-docs`)._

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

_X1.5: `make ci` and `make test-be` run the backend tests in parallel in performance mode; new targets `docs-gen` and `check-docs` (the latter is part of `make ci`)._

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
| Officer | `garages`, `charging-points`, `parking-areas` (+ `/:id/edit`) | garages/PlacesPage, PlaceFormPage | working (X7.3: the garage's **add** is retired — a garage comes only from a licence; the charging point and the parking area are still added by hand) |
| Officer | `chassis-review` | chassis/ChassisReviewPage | working |
| Officer | `driving/counter` | driving/DrivingCounterPage (the learner permit's counter entry, X6.1) | working |
| Officer | `driving/exam` | driving/DrivingExamPage (the examiner's screen: the rules in force, the booking and the attempts, X6.2) | working |
| Officer | `garage/counter` | garage/GarageCounterPage (the garage and charging point licence's counter entry, X7.1) | working |
| Officer | `garage/site-visit` | garage/GarageSiteVisitPage (the garage inspector's list — the applications waiting for the visit, with the shared X3.3 appointment and checklist panels, X7.2) | working |
| Officer | `manufacturer/models`, `manufacturer/chassis`, `manufacturer/import` | manufacturer/* (PortalGate: manufacturer accounts or the super admin acting as one) | working |
| Officer | `revenue`, `payments`, `payments/counter`, `refunds`, `reconciliation`, `counter-day`, `mushak` | finance/* | working |
| Officer | `enforcement` | enforcement/EnforcementPage | working (one page, added in `a0d9d56`) |
| Officer | `reports` | reports/ReportsPage | working (the thirteen pre-built reports are in its catalogue, X8.1) |
| Officer | `reports/new`, `reports/:id`, `reports/:id/run`, `reports/revenue-by-payee` | ReportBuilderPage, RevenueByPayeePage | working (W11.1) |
| Officer | `reports/fixed/:key` | reports/FixedReportPage | working (X8.1 — one generic page for the thirteen; the filter bar and the export panel are its own) |
| Officer | `users`, `users/new`, `users/:id`, `roles`, `roles/new`, `roles/:id`, `login-events`, `admin/audit` | users/*, roles/*, audit/AuditLogPage | working |
| Officer | `profile`, `settings/signatory` | MyProfilePage, SignatorySettingsPage | working |
| Officer | `settings`, `settings/{rules,fees,tax,number-format,plate,card,calendar,fleet,geography,offices,chassis,chassis/:id,policies,notifications,notifications/matrix}` | settings hub (one tab per module, X3.5) and pages | working |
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

_X1.5: also `OTP_MAX_PER_IP_PER_HOUR` (development only)._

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

### 4.11 API

Every route with its methods and permission: the generated list at the end of [`docs/API.md`](../API.md#every-endpoint-generated). Counts and schema warnings: `manage.py spectacular`.

---

## 5. Database as built

**Method:** read every `apps/*/models.py`, `enums.py` and the `RunSQL` in migrations, then checked the result against the live dev database (row counts in §9, sequences below). No model file differs from the last commit; the uncommitted changes touch services, views and serializers only.

**Size:** the current table and column list is generated in [`DATABASE.md`](../../DATABASE.md#every-table-as-the-models-define-it-generated) (X1.5); the migration count changes with each sub-phase (`showmigrations`).

**Conventions:**
- Every BaseModel table has a UUID `id` plus `created_at/by` and `updated_at/by` (FK to iam.User, PROTECT). These columns are not repeated below.
- FKs are PROTECT unless marked **CASCADE**; `?` = nullable; `(U)` = unique.
- Postgres extensions: postgis, btree_gist, pg_trgm, unaccent (core/0001).

### 5.1 Tables, fields, foreign keys, constraints, indexes

Every table with its columns, foreign keys and named constraints is generated from the models: [`DATABASE.md`](../../DATABASE.md#every-table-as-the-models-define-it-generated) (X1.5; the hand-written list that stood here had drifted).

### 5.2 Enums / status values (all `TextChoices`)

Generated from `apps/*/enums.py`: [`DATABASE.md`](../../DATABASE.md#every-table-as-the-models-define-it-generated) (X1.5).

### 5.3 Number sequences (`apps/core/numbering.py`; one `core_number_sequence` row per key, `SELECT … FOR UPDATE` inside `atomic()`)

- **Yearly series** (`<KEY>-<YYYY>` → `<LABEL>-YYYY-NNNNNN`):
  - Applications by kind: APP, FTR (fitness renewal), REN, OWC, VEH, TRF, DRC, DLC, DPL, DBB, CNL.
  - REG → `DSCC-ER-YYYY-NNNNNN`. Owner `OWN`, driver `DSCC-DRV`.
  - Fitness: INS (inspection), FIT (certificate).
  - Finance: INV, PAY, RCP, REF.
  - Fleet: CHB (chassis batch), BB (Blue Book).
  - Enforcement: CASE, ACC. Appeals: APL. Driver licence: DL.
- **Other series:**
  - `GAR` (not yearly, `GAR-NNNNNN`).
  - `REG-SERIAL`: the global 5-digit plate serial (`fleet/numbering_format.py`).
  - `MUSHAK63-<fy>` (DSCC) and `MUSHAK63-<payee>-<fy>` (treasury).
- **Live rows today (16):** APL-2026, APP-2026, BB-2026, CHB-2026, DRV-2026, FIT-2026, GAR, INS-2026, INV-2026, MUSHAK63-2026-27, MUSHAK63-GOB_TREASURY-2026-27, OWN-2026, PAY-2026, RCP-2026, REG-2026, REG-SERIAL.
- Older request numbers shared counters with certificates and profiles (`FIT`, `OWN`, `DRV`); new requests use their own prefixes (`FTR`, `OWC`, `DRC`).

### 5.4 Files / storage

- **Bucket:** one private MinIO bucket `S3_BUCKET` (default `dscc-er`), created by `infra/minio/init-buckets.sh` (anonymous access none, app user limited to the bucket).
- **Storage:** Django S3Storage, path-style, no overwrite. Object key `<app>/<yyyy>/<mm>/<uuid>.<ext>`; the extension comes from the detected content, never from the uploaded name.
- **Links:** presigned GET, 300 s (`FILE_URL_EXPIRES_SECONDS`).
- **Limits:** `FILE_MAX_MB` = 5. Types: pdf, jpeg, png, webp; xlsx and csv for purpose IMPORT only. Nginx allows 210 MB on the manufacturer batch import (ZIP of images).
- **Access:** `core.files.can_access` (manufacturers see only their own uploads and chassis pictures). File purposes are listed in §5.2. X3.3 adds `CHECKLIST_PHOTO` (access: the runs the picture is on).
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
  fleet_vehicle ||--o{ enf_accident_vehicle : accidents
  enf_accident ||--o{ enf_accident_vehicle : vehicles
```

### 5.6 Differences from `DATABASE.md`

Since X1.5 the table, column, constraint and enum lists of `DATABASE.md` are generated from the code and checked by `make ci`. Its hand-written §4 remains a design record of Revision W.

---

## 6. Workflows as built

Sources: `apps/workflow/{enums,engine,transitions,gates,approvals,forms,regfee,clock,reversals,issuance,handover,effects,service_requests,renewals}.py`, `seed_policies.py`, `compliance/`, `police/`, `finance/`, `notify/`. Every status change goes through `transitions.set_state`, which writes `workflow_application_status` and an audit row.

### 6.1 Application types and stage chains

| Type | Kind / number | Chain (seeded policy) |
| --- | --- | --- |
| NEW | NEW_REGISTRATION / `APP-YYYY-NNNNNN` | staged chain of 12 stages (§6.2) |
| REGULARISE | NEW_REGISTRATION / APP | the NEW chain since X1.4, plus the `vehicle_proof` document |
| FITNESS_RENEWAL | FIT | fitness fee → booking → inspection → countersign → Form-4 → COLLECTED (`workflow/renewals.py`) |
| OWNER_CHANGE / VEHICLE_CHANGE / DRIVER_CHANGE (W8.1) | OWC / VEH / DRC | SERVICE_FEE (payment) → VERIFICATION (verification_officer) → effect → COLLECTED (`service_requests.apply_service_effect`) |
| TRANSFER | TRF | SERVICE_FEE (payment) → VERIFICATION (verification_officer); effect `effects._transfer` |
| DUPLICATE_PLATE / DUPLICATE_BLUE_BOOK | DPL / DBB | one `officer` step; fee inactive at 0 → flag `FEE_PENDING_DSCC` |
| CANCEL | CNL | officer → CRO; effect `_cancel` |
| DRIVER_CARD | DRIVER_LICENCE / DLC | one `officer` step; licence `DL-…` issued by `person/licences.py` (W9.2) |
| GARAGE_LICENCE | GARAGE_LICENCE / GLA | **X7.1 (ADR-X56): the garage and charging point application** — fee first (`GAR_APP`), then the module's own form (the request ticks, the premises, the garage, the charging point, the safety), the papers, and the chain SUBMIT → VERIFICATION (licence_verification_officer, gate `DOCS_VERIFIED`, entry UNDER_VERIFICATION) → SITE_VISIT (garage_inspector). The per-NID limits are `GARAGE` and/or `CHARGING`, by the ticks. **X7.2 (ADR-X58): the tail** — SITE_VISIT → DECISION (TASK, cro, gates `VISIT_DONE` and `CHECKLISTS_PASSED`, entry AWAITING_DECISION) → LICENCE_FEE (PAYMENT, the lines `GAR_LIC` and/or `CHG_LIC` by the ticks) → ISSUE (SYSTEM, the module's own issuer: one `GARAGE` and/or one `CHARGING` licence, 12 months, with the geo places created alongside) |
| MANUFACTURER_LICENCE, MODEL_APPROVAL, LICENCE_RENEWAL | own kinds / MLA, MDA, LRA | X3.2 (ADR-X32): fee first, neutral states, the same chain shape; module forms X5, X7 |
| DRIVING_LICENCE | DRIVING_LICENCE / DLA | **X6.1 (ADR-X51): the learner permit** — the form opens at the creation (no fee-first gate) and the `DL_LEARNER` fee is invoiced **after** the submit: SUBMIT → LEARNER_FEE (payment) → VERIFICATION (licence_verification_officer) → ISSUE_LICENCE (a `LEARNER` licence, 90 days). **X6.2 (ADR-X53): the exam comes after the permit** — the chain gains an EXAM stage (TASK, dl_examiner) and the application stays `ISSUED` (the permit is held) until the examiner books a slot. **X6.3 (ADR-X54): the driving licence** — the chain gains its tail: EXAM → LICENCE_FEE (payment, `DL_LIC`, entry LICENCE_FEE_DUE) → DECISION (task, `dl_issuing_officer`, entry AWAITING_DECISION) → ISSUE_LICENCE (a `DRIVING` licence, 60 months). The learner permit is closed by the new licence; a disapproval rejects the application and the permit stays valid |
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

- **Policies seeded** (`seed_policies.py`; row counts differ per database): NEW (12 stages above); FITNESS_RENEWAL (stages 3–7); REGULARISE (the NEW stages since X1.4; before that 4 steps: verification_officer SLA 5 DOCS_VERIFIED → police_inspector SLA 10 INSPECTION_PASSED → police_countersigner SLA 7 FITNESS_COUNTERSIGNED → cro SLA 5 DOCS_VERIFIED+FEE_PAID+NID_LIMIT_OK+QUOTA_AVAILABLE); TRANSFER (SERVICE_FEE payment → verification_officer, DOCS_VERIFIED; W8.1); DUPLICATE_PLATE, DUPLICATE_BLUE_BOOK, DRIVER_CARD (one officer step); CANCEL (officer → cro); OWNER_CHANGE / VEHICLE_CHANGE / DRIVER_CHANGE (the same two steps). Edited at Settings → Policies (`settings.policies_manage`); `engine.validate_policy_steps` refuses unknown gates.
- **Engine:** the policy is copied onto the application as `ApplicationStep` rows. Steps sharing a number run in parallel. Modes: ANY_ONE / ALL (snapshot of eligible users) / MIN_N. A task is eligible to role + scope (zone, ward or POLICE_DIVISION) + `approval.act`; `dscc_admin` and `super_admin` can act on every task. SLA job `workflow.refresh_sla` (hourly) sets GREEN/AMBER/RED and emits `task.sla_amber` / `task.sla_breached`.
- **Gates (13, `workflow/gates.py`):** DOCS_VERIFIED, NID_PRESENT, FEE_PAID, INSPECTION_PASSED, FITNESS_COUNTERSIGNED, NID_LIMIT_OK (blocks only in BLOCK mode; WARN needs an acknowledgement + comment), QUOTA_AVAILABLE (zone by `ZONE_SOURCE`), HANDED_OVER, GARAGE_APPROVED (implicit on the final step), and for requests REGISTRATION_LIVE, REQUEST_OWNER_UNCHANGED, TRANSFER_ALLOWED, NAME_PROOF_VERIFIED. Checked on approve (`GATE_FAILED`).
- **Checks** (`workflow_check_result`): rerunnable application checks (NID, chassis, quota …), shown on the decision panel; "Run the checks again" button.
- **Decision clock:** `workflow.decision_clock` 07:00, warnings at `DECISION_WARN_DAYS` [15, 7, 5] days left; optional escalation `DECISION_ESCALATE_ON_DUE`.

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
| licence.expiring, licence.expired (X3.1); chassis.batch_submitted, .batch_verified, .batch_reviewed | fleet | notify |
| enforcement.case_filed, _settled, _forwarded, _withdrawn; accident.recorded | enforcement/services.py | notify |
| export.ready | reports/services.py | notify |
| nid_limit.flagged, nid_limit.owner_flagged; scan.recorded; issuance.failed, issuance.documents_failed; rejection.letter_failed; appeal.letter_failed; notify.daily_cap_near | various | notify / none |

Every code in `reports/cache.py INVALIDATING` also drops the report cache (synchronous).

**Paid / reversed hooks** run inside the payment transaction (`finance/invoices.py register_paid_hook`). Paid: Mushak-6.3 issue, form number, payment-stage resume, annual cycle compliance, fine → case SETTLED. Reversed: Mushak cancel, application rollback, cycle rollback.

⚠ **Event gaps (verified):**
- Emitted but with no notification rule: `application.fitness_failed`, `application.stage_resume_failed`, `application.form_number_failed`, `issuance.documents_failed`, `rejection.letter_failed`, `appeal.letter_failed`.
- Catalogued but without a default rule (nothing is sent until an admin enables one): `application.clarified`, `.withdrawn`, `.in_review`, `task.claimed`, `task.approved`, `task.reassigned`, `fitness.passed`, `.revoked`, `.inspected`, `nid_limit.owner_flagged`, `registration.qr_reissued`.
- `registration.reinstated` and `registration.service_done` are emitted, catalogued and have default rules; the six failure events have rules since X1.4.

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
| DUP_PLATE, DUP_BLUE_BOOK | request | 0, **inactive** (DSCC to decide) | yes | DSCC | REQUEST |
| TRANSFER | request | 500, active (W8.1) | yes | DSCC | REQUEST |
| OWNER_INFO_CHANGE | **retired (X1.4)**: switched off, never billed | – | – | DSCC | – |
| FINE | enforcement case | per offence version (`enf_offence_fine`, Police settings "Offences and fines"; X1.3) | off by default (fee row and offence must both allow it) | GOB_TREASURY | FINE |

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

- **One transaction** (`workflow/issuance.py`): registration ACTIVE + status history; vehicle REGISTERED; chassis USED; QR token; Blue Book `BB-YYYY-NNNNNN` (snapshot with the NID sealed and the mobile in full; printed in full, X2.1); annual cycle 1; application READY_FOR_COLLECTION. PDFs are made after commit.
- **Numbers:** registration number `DSCC-ER-YYYY-NNNNNN`. Plate number from `fleet/numbering_format.py` (settings `FORMAT`, effective-dated): `[city][sep][zone part][sep][ward 2 digits][sep][global 5-digit serial REG-SERIAL]`, e.g. ঢাকা দক্ষিণ-ক-০৭-০০০০১. Zone part BANGLA_LETTER / ZONE_NUMBER / FIXED / NONE. The zone comes from the garage (`ZONE_SOURCE` = GARAGE) or the owner address.
- **Validity:** `REG_VALIDITY_YEARS` 12, economic life 12 years.
- **Plate PDF:** on request (`registration.print_plate`). Gate: registration ACTIVE + current cycle paid + reprint fee. Template by `PLATE_TEMPLATE`: DSCC (yellow, green band) or FORM3 (Gazette Form-3, white on zone colour, QR). Every print is logged.
- **Registration card:** A6 or CR80, two pages, owner photo, QR, rules text `CARD_RULES_BN` (a Gazette draft).
- **Per-NID limits and the national hub (X2.6):** `person/nid_limits.py` (`NidLimitService.check/reserve`, five kinds, ADR-X29); `integrations/intercc` (HTTP hub or mock); Celery `person.report_nid_counts`; `manage.py hub_sync`; flag `HUB_UNAVAILABLE`. The mock hub is the `hub` app of `nidmock` (`/api/v1/hub/report/`, `/totals/`, admin totals).
- **City identity (X2.5):** `core/city.py` reads the `city` settings; PDFs, e-mails, SMS, messages, numbers and the portals use them (ADR-X28). Public `GET /api/v1/core/city/` and `/core/city/logo/`.
- **Blue Book PDF (X2.4):** rendered from the stored snapshot, in Bangla only; its `records` block (fitness, dues, services, cases and fines, accidents) is rebuilt and the PDF rendered again after each event listed in `fleet/bluebook_events.py` (same number, ADR-X27). The citizen downloads card and Blue Book only if `CITIZEN_CAN_DOWNLOAD_CARD` / `_BLUEBOOK` (both off).
- **QR:** opaque 22-character token, URL `{OFFICER_BASE_URL}/q/{token}`. The resolver needs a staff login with `profile.view_via_qr`, is throttled and logs to `ops_qr_resolution`. A reissue revokes the old token.
- **OTP handover:** collection desk sends a code (SMS or email, `iam_otp` HANDOVER), ticks the items and records `fleet_document_handover`. COLLECTED follows.

### 6.8 Renewal cycles, suspend and cancel (re-checked after the W8 audit)

- **Annual cycles** (`compliance/cycles.py`): UPCOMING → OPEN (renewal invoice and its own `REN-` number, `max(RENEWAL_REMINDER_DAYS)` days ahead) → COMPLIANT (paid **and** a countersigned fitness certificate valid on the year's first day, or issued during the year; ADR-W-038) / OVERDUE / WAIVED. Overdue is a flag and a notice to whoever was billed; no automatic suspension. A year still owed after the registration ends stays on the Dues page.
- **Money safety:** an invoice with a payment on its way is never cancelled; finance cannot cancel a renewal year's invoice by hand (waive instead); runs are serialised per registration.
- **Suspend / reinstate:** one officer with a reason (`registration.suspend`).
- **Cancel:** a CANCEL application (officer, then CRO; an admin or a holder of both roles can do both, ADR-W-037) or the end-of-life job. Revokes the QR (no new one can be issued), ends assignments, withdraws unpaid open requests.
- **Transfer:** fee → DSCC verification; the unpaid bill of a coming year moves to the new owner; the former owner's unpaid requests are withdrawn.

### 6.9 Notifications per event and channel (`notify/defaults.py`)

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
| licence.expiring / licence.expired | the holder (a manufacturer organisation EMAIL+IN_APP); staff with `licence.suspend` IN_APP |
| chassis.batch_submitted / _verified / _reviewed | `chassis.verify` / `chassis.approve` / the manufacturer organisation EMAIL+IN_APP |
| export.ready | requester EMAIL+IN_APP |
| issuance.failed | `registration.issue_documents` EMAIL+IN_APP |
| driving.fee_due, driving.returned, driving.approved (X6.1) | applicant SMS+EMAIL+IN_APP+PUSH |
| driving.exam_result (X6.2) | applicant SMS+EMAIL+IN_APP+PUSH |
| driving.licence_fee_due, driving.licence_issued (X6.3) | applicant SMS+EMAIL+IN_APP+PUSH |
| garage.fee_due, garage.returned, garage.approved (X7.1) | applicant SMS+EMAIL+IN_APP+PUSH |
| garage.licence_fee_due, garage.licence_issued, garage.licence_expired (X7.2) | applicant / the licence's holder SMS+EMAIL+IN_APP+PUSH |
| notify.daily_cap_near | `notification.log_view` IN_APP |

Templates: 177 rows (`notify_template`, bn and en per channel); 113 rules; 87 catalogued events. Messages are deduplicated per event × recipient × channel, retried with backoff, and capped daily (Gmail).

**X6.1 (ADR-X52):** the three driving events (`driving.fee_due`, `driving.returned`, `driving.approved`) reach the **APPLICANT** by SMS, EMAIL, IN_APP and PUSH — the learner fee, the returned application and the issued permit. Their context holds only `application_no`, `fee_amount`, `reason`, `licence_no` and `valid_until`: no NID, no mobile, no address. The permit's message repeats the learning-only note.

**X6.2:** `driving.exam_result` reaches the **APPLICANT** by SMS, EMAIL, IN_APP and PUSH — the result of a sitting. Its context holds only `application_no`, `attempt_no`, `outcome`, `exam_date` and `reason`: no NID, no mobile, no address.

**X6.3:** `driving.licence_fee_due` and `driving.licence_issued` reach the **APPLICANT** by SMS, EMAIL, IN_APP and PUSH — the driving licence's fee and its issue. Their context holds only `application_no`, `fee_amount`, `licence_no` and `valid_until`: no NID, no mobile, no address.

**X7.1:** `garage.fee_due`, `garage.returned` and `garage.approved` reach the **APPLICANT** by SMS, EMAIL, IN_APP and PUSH — the application fee, the returned application and the approved verification. Their context holds only `application_no`, `fee_amount` and `reason`: no NID, no mobile, no address.

**X7.2:** `garage.licence_fee_due`, `garage.licence_issued` and `garage.licence_expired` reach the **APPLICANT** (the licence's holder) by SMS, EMAIL, IN_APP and PUSH — the licence fee after the CRO's decision, the licence itself, and the licence's end. Their context holds only `application_no`, `fee_amount`, `fee_code`, `licence_no`, `licence_kind` and `valid_until`: no NID, no mobile, no address.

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

Generated from `iam/registry.py`: [`docs/RBAC.md`](../RBAC.md#roles-and-permissions-as-the-code-defines-them-generated) (every role with organisation, rank and permission count; every permission with its default roles). A database can differ where an administrator changed a role. The `zone_clerk_*` test roles were removed in X1.4.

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
- **Entities audited:** every write service in iam, core, workflow, fleet, person, finance, compliance, police, enforcement, geo, notify, reports and ops (about 80 entity names), including document reads (VIEW_SENSITIVE; the NID reveal was removed in X2.1), act-as, settings and rules (CONFIG_CHANGE), and exports.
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
- **Where edited:** Officer portal → Settings hub `/officer/settings` (one tab per module, X3.5; generic form `RegistrySettings`).
- **API:** `GET /api/v1/core/settings/` (only the keys the user may change), `POST /api/v1/core/settings/<key>/versions/`, `GET …/<key>/history/`.
- **Permission:** `settings.<owner>.<group>` or `settings.system`.

**Seeded values have one version from 2026-01-01; a database where someone changed a setting holds more** (the dev database has `COUNTERSIGN_SAME_OFFICER_ALLOWED` = true, which the browser tests need).

### 8.1 Settings registry (key · type · current value)

**DSCC · registration** (`settings.dscc.registration`)

| Key | Type | Value |
| --- | --- | --- |
| INPUT_LANGUAGE | BN_ONLY / BN_EN | BN_ONLY |
| DOC_MIN_WIDTH_PX / DOC_MIN_HEIGHT_PX | int | 600 / 400 |
| SIGNATURE_MIN_WIDTH_PX / _HEIGHT_PX | int | 200 / 60 |
| DOC_BLUR_MIN_SCORE | int 0–1000 | 20 |
| NID_OCR_HINT | bool | false |
| REG_FEE_DEADLINE_DAYS | int | 0 (no deadline) |
| REG_FEE_REMINDER_DAYS | int | 3 |
| REG_FEE_AUTO_CANCEL | bool | false |
| STRAIGHT_THROUGH_TO_CRO | bool | false |
| PLATE_TEMPLATE | DSCC / FORM3 | DSCC |
| ZONE_SOURCE | GARAGE / OWNER_ADDRESS | GARAGE |
| FORM_EXPIRY_DAYS | int | 0 (no expiry) |
| DECISION_WARN_DAYS | list | [15, 7, 5] |
| DECISION_ESCALATE_ON_DUE | bool | false |

**DSCC · chassis** (`settings.dscc.chassis`; **X9.1 H.4 (4)** — moved out of the registration group: the
code that reads these lives in the Manufacturer module)

| Key | Type | Value |
| --- | --- | --- |
| CHASSIS_MAX_SPEED_LIMITER_KMH | decimal | 25 |
| CHASSIS_MAX_HORN_DB | decimal | 40 |
| CHASSIS_FAILED_ATTEMPTS_FREEZE | int | 5 |
| CHASSIS_FAILED_WINDOW_HOURS | int | 24 |
| CHASSIS_SALE_CODE_LENGTH | int | 10 |

**DSCC · refund** (`settings.dscc.refund`; **X9.1 H.4 (4)** — moved out of the registration group:
`finance/refunds.py` reads these)

| Key | Type | Value |
| --- | --- | --- |
| REFUND_ENABLED_TREASURY | bool | false |
| REFUND_REQUIRES_TWO_PEOPLE | bool | true |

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
| GARAGE_BLOCK_AT_CAPACITY | bool | true, DSCC group "garage" (X1.2) |
| LICENCE_DOCS_GARAGE_LICENCE | list | nid_copy, trade_licence, premises_deed, fire_safety, garage_photo_front, garage_photo_inside, electricity_meter, government_approval (**X7.1** — the four photos and the charging station's papers joined the list; the module's `GARAGE_DOCUMENTS` add `garage_photo_chargers` and `garage_photo_meter` too) |
| CITIZEN_NEUTRAL_REFUSAL_TEXT_BN / _EN | text | the one neutral citizen refusal (X1.1) |

**DSCC · driving** (`settings.dscc.driving`; X6.1 — the learner permit, X6.2 — the exam, X6.3 — the licence's lifecycle)

| Key | Type | Value |
| --- | --- | --- |
| DL_MIN_AGE | int | 18 |
| DL_REQUIRE_EDUCATION | bool | false |
| DL_REQUIRE_TRAINING | bool | false |
| DL_RETAKE_WAIT_DAYS | int | 7 (X6.2) |
| DL_MAX_ATTEMPTS | int | 3 (X6.2) |
| DL_MISSED_COUNTS_AS_ATTEMPT | bool | true (X6.2) |
| DL_RENEWAL_REQUIRES_MEDICAL | bool | true (X6.3) |
| DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT | bool | false (X6.3) |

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
| ENF_REPEAT_WINDOW_DAYS | int | 365 (X1.3; replaced the unused `ENFORCEMENT_DEFAULT_FINE`) |
| ENF_DRIVER_PAYS_WHEN_IDENTIFIED | bool | false (X4.1) |
| ENF_UNPAID_FINE_BLOCKS_SERVICES | bool | false (X4.1) |
| ENF_FINE_DUE_DAYS | int | 7 (X4.1) |
| ENF_FINE_REMINDER_DAYS | list | 3, 0 (X4.1) |
| ENF_FINE_OVERDUE_REMINDER_DAYS | list | 1, 7 (X4.1) |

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
| FITNESS_VALIDITY_MONTHS | 12 | *(retired in X9.1 H.4 (2)) — the **Police setting** is the only source (ADR-X71); not a rule any more |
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
| OWNER_INFO_CHANGE | Owner information change | 1,000 | – | DSCC | **no** | retired (X1.4) |
| TRANSFER | Ownership transfer | 500 | yes | DSCC | yes | transfer request (W8.1) |
| DUP_PLATE / DUP_BLUE_BOOK | Duplicates | 0 | yes | DSCC | **no** | duplicate requests (pending DSCC) |
| PLATE_PRINT / CARD_PRINT | Reprint | 100 each | yes | DSCC | yes | reprints (first print free) |
| FINE | Enforcement fine | per offence version (X1.3) | **no** | GOB_TREASURY | **no** | enforcement case |

All rows except FINE have `tax_applicable` = true (Tax is 0 %). Gazette references: S.R.O. 384 Schedule II (FITNESS, REG_*, RENEW_*); "DSCC notice 3 Nov 2026" (FORM); "DSCC decision (Revision R)" (service and print fees).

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

## 10. Quality (2026-11-30, after the remediation and the W8 audit)

### 10.1 Test, lint and gate results

| Check | Result |
| --- | --- |
| `make ci` (hygiene, lint, migrations, tests with coverage gates, build) | `make ci` all gates green (backend 2195 passed / 4 skipped, coverage 93.63 %; frontend 647 passed in 102 files; build green; 19 minutes) |
| `make e2e` (retries off) | 44 of 44 passed, retries off, 6.3 minutes |

The 33 failing backend tests and 16 failing browser specs listed by the earlier inventory are fixed (FX1, FX2; see `CHANGELOG.md`). **Lesson of the W8 audit:** a green gate did not show the W8 bugs; two weak tests could not fail at all.

### 10.2–10.3 (earlier failure lists)

Removed: all fixed. See git history for the earlier inventory.

### 10.4 Known risky features

| Feature | State |
| --- | --- |
| Payments | mock gateway only for every online channel; counter and pay order real; production refuses mock unless `PAYMENT_ALLOW_MOCK` |
| Citizen login | fixed 2026-11-30 (ADR-W-033); the citizen-auth browser specs pass |
| Person create/edit, driver-licence permission, enforcement row click | the earlier defects are fixed (FX1, FX3) |
| Driver licence | no screen (§1A) |
| Bangla PDFs | Noto Sans Bengali embedded; Form-4 bilingual; `plate_form3.html` still relies on an OS font (FX4-8) |

### 10.5–10.6 TODO markers and unused code

Not surveyed again. Still open in the tracker: `TODO(PAYMENT-DOCS)` in the payment adapters, refunds missing from the Mushak VAT report and two stale `TODO(P3)` notes (FX4-6), unused components and number sequences (FX4-7), the `OWNER_INFO_CHANGE` fee and the unused `GARAGE_LICENCE` type (FX4-4).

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
| k | Garage and charging-point management; operating zone from garage | **PARTIAL** (corrected: earlier "EXISTS") | `geo/models.py`, `geo/place_views.py`, `GARAGE_BLOCK_AT_CAPACITY`, `ZONE_SOURCE` · `features/garages/*` | §1A |
| l | Enforcement: Rule 19 cases, violation history, accidents | **EXISTS** (X4) | `apps/enforcement/*` · filing, cases, accidents, history panels, citizen page | a recorded accident cannot be edited; fines report (X8.1) |
| m | Dynamic report builder; separate police dashboard and map | **PARTIAL** | `reports/{datasets,services,views}.py` (11 datasets, saved/shared definitions, XLSX/CSV/PDF exports), `police/dashboard.py` · **untracked** `ReportBuilderPage.tsx`, `RevenueByPayeePage.tsx`; committed `police/pages/DashboardPage.tsx`, `FleetMapPage.tsx` | the builder is **uncommitted**; OpenAPI lacks bodies for the builder views; police dashboard and map exist |
| n | Citizen and officer portals on two ports | **EXISTS** | `infra/nginx/dev.conf.template` (8080 citizen, 8090 officer), `nginx.prod.conf.template` (80/443 + 8090/8453), `core/links.py`, Keycloak client per origin | production two-origin setup not tried on a server; the first prod server block still serves every app (single-origin installs) |
| o | Police branding (logo + "Bangladesh Police (Traffic)") and header user box (name, role, designation, zone, organisation) | **EXISTS** | `shared/layout/OrgBrand.tsx` (police logo), `shared/auth/headerDetails.ts`, `OfficerLayout.tsx`, `/iam/me/` header fields | – |
| p | Post-registration services with configurable fee; yearly renewal invoices | **EXISTS** | `workflow/service_requests.py`, `requests.py` (transfer), `open_requests.py`, `compliance/cycles.py` · registration card, portal dialogs, review panel | manual tests; portal-transfer design |

**Count:** 11 EXISTS (a, c, d, e, f, h, i, j, n, o, p; e and j with small notes), 5 PARTIAL (b, g, k, l, m), 0 MISSING. **Driver licence management** (W9.2) is not one of these rows: it is server only (§1A).

---

## 12. Recommendations (short, refreshed)

1. **Human manual tests** for W8.1 and W8.2 (and the older pending ones), then `/phase-done W8`.
2. **Garages (W9.1):** release places, lock the capacity check, check and show photos, add the approval number, show occupancy; decide whether a pending garage may reach registration.
3. **Driver licence (W9.2):** decide the fee and the renewal rules with DSCC, then build the screens.
4. **Enforcement and accidents (W10):** move fine amounts out of the migration, lock case changes, build filing and accident screens, run the ★ review.
5. **Manufacturers:** record licences for makers created by the Excel import before real use; add the first user with the manufacturer.
6. **Merge `kilocode`** into `master` after the gates and the human's tests; push only with the human's yes.
7. **Before any public server:** replace one that runs the first W10 code (a police user could mark any invoice paid; fixed in the current code).
8. **Real integrations** remain the largest gap: payment adapters, SMS, push, NID.
9. **Personal data:** check the two non-999 NIDs; the "synthetic only" rule is not enforced.

---
