# MANUAL_TESTING.md — end-to-end testing by hand (development only)

One complete run of the system on a local machine: users → settings → committee → manufacturer licence and model → chassis and sale → e-rickshaw registration (fitness, approvals, issuance, handover) → garage licence → driving licence. Every step says **who** does it and **where**.

How each feature works is in [MANUALS.md](MANUALS.md); the rules are in [docs/BUSINESS_RULES.md](docs/BUSINESS_RULES.md).

**How this guide was checked:** on 2026-12-08 the main flows (§4–§15) and the police case (§18A) were walked through in a real browser, by script, twice: the second time on an empty database (fresh installation). The findings are in `STATUS.md` ("Manual testing"). Where a screen differs from this text, note the step number (§20).

Screen names are given in English; the Bangla button text is added where it helps. The top bar switches **বাং / EN**.

Use invented data only. Never type a real person's NID, mobile or address.

---

## The four registrations at a glance

| Registration | Starts | Stages and who does each | Result | Steps |
| --- | --- | --- | --- | --- |
| **Manufacturer licence** (with its first model) | citizen portal | application fee → form and papers → licence verification officer → committee votes on the papers → factory visit and two checklists → committee decides with a quota → licence fee → licence issuer | manufacturer licence, approved model, company login | §5, §6 |
| **E-rickshaw registration** | citizen portal or counter | form fee → Form-1 → fitness fee → booking → police inspection → traffic countersign → registration fee → DSCC officer → CRO → system issues → collection desk | registration number, number plate, Blue Book, QR | §7–§13 |
| **Police case** (after registration) | officer portal | police inspector files → owner pays | case on the profile and in the Blue Book | §18A |
| **Garage (and charging point) licence** | citizen portal or counter | application fee → form and papers → licence verification officer → garage inspector's site visit and checklist → CRO → licence fee → system issues | licence number; the garage can be chosen in registrations | §14 |
| **Driving licence** | citizen portal or counter | form and papers → learner fee → licence verification officer → learner permit → exam → licence fee → driving licence issuing officer → system issues | learner permit, then driving licence | §15 |

Order for a first run: manufacturer → (garage) → e-rickshaw → driving. An e-rickshaw needs an approved chassis from a licensed manufacturer and a licensed garage with a free place.

---

## 1. Addresses

Default ports (your `.env` may differ; `make ports` prints yours).

| What | Address |
| --- | --- |
| Public homepage | `http://localhost:8080/` (default port) |
| Citizen portal | `http://localhost:8080/citizen/` (default port) |
| Officer portal (staff, police, manufacturer, committee) | `http://localhost:8090/officer/` (default port) |
| Mailpit: every e-mail **and every SMS** | `http://localhost:8025/` (default port) |
| Keycloak | `http://localhost:8081/` (default port) |
| Mock NID portal | `http://localhost:8030/` (default port) |

## 2. Credentials — where they are

This file holds **no passwords** (project rule: secrets never go into git).

| Account | Password is |
| --- | --- |
| All seeded staff users (§3.1) | `DEV_SEED_PASSWORD` in `.env` |
| Super admin from the environment | `SUPER_ADMIN_EMAIL` / `SUPER_ADMIN_PASSWORD` in `.env` |
| Other local accounts and tools | `admin_credentials.md` (git-ignored) |
| Users you create in §4 | the temporary password shown once, or the e-mailed link; then your own |
| Citizens you create in §7 | the password you choose at sign-up |
| Test users of the 2026-12-08 walk | `MANUAL_TEST.md` (git-ignored, on this machine only) |
| Company login of a manufacturer (§6) | you choose it from the e-mailed link |
| Mock NID portal admin | made with `make nidmock-admin` |

**Staff sign-in:** e-mail + password, then a 6-digit code from an authenticator app (Google Authenticator, Aegis, …). At the first sign-in you scan the QR code. Only `e2e.officer@dscc.local` has no code; it belongs to the browser tests, so do not test with it.

**Several users at once:** use one browser profile or private window per user. A suggested set: window 1 citizen, window 2 DSCC staff, window 3 police, window 4 committee or manufacturer.

## 3. Setup

```bash
make up && make migrate && make seed
make seed-dev-users
make wait-healthy
make nidmock-seed          # demo NID records
```

`.env` must have `PAYMENT_MODE=mock` (test payments) and the mock SMS provider (dev defaults).

Optional shortcuts, when you only want data to look at: `make seed-starter` (vehicles, drivers, makers, cases), `make simulate-application` (one registration through every status), `make simulate-committee`. They write to the dev database. If you use `seed-starter`, it may leave an active committee that you must retire before §5.

### 3.1 Seeded users

| E-mail | Role | Area |
| --- | --- | --- |
| `admin@dscc.local` | Super admin | everything |
| `officer@dscc.local` | Officer (document verification, chassis review) | all zones |
| `operator@dscc.local` | Data entry operator (counter) | head office |
| `approver@dscc.local` | CRO (final approval) | all zones |
| `approver.z1@dscc.local` | CRO | Zone 1 only (the example of the optional zone limit) |
| `inspector@dscc.local` | Police inspector | all zones |
| `traffic@dscc.local` | Police countersigner | all zones |
| `police.admin@dscc.local` | Police administrator | all |
| `police@dscc.local` | Police viewer (read only) | all |
| `reviewer@dscc.local` | Officer (old reviewer account) | all zones |
| `manufacturer.admin@dscc.local` | Manufacturer administrator of "Sample Motors" | own company |

### 3.2 Zones, areas and a fresh database

- **Every role covers all zones by default.** Limiting a user to a zone or ward is optional (§4.2).
- A vehicle's zone is **its garage's zone**. After `make seed-starter` the approved sample garages are in Zone 1 and Zone 2. This guide uses **Sample Garage 1 (Zone 2, সবুজ অঞ্চল, ward 1, police Ramna Division)**; you may equally use a garage you licence in §14 (do §14 before §9 then).
- A fresh installation has DSCC's list of areas (mahalla), 775 in the 75 wards. An area that is not listed: choose **"অন্যান্য (এলাকার নাম লিখুন)"** and the ward.
- A fresh installation has no exam centre or exam slots: create them before §15.4 (Appointment places, `/officer/appointment-places`).

---

## 4. Users and roles

**Who:** `admin@dscc.local`. **Where:** Administration → Users (`/officer/users`).

### 4.1 Create the missing users

**Users → new → Create user** (ব্যবহারকারী তৈরি করুন). Fill the e-mail, names in Bangla and English, phone; choose *Temporary password* or *Email a setup link* (the link arrives in Mailpit); add the role and scope; save. Then sign in once as each user to set the password and the authenticator.

| Suggested e-mail | Role | Scope | Used in |
| --- | --- | --- | --- |
| `licence.verify@dscc.local` | Licence verification officer | All | §6 |
| `licence.issue@dscc.local` | Licence issuer | All | §6 |
| `chair@dscc.local` | Committee chair | All | §5, §6 |
| `secretary@dscc.local` | Committee member | All | §5, §6 |
| `member@dscc.local` | Committee member | All | §5, §6 |
| `collection@dscc.local` | Collection desk | All | §13 |
| `garage.inspector@dscc.local` | Garage inspector | All | §14 |
| `dl.examiner@dscc.local` | Driving examiner | All | §15 |
| `dl.issue@dscc.local` | Driving licence issuing officer | All | §15 |
| `cro.all@dscc.local` | CRO | All | §14 |

Police users are created by the super admin or by `police.admin@dscc.local`.

Give licence-application staff the scope **All**: a licence application may have no operating zone, and a zone-limited user would not see its task.

Check: the new user sees only the menu items of their role.

### 4.2 Optional: limit a user to a zone

Nothing is needed for this run. To test zone limits, open a user, **Add role** (রোল যোগ করুন) with scope = operating zone, or use `approver.z1@dscc.local`: such a user sees only the applications, vehicles and reports of that zone, and gets "not found" for the others.

### 4.3 Optional: a custom role

Follow [MANUALS.md §2A](MANUALS.md) (Administration → Roles). Check that a user with it sees only the ticked pages and gets "no permission" on a direct link to another page.

---

## 5. Settings and committee

**Who:** `admin@dscc.local`.

### 5.1 Settings to look at (Settings & rules, `/officer/settings`)

Change nothing unless you are testing the setting; write down the old value first.

| Page | What to check |
| --- | --- |
| Fees (`/officer/settings/fees`) | FORM, FITNESS, registration (by seats), manufacturer application and licence fees |
| Rules (`/officer/settings/rules`) | per-NID limit, validity, deadlines |
| Calendar (`/officer/settings/calendar`) | weekends and holidays used for deadlines |
| Approval policies (`/officer/settings/policies`) | the chains in §17 |
| Police slots (`/officer/police/slots`, as `police.admin`) | optional: **Publish slots** for the Ramna inspection point; without slots the citizen proposes dates |
| Speedometers (`/officer/speedometers`) | needed by §6: **Add a speedometer** with maker, model, BUET approval number and date, valid-until date and certificate file |

Check: a user without the settings right cannot open or change these pages.

### 5.2 Form the manufacturer committee

**Administration → Committees** (`/officer/admin/committees`).

1. **Add a committee** (কমিটি যোগ করুন): names in both languages, purpose **Manufacturer**. Only one committee per purpose can be active; retire an older one first.
2. **Add the member** three times: `chair@` as **Chair**, `secretary@` as **Member-secretary**, `member@` as **Member**.

Check: each of the three sees **My committee work** (`/officer/committee`). A user without a committee role is not offered as a member.

---

## 6. Manufacturer: apply, approve a model, issue the licence

The first licence application contains the company **and its first model**.

### 6.1 The applicant (citizen portal)

1. Sign up a citizen as in §7.1, for example `maker.owner@example.com`, and complete the profile (§7.2) with an invented NID of 10 digits.
2. **New application** → choose **Manufacturer licence**. Pay the application fee (test payment, §16).
3. Fill and save each part (**Save this part**):
   - *Company:* names, trade licence no., TIN (12 digits), BIN, RJSC no., address, factory address and map position, contact name, mobile and **contact e-mail** (the company login goes here, for example `company@example.com`; it must be an address not used by any account).
   - *Owners:* at least one person with name, NID, mobile.
   - *First model:* name (for example `Padma Rider T1`), size, weight, seats 2, motor 1000 W, controller, battery type, voltage and capacity, charger, brakes, lights, horn 35 dB, speed limiter 25 km/h, and the speedometer from §5.1.
4. Upload every required document and **submit**.

### 6.2 DSCC verification — `licence.verify@`

**My approvals** (`/officer/approvals`) → the task → **Verify** each document → **Approve**.
Negative check: *Approve* stays blocked until every document is verified.

### 6.3 Committee: documents round

1. `chair@`, `secretary@`, `member@`: **My committee work** → the round → choose **Approve** → **Cast my vote**.
2. `chair@`: **Chair's decision** (সভাপতির সিদ্ধান্ত) → Approve → **Record the decision**.

### 6.4 Factory visit and model test

> **Demonstrating in one sitting:** switch on the System setting **Demo: inspections on any date** (super administrator). Past or today's times can then be booked and any visit marked done at once, here and for fitness inspections, garage site visits and driving exams. Switch it off before real use.

1. `secretary@`: on the new (after-visit) round, **Set the factory visit** (কারখানা পরিদর্শন নির্ধারণ করুন). Choose **today**: a visit cannot be marked done before its date. (The visit may be booked during the document round, but it can be marked done and its checklists started only after the committee has approved the documents.)
2. `secretary@`: on the round page mark the visit done (**পরিদর্শন সম্পন্ন**).
3. A committee member: **Appointments** (`/officer/appointments`) → the visit → **Checklist** (চেকলিস্ট) → start the **Factory** checklist, answer every item (photos where asked), **sign**. Do the same for **Model test**. Both must show *Pass*.

### 6.5 Committee: final round with the quota

All three vote. `chair@`: decision **Approve**, **Number of vehicles allowed (quota)** = 25, record and confirm.
Negative check: approval is refused while the visit is not done or a checklist has not passed.

### 6.6 Fee and issue

1. Applicant: pay the **licence fee** on their application page (§16).
2. `licence.issue@`: open the application from **My approvals** or the applications list → **Issue the licence** (লাইসেন্স ইস্যু করুন) → confirm.
3. Check: the licence appears under **Licences** (`/officer/licences`) and the applicant's page shows that a company login link was e-mailed.

### 6.7 The company login

1. Mailpit → the message to the contact e-mail → open the set-up link → choose a password → set up the authenticator.
2. Sign in at the officer portal. The menu shows **Licence and models**, **My chassis**, **Import chassis list**.
3. A manufacturer user lands on **Licence and models** (there is no dashboard for them); it shows the model with quota 25, used 0.

### 6.8 Optional: a second model or more quota

Company login → **Apply for a new model**, or **quota increase** on the model card. Pay, fill, upload, submit; then verification and the committee as above.

---

## 7. The e-rickshaw owner (citizen)

### 7.1 Sign up

`http://localhost:8080/citizen/register` (default port): e-mail or mobile, name in Bangla, send the code; read the 6-digit code in **Mailpit**; enter it, choose a password, create the account, sign in.

### 7.2 Profile

**Profile** → NID number → continue → name, date of birth, gender, area → **Save**. Use a new invented NID, 10 digits.

The demo NIDs `9990000000001` and `9990000000002` of the mock NID system already own e-rickshaws in other city corporations, so use them only to test the **per-NID limit**.

Negative check: a second account that enters the same NID gets a neutral refusal that says nothing about the NID.

---

## 8. Chassis and sale

### 8.1 Company adds the chassis

Company login → **My chassis** → **Add chassis** (চেসিস যোগ করুন): chassis no., motor no., model (§6), controller no., speedometer no., battery type, count and serial no., plate photo. Save, then **Submit** (জমা দিন). Add two or three, so you have spares for negative tests.

Check: the model's quota used goes up by one for each chassis. A duplicate chassis or motor number is refused. **Import chassis list** can be tested with the Excel template and a ZIP of photos.

### 8.2 DSCC reviews

1. `officer@`: **Chassis review** (`/officer/chassis-review`) → **Verified**.
2. `approver@`: same page → **Approve**.

Negative check: *Return* and *Disapprove* require a reason; a returned chassis can be corrected and sent again.

### 8.3 Company records the sale

Company login → **My chassis** → the approved chassis → **Record sale** (বিক্রয় লিখুন): buyer named by **Sale code**, dealer, date, invoice no. **Copy the sale code now: it is shown once.** *New sale code* cancels the old one, and recording a sale again replaces the earlier one. A sale may also name the buyer by NID.

---

## 9. Registration: buy the form and fill Form-1 (citizen)

1. **New application** (নতুন আবেদন) → **E-rickshaw registration** → continue to buy the form.
2. Pay the form fee with the **pay (test)** button (পরিশোধ, পরীক্ষা). The application number is issued now.
3. *Vehicle:* chassis number + sale code → **Verify** → take this chassis → save and continue.
   Negative check: three wrong codes give the same neutral message.
4. *Zone and garage:* zone **সবুজ অঞ্চল (Zone 2)**, garage **Sample Garage 1**.
5. *Drivers:* **optional**. Continue without one, choose "I will drive myself", or add a driver aged 18 or more. A driver can be named later from the vehicle profile; naming one does not create a driver profile (that comes with their own driving licence application).
6. *Documents:* NID copy, **two** passport-size photos, signature image.
7. *Review:* tick the declaration → confirm.

Check: status shows the form fee paid and the **fitness fee** next.

**Counter variant** (instead of steps 1–7): `operator@` → **Applications → New counter application**, record the form fee with a receipt number, fill the same steps, submit. The owner gets a set-password link by SMS (see it in Mailpit) and uses it to book the inspection.

**Other negative checks:** the sixth vehicle of one NID (limit warning or refusal, by the rule); the same chassis in a second application (refused).

---

## 10. Fitness

### 10.1 Fee and booking (citizen)

1. Pay the **fitness fee** (§16).
2. On the application page, **Inspection time** (পরিদর্শনের সময়): pick a published slot (**Book this time**), or propose a date (**Send dates**). A proposed date must be **after today**.

### 10.2 Police confirm — `inspector@` or `police.admin@`

**Inspection bookings** (`/officer/police/bookings`) → the request → **choose** the place **Ramna inspection point** (the box starts empty), date, time → **Confirm** (a booked slot may already be confirmed). The citizen's proposed dates must be in the future (today is refused).

### 10.3 Inspection — `inspector@`

1. **My approvals** → the **Unclaimed** tab (দাবিহীন; use the search box if the list is long) → the *Technical inspection* task → **Start inspection** (পরিদর্শন শুরু করুন).
2. Mark every item **Pass**; measured values: horn **38**, speed **24**.
3. Tick the three checks: documents, NID, chassis and motor numbers. Mark every part number **matches**.
4. **Complete inspection**, then go back to the task → **Approve**.

Negative checks: approve before an inspection exists (blocked); horn **45** gives an automatic fail and a defect notice (use a spare application, this one does not continue); leave one of the three ticks off (cannot pass).

### 10.4 Countersign — `traffic@`

**My approvals** → the task → **Countersign and approve** (প্রতিস্বাক্ষর ও অনুমোদন করুন).
Negative check: plain *Approve* is blocked until countersigned.

Check: the system makes Form-4 and the fitness certificate; the registration fee becomes due.

---

## 11. Registration fee and DSCC verification

1. Citizen: pay the **registration fee** on the application page (§16).
2. `officer@`: **My approvals** → the task → **Verify** every document → **Approve**.

Negative checks: approval is blocked while a document is unverified; try **Return** on a spare application (the citizen sees the reason, fixes and resubmits).

If the system is set to send clean files straight to the CRO, this task is skipped.

## 12. Final approval — `approver@`

**My approvals** → the *Final approval* task → **Approve**. If the NID limit is flagged, tick the acknowledgement and give a reason.

Within about a minute the system issues the registration. Check, as `officer@` or admin, under **Registrations** (`/officer/registrations`):

- number `DSCC-ER-<year>-<6 digits>`, status *Valid*;
- Bangla number plate with a QR code, and the plate PDF;
- the Blue Book PDF;
- the QR link opens only after login;
- the e-rickshaw and owner profiles show the vehicle; a named driver has a driver profile only after submitting their own driving licence application.

If the application stays *Approved*, the application page shows the reason.

## 13. Handover — `collection@`

1. **My approvals** → the *Collection* task → **Handover to the owner**.
2. Choose where the one-time code goes (e-mail is easiest to read in testing) → **Send the code**; read it in Mailpit.
3. Tick what you hand over, type the owner's code → **Verify and hand over**.

Check: the application ends as **Collected**. The desk's task page then says the task is finished and links back to the inbox (so do the task pages of the police after approving). A wrong code is counted and refused; **Cancel the handover** lets you send a new code by the other channel.

If both channels say there is no contact, the owner adds a mobile or e-mail under **Profile** (profiles made before 2026-12-08 could be empty).

---

## 14. Garage and charging point licence

Use a **new citizen** with a new NID: one NID may hold one garage licence and one charging licence.

### 14.1 Apply (citizen)

1. Sign up and complete the profile (§7).
2. **New application** → **Garage and charging licence**. Pay the application fee (§16).
3. Fill and save each part:
   - *What you apply for:* garage licence, charging point licence, or both; how you hold the premises and the document number.
   - *The premises:* names in Bangla and English, **map position inside the city** (for Zone 2 use latitude `23.7490`, longitude `90.4246` or click the map there), address, area.
   - *The garage:* capacity (for example 12), trade licence number.
   - *The charging point* (if asked for): chargers, power, type, electricity connection and meter number, solar, Government approval number.
   - *Fire safety and batteries:* extinguishers and their number, emergency exit, battery storage and disposal.
4. Upload the papers: NID copy, trade licence, premises deed, fire safety certificate, photos (front, inside, chargers, meter), electricity meter copy, Government approval (the form marks which are required).
5. **Submit**.

**Counter variant:** `operator@` → **Garage licence entry** (`/officer/garage/counter`) → applicant → **Register the application** → form → **Save the form** → papers → **Submit the application**.

### 14.2 Verification — `licence.verify@`

**My approvals** → the task. Run the NID check, **Verify** each paper, then **Approve**.
Negative checks: approval is blocked with an unverified paper; **Return** and **Reject** need a reason.

### 14.3 Site visit — `garage.inspector@`

1. **Garage site visit** (`/officer/garage/site-visit`) → **Open the visit**.
2. **Set an appointment** for **today**; after the visit mark it **done**.
3. In the checklist panel start the site checklist (garage and/or charging point), answer every item, add photos where asked, **sign**. It must show *Pass*.
4. **Open the application** → **Approve** the *Site visit* stage. Approval stays closed, with the reason shown, until the visit is marked done and every checklist has passed.

### 14.4 Decision, fee, licence

1. `cro.all@`: **My approvals** → *Garage licence decision* → **Approve**.
2. Citizen: pay the **licence fee** (§16). It has one line per licence asked for.
3. The system issues the licence by itself.

Check: **Licences** (`/officer/licences`) shows the number (`<city>-GRL-<year>-…`, charging `…-CPL-…`) valid for 12 months; the garage appears under **Garages & charging** with its licence number, and in the garage list of a new e-rickshaw registration. A second garage application with the same NID is refused.

---

## 15. Driving licence

The applicant must be at least 18; one NID holds one driving licence. The licence is issued in two steps: **learner permit**, then **driving licence**.

### 15.1 Settings first — `admin@`

1. **Appointment places** (`/officer/appointment-places`): add an exam centre for the purpose *driving exam* and publish slots for the next few days.
2. Note the exam settings (current dev values): pass mark 60 %, 3 attempts, 7 days wait before a retake, a missed exam counts as an attempt. To test a retake the same day, set `DL_RETAKE_WAIT_DAYS` to 0 and **put it back afterwards**.

### 15.2 Apply

**Citizen:** sign up with a new NID and a date of birth over 18 → **New application** → **Driving licence** → fill *Personal details* and *Address*, upload NID copy, photo and medical certificate → **Submit**.

**Counter variant:** `operator@` → **Driving licence entry** (`/officer/driving/counter`) → applicant (NID, names, father's and mother's names, date of birth, mobile) → **Register the application** → form and papers → **Submit the application**.

Then pay the **learner fee** (§16); it is asked for after the submit.

### 15.3 Learner permit — `licence.verify@`

**My approvals** → the task → run the NID check, **Verify** each paper, **Approve**. The learner permit is issued by itself (valid 90 days). Check: it has a number and can be downloaded, and the applicant now has a **driver profile** (Driver profiles), with the application listed on it.

### 15.4 Exam — `dl.examiner@`

1. **Driving exam** (`/officer/driving/exam`) → **Open the exam** → **Give a time** → choose a slot → **Book the exam**.
2. In the same panel start the **score sheet** (পূরণ করুন: ড্রাইভিং পরীক্ষা), enter marks for written, oral and practical, **Save**, then **Sign** and confirm.
3. **Record the attempt**.
4. After a pass: open the application → **Approve** the *Driving exam* stage.

Negative checks: give the practical part 10 → *Failed*; with the wait at 7 days a new booking is refused until the date shown; **Record an absence** counts an attempt; after the third failed attempt the application is rejected and the learner permit stays valid.

### 15.5 Fee, decision, licence

1. Pay the **driving licence fee** (§16).
2. `dl.issue@`: **My approvals** → *Driving licence decision* → **Approve** (or disapprove with a reason).
3. The system issues the licence.

Check: **Licences** shows an *Active* driving licence (`<city>-DL-<year>-…`, 60 months) linked to the learner permit, which is closed; the citizen sees it under **Licences**.

---

## 16. How to pay in testing

No real money moves while `PAYMENT_MODE=mock`. The **citizen pays every fee themselves**.

| Fee | How |
| --- | --- |
| E-rickshaw form fee (online) | the **pay (test)** button in the application wizard |
| Every later fee and fine | the **Pay now** link on the application page, or **Dues** → **Pay** → choose **bKash** → **সফল · Success** on the test gateway |
| Counter payment | `operator@`: **Counter payment** (`/officer/payments/counter`) → the invoice → method and receipt number |
| Staff shortcut | admin: **Fees & revenue** (`/officer/revenue`) → the invoice → **Pay (test mode)** (not exercised in the 2026-12-08 walk) |

Check after each: the invoice shows *Paid*, a receipt exists and the next step opens.

---

## 17. Approval chains (what to expect)

| Application | Stages |
| --- | --- |
| New registration / regularisation | form fee → submit → fitness fee → booking → inspector → countersigner → documents made → registration fee → officer → CRO → issuance → collection desk |
| Manufacturer licence | submit → licence verification → committee (documents) → committee (after visit) → licence fee → issue |
| Model approval | submit → licence verification → committee → issue |
| Garage and charging licence | submit → licence verification → garage inspector (site visit) → CRO → licence fee → issue |
| Driving licence | submit → learner fee → licence verification → learner permit → examiner → licence fee → driving-licence issuing officer → issue |
| Licence renewal | submit → officer → CRO → issue |
| Fitness renewal | fitness fee → booking → inspector → countersigner → documents made |
| Owner / vehicle / driver change, transfer | service fee → officer |
| Duplicate plate or Blue Book | officer approves; a **Lost** request needs the police GD number |
| Cancellation | officer → CRO |

## 18. Other flows to test after the main run

Create the extra users as in §4.1 (Finance officer, Enforcement officer, Auditor). Details: [MANUALS.md](MANUALS.md) §19.3 and §21.

| Flow | Who and where | Check |
| --- | --- | --- |
| Services after registration | citizen → Vehicles; `officer@` approves | number kept or reformatted, history kept |
| Fitness renewal | citizen pays and books; `inspector@`, `traffic@` | new certificate validity |
| Enforcement | `inspector@` → File a case; citizen → Cases pays the fine | fine invoice goes to the Government treasury |
| Accidents | `inspector@` → Accidents | linked vehicles and people |
| Suspension | CRO opens the licence (**Licences**) → **Suspend** with a reason, later **Reinstate** with a reason | the holder sees *Suspended* with the reason and gets an e-mail, SMS and in-app notice; a suspended garage cannot be chosen in registration |
| Appeal | only against a **rejected application**: citizen (or counter) appeals; a higher-ranked officer decides | rejection letter, appeal clock, rank rule |
| Refunds, reconciliation, counter day | Finance officer | totals match the payments |
| Reports and dashboards | admin, then a zone user | the zone user sees only their zone |
| Citizen accounts | admin or operator → Citizen accounts | reset link, lock, audit entry, citizen is told |
| Audit and logs | admin → Audit log, Login history, SMS log | your actions are listed; one-time codes are hidden |
| Language, theme, phone width | any user | both languages complete, no sideways scroll on a phone |
| Permissions | each role | missing menu items; direct links give "no permission" |

## 18A. Police case against a registered e-rickshaw

1. `inspector@`: **File a case** (মামলা দায়ের, `/officer/enforcement/new`) → search by plate or chassis → pick the vehicle.
2. Tick the offences (the total updates), place, time (not in the future), ward, police division → **File the case**. One case is made per offence.
3. Check, as `officer@` or admin: the vehicle profile shows each case and the unpaid fine; **Blue Book PDF** lists them under cases and fines. The police inspector who files the case sees it on the vehicle profile too (ADR-X88). Paying the fine turns it to settled on the profile and in the Blue Book.
4. The owner: **Dues** → pay each fine (§16). **Cases** shows them closed with receipts; the profile shows them paid.

Negative checks: an unknown number finds nothing; a user without the right (CRO, collection desk) gets "no permission"; the button stays off until offence, place, ward and division are filled.

---

## 19. If you get stuck

| You see | Likely reason |
| --- | --- |
| No task in **My approvals** | the user has no role for this step, or was limited to another zone (§4.2), or the previous stage (often a payment) is not done; the application page shows who is being waited for |
| Committee round not shown | no active committee of that purpose, or the user has no seat (§5.2) |
| Cannot mark the visit done | the visit date is in the future |
| No inspection place or "ward not linked" | the garage's ward has no police division |
| Garage not offered | not approved, no live licence, or full |
| No e-mail or SMS | look in Mailpit; check the worker with `make logs s=worker` |
| Sale code refused | wrong chassis number, old code, or the chassis is not approved |
| Approve is blocked | the red message names the unmet condition |

See also [MANUALS.md §20](MANUALS.md).

## 20. Recording results

| Step | User | Expected | What happened | Pass / fail |
| --- | --- | --- | --- | --- |
| | | | | |

For a failure note the step number, the user, the application number, the time and a screenshot. Do not put passwords or one-time codes in a report.
