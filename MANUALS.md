# MANUALS.md — how each feature works

> **Revision X (`docs/REVISION_X.md`) wins over this file.** Agreed: no masking for staff; secrets stay hidden; NIDs stay encrypted at rest and out of URLs; invented, realistic sample data (ADR-X01, ADR-X02). Masking was removed from the code in X2.1.

A plain-language guide to the DSCC E-Rickshaw system: who uses each feature, the steps, and the rules the system applies for you. Features are marked **Available** (built and committed through P5.3) or **Planned** (phase in brackets; see `docs/WORKPLAN.md`). Rules, fees and limits quoted here are *values stored in the database* (Settings → Regulatory rules / Fees), not fixed in code; the numbers shown are today's defaults from S.R.O. 384-Law/2026 as amended by S.R.O. 392-Law/2026.

Contents: 1 Getting started · 2 Roles · 3 Dashboard · 4 Map view · 5 Applications · 6 Approvals · 7 Registration documents · 8 Profiles · 9 Garages · 10 Fitness inspection · 11 Fees, invoices and payments · 12 Appeals · 13 Notifications · 14 Settings and administration · 15 Citizen portal · 16 Public QR verification · 17 Planned features · 18 Running the system · 19 Troubleshooting

---

## 1. Getting started

**Two portals, one system.** Officers use `/officer/`, citizens use `/citizen/`. A field app (`/field/`) comes with P6.1. QR codes open only after login (there is no public verify page).

**Signing in.** Everyone signs in through Keycloak (the login page that opens).
- *Officers:* email + password, then a TOTP code from an authenticator app. At the very first sign-in you are asked to set a new password and enrol TOTP.
- *Citizens:* email address, then a 6-digit one-time code that is emailed to you. No password.

**Language and theme.** Top bar: **বাং / EN** switches the language; the theme (DSCC green, dark, light) is in your profile menu. Both choices are remembered on the server. Numbers and dates follow the language (Bangla digits in Bangla).

**Search.** The top-bar search (`Ctrl/⌘ + K`) finds applications, vehicles, owners and drivers by plate, registration number, name, mobile or NID. A full NID is sent privately, never put in a URL; results show it in full.

**What you see depends on your role and your area.** Every list, number and map layer is limited to your *scope*: all of DSCC, one office, or one operating zone. A page you have no permission for is not in your menu.

**NID, mobile, email and address are shown in full** to staff on every screen, PDF, report and export and in the audit log, with a copy button next to the NID. NIDs are still stored encrypted and never put in a web address; citizens see only their own records.

---

## 2. Roles (who can do what)

| Role | Typical person | Main things they can do |
| --- | --- | --- |
| Super admin | Vendor/IT | Everything |
| Admin | DSCC system administrator | Users, roles, settings, audit; sees all pages; no finance or approval actions |
| Operator | Counter staff (office scope) | Enter counter applications, create persons, record counter payments |
| Reviewer | Document checker (zone) | Verify documents, return an application, request clarification, check NID |
| Inspector | Fitness inspector (zone) | Record inspections, field scans, violations |
| Traffic countersigner | Traffic Division | Countersign fitness certificates |
| Officer | Processing officer (zone) | Profiles, garages, applications, issue documents |
| Approver | Final decision maker (zone) | Final approval or rejection, escalation, suspension, appeals |
| Tax officer | Revenue staff | Invoices, cancellations, waivers, revenue reports, refunds (P4.3) |
| Enforcement officer | Field enforcement (zone) | Cases and actions (P6.2) |
| Auditor | Oversight | Read-only everywhere, audit log |

A person can hold several roles, each with its own scope and optional start/end dates (Users → Roles). Changes take effect immediately.

---

## 3. Dashboard (Available, P5.2)

**Who:** anyone with the dashboard permission. **Where:** `/officer/` (all DSCC), `/officer/zone-dashboard` or `/officer/zones/<code>` (one zone).

**What you see.** A headline stating the finding ("N% of registered e-rickshaws are legally eligible") with an "as of" time; seven tiles; the zone map and zone cards; charts for daily revenue, collection by channel, the application pipeline and new registrations; the approvals waiting for you; alerts and recent activity.

**The tiles.** Registered · Legally eligible · Operating now (seen by field scans in the last 2 hours) · Revenue (period) · Applications in review (and how many are past their deadline) · Owners above the 5-vehicle limit · Suspended or penalised.

**Drill-down.** Click any tile or card: a side panel shows the first ten rows; **View all** opens the full list with the same filters, which you can page through.

**Filters.** Zone, ward, capacity (2- or 4-seat) and period (today, 7 days, month, financial year July–June, or custom dates). Filters live in the page address, so you can copy the link to share a view, and they survive a reload. The page refreshes every 60 seconds (paused while the tab is hidden) and has a Refresh button. Clicking a zone badge on the small map filters the dashboard to that zone.

**Revenue.** Shown only to roles with revenue permission; others do not see revenue tiles or charts at all. Until online payments exist (P4.2) revenue is the **interim** figure from paid invoices and is labelled so.

**"Legally eligible"** means all of: registration active and in its validity (and within the 12-year economic life), a valid countersigned fitness certificate, no overdue annual cycle, no active suspension. The same definition is used on the dashboard and the vehicle profile.

---

## 4. Map view (Available, P5.3)

**Where:** `/officer/map`. Needs the map permission.

**Layers** (panel on the left; on a phone it collapses behind the *Layers* button). Your choices are remembered in your browser.
- *Areas:* zones (their colours), zone badges, wards (shaded by Registered / Eligible / Observed — pick the metric).
- *Places:* garages (clustered; the marker shows capacity, ⚡ if it has charging), charging points, parking areas.
- *Roads:* approved routes (zone colour), restricted roads (red dashed), slow areas (amber dotted).
- *Field data:* heat (where e-rickshaws were observed) and recent scan points. Pick the window: last 2 hours, last 24 hours, or last 7 days. Scan points fade with age and are red when out of zone or on a restricted road.
- *GPS:* shown switched off with a hint; it arrives with the optional GPS phase (P9).

**Badges.** Each zone shows `registered · eligible · operating now`, the same numbers as the dashboard for your scope. Click one for more numbers and **Open zone dashboard**.

**Garages.** Click a garage marker (or zoom into a cluster) to open its vehicles: plate, status, owner name — only vehicles you are allowed to see.

**Find a plate.** Type a plate (Bangla `গ-০০০১` or English `GA-0001`, or the registration number) in the search box. The map flies to the vehicle's garage and opens it. If the vehicle has no garage you are told its zone instead.

**Good to know.** Heat and scan points come from field scans, so they stay sparse until the field app (P6.1) is in use. The base map is OpenStreetMap; production needs its own tile server. The map loads only what is in view, simplified by zoom.

---

## 5. Applications (Available, P2.3, P3.1, P3.5)

An application is the request to register an e-rickshaw. Types: NEW (the others follow the same engine).

### 5.1 Counter application (operator)
1. **Applications → New counter application.** The wizard keeps a draft; you can leave and return. Steps:
   1. *Owner* — search by NID/mobile or add a new person (name bn/en, date of birth, gender, NID, mobile). A person may be added **without a NID**; the application is then flagged "NID missing" and the per-owner limit cannot be checked automatically.
   2. *E-rickshaw* — chassis, motor, controller numbers and the manufacturer model (from the approved list); seats and colour come from the model.
   3. *Zone and garage* — the operating zone (and ward by map position) and the garage: pick one, or add a new one by clicking its position on the map. Say whether the owner is also the garage owner.
   4. *Drivers* — one per shift (day/night), or "the owner drives". A driver must be at least 18.
   5. *Documents* — upload NID copy, two photos of the vehicle, the signed form, and the payment receipt (a scan, or the receipt number).
   6. *Declaration* — the owner's signed declaration.
2. **Submit.** Everything is created in one go; if anything fails nothing is saved. The application number is shown, the deadline is set (30 working days, holidays excluded), and the approval steps are copied onto the application.
3. Each step shows errors in place; **Next** is available once the step is valid.

### 5.2 Online application (citizen)
Same steps, but the applicant is always the signed-in citizen. After **Confirm**, if the application-form fee is active the application waits for payment (**Awaiting payment**); after payment it is submitted. Nothing is created until then.

### 5.3 Statuses
Draft → Submitted → In review → Approved → Issued. Other paths: Returned (needs fixing, then resubmitted), Rejected (with reasons; can be appealed), Withdrawn (before review starts). The application page shows the status, a timeline of everything that happened, documents, fees and the approval steps.

### 5.4 Checks the system makes for you
- **Per-owner limit (5 vehicles by default).** Counts active registrations + applications in progress + approved-not-issued + registrations declared elsewhere. In *warn* mode the application goes through with a red flag and the final approver must tick an acknowledgement and write a reason; in *block* mode it is refused. The mode and the number are rules you can change in Settings.
- **Zone quota.** If a zone has a quota and is full, final approval and issuing are refused.
- **Duplicate vehicle** (chassis/motor) and **age** rules are enforced when you submit.

---

## 6. Approvals (Available, P3.2)

**Who:** reviewers, inspectors, traffic countersigners, approvers (each for their own step). **Where:** *My approvals*.

**How steps work.** On submit, the active approval policy for the application's type and zone is copied onto it. The default chain is **Reviewer → Inspector → Traffic countersigner → Approver**. The next step opens when the previous one is done. Later changes to the policy never alter applications already in flight.

**The inbox.** Tabs: *Unclaimed* (for your role), *Mine* (claimed by you), *All* (if you may see all), *Done*. Search by application number. Open a task to see the application, documents, flags, limit breakdown and history.

**Acting on a task.**
- **Claim** it (so colleagues don't duplicate work), or just act.
- **Approve** (optional comment) — moves to the next step.
- **Return** — sends it back with a reason; the applicant/operator fixes and resubmits, and it restarts at the step that returned it.
- **Reject** — final step; needs a reason in **both** Bangla and English (20+ characters each).
- **Escalate / reassign** — for users with those permissions.

**Gates (the system blocks approval until true):**
- *Reviewer:* every document marked **Verified** (use *Verify* / *Reject document* on each).
- *Inspector:* a **passing** fitness inspection exists (start it from the task; see §10).
- *Traffic:* the certificate is **countersigned** — the *Countersign and approve* button does both.
- *Approver:* documents verified, fee paid, per-owner limit acknowledged if flagged, zone quota available.
A red message under **Approve** explains exactly what is missing.

**Deadlines.** 30 working days from submission (holidays and weekends excluded). Overdue applications are counted on the dashboard.

---

## 7. Registration documents (Available, P3.4)

When the final approval is given, issuing runs automatically in the background (about a minute at most):
- **Registration** with a number like `DSCC-ER-2026-000123`, valid for **12 years** from issue (5 years for registrations issued before 1 Nov 2026), and the economic-life end date.
- **Number plate** `ঢাকা দক্ষিণ-<area>-<serial>` in the zone colour with a QR code; the serial is per area code and never reused. Download the plate PDF (size configurable).
- **Blue Book** PDF with owner, vehicle, garage, drivers, validity.
- **Signed QR** — a digitally signed link; tampering makes it fail verification.
The registration then appears under *Registrations* and on the vehicle profile. If issuing fails (for example the per-owner limit blocks it) the application stays *Approved* and the reason is shown; fix the cause and it can be retried.

Status words on a registration: **Valid**, **Expiring**, **Expired**, **Suspended**, **Cancelled**; every change is kept in its history.

---

## 8. Profiles (Available, P2.1, P2.2, P2.4)

**E-rickshaw profile (`/vehicles/<id>`).** Photos, registration and plate, QR, status, zone/ward, chassis/motor/controller, model and capacity, validity and economic-life end, this year's fitness (certificate number, valid until, countersigned by), renewal due, arrears, the owner (NID in full), the garage with a mini-map, drivers per shift, and a timeline of everything that happened. Vehicles outside your scope appear only as "+N in other zones".

**Owner profile (`/owners/<id>`).** Identity, all vehicles with status and dues, the **5-vehicle meter** (neutral below the limit, amber at it, red above it — always with text), garages owned, drivers employed, totals paid and outstanding, applications.

**Driver profile (`/drivers/<id>`).** Driver number, ID card status, identity, age, addresses, education, BRTA licence (optional), current vehicles and shifts, history.

**Print.** Each profile prints on A4 without the menu, with a "printed by … on …" line. **Add person / Add e-rickshaw** buttons create records outside the wizard (permission required). Data is never deleted: ownerships, driver assignments and registrations are closed with an end date, so history stays.

---

## 9. Garages and charging stations (Available in part, P1.3, P2.2, W9.1)

**Garages & charging** has lists for garages, charging points (charging stations) and parking areas, and each is also a map layer. You place one by clicking on the map; the ward and zone come from the position, and choosing another ward needs a reason.

- A **garage** has an owner, address, capacity, "charging available", "solar", and a charging licence number and expiry date. Its status is approved, suspended or closed (suspending or closing needs a reason). Citizens can pick only approved garages. A vehicle's operating zone is its garage's zone.
- A **charging point** has capacity, a licence number and expiry date, an operator and a status. The system stores the expiry date but **does not warn or act** when it passes.
- DSCC can set *block at capacity* (off by default): a full garage then takes no new vehicle.
- **Not on the screens yet:** how full a garage is and the full warning, garage photos, an approval number. A garage place is not freed when its application is cancelled or rejected.

### 9A. Manufacturers and chassis (Available, W4.1, W4.2)

For a **manufacturer's user** (officer portal): add your models; enter chassis by hand, or import the Excel template with a ZIP of photos; submit them. You can do this only while your licence is valid. A returned chassis can be corrected and sent again; a rejected or disapproved one is final.

For **DSCC**: the verification officer opens the chassis review page and verifies, returns or rejects; the CRO then approves or disapproves. A reason is needed for anything but approval. Only approved chassis of a licensed manufacturer can be chosen in an application. The administrator records each maker's licence number, expiry and allowed seats under Settings → Manufacturers & models; the first user of a new manufacturer is added by the super admin.

### 9B. Driver licence (no screen yet, W9.2)

The server can take a driver-licence application, have an officer approve it and make the licence PDF, but **there is no page for it yet**, no fee, and no renewal or suspension. The **driver identity card** is a different document: issue and re-issue it from the driver's profile.

---

## 10. Fitness inspection (Available, P3.3)

**Who:** inspectors; Traffic Division countersigns. **Where:** *Fitness inspection*, or from the approval task.

1. **Start inspection** for a vehicle (kind: initial, annual, re-inspection). The checklist (version 1) loads: brakes, lights, chassis/body, speedometer/odometer, battery mounting, passenger capacity, no illegal modification, **horn** (dB), **speed controller** (km/h), and tyres (optional).
2. If *fee before inspection* is on (default), the **fitness fee** invoice appears; pay it (counter or test payment) before you can complete.
3. Mark each item **Pass** or **Fail**; enter measured values. The form tells you the outcome as you go: it fails automatically if the horn is above the limit (40 dB) or the speed controller above the maximum (25 km/h).
4. **Complete.**
   - *Pass:* a certificate is created, **waiting for countersign**.
   - *Fail:* a **defect notice** PDF is produced and a re-inspection path is offered (**Start re-inspection**) after repair.
5. **Countersign** (Traffic Division): from *Fitness → Waiting for countersignature*. The certificate becomes **Valid** for a year minus a day from that day. Refusing to countersign revokes it and requires a re-inspection.
Certificate PDF and defect notice download from the inspection page.

---

## 11. Fees, invoices and payments (Available in part, P4.1; the rest Planned, P4.2/P4.3)

**Fees** (Schedule II, editable by date in Settings → Fees): application form 100 Tk · registration 8,000 Tk (2-seat) / 10,000 Tk (4-seat), once, paid with the application · annual renewal 4,000 / 5,000 Tk · fitness inspection 1,000 Tk. Plate and Blue Book are free. Other fees (duplicates, transfer, late renewal) are inactive until DSCC decides.

**Application fees.** One invoice (form + registration fee) for the application stage. Counter: record the receipt number or upload the receipt scan at submission. Online: pay when the application awaits payment.

**Annual cycles.** Each year from the first anniversary a renewal is due. 60 days before the anniversary the renewal invoice is created and reminders go out (60, 30 and 7 days). When the renewal is paid **and** the fitness certificate covers the period the cycle is *Compliant*; if the due date passes unpaid it becomes *Overdue* (and the vehicle stops being "legally eligible"). An authorised officer can **waive** a cycle with a written reason.

**Invoices (`Fees & revenue`).** Statuses: Unpaid → Partial → Paid; Cancelled; Refunded (P4.3). Tax officers can create and cancel invoices. **Record counter payment** (operator / tax officer) takes a receipt number and optionally a scan. **Test payment** exists only in test mode.

**Planned (P4.2):** online payment through bKash, Nagad, Rocket and SSLCommerz, bank slips, automatic receipts (PDF + SMS). **Planned (P4.3):** bank-statement upload and matching, unmatched queue, refund decisions with two-person approval. Until then revenue figures are interim.

---

## 12. Appeals (Available, P3.5)

A rejected application gets a **rejection notice** (due within 7 working days) and the applicant has **10 working days** to appeal. The citizen opens the application and chooses **Appeal** with a statement. The appeals officer decides: **Uphold** (rejection stays, final) or **Overturn** (the application goes back into review). Both decisions need a written reason and are in the timeline. The notice and the deadline use the rule values of the day of the decision.

---

## 13. Notifications and messages (Available, P3.6; the real text messages in X8.2)

The system sends email and a short **text message** when something important happens: application submitted, returned, approved, rejected, registration issued, fee due and reminders, fitness result, appeal outcome, over-limit alerts to approvers.
- **Bell icon** (top bar): your in-app notices; click to open the item; mark as read.
- **Message templates and rules** (Settings → Notifications, admin): each event has a Bangla and an English template with `{placeholders}`, and a rule saying who gets it and by which channel. Editing a template takes effect at once; the log shows what was sent and whether it was delivered.
- Emails are sent in the background; a failure is retried and recorded, and never blocks the action that caused it.

### 13A. Text messages (X8.2)

A text message is a **short English sentence** (at most 60 characters, the `DSCC: ` prefix counted) that says the one thing the citizen must know: `DSCC: App APP-2026-000123 approved. Pay fee in portal.` It never carries a link, an identity number or an address.

- **Every event that sends an e-mail also sends a text** — the people who get the e-mail get the text. The one exception: someone who is told **for information only** (the owner of a vehicle whose fine somebody else pays) gets the e-mail as a record and **no text** — a message on the phone of a person who owes nothing is a nuisance.
- **A reason that is too long gives way.** When an application is sent back, the reason the officer wrote is free text and can be longer than a text message. The text then carries the **beginning** of the reason (cut at a whole word, never in the middle of a number), so the application number always survives. The **whole** reason is in the e-mail, in the app and in the portal.
- **The one-time code at registration** arrives by SMS **or** by e-mail, as the citizen chooses on the sign-up screen. The code is valid for **ten minutes**, a wrong code may be typed **five times** and then the code is locked, a new code may be asked for **not before sixty seconds**, and **five** codes may go to one phone **per hour**. Asking for a code gives the same answer whether the account exists or not.
- **The SMS log** (Settings → SMS log; the permission `notification.sms_log_view`): the date, the event, the phone **in full**, the status and what the gateway answered. A one-time code shows as **"OTP (hidden)"**, never as the code. There is **no resend** button — the log is a record, not a control.
- **The statuses:** *Waiting to send* · *Sent* · *Failed* (a temporary fault; it was tried again) · *Rejected* (the gateway will never take it — a wrong number) · *Gateway refused* (a wrong key or no credit left; **it is not retried** and the administrator is told **once an hour**).
- **Switching the texts off:** the setting `SMS_ENABLED` (System settings) stops every text; `SMS_ENABLED_<EVENT>` stops one event (for example `SMS_ENABLED_APPLICATION_APPROVED`).
- **The gateway:** sendmysms.net. Put `SMS_PROVIDER=sendmysms`, `SMS_API_URL`, `SMS_API_USER` and `SMS_API_KEY` in the local `.env` (**the key is typed by you; it is never written in the code, the logs or the chat**) and run `make sms-test PHONE=01XXXXXXXXX` to send one test text.

---

## 14. Settings and administration (Available, P1.x)

**Users.** Create a staff user (Keycloak account + DSCC record), reset a password (sends a temporary one), disable or enable, force log-out. Assign **roles** with a scope (all / office / zone) and optional dates. *Login history* shows sign-ins and failures.

**Roles & permissions.** Roles are bundles of permissions; the matrix shows each. System roles cannot be deleted. Permission changes apply on the user's next request.

**Settings hub (`/settings`):**
- *Regulatory rules* — values like the 5-vehicle limit and its mode, validity years, deadlines, speed and horn limits, reminder days. A change from a date never edits history: it closes the old version and starts a new one.
- *Fees* — amounts by date, with the active/inactive flag.
- *Working calendar* — weekends and holidays used for working-day deadlines.
- *Geography* — zones (colour, name, quota — a quota change needs the approval reference), wards, garages, routes, restricted roads, slow areas, charging and parking.
- *Offices*, *approval policies* (the step chain per type/zone) and *notification templates*.

**Audit log.** Every write (create, change, approval, payment) records who, when, what and the before/after values, personal data in full; only secrets (passwords, one-time codes, tokens, keys) show as hidden. Auditors and admins can filter and export it. Entries cannot be edited or deleted.

---

## 15. The public homepage (H1)

The homepage is the **public front page** — no sign-in, Bangla by default, English on one click.
It is **static files** in `homepage/`, served by the same nginx container as the portals, and it
has **no admin screen**: its content is edited in the **JSON files**, and it needs a deploy.

### 15A. What the administrator changes, and where

| What | File | What is in it |
| --- | --- | --- |
| The **words** of every page | `homepage/content/bn.json` and `homepage/content/en.json` | the key → text pairs, e.g. `"nav.home": "হোম"`. Both files must keep the **same keys** — a key that is only in one of them shows the Bangla text on the English page |
| The **notices** | `homepage/content/notices.json` | one entry per notice: the date, the Bangla and the English title, and an optional file under `homepage/assets/notices/`. Newest first — put the newest at the top |
| The **fees** | `homepage/content/fees.json` | the fee rows (the label in both languages, the amount). **The fees are the law's business**: `docs/REVISION_X.md` §5 and the Gazette are the sources; change them only when the Gazette changes, and change them here **and** in the registry, so the homepage and the portal do not disagree |
| The **FAQ** | `homepage/content/faq.json` | the questions and the answers, in both languages |
| The **services** | `homepage/content/services.json` | the four services: who can apply, the papers, the steps, the fee line |
| The **contact and the address** | `homepage/content/contact.json` | the address, the hotline, the office hours, the e-mail |
| The **logos** | `homepage/assets/` | the DSCC logo and the emblem. The files in the repository are **placeholders** — the official files are added by the human |

### 15B. How to change something

1. Open the file in an editor. The JSON is plain and indented with two spaces; the keys are in
   the same order as the page they appear on.
2. Keep the **same keys in both language files**. The link checker (`python3
   scripts/check_homepage_links.py`) fails if one file has a key the other does not, and the
   Playwright spec checks the same thing.
3. Run the checker: `python3 scripts/check_homepage_links.py`. It says how many pages and keys it
   read and that everything is in order.
4. Deploy. In development the files are served straight from the folder, so a change is visible
   at once; in production the image carries them, so a **rebuild** is needed.

### 15C. The configuration (never edited by hand)

`homepage/config.js` is **generated when the container starts**. Do not edit it: the next start
overwrites it. Change the environment instead (`.env` in development, `.env.prod` in
production):

| Variable | What it is | Default |
| --- | --- | --- |
| `HOME_BASE_PATH` | the path the site is served under | `/` (development), `/erickshaw/` (production) |
| `HOME_CITIZEN_URL` | where the "new application" and "citizen login" buttons go | `http://localhost:8080/citizen/` |
| `HOME_OFFICER_URL` | where the "officer login" button goes | `http://localhost:8090/officer/` |
| `HOME_SIGNUP_PATH` | the path of the sign-up, appended to the citizen URL | `register` |
| `HOME_APPLY_URL_TEMPLATE` | how an application link is built (`{citizen}` and `{kind}`) | `{citizen}apply?kind={kind}` |
| `HOME_DEFAULT_LANG` | the language when the visitor has not chosen one | `bn` |

After a change, **restart the web container** — the file is written at start-up.

### 15D. The prefix (`/erickshaw/`)

The same homepage files serve the site at `/` and at `/erickshaw/`, because the links inside the
site are relative. For the **portals** the prefix is a **build** variable (`VITE_BASE_PATH`), so
a change of the prefix needs a **rebuild**, not a restart. `docs/DEPLOY_SPECTRUMBD.md` lists
every setting the prefix touches (28 of them) and `make up-prefix` simulates it locally.

---

## 16. Citizen portal (Available in part, P3.1, P3.5)

`/citizen/` pages: **Home** (my e-rickshaws, dues, alerts) · **New application** · **My applications** (track the timeline, answer a clarification request, appeal a rejection) · **My e-rickshaw** (plate, QR, Blue Book download, drivers, garage). **Pay dues**, **Receipts**, **Complaints** and **Profile** are completed with P4.2 / P6.3.

**Signing up.** Enter your email and verify the emailed code; then link your NID so existing records are found. Owners without an email apply at a counter.

---

## 17. Public QR verification (Available as API, P3.4; page and field app Planned, P6.1)

Scanning a plate's or card's QR opens a link that asks you to sign in. Staff are then taken to the vehicle or owner profile; a citizen sees only a note to use the officer app. An unknown or replaced code says "not found". Nothing about the vehicle is public.

---

## 18. Not built yet (30 Nov 2026)

| Area | What is missing |
| --- | --- |
| Garages (W9.1) | photos, approval number, occupancy on screen, freeing places, some capacity rules |
| Driver licence (W9.2) | all screens, citizen application, fee, expiry, suspension, renewal |
| Enforcement and accidents (W10) | a form to file a case, accident entry, violation and accident lists on profiles |
| Demo data and final check (W12) | the demo data set, demo script, end-to-end audit |
| Real integrations | payment providers, SMS and push providers, real NID service (all are mocks today) |
| Later phases | security and performance hardening, deployment pipeline, AI assistant, optional GPS |

Sections elsewhere in this manual that still describe older plans (field app, complaints) were replaced by Revision W (`docs/REVISION_W.md`).

---

## 19. Running the system

**Development** (`docker compose up`, then `make migrate`, `make seed`, `make seed-dev-users`; see `README.md`): stack on `http://localhost:8080`, test users with the password in `.env`.

**Production** (`docker-compose.prod.yml`, one command; the full guide is `DEPLOY.md`: zip, scp, SSH tunnel, unzip, deploy): copy `.env.prod.example` to `.env.prod`, fill the secrets (`infra/scripts/gen-secrets.sh` prints them), set the public address and the first administrator, then
`docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build`.
It migrates, seeds the masters (rules, fees, roles, zones), creates the first administrator, configures Keycloak and starts everything behind one port. The first administrator signs in at `/officer/` with the temporary password and is asked for a new one and TOTP.
**Back up and keep safe:** the database volumes, and the two secrets `PII_ENCRYPTION_KEY` and `PII_HASH_PEPPER` (losing them makes stored NIDs unreadable; printed QR codes hold only a random token and do not depend on a key).

---

## 20. Troubleshooting

| You see | Meaning and what to do |
| --- | --- |
| "This invoice cannot be paid now." | The invoice is already paid or cancelled, or the receipt number is missing: enter the counter receipt number or upload the scan |
| Approve is blocked with a red message | A gate is not met (documents unverified, no passing inspection, not countersigned, limit not acknowledged, quota full). The message names it |
| An application stays *Approved* | Issuing failed (for example the per-owner limit is blocked or the zone is full); the reason shows on the application |
| Map shows no tiles | The OpenStreetMap server is unreachable; layers still draw. Production needs its own tile server |
| Heat or scans look empty | No field scans in the chosen window yet |
| Revenue tiles are missing | Your role has no revenue permission |
| "NID not recorded" / NID-missing flag | The owner was added without a NID; add it later from the owner profile to enable limit checks |
| A page is missing from the menu | Your role has no permission for it; ask an administrator |
