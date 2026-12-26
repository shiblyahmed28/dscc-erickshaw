# MANUALS.md — how each feature works

> **Revision X (`docs/REVISION_X.md`) wins over this file.** Agreed: no masking for staff; secrets stay hidden; NIDs stay encrypted at rest and out of URLs; invented, realistic sample data (ADR-X01, ADR-X02). Masking was removed from the code in X2.1.

A plain-language guide to the DSCC E-Rickshaw system: who uses each feature, the steps, and the rules the system applies for you. Features are marked **Available** (built and committed through P5.3) or **Planned** (phase in brackets; see `docs/WORKPLAN.md`). Rules, fees and limits quoted here are *values stored in the database* (Settings → Regulatory rules / Fees), not fixed in code; the numbers shown are today's defaults from S.R.O. 384-Law/2026 as amended by S.R.O. 392-Law/2026.

Contents: 1 Getting started · 2 Roles · 3 Dashboard · 4 Map view · 5 Applications · 6 Approvals · 7 Registration documents · 8 Profiles · 9 Garages · 10 Fitness inspection · 11 Fees, invoices and payments · 12 Appeals · 13 Notifications · 14 Settings and administration · 15 The public homepage · 16 Citizen portal · 17 Public QR verification · 18 Not built yet · **19 Running the system (the credentials, the workflows, the commands)** · 20 Troubleshooting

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

| Role (code) | Typical person | Main things they can do |
| --- | --- | --- |
| Super admin (`super_admin`) | Vendor/IT | Everything; the only one who edits the Super admin and Admin roles |
| Admin (`dscc_admin`) | DSCC system administrator | Users, roles, settings, audit; sees all pages; may also act on any approval task when needed (ADR-R-022, kept by the human on 2026-12-08) |
| Operator (`data_entry_operator`) | Counter staff (office scope) | Enter counter applications, create persons, record counter payments |
| Officer (`officer`) | Processing officer (zone) | Verify documents, return an application, request clarification, check NID; profiles, garages, applications, issue documents. **X10.1: the former Reviewer is part of this role** |
| Inspector (`police_inspector`) | Fitness inspector (zone) | Record inspections, field scans, violations |
| Traffic countersigner (`police_countersigner`) | Traffic Division | Countersign fitness certificates |
| Approver (`cro`) | Final decision maker (all zones, unless limited) | Final approval or rejection, escalation, suspension, appeals |
| Tax officer (`finance_officer`) | Revenue staff | Invoices, cancellations, waivers, revenue reports, refunds (P4.3) |
| Enforcement officer (`case_officer`) | Field enforcement (zone) | Cases and actions (P6.2) |
| Auditor (`auditor`) | Oversight | Read-only everywhere, audit log |

A person can hold several roles, each with its own scope and optional start/end dates (Users → Roles). Changes take effect at the person's next click. The module roles (licence verification, driving examiner and issuer, garage inspector, licence issuer, committee, manufacturer, police administrator, operator and viewer) stay as they were. To make a role of your own, see §2A.

### 2A. How to create a custom role (X10.1)

1. **Administration → Roles → নতুন রোল.** Give it a code (small English letters, digits, `_`), the names in Bangla and English and a short description. The super admin also picks the organisation (DSCC, Police, Manufacturer or Committee); everyone else makes roles for their own organisation.
2. **Start from an existing role** (optional): its ticks are copied; change them freely — what you untick stays off.
3. **Permissions by module**: each row is a module (Registration, Police fitness, Driving licence, …), each column a kind (pages, actions, fields, reports). The ⇅ button ticks or clears a whole row or column (never the settings rights: tick those one by one). Type in **অনুমতি খুঁজুন** to find a permission by name or code. A page right (`page.*`) shows the menu item and opens the page; without **ড্যাশবোর্ড** the user starts on their first allowed page.
4. **পূর্বনির্ধারিত জোন** (default zones): *all*, or the operating zones, wards or offices the role usually works in. They are filled in for you when you give the role to someone, and you can narrow them there. What a person may reach is always the zones of their own assignment.
5. **রোল তৈরি করুন.** Then **Users → a person → Add role**: choose the role (the zones fill in), adjust the zones and dates, save. The person sees the change at their next click.
6. You cannot give rights you do not hold yourself, and only the super admin edits the Super admin and Admin roles. A role nobody ever held can be deleted; otherwise **রোল নিষ্ক্রিয় করুন** (its users lose its rights, the history stays).

Example (the prompt's manual test): "Driving desk Zone-1" — start from *ড্রাইভিং পরীক্ষক*, untick *ড্যাশবোর্ড*, default zone *বেগুনি অঞ্চল* (Z1); the user then sees only the driving and licensing pages, and a Manufacturer link shows *অনুমতি নেই*.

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

**Who:** police inspectors, police countersigners, DSCC officers and the CRO (each for their own step). **Where:** *My approvals*. A licence that waits to be issued by hand (a manufacturer's) is listed at the top for whoever may issue it.

**How steps work.** On submit, the active approval policy for the application's type and zone is copied onto it. For a new registration the chain is **fitness fee → inspection booking → Inspector → Traffic countersigner → registration fee → DSCC officer (documents) → CRO (decision)**. The next step opens when the previous one is done. Later changes to the policy never alter applications already in flight.

**The inbox.** Tabs: *Unclaimed* (for your role), *Mine* (claimed by you), *All* (if you may see all), *Done*. Search by application number. Open a task to see the application, documents, flags, limit breakdown and history.

**Acting on a task.**
- **Claim** it (so colleagues don't duplicate work), or just act.
- **Approve** (optional comment) — moves to the next step.
- **Return** — sends it back with a reason; the applicant/operator fixes and resubmits, and it restarts at the step that returned it.
- **Reject** — final step; needs a reason in **both** Bangla and English (20 or more characters each; the number is a DSCC setting).
- **Escalate / reassign** — for users with those permissions.

**Gates (the system blocks approval until true):**
- *DSCC officer:* every document marked **Verified** (use *Verify* / *Reject document* on each).
- *Inspector:* a **passing** fitness inspection exists (start it from the task; see §10).
- *Traffic:* the certificate is **countersigned** — the *Countersign and approve* button does both.
- *CRO:* documents verified, fee paid, per-owner limit acknowledged if flagged, zone quota available.
A red message under **Approve** explains exactly what is missing.

The chains in force today (with the licence applications) are listed in [MANUAL_TESTING.md §17](MANUAL_TESTING.md); long inboxes need the search box.

**Questions to the applicant (X11).** A question stops the clock. The answer and its files show in the *Questions* panel of the task and of the application. For an applicant without an online account the counter records the answer there; the clock then runs again.

**Deadlines.** 30 working days (holidays and weekends excluded). For a registration they are counted from the day the registration fee is paid, not from the submission. Overdue applications are counted on the dashboard.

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

**Driver profile (`/drivers/<id>`).** Driver number, ID card status, identity, age, addresses, education, driving licence applications, current vehicles and shifts, history. A driver profile appears when the person submits a driving licence application; naming someone as a vehicle's driver does not make one. An older profile without an application shows a warning.

**Print.** Each profile prints on A4 without the menu, with a "printed by … on …" line. **Add person** (Owner profiles) and **Add e-rickshaw** create records outside the wizard (permission required); Driver profiles have no add button, because a profile comes only from a driving licence application. Data is never deleted: ownerships, driver assignments and registrations are closed with an end date, so history stays.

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

### 9B. Driving licence (Available, X6)

The citizen's form is pre-filled from their profile (they still save each part). The citizen (or the counter) applies, pays the learner fee after submitting, and the licence verification officer approves: the **learner permit** is issued. The examiner books the exam at a published slot, signs the score sheet and records the attempt (or an absence); after a pass the examiner approves the exam stage, the applicant pays the licence fee and the issuing officer decides. The driving licence then replaces the permit. Step by step: [MANUAL_TESTING.md §15](MANUAL_TESTING.md). The **driver identity card** is a different document, issued from the driver's profile.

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

**Annual cycles.** Each year from the first anniversary a renewal is due. 60 days before the anniversary the renewal invoice is created and reminders go out (60, 30 and 7 days). When the renewal is paid **and** the fitness certificate covers the period the cycle is *Compliant*; if the due date passes unpaid it becomes *Overdue* (and the vehicle stops being "legally eligible"). An authorised officer can **waive** an open or overdue year with a written reason (vehicle profile → Dues → *Year to waive*).

**Invoices (`Fees & revenue`).** Statuses: Unpaid → Partial → Paid; Cancelled; Refunded (P4.3). Tax officers can create and cancel invoices. **Record counter payment** (operator / tax officer) takes a receipt number and optionally a scan. **Test payment** exists only in test mode.

**Planned (P4.2):** online payment through bKash, Nagad, Rocket and SSLCommerz, bank slips, automatic receipts (PDF + SMS). **Planned (P4.3):** bank-statement upload and matching, unmatched queue, refund decisions with two-person approval. Until then revenue figures are interim.

---

**Next step for the citizen (X9.4).** In the citizen portal every application shows where it stands (a step tracker) and **what to do next** in one box with a button: pay a fee, fix a returned application, book or attend an inspection, collect. The home page has a card **"আপনার করণীয়" / "Your to-do"** with only the things that wait for the citizen. When the office, the police or a committee is the one being waited for, the box says so and has no button. On the officer's review page, the panel **Waiting for** names who is waited for and since when. E-mails about a change end with the same "Next step" sentence.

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
- **The gateway:** CloudXino (sms.cloudxino.com). Put `SMS_PROVIDER=cloudxino`, `SMS_API_KEY` and `SMS_API_SECRET` in the local `.env` (**typed by you; they are never written in the code, the logs or the chat**) and run `make sms-test PHONE=01XXXXXXXXX` to send one test text.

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

**Citizen accounts (X9.3).** *Settings → Citizen accounts* (`page.citizen_accounts`): search a citizen by name, mobile, e-mail, application, registration or licence number (or NID), open the profile and see the applications, licences, vehicles, payments, cases, messages and history. Buttons appear only for the permissions you hold: edit details, change sign-in (mobile, e-mail, username — a reason is needed), send a reset link by SMS or e-mail, temporary password (super administrator only), lock / unlock, sign out everywhere, link to another person. Every action is in the audit log.

---

### 14A. Settings changed on 2026-12-24
- **End-of-life warnings** (Settings → DSCC → Registration): the owner is told once at each number of days before the vehicle's economic life ends (default 90 and 30).
- The four "adapter on" switches were removed because they changed nothing. Use **Text messages on** to stop SMS.

## 15. The public homepage (H1, redesigned in X10.8)

The homepage is the **public front page**: no sign-in, Bangla by default, English on one click,
big text (17 px and up), big buttons (48 px) and no sideways scrolling on a 360 px phone. Its
shell is a few static files in `homepage/` (served by the same nginx container as the portals),
but **what it says is edited in the Officer portal**, under **Master settings → Homepage
management** (হোমপেজ ব্যবস্থাপনা). No deploy is needed to change a word.

### 15A. What the administrator changes, and where

Everything is in **Master settings → Homepage management** (permission `homepage.manage` to
edit, `homepage.publish` to publish; the super administrator and the DSCC administrator have both):

| Tab | What you do |
| --- | --- |
| **Pages and blocks** | The list of pages: drag a page, or use the arrow buttons, to change the order; the switch shows or hides it. For each page choose its colour, icon and where it appears (top menu, footer, both or neither). A page is made of **blocks**: Text, Steps, Checklist, Fee table, Picture guide, FAQ, Notices, Contact, Call-to-action (plus the home page's Hero, Service cards, Status check and Help band). Add, edit, reorder and hide blocks |
| **Media library** | Upload a picture (PNG, JPG, WebP) or a notice PDF. A picture **must have alt text in Bangla and in English**; a PDF needs a title. Choose the logo and the hero photo here. A file that a page uses cannot be removed |
| **Notices** | A date, a title in both languages, an optional PDF, an optional "show from / until" window and a "new" mark |
| **Versions** | Every publish is kept. Restore an old one into the draft (it goes live only when you publish it) |

**Fees are never typed.** A Steps or Fee-table block names the fee by its **code**
(for example `FITNESS`); the public page reads the amount from the fee table when it is shown. To
change a fee, change it in **Master settings → Fees**, not here.

### 15B. How to change something

1. Open **Master settings → Homepage management**. The banner says which version is live and
   whether the draft has changes that are not live yet.
2. Edit. Nothing is public yet: edits stay in the **draft**.
3. Press **Preview the draft**. It opens the public site with a signed link (valid 15 minutes) that
   shows the draft; the public still sees the live version. Check it on a phone.
4. Write a note (what changed) and press **Publish** (needs `homepage.publish`). The public site
   shows the new version within a minute. Everything you did is in the audit log.
5. A mistake? **Versions → Restore** brings an older version back into the draft; publish it to
   make it live.

The words of the page's frame (the menu labels, the status form, the sign-in page) are not content:
they are in `homepage/content/bn.json` and `en.json` (same keys in both; `python3
scripts/check_homepage_links.py` checks it, also the keys the scripts use, the images and the links).

**The status check.** On the home page a visitor can type an **application number and the
mobile number** and see the steps so far and the next step. It answers only when both match;
otherwise it says one neutral sentence ("these numbers do not match"). It shows no name, NID or
address, and is limited to 10 tries a minute per address (setting `HOMEPAGE_STATUS_RATE`).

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

## 18. Not built yet (25 Dec 2026)

| Area | What is missing |
| --- | --- |
| Real integrations | payment providers, push provider, real NID service (mocks today); the SMS gateway (CloudXino) is built and was checked live by the human on 25 Dec 2026 |
| Later phases | local AI assistant for officers (X15), the rest of the mobile app (in progress), optional GPS |

Open defects and questions: `TODO.md`. Sections elsewhere in this manual that still describe older plans (field app, complaints) were replaced by Revision W (`docs/REVISION_W.md`).

---

## 19. Running the system

### 19.1 The local stack

```bash
cp .env.example .env          # once
make up                        # docker compose up -d
make migrate                   # apply the migrations
make seed                      # masters: rules, fees, roles, policies, calendar, zones
make seed-dev-users            # the demo users (DEBUG only)
make wait-healthy              # until every service is healthy
```

**Where everything is on the host** (the defaults in `.env`; every port is bound to `127.0.0.1`):

| What | URL / port | Notes |
| --- | --- | --- |
| Public homepage | `http://localhost:8080/` | nine pages, Bangla first (H1) |
| Citizen portal | `http://localhost:8080/citizen/` | |
| Officer portal | `http://localhost:8090/officer/` | `OFFICER_PORT` |
| Keycloak (the login page) | `http://localhost:8081/` | `KEYCLOAK_HOST_PORT` |
| Mailpit (the mail inbox) | `http://localhost:8025/` | **every e-mail the system sends lands here** — open it instead of a real inbox |
| MinIO console (the files) | `http://localhost:9001/` | `MINIO_CONSOLE_HOST_PORT`; the API is on `9002` |
| PostgreSQL | `127.0.0.1:5433` | `POSTGRES_HOST_PORT`; `make psql` is easier |
| The API | `http://localhost:8080/api/v1/` | `PUBLIC_BASE_URL` |

**The two portals run on two ports from one `docker compose up`** (W1.3). The officer portal is on
`8090`, the citizen portal and the homepage on `8080`, and nginx routes `/api/` to the backend on
both.

### 19.2 The credentials — every one of them

> **These are the DEVELOPMENT credentials, and they are meant to be published.** The `.env` file
> holds the real values; the table names the key and what it is. In production **none of these
> defaults survive**: `infra/scripts/gen-secrets.sh` prints fresh secrets and `DEPLOY.md` says
> where they go.

**The services** (`.env` → the defaults in `.env.example`):

| Service | Key | Development value | What it is |
| --- | --- | --- | --- |
| PostgreSQL | `POSTGRES_USER` | `dscc` | the app's database user |
| | `POSTGRES_PASSWORD` | `change-me-db` | |
| | `POSTGRES_DB` | `dscc_erickshaw` | |
| Keycloak | `KC_BOOTSTRAP_ADMIN_USERNAME` | `admin` | the Keycloak master admin |
| | `KC_BOOTSTRAP_ADMIN_PASSWORD` | `change-me-kcadmin` | **the Keycloak login you use to create realms and clients** |
| | `KEYCLOAK_ADMIN_CLIENT_ID` | `backend-admin` | the client the backend calls the admin API with |
| | `KEYCLOAK_ADMIN_CLIENT_SECRET` | `change-me` | |
| MinIO | `MINIO_ROOT_USER` | `dscc-minio` | the S3-compatible store for the files |
| | `MINIO_ROOT_PASSWORD` | `change-me-minio` | |
| Django | `DJANGO_SECRET_KEY` | `change-me-django` | signs the sessions and the tokens |
| | `PII_ENCRYPTION_KEY` / `PII_HASH_PEPPER` | generated | **the two that make the stored NIDs readable** — losing them loses the NIDs |
| | `SUPER_ADMIN_EMAIL` | `admin@dscc.local` | the first administrator |
| | `SEED_ADMIN_EMAILS` | `shiblyahmed28@gmail.com,sis.sumon@gmail.com` | the administrators `make seed-admins` creates |
| | `DEV_SEED_PASSWORD` | `change-me-Dev-seed-1` | the password of every dev user below |
| SMS | `SMS_API_KEY` / `SMS_API_SECRET` | *empty* | **the real gateway's credentials — the human types these in by hand, and they are never in a chat, a log or a commit** |

**The demo users** — all of them are created by `make seed-dev-users` (the command refuses to run
unless `DJANGO_DEBUG=true`, and it is safe to repeat). The **staff** users all have the password
`DEV_SEED_PASSWORD` from `.env`; at the first sign-in Keycloak asks for a new password and for
TOTP enrolment. The **citizen** user has no password at all — it signs in with a one-time code.

| Email | Who they are | Role and scope |
| --- | --- | --- |
| `admin@dscc.local` | Super admin | `super_admin`, everything (this is `SUPER_ADMIN_EMAIL`) |
| `dscc.admin@dscc.local` | DSCC administrator | `dscc_admin`, all of DSCC |
| `e2e.officer@dscc.local` | The e2e officer | `dscc_admin`, all of DSCC, **TOTP-exempt** (the Keycloak realm role `mfa-exempt-e2e`) — the Playwright suite signs in as this one (`E2E_OFFICER` in `frontend/e2e/helpers.ts`) |
| `e2e.second@dscc.local` | The second e2e administrator | `dscc_admin`, TOTP-exempt; approves what the e2e officer wrote (`E2E_SECOND` in `frontend/e2e/helpers.ts`) |
| `officer@dscc.local` | Processing officer | `officer`, all zones — the profiles, the garages, the applications, the issued documents |
| `operator@dscc.local` | Counter operator | `data_entry_operator`, office scope `HQ` — files counter applications and takes counter payments |
| `approver.z1@dscc.local` | Approver | `cro`, operating zone `Z1` only (the example of the optional zone limit) — the final approval |
| `reviewer@dscc.local` | DSCC officer (the former reviewer) | `officer`, all zones — checks the documents (X10.1: the Reviewer was merged into the Officer) |
| `inspector@dscc.local` | Police inspector | `police_inspector`, all zones — the fitness inspection |
| `traffic@dscc.local` | Police countersigner | `police_countersigner`, all zones — the countersign |
| `police@dscc.local` | Police viewer | `police_viewer`, all — read-only |
| `police.admin@dscc.local` | Police administrator | `police_admin`, all — configures the police TOTP settings |
| `approver@dscc.local` | CRO | `cro`, all zones — the final approval |
| `manufacturer.admin@dscc.local` | Manufacturer administrator | `manufacturer_admin`, all, organisation `MFR-SAMPLE` |
| `citizen@example.com` | The demo citizen | a citizen — **no password**; the one-time code arrives by e-mail (Mailpit) or SMS |

**The local test system (`dscc-qa`, `make qa-up`).** A second, separate copy of the system for
testing, with the demo data and realistic people. All of it is on this machine only.

| Page | Address |
| --- | --- |
| Homepage and citizen portal | `http://localhost:8280/` · `http://localhost:8280/citizen/` |
| Officer portal | `http://localhost:8290/officer/` |
| E-mails it "sent" | `http://localhost:8225/` |
| Keycloak administration | `http://localhost:8281/` (user `admin`, password `KC_BOOTSTRAP_ADMIN_PASSWORD` in `.env.qa`) |

Its passwords are made at random on each machine and stand only in the git-ignored `.env.qa`, so
they cannot be printed here. To see the password and the current authenticator code of a login, run
in your own terminal:

```bash
make qa-login LOGIN=demo.officer@demo.example
```

All staff logins below end in `@demo.example` and share one password; each needs the code too.

| Login | Role |
| --- | --- |
| `demo.dscc.admin` | DSCC administrator |
| `demo.police.admin` | Police administrator |
| `demo.officer`, `demo.officer2` | DSCC officer: checks documents, visits |
| `demo.cro`, `demo.cro2` | CRO: the final decision, appeals |
| `demo.data.entry.operator` | Counter operator |
| `demo.collection.desk` | Handover desk: documents, plates |
| `demo.finance.officer` | Fees, payments, reconciliation, VAT |
| `demo.police.inspector` | Fitness inspection (its code comes from its own authenticator, not from `make qa-login`) |
| `demo.police.countersigner` | Countersigns the fitness |
| `demo.police.operator`, `demo.police.viewer` | Police: data entry and counter; read only |
| `demo.case.officer` | Enforcement cases |
| `demo.garage.inspector` | Garage and charging visits |
| `demo.licence.verification.officer`, `demo.licence.issuer` | Licence applications: check; issue |
| `demo.dl.examiner`, `demo.dl.issuing.officer` | Driving test; driving licence |
| `demo.committee.chair`, `demo.committee.member`, `demo.committee.member2` | Manufacturer and model committee |
| `demo.manufacturer.user` | A manufacturer company |
| `demo.auditor`, `demo.report.viewer` | Audit log; reports |

| Citizen | Signs in with |
| --- | --- |
| `01300001001` (demo citizen with a vehicle) | the same password as the demo staff, no code |

**The demo data on another installation** (`make demo-seed`, or the demonstration server) has the
same logins. The password is `DEMO_STAFF_PASSWORD` of that installation's own `.env`; authenticator
codes come from the app each person set up at the first sign-in.

**The mobile app** has no accounts of its own: an officer signs in with an officer login and the
code, a citizen with a citizen login. The app opens the same Keycloak page.

| App file (`mobileapp/dist/`, made by) | Talks to |
| --- | --- |
| `dscc-erickshaw-local-….apk` (`make mobile-apk-local`) | the system on the laptop, over USB |
| `dscc-erickshaw-wifi-….apk` (`make mobile-apk-wifi IP=…`) | the system on the laptop, over Wi-Fi |
| `dscc-erickshaw-live-….apk` (`make mobile-apk-live`) | the live server |

**Where the codes and the letters go:** every e-mail — the OTP, the notifications, the letters —
is written to **Mailpit** (`http://localhost:8025/`) while `EMAIL_MODE=mailpit`. It is not sent to
the internet, so a demo citizen's code is read there. `make mail-test TO=you@example.com` sends
one to a real address; `make sms-test PHONE=01712345678` sends one through the configured SMS
provider (`SMS_PROVIDER=mock` writes it to the outbox instead of sending it).

### 19.3 The workflows, end to end

Each of these is a chain; the screen the person sits at is named, so a new officer can follow it
on paper.

**A. A citizen registers an e-rickshaw.**

1. The citizen signs up at `/citizen/` — email address, then the **one-time code** (by e-mail or,
   since X8.2, by SMS; the citizen chooses). Keycloak creates the account; the code is hashed,
   valid for 10 minutes and good for 5 tries.
2. The citizen applies at `/citizen/vehicles/` — the chassis number is looked up **silently** (no
   hit means a new vehicle), the owner's details and the address (a ward is picked on the map or
   typed as "other"), the garage, the driver's details (optional — the driver may be added later).
3. The system counts the applications against the **per-NID limit** and the **zone quota** and
   refuses if either is full (`NID_LIMIT_EXCEEDED`, `QUOTA_FULL`).
4. The form is bought (a number is issued) and the **Form-1** is filled in. On submit, the
   application's `op_zone` is decided from the address.
5. The **fitness fee** is paid (the fee code `FITNESS`), the vehicle is booked for the inspection,
   the police inspect it (Form-4, the five Schedule-IV items) and countersign it, the **DSCC
   verification officer** checks the documents, and the **CRO** approves.
6. The **registration fee** is paid; the registration, the plate number (`Dhaka South-GA-01-00001`)
   and the blue book are issued; the documents are printable and the citizen is told.

**B. An officer processes a counter application.**

`/officer/applications` → *New application* → choose the type → the wizard (Form-1, the vehicle,
the person, the garage) → *Buy form* → the fee invoice appears → *Record payment* (the counter
receipt number) → the chain runs as in A from the inspection onwards → the CRO approves → the
documents are issued and collected.

**C. The inspection.** The police book the vehicle; the inspector records the checklist (Form-4:
the brakes, the lights, the horn, the speed controller, the chassis and the body) and the
verification (documents, NID, chassis) — an inspection of an application **cannot pass** unless
all three are ticked (`INSPECTION_VERIFICATION_REQUIRED`) — then the Traffic Division
countersigns. The certificate is valid for `FITNESS_VALIDITY_MONTHS` months from the countersign
day.

**D. The changes after registration** (W8.1) — each is its own application, its own number and its
own service fee, and each ends at the DSCC verification (no police, no CRO):

- **Owner data change** — the new name or the new address. A change of ward **re-formats the
  plate number with the same serial** (`-61-` instead of `-01-`) and the old number is kept in the
  history; a new address in the same ward keeps the number.
- **Vehicle change** — the battery, the colour, the body. **Never the chassis**: a different
  chassis is a new vehicle and a new registration.
- **Driver change** — add or remove a driver. The removal ends that driver's assignment only (the
  row is closed, the history kept).

**E. The SMS** (X8.2). Every event that sends an e-mail also sends a **short English SMS** (≤ 60
characters) to the recipients who have a mobile. The text lives in the notification template, so
an administrator can edit it. The **SMS log** (`/officer/admin/sms-log`, permission
`notification.sms_log_view`) shows the date, the event, the phone **in full**, the status, the
provider's answer and the retry count; an OTP row shows **"OTP (hidden)"** and has no resend
button. A wrong key or no credit → `FAILED_PROVIDER`, no retry, and one alert to the
administrators an hour.

**F. The public homepage** (H1). Nine pages served by nginx on the citizen origin. The content is
**edited by hand** in `homepage/content/*.json` and needs a deploy; there is no CMS. The runtime
configuration (`config.js`) is generated when the container starts — never edit it by hand. Under
`/erickshaw/` in production the prefix comes from `VITE_BASE_PATH`.

**G. The production deployment.** `DEPLOY.md` has the whole guide (zip, scp, SSH tunnel, unzip,
deploy). Copy `.env.prod.example` to `.env.prod`, fill the secrets (`infra/scripts/gen-secrets.sh`
prints them), set the public address and the first administrator, then:

```bash
docker compose --env-file .env.prod -f docker-compose.prod.yml up -d --build
```

It migrates, seeds the masters (rules, fees, roles, zones), creates the first administrator,
configures Keycloak and starts everything behind one port. The first administrator signs in at
`/officer/` with the temporary password and is asked for a new one and TOTP.

**Back up and keep safe:** the database volumes, and the two secrets `PII_ENCRYPTION_KEY` and
`PII_HASH_PEPPER` (losing them makes stored NIDs unreadable; printed QR codes hold only a random
token and do not depend on a key).

### 19.4 The commands worth knowing

| Command | What it does |
| --- | --- |
| `make up` / `make down` / `make ps` / `make logs s=<service>` | the stack |
| `make wait-healthy` | wait until every service is healthy |
| `make migrate` / `make makemigrations` / `make shell` | the database |
| `make seed` | the masters (safe to repeat) |
| `make seed-dev-users` | the demo users above |
| `make seed-admins` | the administrators in `SEED_ADMIN_EMAILS` |
| `make psql` / `make kc-psql` / `make redis-cli` | into the databases |
| `make mail-test TO=you@example.com` | send one real e-mail |
| `make sms-test PHONE=01712345678` | send one SMS through the configured provider |
| `make simulate-application` | walk one synthetic application through every status (dev only) |
| `make simulate-committee` | walk a model-approval application through a committee round |
| `make simulate-days DAYS=7` | run the nightly compliance jobs for the next days (writes to the DB) |
| `make test-be` / `make test-be-path P=<path>` | the backend tests (all, or one path) |
| `make test-fe` | the frontend tests |
| `make e2e` | the Playwright suite (needs the frontend profile) |
| `make lint` / `make fmt` | ruff + mypy, eslint + prettier + tsc |
| `make ci` | the single gate: healthy, hygiene, lint, migrations, tests with coverage, build |
| `make backup` / `make restore f=<file>` | the database |
| `make purge-demo` | delete all the demo data, keep the masters (asks first) |

### 19.5 The deployment surfaces

| Surface | Where |
| --- | --- |
| The public homepage | `homepage/` (the content in `homepage/content/*.json`) |
| The officer portal | `frontend/` — `src/apps/officer/` |
| The citizen portal | `frontend/` — `src/apps/citizen/` |
| The mobile app | `mobileapp/` — partly built (7 of 17 parts), in progress again since 2026-12-25; its state: `mobileapp/STATUS.md` |
| The nginx configuration | `infra/nginx/` (`prefix-proxy.conf` for the `/erickshaw/` simulation) |
| The deployment | `DEPLOY.md`, `docker-compose.prod.yml`, `.env.prod.example` |
| The prefix spectrum | `docs/DEPLOY_SPECTRUMBD.md` |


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

---

## 21. Role guides (Revision X, X9.2)

Short step lists for seven roles. Each page named here is in the menu only when your role holds its permission (an administrator can build custom roles, so a menu may differ). Staff screens show the NID, mobile, e-mail and address in full; passwords, codes and tokens are never shown. The demonstration data (`make demo-seed`, development or demo installs only; the logins and numbers are in `backups/demo-sheet.md`) fills every list, map and report. The smaller starter data (`make seed-starter`) gives: about 20 vehicles in different states, 10 drivers (one learner), two makers with models and chassis, a committee and four cases.

### 21.1 Citizen (owner)
*Bangla: নাগরিক — মালিক*
1. Sign up with a mobile number or e-mail and the one-time code; add your NID in **Profile**.
2. **Apply**: buy the form, then fill the steps (owner, vehicle from the maker's chassis list with the sale code, zone and garage, drivers, documents, declaration) and submit.
3. The home page card **"আপনার করণীয় / What you do next"** lists every application waiting for you with one button (pay, fix a returned application, book the inspection, collect). Open an application to see the **step tracker** and the next-step box.
4. **Dues and fines**: pay a fee or a fine from the button; a paid fee changes the next step at once.
5. After registration: **Vehicles and licences** to renew, report changes or download documents. You only ever see your own records.

### 21.2 Counter operator (office)
*Bangla: কাউন্টার অপারেটর*
1. **Applications → New** for a citizen at the counter: find or create the person (NID search is by form, never in the address bar), then enter the application.
2. **Payments → Counter**: record cash, bank or pay-order payments with the receipt number; the counter-day page closes the day.
3. **Citizen accounts** (if granted): find an account, send a password reset link by SMS or e-mail, or ask a senior officer for more.

### 21.3 DSCC officer — document verification
*Bangla: কর্মকর্তা* (X10.1: the former verification officer, যাচাই কর্মকর্তা, is now part of the Officer role)
1. **Approvals**: open a task from your zone's list; the review page shows the tracker, the documents and who is being waited for.
2. Check each document, run the NID check, and tick *documents verified*. If something is wrong choose **Return** (with the reason the citizen will read) or **Request clarification**.
3. **Approve** when the gates are green. A blocked button names the gate that is not met.
4. Licence applications (garage, driving, manufacturer, model) have their own list under **Licences**.

### 21.4 CRO and issuing officer
*Bangla: সিআরও ও ইস্যুকারী কর্মকর্তা*
1. **Approvals**: the final approval of a registration (zone quota and the per-owner limit are checked; a limit warning needs your reason) or the decision of a licence application.
2. After the fee stands, the system issues the registration or licence; check the number and the PDF.
3. **Handover**: the citizen collects with a one-time code; the application ends as *Completed*.
4. **Appeals** and **Licences** (suspend, reinstate, cancel with a reason) are in the menu if your role holds them.

### 21.5 Police inspector
*Bangla: পুলিশ পরিদর্শক*
1. **Police → Slots and bookings**: set the inspection slots of your division; see who booked.
2. **Fitness**: record the inspection with the checklist; a passed certificate waits for the countersign.
3. **Enforcement → New case**: choose the offence, the vehicle or driver, add evidence; the fine invoice goes to the Government treasury. **Accidents** records an accident with its vehicles and people. You see only your division.

### 21.6 Manufacturer
*Bangla: নির্মাতা প্রতিষ্ঠান*
1. Sign in to the **Manufacturer portal** with the company login.
2. **Models**: ask for a new model or a larger quota (a committee decides).
3. **Chassis**: add chassis one by one or **Import** the Excel list with the pictures; record a **sale** to give the buyer a sale code (shown once; only its hash is kept).
4. **Reports → Manufacturer production** shows what you made and sold.

### 21.7 Administrators
*Bangla: প্রশাসক*
1. **Users** and **Roles**: create staff, give roles with a scope (zone or division) and dates; build a custom role from the permission list. Super admin: all; DSCC admin: DSCC; police admin: Police; manufacturer admin: the company.
2. **Settings**: every fee, limit, pass mark, validity and deadline lives here or in the fee table, never in code. Only the matching administrator can change a group.
3. **Citizen accounts**: search (NID by form), edit details, change the mobile, e-mail or username with a reason, send a reset link, set a temporary password (super admin only), lock or unlock, end all sessions, relink. Each action is audited and the citizen is told.
4. **Admin → Audit**, **Login events**, **SMS log**: who did what, who signed in, what was sent (one-time codes are never shown).
5. **Committees** (Administration): form a committee and seat its chair, secretary and members.

## 22. The help assistant (Revision X, X10.5)

A round button at the bottom corner of both portals opens a small chat window, in Bangla by default (the language switch changes it). It answers from a fixed list of questions, **not from an AI**: it can be wrong or say "I did not understand", and it never invents a fee, because every amount comes from the fee table and the settings.

There are **two assistants** (X14): one in the citizen portal and on the public homepage, another in the officer portal (labelled *কর্মকর্তা সহকারী*, Officer assistant). They do not share data.

**Citizens** can ask, for example: *আমার পরবর্তী করণীয় কী?* (their real next steps, with a button), *what is the status of APP-2026-000123* (their own application only), *what do I owe*, *show my cases*, *show my vehicles*, *when does my registration expire*, *when is my appointment*, *where is the nearest office*, and any how-to question about registration, fees, documents, renewal, driving and garage licences, fines and appeals. About anybody else the answer is always *আপনার নিজের আবেদন ছাড়া অন্য কারও তথ্য দেওয়া যায় না।*

**Staff with the right `assistant.use`** can look up what they may open in the portal, in their own zones:

| Type | Shows |
| --- | --- |
| a mobile, NID, owner or driver number, or *find person* + name (*করিম নামের মালিক*) | the person; their vehicles, licences, cases and dues, as far as your pages allow |
| a registration number, plate or chassis (*গ-০১-১২৩৪ কার?*) | the vehicle, its registration, owner, drivers and garage |
| an application number | its type, status, applicant and zone |
| a licence number | its kind, status, validity and holder |
| *how many tasks are open*, *today's counts* | the numbers of the approval inbox and the dashboard |

Without the permission the answer is *এই তথ্য দেখার অনুমতি আপনার নেই*. **Every lookup is written to the audit log** with your name (Administration → Audit log, entity `assistant.lookup`).

A visitor who is not signed in gets the public answers only. When it says it did not understand, it offers three questions and a *Contact* link (staff get the contact answer as a question). The chat is limited by `ASSISTANT_RATE` (default 30 a minute); it keeps nothing between visits.

### 22.1 How to add or fix questions (developer or administrator with repository access)
1. Read the unanswered questions (permission `assistant.view_log`: the menu item *Assistant questions* under Administration, or `GET /api/v1/assistant/unanswered/`): the questions people asked that scored under `ASSISTANT_MIN_CONFIDENCE`, most frequent first.
2. Edit the two bank files **in the same commit**: `backend/apps/assistant/data/qa_bn.json` and `qa_en.json`. An entry is `{"id", "group", "audience": "all|citizen|officer", "q": [asking variants], "a": "answer", "links": [{"label","path"}], "next": [ids of follow-up entries], "task": "handler name"}`. Both files hold the **same ids**; give 3–5 asking variants of different wording.
3. **Never type a fee, a limit or a date in an answer.** Use `{fee:CODE}`, `{rule:CODE}`, `{setting:KEY}`, `{nid_limit}`, `{city}`, `{city_name}`, `{hotline}`, `{address}`, `{website}`. The tests fail on a typed amount or an unreadable placeholder.
4. If the new wording uses a word the bank does not know, add it to `data/synonyms.json` (one concept → its spellings in both scripts; a concept of several words is written `a+b`); a polite filler goes to `data/stopwords.json`; a very common word that must not decide a match is lowered in `data/weights.json`.
5. Add the question to `tests/data/samples_bn.json` / `samples_en.json` (`{"q", "id"}`) and run `docker compose exec backend python -m pytest apps/assistant -q`. At least 90 % of the samples must reach their entry.

## 23. UI styles: Classic, City File (নগর নথি), Path (পথ) (Revision X, X12.1)

**For everyone.** The system has three looks: *Classic* (the green one, as always), *City File* and *Path*. Your administrator chooses the one everybody sees; if they let you choose, you can pick your own. Officers: the palette button in the header beside your name. Citizens: "Look" in the footer and on the profile page (after you sign in). Your choice is saved on your account, so it is the same in any browser. The skin buttons (DSCC / Light / Dark) belong to Classic and disappear in the other two.

**For a demonstration.** Add `?ui=poth` or `?ui=nothi` (or `?ui=classic`) to the address: that tab shows that style until you pick another look or close the tab. Nothing is saved.

**For administrators** (Master settings → Appearance, permission `settings.dscc.appearance`): *Default look for everyone* (starts Classic), *Users may choose their own look* and *Styles on offer to users*. The default cannot be left off the list. Taking a style off the list removes it from the switch, and people who had picked it see the default. In this version the three styles share the same page layouts; Path and City File change colours, type and the shape of buttons, fields, tabs, dialogs, tables and status labels (their own layouts follow in X12.3 onwards).

**Check:** sign in as an officer, open `…/officer/?ui=poth` (black bars, yellow focus halo, wide headings) and `?ui=nothi` (paper, serif headings, square corners, status as stamps); open the palette button, pick a look, then sign in from a private window: the same look shows.

**The frames (X12.3).** *Path* and *City File* also change the frame of the pages, not only the colours. *Path*: a dark bar on top with the modules as tabs (the page you are in has a yellow line), a search box (press Ctrl+K, type a page name, a person, a chassis or an application number), the bell, language and your initial in a yellow circle (it opens your profile; the palette icon changes the look); the pages of the module are the tabs under the page title. *City File*: a dark list of pages on the left, today's Bangla and English date on top. On a phone or a narrow window the menu opens with the ☰ button. Citizens get links at the top (and, in *Path*, five buttons at the bottom of a phone). The same pages show for the same role in every look.

## 35. Chassis protection switches and chassis numbers not in the system (Revision X, X16)

**Who:** administrators with `settings.dscc.chassis` (DSCC admin, super admin) change the switches; chassis officers, counter operators, verifiers, inspectors and approvers meet the flag.

**For the administrator**

1. Open **Settings → Manufacturer → Chassis protection**. Each protection is a tick box. Unticking asks for a reason and saves at once as a dated, audited version; ticking back needs no reason. The line under each box says who changed it last and when.
2. A box that depends on another (the freeze on failed attempts needs the sale code) is greyed while the other is off. The sale-code length, the failed-attempt count and window and the chip settings are the ordinary settings under it.
3. **Turn all protection off** lists what will stop being checked, asks for a reason and unticks every protection in one step (each switch keeps its own history line). There is no "turn all on": tick back what you want.
4. While anything is off a yellow banner **"কিছু চেসিস সুরক্ষা বন্ধ আছে"** shows on this page and on the officer dashboard, and an e-mail and an in-app message go to the chassis administrators.
5. **Allow chassis numbers that are not in the system** is a separate box, off by default. Leave it off unless DSCC has decided to accept vehicles the manufacturer never entered.
6. The list **"এগুলো সবসময় চালু থাকে"** is always true, whatever you tick: unique numbers, a used chassis, existing freezes, rejected and reserved chassis, the audit log.

**For the counter operator and the citizen.** With the sale code off, the citizen step asks only for the chassis number. With the unknown-chassis box on, when the number is not found a button **"চেসিসের তথ্য নিজে লিখব"** opens a form (chassis, motor, manufacturer, model, colour, year, seats). The citizen is never told whether a number exists: a number that does exist but is not free gets the same "not found" answer.

**For the manufacturer.** The company login sees no policy. While DSCC waives the part numbers and the chassis plate photo, the entry form simply stops asking for them (Save works with the chassis, motor and model only); while they are required the form insists as before.

**For the inspector.** While the part-number check is switched off the inspection page lists no parts and never previews a failure for a mismatch; the three ticks (documents, NID, chassis) are still asked. While the chip check is off, neither the inspection nor the plate fitting asks for the chassis chip tap.

**For the verifier, inspector and approver.** An application with a typed chassis shows a red **"চেসিস সিস্টেমে নেই"** flag in the list, the detail, the verification, the inspection and the approval screen, and a line on Form-1. The inspector compares the number with the stamped plate and ticks "chassis". The final approver must choose **add to master** (the chassis joins the master as used by this vehicle) or give a reason to keep it manual; the approval is refused without an answer. The report **Chassis not in the system** lists every such application with its decision. If the application is withdrawn, cancelled, or rejected with no appeal possible, the vehicle made for it is marked **cancelled** and its chassis and motor numbers can be used again.

**How this was checked (13 December 2026).** The browser tests (`frontend/e2e/chassis-switches.spec.ts`, 3 specs, and the whole suite: 96 passed, 1 skipped) walk: the number-only claim with the sale code off and the sale code asked again once it is back on; a chassis typed at the counter with the flag on the application, the inspection and the approval, the approver's add-to-master answer and the issued registration; the settings page "Turn all protection off", the yellow banner on the settings page and the dashboard. **Still for a person to try on a real screen:** the three manual tests in `CHANGELOG.md` `[X16]` (the visual look of the banner and of the red flag, the Bangla wording, and the typed-chassis form on a phone).

## 34. The owner's photo on the registration card (Revision X, X17)

**Who:** the collection desk and officers who print cards (`registration.print_card`); a super administrator for the defect re-print.

1. **Every photo is made small and upright when it is attached.** A phone photo of 3–8 MB is turned the right way up, its hidden camera data (EXIF) is removed, and it is saved as a JPEG within 1200 × 1500 pixels, usually under 400 KB. Nothing is asked of the citizen. If you need the original, DSCC can switch on the setting **Keep the original of an uploaded photo** (DSCC settings → Registration); it is off by default to save space. HEIC pictures (some iPhones) are refused with "file type not allowed": ask the citizen to share the photo as JPEG.
2. **Which photo is printed.** The owner's photo of this registration's application, whatever the application's state; if the owner changed (a transfer), the latest photo of the new owner from an issued application, then the owner's verified photo document. Never the NID copy, never a rejected document, never a driver's photo.
3. **"The owner's photo cannot be read — upload a new photo".** The stored picture is cut off or damaged. Nothing was printed. Use **Upload owner photo** under the card print panel (it appears only when the card has no usable photo), pick a new picture, then print again. The upload is recorded in the audit log.
4. **No photo at all** blocks the print (`CARD_NO_PHOTO`); the same button fixes it. There is never a placeholder on a real card.
5. **A card that came out wrong** (for example an empty photo box printed before this fix): a super administrator opens the registration, **Card → Re-print (defective card)**, writes the reason and confirms. No fee invoice is made; the new print is linked to the old one and is the card the citizen downloads from then on. Only the current year's card can be re-printed this way. If the **photo is the wrong one**, press **Replace owner photo** on the same panel first, then re-print.
6. **Old photos on a server** are converted once with `python manage.py normalise_photos --dry-run` (a list; nothing changes), then `--apply`. A second run changes nothing. A file that cannot be read is listed as `SKIP` or `FAIL`; ask for a new photo for those owners.

## 33. Smart plates and chassis chips: what each role does (Revision X, X13.5)

**The manufacturer** (portal, *Chips*). DSCC allocates chips for a model, up to the model's quota, and hands them over; you sign for them (*Receive*). Install each chip on its chassis: tap it with a phone, enter or confirm the chassis number and attach a photo of the plate with the chip. A chip that fails its first tap is not installed; ask DSCC for a replacement. The report *Chassis chips by manufacturer and model* shows allocated, installed, verified and waiting chips against your quota.

**The plate desk** (DSCC, *Tags and chips → Smart plates*). A new registration orders its plate tags (at issuance or at the handover, by the setting). When the plate arrives, bind it: scan the QR, tap the plate's NFC chip and read its UHF tag. Fit the plate and run the three-way check (QR, plate chip, chassis chip when the chassis has one) with a photo. The handover cannot finish before a fitted plate passes. The *Smart plates and old plates* report lists, per zone, what is ordered, bound and fitted and how many old plates remain.

**The fitness inspector** (*Fitness inspection*). Tap the chassis chip at the inspection. A chip of another chassis, a copy or an open tamper loop fails the inspection and freezes the chassis; the owner is told nothing of why, and you see the reason.

**The police** (*Watch list*). The readers flag what they read: tags the registry does not know, blocked or fake tags, registrations not in force, expired fitness, unpaid fines above the set amount, a plate without its body tag, one tag too far apart in too little time. You are told in the app and by e-mail when a **new** event is raised in your division; duty officers are texted only for the reasons the police administrator chose. A line marked *Not proven* is a hint to check, never proof. Acknowledge, file a case or dismiss with a reason; nothing a reader sends later closes an event. The reports *Mismatches and blocked tags* and *Reader activity and watch events* show the trend by zone and what each reader did.

**The administrator** (*Settings*). *Police → Traffic enforcement* holds the reader rules, the alert amount, the windows, and *Watch reasons that also text the duty officers* (empty by default) and *Roles that receive the watch SMS*. A duty officer needs a phone number on their account to be texted.

## 32. UHF readers and the watch list (Revision X, X13.4)

**For the administrator (register a reader).** Open *Tags and chips*, tab *UHF readers* (needs the right "manage readers"). Press *Register a reader*, give a short code (letters, digits and dashes, for example `gate-1`), a name and the type: *Handheld* (carried by an officer) or *Fixed* (at a garage gate or on a road; it needs its latitude and longitude). The page shows the reader's **credential once**. Copy it into the reader now: it is not shown again. If it is lost or the reader is stolen, press *New credential* (the old one stops working at once) or *Disable*.

**For the police (the watch list).** Open *Watch list* in the enforcement menu (needs the right "watch list"). It shows what the readers flagged in your own area: a tag the registry does not know, a blocked tag, a tag that failed its proof, a registration not in force, an expired fitness certificate, unpaid fines above the set amount, a plate read without its body tag, and one tag seen too far apart in too little time. A line marked **Not proven** was read without the tag answering its challenge: treat it as a hint to check, never as proof. Press *Acknowledge* when you have seen it, *File a case* to open the usual filing page for the vehicle, or *Dismiss* (a reason is required). Nothing a reader sends later closes an event: only a person does.

**Manual test.** `make` the stack, then in the backend container: `manage.py reader_sim make-reader --code gate-1 --kind FIXED --lat 23.71 --lon 90.40`, then `manage.py reader_sim send --reader gate-1 --plates` and with `--bad wrong_answer`. Open the watch list and check the new line and that its "Proof" column is right.

## 31. Smart plates: order, bind, fit and check (Revision X, X13.3)

**Collection desk and CRO** (right `tags.plate_desk`; Tags page → "Smart plates").
1. "Order the tags of a plate": type the registration number. The page takes the tags from stock and offers the maker's print file ("Maker's print file"). If it says there is no stock, ask the administrator to order a batch (section 29) and try again. A registration can have only one open order.
2. When the plate arrives from the maker: "Bind the arrived plate". Scan the QR, tap the plate's NFC chip and read its UHF tag; paste the three results into the boxes. Only the tags that were ordered are accepted: a different plate, a copy or a tag that was tampered with binds nothing and the page says why.
3. After the plate is fitted: "Fit and check". Paste the QR, the plate NFC tap and, if the vehicle's chassis has a chip, the chassis chip tap, and attach a photo of the fitted plate. When all agree the order becomes "Fitted". If a check fails the plate stays "Bound", the CRO is alerted and the handover of the vehicle stays closed; try again after the cause is removed. A tap that proved nothing (a smudged read) only asks you to tap again.
4. "Old plates" lists the registrations with no chipped plate; "Only those past the deadline" narrows it to the ones past the date the administrator set.
5. A duplicate plate (lost or damaged) blocks the old plate's tags and orders new ones automatically when smart plates are on; fit the new plate as above.

**Any officer with `tags.verify`** ("Check a plate", same tab): scan the plate's QR; add the plate NFC tap for a stronger check and the chassis chip tap for the strongest. The result names the level reached. "RFID was not checked" means only the QR was read, so the plate itself is not proved.

**Administrator** (Settings → Tags): "Smart plates start from" (a date; empty = off), "Bind plates at" (issuance or handover), "Body sticker required", "Smart plate deadline".

## 30. Chassis chips: allocation, installing and the inspection check (Revision X, X13.2)

**DSCC chassis officer** (right `tags.allocate`; Tags page → "Chip allocations").
1. "New allocation": choose the manufacturer and one of its approved models and give a quantity. The page refuses more than the places left in the model's quota or more than the chips in stock. Open the allocation to see each chip with its chassis number (given by the corporation, or empty if the manufacturer gives them), and download the allocation sheet.
2. "Hand over to the manufacturer" gives the chips out; wait until the status says "Received" (the manufacturer signs for them).
3. "Replacement requests" (below): "Approve" blocks the old chip and issues a new one; "Reject" leaves everything as it is. A reason is always needed.
4. Settings → Chassis: whether the corporation gives the chassis numbers and their pattern, whether a chip is required, and **the date from which it is required** (leave it empty until the chips are in stock).

**Manufacturer** (right `tags.install`; menu "Chassis chips").
1. Open the allocation and press "Sign for these chips" once you have the chips in your hands.
2. "Install a chip": tap the chip fixed to the chassis plate with an NFC phone or a USB reader (paste the address it shows), type the chassis number if the corporation did not give one, and attach a photo of the plate with the chip. A chip that fails its first check is not installed; tell the corporation.
3. "Replace" on a line asks for another chip (damaged or lost), with the reason.
4. When you enter the chassis, its chip is tied to it. After the required-from date, a new model's chassis cannot be entered without an installed chip.

**Inspector** (rights `inspection.record`, `tags.verify`). On the inspection screen of a chassis that has a chip a "Chassis chip" box appears: tap the chip and press "Check the chip". "Complete" waits for a good result. If the chip is not the chassis's own the inspection fails, the chassis is frozen and the corporation and the Police are told; the owner is told only that there is a problem and to contact the office. A "tap again" message means that tap proved nothing (the same tap, or an unreadable address).

**Any officer with `tags.verify`:** on a vehicle's profile, "চিপ যাচাই" taps the chip at any time; the check is recorded in the tag history.

## 29. Smart plates and chassis chips: batches, tags and checks (Revision X, X13.1)

For the DSCC administrator and the police administrator (rights `tags.view`, `tags.manage_batches`, `tags.block`, `tags.verify`). Menu: Administration → "Tags and chips".

1. **Batches.** "Order a batch": the kind of chip, the supplier, the key id and a quantity (or the UIDs the supplier already gave). The page warns when the server has no tag keys: set them up first (`docs/SECURITY.md`, "X13.1 Tag keys"; the people who hold the keys do this, never this page).
2. **Encoding file.** "Encoding file" downloads the encrypted file for the supplier and marks the batch "with the supplier". It holds no key. Send it by one channel and the supplier's secret by another.
3. **Manifest.** When the supplier returns the signed manifest, "Import the supplier's manifest". A chip that is not in the manifest does not exist for the system. Importing the same file again changes nothing. "Close" when the physical count is checked.
4. **Tags.** Search by UID, EPC or batch; filter by kind, state and whether it is bound. "History" shows every check and change of one tag. "Block" needs a reason; a blocked tag fails every check until someone with the right unblocks it, also with a reason.
5. **Check a tap.** Paste the address a chip showed. The result is recorded like any other check. A "Failed" result carries the reason: a wrong signature or a counter that went backwards means a copied or fake chip (the tag is blocked at once unless the setting says only to flag it); "the same tap again" is only a reload or a copied link and blocks nothing.
6. **Settings** (Settings → "Smart plates and chips"): how far a counter may jump before it is flagged, whether an open tamper loop fails or only warns, whether a clone alarm blocks or only flags, and who is told.
7. **Simulator.** On a development or demonstration server `python manage.py tag_sim batch --kind CHASSIS_CHIP --count 3`, then `tag_sim list`, `tag_sim tap <uid> --verify` and `tag_sim tap <uid> --bad wrong_cmac --verify` show a good and a bad tap. Chips marked "Simulated" never pass on a production server.

**What a citizen sees.** Nothing here. A citizen who taps a plate gets a neutral page (from X13.4) and never learns why a check failed.

## 28. Choosing and recolouring the look, printing (Revision X, X12.7)

**Administrators** (DSCC administrator, super admin): *Master settings → Appearance*: the **default look** for everybody (classic, City File or Path), whether users may choose their own, which looks are on offer, and the **colour editor** of each look (the page refuses colours that cannot be read; *Publish* makes them live for every page on its next load; *Restore* goes back to an earlier version). The public homepage follows the default; `HOME_UI` in the server's `.env` is only its first look while the page loads. **To show a look without changing anything**, add `?ui=poth` (or `?ui=nothi`, `?ui=classic`) to an address: it lasts for that browser tab.

**Everybody:** the **চেহারা** button in the top bar (staff) or the *চেহারা* row in the footer (citizens) changes your own look when the administrator allows it.

**Printing.** In City File and Path *Print* gives a black-on-white page without menus, tabs and buttons: open an application and print it, or print a register page. Check: print preview shows no sidebar and no blank first page.

**Keyboard in Path's inbox:** `J` / `K` next and previous task, `A` approve, `R` reject (not while you are typing in a box).

## 27. Path and City File for citizens and the homepage (Revision X, X12.6)

**For citizens** who sign in while the system's look is *Path* or *City File* (or add `?ui=poth` / `?ui=nothi`). *Path:* the top of the home is a **yellow card "এখন আপনার কাজ"** with the one thing you must do now, the day it is due at the right and one button; below it the **journey** of your application as a line (dark dots done, yellow dot where you are, hollow dots to come), your e-rickshaws, cases and dues, and four tiles for a **new application**. *City File:* a **ticket** with the same next step, the route of your file, three cells (applications, e-rickshaws, dues) and a numbered list of services. The words, the buttons and where they lead are the same as in the classic look.

**The public homepage** follows the same choice: `/?ui=poth` (charcoal and yellow, the services as large rows) or `/?ui=nothi` (paper and ink, numbered services). The administrator's default in Master settings applies when nobody chose; `HOME_UI` in the server's `.env` is the first look while the page loads.

**Check:** sign in as a citizen with an application waiting for a payment; the card shows the amount and the button; open `/?ui=poth` on a phone: no sideways scrolling.

## 26. Path (পথ) officer screens (Revision X, X12.5)

**For officers** who pick *Path* (palette button, or `?ui=poth` for a try). The **dashboard** opens with the work that is yours (yellow), then the registered, eligible and in-review counts (the same numbers as the classic tiles; a click opens the list behind them), and **"আবেদনের পথ"**: the steps of one service as stations on a line, with the number waiting over each station. The station with the most waiting is yellow; click a station to open the inbox at that step.

The **inbox** shows the list on the left and the selected task on the right. Choose আমার, দেরি, আজ, নেওয়া যায় or সব; search; click a task. The bar at the bottom of the detail holds the usual buttons. Keys (not while you type): **J** next, **K** previous, **A** approve, **R** return. On a narrow screen the list and the task take turns; use *তালিকায় ফিরুন*. The address keeps the task, so a link can be shared.

**Registers** (vehicles, owners, drivers, licences) have a facet column: each choice shows how many rows it gives; chips above the table show what is applied, ✕ takes one off. *কলাম* hides columns (kept in this browser). On a phone the facets are behind *ফিল্টার*.

**Check:** open `…/officer/?ui=poth`; compare the dashboard numbers with `?ui=classic`; click the yellow station; approve two tasks with the keys; filter vehicles by capacity and compare the count with the classic form.

## 25. City File (নগর নথি) officer screens (Revision X, X12.4)

**For officers** who pick *City File* (palette button, or `?ui=nothi` for a try): the **dashboard** opens with a sentence ("৫টি আবেদন পর্যালোচনায় আছে; ২টির সময়সীমা পার হয়েছে।"), a strip of the headline numbers (each opens the rows behind it, as in the other looks), **আমার টেবিল** (your open tasks: file number, applicant, service, the step as a stamp, age in days; red when late; tabs for all, late and due today), zones with bars, and the last 14 days of new registrations (today in red). Registers (vehicles, owners, drivers, licences) have a **sentence filter**: "দেখান … জোন … আসন … লেখা মিলবে …" and *খুঁজুন*; it filters exactly as the form does in the other looks. An **application file** and an **approval task** look like a file: the number on top, a round stamp "ধাপ ৩ / ৬", tabs (ফাইল, নথিপত্র, যাচাই, পরিদর্শন, পরিশোধ, ধাপের অগ্রগতি, ইতিহাস; a tab with nothing in it is not shown), a **নোটশিট** of what was done and a **সিদ্ধান্ত** box on the right. In the box the approving button reads *স্বাক্ষর করে পাঠান*; it does what *অনুমোদন* does elsewhere.

**Check:** open `…/officer/?ui=nothi`; compare the numbers with `?ui=classic`; open a task from *আমার টেবিল*, send it with *স্বাক্ষর করে পাঠান*; filter the vehicle register with the sentence and compare the rows with the classic form.

## 24. Changing the colours and fonts (Revision X, X12.2)

For a DSCC administrator. Needs the right *Appearance editor* (`appearance.manage`); publishing needs *Publish a look* (`appearance.publish`).

1. Open **Master settings → চেহারা ও রং** (*Appearance*). At the top choose the look everyone sees by default, and whether users may pick their own.
2. Choose the look to edit: *Classic* (only the green DSCC skin changes), *City File* or *Path*.
3. Change a colour with the picker or type a six-digit code such as `#1F6FEB`. The preview on the right shows the change at once. Change fonts, the roundness of corners and the text size the same way.
4. Under **Can it be read?** every pair shows its ratio. A ✕ means that text is hard to read; **Publish** stays off until every pair is ✓. Colours that are the system's own are marked *built in* and are not checked.
5. **Keep as draft** saves your work for later (only you see it). **Publish** makes it live: users see it when they next open or reload a page. **Back to the defaults** puts the built-in values back in the form; publish them to undo an old change for everyone.
6. **Version history** lists what was published; **Restore as draft** copies an old version into your form so you can publish it again.

Nothing here accepts free text for styles: no custom CSS, no uploaded fonts. The logo and the city name are in the city identity settings. Every save and publish is in the audit log.

## 36. E-rickshaw rides: fares, places, drivers and riders (RD1.1, RD1.2)

The module is off until **Master settings → DSCC → E-rickshaw rides are on** (`RIDE_ENABLED`) is switched on.

1. **Tariff** (menu *E-rickshaw rides → Ride tariff*; needs `ride.tariff.edit`): *New version* starts from the numbers in force. The calculator beside the form shows the fare while you type. Save: it is a draft.
2. **Approval** (`ride.tariff.approve`): another person opens the page and presses *Approve*; the question lists every number. If the draft was changed after the page was opened, the approval is refused: read the new numbers and approve again. A start time that has passed becomes the time of the approval. An approved version is never edited; a new version replaces it.
3. **Places and service areas** (`settings.dscc.ride`): click the map to place a landmark; draw an area corner by corner. Fares are given only between two points inside an open area.
4. **Homepage:** with the module and the setting *Fare box on the homepage* on, a visitor chooses two landmarks and sees the fare. "About" means that the distance is an estimate (`DEPLOY.md` §28).

### Drivers and riders (RD1.2)

1. **Ride drivers** (menu *E-rickshaw rides*; `ride.view`, decisions need `ride.manage_drivers`): the list by state, the waiting ones first. Open a driver to see the licence, the e-rickshaws and what is wrong with each. *Approve, refuse, suspend, reinstate, end the consent*: each asks for a reason. **The driver reads the reason in the app.**
2. With the setting *Approve drivers automatically* on, a driver who passes every check is approved without an officer.
3. **Riders** (`ride.manage_riders`): search by mobile. *Block* closes the account and signs it out at once; *Sign out everywhere* is for a lost phone.
4. **The owner** sees the drivers in the citizen portal under *My e-rickshaws* and removes one there. An owner without the portal asks at a counter: the officer opens the e-rickshaw's profile and removes the driver (`application.create_counter`).
5. Set the **hotline** in the city settings: messages about a block or a suspension end with it.

To try it on the local stack: `seed_ride_demo` makes one tariff, one area and the landmarks. Users: §19.2; the second administrator for the approval is `e2e.second@dscc.local`.
