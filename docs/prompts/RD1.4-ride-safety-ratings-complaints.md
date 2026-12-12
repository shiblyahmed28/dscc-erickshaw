# RD1.4 — Safety, ratings, complaints and the link to enforcement

> Ride phase RD1 · Model: **Sonnet 5.5** · Review: independent check · Depends on: RD1.3. Spec: §6, §11.2 (complaints and SOS).

## Read first
- `rideapp/docs/RIDE_SPEC.md` §6
- `apps/enforcement` services (how a case is created and linked)
- `apps/notify` (events, SMS texts within 60 characters where required)

## In
1. **Share trip:** token model; a public page `/erickshaw/ride/t/<token>` (a small server-rendered page or a public React route) showing the registration number, the driver's first name and photo, and a live map updated every 10 s by polling a public token endpoint. It expires at trip end + 30 minutes. No other data.
2. **SOS:**
   - an endpoint (rider and driver), with location;
   - SMS to emergency contacts and control-room mobiles with the share link;
   - an `SosAlert` model (open/acknowledged/closed, notes);
   - a WebSocket push to officers with `ride.monitor` (the web page arrives in RD1.5, but the event is built now);
   - an audit row.

   SOS never fails because of a missing contact or an SMS error; failures are logged and retried.
3. **Ratings:** both ways, 1–5 plus tags (bn/en lists in settings), one per side per trip, within 7 days. Rolling averages. The "Drivers to review" query from spec §6.
4. **Complaints:** categories (settings list), text, optional photo (reuse the upload normaliser from X17 if built), status OPEN/IN_PROGRESS/RESOLVED/REJECTED. Officer actions:
   - resolve with a note;
   - warn the driver (SMS);
   - suspend (RD1.2 action);
   - **create an enforcement case** with the existing service (offence picked by the officer, vehicle and driver from the trip, the trip id in the case notes and a link both ways).
5. **Notifications:** short SMS texts in bn/en for:
   - driver approved, refused or suspended;
   - the owner's consent code;
   - pre-booking reminders when no push;
   - SOS;
   - a complaint resolved.

   Add them to the notification catalogue so admins can edit the templates.

## Not in this sub-phase
The monitoring pages and reports (RD1.5); the app.

## Tests
- Share link: valid, expired, wrong token (the same 404), data allowlist.
- SOS: SMS sent to each contact and the control room, alert created, WebSocket event, works with zero contacts, an SMS failure is retried.
- Ratings: once per side, window, averages, low-rating list threshold and minimum trips.
- Complaint → case: permission, the case exists with the right vehicle and driver, links both ways, audit.
- Templates exist in bn and en, within the length limits.

## Verify
`make test-be && make test-fe && make lint && make ci`

## Update docs
`docs/BUSINESS_RULES.md` (Ride: safety, ratings, complaints), `docs/API.md`, `MANUALS.md` (complaint handling), `STATUS.md`, `TODO.md`.

Commit: `feat(ride): share trip, SOS, ratings, complaints and enforcement link`, footer `Refs: RD1.4`.
