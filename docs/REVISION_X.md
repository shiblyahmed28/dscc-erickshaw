# Revision X — stabilisation, three licensing modules and agreed changes (30 Nov 2026)

This file is the **source of truth** for every X prompt (`docs/prompts/X*.md`). Where it conflicts with `docs/REVISION_W.md`, older docs or older prompts, **this file wins**. Revision W stays valid for everything this file does not change.

Facts about the code as it stood on 30 Nov 2026: `docs/reports/DISCOVERY-1-state.md` (state and quality) and `docs/reports/DISCOVERY-2-code.md` (how the code works, with file:line). Re-check a line number before you rely on it.

Everything is a demonstration. All transactional data is demo data.

## 1. What Revision X does

1. **Stabilise** what W8–W11 left open (security holes S1–S3, garage integrity, enforcement money, loose ends) and close W8 and W11.
2. **Agreed changes:** no masking anywhere, driver optional, counter payments, Blue Book in Bangla, no manual chassis or garage entry, city identity, per-NID limits checked across city corporations.
3. **Shared licensing engine:** one licence record, fee-first licence applications, DSCC appointments, scored checklists, committees, modules in the menu and settings.
4. **Modules:** Traffic enforcement (replaces W10.1, W10.2), Manufacturer licence and model approval, Driving licence (replaces W9.2), Garage and charging licence (replaces W9.1).
5. **Reports, notification defaults, end-to-end check, starter data, manuals.**

**Superseded and not to be built:** W9.1, W9.2, W10.1, W10.2 (replaced by X4, X6, X7); W12.1 and W12.2 (replaced by X9.2 starter data and the later phase D, realistic sample data). All P and R prompts are deleted in X0.3 (built or superseded; the reasons are recorded in `TODO.md` and `STATUS.md`).

## 2. Ways of working

- **One branch, `puku`.** (The human's decision of 2026-12-03, ADR-X45: `puku` replaces `master` as the single working branch; the rule of one branch is unchanged.) `kilocode` is merged and deleted in X0.1. Push `puku` and tags to GitHub after every sub-phase.
- **Two Claude accounts, one repository, never at the same time.** The repository is the only shared memory:
  - `CONTEXT_CLAUDE.md` (root): a short **system map** kept current, and a **handoff log** (newest first, one entry per session).
  - `/handoff` at the end of every session (writes the entry, updates STATUS and TODO, commits, pushes). `/catchup` at the start of a session.
  - Account **A** builds. Account **B** runs the independent reviews of ★ sub-phases and the phase audits.
- **Read order in every session:** `CONTEXT_CLAUDE.md` → `STATUS.md` → the current part of `TODO.md` → this file → the prompt.
- **Models:** ★ sub-phases on Opus, the rest on Sonnet (`docs/prompts/X_PLAYBOOK.md` Part C).
- No GitHub Actions, no server hardening (demonstration).

## 3. Rules that change

| Rule | Revision X |
| --- | --- |
| Masking | **None anywhere.** NID, mobile, email and address are shown in full on every staff screen, PDF (Blue Book, card, Form-1, receipts, Mushak), report, export and in the audit log. The "reveal NID" flow and the `person.view_full_nid` / `person.view_mobile` permissions are removed. No exceptions: this includes the public receipt page and the NID a citizen typed for a new driver (ADR-X12). |
| What stays hidden | Secrets only: passwords, one-time codes, login and API tokens, encryption keys. NIDs stay **encrypted at rest** (encrypted + hash) and never go into URLs or cache keys. |
| Citizens | See only their own records (access control, not masking). Refusals to citizens stay **neutral**: never reveal whether a person, chassis or record exists, or its status. |
| Sample data | Invented but realistic: NIDs of 10, 13 or 17 digits (no 999 prefix), Bangla names, `01XXXXXXXXX` mobiles, real-looking addresses. Never real people. |
| Values | Every fee, limit, quota, validity, pass mark, deadline and time window comes from master settings, the fee table or regulatory rules. Never hard-coded. |
| Master settings | Only administrators (super admin, DSCC admin for DSCC settings, police admin for Police settings) can open or change them. |
| Permissions | Every page and action is a permission in `iam/registry.py`, so administrators can build custom roles on the Roles page. |
| City | "Dhaka South" means DSCC. City name, code, logo and address are settings (X2.5) so another city corporation can deploy the same software. |
| Precedence | This file → `REVISION_W.md` → older docs. |

## 4. Modules

Officer menu groups, settings tabs and permissions are organised by module (X3.5). New modules get their own Django apps; existing working code is not moved.

| Module | Officer menu group | Code |
| --- | --- | --- |
| E-rickshaw registration | Registration | existing `workflow`, `fleet`, `person` |
| Police fitness | Police fitness | existing `police`, `compliance` |
| Traffic enforcement | Traffic enforcement | existing `enforcement` |
| Manufacturer licence and model approval | Manufacturer | new `manufacturing` (+ existing `fleet` chassis) |
| Driving licence | Driving licence | new `driving` |
| Garage and charging licence | Garage and charging | new `garages` (+ existing `geo` places) |
| Shared licensing engine | (used by the three above) | new `licensing` (licences, appointments, checklists, committees) |
| Finance | Finance | existing `finance` |
| Reports | Reports | existing `reports` |
| Administration | Administration | existing `iam`, `core`, `notify` |

## 5. Fees (all configurable in master settings; payee DSCC unless stated)

| Code | What | Default amount (BDT) | VAT default |
| --- | --- | --- | --- |
| `MFR_APP` | Manufacturer licence application (unlocks the form) | 5,000 | off |
| `MFR_LIC` | Manufacturer licence | 50,000 | on |
| `MFR_RENEW` | Manufacturer licence yearly renewal | 25,000 | on |
| `MODEL_APP` | Approval of an additional model (or a quota increase) | 5,000 | off |
| `DL_LEARNER` | Driving licence: learner permit | 100 | off |
| `DL_LIC` | Driving licence | 2,000 | on |
| `DL_RENEW` | Driving licence renewal | 1,000 | on |
| `GAR_APP` | Garage / charging licence application (unlocks the form) | 500 | off |
| `GAR_LIC` | Garage licence | 10,000 | on |
| `GAR_RENEW` | Garage licence yearly renewal | 5,000 | on |
| `CHG_LIC` | Charging point licence | 10,000 | on |
| `CHG_RENEW` | Charging point licence yearly renewal | 5,000 | on |
| `FINE` | Traffic fine: amount per offence type (Police settings) | per offence | per fee row |

Existing fees are unchanged. Payment is **mock** for now (all channels). One invoice has one payee.

## 6. Per-NID limits (master settings, group "NID limits")

| Kind | Default | Mode | Counts |
| --- | --- | --- | --- |
| E-rickshaws | 5 (Gazette Rule 4(8)) | existing `MAX_REG_PER_NID` (WARN or BLOCK) | live registrations + in-progress NEW and REGULARISE applications + other cities |
| Driving licence | 1 | BLOCK | active licence or open application + other cities |
| Garage licence | 1 | BLOCK | same |
| Charging point licence | 1 | BLOCK | same |
| Manufacturer licence | 1 (one company licence; models sit under it) | BLOCK | same |

Only NEW and REGULARISE applications count toward the e-rickshaw limit (an allowlist, X1.1). **National hub (mock):** each deployment reports counts per NID hash and kind to a hub that runs inside the mock NID service; the hash uses a national pepper shared by all cities, so the same NID gives the same hash everywhere. Only hashes and counts are exchanged, never names (X2.6).

## 7. Licences and numbers

| Kind | Holder | Validity (setting) | Default number pattern (setting) |
| --- | --- | --- | --- |
| `MANUFACTURER` | manufacturer company (organisation) and its applicant person | 12 months | `{CITY}-MFL-{YYYY}-{SEQ:5}` |
| `MODEL` | one model of a manufacturer, with a quota | follows the company licence; closes when the quota is used | `{CITY}-MDL-{YYYY}-{SEQ:5}` |
| `LEARNER` | person | 90 days | `{CITY}-LRN-{YYYY}-{SEQ:6}` |
| `DRIVING` | person (driver) | 5 years | `{CITY}-DL-{YYYY}-{SEQ:6}` → `DSCC-DL-2026-000123` |
| `GARAGE` | person (owner) and the garage | 12 months | `{CITY}-GRL-{YYYY}-{SEQ:5}` |
| `CHARGING` | person (owner) and the charging point | 12 months | `{CITY}-CPL-{YYYY}-{SEQ:5}` |

`{CITY}` is the city code setting (default `DSCC`). Every licence has a PDF (Bangla labels) with a QR; the QR resolves to the licence profile after staff login (same rule as plates). The driving licence states: "এটি বিআরটিএ ড্রাইভিং লাইসেন্স নয়". The learner permit states that it is for learning only and does not permit driving on the road.

## 8. Module workflows

### 8.1 Manufacturer licence and model approval (Gazette Rules 16–17)

1. A person signs up on the citizen portal and chooses **Manufacturer licence**.
2. Pays `MFR_APP`; only then the form opens.
3. Enters company details, documents and **one model** with full specification, including the speedometer (maker, model, BUET approval) chosen from the **BUET-approved speedometer list** (admin master). Submits.
4. **Committee document round:** members vote APPROVE / REJECT / RETURN with remarks; the chairman decides; RETURN sends it back for information.
5. **Factory visit:** the member-secretary sets the date; the committee runs the factory checklist and the model test checklist (brakes, lights, horn ≤ `CHASSIS_MAX_HORN_DB`, speed ≤ `CHASSIS_MAX_SPEED_LIMITER_KMH`, speedometer reading within ±`SPEEDOMETER_TOLERANCE_PERCENT` (10) at 15 and 25 km/h, dimensions against the specification, battery mounting, quality control, battery take-back arrangement).
6. **Post-visit vote** and the **chairman's decision**; on approval the chairman sets the quota (number of e-rickshaws) for the model.
7. Applicant pays `MFR_LIC`.
8. An authorised DSCC officer issues the licence (setting `MFR_ISSUE_STEP_ENABLED`, on).
9. The system creates the Manufacturer organisation, the `MANUFACTURER` and `MODEL` licences, the approved model, and a `manufacturer_admin` officer-portal login with the applicant's email (set-password email, TOTP).
10. Yearly renewal (`MFR_RENEW`). More models or a quota increase: `MODEL_APPROVAL` application from the manufacturer portal (`MODEL_APP`, committee round, model test; factory visit by setting). A model licence closes when its quota is used.
11. Chassis: added in batches only within the model quota and a valid licence → DSCC verification → CRO approval (W4 flow kept).

**Committee:** admin forms committees (members, chairman, member-secretary; admin assigns the member-secretary). Members are users of the new **Committee** organisation (LGD, BUET, District Administration representatives) or of DSCC or Police. Every vote and remark is recorded; the decision minutes are a PDF. Quorum is a setting.

### 8.2 Chassis protection

1. Chassis only within the model's quota, while the manufacturer and model licences are valid.
2. Each chassis carries motor, controller, battery and speedometer serials and a photo of the stamped chassis plate. The police inspector matches them at the fitness inspection.
3. At sale the manufacturer records the buyer's NID or generates a one-time **sale code** printed on the sale invoice PDF (only hashes are stored).
4. Citizen Form-1: the citizen types the chassis number and the sale code (or is the buyer NID). The system accepts or refuses **silently**: it never says whether the chassis exists, is approved, sold or registered. Repeated failures freeze the chassis (`CHASSIS_FAILED_ATTEMPTS_FREEZE`, 5) and alert DSCC and Police.
5. Officers see the full chassis status and sale record. A duplicate chassis or motor number at registration freezes the chassis. A registered chassis can never be used again.
6. No manual chassis entry and no manual garage creation anywhere (X2.2).

### 8.3 Driving licence (DSCC e-rickshaw driver licence, not BRTA)

1. Online (citizen) or at the DSCC counter. One per NID.
2. Personal details and documents (photo, NID, medical certificate mandatory; education and training certificate by setting). Minimum age `DL_MIN_AGE` (18).
3. Pays `DL_LEARNER`.
4. **DSCC verification** (mock NID check, documents) → learner permit PDF (learning only).
5. **Examiner** sets the exam time from the exam-centre slots; the applicant is notified on every channel.
6. Exam: written, oral and practical scores; pass mark `DL_EXAM_PASS_PERCENT` (60) per part. Retake after `DL_RETAKE_WAIT_DAYS` (7), at most `DL_MAX_ATTEMPTS` (3), within the learner permit's validity, no new learner fee.
7. Pass → pays `DL_LIC` → **issuing officer** approves or disapproves → licence PDF with QR → added to the driver profile (created if missing).
8. Renewal (`DL_RENEW`, no retest), suspension, cancellation, expiry job. Police scan the licence QR to file a case; the driver pays that fine.
9. The driver identity card is retired for new work; old cards stay readable. Setting `DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT` (off) can later require a valid licence when a driver is assigned to a vehicle.

### 8.4 Garage and charging point licence (Gazette Rule 11)

1. One application with **garage** and/or **charging point** ticked. Pays `GAR_APP`; the form opens.
2. Premises on the map, ward, ownership or rent deed, trade licence, capacity, chargers and power, legal electricity connection (Rule 11(7)), solar and net metering (Rule 11(5)), Government approval for a charging station (Rule 11(6)), fire safety, battery storage and disposal (Rules 14–15), photos.
3. **DSCC verification** → **garage inspector** sets the visit date → site checklist with photos and findings → **CRO** approves, returns or rejects.
4. Pays `GAR_LIC` (and `CHG_LIC`) → separate garage and charging licences with QR → the garage appears in e-rickshaw applications.
5. Yearly renewal. Expiry hides the garage from new applications and flags its vehicles. Capacity block on (`GARAGE_BLOCK_AT_CAPACITY` true).

### 8.5 Traffic enforcement

- Cases filed from a QR scan (plate or driving licence), a profile or search. Offence types and fines are a Police master (Rule 19).
- **Vehicle case:** the current owner is notified and pays. **Driving-licence case:** the driver pays.
- Citizens see their cases and fines and pay in the portal. Payment settles the case; a reversed payment re-opens it.
- All cases and fines are recorded on profiles and in the Blue Book. Setting `ENF_UNPAID_FINE_BLOCKS_SERVICES` (off) can block renewals and services while a fine is unpaid.

### 8.6 E-rickshaw registration changes

- Driver optional (online and counter). Blue Book and card show "চালক নেই".
- The counter operator takes every payment from the application screen.
- Only licensed, not-full garages can be chosen.
- Blue Book: Bangla field names and Bangla values (Bangla digits); English only for values stored in English. It shows cases and fines and is regenerated after every change.

## 9. Notifications

Every event: **in-app + email + push** (push stays pending until the mobile app). **SMS** only for these key events:

- appointment or exam time set or changed
- exam result
- application returned, approved or rejected
- licence issued
- fee due and overdue
- case filed and fine due
- licence, registration or fitness expiry reminders
- handover code

SMS texts are short Bangla, with **no payment links** ("পোর্টালে লগইন করে পরিশোধ করুন"). The real Bulk SMS provider comes later (phase I2).

## 10. Roles and organisations (defaults; administrators can change them)

| Organisation | New default roles |
| --- | --- |
| Committee (new organisation kind) | `committee_member`, `committee_chair` |
| DSCC | `licence_verification_officer`, `dl_examiner`, `dl_issuing_officer`, `garage_inspector`, `licence_issuer` |
| Police | (existing) `case_officer` files cases |

The CRO approves garage licences. Committee membership (member, chairman, member-secretary) is set per committee by the administrator.

## 11. Order

X0.1 → X0.2 → X0.3 → X1.1 → X1.2 → X1.3 → X1.4 → X1.5 → X2.1 → X2.2 → X2.3 → X2.4 → X2.5 → X2.6 → X3.1 → X3.2 → X3.3 → X3.4 → X3.5 → X4.1 → X4.2 → X5.1 → X5.2 → X5.3 → X5.4 → X5.5 → X6.1 → X6.2 → X6.3 → X7.1 → X7.2 → X7.3 → X8.1 → X8.2 → X9.1 → X9.2.

After tag `revision-X` (added 2026-12-08): **X10.1 → X10.2 → X10.3 → X10.4 → X10.5 → X10.6 → X10.7** (Phase X10: roles and permissions, ports, full audit, demo data, rule-based chatbot, VM deployment guide, real SMS test), then the optional **X10.8** (homepage redesign) and **X11** (final review). Prompts: `docs/prompts/X10.*.md`, `X11-final-review.md`. The mobile app (Phase M, `mobileapp/`) takes turns with them on `master`; see `TODO.md`.

**Order of the remaining work (added 2026-12-10, the human; `docs/prompts/NEXT_ORDER.md`):** X10.7 → close X10 → **X14** (assistant limits) → **X12.1 … X12.7** (three switchable UI styles and the Appearance editor) → **X13.1 … X13.5** (smart plates and chassis chips) → optional **X10.8** (now after X12) → optional **X15.1 … X15.3** (local AI for officers) → optional **X11** (last, covering all of them). The mobile app gains **M7.1** (NFC tap), after X13.1–X13.3.

After Revision X:
- **M:** Flutter officer app
- **D:** realistic sample data seeded on `docker compose up`
- **C:** chatbot mockup (250 questions, Bangla and English)
- **I1:** domain and SSL
- **I2:** real Bulk SMS
- **R:** ride app for drivers, owners and passengers
