# EXPLORATORY — X18 manual sessions

Sessions in a real Chrome window on the QA stack, driven by Claude. Invented data only.

## Session 1 (T9, 2026-12-23)

Classic style, Bangla (officer portal also in English), one desktop size (about 1568 × 766).

| Area | Tried | Result |
| --- | --- | --- |
| Public homepage | every hash route, footer, help assistant with a fee question | B-025, B-026; both fixed |
| Citizen sign-up | empty submit; e-mail code; a name with brackets; the code in Bangla digits | B-027, fixed; sign-up and first sign-in work |
| Citizen portal | home, profile: a 10-digit NID in Bangla digits (converted correctly) | the rest of the profile form was not filled in |
| Officer (one DSCC admin test account) | dashboard; all 65 menu pages in Bangla and in English (errors, raw keys, overflow, Bangla left in English) | clean; the figures of the four zones add up to the total |
| Officer | approvals inbox, applications list, one issued application | B-028, B-029; both fixed. Known gap seen: the inbox opens on "Mine (0)" |

**Seen, not changed:** the zone labels on the dashboard map overlap each other at the default zoom; the
public contact page lists an "অঞ্চল-৫" office (sample content of the homepage, editable in Homepage
management) while the system has operating zones Z1 to Z4; a Bangla e-mail prints "10 মিনিট" with a Latin number.

**Not done:** the other roles (police, counter, finance, committee, manufacturer, inspector); creating or
deciding records by hand (registration, payment, inspection, licences); phone width (the window would
not resize — `layout.spec.ts` covers 360 px); the nothi and poth styles; printed documents; a screen reader.
No screenshot files were saved under `screens/`.

## Session 2 (T9, 2026-12-23)

QA stack, officer portal, Bangla, desktop Chrome, signed in by hand with the QA demo accounts.

| Role | Done | Found |
| --- | --- | --- |
| Police inspector | all 20 menu pages; started inspection INS-2026-000076 on APP-2026-000042, filled the checklist, completed it (passed) and approved the step | B-032 (Bangla-digit readings dropped), B-033, B-035, B-036 |
| Traffic countersigner | dashboard, inbox, countersigned APP-2026-000052 | one pair of approve and reject buttons (the old TODO note about two is out of date) |
| Finance officer | all 13 menu pages | B-034 |
| Manufacturer administrator | menu pages; the production report holds only the company's own chassis (88 of 88) | the report shows buyers' owners' names and NIDs: granted by role on purpose, **DSCC to confirm** |

Menu pages of these roles showed no error response, raw translation key or sideways overflow (not watched for the countersigner).

Seen, not changed: fixed reports print some status codes as stored (`ACTIVE`); only the case number of an inbox row is a link, not the whole row.

Session 3 (public, no sign-in): the receipt check page shows a real receipt and refuses a made-up link (B-039 found); a card's QR link asks for sign-in. What it shows after sign-in was not looked at.

## Session 4 (T9, 2026-12-23)

QA stack, officer portal, Bangla, desktop Chrome, QA demo accounts. Every menu page opened and checked for error responses, raw translation keys, raw codes and sideways overflow.

| Role | Done | Found |
| --- | --- | --- |
| Counter (data entry operator) | 22 pages | clean |
| Committee chair | 4 pages, the decided list and one decided round | clean |
| CRO | 28 pages, one application review | clean (the manufacturer production report prints `ACTIVE`, as noted before) |
| Driving examiner | 12 pages, one exam record | clean; no "record" on a recorded attempt (B-037) |
| Garage inspector | 13 pages, the site-visit list | clean |

Seen, not changed: the examiner's menu has "Garage site visit" and the garage inspector's has "Driving exam", because both items are gated by `appointment.schedule`.

Fourteen generated documents (receipt, Mushak 6.3, fitness certificate, defect notice, licences, minutes, rejection letter, Form-1, mark sheet, chip hand-over, Blue Book, registration card, driver card) were rendered and looked at: Bangla reads well and nothing is cut off; Form-1 claimed a masked NID (B-040). The plate print and real paper were not checked.

**Still not done by hand:** creating a registration from start to finish; taking a payment; deciding a licence; the card QR after sign-in; documents on real paper; phone width; screen reader.

## Session 5 (T9, 2026-12-23)

QA stack, desktop Chrome, the officer account of the browser specs.

- **Card QR after sign-in:** `/q/<token>` asks for sign-in, then opens that vehicle.
- **Phone width (390 px, in a frame):** all 65 officer menu pages and the vehicle page have no sideways
  overflow and no error page. The page title was crushed (officer) or covered by the bell (citizen):
  B-043, fixed; `layout.spec.ts` holds both.
- **Licence decision:** DLA-2026-000052 entered at the driving counter, three documents, submitted,
  paid, documents verified, approved; the learner permit was issued.
- **Payment:** ৳100 cash at the counter, receipt issued.
- **Registration:** APP-2026-000044 (a seeded application waiting for DSCC verification) verified,
  finally approved and handed over with the owner's code from the mock outbox; DSCC-ER-2026-000071.
- Found: B-044 (the counter's hint said to take money before Submit, fixed) and G-017 (an
  unsubmitted counter application cannot be found again, open).

**Still not done by hand:** the citizen half of a registration (form, chassis, garage, fitness; the
browser specs cover it); a garage licence; documents on real paper; a screen reader (needs a person).

## Session 6 (T9 follow-up, 2026-12-23)

QA stack, desktop Chrome, the officer account of the browser specs and a new test citizen.

- **Driving counter:** an unsubmitted application was found on the counter page with its files, taken up
  and submitted (G-017).
- **Garage licence, start to finish:** counter entry, application fee, form, six documents, verification,
  site visit booked and done, the site checklist signed (6/6), decision, licence fee, licence
  DSCC-GRL-2026-00018 issued (GLA-2026-000017).
- **Citizen registration, start to finish:** sign-up with a mailed code, profile, form fee, chassis with
  a wrong and then the right sale code, zone and garage, documents, submit; fitness fee (a failed test
  payment, then a successful one), inspection booking; as staff: confirm, inspect, countersign, take the
  registration fee, verify, final approval, hand over (a wrong code refused, then the right one).
  APP-2026-000163, collected.
- **Reports:** all twenty report pages open with rows and no failed request.
- **Refusals:** a full NID typed into the owners search never leaves the browser; the garages page has no
  button to create a garage by hand.
- Found and fixed: B-046 to B-054.
- Seen, not changed: the owners search refusal is worded for a developer ("in the request body"); the
  officer's garage list shows garage numbers in Bangla digits while the citizen's picker does not.
- The chassis sale for the registration was recorded from a script: only the manufacturer's portal has a
  "record sale" screen, and that portal was covered by the browser specs, not by hand.

**Still not done by hand:** the other manual tests listed per phase in `TODO.md` (manufacturer licence and
model approval as a manufacturer, the driving exam as an examiner, custom roles, the assistant,
enforcement, chassis freeze, renewals), and what needs a person or a real service (`HUMAN_CHECKLIST.md`).

## Session 7 (T9 follow-up, 2026-12-23)

QA stack, desktop Chrome, demo staff accounts and the test citizen of Session 6.

- **Custom role:** a role copied from the driving examiner without the dashboard, default zone Z1; a new
  user (temporary password, TOTP, password change) saw only its pages and Z1's applications; a
  manufacturer address answered 403. Changing the role afterwards was not repeated by hand.
- **Driving exam as examiner:** documents verified, learner permit issued, exam booked, marks typed in
  Bangla digits, signed, passed (B-055).
- **Assistant:** a registration number typed in Bangla digits found the vehicle (B-057).
- **Enforcement:** two cases filed from a vehicle's profile; one fine paid at the counter, the case
  settled itself.
- **Chassis freeze:** seven wrong codes, the same neutral message each time, then the chassis froze. The
  alert on DSCC's screen was not opened.
- **Model approval:** the manufacturer applied, paid, uploaded and submitted; verification; the
  appointment; factory and model-test checklists signed by a member; three votes; the chair approved
  with quota 100. The approval button stayed closed until the checklists were signed and the visit was
  marked done. Model approved, application issued (MDA-2026-000013).
- **Renewal:** the manufacturer licence renewal was started, paid and submitted; it was left in DSCC
  verification.
- **Chassis sale:** recorded on the manufacturer's screen; the sale code is shown once.
- **Manufacturer licence, the applicant's half:** fee, the three form parts, 15 papers, submitted
  (MLA-2026-000023). The officer's half is the path walked for the model and was not repeated.
- Found and fixed: B-055 to B-060. B-056 (Keycloak's Bangla messages) was not looked at again in the
  browser after the fix; the five message keys exist in Keycloak's base theme.
- Seen, not changed: a "fill in the checklist" button is still offered after the result is in.

**Still not done by hand:** what needs a person or a real service (`HUMAN_CHECKLIST.md`).

## Session 8 (2026-12-25/26): walk of the workflows by hand in Chrome

QA stack, in Bangla, invented people. The state of each workflow is in the root `TODO.md` §1a.

- **W11, complete:** sign-up, registration APP-2026-000013, inspection failed and passed again, fees, approval, plate and papers, collection.
- **W17, complete:** transfer (sold to another owner), duplicate Blue Book and plate, both handed over; driver change; fitness renewal FTR-2026-000001 (a failed payment first, then paid; booking moved by the police; inspection; countersignature; new certificate for a year); cancellation CNL-2026-000001 (officer, then CRO): QR codes dead, driver's assignment ended, no more service buttons, SMS sent, dashboard count down by one.
- **W24, complete:** audit log with search and details, sign-in history (a refused sign-in is there), SMS log (one-time codes hidden).
- **W25, complete:** a setting changed with a date and a reason, its history; the regulated values; the appearance page refuses to publish unreadable colours.
- **W05, in part:** the bell, templates, rules, matrix, dispatch list; SMS and e-mails seen arriving in the other walks.
- **W06 and W08, new model:** maker1's application MDA-2026-000001 (values over the limits refused), papers verified, committee vote with quorum, factory visit, two checklists (signing without the photo refused by name), chair's decision with quota 50, licence DSCC-MDL-2026-00002. Company licence renewal LRA-2026-000002 paid and decided.
- **W12, complete:** counter sale and Form-1 of APP-2026-000025 (chassis from DSCC's list, zone and garage, the owner as driver, a photo that is too small refused), hand-in while the server restarted (told to try again, nothing lost), acknowledgement slip, the owner's password link (weak password refused), first sign-in with the fee to pay.
- **W07, complete:** MLA-2026-000003 (Lalbagh Bahon Industries): an 11-digit director NID refused, 15 papers, documents round, a failed and a repeated model test, factory visit, quota 30, fee ৳57,500, licence DSCC-MFL-2026-00002, the company's own link: authenticator, password, first sign-in.
- **W08, complete:** larger quota MDA-2026-000002: fee, papers, chair's vote and decision by hand (the second vote cast through the service), quota 30 to 50.
- **W13, the limit:** set to 1 and "refuse" from today: the owner is refused with the neutral text before paying. The page does not change a rule twice on one day, so the QA row was set back to 5 and "warn" in the shell.
- **W09, complete:** Lalbagh Bahon Industries entered one chassis by hand and two by CSV and pictures; the officer verified two and returned one with a reason; the CRO approved; a sale dated in the future refused; the sale code; the buyer (Jasim) refused with one and the same text for a wrong code, an unknown, an unsold and a returned chassis, then accepted (APP-2026-000026).
- **W21, chips:** 500 chips refused (quota leaves 50), 3 allocated, handed over, received; a wrong chassis number, a reused tap and a forged tap refused, one installed; replacement asked and approved; the check page: passed, same tap, tamper loop open, counter jump, counter back (blocks the chip).
- **W21, complete:** a plate ordered; another plate's tag refused at binding, the right one bound; the plate check green, and red with another vehicle's chassis chip (B-133); fitting refused with that chip and done with a photo and the right taps; a checkpoint reader: signed reads taken, the same request, a wrong signature and none refused; the watchlist showed the unknown and the unproven tag, one seen, one dismissed with a reason.
- **W13, complete:** a blocked NID (red for the officer, nothing shown to the citizen) and one that is not in the record; the application rejected with a reason, the chassis free again.
- **W14, in part:** failed, cancelled and delayed payments of one invoice (the poller found the late one). The fitness and registration stages of APP-2026-000025 and -26 were moved on with the simulator.
- **W10, complete:** "allow chassis not in the system" switched on; Jasim typed one by hand (future year and nine seats refused; a real unsold chassis typed by hand refused with the neutral text); the warning before submitting; red flag, failed check and blocked NID on the CRO's page; approval closed until "add to the list?" is answered ("no" needs a reason, "yes" a maker); the chassis added as used; plate given. Then the switch off, all protections off with a reason, each on again.
- **W14, complete:** a broken statement refused; one with a match, a different amount, an unknown and four missing lines worked until "reconciled" (link with a note, a used payment refused, explained); the Mushak register searched, its summary equal to the database (56 documents, VAT 55,650), one cancelled with a reason, its number kept.
- **W20, complete:** cases from the QR page and from the plate's number, with photo, duplicate warning and SMS; one fine paid in the test gateway (settled, receipt), one case withdrawn with a reason (its invoice cancelled); accident recorded, investigated, resolved; a wrong QR refused.
- **W23, complete:** the dashboard, the zone page and the map show 11 registrations (3, 6, 2, 0) as the database does; plate search on the map; all 18 reports run for every staff role and built as Excel and PDF: revenue ৳458,950 equals the successful payments; the PDFs looked at.
- **W26, complete:** all public pages in both languages and at 360 px, the fees equal to the fee table, the status check (one neutral answer for a wrong number or mobile), receipt and QR checks signed out.
- **W22, complete:** 26 everyday questions; a request for another owner's NID and for an application's status refused. An officer: a registration, an application, a mobile, a NID, a case number, today's figures. A citizen: own application, dues, cases, expiry dates and next step; another person's application, registration or mobile and a number that does not exist get the same refusal (B-134, B-135).
- **W01, complete:** an officer made (wrong and used e-mail refused), the invitation mail, authenticator enrolment, a short password refused, first sign-in, pages without a right, password reset, disabled (sign-in refused) and enabled.
- **W02, complete:** sign-up by e-mail (a throw-away address refused), profile, forgotten password by SMS and e-mail, an administrator's change of the login, reset link, lock and unlock, history. Once, after signing out and coming back from a mail link, the portal still showed the administrator (Keycloak: `session_expired`); tried twice more, not seen again.
- **W03, complete:** auditor (47 pages), report viewer, police viewer, data entry operator: every menu item opened, every link followed (B-143, B-144).
- **W04, complete:** a role made, its code used twice refused, narrowed; one officer with two roles and a different zone for each right; a role in use cannot be deleted.
- **W15, complete:** times published, refused and closed; the fee paid, a time booked, cancelled, another booked; an inspection failed and repeated with new photos; countersigned by another officer.
- **W16, complete:** a rejection with its notice, an appeal upheld (APL-2026-000002) and one that reopened the application.
- **W18, complete:** application, learner fee and permit, an exam failed, the waiting time shown, the retake passed, the licence fee paid, DSCC-DL-2026-000010 issued, the learner permit closed (B-153, B-155). The waiting time was set to 0 days for the retake.
- **W19, complete:** GLA-2026-000005: visit set, moved and done; an incomplete checklist refused, one that failed blocked the approval, the repeat passed; decided, ৳23,000 paid, garage and charging licence issued. Renewal LRA-2026-000003 of DSCC-GRL-2026-00005 from the citizen portal: paid, submitted, verified, decided; valid until 8 January 2028 instead of 2027 (B-151, B-152, B-156).
- **W27, complete:** all 34 kinds of PDF looked at on the screen (on paper: `HUMAN_CHECKLIST.md`).
- The three looks of the citizen portal (old, city file, road) on the home, dues and licence pages: readable, nothing cut off.
- **W28, complete:** every citizen page and 65 officer pages in both languages.
- Found: B-062 to B-156, G-019 to G-021.
