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
