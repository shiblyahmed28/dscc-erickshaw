# BUSINESS_RULES.md

> **Revision X (`docs/REVISION_X.md`) wins over this file.** Agreed: no masking for staff; secrets stay hidden; NIDs stay encrypted at rest and out of URLs; invented, realistic sample data (ADR-X01, ADR-X02). Masking was removed from the code in X2.1.

Legal source: S.R.O. 384-Law/2026 (29 Oct 2026) as amended by S.R.O. 392-Law/2026 (1 Nov 2026). The Bangla text prevails. Every rule below names its source and the place it is implemented. Values marked **(config)** come from `core_regulatory_rule` or `finance_fee_type`; never hard-code them.

> **Revision W (2026-11-25) wins.** `docs/REVISION_W.md` redesigned the workflow and the fee timing. Where §3 "When charged", §4.1 and §6 below describe the old flow (form and registration fee paid with the application; the four-step internal chain; `AWAITING_PAYMENT`), read **§11 Revision W rules** instead. Rules marked "(superseded by W)" stay in the code until the W sub-phase named there replaces them.

## 1. Gazette → system map

| Rule | Requirement | System behaviour | Where |
| --- | --- | --- | --- |
| 3 | Number of e-rickshaws set per zone with Government approval | `geo_op_zone.quota`; approval blocked when quota full (NULL quota = no limit) | `workflow.services.approve`, P3.5 |
| 4(1) | Citizen, ≥ 18, not of unsound mind | Declaration checkbox; DOB → age ≥ `MIN_AGE` **(config, 18)** | Citizen form, P3.1 |
| 4(2) | Schedule I form + fee + NID copy + 2 photos + fee receipt + fitness certificate | Required documents per application type | P3.1 |
| 4(3) | Decide within 30 working days | `sla_due_on` = submitted + `DECISION_SLA_WD` **(30)** | `workflow.sla`, P3.2 |
| 4(4) | Unique registration no. with QR + number plate (Schedule III) | Issuance service | P3.4 |
| 4(5) as amended | Registration valid **12 years** | `valid_until` = valid_from + `REG_VALIDITY_YEARS` **(12)** − 1 day | P3.4 |
| 4(6) | Written rejection reasons within 7 working days | Rejection requires reason bn/en; letter PDF; deadline `REJECTION_NOTICE_WD` **(7)** | P3.5 |
| 4(7) | Appeal within 10 working days; decision final | Appeal window `APPEAL_WINDOW_WD` **(10)**; one appeal per decision | P3.5 |
| 4(8) | Max 5 registrations per NID across all City Corporations | `MAX_REG_PER_NID` **(limit 5, mode WARN \| BLOCK)** incl. declared other-CC count | P3.5 |
| 4(9) | No commercial operation in another City Corporation | Out-of-area scans flagged | P6.1 |
| 4(10) | No operation without registration/renewal | Eligibility (§5) | P5.1 |
| 4(11), Sch. IV | Fitness certificate per BUET standards, countersigned by Traffic Division | Gate FITNESS_COUNTERSIGNED | P3.3 |
| 4(13) | Existing vehicles may be approved after modification | Application type REGULARISE: the NEW chain, plus `vehicle_proof` (X1.4, ADR-X21; papers to be confirmed by DSCC) | P3.1, X1.4 |
| 4(14) | Insurance in phases | Optional `insurance_policy_no`; can become mandatory via rule `INSURANCE_REQUIRED` **(false)** | P2.2 |
| 5(2) | Economic life 12 years; then cancel registration and plate | `economic_life_end`; nightly job cancels | P4.1 |
| 5(3) | Speedometer/odometer | Checklist item | P3.3 |
| 6 | Defective/unregistered vehicles not on road | Defect inspection → fitness REVOKED → ineligible | P6.2 |
| 7 | Prohibited roads, footpath, left lane, no phone, no illegal overtaking | `geo_restricted_road`; violation rules | P1.3, P6.2 |
| 8 | 2 or 4 passengers; no goods; horn ≤ 40 dB; 15 km/h near schools etc. | capacity CHECK; checklist; slow areas; violations | P2.2, P3.3 |
| 9 | Zone-based routes; vehicle may not operate in another zone; zone colour | op zone on registration; plate colour; OUT_OF_ZONE scans | P3.4, P6.1 |
| 11 | Parking, approved charging points/garages | Garage, charging, parking registries; Blue Book includes garage/charging | P2.2, P3.4 |
| 14–15 | Battery disposal | (later) battery dealer/recycler registry | backlog |
| 18 | Accident reporting via police | Accident register | P6.3 |
| 19 | Offences | `ops_violation_rule` seed | P6.2 |
| Sch. II | Fees | `finance_fee_type` seed | P1.4 |
| Sch. III | Plate: white letters on zone colour; `[CC name]-[area code]-[number]` | Plate service + PDF | P3.4 |

## 2. Regulatory rule seed (`core_regulatory_rule`)

**Versioning policy (ADR-017):** a rule or fee is never edited once it is in effect. A change "from a date" closes the version in effect on that date and starts a new one, so history (and every decision made under it) stays intact. A version that started today cannot be replaced today; scheduled (future) versions can be edited or deleted; changing the past (back-dating) is for a super administrator with a reason. Every change records a Gazette/approval reference and a reason in the audit log.

| Code | Value | Source |
| --- | --- | --- |
| `MIN_AGE` | 18 | Rule 4(1), S.R.O. 392 |
| `MIN_DRIVER_AGE` | 18 | DSCC policy (driver eligibility; not in the Gazette) |
| `MAX_REG_PER_NID` | `{"limit": 5, "mode": "WARN"}` | Rule 4(8); mode = DSCC decision |
| `REG_VALIDITY_YEARS` | 5 until 2026-11-01 (original S.R.O. 384), then 12 from 2026-11-01 (S.R.O. 392): **two rows** with `effective_to`/`effective_from`, so a registration is checked against the rule in force on its `valid_from` | Rule 4(5) as amended |
| `ECONOMIC_LIFE_YEARS` | 12 | Rule 5(2) |
| `DECISION_SLA_WD` | 30 | Rule 4(3) |
| `REJECTION_NOTICE_WD` | 7 | Rule 4(6) |
| `APPEAL_WINDOW_WD` | 10 | Rule 4(7) |
| `MAX_SPEED_KMH` | 25 | Rule 2(d) |
| `SLOW_AREA_SPEED_KMH` | 15 | Rule 8(4) |
| `HORN_MAX_DB` | 40 | Rule 8(3) |
| `RENEWAL_REMINDER_DAYS` | `[60, 30, 7]` | DSCC |
| `RENEWAL_GRACE_DAYS` | 0 | DSCC decision pending |
| `OBSERVED_WINDOW_HOURS` | 2 | KPI definition |
| `ACTIVE_WINDOW_DAYS` | 7 | KPI definition |
| `INSURANCE_REQUIRED` | false | Rule 4(14) |
| `FITNESS_FEE_BEFORE_INSPECTION` | true | DSCC practice (P4.1) |
| `REFUND_WINDOW_DAYS_AFTER_PAYMENT` | 30 | DSCC decision pending (W3.2; P4.3 is superseded) |
| `REFUND_REQUIRES_TWO_PEOPLE` | true | internal control (W3.2) |
| `REFUNDABLE_FEE_CODES` | `["REG_2P","REG_4P","RENEW_2P","RENEW_4P"]` | DSCC decision pending (W3.2) |
| `NID_VERIFY_MODE` | `"manual"` | DSCC decision (optional EC check) |
| *(retired in W0.2)* | | `FIRST_ISSUE_PRINT_FEES`, `RENEWAL_INCLUDES_PRINT_FEES` and `SEAT_CAPACITY_DEFAULT` no longer exist: first plate, card and Blue Book are free, renewals carry no print fees, and seats must be given (2 or 4) |
| *(retired in X9.1 H.4 (2))* | | `FITNESS_VALIDITY_MONTHS` is **not** a regulatory rule: it is a **Police master setting** (`settings.police.fitness`, 12 months) and the certificate's validity is read from it. The dead rule-table copy is gone (ADR-W-015) |

## 3. Fee seed (`finance_fee_type`, Schedule II)

**When each fee is invoiced (P4.1):** the application stage (`FORM` + `REG_2P/4P` by capacity) on one invoice when the application waits for payment (online) or is submitted (counter; the receipt number records it paid until P4.2); a `FITNESS` invoice when an inspection starts (not for a re-inspection of the same application) and, with `FITNESS_FEE_BEFORE_INSPECTION` on, the inspection cannot be completed until it is paid; `RENEW_*` per cycle; `TRANSFER`, `DUP_*` and the three service fees when the request is filed and the fee is active (otherwise the flag `FEE_PENDING_DSCC` and no invoice; services since X1.5). A fee that is not active is never billed. Re-inspection fees are not charged again: a DSCC decision is open.

| Code | Amount (Tk) | When charged |
| --- | --- | --- |
| `FORM` | 100 | application form (DSCC notice, in effect from 2026-11-03) |
| `REG_2P` / `REG_4P` | 8,000 / 10,000 | once; **superseded by W (W7.1):** paid after the fitness certificate is countersigned, not with the application; refunds decided by the admin (W3.2) |
| `RENEW_2P` / `RENEW_4P` | 4,000 / 5,000 | each year from the 1st anniversary (cycles 2–12) |
| `FITNESS` | 1,000 | each inspection; paid before the inspection is completed when `FITNESS_FEE_BEFORE_INSPECTION` is on |
| `DUP_PLATE`, `DUP_BLUE_BOOK`, `LATE_RENEWAL` | DSCC decision | inactive until set |
| `TRANSFER` | 500 | ownership transfer (W8.1, billed to the new owner) |
| `OWNER_CHANGE`, `VEHICLE_CHANGE`, `DRIVER_CHANGE` | 500 each | services after registration (W8.1) |
| `FINE` | from the offence version | traffic fine: amount per offence in Police settings (X1.3); the fee row gives the payee and VAT flag |
| `PLATE_PRINT`, `CARD_PRINT` | 100 each | **R4.1, changed in W0.2:** charged only for a later reprint (R5.2/R5.3 gate); never on the registration or renewal invoice |
| `OWNER_INFO_CHANGE` | — | **Retired (X1.4)**: replaced by `OWNER_CHANGE`; kept only so old invoices stay readable |

**VAT and Tax (R4.1, ADR-R-008, ADR-R-018).** Every amount above is the fee *before* VAT. On each invoice line: `vat = round(base x vat_rate / 100)`, Tax = `round(base x rate / 100)` or `round(value x qty)` (fixed), `line total = base + vat + tax`, rounded half-up to whole taka. VAT is 15 % and Tax is 0 by default (no legal basis for a 15 % tax was found; DSCC finance must confirm); both are versioned from a date in Settings → VAT and Tax. Each fee type has `vat_applicable` / `tax_applicable` (default yes). The rates and labels used are copied onto every invoice line, so a later change never alters an issued invoice. A refund includes its share of VAT and Tax (`finance.tax.refund_breakdown`).

**Capacity from the chassis (2026-11-24, ADR-R-020; replaced by ADR-W-020: the seats are the passengers, 2 or 4, and the driver is not counted).** A chassis from the master is always selectable (unless reserved, used or blocked): the vehicle's passenger capacity is its seats minus the driver, any number from 1 up; there is no 2-or-4 restriction (DB constraint `fleet_vehicle_capacity_positive`, migration `fleet/0009`). The fee table keeps two bands: up to 2 passengers pay the `_2P` registration and renewal fees, more than 2 pay the `_4P` fees (`finance.invoices.registration_code` / `renewal_code`). Approved models still carry 2 or 4.

**Mushak-6.3 (R4.2, ADR-R-009).** When an invoice becomes fully paid and its `vat_total` is above 0, a Mushak-6.3 is issued in that same transaction with the next number of the fiscal year (1 July to 30 June, Dhaka time; the count restarts on 1 July): `৬.৩-২০২৬-২৭-০০০০০০১`. A rolled back payment gives its number back, so the sequence has no gaps. A document is never deleted; cancelling needs a reason and keeps the serial. The PDF shows the supplier BIN from Settings; until the BIN is entered it carries a "BIN pending" watermark and can be regenerated afterwards with the same serial and amounts. Invoices without VAT get no Mushak-6.3. **Per payee (W3.1):** the sequence runs per payee and fiscal year (DSCC `৬.৩-২০২৬-২৭-০০০০০০১`; the Government treasury `৬.৩-GOB_TREASURY-২০২৬-২৭-০০০০০০১`), the supplier printed is the payee, and the application form fee is not subject to VAT by default.

Registration and renewal fees are DSCC revenue (Sch. II note). Plate (QR) and Blue Book are free of charge.

## 4. State machines

### 4.1 Application (old flow; **superseded by W §11 from W5.1**)
```
DRAFT ──submit (form fee paid or COUNTER)──► SUBMITTED ──first task opened──► IN_REVIEW
IN_REVIEW ──return──► RETURNED ──resubmit──► SUBMITTED (restarts at the returning step)
IN_REVIEW ──all steps approved──► APPROVED ──issuance done──► ISSUED
IN_REVIEW ──reject (reason bn/en)──► REJECTED ──appeal ≤ 10 WD──► APPEALED ──overturned──► IN_REVIEW
                                                                  └─upheld──► REJECTED (final)
DRAFT | AWAITING_PAYMENT | SUBMITTED ──withdraw──► WITHDRAWN (not once in review)
```
**Counter drafts (P2.3):** a DRAFT is the whole wizard state in `form_data`; persons, vehicles and garages are created only when the draft is submitted (one transaction, full rollback on failure). SUBMITTED sets `submitted_at`, `sla_due_on = add_working_days(submit date, DECISION_SLA_WD)` (holidays respected) and the flags. Only DRAFT can be withdrawn here (state WITHDRAWN, reason required); SUBMITTED applications are no longer edited by the counter. Submit is refused only for hard errors (owner below `MIN_AGE`, driver below `MIN_DRIVER_AGE`, missing required documents/declaration, no chassis picked from the master, no approved garage picked); everything else is a flag. **A driver is optional on both channels (X2.2);** the Blue Book prints "চালক নেই · No driver" when there is none. **A chassis and a garage are only picked (X2.2):** the chassis from the approved chassis master (a citizen finds it by number + sale code, or as the recorded buyer, REVISION_X §8.2), the garage from the approved, active garages with a free place **that hold a live licence** (X7.3); nothing is typed in and submit creates no garage. A chassis or motor number that already belongs to a vehicle is flagged and **no second vehicle is created** (the application keeps the picked chassis data; Phase 3 decides). AWAITING_PAYMENT sits between DRAFT and SUBMITTED for ONLINE applications when the form fee is unpaid.

**Approval workflow (P3.2):** on submit the active policy for (type, zone), else (type, all zones), is copied onto the application as steps; later policy edits never change it. The lowest unfinished step number opens (steps sharing a number run in parallel); the next opens when all of them are done; when none is left the application is APPROVED (`decision`, `decided_at`, event `application.approved`). Modes: ANY_ONE (one approval), ALL (every eligible holder at opening time), MIN_N (N approvals by N different people). A step's gates (`DOCS_VERIFIED`, `FEE_PAID`; more are registered by later phases) must hold before anyone can approve it. Tasks belong to a role in the application's zone; claiming locks a task for 2 hours; the application stays SUBMITTED (the citizen can still withdraw) until the first officer acts, then IN_REVIEW. **Reject** needs a reason in Bangla and in English (20+ characters each) and is only allowed at the final step or where the step allows it. **Return** sends the application back with a reason; the applicant adds documents and a note (nothing else is re-edited) and resubmits, which restarts at the step that returned it. **Clarification** pauses that task's clock; when answered the due date moves by the working days waited. **Escalation** goes to someone holding a strictly higher-ranked role who covers the zone and may act on approval tasks; the old task closes and a new one opens with the same deadline. **SLA** per task: due = opening day + the step's working days; AMBER at 2 working days or 20 % left, RED when overdue; the hourly job emits one event per transition.

**Online applications (P3.1):** channel ONLINE; the applicant is always the signed-in citizen's own person (the owner step cannot be changed). Once every step is valid, *confirm* moves the draft to AWAITING_PAYMENT when the `FORM` fee is active today (otherwise it submits at once); nothing (owner, vehicle, garage, drivers) is created until the fee is paid. Until P4.2 the fee is paid by a development-only mock (`PAYMENT_MODE=mock`, `TODO(P4.2)`). Drivers are optional online ("I will drive it myself" adds the owner), the counter receipt and signed paper form are not required, a citizen may pick only APPROVED garages with a free place **and a live licence** (X7.3: the licence decides — a garage with no licence, or a suspended, cancelled or expired one, cannot be picked, and the refusal stays neutral), and only files the citizen uploaded can be attached. An applicant whose account link is not yet verified gets the flag `CITIZEN_LINK_UNVERIFIED` (non-blocking). A citizen may withdraw while DRAFT, AWAITING_PAYMENT or SUBMITTED (not once in review); records created at submit are history and stay. Every transition writes `workflow_application_event` and emits a notification event.

**Rejection and appeal (P3.5):** a rejection needs reasons in both languages (20+ characters each), sets the notice date (`REJECTION_NOTICE_WD` = 7 working days) and the appeal deadline (`APPEAL_WINDOW_WD` = 10 working days, rule values of the decision day), and an asynchronous subscriber makes the bilingual rejection letter. An appeal is filed by the applicant (portal) or at the counter while `today <= deadline` (the deadline day itself is allowed), once per application, with grounds and optional files; the application becomes APPEALED. It is decided once by a user holding `appeal.decide` whose highest role rank is **strictly greater** than that of the user who rejected (nobody decides their own rejection). UPHELD: final, the application stays REJECTED. OVERTURNED: back to IN_REVIEW with the **final step reopened as a new task that excludes the approver who rejected**; if no other eligible approver exists the step reopens without exclusion and the decision note says so. A decision letter PDF is made for both outcomes.

### 4.2 Registration
`ACTIVE ⇄ SUSPENDED` (enforcement action / lifted) · `ACTIVE|SUSPENDED → CANCELLED` (owner request, enforcement, economic life end) · `ACTIVE → EXPIRED` (valid_until passed — with 12-year validity this coincides with life end). History row on every change.

### 4.3 Annual cycle
**As built (P4.1):** cycle 1 is made at issuance; cycle n ≥ 2 is created one ahead as UPCOMING and opened `max(RENEWAL_REMINDER_DAYS)` (60) days before its `period_start` with a `RENEW_2P/4P` invoice due on `period_start + RENEWAL_GRACE_DAYS` (a `LATE_RENEWAL` line only when that fee is active and the cycle is opened late; never compounding). COMPLIANT needs the renewal invoice PAID **and** a countersigned certificate that is still valid on `period_start`, or a later one issued during the year (ADR-W-038; when it was issued before the year does not matter, so the first certificate counts only if the Police validity is long enough for it to reach the year); OVERDUE when today is after the due date plus grace; WAIVED by `cycle.waive` with a reason (its unpaid invoice is cancelled). Reminders: one `renewal.due` per configured day (a job that missed days sends the nearest one, once). No cycle starts after `economic_life_end`; at 12 years the nightly job cancels the registration (reason END_OF_LIFE: QR revoked, vehicle END_OF_LIFE, open cycles WAIVED) and warns owners 90 and 30 days ahead. Earlier text:
`UPCOMING → OPEN` (60 days before anniversary; renewal invoice created) `→ COMPLIANT` (renewal paid AND valid fitness covering the period start) or `→ OVERDUE` (due date + grace passed). `WAIVED` by authorised officer with reason.

**W8.2 (ADR-W-034):** each renewal year gets its own request number `REN-…` when it opens. When a registration is **cancelled** the years that have not begun are waived and their unpaid invoices cancelled; a year already begun stays owed. At the **end of the economic life** every unsettled year is waived and its unpaid invoice cancelled. After a **transfer** an unpaid invoice of a year that has not begun is cancelled and issued again to the new owner; a year already begun stays with whoever was billed. **No automatic suspension:** an overdue year is flagged and the owner is notified, nothing more. **Suspend** is immediate by one officer with a reason; **cancel** is an application that two people approve (officer, then CRO), because it cannot be undone (ADR-W-037). A suspension can be lifted by hand (`registration.suspend`, with a reason) until the economic life ends; being reinstated does not by itself make the vehicle legal to operate (§5). **Phase W8 audit:** a renewal invoice with a payment on its way is never cancelled (a waiver is refused until it is settled; a transfer leaves the bill; a cancellation waives the year but keeps the invoice, so the money can be refunded), and a finance officer cannot cancel a renewal year's invoice by hand: the year is waived instead. A year still owed on an ended registration stays on the Dues page and turns overdue. The renewal notices go to whoever was billed; a paid year is not reminded. No new QR code is issued for a registration that is not live.

### 4.4 Invoice / payment
Invoice: `UNPAID → PARTIAL → PAID`; `UNPAID → CANCELLED`; `PAID → REFUNDED` (via refund decision).
Payment: `INITIATED → PENDING → SUCCESS | FAILED | CANCELLED`; `SUCCESS → REVERSED` (bank chargeback). Only SUCCESS counts as revenue.

### 4.5 Fitness certificate
`PENDING_COUNTERSIGN → VALID → EXPIRED` (date) or `→ REVOKED` (defect found, enforcement).

**As built (P3.3):** a PASS inspection creates the certificate `PENDING_COUNTERSIGN`; it becomes `VALID` only when the Traffic Division countersigns (`issued_on` = that day, `valid_until` = +`FITNESS_VALIDITY_MONTHS` − 1 day). Refusing to countersign = `REVOKED` + the inspection needs a re-inspection (the application stays at the Traffic step; the gate blocks it). Inspection result: PASS only if every mandatory item passes; a measured item (HORN ≤ `HORN_MAX_DB`, SPEED_CONTROLLER ≤ `MAX_SPEED_KMH`) fails above its limit whatever the inspector ticked; the limit is read from the rules when the inspection is completed and stored. Optional item: TYRES. A reinspection needs an earlier FAIL or a refusal. One open inspection per vehicle.

| Checklist v1 item | Mandatory | Measured |
| --- | --- | --- |
| BRAKES, LIGHTS, CHASSIS_BODY, SPEEDOMETER_ODOMETER, BATTERY_MOUNTING, PASSENGER_CAPACITY_MATCHES, NO_ILLEGAL_MODIFICATION | yes | — |
| HORN | yes | dB, ≤ `HORN_MAX_DB` |
| SPEED_CONTROLLER | yes | km/h, ≤ `MAX_SPEED_KMH` |
| TYRES | no | — |

## 5. Legal eligibility to operate (single definition)

A vehicle is **legally eligible** on date *d* when all are true:
1. registration `status = ACTIVE` and `valid_from ≤ d ≤ valid_until` and `d ≤ economic_life_end`;
2. a fitness certificate with `status = VALID` and `d ≤ valid_until`;
3. no annual cycle in `OVERDUE`;
4. no active suspension.

Implemented once in `compliance/eligibility.py` (`eligibility(registration, on)` and the SQL twin `eligible_queryset`; P3.4); the public verify API, the vehicle profile and the registrations list use it, and `reports` (later) must reuse it. Reason codes: `REGISTRATION_NOT_ACTIVE`, `REGISTRATION_OUT_OF_DATES`, `ECONOMIC_LIFE_OVER`, `NO_VALID_FITNESS`, `CYCLE_OVERDUE`.

## 6a. Registering without a NID

An owner or driver may be added without a NID (Add person, the counter wizard, Add e-rickshaw's "add a new owner"); citizen sign-up and linking still need one. The person is shown as "NID not recorded". Consequences, all non-blocking: applications get the flag `NID_MISSING`; the per-NID limit **cannot be checked** for that person (no `OVER_NID_LIMIT`, the owner profile shows "not checkable" instead of the meter); duplicate people cannot be matched by NID, so the form shows existing people with the same name and birth date or the same mobile as a hint; the NID cannot be shown or verified until it exists. The NID can be added later without a reason (changing an existing one still needs one). Approval is not blocked by default; the policy editor offers the gate `NID_PRESENT` (applicant's NID recorded) that DSCC can switch on for a step.

## 6. Per-NID limit (Rule 4(8))

```
count = active registrations of this NID in DSCC
      + approved-but-not-issued applications of this NID
      + owner_profile.declared_regs_other_cc
      + InterCcRegistry.count(nid_hash)          # mock = 0 until P9.2
if count + 1 > limit:
    mode WARN  → allow submission, add flag OVER_NID_LIMIT, notify approvers, show red banner on task
    mode BLOCK → refuse submission with BusinessRuleError("NID_LIMIT_EXCEEDED")
```
**As built (P3.5, `workflow/limits.py`: the single place that counts):**
- *Decision view* (submission, final approval): `count` = live (ACTIVE/SUSPENDED) registrations of vehicles the person currently owns + other applications of the person in `workflow.enums.LIMIT_COUNTING_STATES` (every open state from Form-1 submitted on, RETURNED and a failed fitness waiting for re-inspection; a bought form with no Form-1 does not count) + `declared_regs_other_cc` + the inter-CC registry (mock 0); the application being checked is excluded. `exceeds = count + 1 > limit`. The breakdown (`registered`, `approved`, `open`, `declared`, `other_cc`) is returned to the UI and stored in the event.
- *Issuance view* (`registered_only`): only registrations + declared + inter-CC, so that of two parallel issuances that would both pass the limit only one succeeds (the second waits on the person-row lock, sees the first registration and is refused under BLOCK).
- The limit and the mode are read from `MAX_REG_PER_NID` **when the check runs**, so a rule change applies to applications already in flight.
- **Only NEW and REGULARISE applications count** (an allowlist, `workflow.enums.LIMIT_COUNTED_TYPES`, X1.1): transfers, duplicates, cancellations, renewals and every service type never count, and a type added later does not count unless it is added there. The zone quota uses the same list.
- WARN: submission allowed with flag `OVER_NID_LIMIT` and event `nid_limit.flagged`; the final approver must tick the acknowledgement and write a comment (stored on the task); issuance proceeds. BLOCK: the owner step is invalid ("N/5"), submission is refused again under the person lock, the final-step gate `NID_LIMIT_OK` refuses approval, and issuance refuses (`NID_LIMIT_EXCEEDED`, the application keeps its approved state, `issuance.failed`).
- Nightly scan (02:00 Asia/Dhaka): an owner whose registrations + declared + inter-CC already exceed the limit gets `over_limit_flag`; cleared when back under; `nid_limit.owner_flagged` for newly flagged.
- **X2.6 (ADR-X29):** the count is made by `person/nid_limits.py` (`NidLimitService`, every kind); `other_cc` is the other city corporations' registrations from the national hub (by NID hash; `cities` lists them per city), never this city's own report. Hub down: `HUB_FAIL_MODE` ALLOW goes on with the flag `HUB_UNAVAILABLE`, BLOCK refuses (`NID_HUB_UNAVAILABLE`). A citizen sees only the neutral refusal (BLOCK) or "an officer will check" (WARN), never counts or cities.
- Zone quota: `used` = live registrations in the zone + (decision view) APPROVED-not-issued applications of the zone; `full = quota set and used + 1 > quota`; gate `QUOTA_AVAILABLE` at final approval and a re-check under the zone-row lock at issuance (`QUOTA_FULL`). Lock order everywhere: person → zone → vehicle.

## 6b. Per-NID limits of the licences (X2.6)

| Kind | Counted here | Limit (default) | Mode (default) |
| --- | --- | --- | --- |
| E-rickshaw registrations | §6 above | rule `MAX_REG_PER_NID` (5) | rule (WARN) |
| Driving licences | active, unexpired licences | setting `NID_LIMIT_DRIVING` (1) | `NID_LIMIT_DRIVING_MODE` (BLOCK) |
| Garage licences | garages the person owns: approved, pending or suspended | `NID_LIMIT_GARAGE` (1) | BLOCK |
| Charging station licences | none yet (X7) | `NID_LIMIT_CHARGING` (1) | BLOCK |
| Manufacturer licences | open manufacturer applications and active licences (X5.1) | `NID_LIMIT_MANUFACTURER` (1) | BLOCK |

Every kind adds the other city corporations' counts from the national hub. `exceeds = count + 1 > limit`; BLOCK refuses (`NID_KIND_LIMIT_EXCEEDED`), WARN goes on with a warning. The licence applications that call it come with X3.2 onward (`NidLimitService.reserve`, inside the transaction that writes the application).

## 7. Number plate (Schedule III)

- Background: zone `colour_hex` (print: `colour_print_code`); text white.
- Line 1: `ঢাকা দক্ষিণ` (CC name) · Line 2: `{area_code_bn}-{serial in Bangla digits, 4 places}` · Line 3: `ই-রিক্সা` · plus QR.
- English rendering (`plate_no_en`) is for search/export only; the physical plate is Bangla as in the Gazette sample.
- Serial is per area code, never reused.

**R5.1 supersedes the number below (ADR-R-021).** The registration/plate number is `[city prefix][zone part][ward, 2 digits][serial, 5 digits]` joined by a separator (default `ঢাকা দক্ষিণ-ক-০৭-০০০০১` / `Dhaka South-KA-07-00001`), set in Settings → Registration number (`settings.number_format_manage`, preview included). The serial is **one global sequence** (`REG-SERIAL`) for all of DSCC, taken in the issuance transaction in order of registration; at the limit of its width (99999 by default; widen the digits in Settings) issuance is refused with `REG_SERIAL_EXHAUSTED` and nothing is lost. The ward is the ward of the application's registration area (R1.3; fallback: the vehicle's garage ward, then `00`). A format change applies only to registrations issued afterwards; an issued number never changes. Search matches any part of the number, in Bangla or English digits, with any separator. The card label `REG_NUMBER_LABEL_BN` defaults to "ই-রিকশা নিবন্ধন নম্বর" (the old card's "e-NMV No" is for non-motorised vehicles) and is changeable in the same page. Dates on plates and cards use the revised Bangla calendar (`core/bangla_calendar.py`): `১৬ আষাঢ় ১৪২৮ বঙ্গাব্দ`, Gregorian `৩০ জুন ২০২১ খ্রিস্টাব্দ`.

**As built (P3.4, replaced by the above):** serial from `numbering.plate_serial(area_code_en)` inside the issuance transaction (a rolled-back issue gives the number back); `ঢাকা দক্ষিণ-<area_bn>-<serial Bangla digits>` padded to 4 places and growing beyond; plate PDF size from the setting `PLATE_SIZE_MM` (default `300x150`, **to be confirmed by DSCC**, the A4 sheet scales it down to fit two copies); QR = `{PUBLIC_BASE_URL}/q/{token}` (R2.2: opaque token, login required, no signature). Plate numbers are searched by normalised area + serial (`গ-০০০১`, `GA-0001`, `ga 1`).

## 8. Questions the system must answer (KPI definitions)

| # | Question | Definition |
| --- | --- | --- |
| Q1 | Registered under DSCC | registrations with status ACTIVE or SUSPENDED |
| Q2 | Legally eligible now | §5 |
| Q3 | Per zone and ward | zone = `registration.op_zone`; ward = primary garage ward (fallback: owner present ward) |
| Q4 | Owner of each vehicle | current `fleet_vehicle_ownership` row |
| Q5 | Vehicles per owner | count of Q1 grouped by current owner; flag > limit |
| Q6 | Current driver(s) | open `fleet_driver_assignment` rows by shift |
| Q7 | Expired/outstanding payments | cycles OVERDUE; arrears = Σ unpaid invoice balances |
| Q8 | Expired fitness | registered vehicles without a VALID, unexpired certificate |
| Q9 | Operating without authorised zone/route | scans (later GPS) with result OUT_OF_ZONE, or on restricted road, in period |
| Q10 | Suspended or penalised | registrations SUSPENDED now; `penalised` = registrations with a case filed in the period, withdrawn cases left out (B-129) |
| Q11 | Revenue collected | Σ SUCCESS payments in period, by fee type, channel, zone; FY = Jul–Jun (**W3.2:** Σ SUCCESS payments by paid day in Dhaka **minus the refunds paid out** (by their own paid-out day); by channel the payment's channel, by fee the payment split over its invoice lines in proportion, by zone the invoice's zone; the Police organisation sees the treasury's only; the "interim" label is gone) |
| Q12 | Highest concentration | Q1 by zone and ward; scans per ward/route segment |
| Q13 | Operating at a time | **Observed** = distinct registrations scanned in last `OBSERVED_WINDOW_HOURS`; **Active** = last `ACTIVE_WINDOW_DAYS`; **Tracked** = GPS ping < 5 min (P9). Always labelled with its source. |

## 9. Other rules

**Citizen account link (P3.1):** a citizen links their account to a person by NID. Unknown NID → the person is created and linked. Known NID, not linked to any account and the date of birth matches → linked, `person_link_verified=false` until an officer checks the NID copy (P3.2). Linked to another account, or date of birth different → one neutral refusal that never says why. Identity details (names, parents, date of birth, gender) can be changed by the citizen only until their first application is submitted; contact details always. Linking attempts are limited to 5 per hour per account.

- One person = one `person_person` row (NID unique). Owner, driver and garage owner are roles on the same row. A second registration with a known NID is refused (409) and the existing record is offered. NID format: 10, 13 or 17 digits (Bangla digits accepted; no checksum is public). An owner must be at least `MIN_AGE` and a driver at least `MIN_DRIVER_AGE` years old on the day the profile is created (both read from the rule table). Every driver gets a system driver number (`DSCC-DRV-YYYY-NNNNNN`) at once; the driver ID card stays optional (P2.4). Manual NID verification needs a verified NID copy document.
- Chassis and motor numbers are unique across all vehicles ever recorded, cancelled ones included. They are normalised before comparing (upper-case, Bangla digits → ASCII, spaces and dashes removed); the original text is kept only when it differs. They can be changed only while the vehicle is a DRAFT, with a reason.
- A vehicle has one owner at a time (database exclusion constraint). Creating a vehicle opens the ownership period `[today, ∞)`, gives the owner an owner profile (so the owner must be at least `MIN_AGE`), and starts the vehicle as DRAFT. Capacity is 2 or 4 and comes from the approved model when one is chosen.
- Driver assignments (final, P2.2): a vehicle has at most one driver per shift, so either one DAY plus one NIGHT, or one FULL. A driver works at most one vehicle per shift, but may hold DAY on one vehicle and NIGHT on another. **FULL overlaps DAY and NIGHT**, both on the vehicle and for the driver (checked in the service under row locks; the same-shift rules are also database exclusion constraints). The driver needs a driver profile and must be at least `MIN_DRIVER_AGE` (checked on the later of the start date and today). Ending an assignment sets its end to today and keeps the row; the freed shift can be assigned again.
- Garages: a vehicle has one primary garage at a time (a new primary closes the old period); extra non-primary links may overlap and take no place. Closed or suspended garages cannot be assigned. With `GARAGE_BLOCK_AT_CAPACITY` (on by default) a full garage takes no new primary vehicle; the check holds the garage row lock (lock order: person → zone → vehicle → garage). **X1.2:** forms and pickers offer only APPROVED garages with a free place; a garage typed on a form starts PENDING. **X7.3:** the pickers offer only garages that hold a **live licence** as well — the licence decides, not the place's mirror column, so a garage with no licence, or a suspended, cancelled or expired one, is out of the picker even when its mirror column still shows a free day; a typed `garage_id` is refused the same way (`GARAGE_LICENCE_INACTIVE`, neutral for the citizen), and a vehicle may only be linked to such a garage. The final approval of NEW/REGULARISE (gate `GARAGE_APPROVED`, whatever the policy lists) and the issuance both need the vehicle's garage to be APPROVED. An application that ends (rejected, withdrawn, cancelled, expired) and a cancelled registration close the link, freeing the place; a refused service request does not. An overturned rejection takes the place back if the garage still has room. The ward of a garage, charging point or parking area is detected from its map pin; choosing another ward needs a reason, is audited and stays until the pin is moved or the ward is changed.
- **Requests from a registration (P3.5):** TRANSFER, DUPLICATE_PLATE, DUPLICATE_BLUE_BOOK and CANCEL are short forms started from a live registration (counter, or the owner in the citizen portal) and follow their seeded chains; (**since W8.1 a TRANSFER follows the service chain: its fee, then DSCC verification only**, ADR-W-035); one open request per type and registration. The request's fee invoice is raised when it is filed (an inactive fee sets `FEE_PENDING_DSCC` and the request continues with no invoice).
  - *Transfer:* the applicant is the new owner (named by person id at the counter, by NID only in the portal; must already exist and be old enough); needs the current owner's signed consent (the files must be the filer's own application uploads and are checked before the buyer is looked up, so a portal refusal never shows whether an NID is on record, X1.5); the new owner's NID limit is checked at request time (BLOCK refuses, WARN flags) and again under lock on approval. Effect: the old ownership period closes and a new one opens (`acquired_by=TRANSFER`, `application_id`), `registration.owner_person_id` changes, driver assignments end only where the driver was the old owner, a new Blue Book row supersedes the old; plate, number and QR stay. Event `registration.transferred`.
  - *Duplicate plate:* the plate keeps its number; the QR token is replaced (the old one answers REVOKED) and the plate PDF is regenerated. *Duplicate Blue Book:* new Blue Book number, old one superseded.
  - **City identity (X2.5, ADR-X28):** the corporation's name, short name, code, plate prefix, address, website, hotline, logo and map centre are DSCC settings (group `city`). New registration and driver numbers start with the city code (`{city}-ER-…`, `{city}-DRV-…`); numbers already issued keep theirs. Every PDF, e-mail, SMS, message and the portals take the city's words from the settings.
  - **Blue Book content (X2.4, ADR-X27):** Bangla only (labels, values, digits, dates; English only for stored codes and the model name). Sections: registration, vehicle, owner, garage and charging, driver ("চালক নেই" when none), fitness, renewals and dues, services history (services, status changes, plate changes), cases and fines (date, case no., offence, amount, status, the open fines), accidents. The live sections are rebuilt and the PDF rendered again after a suspension, reinstatement, cancellation, service, case filed/settled/reopened, fitness result, accident, or an invoice paid/cancelled; the Blue Book keeps its number.
  - *Cancel:* registration CANCELLED with a history row, QR revoked, vehicle CANCELLED, driver assignments ended, annual cycles starting after today WAIVED; the plate serial stays used and is never reissued. Event `registration.cancelled`.
  - Each effect is atomic and idempotent; if it fails the application keeps its approved state and `issuance.failed` is raised.
- Zone change is not allowed in M1 (needs DSCC policy); modelled as cancel + new registration if ever required.
- Refund on rejection: never automatic; a `finance_refund_decision` task goes to a user with `finance.refund_decide`.
- Working days: Sunday–Thursday minus holidays in `core_working_day`.
- Fiscal year: 1 July – 30 June.

---

## 10. Revision R rules (design; each applies from the sub-phase that builds it)

> Source: `docs/REVISION_R.md`. Where these conflict with §1–9 (for example §7 "Number plate"), these win.

- **Zones and wards (R1.1–R1.3):** 4 colour zones; 10 administrative zones for display. Ward → default colour zone; **area** → optional override. The zone of an application, vehicle and garage comes from the owner's/garage's area; a manual ward change is allowed and shown to officers. Wards 7, 63, 73 await the human's confirmation.
- **Registration number (R5.1, ADR-R010):** `[prefix][sep][zone part][sep][ward 2 digits][sep][serial 5 digits]`; the serial runs 00001–99999 across all of DSCC in order of registration and is never reused (a renewal does not change it). Separator, prefix on/off and the zone part (ক/খ/গ/ঘ, 1–4 or fixed) are settings. Ward digits = area of the owner's present address on the application. An owner-information change that moves the ward changes the ward digits only. The label for battery-run vehicles is a setting (default "ই-রিকশা নিবন্ধন নম্বর").
- **Plate and card (R5.2–R5.3, ADR-R011):** Bangla only; printed only after issue and fee payment; one card per vehicle; new plate and card each renewal year; print fee default BDT 100 + VAT each; dates shown (registration expiry 12 years, renewal expiry, fitness expiry) in English and Bangla calendars as chosen in settings.
- **VAT and Tax (R4.1–R4.2, ADR-R008/009):** Gazette fees exclude VAT. VAT 15% added to every fee and late fee (a fine only when both the FINE fee row and its offence allow it, off by default: X1.3); rounding to whole taka (1,000 → 150 → 1,150). Tax is separate, % or fixed, default 0 and hidden at 0. Refunds include VAT. A Mushak-6.3 PDF with an unbroken serial is issued per VAT-bearing payment.
- **Chassis (R3.1–R3.2, ADR-R006):** a chassis number is never reused; selecting a master chassis fills the vehicle; fields are editable only when the setting allows and edits are audited; a chassis is only ever picked from the approved master, never typed in (X2.2; a manual vehicle that already exists keeps the approver's add-to-master question). Battery can be replaced later (history). Default passenger seat capacity 3, configurable. **As built (R3.2, ADR-R-016; replaced by ADR-W-020, the driver is not counted):** seats include the driver, so a chassis with 3 seats carries 2 passengers and one with 5 carries 4; only chassis whose seats − 1 is 2 or 4 can be selected (Rule 8 and the REG_2P/REG_4P fees are unchanged). Lifecycle: submit reserves (row lock), rejection or withdrawal frees it, the issuance transaction marks it USED; an overturned appeal reserves it again or, if someone else took it, flags the application and issuance refuses.
- **NID check (R3.3, ADR-R007):** the mock portal answers VERIFIED, PARTIAL (with differing fields), NOT_FOUND or BLOCKED; checks run against the mock portal (invented records only, ADR-X02; any NID of 10, 13 or 17 digits).
- **Owner information change (R6.1, ADR-R012):** fee BDT 1,000 + VAT paid first; no inspection; one officer may do all steps; the NID cannot be changed (use ownership transfer); a new card costs the print fee.
- **Police (R2.2, ADR-R005):** all zones, owner and vehicle profiles only, full NID visible; QR scans need a login (ADR-R004).

## Licence plate print (R5.2, R-D15, R-D27b, ADR-R-022)

A plate is printed on request, not at issuance. It needs (1) an ACTIVE registration, (2) every invoice of the current renewal cycle paid (the registration invoice for cycle 1), and (3) one paid invoice carrying a `PLATE_PRINT` line that no earlier print used. The registration invoice and each yearly renewal invoice carry that line (R4.1) and pay for the first print of their year; a reprint in the same year (lost or damaged) needs a new print-fee invoice (`PLATE_PRINT` + VAT, created from the registration screen). If `PLATE_PRINT` is not configured the fee is not asked for. Each print is stored in `fleet_document_print` (cycle, invoice, file, settings used) and audited. The plate dates come from the registration (12-year expiry), the current cycle (renewal expiry) and the valid fitness certificate, each shown in English-calendar and Bangla-calendar form; which ones print is set in Settings → Licence plate. Citizens can only download the latest print of their own vehicle.

## Registration card print (R5.3, R-D15, R-D19, R-D24, R-D27b)

One card per vehicle, printed on request with the same gate as the plate (ACTIVE registration, current-cycle invoices paid, one unused paid invoice carrying a `CARD_PRINT` line; a reprint in the same year needs a new print-fee invoice). One renewal invoice that carries both `PLATE_PRINT` and `CARD_PRINT` pays for one plate and one card. The card is two pages in one PDF (front, back) in A6 or CR80 portrait. The front shows the owner photo of the application (printing is refused without one, `CARD_NO_PHOTO`), the **full NID** (no audit, R-D19), ward, address, expiry dates in both calendars, the owner QR (opens the owner profile after login) and the signatory. CR80 uses a compact layout: smaller type and names/addresses cut with an ellipsis. The back prints `CARD_RULES_BN` (allowed tags `ol ul li p b strong i em br` only); the default text is a **DRAFT** from S.R.O. 384-Law/2026 with a rule number on every rule and must be confirmed by DSCC. Citizens download only the latest printed card of their own vehicle.

## Photos and signatures: normalised when attached, read safely when printed (X17, ADR-X117)

**Normalising.** When a PHOTO or an applicant's SIGNATURE picture is attached (Form-1 documents step, a document added after a return, a licence application, a person's photo document, the officer's "Upload owner photo"), the stored file is replaced, in the same `core_file` row, by an upright RGB JPEG of quality 85 within 1200 × 1500 px with no EXIF; PNG with transparency is laid on white, CMYK becomes RGB, WEBP becomes JPEG. A file that does not decode, or is a PDF, is refused (`DOCUMENT_NOT_IMAGE`); this happens on write, never on a read; HEIC never passes the upload type check. The resolution and sharpness checks run on the normalised picture. The original object is deleted unless the DSCC setting `KEEP_ORIGINAL_UPLOADS` is on (default off). A file already normalised is not changed again.

**Reading for print.** A document that prints a person's photo (the registration card, the driver ID card, the licences) reads the stored bytes with a hard limit; a read that reaches it, or bytes that do not decode, raise `CARD_PHOTO_UNREADABLE` and nothing is printed. The picture is cropped from the centre to the printed box (the card's box is 24 × 30 mm in A6, 13 × 16 mm in CR80) and embedded as JPEG with explicit size.

**Which photo the card shows**: the first **readable** of, in order: (1) the owner's PHOTO of this registration's application, not rejected, verified first then newest, whatever the application's state, while the owner is still its applicant; (2) the latest such photo of an issued application of the same owner; (3) the owner's newest verified person photo document, then the person's own photo. The NID copy, a rejected document and any other document type are never chosen. A registration application carries owner photos only. Without any: `CARD_NO_PHOTO`, and an officer with `registration.print_card` may upload one (it becomes the owner's verified photo document, audited).

**Defective card.** A super administrator (`card.reprint_defect`) re-prints the current cycle's card without a fee invoice: a reason is required, the print is audited and linked (`reprint_of`) to the one it replaces, and it is what the citizen then downloads. There must already be a card in the cycle (`CARD_REPRINT_NOTHING`). A verified photo of the owner given after the registration is printed in place of the application's (ADR-X122). An owner downloads only a card printed for them, never the one of a previous owner.

## 11. Revision W rules (current; each applies from the sub-phase that builds it)

Source: `docs/REVISION_W.md` (wins), ADR-W-001…013. Values are settings or fee types, never constants in code.

**Status path (W5.1):** DRAFT → FORM_BOUGHT → FITNESS_FEE_DUE → FITNESS_FEE_PAID → INSPECTION_SCHEDULED → (FITNESS_FAILED) / AWAITING_COUNTERSIGN → FITNESS_COMPLETED → REGISTRATION_FEE_DUE → REGISTRATION_FEE_PAID → UNDER_DSCC_VERIFICATION → AWAITING_FINAL_APPROVAL → REGISTERED → READY_FOR_COLLECTION → COLLECTED; RETURNED, REJECTED and APPEALED branch off. Return goes back to the citizen, who resubmits to the step that returned it.

**Built in W5.1 (ADR-W-023):** every status change goes through one function that checks the allowed-transition table (a final status is never left except REJECTED → APPEALED; nothing goes back to DRAFT; REGISTERED is reached only from the decision) and writes the status history. A payment stage finishes once, when its invoice is paid (online by itself, counter/pay order when the payee's operator records it); a booking stage when the booking is confirmed; a system stage when its action has run. The applicant may withdraw until the fitness fee is paid (DRAFT, FORM_BOUGHT, FITNESS_FEE_DUE) and after a failed inspection (FITNESS_FAILED). A failed inspection is not a rejection: no letter, no appeal; the chain waits at the inspection step for a re-inspection (W6.2, by Police setting). Automatic checks (AGE, NID_LIMIT, CHASSIS_FREE, DUPLICATE, NID_MOCK, DOC_QUALITY) run at submit, are stored and shown to officers, and never block on their own. Straight-through to the CRO (`STRAIGHT_THROUGH_TO_CRO`, off) skips verification only when every check passed. Since W5.2 the form fee is taken alone when the form is bought and the registration fee at its own stage, so the clock starts on the day the registration fee is paid.

| Rule | Value / source |
| --- | --- |
| Form-1 (W5.3) | Schedule I items 1–17. Bangla fields (name in Bangla, father, mother, spouse, address lines, garage name and address in Bangla) refuse Latin letters while the DSCC setting `INPUT_LANGUAGE` is `BN_ONLY` (digits, punctuation, spaces are fine; the English name, mobile and NID are not Bangla fields). Education: None, PSC, JSC, SSC, HSC, Diploma, Honours, Masters, PhD, Other + text. Uploads: NID copy (image or PDF), two photos and the signature (images); below the minimum resolution the step is invalid, below the sharpness limit the application is flagged `DOCUMENT_BLURRY` (a warning; never a refusal); all limits are DSCC settings. The address inputs are "Full address" (Bangla) plus the area and ward; the address text is "full address, area, ওয়ার্ড নং N". The signature picture is printed on the Form-1 PDF, which is Bangla only (English shows only for data: items 2, 10, 12, 13, 14) and prints the NID in full (X2.1). The applicant's battery serial and capacity are optional and kept for the inspection's comparison (W6.2). Age ≥ 18, ≤ 5 per NID, chassis available, duplicates and the NID mock check are the W5.1 checks |
| Form fee | `FORM` 100, **VAT off by default**, any channel; **built in W5.2:** the application number is issued when it is paid (online, counter cash or pay order) or marked paid; paper forms: `form.mark_legacy_paid` with a remark (5+ characters), flag `FORM_FEE_OUTSIDE_SYSTEM` kept to the end, no money recorded, listed in the report `forms-outside-system`; Form-1 opens only after the form is bought; a bought form that is not submitted expires after `FORM_EXPIRY_DAYS` (0 = never). The registration fee is no longer taken with the form: the REG_FEE stage raises its own invoice after the fitness countersign |
| Fitness fee | `FITNESS` 1,000 + 15 % VAT, payee **Government treasury**, paid before booking; routed to the police division of the garage's ward (W6.1) |
| Issuance and handover (W7.2) | On approval the registration is issued: the **zone** comes from the vehicle's garage (`ZONE_SOURCE` = `GARAGE`, default) or the owner's registration address (`OWNER_ADDRESS`); the two ward digits come from the registration area. The plate is printed on request in the DSCC yellow design or the Gazette Form-3 (`PLATE_TEMPLATE`: white on the zone colour, E-RICKSHAW, the plate number, QR). The first plate and the first card are free; a reprint pays its print fee when one is configured; the Blue Book is never charged. A duplicate plate or Blue Book is handed over at the same desk, with a code sent to the present owner (ADR-X123). The Blue Book, Form-4 and Form-1 are made again with the registration number. The application is "Ready for collection" until the **handover**: an officer with `registration.handover` sends a one-time code to the owner's email or mobile, the owner tells it at the desk, the officer ticks what is handed over (plate, card, Blue Book, others) and verifies; the log keeps items, officer, times, channel, resends and wrong tries; the application becomes "Collected". Citizens download the card and the Blue Book only if the DSCC settings allow (off) |
| Counter payments (X2.3) | An operator takes the payment of any stage of an application from its screen (the panel) or from the Counter payment page, which finds open invoices (UNPAID or PARTIAL) by invoice no., application no., name, mobile or NID. Cash, pay order and bank slip are recorded by an operator of the payee (`payment.record_dscc` DSCC fees, `payment.record_police` the treasury's); a receipt number on a service request needs the counter and the payee permission (ADR-X26). All payments are mock until a gateway exists |
| Registration fee, DSCC verification and CRO decision (W7.1) | After the Form-4 the registration fee is due (REG_2P or REG_4P by the chassis seats, from the fee table, + VAT; no print fees); paying it starts the 30-working-day clock (Rule 4(3); warnings and escalation by DSCC settings). DSCC settings: `REG_FEE_DEADLINE_DAYS` (0 = none), `REG_FEE_REMINDER_DAYS` (one reminder this many days before the due date), `REG_FEE_AUTO_CANCEL` (cancel an unpaid application after the due date). The verification officer marks documents and NID verified, may run the checks again, change the garage (another approved garage with a reason, only while verifying; the zone follows and a full target zone refuses), return (back to the applicant, who resubmits to the same step) or reject; the CRO approves, returns or rejects. Straight-through (`STRAIGHT_THROUGH_TO_CRO`, off) re-runs the checks and skips verification only when every check passed or does not apply and the NID check passed. A rejection letter is due within 7 working days, an appeal within 10 working days (rules `REJECTION_NOTICE_WD`, `APPEAL_WINDOW_WD`); a rejection after the registration fee was paid raises a refund request for the administrator, and an appeal that overturns it reopens the step that rejected and closes that request; the refund cannot be approved while the applicant can still appeal |
| Fitness renewal (W6.3) | A registered vehicle renews its fitness by an application of its own (`FTR-…`, linked to the original): fitness fee → inspection booking → inspection → Traffic countersign → new Form-4; no DSCC step, no decision, nothing issued. It may start from the largest of `FITNESS_RENEWAL_REMINDER_DAYS` (60, 30, 7) days before the certificate ends, and after it has ended; earlier is refused with the opening date. The owner is reminded at each of those days (the nearest one if days were missed; none while a renewal is open). After the end date the vehicle has no valid fitness: it is **not legal to operate** (`NO_VALID_FITNESS`, public verify says not eligible) until the new certificate is countersigned. The new validity runs from the countersign day (`FITNESS_VALIDITY_MONTHS`); the days left on the old certificate are not added. A renewal never counts against the 5-per-NID limit or a zone quota. A vehicle with no valid certificate at all (all revoked) may start a renewal; an owner may withdraw a renewal whose countersign was refused; an early renewal leaves the old certificate to lapse quietly (no reminder, no "expired" message). DSCC's yearly renewal fee is a separate thing (cycles) |
| Inspection and countersign (W6.2) | The police inspector sees the application, the manufacturer's chassis data against the applicant's entries (mismatches marked), the documents, the NID (in full, X2.1) and the vehicle's past violations (none until W10). An inspection of an application passes only when the inspector ticked **documents, NID and chassis** and every mandatory checklist item passes; a failure needs no ticks. Starting it marks the confirmed booking Inspected. The certificate waits for countersign: the inspector may countersign only if `COUNTERSIGN_SAME_OFFICER_ALLOWED` (off), and with `COUNTERSIGN_SAME_DIVISION_ONLY` (on) the countersigner's division scope must contain the application's division (an ALL scope does; an unrouted application passes); the super administrator is exempt from both. After a failure `REINSPECTION_ALLOWED` (off), `REINSPECTION_MAX` and `REINSPECTION_FEE_AGAIN` (on) apply to every new inspection of that application whatever `kind` is sent. Validity is `FITNESS_VALIDITY_MONTHS` (Police setting) from the countersign day. Form-4 prints the five Schedule IV items in order (brake system, lighting system, horn, speed controller, chassis and body); the checklist is edited as new versions and must keep those five codes |
| Inspection booking (W6.1) | When the fitness fee is paid the application is routed to the police division of its garage's ward (the vehicle's primary garage, else the registration ward); a ward not mapped leaves it unrouted and the booking is refused (`DIVISION_UNROUTED`) until the police administrator routes it by hand. The citizen takes a published slot (capacity checked under a row lock) or proposes one to three future dates, as `BOOKING_MODE` allows; the booking waits for the police to confirm (a slot as asked, or a place, date and time from the proposed dates). The first confirmation finishes the BOOKING step (status **Inspection Scheduled**). One open booking per application; reschedule (police, with a reason, notifies the citizen) and cancel free the place; a no-show can be marked only after the start time and the citizen books again. Reminders go out `BOOKING_REMINDER_DAY_HOURS` (24) and `BOOKING_REMINDER_SOON_HOURS` (2) before the start, once each. `TASK_ASSIGNMENT`: SHARED_QUEUE (an officer claims) or LEAST_BUSY (the officer of the division with fewest open bookings) |
| Registration fee | `REG_2P` 8,000 / `REG_4P` 10,000 by the chassis seats, + VAT, payee DSCC, paid after the fitness certificate is countersigned (W7.1) |
| 30-working-day clock | Rule 4(3): starts on the day the registration fee was paid (`formally_received_on`, even when the stage opens later; `legal_due_on` = + rule `DECISION_SLA_WD` working days); a daily job warns at 15, 7 and 5 working days left (`DECISION_WARN_DAYS`) and, when `DECISION_ESCALATE_ON_DUE` is on (default off), raises the overdue alarm; each notice once per application; it runs while DSCC owes the decision (REGISTRATION_FEE_PAID, UNDER_DSCC_VERIFICATION, AWAITING_FINAL_APPROVAL) (W5.1) |
| Request numbers (W5.1) | each kind has its own series `<PREFIX>-YYYY-NNNNNN` (APP new registration, FIT fitness renewal, REN renewal fee, OWN owner change, VEH vehicle change, TRF transfer, DRV driver change, DLC driver licence, DPL / DBB duplicates, CNL cancellation); a later request links to the vehicle's original application |
| Verification and decision | verification officer ticks documents and NID, may change the garage, may return or reject; straight-through to the CRO is a setting (off); the CRO approves, returns or rejects |
| Reject / appeal | letter within 7 working days (`REJECTION_NOTICE_WD`), appeal within 10 (`APPEAL_WINDOW_WD`); refund decided by the admin |
| Manufacturer licence (W4.1) | licence number and expiry date required; chassis can be added and submitted only while valid and ACTIVE; an hourly job suspends expired ones and notifies; re-activation needs a valid new date |
| Seat capacity (W4.1, ADR-W-020) | seats are passengers, 2 or 4, on chassis, vehicle and model; a manufacturer builds only the seats the admin allows; a chassis's seats are its model's |
| Chassis ratings (W4.1) | speed limiter ≤ `CHASSIS_MAX_SPEED_LIMITER_KMH` (25), horn ≤ `CHASSIS_MAX_HORN_DB` (40); five pictures and every detail before a submit |
| Chassis review (W4.2, ADR-W-022) | submitted → verification officer: Verified / Returned (manufacturer corrects and resubmits) / Rejected; Verified → CRO: Approve / Disapprove; Rejected and Disapproved are final; a reason is required to return, reject or disapprove; only APPROVED chassis can be found in Form-1, and an available one only from a manufacturer with a valid licence |
| Fitness fail | re-inspection only if Police settings allow (off by default; attempts and fee-again configurable) |
| Fitness renewal | before expiry (60/30/7 days) pay the fitness fee, book, same inspection and countersign, new Form-4; validity from Police settings (default 12 months); expired fitness = not legal to operate |
| Renewal fee | yearly from year 2 (year 1 is covered by the registration fee): `RENEW_2P` 4,000 / `RENEW_4P` 5,000 + VAT; no print fees (W8.2) |
| First issue | registration number, plate (DSCC yellow or Gazette Form-3), registration card, Blue Book and QR are free; handover by one-time code (W7.2) |
| Services | owner data change, vehicle data change (battery; never the chassis), ownership transfer, driver change: fee per service in DSCC settings (default 500 + VAT); apply → pay → DSCC verification → done (no police, no CRO) (W8.1). Each is asked at the counter or by the owner in the portal. A transfer needs the old owner's signed consent verified; the new owner's NID limit is checked at the request and again when applied. An owner or driver change makes a new Blue Book **Checked again at approval** (also for requests already open): registration still live, fee paid (a reversal re-opens it), owner unchanged (a request is never applied to a later owner), for a transfer the buyer may still take it. A change of the owner's name needs a proof document that the officer marks verified. A transfer and a cancellation end when applied (`COLLECTED`); there is nothing to hand over. When a registration is cancelled, or changes owner, open requests that nobody has paid for are withdrawn and their invoices cancelled (after a transfer: the former owner's; a fitness renewal stays with the vehicle); a request that holds money stays for an officer to reject. The portal answers a refused transfer neutrally. |
| Ward change (W8.1) | when an owner-data change moves the owner's present address to another ward, the plate number is formatted again with the **same serial** and the new ward digits (the zone letter stays); the old number is kept. Only the registration the request is made on is renumbered |
| Lost plate or Blue Book | the duplicate request needs the police GD number; a damaged one does not (ADR-X92) |
| New documents after a service (W8.1) | DSCC setting `SERVICE_DOCS_FREE` (default on): one free reprint of the card after an owner-data change or transfer, and of the plate and card after a new number; off: charged like any reprint. The Blue Book is never charged |
| Suspend / cancel | DSCC admin, with a reason; notified by the matrix (W8.2) |
| Chassis | selectable only if APPROVED, AVAILABLE and from a manufacturer with a valid licence; a reserved or used chassis is never selectable again (W4.x) |
| Operating zone | the garage's zone (Rule 9(2)); setting `ZONE_SOURCE` = GARAGE (default) or owner's address (W9.1) |
| Per-NID limit | still 5 (`NID_LIMIT_*` rules) |
| Counter applications | follow the same flow; the citizen account is created or reused from NID and mobile without an OTP, and a notification is sent (W2.1) |
| Payments | payee per fee; counter and pay-order payments marked paid by an operator of the receiving organisation (W3.1) |
| Citizen visibility | own Form-1, Form-4 and uploads (settings); no officer names or internal remarks; no card or Blue Book download by default |
| Enforcement | Rule 19 offences; each offence's fine and repeat fine are effective-dated versions in Police settings ("Offences and fines", police administrator only); a change applies to cases filed from its date. Repeat fine: the same offence against the same vehicle, driver or owner within `ENF_REPEAT_WINDOW_DAYS` (365; withdrawn cases do not count). Payee Government treasury; VAT only when both the FINE fee row and the offence allow it (off by default). The invoice is built once. Withdraw only while nothing is paid; a manual settle or forward to court cancels an unpaid invoice; a part-paid fine cannot be settled or withdrawn by hand. Full payment settles; a reversed or refunded payment re-opens the case (X1.3, ADR-X19). Accidents (Rule 18) reach DSCC (W10.x) **Filing (X4.1, ADR-X37):** one case per offence, several filed together or none; place, time, ward, notes and photos. **Who pays**, fixed at filing: a vehicle case the current owner (the identified driver when `ENF_DRIVER_PAYS_WHEN_IDENTIFIED` is on, off by default; the owner is then only told); a driving-licence case the holder; a driver or owner case that person. A later transfer moves nothing. **Due** after `ENF_FINE_DUE_DAYS` (7); reminders `ENF_FINE_REMINDER_DAYS` (3 and 0 days before) and `ENF_FINE_OVERDUE_REMINDER_DAYS` (1 and 7 after), each once. When a driver pays, the repeat fine follows that driver's own cases (any vehicle, profile or licence) and never another driver's (ADR-X40). Plate and card printing ignore fines unless the block setting is on. **Block** (`ENF_UNPAID_FINE_BLOCKS_SERVICES`, off): while a filed case's fine is unpaid, new service requests, transfer, duplicate, cancellation, fitness renewal and driving-licence renewal are refused (staff see the case number, a citizen the neutral text); annual renewal payments are never blocked. A refunded fine is not billed again **Accidents (X4.2, ADR-X39):** several vehicles and people with injuries, place, police station, photos; REPORTED → UNDER_INVESTIGATION → CLOSED or FORWARDED, nothing else; each owner, the identified driver and the zone officers are told. Cases and accidents show on the vehicle, owner, driver and driving-licence profiles, to the inspector (no names), on the police dashboard and in the Blue Book |
| Same incident filed twice (X11, D-02) | A case for the same offence and the same offender within `ENF_DUPLICATE_WINDOW_MINUTES` (Police setting; 0 = never) of an earlier one is not filed until the officer confirms it: the screen names the earlier cases. Withdrawn cases do not count. A confirmed one is an ordinary case, so the repeat fine applies |

## 6c. Licences (X3.1, ADR-X31)

| Rule | Value |
| --- | --- |
| Kinds | MANUFACTURER, MODEL, LEARNER, DRIVING, GARAGE, CHARGING (one record, `licensing_licence`) |
| Holder | a person always (new licences); for MANUFACTURER and MODEL also the company. Manufacturer licences recorded from earlier data may have no person |
| Number | setting `LICENCE_NUMBER_PATTERN_<KIND>` (defaults `REVISION_X.md` §7, e.g. `{CITY}-DL-{YYYY}-{SEQ:6}`); with `{YYYY}` the counter restarts every year; issued numbers never change |
| Validity | setting `LICENCE_VALIDITY_<KIND>`: MANUFACTURER 12M, LEARNER 90D, DRIVING 60M, GARAGE 12M, CHARGING 12M; the last valid day is the day before the same date after that time. MODEL: valid while its company licence is |
| Quota | only MODEL: taken under a row lock; the licence becomes CLOSED when the quota is used |
| One live licence | one ACTIVE or SUSPENDED licence per subject and kind; one per company for MANUFACTURER |
| Statuses | ACTIVE → SUSPENDED (reason) → ACTIVE (reason, only before the last day); ACTIVE/SUSPENDED/EXPIRED → CANCELLED (reason, final); ACTIVE/SUSPENDED → EXPIRED by the nightly job after the last day; MODEL → CLOSED when the quota is used. History is never deleted |
| Telling the holder | suspension, reinstatement and cancellation are sent to the holder with the reason; the portal shows the reason while suspended or cancelled (ADR-X92) |
| Reminders | `LICENCE_REMINDER_DAYS` (30, 7, 1) before the last day, once each, to the holder and the company (`licence.expiring`); `licence.expired` on expiry |
| QR | resolves like a plate: staff with `profile.view_via_qr` open the licence profile; citizens get nothing |
| Citizens | see only the licences they hold and download their PDF; anything else is a neutral 404 |

## 6d. Licence applications (X3.2, ADR-X32)

| Rule | Value |
| --- | --- |
| Types | MANUFACTURER_LICENCE, MODEL_APPROVAL, DRIVING_LICENCE, GARAGE_LICENCE (garage and/or charging point), LICENCE_RENEWAL (subject: a licence of the applicant) |
| Fee first | the application fee (MFR_APP, MODEL_APP, DL_LEARNER, GAR_APP; a renewal: MFR_RENEW, DL_RENEW, GAR_RENEW or CHG_RENEW by the licence's kind) is paid before the form opens; no active fee: the form opens at once |
| Licence fee | after the decision: MFR_LIC, DL_LIC, GAR_LIC (none for a model or a renewal) |
| Model approval | from the manufacturer portal only; chain in 6d-3 |
| Chain (default) | submit → verification (documents) → decision (CRO) → licence fee → issue; an administrator may edit it. **Model approval (X5.3):** submit → document check → committee round → issue (6d-3). **Manufacturer (X5.1, X5.2):** submit → document check (licence verification officer) → committee documents round → committee post-visit round → licence fee → issue (6d-2) |
| Issue | the SYSTEM stage `ISSUE_LICENCE` makes the licence (or extends the renewed one by one validity of its kind), once per application. A new manufacturer's application waits in `AWAITING_ISSUE` for the issuer, or is issued after the payment when `MFR_ISSUE_STEP_ENABLED` is off (6d-2) |
| Per-NID limit | checked at create and at submit for MANUFACTURER, DRIVING and GARAGE (`NID_LIMIT_<KIND>`), for the renewal of a lapsed licence, and again when an appeal reopens a refused application; open applications and active licences both count. A WARN limit or an unreachable hub stays on the application as a flag |
| Documents | required keys per type: setting `LICENCE_DOCS_<TYPE>`; a citizen attaches only files they uploaded; a rejected file must be replaced, and once a newer file replaces it, it no longer blocks the verification |
| Withdraw | while the application fee is due, the form is open, it is returned, submitted or under verification, and while the licence fee is unpaid (other later stages: an officer rejects it); an unpaid fee is cancelled |
| One renewal | one open renewal per licence |
| Who handles it | a licence application has no operating zone (until a module sets one), so only officers whose role is held for all zones get its tasks and see it; a zone- or ward-scoped officer does not (unmapped fails closed). Decided 2026-12-02: they should; not built yet |

## 6d-1. Manufacturer licence application (X5.1, ADR-X41)

| Rule | Detail |
| --- | --- |
| Who | a citizen with a complete profile, online only, up to `NID_LIMIT_MANUFACTURER`; the application fee `MFR_APP` first |
| Form | company with the factory on the map, owners and directors (NID, name, mobile), the first model |
| Model limits | speed limiter ≤ `CHASSIS_MAX_SPEED_LIMITER_KMH`, horn ≤ `CHASSIS_MAX_HORN_DB`, seats 2 or 4; checked on save and again at submit |
| Speedometer | only one on the administrator's list that is active and not past `valid_until`, checked on save and again at submit |
| Papers | setting `LICENCE_DOCS_MANUFACTURER_LICENCE`: NID, trade licence, TIN, BIN, company registration (RJSC), factory deed or rent, fire licence, environment clearance, brochure, quality control plan, battery take-back, photos of the four sides |
| After submit | the verification officer returns it for correction, rejects it or sends it to the committee (6d-2) |

## 6d-2. Manufacturer: committee, visit and issue (X5.2, ADR-X42)

| Rule | Detail |
| --- | --- |
| Documents round | the committee reviews the papers, votes; the chair approves, returns or rejects. No quota yet |
| Factory visit | the member-secretary sets it (at any time) and records from its day whether it took place, but marks it done and starts the factory checklists only after the committee has approved the documents (ADR-X92); the application is `VISIT_SCHEDULED` while it is booked |
| Post-visit approval | needs a visit marked done and passing, signed factory and model-test checklists, signed by members of the deciding committee, on or after that visit and after the last return, with no visit still booked; a return or a rejection needs neither |
| Model test | speedometer readings at 15 and 25 km/h within `SPEEDOMETER_TOLERANCE_PERCENT`; horn and speed limits from settings (6e) |
| Quota | the chair sets the model's chassis quota (1 to 1,000,000) with the final approval |
| Licence fee | `MFR_LIC`; the application is `LICENCE_FEE_DUE` |
| Issue | `manufacturer.issue_licence` (role `licence_issuer`); setting `MFR_ISSUE_STEP_ENABLED` (on). Off: a paid application is issued by the system. Only a paid, waiting application, once |
| What issue makes | the manufacturer organisation and record (seats of the model), the MANUFACTURER licence (person and company), the approved model (APPROVED), the MODEL licence (quota), the `manufacturer_admin` login (set-password e-mail, authenticator at first sign-in). All or nothing |
| Login e-mail | the company contact e-mail of the form. The form accepts any address (ADR-X120); at issue it must not belong to any account, and the issuer gives another only when it cannot be used |
| Company names | at most 150 characters (they name the organisation and the manufacturer) |
| Fee stands | nothing is issued while the `MFR_LIC` invoice is reversed or refunded |
| No committee quota | an application decided without one (X5.1 chain, officer chain): the issuer enters it |
| Quota enforcement | at chassis entry (X5.4, §6d-4) |

## 6d-3. Company renewal, further models, larger quota (X5.3, ADR-X43)

| Rule | Detail |
| --- | --- |
| Who | a user of the company with `manufacturer.apply` (`manufacturer_admin`); online; one open application per renewal, per new model name and per quota increase of a model licence |
| Fee | `MFR_RENEW` or `MODEL_APP`, first, online channels only |
| Renewal | document check and decision (the generic renewal chain); extends the company licence by one validity from the day after its old last day (from today when it has lapsed, X3.1); the manufacturer record takes the new date; a company suspended **because of expiry** becomes active again |
| Expiry | a company whose licence is not valid cannot add or submit chassis and cannot apply for a model or more quota; reminders go to its users (`licence.expiring`) |
| New model | only while the company licence is valid; the model form, seats the company may build, a name not already licensed; document check → committee round → issue. Needs a passed model test; the factory visit and factory checklist only when `MODEL_APPROVAL_REQUIRES_VISIT` is on |
| Larger quota | for a model licence that is active, or closed because its quota was used; the chair's number is **added**; a model test only if the committee starts one |
| Result | the chair sets the quota; new MODEL licence under the company licence, or a larger quota on the existing one |
| Quota used | a model licence whose quota is used up is `CLOSED`; the company sees the remaining quota (chassis entry uses it, §6d-4) |
| Retired | the portal's direct model creation and DSCC's approve/reject (X1.1 S3) |

## 6d-4. Chassis protection (X5.4, ADR-X44)

| Rule | Detail |
| --- | --- |
| Quota | each chassis a manufacturer enters (typed or imported) takes one place on the model licence under its lock; no valid model licence (or a full one) refuses the entry (`CHASSIS_NO_MODEL_LICENCE`, `CHASSIS_QUOTA_FULL`). Given back on draft delete, draft model change and final rejection. DSCC staff records take none |
| Submit | the model licence and the company licence must still be valid |
| Part numbers | motor, controller, battery and speedometer serial and the chassis plate photo, all at entry; an import needs the columns and `<chassis_no>_plate.jpg`. They can be corrected on a draft, not removed (`CHASSIS_COMPONENTS_REQUIRED`) |
| Sale | an APPROVED, AVAILABLE, not frozen chassis; dealer, date (not in the future), invoice number, and either a generated one-time code (`CHASSIS_SALE_CODE_LENGTH`, 10) or the buyer's NID. One current sale; earlier ones stay |
| Sale code | shown once and printed on the invoice PDF of that answer; only its keyed hash is stored; a reprint has no code; a new code stops the old one |
| Failed checks | `CHASSIS_FAILED_ATTEMPTS_FREEZE` (5) refusals with wrong credentials on a free, approved chassis within `CHASSIS_FAILED_WINDOW_HOURS` (24) freeze the chassis; the citizen's answer never changes |
| Frozen | not claimed, picked, reserved, sold, deleted or issued. `chassis.unfreeze` with a reason lifts it and the count starts again; event `chassis.suspicious_attempt` tells DSCC chassis officers and the Police |
| Duplicate number | an application whose chassis or motor number already belongs to another vehicle freezes the chassis |
| Never reused | a registered (USED) chassis is never released, blocked, deleted or claimed again |
| Inspection | the first-registration inspection of an application asks match / differs for each recorded part number; a pass needs all answered (`INSPECTION_SERIALS_REQUIRED`), a failure none; a mismatch fails it and emits `chassis.mismatch` |

### 6d-4a. The switches (X16, ADR-X118)

Master Settings → Chassis. Each row is one setting, read only through `fleet/chassis_policy.py`.

| Switch (`CHASSIS_PROTECT_…`) | When off |
| --- | --- |
| `SALE_CODE` | a citizen finds a chassis by its number alone; every lookup is audited; the sale-code length and the freeze on failed attempts do not apply; a check passed this way ends when the code is asked for again |
| `FREEZE_ON_FAILED_ATTEMPTS` | wrong checks are counted and refused but never freeze (shown under the sale-code switch) |
| `FREEZE_ON_DUPLICATE` | a duplicate number is flagged on the application but the chassis is not frozen |
| `QUOTA` | no place is taken on the model licence beyond what remains (see ADR-X118) |
| `COMPONENTS` | motor, controller, battery, speedometer serial and the plate photo are optional at entry |
| `MANUFACTURER_LICENCE` | a chassis can be picked while the manufacturer's licence is not valid |
| `INSPECTION_SERIALS` | the inspection does not ask the match / differs question per part; a chassis number the applicant typed is always asked for, because nothing else checks it |
| `CHIP` | no chassis chip is required for the inspection, whatever `CHASSIS_CHIP_REQUIRED` says |
| `CHASSIS_ALLOW_UNKNOWN` (default **off**) | a number the master does not have may be typed in, with the red flag `CHASSIS_NOT_IN_MASTER` |

**Always on:** unique chassis and motor numbers; a USED chassis is never picked or claimed again; a freeze already set stays until an officer lifts it; a rejected or disapproved chassis is not selectable; a chassis reserved by another open application is not selectable; every action is audited.

**Unknown chassis path.** Entered with all of chassis number, motor number, manufacturer name, model name, colour, year (1990 to next year) and seats (2 or 4). A number that exists in the master (and is free) is refused with "pick it from the list" for staff and with the neutral refusal for a citizen. The application carries the flag to the verifier, the inspector (who ticks "chassis" after checking the plate), the countersigner and the final approver, who must answer add-to-master or give a reason. Report 18 "Chassis not in the system" lists them.

## 6d-5. Manufacturer reports (X5.5, ADR-X46)

| Rule | Detail |
| --- | --- |
| Production row | one row per (manufacturer, model); the grouping key is the approved model (`approved_model`), not the free-text model field. A chassis with no approved model belongs to no row |
| Quota numbers | `quota_total`, `quota_used` and `quota_remaining` come from the newest MODEL licence of the manufacturer, never from the chassis count (a chassis DSCC staff created takes no quota place). `quota_remaining` is `quota_total − quota_used`, never below zero |
| Chassis counts | `chassis_created` (all rows), `chassis_approved` (`approval_status = APPROVED`), `chassis_sold` (a current sale), `chassis_registered` (the chassis has a vehicle), `chassis_frozen` (`frozen_at` is set) — each the database's own count |
| Model without a licence | it is still listed, with an empty quota (`null`, never a zero), an empty licence number and status |
| Two statuses | a production row carries the model's own status (`model_status`: `PENDING`, `APPROVED`, `REJECTED`, `WITHDRAWN`) beside the licence's status (`licence_status`). A model may be withdrawn while its licence is still active, so the two are shown apart and each has its own filter (`model_status` and `status`) |
| One chassis, one row | the counts are `COUNT(DISTINCT …)` over filtered counts, so a chassis with several sale history rows is still one chassis |
| Who sees what | the DSCC (every manufacturer) and a manufacturer (only the rows of its own organisation). `report.operations` and `page.manufacturer` are needed, but the permission alone is not enough: these rows carry NIDs, so a caller outside the DSCC and the manufacturer organisations — a Police user holding `report.operations`, for instance — gets no row. The same rule holds for the `MODEL_LICENCES` dataset and for the chassis ↔ registration list, and the `CHASSIS` dataset's `owner_nid` and `buyer_nid` columns are empty for everyone else (its four earlier columns stay readable) |
| Chassis ↔ registration | chassis number, manufacturer, model, status, sale date, buyer NID, registration number, owner name and NID, zone and ward. The NIDs are shown in full to those who may read the report (never masked) |
| Which sale | only a current sale (`is_current`) counts. A closed sale is history: clearing the sale code closes it without a successor, and the chassis then has no sale date and no buyer NID — in the list and in the `CHASSIS` dataset alike |
| The check of a chassis (X11) | A citizen's proof that they passed the check holds for the sale it was given for: a new sale code or another buyer ends it, and the vehicle step asks for the check again. A sale code typed by an officer has at least `CHASSIS_SALE_CODE_MIN_LENGTH` letters or digits (6 by default) |
| The builder's datasets | `MODEL_LICENCES` holds the production rows; the `CHASSIS` dataset keeps its four earlier columns and gains the registration and owner columns beside them (a saved definition keeps working) |

## 6d-6. Driving licence: the learner permit (X6.1, ADR-X51, ADR-X52)

| Rule | Detail |
| --- | --- |
| What it is | the **learner permit** only. The `DRIVING_LICENCE` application type is re-purposed from X3.2's fee-first DRIVING licence to the learner permit. The exam (X6.2) and the DRIVING licence issue (X6.3) are out of scope |
| The fee comes after the submit | the form opens **at the creation** (no fee-first gate) and the `DL_LEARNER` invoice is raised by the chain's PAYMENT stage **after** the submit. This is the one licence whose fee does not come first (ADR-X51). `DL_LIC` and the DRIVING licence kind belong to X6.3 |
| The chain | `SUBMIT → LEARNER_FEE (PAYMENT, DL_LEARNER) → VERIFICATION (TASK, licence_verification_officer) → ISSUE (SYSTEM, ISSUE_LICENCE)` |
| The minimum age | `DL_MIN_AGE` (18) from the settings group `settings.dscc.driving` — **not** the gazetted rule `MIN_AGE`, which is the age an *owner* must be (ADR-X55). The age is `Person.age_on(today)` from `Person.date_of_birth` — **never** derived from the NID digits. It is checked **when the application is started and again at the submit and the resubmit** (ADR-X77, XR-2; the counter entry is one transaction, so a refusal leaves nothing behind). A refusal is neutral (`DL_TOO_YOUNG`; `Flag.AGE_CHECK` is raised at the save, because the submit's refusal rolls back its own writes) and the flag is **audited** — a system that flags an applicant as under-age is a write the city may be asked about |
| The per-NID limit | the kind is **DRIVING** (the limit counts the learner permit and, later, the driving licence). `NID_LIMIT_DRIVING` and `NID_LIMIT_DRIVING_MODE` in the `nid_limits` group; checked on create and again on submit |
| The form | two sections — `personal` (name in Bangla and English, father, mother, mobile, e-mail, blood group) and `address` (address, ward, thana, district, post code). Each is saved on its own and may be half filled; the blood groups come from the server's options, never from the browser |
| The papers | `LICENCE_DOCUMENTS` filtered by the setting `LICENCE_DOCS_DRIVING_LICENCE` (nid_copy, photo, medical_certificate by default); `DL_REQUIRE_EDUCATION` and `DL_REQUIRE_TRAINING` add the education and the training certificate |
| The counter | the counter role is **`data_entry_operator`** (`counter_operator` does not exist in the IAM registry, ADR-X21 item 4). The counter entry is the **same application type** with `channel=COUNTER` and `assisted_by` set — not a second type. The person is found by NID or created; the same form, the same age check, the same papers |
| The payment | taken from the counter panel of X2.3 (`payment.record_counter`), not from a second one |
| Verification | the officer sees the applicant **in full** on the staff screen (ADR-X01), the form, the documents and the mock NID portal's result. The check runs itself when the application is **submitted** (the registration workflow does the same), so the officer's screen says "not checked yet" only when the portal could not be reached. Approve issues the permit; return sends it back for information; reject ends it. Return and reject both notify the applicant by SMS |
| The permit | a `LEARNER` licence, valid `LICENCE_VALIDITY_LEARNER` (90 days), number `{CITY}-LRN-{YYYY}-{SEQ:6}` (`LICENCE_NUMBER_PATTERN_LEARNER`), with the photo, the QR and the note **`শুধুমাত্র শেখার জন্য; রাস্তায় যাত্রী পরিবহন করা যাবে না`** / `For learning only; passengers may not be carried on the road.` (ADR-X52) |
| The notifications | `driving.fee_due` (the learner invoice), `driving.returned` (returned for information) and `driving.approved` (the permit issued); audience APPLICANT, channels SMS, EMAIL, IN_APP and PUSH. The context carries no NID, mobile or address |

## 6d-7. Driving licence: the exam (X6.2, ADR-X53)

| Rule | Detail |
| --- | --- |
| What it is | the driving exam that comes **after** the learner permit (ADR-X53). The permit is held while the applicant sits it, so a retake costs nothing and the applicant may sit the exam only while the permit is valid |
| The chain | `SUBMIT → LEARNER_FEE → VERIFICATION → ISSUE (the LEARNER permit) → EXAM (TASK, dl_examiner)`. The driving chain is the **only** licence chain that goes on after the issue: `ISSUED` is terminal for every other licence type, and the chain's policy validator accepts an EXAM after the ISSUE only for `DRIVING_LICENCE` |
| The state waits for a time | the EXAM stage has no entry state: the application stays `ISSUED` (the permit is held) until the examiner books a slot, and only then does it become `EXAM_SCHEDULED`. A state that said "scheduled" before a time was given would be a lie. **XR-2 (ADR-X77):** a recorded sitting ends its booking `DONE`, so the retake can be booked; a retake booking is `EXAM_SCHEDULED` again, and a booking that ends without an attempt goes back to `EXAM_FAILED`. The exam date is today or earlier and not before the permit began (`DL_EXAM_DATE_INVALID`) |
| The exam centre and the slot | the X3.3 engine's own: the centre is an `AppointmentPlace` with the purpose `DL_EXAM`, the time is an `AppointmentSlot` **taken under a row lock**, so two examiners cannot both take the last place (`SLOT_FULL` — the X3.3 engine's own code, not a driving one). A cancelled exam gives the place back |
| The score sheet | the X3.3 engine's `ChecklistRun` of the seeded `DL_EXAM` template: three parts — **written, oral, practical**. Each part must reach the pass mark; a mandatory failure in a part fails the sheet |
| The pass mark | `DL_EXAM_PASS_PERCENT` (60) from the settings group `settings.dscc.driving`, read at use time. The mark that decides a result is the one the **signed** sheet carries, so a later change of the setting never rewrites a result already given |
| The attempt | the signed sheet becomes the application's attempt (`DrivingExamAttempt`): PASS, FAIL or ABSENT. A sheet is recorded **once** (`DL_EXAM_ALREADY_RECORDED`) |
| The retake wait | after a failure the next attempt waits `DL_RETAKE_WAIT_DAYS` (7) days from the exam day (`DL_EXAM_WAIT_NOT_OVER`). After a pass there is no wait |
| The attempt cap | `DL_MAX_ATTEMPTS` (3) attempts in all (`DL_EXAM_ATTEMPTS_EXHAUSTED`). When they run out the application is **rejected** — and the **learner permit stays valid** to its own expiry (ADR-X53): failing the driving test does not stop someone learning to drive, and the applicant may apply again later |
| The permit must be valid | the exam may be sat only while the learner permit is valid (`DL_EXAM_PERMIT_EXPIRED`) |
| An absence | recorded from the appointment's day. With `DL_MISSED_COUNTS_AS_ATTEMPT` **on** (the default) the absence is the next attempt and counts towards the cap; with it **off** nothing is written and the applicant may book again at once |
| The refusal | neutral to the citizen (`DL_EXAM_NOT_ELIGIBLE`, `DL_EXAM_PERMIT_EXPIRED`, `DL_EXAM_ATTEMPTS_EXHAUSTED`, `DL_EXAM_WAIT_NOT_OVER`): the message says the rule, never anything about the person's fitness |
| The notification | `driving.exam_result` (the result of a sitting); audience APPLICANT, channels SMS, EMAIL, IN_APP and PUSH. The context carries no NID, mobile or address |
| The examiner's rights | `appointment.schedule` (the time), `checklist.fill` (the marks) and `page.checklists` (the sheets). The applicant is shown **in full** on the staff screen (ADR-X01) |

## 6d-8. Driving licence: the issue and the lifecycle (X6.3, ADR-X54)

| Rule | Detail |
| --- | --- |
| What it is | the **driving licence** itself: the fee after the exam, the issuing officer's decision, the licence with its photo, its QR and its note, and everything that happens to it afterwards (renewal, suspension, reinstatement, cancellation, expiry) |
| The chain | `SUBMIT → LEARNER_FEE → VERIFICATION → ISSUE (the LEARNER permit) → EXAM → LICENCE_FEE (PAYMENT, DL_LIC, entry LICENCE_FEE_DUE) → DECISION (TASK, dl_issuing_officer, entry AWAITING_DECISION) → ISSUE_LICENCE (SYSTEM, entry ISSUED)`. The driving chain is the **only** one with **two** issuing steps |
| The licence | a `DRIVING` licence (`licensing.Licence`), valid `LICENCE_VALIDITY_DRIVING` (60 months — five years), numbered `{CITY}-DL-{YYYY}-{SEQ:6}`, with the holder's photo and a QR that resolves to the licence's own profile; no note about other licences (ADR-X90) |
| The issue is idempotent | an application that already has its DRIVING licence gets **that** licence back; a repeat of the stage never issues a second one. The issuer finds the licence by **kind**, never by the application alone (the application carries two licences) |
| The fee must stand | the `DL_LIC` invoice must be **paid**. A reversed or refunded payment stops the issue (`DL_FEE_NOT_PAID`) — the licence is never issued against money that came back |
| The learner permit is closed | the issue closes the learner permit (`ACTIVE → CLOSED`, the reason `DL_SUPERSEDED_BY_DRIVING_LICENCE`, with a `CLOSED` event). The permit stays **readable** — in the citizen's licence list, on the driving licence's page and in its own PDF, which then says "closed". The driving licence is the only live one |
| The disapproval | a **rejection rejects the application** and the **learner permit stays valid** — the same shape as ADR-X53 (a failed exam rejects the application but the permit stays valid). The reason is recorded on the rejection and the applicant is notified; they may apply again later |
| The driver profile | the applicant gets a driver profile (created if missing) and the licence is shown on it — the profile page carries the licence's number, its expiry and its status |
| The renewal | `LICENCE_RENEWAL` with the fee `DL_RENEW` (1000). The chain is the generic licence chain — **no exam and no retest**. The renewal extends the licence by `LICENCE_VALIDITY_DRIVING` (60 months) **from the day after its last valid day**; the licence keeps its issue day (the X3.2 semantics — `renew()` extends `valid_until` in place) |
| The medical certificate | the setting `DL_RENEWAL_REQUIRES_MEDICAL` (on) makes the medical certificate a **required** paper of a driving licence renewal: without it the submit is refused (`DOCUMENTS_MISSING`). With it off the paper is optional |
| The suspend, the reinstatement, the cancellation | the X3.1 actions on the driving licence, unchanged: `suspend()` with a reason, `reinstate()`, `cancel()` with a reason, and the expiry job. A cancelled licence is no longer valid and the assignment rule refuses its holder |
| The assignment rule | the setting `DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT` (off) makes `fleet.services.assign_driver` refuse a driver who holds no **valid** DRIVING licence when it is **on**. The refusal is neutral and audited; with it off a licence is not needed |
| The retirement of the old card | the legacy W9.2 driver card (`DRIVER_CARD`, `person_driver_licence`) is retired **for new work only**: the type can no longer be created (`DRIVER_CARD_RETIRED`, `APPLICATION_TYPE_RETIRED`), its policy is **closed, not deleted** (the applications already on the way keep their steps), and the old rows and the old PDF stay **readable**. The `DriverProfile` model is **kept** — it is the profile the new licence links to |
| The notification | `driving.licence_fee_due` (the `DL_LIC` invoice) and `driving.licence_issued`; audience APPLICANT, channels SMS, EMAIL, IN_APP and PUSH. The context carries no NID, mobile or address |
| The examiner's pass mark per section | the follow-up **L4** of X3.3, settled here: a `DL_EXAM` template published **without** a section pass mark used to pass everybody. The shared checklist engine now falls back to the kind's own setting (`SECTION_PASS_FALLBACK`), so a section with no mark of its own is judged by `DL_EXAM_PASS_PERCENT` |

## 6d-9. Garage and charging point licence: the application and the verification (X7.1, ADR-X56)

| Rule | Detail |
| --- | --- |
| What it is | one application (`GARAGE_LICENCE`) covers a garage and/or a charging point. The fee (`GAR_APP`) is **first**; the form opens after it is paid; the applicant fills the module's own form (five sections); the papers are attached; the DSCC verifies |
| The chain | `SUBMIT → VERIFICATION (TASK, licence_verification_officer, gate DOCS_VERIFIED, entry UNDER_VERIFICATION, done AWAITING_ISSUE) → SITE_VISIT (TASK, garage_inspector)`. The visit, the CRO's decision, the `GAR_LIC` fee and the licences are **X7.2** (REVISION_X §8.4 items 3 and 4). The site-visit step has **no** entry state: the application waits in `AWAITING_ISSUE` until the inspector books the date |
| The ticks | `wants_garage` and `wants_charging` — **at least one** (`GAR_NO_LICENCE_KIND_REQUESTED`). The ticks decide which sections the form asks for: a garage-only application is not asked for the chargers, and a charging-only application is not asked for the capacity |
| The form | the module **owns** it (`apps/garage/application_form.py`), because the gazetted facts of Rules 11, 14 and 15 are its own. The engine still owns the save, the submit, the documents and the state. Each section is saved **on its own** and may be half filled; the submit checks every section again (`GAR_FORM_INCOMPLETE`, `GAR_FORM_INVALID` with `data.fields`) |
| The premises | the pin on the map gives the ward (`geo.place_services.resolve_ward`); a **manual ward needs a reason** (`GAR_WARD_OVERRIDE_REASON_REQUIRED`) — the same rule as the registration's |
| The papers | the setting `LICENCE_DOCS_GARAGE_LICENCE` (nid copy, trade licence, ownership deed, fire safety, the front and inside photos, the electricity meter, the Government's approval) **plus** the garage's own papers. The **charging station's** papers (`electricity_meter`, `government_approval`) are required **only** when the charging tick is on; before the form is filled the tick is unknown, so both sets are required |
| The per-NID limits | the application takes a place of the **garage limit** and/or the **charging limit** — one application, two kinds of limit. The module registers its own rule (`licence_apps.register_limit_kinds`); the engine reserves each kind in turn and the first one that blocks refuses. The charging counter was missing before X7.1 (`person.nid_limits` now registers `CHARGING`) |
| The counter | `application.create_counter` registers the applicant by NID, creates the application and its `GAR_APP` invoice; the counter fills the **same** form the citizen fills, attaches the papers and submits. The form opens only after the fee is paid — the counter takes the fee at the payment panel |
| The officer's panel | `/garage/verification/{id}/` shows the applicant **in full** (no masking — ADR-X01), the ticks, the form, the papers, the **NID check** against the mock portal and the missing papers |
| The notifications | `garage.fee_due` (the `GAR_APP` invoice), `garage.returned` (the verification step returns the application) and `garage.approved` (the verification step is approved). The context carries no NID, mobile or address |
| What is **not** built | the site visit's own screen and checklist, the CRO's decision, the `GAR_LIC` fee, the licences and their PDFs — **X7.2** |

## 6d-10. Garage and charging point licence: the visit, the decision and the licences (X7.2, ADR-X58)

| Rule | Detail |
| --- | --- |
| The tail of the chain | `SITE_VISIT (TASK, garage_inspector) → DECISION (TASK, cro, entry AWAITING_DECISION) → LICENCE_FEE (PAYMENT) → ISSUE (SYSTEM)`. The decision's gates are `VISIT_DONE` (the visit happened) and `CHECKLISTS_PASSED` (the site's checklist was signed and passed). The **gate failures are shown before the click** (`gate_failures` in the review payload) |
| The site visit | the inspector's own list is `/garage/site-visit/applications/`; opening an application shows the shared X3.3 **appointment panel** (the booking) and the shared X3.3 **checklist panel** (the site's own checklist, `GARAGE_SITE` and/or `CHARGING_SITE` by the ticks). The applicant is shown **in full** (ADR-X01) |
| The licence fee | **one invoice** carries the lines `GAR_LIC` and/or `CHG_LIC` by the application's ticks (`engine.register_fee_lines` / `fee_lines_of` — the module answers with its own fee lines). The fee is invoiced **after the decision**, not at the application |
| The fee must stand | a payment reversed or refunded after it moved the application on **stops the issue** (`GAR_FEE_NOT_PAID`) — the same rule as the learner permit's |
| The licences | one per kind asked for: `GARAGE` and/or `CHARGING`. The number and the 12-month validity come from the settings (`LICENCE_VALIDITY_GARAGE`, `LICENCE_VALIDITY_CHARGING`); the subject of the licence is the place. The issue is **one transaction** and **idempotent**: a repeat of the stage returns the same licences and places, and a failure anywhere leaves neither a licence nor a place behind |
| The places | the geo `Garage` and the geo `ChargingPoint` are created **with** the licences, status `APPROVED`, each carrying its licence's number and last day. A garage that also holds a charging point carries the charging licence's number and last day in its two charging columns (that pair of columns is the link between the two places — there is no foreign key) |
| The renewal | the generic one (`LICENCE_RENEWAL`, the fees `GAR_RENEW` / `CHG_RENEW`, `licensing.services.renew`), but the **place follows the licence**: the garage's (or the charging point's) own last day is the licence's last day, and a garage that holds the charging point carries the charging licence's new last day too. The hook runs inside the renewal's transaction, so a failure there fails the renewal |
| The expiry | the nightly `licensing.daily` job expires the licence and emits the generic `licence.expired`; the module listens and adds its own `garage.licence_expired`, so the owner's message names the garage. The **date-driven** part: the place's `licence_valid_to` is the mirror of the licence's last day, so a garage whose licence has ended is **hidden from new applications** (`geo.selectors.pickable_garages`) and the **vehicles linked to it are flagged** on the officer lists (`fleet` annotates the last day; the serializer turns it into `garage_licence_expired`) — both are right **before** the nightly job runs |
| The notifications | `garage.licence_fee_due` (the licence fee is due after the decision), `garage.licence_issued` (the licence itself) and `garage.licence_expired` (the licence ended) join `garage.fee_due`, `garage.returned` and `garage.approved`. The context carries the application number, the fee, the licence number, the kind and the last day — no NID, no mobile, no address |
| What is **not** built | the module has no title or note of its own for the licence PDF (the generic X3.1 one is used); a garage licence is not a vehicle, so it counts towards no hub quota; the counter page still points at the shared payment panel of X2.3 |

## 6d-11. The garage licences in the registration and on the map (X7.3, ADR-X59)

| Rule | Detail |
| --- | --- |
| No manual garage creation | REVISION_X §2 item 6: a garage comes only from a licence application. `POST /geo/garages/` is **refused** (403 `GARAGE_CREATION_RETIRED`); the officers' screen has no "new garage" button for the garage kind. The **charging point** and the **parking area** keep their manual creation — the rule names the garage |
| The licence columns are read-only | the garage's own `licence_no` / `licence_valid_to` and its two charging columns are the **mirror** of the licences: the licence module writes them and the renewal hook keeps them in step. They are not writable by hand. The charging point and the parking area keep their typed licence columns |
| Only licensed garages are picked | REVISION_X §8.6: "Only licensed, not-full garages can be chosen". The **licence decides** — its status and its days — not the place's mirror column: a garage with no licence, or a suspended, cancelled, expired or closed one, is out of the picker **even when its mirror column still shows a free day**. The date-driven hiding of X7.2 still holds on its own |
| The write path too | a typed `garage_id` cannot slip past a hidden garage: the zone/garage step refuses it (`GARAGE_LICENCE_INACTIVE`), and the citizen's refusal stays **neutral** (rule 19). A vehicle may only be linked to a garage that holds a live licence (`fleet.services.assign_garage`); the licence is read on **today**, so a backdated link still needs a garage licensed now |
| The licence's number is shown | where the old approval number would have been (G4-6): the garages list (with a chip for a non-active status), the registration picker, the officer's garage options, the citizen's garage list and the map's marker tooltip. The map colours the markers by the licence's status — a licensed garage keeps the zone colour, a suspended one is amber, an expired or unlicensed one is grey — and shows the free places |
| The demo places | the demo garages and charging points that the seed made by hand would be unusable (no licence → not pickable), so the data migration `geo.0010` gives them one — a demo owner (a garage licence needs a **person**), a number from the settings, 12 months, an `ADOPTED` event and a QR. It is **idempotent** (the `GEO_PLACE:<KIND>:<id>` reference is the marker) and **reversible**. Only the **sample** places are adopted: the places that came in through the field-data import earn their licence through the licence application |
| The hub report | the garage module's issuer calls `nid_limits.report_later` for the applicant when the licence is issued, so the hub's per-NID count for that person now says so (the report runs after the transaction commits) |

## 6d-12. Text messages and the one-time code (X8.2, ADR-X64, ADR-X65, ADR-X66)

| Rule | Detail |
| --- | --- |
| Every e-mail event sends a text too | the short text next to the e-mail, for **all 84** events that send an e-mail (and for `manufacturer.decided`, which is text-only). The recipients who get the e-mail are the ones who get the text: the seed adds the SMS channel to the rules that already carry the e-mail, and **only adds** — an administrator's own choice of channels survives a re-run. This **overrides REVISION_X §9**, which had the text only for the key events; the per-event switch `SMS_ENABLED_<EVENT>` lets one event be turned off |
| A recipient who is told for information only is not texted | the **vehicle owner** in a traffic case where somebody else pays (X4.1) is told the case as a record, but a text message on the phone of a person who owes nothing is a nuisance at best and a privacy problem at worst. Such an audience keeps the e-mail and loses the text — `INFORMATION_ONLY_AUDIENCES` in `apps.notify.enums`, and the notification matrix refuses to give such a rule the SMS channel |
| The text is short | `SMS_MAX_CHARS` (60) **including** the `DSCC:` prefix — that is what the gateway charges for. The limit is a setting, not a constant |
| A number is never cut | the cut happens at a **word boundary** and keeps every run of digits whole, so an application number, an amount or a date is never broken — a cut number is one the citizen cannot type. A number that alone exceeds the limit is kept whole rather than cut |
| A reason that is too long gives way | the **reason** an officer wrote when an application was sent back is free text: it can be longer than a text message. When the message does not fit, the reason is shortened to the room that is left — cut at a word boundary, never inside a number — so the application number always survives. The **whole** reason stays in the e-mail, in the app and in the portal |
| No link in a text | the citizen opens the portal to see the details; a link would be cut and would stop working |
| The text lives in the template | so an administrator can edit it in Settings → Notifications. `Template.is_edited` is set when the editor saves a change, and the seed **never** overwrites an edited row (`--reset` does, on purpose) |
| The text is English for now | the gateway carries ASCII only, and a Bangla message costs more. The Bangla column holds the English text; an administrator can replace it when the gateway grows Unicode |
| The code at registration comes by the channel the citizen chose | the sign-up screen asks SMS or e-mail, and the chosen channel is stored on the code. Without a choice the channel is taken from the contact itself (an address is an e-mail, a number is a text). Only the chosen channel is used |
| A new code kills the older one | a code that was replaced cannot verify — the older open rows are marked used when the new code is issued (not merely shadowed by the newest) |
| The code's limits | valid `OTP_TTL_MINUTES` (10) minutes; locked after `OTP_MAX_ATTEMPTS` (5) wrong tries; not re-sent before `OTP_RESEND_SECONDS` (60); at most `OTP_MAX_PER_HOUR` (5) per contact and `OTP_MAX_SMS_PER_PHONE_PER_HOUR` (5) per phone per hour; `OTP_MAX_PER_IP_PER_HOUR` per address |
| The answers are the same | whether or not the account exists — the endpoint cannot be used to find out who has an account |
| The staff login is untouched | Keycloak password and TOTP, as before. A **login** code by text is **not** built: Keycloak's citizen flow uses the built-in e-mail authenticator, and a text code would need a custom provider (see the gap) |
| The gateway's fault is not ours | a wrong key or an empty account stops the retrying and tells the administrator — **at most once an hour**. A wrong number or a blank message is permanent (no retry). A network error or a 5xx is retried with a back-off (1, 5, 15 minutes) |
| The log is a record | the SMS log shows the phone in full (ADR-X01) and shows a one-time code as "OTP (hidden)". There is **no resend button**: a message is never sent again from the log |

## 6e. Appointments and scored checklists (X3.3, ADR-X33)

| Rule | Value |
| --- | --- |
| When | only while a licence application is under review (submitted and not ended) |
| Purposes | DL_EXAM (driving; a published slot only), FACTORY_VISIT (manufacturer, model), SITE_VISIT (garage, charging); a visit may take a free date |
| Slots | capacity per slot, never exceeded; published by weekday and time (public holidays skipped); a slot with scheduled appointments cannot be closed; a closed slot can be opened again (publishing the same time does not) |
| One at a time | one scheduled appointment per application and purpose; done or missed only from its day; cancel needs a reason |
| Application ends | withdrawn, rejected or cancelled: its scheduled appointments are cancelled and the places freed |
| Checklists | by licence kind: factory and model test; driving exam; garage and charging site. One draft per application and kind |
| Scoring | yes/no: weight for yes; score: score × weight; number: weight inside the limits; text: not scored. A mandatory failure fails the section; a section needs its pass mark; the run needs every section and the overall mark |
| Limits | read when signing: horn `CHASSIS_MAX_HORN_DB`, speed `CHASSIS_MAX_SPEED_LIMITER_KMH`, speedometer 15 and 25 km/h ± `SPEEDOMETER_TOLERANCE_PERCENT`, driving exam every part ≥ `DL_EXAM_PASS_PERCENT`; stored with the result |
| Signing | needs every mandatory answer and required photo; a signed run cannot change; a new template version never changes an old run |

## 6f. Licence committees (X3.4, ADR-X34)

| Rule | Value |
| --- | --- |
| Who reviews | one active committee per purpose: manufacturer licences, model approvals. A round with no active committee waits for one |
| Seats | one chair, one member-secretary, any number of members; users of the Committee, City Corporation or Police organisations with a committee role; ended, never deleted |
| Accounts | the super admin and the DSCC administrator create Committee users and grant, change or end committee roles; nobody else |
| Licence chains | applicant's submit → decision (officer or committee) → licence fee where the type has one → issue; a policy of any other shape is refused |
| Who sees votes | the committee's members, and officers who may open the application, before and after the decision |
| Stage | a COMMITTEE stage of the approval chain (code `COMMITTEE_DOCUMENTS` or `COMMITTEE_POST_VISIT`) opens a round and waits for the chair |
| Votes | every sitting member (chair and member-secretary too): approve, reject or return; remarks required to reject or return; changeable until the chair decides |
| Quorum | `COMMITTEE_QUORUM_PERCENT` (50) of the sitting members, in whole members; only sitting members' votes count |
| Decision | the chair only; may go against the majority. Remarks required for a rejection, a return, or a decision that is not the approval the most voted for; a rejection needs at least `REJECT_REASON_MIN_CHARS` characters (20 by default, the same setting as an officer's rejection) and the applicant sees it |
| Effect | at once: approve finishes the stage; reject refuses the application (appealable: a new round); return sends it to the applicant and the resubmission opens a new round |
| Member-secretary | sets or moves the factory visit from the latest round (every sitting member is put on it; other officers and the place stay), attaches papers, closes the decided round |
| Seat ended | off the committee's scheduled visits; nothing opens through the old assignments |
| Committee retired | not while it has open rounds; all its seats end; using it again seats nobody |
| Minutes | PDF with every member, vote and remark, the quorum, the decision, the papers and the chair's signature block, as stored at the decision |

## 6g. Smart plates and chassis chips (X13, ADR-X111 to ADR-X116)

- **A chip proves a thing, a plate binds a thing.** A chassis chip (NTAG 424 DNA) is issued to a manufacturer within the **model licence quota** (`quota_total`, never more), with DSCC-given chassis numbers when `CHASSIS_NUMBER_ASSIGNED_BY_DSCC` is on (pattern `CHASSIS_NUMBER_PATTERN`). The allocation is handed over by DSCC and received by the manufacturer (both signed) before any chip can be installed. A model approved on or after `CHASSIS_CHIP_REQUIRED_FROM` cannot enter a chassis without an installed chip.
- **The fitness inspection passes the chip only when** the tap is authentic, the counter is fresh, the tamper loop is **closed** (whatever `TAG_TAMPER_POLICY` says for other tags) and the chip is bound to **this** application's chassis. Any other result fails the inspection, freezes the chassis and raises `chassis.chip_mismatch`. A tap that proves nothing (a replay, a garbled address, the wrong kind of chip) is a retry, never a pass and never a freeze.
- **A cloned tag is blocked** (`TAG_CLONE_ACTION`): a wrong MAC or a counter that goes backwards. A counter that jumps by more than `TAG_COUNTER_MAX_JUMP` is flagged only. A UHF answer needs no secret to garble, so it alerts and never blocks.
- **A smart plate** (QR + NFC + UHF, optionally a body tag, `BODY_TAG_REQUIRED`) is ordered at issuance or at handover (`PLATE_BIND_AT`) once smart plates are on (`SMART_PLATE_FROM`). It is bound to its registration when it arrives, and the **handover waits** for the three-way check (plate QR, plate NFC, chassis chip when the chassis has one) of a new **or a replacement** order. A registration with no order is an **old plate**; those past `SMART_PLATE_DEADLINE` are called in.
- **Levels of a check:** QR only ("RFID not checked"), QR + plate NFC (genuine, unmoved), QR + plate NFC + chassis chip (this plate belongs to this vehicle). A duplicate plate blocks the old tags. A mismatch, a clone, an open loop and a blocked or retired plate on the road alert (`plate.mismatch`, `tag.clone_suspected`, `tag.tamper_open`) to the roles in `TAG_ALERT_ROLES`.
- **A reader read** is judged by the rules in the Police settings (`READ_RULE_*`): unknown or blocked tag, registration not in force, fitness expired, fines due at or over `ENF_READ_ALERT_MIN_DUE`, a moved plate, a clone by distance and time. A read never closes or lowers an event; only a person does. An unproven read never clears a mismatch.
- **A citizen** is told one neutral line about a problem at inspection and never why; no tag or reader endpoint is open to a citizen.

## Manufacturers, garages and charging stations, driver licences — as built (30 Nov 2026)

The rules above describe what is wanted. This section says what the system does today.

### Manufacturers and chassis (W4.1, W4.2: built, audited)

- A manufacturer needs a licence number, an expiry date and its allowed seats (2, 4). Chassis are added and submitted only while the licence is valid and the maker ACTIVE; an hourly job suspends expired makers. **X3.1 (ADR-X31):** the licence is a MANUFACTURER record of the licensing engine; the number and date on the maker are its mirror, and a suspended or cancelled licence record also stops chassis work; the holder is told by the licence events (`licence.expiring`, `licence.expired`).
- A chassis above `CHASSIS_MAX_SPEED_LIMITER_KMH` or `CHASSIS_MAX_HORN_DB` cannot be submitted.
- Submitted → verification officer (verify / return / reject) → CRO (approve / disapprove); rejected and disapproved are final; a reason is required to return, reject or disapprove. Only an APPROVED, AVAILABLE chassis of a licensed maker can be picked, also when its id is posted directly.
- No deadline or escalation exists for the two review steps.

### Garages and charging stations (W9.1: partly built)

| Rule | State |
| --- | --- |
| Zone and ward from the map pin; a manual ward needs a reason | enforced |
| Only APPROVED garages offered to citizens; suspended or closed garages cannot be assigned | enforced |
| Operating zone = garage's zone (`ZONE_SOURCE=GARAGE`) | enforced |
| `GARAGE_BLOCK_AT_CAPACITY` (on) refuses a new primary vehicle in a full garage, under the garage row lock | enforced (X1.2) |
| A place is freed when its application is cancelled, rejected, withdrawn or expires and no other application on the vehicle is open | enforced (X1.2, audit X1) |
| Charging licence and charging-point licence expiry | stored and shown; **nothing acts on it** |
| Approval number; checked photos | **not built** |
| Garage licensing | application type exists, no workflow (later phase) |
| May a pending garage reach registration? | **no**: the final approval and issuance need an APPROVED garage; the vehicle page links only approved garages (X1.2, audit X1) |

### Driver licence (W9.2: server only) — **RETIRED for new work in X6.3 (ADR-X54)**

- Counter application by a user with `driver.apply_licence`; the driver must be eligible; the items of `DRIVER_LICENCE_REQUIRED_ITEMS` (none by default) must be present; one open request and one active, unexpired licence per driver.
- One officer approval issues `DL-YYYY-NNNNNN`, valid `DRIVER_LICENCE_VALIDITY_MONTHS` (12) months, with a PDF.
- **No fee is configured.** Expiry does not change the status or the PDF; there is no suspension or renewal; there is no screen and no citizen application. A driver identity card (P2.4) is a different thing and works.
- **X6.3 retires this for new work.** It is a parallel system, not the DSCC driving licence (which is `licensing.Licence` of the kind `DRIVING`, X6.3). The type can no longer be created (`DRIVER_CARD_RETIRED`, `APPLICATION_TYPE_RETIRED`), its policy is **closed, not deleted**, and the old rows and the old PDF stay **readable**. The `DriverProfile` model is **kept** — it is the profile the new licence links to.

## Citizen account management (X9.3)

- A mobile account's Keycloak username is its local mobile; changing the mobile changes the username, and the citizen signs in with the new number at once. The new contact counts as verified by the officer (named in the audit); the old contact is told. The date of birth taken from a verified NID cannot be edited.
- Lock logs the citizen out and blocks sign-in; unlock restores it. A temporary password forces a change at the next sign-in. Relinking keeps the old link in the history.

## What the citizen does next (X9.4, ADR-X79)

One function, `citizen/next_actions.next_action(application)`, answers "what happens next" for every application type from the **workflow state**. The list, the tracker, the dashboard card "আপনার করণীয়" / "Your to-do", the officer's "waiting for" panel and the e-mails all use it; no screen keeps its own status list. The words are the state's wording in `workflow/enums.STATE_INFO`; the code, the party being waited for and the button come from this table. A state with no row answers `WAIT_DSCC` and logs a warning (a test fails if a state has no row). A fee state with nothing open to pay answers `WAIT_DSCC` (the fee is not raised yet, or was paid a moment ago). Three facts change the row below: an unanswered question of an officer gives `ANSWER_QUESTION` (CITIZEN), because the officer's clock is stopped until the answer; an inspection time the citizen has asked for gives `WAIT_POLICE` until the police confirm it; an inspection that has begun gives `WAIT_POLICE`.

| State | Words | Next action | Waiting for |
| --- | --- | --- | --- |
| `DRAFT` | Draft | `FILL_FORM` | CITIZEN |
| `FORM_BOUGHT` | Form bought | `FILL_FORM` | CITIZEN |
| `FITNESS_FEE_DUE` | Fitness fee due | `PAY_FEE` | CITIZEN |
| `FITNESS_FEE_PAID` | Fitness fee paid | `BOOK_APPOINTMENT` | CITIZEN |
| `INSPECTION_SCHEDULED` | Inspection scheduled | `ATTEND_APPOINTMENT` | CITIZEN |
| `FITNESS_FAILED` | Fitness failed | `BOOK_APPOINTMENT` | CITIZEN |
| `AWAITING_COUNTERSIGN` | Awaiting countersign | `WAIT_POLICE` | POLICE |
| `FITNESS_COMPLETED` | Fitness completed | `WAIT_DSCC` | DSCC |
| `REGISTRATION_FEE_DUE` | Registration fee due | `PAY_FEE` | CITIZEN |
| `REGISTRATION_FEE_PAID` | Registration fee paid | `WAIT_DSCC` | DSCC |
| `UNDER_DSCC_VERIFICATION` | Under {city_short_en} verification | `WAIT_DSCC` | DSCC |
| `RETURNED` | Returned for correction | `ANSWER_RETURN` | CITIZEN |
| `AWAITING_FINAL_APPROVAL` | Awaiting final approval | `WAIT_DSCC` | DSCC |
| `REJECTED` | Rejected | `REJECTED_APPEAL` | NONE |
| `APPEALED` | Appealed | `WAIT_DSCC` | DSCC |
| `REGISTERED` | Registered | `WAIT_DSCC` | DSCC |
| `READY_FOR_COLLECTION` | Ready for collection | `COLLECT` | CITIZEN |
| `COLLECTED` | Collected | `DONE` | NONE |
| `CANCELLED` | Cancelled | `DONE` | NONE |
| `WITHDRAWN` | Withdrawn | `WITHDRAWN` | NONE |
| `APP_FEE_DUE` | Application fee due | `PAY_FEE` | CITIZEN |
| `FORM_OPEN` | Form open | `FILL_FORM` | CITIZEN |
| `SUBMITTED` | Submitted | `WAIT_DSCC` | DSCC |
| `UNDER_VERIFICATION` | Under verification | `WAIT_DSCC` | DSCC |
| `UNDER_COMMITTEE_REVIEW` | Under committee review | `WAIT_COMMITTEE` | COMMITTEE |
| `VISIT_SCHEDULED` | Visit scheduled | `ATTEND_APPOINTMENT` | CITIZEN |
| `EXAM_SCHEDULED` | Exam scheduled | `ATTEND_EXAM` | CITIZEN |
| `EXAM_PASSED` | Exam passed | `WAIT_DSCC` | DSCC |
| `EXAM_FAILED` | Exam failed | `RETAKE_EXAM` | CITIZEN |
| `AWAITING_DECISION` | Awaiting decision | `WAIT_DSCC` | DSCC |
| `LICENCE_FEE_DUE` | Licence fee due | `PAY_FEE` | CITIZEN |
| `AWAITING_ISSUE` | Awaiting issue | `WAIT_DSCC` | DSCC |
| `ISSUED` | Licence issued | `DOWNLOAD_LICENCE` | NONE |

The button goes to: the invoice's payment page for `PAY_FEE`, `/licences` for `DOWNLOAD_LICENCE`, the licence application page for a licence type, the wizard for a draft, otherwise the application page. The amount and the due date of `PAY_FEE` come from the open invoice; an appointment shows the booked day and place. Only `CITIZEN` rows appear on the dashboard. Never an officer's name or an internal remark.

## DSCC Ride: fares (RD1.1, ADR-RD-04, ADR-RD-05)

Hiring an e-rickshaw at the fare DSCC sets. Spec: `rideapp/docs/RIDE_SPEC.md`. The numbers live in the **tariff versions** (`ride_tariff`), the limits in the settings group "ই-রিকশা যাত্রা" (`RIDE_*`); none is in the code.

1. **One calculation** (`ride/fares.py:quote`) for the homepage, the app and later the trip:
   `max(base_fare + per_km × max(0, km − base_km), min_fare) × night × zone + booking_fee + prebook_fee`, then rounded **up** to 1, 5 or 10 taka. The kilometres are not rounded before the calculation.
2. **Night** runs from `night_start` (included) to `night_end` (not included) at the pickup time in Dhaka, also across midnight. The same start and end mean no night rate. The **zone multiplier** is that of the pickup's zone (0.5 to 5).
3. **Versions.** A draft can be changed. An approved version never can: a new version replaces it from its own date and time. The version in force is the approved one with the latest start that is not after the pickup time. A start in the past counts from the moment of approval, so no past fare changes.
4. **Second person.** While `RIDE_TARIFF_TWO_PERSON` is on, whoever wrote or last changed a draft cannot approve it. A draft or a version that has not started can be put aside; the one in force cannot.
5. **Refused, with the reason in plain words:** the same place twice, nearer than `RIDE_MIN_M`, farther than `RIDE_MAX_KM`, a start or an end outside the open service areas, more than `RIDE_MAX_PARTY` people, a booking earlier or later than allowed, no tariff for that time.
6. **Distance** is the road distance of DSCC's own routing server. When it does not answer in 2 seconds, or none is set, it is the straight line × `RIDE_ROAD_FACTOR`, marked "estimated distance".
7. **A quote** given to a person of the app is stored with its tariff version, its breakdown and its end (`RIDE_QUOTE_TTL_S`): a later tariff never changes it. The fare box of the homepage stores nothing.
8. **The homepage's fare box** shows when `RIDE_ENABLED` and `RIDE_HOMEPAGE_FARE_BOX` are on and a tariff is in force.

## DSCC Ride: drivers (RD1.2, ADR-RD-01)

1. **Licence.** The driver gives the number and the birth date of a DSCC driving licence that is in force; a code goes to the mobile on the licence. One person drives under one account.
2. **E-rickshaw.** It must be registered and active, not held (a frozen chassis), fit (`RIDE_BLOCK_IF_FITNESS_EXPIRED`), without unpaid fines (`RIDE_BLOCK_IF_UNPAID_FINES`) and of a zone in service.
3. **Owner's consent.** A code goes to the owner's mobile with the driver's name and licence. No code when the driver is the owner, or is the registered driver and `RIDE_SKIP_OWNER_OTP_FOR_REGISTERED_DRIVER` is on. The consent lasts `RIDE_VEHICLE_LINK_DAYS` (0 = until taken back) and ends when the e-rickshaw is sold.
4. **Several drivers** may drive one e-rickshaw, and a driver several e-rickshaws.
5. **Approval** is automatic with `RIDE_DRIVER_AUTO_APPROVE` when every check passes; otherwise an officer approves. States: waiting → approved or refused; approved → suspended → approved; refused → approved. Every decision of an officer needs a reason, which the driver reads.
6. **Before every shift** the same checks run again (`onboarding.problems`).
7. **The owner ends the consent** in the citizen portal (My e-rickshaws) or at the counter; it counts at once.
8. **A suspension follows the person** when the account is deleted and opened again.

## DSCC Ride: trips (RD1.3, ADR-RD-02)

Seconds, distances and switches are settings (Master settings → Ride); fees come from the quote's tariff.

- **States** change only in `ride/transitions.py` (`NEXT`), each with a history row. One trip under way per rider, driver and e-rickshaw.
- **Search:** the nearest free drivers with enough seats who pass every check of RD1.2, several at the same time; the first accept wins. Then farther out, nobody twice, until the time is over: no driver.
- **Positions** are refused when rougher than 100 m, faster than 60 km/h or outside the service area; older than 30 s, a driver is asked nothing.
- **Arrived** within 150 m of the pickup. **Start** with the rider's PIN, five tries. **Waiting** is charged per whole minute after the free ones; quote and waiting together are rounded up as the tariff says. The trip is complete with "fare collected".
- **Cancelling:** the rider pays only after the driver arrived and waited the free minutes (shown as owed, never blocks a hire). A driver within 60 s of accepting sends the trip back to the search; later it ends. The office may cancel with a reason.
- **Bookings:** a driver may take one beforehand, never two within an hour; giving one back in the last hour is recorded. At its time it goes to that driver, or to a search.
- **Routes** are deleted after `RIDE_ROUTE_RETENTION_DAYS`, unused quotes after a day (nightly).
