# RD1.2 ★ — Ride accounts: phone sign-in, riders, driver onboarding with the owner's code

> Ride phase RD1 · Model: **Opus 5.5** · Review: ★ independent check · Depends on: RD1.1. Spec: §3, §6 (blocking), §9, §10 (auth, profile, driver onboarding), §12.

## Read first
- `rideapp/docs/RIDE_SPEC.md` §3 and §10
- the existing OTP and SMS services (`apps/notify`, citizen sign-up OTP)
- the driving licence models and selectors (`apps/driving`, `apps/licensing`)
- the registration, fitness and fines selectors
- the `Person` model
- `docs/SECURITY.md`

## In
1. **Models:**
   - `RideAccount` (person, mobile, role RIDER/DRIVER/both, status ACTIVE/BLOCKED, language, created, last_seen);
   - `RideDevice` (account, device id, platform, push token, last_seen);
   - `RideRefreshToken` (hashed, device, expires, rotated_from, revoked);
   - `EmergencyContact`;
   - `DriverProfile` (account, driving licence FK, status PENDING/APPROVED/SUSPENDED/REFUSED, reason, approved_by/at);
   - `DriverVehicleLink` (driver, vehicle, consent method OWNER_OTP/REGISTERED_DRIVER/OFFICER, valid_until, revoked_by/at, reason).
2. **Phone sign-in** (spec §3.1):
   - OTP start and verify, reusing the existing OTP rules and SMS service; the code is never logged;
   - a JWT access token signed with `RIDE_JWT_SIGNING_KEY` (env; a startup error if missing in production);
   - rotating refresh tokens with **reuse detection** (reusing an old refresh revokes the whole family);
   - device binding;
   - logout;
   - a DRF authentication class `RideTokenAuthentication` accepted **only** on `/api/v1/ride/**` (a test proves the citizen and officer APIs refuse it).
3. **Rider profile:** me, edit, emergency contacts (max 3; each contact gets one SMS), delete account (anonymise as spec §12).
4. **Driver onboarding** (spec §3.3):
   - **licence + date of birth** → a code to the licence holder's mobile → verify. Licences that are expired, suspended or cancelled are refused with a plain reason. The answer for "no such licence" and "date of birth does not match" is the same neutral sentence;
   - **vehicle registration number** → the checks → a code to the owner's registered mobile, with the SMS text from the spec → verify → link. Skip the owner code when the driver is the vehicle's registered driver and the setting allows;
   - **auto-approve** or queue;
   - `GET /driver/status` returns what is missing, in bn and en.

   All codes are rate-limited per mobile, per licence and per vehicle; 5 wrong codes lock that step for an hour.
5. **The owner's side:**
   - the citizen portal "My vehicles → DSCC Ride drivers" lists linked drivers, with Remove;
   - the counter can revoke too;
   - the SMS keyword `RIDE STOP <reg>` revokes, if inbound SMS exists (otherwise a TODO).
6. **Officer web:**
   - **Drivers:** waiting, approved, suspended, refused; the detail page shows the licence data, linked vehicles and consent, with approve, refuse, suspend, reinstate and unlink (a reason is always required, everything audited, the driver gets an SMS);
   - **Riders:** search by mobile in a POST body, block, unblock, revoke sessions.
7. **Re-check on every "go online"** (the function now; the endpoint in RD1.3): licence valid, registration active, fitness and fines per settings, link valid, not suspended. Return a list of reasons.

## Not in this sub-phase
Trips, dispatch, realtime, the app.

## Tests
- **OTP:** expiry, attempts, rate limits, the same answer for unknown and known.
- **Tokens:**
  - the access token works only on ride endpoints;
  - refresh rotation;
  - reuse detection revokes the family;
  - logout;
  - a blocked account cannot refresh.
- **Onboarding:**
  - every refusal reason;
  - date-of-birth mismatch is neutral;
  - owner code success, wrong code and expiry;
  - registered-driver skip;
  - auto-approve on and off;
  - link expiry by `RIDE_VEHICLE_LINK_DAYS`;
  - owner revocation from the portal and the counter;
  - several drivers on one vehicle allowed.
- **Re-check function:** each failure.
- **Officer actions:** permissions, zones, audit, SMS sent.
- **Privacy:** no mobile or licence number in any URL or log (a test scans the logs captured during the suite).

## Verify
`make test-be && make test-fe && make lint && make e2e && make ci`

## Update docs
`docs/SECURITY.md` (ride tokens, ADR-RD-01), `docs/API.md`, `docs/BUSINESS_RULES.md` (Ride: drivers), `docs/RBAC.md`, `MANUALS.md` (the officer's driver approval, the owner's revocation), `STATUS.md`, `TODO.md`.

## Manual test
Use curl or the API docs page. Sign in as a demo driver's mobile, onboard with the demo licence and vehicle, and read the owner's code in the SMS log or the dev SMS sink. Approve in the web. Revoke as the owner in the citizen portal; the status shows the link gone.

Commit: `feat(ride): phone sign-in, riders and driver onboarding`, footer `Refs: RD1.2`.
