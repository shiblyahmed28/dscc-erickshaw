# Revision R — DSCC change request (November 2026)

> **Revision X (`docs/REVISION_X.md`) and Revision W change this file; where they differ, Revision X wins.**

> **Superseded in part by Revision W (2026-11-25), see `docs/REVISION_W.md`.** Still valid: geography, areas, colour zones, login-only QR, chassis master, mock NID, VAT/Tax and Mushak, number format, plate and card layouts. Replaced: the owner information change (R6.1 → W8.1), the registration-fee timing (R7.1 → W7.1), the seat default (retired in W0.2) and print fees on first issue and renewals (free from W0.2).

_(The `docs/prompts/R*.md` and P prompts named in this file were removed in X0.3; git tag `pre-X` has them.)_

DSCC asked for new features after Phases 0–4.1 and 5.1–5.2 were built. This file is the **source of truth** for the change. Every R prompt (`docs/prompts/R*.md`) and every amended original prompt follows it. Where it conflicts with older docs, this file wins; R0.1 updates the older docs.

The whole system is a **demonstration**. All existing data is demo data and is removed in R0.1. Nothing needs backward compatibility.

## Decisions (from the DSCC/owner Q&A)

### Geography
- **R-D1** Use **4 colour zones** (Purple, Green, Blue, Orange) from the DSCC E-Rickshaw Zone Map (Urban Planning Dept, Nov 2026) as the operating zones (officer scope, plate zone part, dashboards). The 10 administrative zones (Zone 01–10) are also stored and shown with a **tick box** on the map.
- **R-D2** Ward → default colour zone by best judgement from the map (Purple = admin 01+03, Green = 02+06+07, Blue = 04+05, Orange = 08+09+10); the human confirms wards 7, 63, 73.
- **R-D3** Colour zone can be set **per area** (areas override their ward's default), because zone boundaries follow roads. The zone of an address comes from its area; the user may change the ward manually (optional), and officers see that it was changed.
- **R-D4** Ward boundaries: start from the public geodash.gov.bd layer; fix or fill wards from the DSCC map PDF by georeferenced tracing.
- **R-D5** Map shows colour zones, wards, area labels/search, and admin zones (tick box).
- **R-D6** Pull area names from the map into a draft Excel for the human to correct and import.
- **R-D7** "Other" area allowed; officers can add it to the ward's list.
- **R-D30/31** Areas per ward typed in a text box per ward, Bangla and English.
- **R-D34** Address dropdown shows area names under wards; permanent address may be outside DSCC.
- **R-D37** The ward/area list is maintained in master settings.

### Registration number and documents
- **R-D8** Number = `[city prefix]` + zone part + **2-digit ward** + **5-digit serial unique across DSCC** (00001–99999, in order of registration). Separator configurable (default `-`). All parts configurable in master settings (prefix on/off; Bangla letter ক/খ/গ/ঘ, zone number 1–4, or fixed code).
- **R-D9** Ward digits come from the **area chosen in the application** (owner's present address area, snapshotted on the application).
- **R-D10** The number stays the same unless an owner-information-change application changes the ward (then same serial, new ward digits).
- **R-D11** No existing plates; all demo data rebuilt to the new standard.
- **R-D12** The card's number label for battery-operated vehicles is a setting (default "ই-রিকশা নিবন্ধন নম্বর"); noted in CHANGELOG.md and ABOUT.md.
- **R-D13** The top number on the plate and the card's serial number are both the **application number**.
- **R-D14** Plate and card show registration expiry (12-year), current renewal expiry and fitness expiry, each in English and Bangla calendars; master settings choose which dates to show.
- **R-D15** ~~Plate and card printing each cost a fee~~ **Corrected by R7.1:** plate and card are free at first issue and at every yearly renewal (Schedule II); `PLATE_PRINT` / `CARD_PRINT` (100 each + VAT, configurable) apply only after an owner information change and for lost/damaged duplicates.
- **R-D16** Use an original generic e-rickshaw icon (not a brand photo).
- **R-D17** Card back side: e-rickshaw rules (not pedal rickshaw), drafted from S.R.O. 384-Law/2026 (as amended), editable in settings.
- **R-D18** Hologram is applied physically after printing; the PDF leaves a circle.
- **R-D19** The card shows the **full NID**; no audit needed for printing.
- **R-D21** Plate and card are **Bangla only**; plate background colour configurable (default yellow).
- **R-D24** One card per vehicle.
- **R-D25** Card printed double-sided (front + rules).
- **R-D26** Card layouts for **A6** and **card printers (CR80)**.
- **R-D27b** Print only after registration is issued and fees are paid; a new plate and card each renewal year.

### QR, roles and access
- **R-D20** Police see **all zones** and the **full NID**.
- **R-D21b** Police log in with staff login + MFA; sessions last **30 days**.
- **R-D22** QR codes show information **only to logged-in staff/authorised users**; citizens only ever see their own citizen portal. Phones' normal cameras open the link. A Flutter officer app comes later (F1).
- **R-D23** Police role: view owner and vehicle profiles only. Traffic cases from the app in future.
- **R-D29** Staff profiles: staff may edit only basic changeable fields (address, mobile, email …); admins edit the rest.
- **R-D40** Owner and vehicle photos/documents visible to all logged-in staff incl. police, any zone.
- Fitness screens show who inspected and who countersigned.
- Approvers view uploaded documents inline (documents section); owner profile shows the application photo; vehicle profile shows the application photos and the manufacturer's chassis photos.

### Chassis master
- **R-D23c** "Chassis information" in master settings, only for authorised roles; DSCC staff add records; bulk import from a manufacturer's Excel.
- **R-D24c** Battery = type, capacity, brand, purchase date, weight, etc.; batteries can be **replaced later** (history).
- **R-D25c** ~~Seat capacity default 3~~ **Corrected by R7.1:** seat capacity is **2 or 4** only (Gazette Rule 2(d), 8(1)), fixed when the chassis is added; it selects the fee (2 → 8,000 / 4,000; 4 → 10,000 / 5,000).
- **R-D26c** Manufacturers have **no licence**; chassis records are grouped by manufacturer. Selecting a chassis in an application fills all vehicle data.
- **R-D27** A chassis number can never be reused.
- **R-D28** Manual chassis entry is flagged; the approver decides and is **asked** whether to add it to the master.
- Fields filled from the master may be edited only if enabled in master settings; edits are audited.
- Vehicle photos are still uploaded by the owner (to compare with manufacturer photos).

### NID check (mock)
- **R-D30n** A separate mock NID portal with its **own admin login** stores NID records (NID, names, father, mother, DOB, address …; no photo).
- **R-D31n** Results: **Verified** (found and matched), **Partially matched** (with details), **Not verified**.
- **R-D32n** "Verify NID" button where the officer checks the applicant's NID (application review checklist), also on counter entry, person profile and change applications.
- Synthetic data only (NIDs starting 999). _(Superseded by ADR-X02: invented, realistic data; no 999 prefix.)_

### VAT and Tax
- **R-D1v** VAT and Tax are separate, configurable in master settings; VAT default 15% on top of the fee (1,000 → VAT 150 → total 1,150). Tax hidden when 0.
- **R-D2v** Gazette fees exclude VAT; VAT is added on top.
- **R-D3v** Applies to all fees including fines and late fees.
- **R-D4v** Round to whole taka.
- **R-D5v** NBR **Mushak-6.3** as a **separate PDF** with DSCC's BIN (a setting until provided).
- **R-D6v** Refunds include VAT; no separate credit-note document for the demo.
- **R-D34v** Tax: no legal basis found for a 15% tax on these fees (advance income tax on battery-run three-wheelers was proposed and dropped in June 2026) → Tax configurable as % or fixed, **default 0**; DSCC finance to confirm.
- **R-D12f** All fees are configured in master settings (incl. print fees and the change fee).

### Owner information change
- **R-D22o** New application type: citizen applies with documents; fee BDT 1,000 + VAT; after payment it reaches the officer portal. Officers can also start one. The officer claims, updates and approves; no inspection.
- **R-D38** The same officer may do all steps.
- **R-D39** After an owner information change, new plate and card cost `PLATE_PRINT` + `CARD_PRINT` (+ VAT).
- NID cannot be changed (that is a different person → ownership transfer).

### Registration fee timing (R7.1, Nov 24)
- **R-D41** Registration fee is invoiced when step 3 (Traffic countersign) is approved; status **Registration fee due**; after payment **Registration fee paid**; only then does step 4 (Final approval) open. Fee-paid date = formal receipt date of the Rule 4(2) application (receipt + countersigned fitness certificate both exist); Rule 4(3) 30 working days and Rule 4(6) 7 working days count from it. ADR R-013.
- **R-D42** Submission charges only the form fee (BDT 100, **no VAT**); fitness fee (1,000 + VAT) at inspection; registration fee covers year 1 (no renewal fee in year 1); renewal from year 2.
- **R-D43** Payment deadline 15 days, reminders every 3 days, then overdue flag + officer notified + officer cancels; deadline, interval and auto-cancel are master settings.
- **R-D44** Payment slip PDF and payment status check for counter and citizens. Rejection after payment → refund request for admin decision.
- **R-D45** SMS is not built now (future F2); email + in-app only, with an SMS hook.

### Platform
- Email OTP now; **mobile OTP optional in future** (F2).
- **Flutter officer/police app in future** (F1); the API and Keycloak are prepared in R2.2.
- No deadline; the demo is shown when finished.

## Plan

| Phase | Sub-phases |
| --- | --- |
| R0 Alignment | R0.1 Adopt revision, align docs, remove demo data |
| R1 Geography | R1.1 Zones, wards, boundaries · R1.2 Areas master · R1.3 Addresses and map |
| R2 Users, access, documents | R2.1 Staff profile & signatory · R2.2 Police role & login-only QR · R2.3 Document/photo viewer |
| R3 Vehicle master & identity | R3.1 Manufacturer & chassis master · R3.2 Chassis selection · R3.3 Mock NID portal |
| R4 VAT & Tax | R4.1 VAT/Tax engine · R4.2 Mushak-6.3 & VAT reports |
| R5 Numbers & documents | R5.1 Number format & Bangla calendar · R5.2 Licence plate PDF · R5.3 Registration card PDF |
| R6 Owner info change | R6.1 Owner information change application |
| R7 Fee correction | R7.1 Seat capacity 2/4 and registration-fee stage before final approval |
| F1 (future) | Flutter officer/police app: F1.1 mobile auth & API · F1.2 app shell · F1.3 QR scan → profiles · F1.4 traffic cases · F1.5 offline & release |
| F2 (future) | Mobile (SMS) OTP as an option |

**Execution order:** P5.3 → R0.1 → R1.1 → R1.2 → R1.3 → R2.1 → R2.2 → R2.3 → R3.1 → R3.2 → R3.3 → R4.1 → R4.2 → P4.2 → **R7.1** → P4.3 → R5.1 → R5.2 → R5.3 → R6.1 → P5.4 → P6.1 → P5.5 → P6.2 → P6.3 → P7.1 → P7.2 → P7.3 → P7.4 → P8.1 → P8.2 → P8.3 → P9.3 → (P9.1 → P9.2 if GPS) → F1 → F2.

Original prompts changed by this revision carry a section **"Amendments from Revision R"** at the top: P3.2, P4.1, P4.2, P4.3, P5.4, P5.5, P6.1, P6.2, P7.1, P8.1.

> Note: R5.1–R5.3 were built before P4.2 in practice; R7.1 re-tests their print gating with real payments.
