# Revision W — workflow redesign (25 Nov 2026)

> **Revision X (`docs/REVISION_X.md`) changes this file; where they differ, Revision X wins.**

DSCC changed the workflow after Phases 0–3, P4.1–P4.2 (part), P5.1–P5.3, P7.3 (part) and R0.1–R5.3 were built. This file is the **source of truth** for every W prompt (`docs/prompts/W*.md`). Where it conflicts with older docs (WORKPLAN, REVISION_R, BUSINESS_RULES, RBAC, DATABASE, older prompts), this file wins. W0.2 re-baselines the other docs.

Full design with diagrams: the Claude Doc "DSCC E-Rickshaw System — Redesign (Workflow W)". Inventory: `docs/reports/SYSTEM_INVENTORY.md`.

Everything is a demonstration. All transactional data is demo data: it is wiped in W0.1 and rebuilt through services in W12.1.

## 1. Stakeholders (organisations)

| Organisation | Roles (defaults, editable) | Receives money |
| --- | --- | --- |
| DSCC (system owner) | super admin (system), DSCC admin, data entry operator, verification officer, CRO, finance officer, collection desk, report viewer/auditor | form, registration, renewal and service fees |
| Bangladesh Police (Traffic) | police admin, inspector, countersigner, police operator, case officer, police viewer | nothing directly |
| Government treasury | payee only, no users | fitness fees, fines, VAT on them |
| Manufacturer (one organisation per company) | manufacturer admin, manufacturer user | nothing |
| Citizen / owner | implicit (own account, one per NID) | pays |

- Users are created by admins (no self-registration except citizens). Super admin comes from `.env` and is seeded by Docker Compose.
- Each organisation admin manages only its own users and its own master settings. Super admin can do everything.
- Every page, action, approval step and settings group is a permission. Who can act on any step is decided in Roles and permissions.
- Every change is logged (who, what, before/after, when).
- User profile shows the real rank/designation; roles decide access. Header box: name, role, designation/rank, zone or division, organisation.
- Police users see the DSCC branding plus `docs/images/police_logo.png` and "বাংলাদেশ পুলিশ (ট্রাফিক) / Bangladesh Police (Traffic)".
- Citizen portal and officer portal (DSCC, police, manufacturers) run on **two ports** from one `docker compose up`; more ports may be added later.

## 2. New registration workflow (automatic hand-offs)

| # | Step | Actor | Status after |
| --- | --- | --- | --- |
| 1 | Create account: email or mobile → OTP → password (username = email or mobile) | Citizen | — |
| 2 | Save basic details, **Buy Form** (BDT 100, VAT off by default, any channel) | Citizen | Draft → **Form Bought**, application number issued, receipt bn/en |
| 3 | Fill **Form-1** (Bangla input, chassis search, garage, uploads, signature) and submit; automatic checks; Form-1 PDF | Citizen | **Fitness Fee Due** |
| 4 | Pay fitness fee (1,000 + 15% VAT, payee Government treasury) | Citizen | **Fitness Fee Paid**; routed to the police division of the garage's ward |
| 5 | Book an inspection slot (or propose up to 3 dates when no slot fits); police confirm | Citizen / police | **Inspection Scheduled** |
| 6 | Inspection: comparison of manufacturer vs applicant data, documents, NID check, violation history, checklist, pass/fail | Police inspector | **Awaiting Countersign** or **Fitness Failed** |
| 7 | Countersign (role and same-officer/same-division rules in Police settings); Form-4 PDF; Form-1 regenerated with the certificate | Police countersigner | **Fitness Completed** → **Registration Fee Due** |
| 8 | Pay registration fee (REG_2P 8,000 / REG_4P 10,000 by the chassis seats, + VAT) | Citizen | **Registration Fee Paid**; 30-working-day clock starts |
| 9 | DSCC verification: documents and NID marked verified, garage may be changed; return or reject possible; straight-through setting (off) | Verification officer | **Under DSCC Verification** → **Awaiting Final Approval** |
| 10 | Final approval: approve, return or reject | CRO | **Registered** (issuance) or Returned / Rejected |
| 11 | Issuance: registration no., plate (template DSCC yellow or Gazette Form-3), registration card, Blue Book, QR — all free at first issue | System | **Ready for Collection** |
| 12 | Handover with OTP to the owner's email/SMS; delivered items logged | Collection desk | **Collected** |

- Return: back to the citizen, who corrects and resubmits to the step that returned it.
- Reject: letter within 7 working days, appeal within 10 working days, refund decided by the admin.
- Fitness fail: re-inspection only if Police settings allow (off by default; attempts and fee-again configurable).
- 30-working-day clock (Rule 4(3)) from registration-fee payment; warnings at 15, 7, 5 working days left; escalation by setting.
- Counter applications (data entry operator) follow the same flow; the citizen account is created/reused from the NID and mobile automatically (no OTP, a notification is sent).
- Counter / pay-order payments are marked paid by an operator of the organisation that receives the fee (DSCC operator for DSCC fees, police operator for fitness fees). Online payments mark themselves paid.
- Legacy paper forms (sold without numbers): permission `form.mark_legacy_paid` creates the application number with a required remark; flagged `FORM_FEE_OUTSIDE_SYSTEM`; reported.
- Citizen sees only their own submission (Form-1, Form-4, their uploads — configurable) and a step tracker with the next action. No officer names or internal remarks. Citizens cannot download the registration card or Blue Book (setting, off).
- **Request numbers:** every later request (fitness renewal, renewal fee, owner data change, vehicle/battery change, transfer, driver change, driver licence) gets its own number, linked to the original application; vehicle, owner and driver profiles list all application numbers.

## 3. Other flows

- **Fitness renewal:** before expiry the citizen is notified to pay the fitness fee, then books an inspection; same inspection and countersign; new Form-4. Validity from Police settings (default 12 months). Expired fitness = not legal to operate.
- **Renewal fee (DSCC):** yearly from year 2 (year 1 covered by the registration fee): RENEW_2P 4,000 / RENEW_4P 5,000 + VAT; reminders; dues and history on profiles; no print fees.
- **Services:** owner data change, vehicle data change (battery; never the chassis), ownership transfer, driver change. Fee per service in DSCC settings (default 500 + VAT). Flow: apply → pay → DSCC verification → done (no police, no CRO). New documents free or charged by setting (default free).
- **DSCC actions:** suspend or cancel a registration manually with a reason; notified by rules in the notification matrix.
- **Manufacturer chassis:** admin creates the manufacturer (licence no. + valid-to required) and its allowed seat capacities (2 and/or 4). Manufacturer users add models (seats 2 or 4) and chassis with all details (manual, Excel/CSV, images in a ZIP named by chassis no.) → **Submit**. DSCC officer notified → **Verified / Returned / Rejected** per row or per batch → automatically to the **CRO** (notified) → **Approve / Disapprove** (batch or single) → approved chassis become searchable in Form-1. Chassis only from manufacturers with a valid licence.
- **Chassis reuse:** a chassis reserved by an application or used by a registration can never be selected again.
- **Chassis misuse (future, keep in mind):** at sale, the manufacturer/dealer records the buyer's NID or prints a one-time claim code on the sale invoice; only that NID or code holder can select the chassis; a dispute flow lets the true buyer contest. Do not build now; keep the chassis model ready for a `sold_to_nid_hash` / `claim_code_hash` column.
- **Garages:** admin adds garages (owner, address, area/ward/zone, map pin, capacity, charging points, solar, approval no., photos). Only approved garages are listed. Operating zone = garage zone (Rule 9(2)); DSCC officer may change the garage chosen by the citizen. Setting: zone source for the plate = garage (default) or owner's address. Garage licensing by application comes later.
- **Driver licence management:** City Corporation driver licence with number and PDF; no fee now; which requirements are mandatory is set in DSCC settings (none mandatory by default). Driver profile shows every vehicle driven, cases and accidents.
- **Enforcement:** police case officers file cases (Rule 19 offences) on a vehicle, driver or owner, with evidence; fine per offence from Police settings (payee Government treasury); statuses Filed → Settled / Forwarded to court / Withdrawn. Accidents (Rule 18) reach DSCC automatically. Violation history on profiles. Web now, mobile app later (same API).

## 4. Payments

- Payees: DSCC, Government treasury (BIN/VAT details per payee; sample values now). Each fee type names its payee; an invoice has one payee.
- Channel buttons: bKash, EkPay, Janata Bank, Dhaka Bank, BRAC Bank, Mutual Trust Bank (MTB), Community Bank, Shimanto Bank, DBBL Nexus & Card, Over the counter, Pay order. All **mock** now; real adapters later (phase I).
- Receipts, invoices and Mushak-6.3 per payee (serial per payee per fiscal year), stored on the application and the profiles.
- Refunds decided by admin (police refunds disabled by default), reconciliation, counter day-close.
- VAT 15% (configurable; hidden when 0). FORM has no VAT by default.

## 5. Notifications

- Admin-only matrix: every event × recipient (applicant/owner, driver, role, organisation) × channel (SMS, email, in-app, mobile push), with bn/en templates.
- SMS in Bangla and short (English while testing), sender masked "DSCC". Adapters: SMS mock now (BulkSMSBD / SendMySMS later), email (Mailpit/Gmail/SMTP), push stored as pending until the mobile app exists.

## 6. Gazette forms as PDFs (look as in the Gazette, auto-filled)

- **Form-1** (Schedule I, application) — after submission; regenerated with the fitness certificate attached.
- **Form-3** (Schedule III, number plate sample) — plate template option "Gazette" (white text on the zone colour, `[City]-[Area code]-[Number]`, "E-RICKSHAW"); the DSCC yellow plate stays as the other template.
- **Form-4** (Schedule IV, fitness certificate) — certificate no., date, registration no. (blank until registration, then regenerated), chassis no., 5 checked items, fit-until date, inspector and countersigner signature/seal blocks.

## 7. Master settings split

- **DSCC (DSCC admin):** fees (form, registration, renewal, services), VAT flags, input language (Bangla only by default), registration-fee deadline/reminders/auto-cancel, straight-through (off), zone source, number format, plate template, card and rules text, signatory, form expiry (off), 30-day clock warnings and escalation, citizen visibility, service list, driver licence requirements, areas per ward, garages, notification matrix.
- **Police (police admin):** fitness fee, VAT and Government-treasury payee details, divisions and ward map, inspection places and slots, booking mode, task assignment (shared queue / least busy), escalation, countersign rules, fitness validity, re-inspection, checklist, offence types and fines, NID auto-check, citizen sees Form-4.
- **System (super admin):** organisations, ports/URLs, adapters on/off, retention, audit.

## 8. Future (planned, not built in W)

- **I — Real integrations:** domain, SSL, BulkSMSBD/SendMySMS, bKash merchant or EkPay, real email.
- **M — Flutter mobile app** for DSCC and police officers: QR scan → profiles, Blue Book, driver details, traffic cases (API from W10).
- **A — AI assistant** (old Phase 8, updated to the new data model).
- **G — Garage licensing** through the application engine.
- Optional: GPS (old P9.1–P9.2), DNCC sharing (old P9.3), chassis-misuse protection (§3).

## 9. Plan and order

W0.1 → W0.2 → W1.1 → W1.2 → W1.3 → W2.1 → W2.2 → W3.1 → W3.2 → W4.1 → W4.2 → W5.1 → W5.2 → W5.3 → W6.1 → W6.2 → W6.3 → W7.1 → W7.2 → W8.1 → W8.2 → W9.1 → W9.2 → W10.1 → W10.2 → W11.1 → W12.1 → W12.2 → Phase 7 (P7.1, P7.2, P7.3, P7.4) → future phases.

Superseded and not to be built: R6.1, R7.1, P4.3 (→ W3.2), P5.4 (→ W11.1), P5.5 (→ W12.1), P6.1–P6.3 (→ W10 + mobile app), P8.x (→ phase A), P9.x (optional).
