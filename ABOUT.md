# ABOUT — what this system is

> **Revision X (`docs/REVISION_X.md`) wins over this file.** Agreed: no masking; secrets stay hidden. Masking was removed from the code in X2.1.

> For DSCC staff and the project owner. Plain language. **Kept up to date by every sub-phase** (marked *planned [Wn.m]* until built). Technical detail: `README.md`, `docs/`. The change requests behind the items: `docs/REVISION_R.md` and, current since 25 Nov 2026, **`docs/REVISION_W.md`** (the workflow redesign; it wins).

> **Revision W in one paragraph.** The registration flow changes: the citizen creates an account (email or mobile, one-time code, password), buys the form (BDT 100), fills Form-1, pays the fitness fee (to the Government treasury), books an inspection; Bangladesh Police (Traffic) inspect and countersign; the citizen pays the registration fee to DSCC; a DSCC verification officer and the CRO decide; the system issues the number, plate, card and Blue Book (free at first issue); the owner collects them with a one-time code. Manufacturers enter and submit chassis lists that DSCC verifies and the CRO approves. Organisations (DSCC, Police, Manufacturers) have their own users, roles and master settings. Citizen and officer portals run on two ports.

## Purpose

A bilingual (Bangla/English) system for **Dhaka South City Corporation (DSCC)** to register battery-run e-rickshaws, link every registration to its owner (by NID), drivers, zone, ward and garage, collect fees (with VAT), and watch the fleet zone by zone. Legal basis: S.R.O. 384-Law/2026 as amended by S.R.O. 392-Law/2026. **This build is a demonstration**: all data is synthetic and can be wiped (`make purge-demo`).

## Portals

| Portal | Who | What |
| --- | --- | --- |
| **Public homepage `/`** | everyone, **no sign-in** | the government's front page: the four registration cards, the sign-in tab, the services, the fees and rules, the notices, the FAQ, the contact and the address. Bangla by default, English on one click. **Static files** in `homepage/`, served by the same nginx container (built, H1) |
| Officer portal `/officer/` | DSCC staff, police, manufacturers (W1.x) | applications, approvals, profiles, fitness, fees, dashboards, map, reports, settings |
| Citizen portal `/citizen/` | owners | apply, track, pay, see own vehicles and dues (email one-time code login today; **email or mobile + password from W2.1**; own port from W1.3) |
| Field app `/field/` | inspectors, police | scan a QR or type a plate, see the result (QR needs login: (built, R2.2)) |
| Verify page | — | the public verify page is **retired**: a QR now asks staff to sign in (built, R2.2) |
| Mock NID portal | demo only | a separate service with its own admin login and synthetic NIDs (built, R3.3) |
| Flutter officer/police app | police | future (F1), same API |

## The public homepage (H1)

The system has a **public front page**: a government-portal style site that needs no sign-in, in
the spirit of `rickshaw.gov.bd`. It is **static** — plain HTML, CSS and a little JavaScript in
`homepage/`, with **no framework, no build step and no third-party host** (the fonts are bundled,
the icons are inline SVG, the map on the address page is a link). Bangla by default, English on
one click, and the choice is remembered.

It offers the **four registration cards** (e-Rickshaw registration, e-Rickshaw driving licence,
manufacturer licence, garage and charging station licence) and a **track your application** card,
each leading to the citizen portal with the right `kind` and coming back to the chosen application
after the sign-in. A **sign-in page** offers the citizen portal and the officer portal. The
**Services**, **Fees and rules**, **Notices**, **FAQ**, **Contact** and **Address** pages carry the
information a visitor needs before signing in.

**The content is data, not code.** Every visible string is in `homepage/content/bn.json` or
`en.json`; the FAQ, the notices, the fees, the services and the contact details are their own
JSON files. An administrator changes a notice, a fee or an answer by **editing a JSON file**
(`MANUALS.md` §15 says how) — there is no CMS, and that is deliberate for a demonstration portal.

**The configuration is generated, not written by hand.** `homepage/config.js` is created when the
container starts, from six environment variables: `HOME_BASE_PATH` (the path the site is served
under), `HOME_CITIZEN_URL`, `HOME_OFFICER_URL`, `HOME_SIGNUP_PATH`, `HOME_APPLY_URL_TEMPLATE`
and `HOME_DEFAULT_LANG`. The **same files** work at `/` and at `/erickshaw/` (the production
prefix), because the links inside the site are relative; `docs/DEPLOY_SPECTRUMBD.md` lists every
setting that the prefix touches, and `make up-prefix` simulates it locally.

## Roles (default)

DSCC: `dscc_admin`, `cro`, `finance_officer`, `officer` (X10.1: it absorbed the former Reviewer `verification_officer`), `collection_desk`, `data_entry_operator`, `report_viewer`, `auditor`. Police: `police_admin`, `police_countersigner`, `police_inspector`, `case_officer`, `police_operator`, `police_viewer` (all zones, owner and vehicle profiles, full NID). Manufacturer: `manufacturer_admin`, `manufacturer_user`. System: `super_admin`. Citizens have no roles. Each role belongs to one organisation kind and can only be given to users of that organisation; organisation admins manage only their own people (W1.1).

## Main features

Citizen account → buy the form → Form-1 → fitness fee and police inspection booking → inspection and countersign (Form-4) → registration fee → DSCC verification → CRO decision → issue (number, plate, QR, Blue Book) and handover with a one-time code; counter applications follow the same flow. After registration: owner-data, battery and driver changes and ownership transfer (fee, then DSCC verification), yearly renewal from the second year, suspend, reinstate and cancel. Also: payees with VAT and Mushak-6.3, refunds and reconciliation, the colour zones, administrative zones and areas, the chassis master with manufacturer approval, a mock NID check, plate and card PDFs, dashboards, map, reports and notifications. The per-NID limit and the zone quota are checked under locks. **Text messages** go out through a real gateway (CloudXino): every event that sends an e-mail also sends a short English text, and the one-time code at registration arrives by SMS or by e-mail, as the citizen chooses.

**Where the build stands:** **Revision X is 34 of 36 sub-phases built.** Phases X1 (stabilise), X2 (agreed changes and foundations), X3 (the shared licensing engine), X4 (traffic enforcement), X5 (the manufacturer licence) and X6 (the driving licence) are **built, closed and audited**; X7 (the garage and charging licence) is **3 of 3** (the application and its verification, the site visit with the decision and the licences, and the licences in the registration and on the map) and audited. X8 (reports and notifications) is **2 of 2** (the thirteen pre-built reports with their exports and screens; the real SMS gateway, the one-time code at registration and the short text next to every e-mail) and waits for its independent review and the phase audit. **H1**, the public homepage, is built and committed. X9 (the final check) has not started — X9.1 (the end-to-end check of every module) and X9.2 (the starter data, the manuals and the final documents) are owed, and X9.1's prompt has been rewritten so another session or another model can pick it up.

**What is still broken (6 Dec 2026):** the full backend suite passes in pieces and **fails when the apps run together** — 28 failures across `apps/person`, `apps/iam` and `apps/workflow`, every one of which passes in isolation. The cause is shared state leaking between the apps. Until it is found and fixed, a red suite cannot be told apart from a real regression, so it is X9.1's first task. The browser tests are also thin: 19 of the 30 spec files hold a single test, and the deep chains (the manufacturer's committee stage, the driving exam's fail/retake/pass, a case filed by QR) have no coverage at all. Your manual tests of every sub-phase are still to be done, and `make ci` and `make e2e` — never yet run green — are the gate. (`TODO.md` and `STATUS.md` have the current picture; the older W-era picture is kept below.)

## Manufacturers, garages and charging stations, driver licences (as built, 30 Nov 2026)

| Area | State in one line |
| --- | --- |
| Manufacturers and chassis | **Built and audited** (W4.1, W4.2), with screens. Manual tests and browser tests pending |
| Garages and charging stations | **Partly built** (W9.1, reopened). Registers and screens work; several rules and screen parts are missing |
| Driver licence | **Server only** (W9.2, reopened). No screen; officers cannot use it without calling the API |

### Manufacturers and chassis

- Each manufacturer is an organisation of its own with the roles `manufacturer_admin` and `manufacturer_user`; the super admin can act as one. Its users work in the officer portal and see only their own records.
- **Applying for a manufacturer licence (X5.1):** a citizen applies online: fee, then the company (factory on the map), owners and directors, the first model (limits from the settings, a speedometer from the BUET-approved list) and the company papers and model photos. A verification officer returns it, rejects it or sends it to the committee. **Committee, visit and licence (X5.2):** the committee reviews the papers; the member-secretary sets the factory visit and records that it took place; the members fill the factory and model-test checklists (the speedometer within the tolerance); the post-visit approval needs a done visit and passing checklists, and the chair sets how many vehicles the model is approved for. After the licence fee a licence issuer issues (or, with the setting off, the system does): the company record, the company and model licences with QR, the approved model and a portal login sent to the company e-mail (password and authenticator set from the link). **Renewal and more models (X5.3):** from the portal the company administrator renews the licence, applies for another model (committee and model test; a factory visit only when the setting asks for it) or for a larger quota, and pays online; the page shows the quota left per model. Each chassis entered takes one place of the model quota.
- **Chassis protection (X5.4):** every chassis is entered with its motor, controller, battery and speedometer numbers and a plate photo. The company records the sale (a one-time code printed on the invoice, or the buyer's NID). Five wrong checks, or another vehicle with the same number, freeze the chassis and alert DSCC and the Police until an officer unfreezes it; the citizen is told nothing more. The police inspector confirms each part number; one that differs fails the inspection.
- **Production and quota reports (X5.5):** one page shows, for every manufacturer and model, the licence and the quota (total, used, left) beside the chassis counts (made, approved, sold, registered, frozen), and a second table lists which registration number went to which chassis, with the buyer's and the owner's NID. DSCC staff see every manufacturer; a manufacturer sees only its own rows. The same rows can be built and exported in the report builder under the dataset "Model licences and quota".
- **Licence:** a licence number and expiry date are required, with the seat counts the maker may build (2, 4). Chassis can be added and submitted only while the licence is valid and the maker active; an hourly job suspends manufacturers whose licence ended; the nightly licence job sends the reminders and the expiry notice.
- **Screens:** licence and models; chassis entered by hand; import of an Excel list with a ZIP of photos (batches). A chassis rated above the speed-limiter or horn limit set by DSCC (25 km/h, 40 dB by default) cannot be submitted.
- **Approval in two steps:** a DSCC verification officer verifies, returns or rejects; the CRO approves or disapproves. Only an approved chassis of a licensed maker can be picked in Form-1, and a reserved or used chassis is never picked again.
- **Not built:** the first user is not created together with the manufacturer (the super admin adds them); no deadline or reminder for chassis waiting at review. A maker created by the staff Excel import has no licence, so its chassis cannot be picked until one is recorded.

### Garages and charging stations

- **Garage:** number, Bangla and English name, owner, address, ward and zone (found from the map pin; another ward needs a reason), capacity, charging available, solar, charging licence number and expiry date, and a status (approved, suspended, closed; suspending or closing needs a reason). Citizens are offered only approved garages. The vehicle's operating zone is its garage's zone (setting `ZONE_SOURCE`).
- **Occupancy:** the system counts the vehicles on each garage and knows when it is full. The DSCC setting `GARAGE_BLOCK_AT_CAPACITY` (on by default) refuses a new assignment to a full garage, also when two arrive at once. A place is freed when an application is rejected, withdrawn, cancelled or expires, when the garage is changed and when a registration is cancelled. A registration is approved and issued only with an **approved** garage.
- **Charging station** (called *charging point* in the screens): name, ward, map position, capacity, licence number and expiry date, operator and status. It has its own list and form and a map layer; parking areas work the same way. The licence expiry date is stored and shown: **nothing acts on it or reminds anyone**. There is no booking or usage record for a charging station.
- **Screens:** Garages & charging (lists and edit with a map pin — the **add** of a garage is retired, see X7.3) and the map layers.
- **The garage and charging point licence (X7.1, ADR-X56):** one application covers a garage and/or a charging point. The applicant pays the application fee first, then fills a five-part form — **what you apply for** (the two ticks: a garage, a charging point, or both), **the premises** (the pin on the map gives the ward; another ward needs a reason), **the garage** (how many e-rickshaws it holds, the trade licence number), **the charging point** (how many chargers, their power, their type, the legal electricity connection and the meter, solar and net metering, the Government's approval) and **fire safety and batteries** (the extinguishers, the emergency exit, how the batteries are stored and disposed of). The garage and charging cards follow the ticks: a garage-only applicant is never asked for the chargers. The papers are attached and the DSCC's licence verification officer checks them, with the NID check against the mock portal; the application then waits for the **site visit**. The counter takes the same application the same way. The visit itself, the CRO's decision and the licences are **X7.2**.
- **The licences in the registration and on the map (X7.3, ADR-X59):** a garage comes **only** from a licence — the manual "add garage" is retired (the endpoint refuses a hand-made garage), and the garage's licence number and last day are **read-only mirrors** of the licence itself. The **licence decides**, not the mirror: a suspended or expired licence makes the garage un-pickable, whatever its columns say. The registration form, the counter's garage step and the "change garage" panel offer only **licensed, not-full** garages, and a typed garage id cannot slip past the picker. The **licence number** is shown on the garage list and on the map **where the approval number used to be**, and the map colours the markers by the licence status. A charging point and a parking area are still added by hand.
- **Not built or open:** a screen to upload the garage photo (the server checks it); the occupancy and the full-garage warning on the screens (the picker knows them, the list does not show them yet); the final approver cannot approve a garage unless they also manage garages; the **licence PDF** for a garage is the generic one (no garage-specific title or note).
- **A migration bug fixed along the way (X7.1, ADR-X57):** the `iam/0019` reverse deleted the committee organisation with the ORM, whose collector asks every app's tables whether anything points at it — but by then the migration teardown had already dropped those tables, so the reverse died with `relation "licensing_licence" does not exist`. The delete is now raw SQL, scoped to iam's own table. This had been failing since W3.4 and had been misread as a parallel-test collision.

### Traffic cases and fines (X4.1)

- **Filing:** a case officer or police inspector files from a scanned QR (vehicle or driving licence), a profile or a search (plate, chassis, licence or driver number, NID). The payer and the amounts are shown first; several offences make one case each; place, time, ward, notes and photos are stored.
- **Who pays:** a vehicle case the owner (or the identified driver, by a Police setting); a driving-licence case the driver. The payer is told by every channel; the owner is only informed when the driver pays.
- **Citizen:** "মামলা ও জরিমানা" shows their own cases; the payer pays (test payment) and gets the receipt; a paid fine settles the case.
- **Accidents (X4.2):** police record the vehicles and people involved, injuries, place, station and photos; the record moves from reported to under investigation to closed or sent to court.
- **History:** cases, fines and accidents show on vehicle, owner, driver and driving-licence profiles, to the fitness inspector, on the police dashboard and in the Blue Book; the CASES and ACCIDENTS reports can be built.

### Driver licence

- **What the server does:** a counter user with `driver.apply_licence` (officer, data entry operator, DSCC admin) applies for an eligible driver; the request gets its own number (`DLC-…`) and one officer approval; the licence (`DL-YYYY-NNNNNN`) is then issued with a PDF. One active licence per driver. DSCC settings: which items are mandatory (photo, NID, training certificate, medical certificate, training; **none by default**) and the validity in months (12).
- **Not built:** every screen (apply, PDF, licence history); applying from the citizen portal; **a licence fee** (none is configured); expiry, suspension and renewal (the PDF of an expired licence still shows it as active); officers limited to a zone cannot see licence requests.
- Not the same thing as the **driver identity card**, which works with its screen (issue, re-issue with a reason, card PDF, history).

### Driving licence — the learner permit (X6.1)

The DSCC e-rickshaw **learner permit**, a system of its own (`apps/driving`), separate from the legacy driver card above.

- **Apply:** online from the citizen portal or at the counter (a data entry operator). The same form both ways — personal details and address — with the photo, the NID copy and the medical certificate as papers. The minimum age (`DL_MIN_AGE`, 18) comes from the register, not from the NID number.
- **Pay:** the learner fee (`DL_LEARNER`) comes **after** the submit, the one licence whose fee does not come first. The counter takes it on the payment panel.
- **Verify:** a licence verification officer sees the application in full, the papers and the mock NID portal's result, and may approve, return or reject. The applicant is told by SMS.
- **Get:** on approval a **learner permit** (a `LEARNER` licence, 90 days) is issued with a PDF that carries the photo, the QR and the note *"শুধুমাত্র শেখার জন্য; রাস্তায় যাত্রী পরিবহন করা যাবে না"* — *for learning only; passengers may not be carried on the road*.
- One person may hold only a limited number of these per NID (`NID_LIMIT_DRIVING`).
- **The driving licence itself** is built in X6.3 (below).

### Driving licence — the issue and the lifecycle (X6.3)

The **driving licence** itself, and everything that happens to it afterwards.

- **After the exam:** the applicant pays the `DL_LIC` fee, and an issuing officer approves or disapproves with a reason.
- **The licence:** valid for five years, with the applicant's photo and a QR code. It is issued once — a repeat never issues a second one.
- **The learner permit** is closed when the driving licence is issued, and stays readable.
- **A disapproval** rejects the application; the learner permit stays valid, and the applicant may apply again later.
- **Renewal:** no exam and no retest; the licence runs five years on from the day after its last day. A medical certificate is needed when the setting says so.
- **Suspend, reinstate, cancel and expire** all work on it, and it shows on the driver's profile.
- **The assignment rule** (off by default): when it is on, a driver may be assigned to a vehicle only with a valid driving licence.
- **The old driver card is retired** for new work: it can no longer be applied for, but the old cards still read.

### Driving licence — the exam (X6.2)

The **driving test** that comes after the learner permit: the permit is held while the applicant sits it, so a retake costs nothing.

- **Book:** the examiner (a driving examiner) gives the applicant a time at an exam centre from the published slots. The place is taken under a lock, so two officers cannot both take the last one, and the applicant is told on every channel.
- **Sit:** the score sheet has three parts — written, oral and practical — and each must reach the pass mark (`DL_EXAM_PASS_PERCENT`, 60).
- **Retake:** after a failure the next attempt waits `DL_RETAKE_WAIT_DAYS` (7 days); at most `DL_MAX_ATTEMPTS` (3) attempts in all. An absence counts as an attempt when `DL_MISSED_COUNTS_AS_ATTEMPT` is on.
- **Fail:** when the attempts run out the application is rejected — but the **learner permit stays valid** to its own expiry: failing the driving test does not stop someone learning to drive, and they may apply again later.

## The help assistant (X10.5)

A chat button in both portals answers questions in Bangla or English **without an AI model** (`backend/apps/assistant`: a rule engine behind an interface, ADR-X102). It knows 140 questions per language (registration, fees, documents, fitness, renewal, driving and garage licences, fines, accounts, contact), and for a signed-in citizen it reads their own next steps, application status, dues, cases and expiry dates; for staff with `assistant.use` it finds a vehicle by registration number (Bangla digits too), counts open tasks and today's figures. Fees and limits in its answers are read from the fee table and the settings. The log keeps the intent and the language of each question, and the words only of a question it could not answer and which holds no long number or e-mail address. Administrators with `assistant.view_log` read the unanswered questions. How to add questions: MANUALS.md §22.

## Configurable items (master settings)

Since X3.5 the Settings page has **one tab per module** (Registration, Police fitness, Traffic enforcement, Manufacturer, Garage and charging, Licensing, Finance, Administration). Where a row below says "Settings → DSCC settings" or "Police settings", the group sits on its module's tab. Only who may change a master setting opens the page.

Everything below changes behaviour without a code change. "Where" is the Settings page; items marked *planned* do not exist until their sub-phase.

| Item | Default | Where | Status |
| --- | --- | --- | --- |
| The help assistant: engine (`ASSISTANT_ENGINE`, `rule`), the confidence under which it says it did not understand (`ASSISTANT_MIN_CONFIDENCE`, 45) and the rate per user (`ASSISTANT_RATE`, `30/min`) | rule / 45 / 30/min | Settings → System | built [X10.5] |
| City identity: code, names, plate prefix, address, website, hotline, logo, map centre and zoom (X2.5) | DSCC values | Settings → City identity | built |
| The homepage: the path it is served under, the citizen and the officer portal URLs, the sign-up path, the application link template and the default language (H1) | `/`, the two portal URLs, `register`, `{citizen}apply?kind={kind}`, `bn` | `.env` (`HOME_BASE_PATH`, `HOME_CITIZEN_URL`, `HOME_OFFICER_URL`, `HOME_SIGNUP_PATH`, `HOME_APPLY_URL_TEMPLATE`, `HOME_DEFAULT_LANG`) | built in H1 |
| The homepage's **content** — the texts, the FAQ, the notices, the fees, the services, the contact details (H1) | the built-in Bangla and English files | `homepage/content/*.json` (edited by hand; `MANUALS.md` §15) | built in H1 |
| The production prefix of the whole site (`/erickshaw`) (H1) | empty (the root) | `.env` (`PUBLIC_BASE_PATH`) and the build argument `VITE_BASE_PATH`; `docs/DEPLOY_SPECTRUMBD.md` | built in H1 |
| Regulated rules (NID limit, validity years, deadlines, speed limits, time windows) | per Gazette | Settings → Rules | built |
| NID limit mode WARN / BLOCK | WARN | Settings → Rules | built |
| Per-NID limits of driving, garage, charging and manufacturer licences, each with BLOCK / WARN (X2.6) | 1, BLOCK | Settings → Per-NID limits | built (the licence applications that use them come with X3–X7) |
| National NID hub on/off, fail mode ALLOW / BLOCK (X2.6) | dev on, production off; ALLOW | server environment (`HUB_*`) | built (mock hub) |
| Fees (all fee types, effective dates) | per Schedule II | Settings → Fees | built |
| Working days and holidays | Fri/Sat weekend | Settings → Calendar | built |
| Approval chains | seeded | Settings → Policies | built |
| Notification templates and rules | seeded | Settings → Notifications | built |
| Refunds of the treasury's fees on/off; two people for a refund | off / on | Settings → DSCC settings (`REFUND_ENABLED_TREASURY`, `REFUND_REQUIRES_TWO_PEOPLE`) | built in W3.2 |
| Payment channel buttons (on/off, order, name) | 11 seeded | database table `finance_channel` (a Settings page comes later) | built in W3.1 |
| Payees (DSCC, Government treasury) and the treasury's BIN | 2 seeded, BIN pending | database table `finance_payee`; DSCC's BIN in Settings → VAT and Tax | built in W3.1 |
| Who is told about each event, by which channel (matrix) | seeded | Settings → Notification matrix (super admin, DSCC admin) | built in W2.2 |
| SMS sender name (masked), SMS provider | `DSCC`, mock | System setting `SMS_SENDER_NAME`; `.env` `SMS_PROVIDER` | built in W2.2 |
| The SMS gateway itself (sms.cloudxino.com): the key and the secret, the form of the number, the limit of the text | mock | `.env` `SMS_API_KEY`, `SMS_API_SECRET`, `SMS_API_URL`, `SMS_SENDER_ID`, `SMS_PHONE_FORMAT`, `SMS_MAX_CHARS` | built in X8.2 |
| Text messages on and off — all of them, or one event | on | Settings → System settings (`SMS_ENABLED`, `SMS_ENABLED_<EVENT>`) | built in X8.2 |
| The SMS log (who was texted, what the gateway answered) | the newest first | Settings → SMS log (permission `notification.sms_log_view`) | built in X8.2 |
| Inspection checklist, inspection centres | seeded | Settings → Fitness | built |
| Colour zones (colour, Bangla letter, code), quota | 4 zones | Settings → Geography | built (SAMPLE until R1.1) |
| Ward → colour zone; area → colour zone override | map-based | Settings → Geography | built [R1.1, R1.2] |
| Who pays a vehicle case when a driver is identified (`ENF_DRIVER_PAYS_WHEN_IDENTIFIED`) | off (the owner) | Settings → Police → Traffic enforcement | built [X4.1] |
| An unpaid fine blocks new service requests and renewals (`ENF_UNPAID_FINE_BLOCKS_SERVICES`) | off | Settings → Police → Traffic enforcement | built [X4.1] |
| Same-incident warning when a case is filed twice (`ENF_DUPLICATE_WINDOW_MINUTES`) | 60 minutes | Settings → Police → Traffic enforcement | built [X11] |
| Shortest rejection reason (`REJECT_REASON_MIN_CHARS`) | 20 characters | Settings → DSCC | built [X11] |
| Shortest sale code typed by hand (`CHASSIS_SALE_CODE_MIN_LENGTH`) | 6 | Settings → DSCC | built [X11] |
| How long a report file is kept (`EXPORT_KEPT_HOURS`) | 24 hours | Settings → System | built [X11] |
| Days to pay a fine; reminders before and after (`ENF_FINE_DUE_DAYS`, `ENF_FINE_REMINDER_DAYS`, `ENF_FINE_OVERDUE_REMINDER_DAYS`) | 7; 3 and 0; 1 and 7 | Settings → Police → Traffic enforcement | built [X4.1] |
| Neutral refusal shown to a citizen (`CITIZEN_NEUTRAL_REFUSAL_TEXT_BN/EN`) | a fixed Bangla and English sentence | Settings → DSCC settings | built [X1.1] |
| Area list per ward (Bangla + English, "Other") | from the map | Settings → Geography → Areas | built [R1.2] |
| Show administrative zones on the map | on/off tick box | map controls | built [R1.3] |
| Signatory (name, designation, signature image) | empty | Settings → Signatory | built [R2.1] |
| Police session length | 30 days | Settings → Access | built [R2.2] |
| Manufacturers and chassis records, battery data (seat count must be given: 2 or 4; the default-3 rule was retired in W0.2) | empty | Settings → Chassis information | built [R3.1] |
| Highest speed limiter rating (25 km/h) and horn rating (40 dB) a manufacturer may submit (`CHASSIS_MAX_SPEED_LIMITER_KMH`, `CHASSIS_MAX_HORN_DB`) | 25 / 40 | Settings → DSCC → Registration | built [W4.1] |
| Who verifies and who approves submitted chassis | permissions `chassis.verify` and `chassis.approve` on any role | Roles and permissions | built [W4.2] (verification officer, CRO by default) |
| Block a new assignment to a full garage (`GARAGE_BLOCK_AT_CAPACITY`) | on | Settings → DSCC settings → Garage | built [X1.2] |
| Where a vehicle's operating zone comes from (`ZONE_SOURCE`: garage, or the owner's address) | garage | Settings → DSCC settings | built [W1.2, W7.2] |
| Driver licence: mandatory items (`DRIVER_LICENCE_REQUIRED_ITEMS`) and validity (`DRIVER_LICENCE_VALIDITY_MONTHS`) | none / 12 | Settings → DSCC settings | built [W9.2] (no licence screen yet) |
| Licences: number pattern per kind (`LICENCE_NUMBER_PATTERN_<KIND>`), validity per kind (`LICENCE_VALIDITY_<KIND>`), expiry reminders (`LICENCE_REMINDER_DAYS`) | `{CITY}-DL-{YYYY}-{SEQ:6}` …; 12M / 90D / 60M (the garage and the charging point are 12M each); 30, 7, 1 | Settings → DSCC settings → Licence | built [X3.1] (the garage and charging kinds are used by X7.2) |
| Licence applications: required documents per type (`LICENCE_DOCS_<TYPE>`) | REVISION_X §8 lists | Settings → DSCC settings → Licence | built [X3.2] |
| Appointment places and time slots; scored checklist templates (published versions) | — / five starter templates | Appointment places; Checklist templates | built [X3.3] |
| Licence committees, their chair, member-secretary and members | none | Administration → Committees | built [X3.4] |
| Committee quorum (`COMMITTEE_QUORUM_PERCENT`) | 50 | Settings → DSCC settings → Licence | built [X3.4] |
| Driving exam pass mark (`DL_EXAM_PASS_PERCENT`), speedometer tolerance (`SPEEDOMETER_TOLERANCE_PERCENT`) | 60 / 10 | Settings → DSCC settings → Driving licence (the pass mark moved there in the X6 audit; the tolerance stayed with the licence settings) | built [X3.3] |
| Driving licence: minimum age (`DL_MIN_AGE`), whether the education and the training certificate are needed (`DL_REQUIRE_EDUCATION`, `DL_REQUIRE_TRAINING`) | 18 / off / off | Settings → DSCC settings → Driving licence | built [X6.1] |
| Driving exam: the wait before a retake (`DL_RETAKE_WAIT_DAYS`), the attempts in all (`DL_MAX_ATTEMPTS`), whether an absence counts as an attempt (`DL_MISSED_COUNTS_AS_ATTEMPT`) | 7 / 3 / on | Settings → DSCC settings → Driving licence | built [X6.2] |
| Driving licence: whether a renewal needs a medical certificate (`DL_RENEWAL_REQUIRES_MEDICAL`), whether a driver may be assigned to a vehicle only with a valid licence (`DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT`) | on / off | Settings → DSCC settings → Driving licence | built [X6.3] |
| Licence fees: MFR_APP, MFR_LIC, MFR_RENEW, MODEL_APP, DL_LEARNER, DL_LIC, DL_RENEW, GAR_APP, GAR_LIC, GAR_RENEW, CHG_LIC, CHG_RENEW | REVISION_X §5 | Settings → Fees | built [X3.2] |
| Manufacturer licence number, expiry date and allowed seats (2, 4) | per manufacturer | Settings → Manufacturers & models | built [W4.1] |
| BUET-approved speedometers (maker, model, approval number and date, valid until, certificate, on/off) | empty | Officer portal → Manufacturer → BUET-approved speedometers | built [X5.1] |
| Allow editing fields filled from the chassis master | off | Settings → Chassis information | built [R3.2] |
| Mock NID records | synthetic | mock portal admin | built [R3.3] |
| VAT rate (applies to every fee, fine, late fee) | 15% | Settings → VAT and Tax | built [R4.1] |
| Tax (% or fixed; hidden at 0) | 0 | Settings → VAT and Tax | built [R4.1]; **DSCC finance must confirm a legal basis before it is set above 0** (no legal basis for a 15 % tax on these fees was found; ADR-R-008, ADR-R-018) |
| DSCC BIN, supplier name/address for Mushak-6.3 | placeholder | Settings → VAT & Tax | built [R4.2] |
| Registration number format: city prefix on/off, separator, zone part (Bangla letter / zone number / fixed code) | prefix on, `-`, Bangla letter | Settings → Registration number | built [R5.1] |
| Number label on the card | "ই-রিকশা নিবন্ধন নম্বর" | Settings → Registration number | built [R5.1] |
| Plate background colour, plate size, which dates to show, calendars (English/Bangla) | yellow, per DSCC layout | Settings → Plate & card | built [R5.2] |
| Card size (A6 / CR80), back-side rules text (Bangla, editable) | A6, drafted from S.R.O. 384 | Settings → Plate & card | built [R5.3] |
| Plate print fee, card print fee | BDT 100 + VAT each, **only for a reprint** (first issue and renewals are free since W0.2) | Settings → Fees | built [R5.2, R5.3] |
| Yearly renewal fee, from the second year (`RENEW_2P` / `RENEW_4P`), VAT on or off | BDT 4,000 / 5,000 + VAT | Settings → Fees | built [P4.1, W8.2] |
| Renewal reminders (`RENEWAL_REMINDER_DAYS`: days before the year starts; the largest is when the bill opens) and grace days after the due date (`RENEWAL_GRACE_DAYS`) | 60, 30, 7 / 0 | Settings → Rules | built [P4.1, W8.2] |
| Owner information change fee | replaced by the service fees below | — | superseded by W8.1 |
| Service fees `OWNER_CHANGE`, `VEHICLE_CHANGE`, `DRIVER_CHANGE`, `TRANSFER` | 500 + VAT each | Settings → Fees | built [W8.1] |
| New documents after a service are free (`SERVICE_DOCS_FREE`) | on | Settings → DSCC | built [W8.1] |

## Demo data

`make purge-demo` (dev only; needs `DJANGO_DEBUG=true`) deletes all people, vehicles, applications, registrations, invoices, files and audit rows and **keeps** roles, permissions, staff users, geography, fees, rules, calendar, checklists, policies, templates, manufacturers/models and inspection centres. Citizen accounts are removed from the database; their Keycloak logins can stay and re-link on the next sign-in. Demo data is rebuilt by `make seed-starter` (X9.2; development only, safe to repeat; about 20 vehicles at different steps, 10 drivers, 2 makers, a committee, 4 cases).

## Where to read more

`README.md` (run it), `MANUALS.md` (how each feature works), `DEPLOY.md` (put it on a server), `docs/REVISION_R.md` (the change request), `docs/DECISIONS.md` (ADR-R001…R012), `TODO.md` / `STATUS.md` (progress).


## DRAFT items waiting for DSCC (R5.3)

- **Registration card rules (`CARD_RULES_BN`)**: the Bangla text on the back of the card is a first draft written from S.R.O. 384-Law/2026 (rule numbers cited in brackets). It is **not confirmed by DSCC**. Edit it in Settings → Registration card; the page shows a "draft" notice until DSCC saves its own text. The old pedal-rickshaw card's time limits (30 days for a sale, 7 days for an address change) are not in the e-rickshaw Gazette and were left out.


## Payments as they work today (P4.2, snapshot 2026-11-24) — to be revised by Phase R07

DSCC is about to change the payment rules in a new phase, **R07**. This section records what the system does **now**, so the change can be compared against it.

- **How an invoice is paid:** online through bKash, Nagad, Rocket or SSLCommerz (cards and other wallets), by cash at the counter, or by a bank deposit slip. The full invoice balance is paid in one go; there are no part-payments online.
- **When it counts as paid:** only after the payment provider itself confirms the payment (status, amount, currency and our reference). A browser return or a notification alone never marks an invoice paid.
- **Bank deposits:** the payer or an operator enters the slip; a **different** person (a tax officer) verifies it before the invoice is paid.
- **Receipts:** every successful payment gets a receipt `RCP-YYYY-NNNNNN` (Bangla and English PDF, QR that opens a verify page with the payer's name in full, ADR-X12). The e-mail carries a link to download it, not the PDF itself.
- **Reversal:** an authorised user can reverse a payment with a reason; the invoice becomes unpaid again and its Mushak-6.3 is cancelled. Reversal does not return money through the provider (refunds are P4.3).
- **Print fees:** none for the first issue or at renewal; only a reprint needs a new paid print-fee invoice.
- **Test mode:** the built-in test payment page is used while `PAYMENT_MODE=mock`. Production refuses test mode unless a demo install says so explicitly.
- **Not yet available:** real merchant accounts (no real channel is connected: DSCC must supply accounts and the providers' documentation), reconciliation with provider statements, refunds, counter day closing (P4.3). The Rocket route is undecided.
- **Open for R07:** any change to who may pay, how much, in what instalments, which channels are offered, deadlines and refunds. Nothing in this list is fixed by law in the Gazette; the amounts come from the fee table.

- **Form-1 input rules (W5.3):** DSCC settings `INPUT_LANGUAGE` (Bangla fields refuse Latin letters), `DOC_MIN_WIDTH_PX` / `DOC_MIN_HEIGHT_PX` (NID copy and photos), `SIGNATURE_MIN_WIDTH_PX` / `SIGNATURE_MIN_HEIGHT_PX`, `DOC_BLUR_MIN_SCORE` (0 switches the blur warning off) and `NID_OCR_HINT` (off; no OCR engine yet).
- **Form validity (W5.2):** DSCC setting `FORM_EXPIRY_DAYS`: days a bought form stays valid for Form-1 (0 = never expires); the daily job cancels forms past it. The form fee itself is the `FORM` fee in Settings → Fees (VAT off by default).

## Revision W: configurable items to come (REVISION_W §7)

| Owner | Items (all versioned with a date and reason) | Status |
| --- | --- | --- |
| DSCC admin | **built in W1.2:** input language, registration-fee deadline / reminder / auto-cancel, straight-through to the CRO, zone source, form expiry, decision warning days, what citizens may see or download, free service documents, driver-licence requirements (Settings → DSCC settings, each from a chosen date, with history). **Still to come:** fees (form, registration, renewal, services), VAT flags, input language (Bangla only by default), registration-fee deadline, reminders and auto-cancel, straight-through to the CRO (off), zone source for the plate (garage or owner address), number format, plate template (DSCC yellow or Gazette Form-3), card and rules text, signatory, form expiry (off), 30-day clock warnings and escalation, what citizens may see or download, service list, driver licence requirements, areas per ward, garages, notification matrix | planned [W1.2 and the sub-phase of each item] |
| Police admin | **built in X1.3:** offence types, fines and repeat fines (Settings → Police → Offences and fines; versioned from a date) and the repeat window `ENF_REPEAT_WINDOW_DAYS`. **Built in W1.2:** fitness validity, NID auto-check, re-inspection (allowed, maximum, fee again), countersign rules, task assignment, escalation on a missed deadline, booking mode (Settings → Police settings). **Still to come:** fitness fee, VAT and treasury payee details, divisions and ward map, inspection places and slots, booking mode, task assignment (shared queue or least busy), escalation, countersign rules, fitness validity, re-inspection, checklist, NID auto-check, whether the citizen sees Form-4 | planned [W1.2, W6.x, W10.1] |
| System (super admin) | **built in W1.2:** the two portal ports, adapters on/off (SMS, email, payments, NID), audit retention (Settings → System settings). **Still to come:** organisations, ports and URLs, adapters on/off, retention, audit | planned [W1.2, W1.3] |

**Added in W5.1:** DSCC setting `DECISION_ESCALATE_ON_DUE` (off by default): when on, an application past its 30 working days raises an alarm to the CRO and the administrators (Settings → DSCC settings → Registration). The warnings use `DECISION_WARN_DAYS` (15, 7, 5); the 30 days are the rule `DECISION_SLA_WD`.

**Added in W7.2:** the DSCC settings `PLATE_TEMPLATE` (DSCC yellow or Gazette Form-3) and `ZONE_SOURCE` now act; `CITIZEN_CAN_DOWNLOAD_CARD` and `CITIZEN_CAN_DOWNLOAD_BLUEBOOK` now hide those downloads from the citizen (off by default). The first plate and card are free. The collection desk hands the documents over with a one-time code sent to the owner (Review page of the Collection task).

**Added in W7.1:** the DSCC settings `REG_FEE_DEADLINE_DAYS`, `REG_FEE_REMINDER_DAYS` and `REG_FEE_AUTO_CANCEL` now act (they were recorded only), and `STRAIGHT_THROUGH_TO_CRO` re-reads the checks; the DSCC verification and CRO screens show the decision clock, the automatic checks, the status history and (for the verification officer) the garage change.

**Added in W6.3:** the Police setting `FITNESS_RENEWAL_REMINDER_DAYS` (default 60, 30, 7: the days before the fitness certificate ends when the owner is reminded; the largest is also how early a renewal may start). The police dashboard and map show only the divisions of the officer; a place appears on the map once its latitude and longitude are entered in Police divisions.

**Added in W6.2:** the Police settings that now act: `COUNTERSIGN_SAME_OFFICER_ALLOWED`, `COUNTERSIGN_SAME_DIVISION_ONLY`, `REINSPECTION_ALLOWED`, `REINSPECTION_MAX`, `REINSPECTION_FEE_AGAIN`, `FITNESS_VALIDITY_MONTHS`, `CITIZEN_CAN_SEE_FORM4`. The inspection checklist is edited in the Officer portal (Police → Inspection checklist) as dated versions. The inspector's screen shows the application, the comparison with the manufacturer's data, documents, NID and the three ticks.

**Added in W6.1:** Police settings `BOOKING_REMINDER_DAY_HOURS` and `BOOKING_REMINDER_SOON_HOURS` (hours before the inspection for the two reminders, 24 and 2); `BOOKING_MODE` and `TASK_ASSIGNMENT` now act. Police divisions, the ward map, inspection places and slots are masters edited in the Officer portal (Police divisions, Inspection slots).

**Removed in W0.2:** the signing key for QR codes, the "default seats" rule and the two print-fee rules (first plate, card and Blue Book are free). Retired dev role `senior_approver`.
