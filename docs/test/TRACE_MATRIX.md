# TRACE_MATRIX — X18

One row per workflow and per business-rule section. (a) API test · (b) browser E2E · (c) exploratory session.
A cell is ✅ only when a named test or note proves it in X18 (§0 rule 7). `◐` = part only. `—` = not done. Columns filled on 2026-12-23 from the notes in the last column, the T9 browser run and `EXPLORATORY.md`. The "Existing tests to start from" column lists files by name only; **nobody has verified in X18 what they cover**.

## Workflows

| ID | Workflow | (a) | (b) | (c) | Stage | Existing tests to start from |
| --- | --- | --- | --- | --- | --- | --- |
| W01 | Super admin creates officers, assigns roles and zones, resets a password, disables a user; officer first sign-in with TOTP enrolment | ✅ | ✅ | — | T1 | apps/iam/tests; e2e auth-staff, auth-totp | API ✅ `test_x18_w01_w24.py` (a token in use refused at once; audit rows; no password in the log) · E2E ✅ auth-staff, auth-totp · exploratory: not run |
| W02 | Citizen sign-up by SMS code and by e-mail code; sign-in; forgot password; profile edit; super admin changes a citizen's mobile, e-mail or password (X9.3) | ✅ | ✅ | ◐ sign-up, sign-in | T1 | apps/citizen/tests; e2e auth-citizen, citizen-accounts | API ✅ existing `test_citizen_accounts.py`, `test_x82_otp.py` (expiry, attempts, resend, neutral answers) · E2E ✅ auth-citizen, citizen-accounts · exploratory: not run |
| W03 | RBAC: every built-in role | ✅ | ◐ rbac.spec | ◐ menus of 9 roles | T2 | apps/iam/tests; e2e rbac | API ✅ `test_x18_rbac_matrix.py`: 371 GET routes × 24 roles + citizen + anonymous: 0 leaks, 0 server errors after B-007 (`RBAC_MATRIX.md`) · UI menu per role: not run · object-level (citizen A/B, zone, maker): T4/T5 · exploratory: not run |
| W04 | Custom roles: create, edit, narrow and widen permissions, zone limits, delete; a user with two roles | ✅ | ✅ | — | T2 | e2e rbac-custom-role | API ✅ `test_x18_custom_roles.py` (create, narrow, widen, two roles, delete, a clerk refused; change felt in the same session) + `finance/tests/test_x18_two_person.py` (refund asker ≠ decider ≠ payer) · inspect ≠ countersign: existing `test_w62.py` · fee-change second approver: not found in code (G-006) · E2E: not run · exploratory: not run |
| W05 | Notifications: every event in the notification catalogue | ✅ | ✅ | — | T5 | apps/notify/tests; e2e notifications | API ✅ existing `notify` suite (catalogue completeness in bn and en, SMS text and length, retries, switched-off events) inside 1,561 passed · E2E ✅ notifications, channels · SMS log row and e-mail wording by eye: not checked |
| W06 | Committee set-up, membership, voting, chair decision, minutes PDF | ✅ | ✅ | ◐ chair pages | T3 | apps/licensing/tests; e2e licensing | API ✅ existing `test_x34_committees.py` (quorum, one vote each and changeable, only sitting members, only the chair decides, remarks rules, minutes, one active committee per purpose, seats) · E2E ✅ licensing (after B-006, B-008) · exploratory: not run |
| W07 | Manufacturer licence: apply → document vote → factory visit → decision → fee → licence | ✅ | ✅ | — | T3 | apps/manufacturing/tests; e2e manufacturer | API ✅ existing `test_x34_committees.py`, `test_licences.py` · E2E ◐ licensing ✅; `manufacturer.spec.ts` skips itself while any manufacturer or model committee is active (always true on a seeded DB): not run (G-008) · return/resubmit and expiry blocking chassis: existing tests, not re-checked here |
| W08 | Model licence and quota: model approval, quota, quota increase request | ✅ | ✅ | — | T3 | apps/manufacturing/tests | API ✅ existing `test_x54_chassis.py`, `test_x16_policy.py` (quota on and off) · E2E not run · quota increase request: not re-checked |
| W09 | Chassis: entry one by one and by CSV import, components, chip writing (X13), sale record, sale code to the buyer | ✅ | ✅ | — | T3 | apps/fleet/tests, apps/tags/tests; e2e chassis-chip | API ✅ existing `test_chassis.py` (errors by row, duplicates in file and against the database, rollback, template) + new Bangla-digit test (B-009) · E2E ✅ chassis-chip, chassis-protection |
| W10 | Chassis protection (X16): every switch on and off, "turn all off", unknown chassis allowed and not allowed, the flag through verification, inspection and approval, the add-to-master decision | ✅ | ✅ | — | T3 | apps/fleet/tests; e2e chassis-protection, chassis-switches | API ✅ `test_x18_chassis_matrix.py`: all 256 combinations of the eight switches × five held states (blocked, used, unapproved, frozen, reserved) with and without the sale code, plus old freezes (262 tests) + existing X16 tests (unknown chassis, flag through review, add-to-master, neutral messages) · E2E ✅ chassis-switches, chassis-protection · citizen message timing: not measured (T6) |
| W11 | E-rickshaw registration online, from sign-up to collection: form, NID check, documents, application fee, verification (pass and return), fitness fee, inspection booking, police inspection with chip and plate check (X13), countersign by a second officer, approval, registration fee, card, Blue Book and plate printed (owner photo present, X17), collection | ✅ | ✅ | ◐ inspection, countersign | T4 | apps/workflow/tests; e2e workflows/, citizen-apply, fitness | API ✅ existing workflow, compliance and finance suites (1,348 passed with person/police) · E2E ✅ citizen-apply, approvals, billing, fitness, workflows (homepage-to-application, registration-services) · states cannot be skipped: existing `test_w71`, engine tests; not re-derived here · documents and QR: not inspected by eye · exploratory: not run |
| W12 | Counter registration: NID lookup (known and new person), scan, desk payment, receipt, day close, then the same queue as online | ✅ | ✅ | ◐ counter pages | T4 | apps/workflow/tests, apps/finance/tests; e2e counter-payments, channels | API ✅ existing `finance/tests/test_x23_counter.py` and workflow counter tests · E2E ✅ forms, counter-payments, approvals (counter application) · counter operator cannot approve and day-close totals: existing tests, not re-checked · exploratory: not run |
| W13 | NID: verified, not found, data mismatch, per-NID limit in "refuse" and "flag" modes | ✅ | ✅ | — | T4 | apps/person/tests; e2e person | DB ✅ 179 persons: columns `nid_encrypted`, `nid_hash`, `nid_last4` only; no stored value holds a plain NID · logs ✅ 0 of 3,073 backend lines, 0 worker, 0 nginx lines hold any of the 179 real NIDs; 0 audit rows hold one · API ✅ existing `person/tests/test_nid_check.py`, `test_api.py`, `core/tests/test_pii.py` · per-NID limit refuse/flag: existing X26 tests · E2E ✅ citizen-apply |
| W14 | Payments: online mock success, failure, cancel, duplicate callback, late callback, amount tampering; counter payment; refund with a second approver; reconciliation; Mushak 6.3; receipts and their public QR check | ✅ | ✅ | ◐ finance pages only | T4 | apps/finance/tests; e2e payments, billing, receipt-page | API ✅ existing `finance/tests/test_payments.py`, `test_finance_ops.py`, `test_x23_counter.py`, `test_x14_refund_vat.py` + new refund two-person test (T2) · E2E ✅ payments, counter-payments, receipt-page, billing · tamper/duplicate/late callback: existing tests, not re-derived · Mushak 6.3 and reconciliation: existing tests |
| W15 | Police fitness: slot set-up, booking and re-booking, checklist templates, inspection pass and fail, re-inspection, countersign, the same officer cannot countersign | ✅ | ✅ | ◐ one inspection | T4 | apps/compliance/tests, apps/police/tests; e2e fitness | API ✅ existing `compliance/tests/test_w62.py` (same officer cannot countersign), police and fitness suites · E2E ✅ fitness, fitness-renewal (run with `COUNTERSIGN_SAME_OFFICER_ALLOWED` ON, as the README requires; the OFF case is the API test) · `DEMO_ANY_INSPECTION_DATE` off: production-settings check is T8 |
| W16 | Approvals and appeals: approve, reject with letter, appeal, appeal decision | ✅ | ✅ | ◐ one approval | T4 | apps/workflow/tests; e2e approvals, appeals | API ✅ existing approvals and appeals tests · E2E ✅ approvals, appeals · reasons required: existing tests |
| W17 | After registration: renewal, ownership transfer, duplicate plate (old tag revoked, X13), cancellation | ✅ | ✅ | — | T5 | apps/workflow/tests; e2e fitness-renewal | API ✅ existing workflow, tags and finance suites · E2E ✅ workflows/registration-services (transfer, duplicate plate, renewal), fitness-renewal · cancellation: existing tests only |
| W18 | Driving licence: learner fee, permit, written, oral and practical marks, fail and retake, licence with QR | ✅ | ✅ | ◐ examiner pages | T5 | apps/driving/tests; e2e driving-exam | API ✅ existing `driving` suite (pass marks from settings, retake) · E2E ✅ driving-exam · examiner cannot approve a licence: existing permission tests |
| W19 | Garage and charging licence: apply, verify, site visit checklist, decision, fee, licence, shown on the map | ✅ | ✅ | ◐ inspector pages | T5 | apps/garage/tests; e2e garage | API ✅ existing `garage` suite · E2E ✅ garage, map |
| W20 | Enforcement: case from a QR scan and from a plate search, accident record, fine invoice, SMS to the owner, payment settles the case, speedometer records | ✅ | ✅ | — | T5 | apps/enforcement/tests; e2e enforcement-qr, accident | API ✅ existing `enforcement` suite · E2E ✅ enforcement-qr, accident · case officer sees only their zone: existing tests; zone scoping by role is in T6 |
| W21 | Smart plates and chips (X13) with the tag simulator: SUN message verified, replay refused, counter rollback refused, tamper status, three-way check mismatch raises a case, UHF checkpoint read | ✅ | ✅ | — | T5 | apps/tags/tests; e2e tag-readers | API ✅ existing `tags` suite (SUN verification, replay, rollback, tamper, three-way mismatch, UHF) · E2E ✅ tag-readers, chassis-chip · keys never in logs/API: existing leak tests, not re-run by me |
| W22 | Assistant (X14): citizen own-data answers, the red-team set, officer lookups with permission and zone | ✅ | ✅ | ◐ one question | T5 | apps/assistant/tests; e2e assistant | API ✅ existing `assistant` suite (own data, red-team set, identical answers) · E2E ✅ assistant |
| W23 | Dashboards, zone dashboard, map, reports: figures match the seeded data exactly; every report exports to Excel and PDF | ✅ | ✅ | ◐ pages opened | T5 | apps/reports/tests, apps/geo/tests; e2e dashboard, map, reports | API ✅ existing `reports` suite · E2E ✅ dashboard, reports, map · figures against the seed by hand and Excel/PDF export of every report: not checked |
| W24 | Audit log, login events, SMS log | ◐ | ✅ | — | T1 | apps/core/tests, apps/notify/tests; e2e files-audit | API ◐ audit rows of W01 (users) only; W03–W23 in their stages · E2E ✅ files-audit · SMS log: not checked |
| W25 | Master settings: every setting saves, versions, audits and takes effect; the appearance editor and the three UI styles (X12), with contrast validation | ✅ | ✅ | — | T1 | apps/core/tests; e2e settings, appearance-editor, ui-style | API ✅ `test_x18_settings_sweep.py` (each of 331 cases: saves, takes effect, versioned, audited, wrong kind refused, clerk refused) · E2E ✅ settings, appearance-editor, ui-style · exploratory: not run |
| W26 | Homepage and public pages: services, fees, notices, FAQ, contact, sign-in choice, public QR and receipt verification | ✅ | ✅ | ◐ homepage | T1 | apps/homepage/tests; e2e homepage, homepage-editor | API ✅ existing `test_x108_api.py` · E2E ✅ homepage, homepage-editor · public QR and receipt check: not run here (T5) · exploratory: not run |
| W27 | Every generated PDF: Form-1, card, Blue Book, plate form, receipts, licences, permits, certificates, letters, minutes | ✅ fonts | ◐ card photo | ◐ 14 documents looked at | T5 | PDF tests in several apps; e2e print-style, card-photo | FONTS ✅ new `core/tests/test_x18_pdf_fonts.py`: all 22 PDF templates get a bundled Bangla font that exists; the font covers Bangla digits, ৳ and ।; mixed Latin and Bangla text embeds only Noto fonts and reads back whole · plate font: existing `test_x14_form3_font.py` · card photo: E2E card-photo ✅ · QR resolves, page size, photo present for every document and the look of each page: not checked (needs eyes: HUMAN_CHECKLIST) |
| W28 | Bangla and English on every page | ✅ | ✅ | ◐ officer menu in both | T1 | frontend locale tests; e2e shell | FE ✅ `localeParity.test.ts` (same keys in bn and en, none empty, 500+ literal keys exist) · E2E ✅ shell · Bangla digits and layout: T7 (§4.8) · exploratory: not run |

## Business rules (`docs/BUSINESS_RULES.md`)

| Section | Workflows | Tests that fail if the rule is removed | Status |
| --- | --- | --- | --- |
| 1. Gazette → system map | all | — | not checked |
| 2. Regulatory rule seed (`core_regulatory_rule`) | W14, W25 | — | not checked |
| 3. Fee seed (`finance_fee_type`, Schedule II) | W14 | — | not checked |
| 4. State machines | — | — | not checked |
| 4.1 Application (old flow; **superseded by W §11 from W5.1**) | superseded | — | not checked |
| 4.2 Registration | W11, W17 | — | not checked |
| 4.3 Annual cycle | W17 | — | not checked |
| 4.4 Invoice / payment | W14 | — | not checked |
| 4.5 Fitness certificate | W15 | — | not checked |
| 5. Legal eligibility to operate (single definition) | W11, W20 | — | not checked |
| 6a. Registering without a NID | W12, W13 | — | not checked |
| 6. Per-NID limit (Rule 4(8)) | W13 | — | not checked |
| 6b. Per-NID limits of the licences (X2.6) | W13 | — | not checked |
| 7. Number plate (Schedule III) | W11, W17 | — | not checked |
| 8. Questions the system must answer (KPI definitions) | W23 | — | not checked |
| 9. Other rules | all | — | not checked |
| 10. Revision R rules (design; each applies from the sub-phase that builds it) | history | — | not checked |
| Licence plate print (R5.2, R-D15, R-D27b, ADR-R-022) | W17, W27 | — | not checked |
| Registration card print (R5.3, R-D15, R-D19, R-D24, R-D27b) | W27 | — | not checked |
| Photos and signatures: normalised when attached, read safely when printed (X17, ADR-X117) | W27 | — | not checked |
| 11. Revision W rules (current; each applies from the sub-phase that builds it) | W11–W17 | — | not checked |
| 6c. Licences (X3.1, ADR-X31) | W07, W18, W19 | — | not checked |
| 6d. Licence applications (X3.2, ADR-X32) | W07 | — | not checked |
| 6d-1. Manufacturer licence application (X5.1, ADR-X41) | W07 | — | not checked |
| 6d-2. Manufacturer: committee, visit and issue (X5.2, ADR-X42) | W06, W07 | — | not checked |
| 6d-3. Company renewal, further models, larger quota (X5.3, ADR-X43) | W08 | — | not checked |
| 6d-4. Chassis protection (X5.4, ADR-X44) | W10 | — | not checked |
| 6d-4a. The switches (X16, ADR-X118) | W10 | — | not checked |
| 6d-5. Manufacturer reports (X5.5, ADR-X46) | W23 | — | not checked |
| 6d-6. Driving licence: the learner permit (X6.1, ADR-X51, ADR-X52) | W18 | — | not checked |
| 6d-7. Driving licence: the exam (X6.2, ADR-X53) | W18 | — | not checked |
| 6d-8. Driving licence: the issue and the lifecycle (X6.3, ADR-X54) | W18 | — | not checked |
| 6d-9. Garage and charging point licence: the application and the verification (X7.1, ADR-X56) | W19 | — | not checked |
| 6d-10. Garage and charging point licence: the visit, the decision and the licences (X7.2, ADR-X58) | W19 | — | not checked |
| 6d-11. The garage licences in the registration and on the map (X7.3, ADR-X59) | W11, W19 | — | not checked |
| 6d-12. Text messages and the one-time code (X8.2, ADR-X64, ADR-X65, ADR-X66) | W02, W05 | — | not checked |
| 6e. Appointments and scored checklists (X3.3, ADR-X33) | W15, W18, W19 | — | not checked |
| 6f. Licence committees (X3.4, ADR-X34) | W06 | — | not checked |
| 6g. Smart plates and chassis chips (X13, ADR-X111 to ADR-X116) | W09, W21 | — | not checked |
| Manufacturers, garages and charging stations, driver licences — as built (30 Nov 2026) | W07, W19 | — | not checked |
| Manufacturers and chassis (W4.1, W4.2: built, audited) | W09 | — | not checked |
| Garages and charging stations (W9.1: partly built) | W19 | — | not checked |
| Driver licence (W9.2: server only) — **RETIRED for new work in X6.3 (ADR-X54)** | W18 (retired path) | — | not checked |
| Citizen account management (X9.3) | W02 | — | not checked |
| What the citizen does next (X9.4, ADR-X79) | W11 | — | not checked |

T7 additions: W06 partial collection → `workflow/tests/test_w72.py`; W22 clock restart → `test_appeals.py`, `test_w7_audit.py`; W11 reports on `legal_due_on` → `reports/tests/test_x81_licence_applications.py`; W28 CSP → `core/tests/test_x18_csp.py`; W24 Bangla SMS → `notify/tests/test_x82_event_sms.py`; accessibility and browsers → `e2e/a11y.spec.ts`, `e2e/browsers.spec.ts`; midnight → `workflow/tests/test_x18_midnight.py`; races → `workflow/tests/test_x18_concurrency.py`.
