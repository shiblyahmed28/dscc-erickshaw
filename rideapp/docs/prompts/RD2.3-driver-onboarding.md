# RD2.3 — Driver onboarding: licence, e-rickshaw, owner's code, status

> Ride phase RD2 · Model: **Sonnet 5.5** · Depends on: RD1.2, RD2.1 · Spec: §3.3, §11.1 (driver onboarding).

## Read first
- `docs/RIDE_SPEC.md` §3.3
- `docs/mockups/ride-app-mockup.html` (the onboarding screen)

## In
1. **A step screen** with three steps and a progress bar: ড্রাইভিং লাইসেন্স (driving licence) → ই-রিকশা (e-rickshaw) → অনুমোদন (approval).
2. **Licence:** the licence number (Bangla or English digits) and the date of birth (a large date picker, Bangla months in bn), then "a code was sent to the mobile on your licence: 01•••••45" (the server sends the masked number) → code boxes.
3. **E-rickshaw:** the registration number with a helper showing the format (ঢাকা দক্ষিণ-খ-০১-০০০০৫), then: "আমরা মালিক {masked name}-এর মোবাইলে একটি কোড পাঠিয়েছি। মালিকের কাছ থেকে কোডটি নিয়ে এখানে লিখুন।" (we sent a code to the owner's mobile; get it from the owner and type it here). Resend after 60 s. A clear explanation of why: "মালিকের অনুমতি ছাড়া কেউ তাঁর গাড়ি চালাতে পারবে না" (no one may drive the vehicle without the owner's permission).
4. **Skip case:** if the server says no owner code is needed (registered driver), go straight to approval.
5. **Status screen:**
   - approved → driver home;
   - waiting → a friendly waiting card with the DSCC help number and "check again";
   - refused or suspended → the reasons from the server in plain words, and what to do (for example "renew your fitness at a DSCC counter").
6. **Profile:** licence (number, expiry), linked vehicles with link expiry, "add another vehicle", and "remove" (driver-side unlink).
7. **Errors:** every refusal shows the server's bn/en text. Never show "error 400".

## Not in this sub-phase
Going online, offers.

## Tests
- Controller tests for each step, including wrong code, expiry, resend timing, the skip path and each refusal reason.
- Widget tests at 360×640 and text scale 2.0; the masked numbers are shown exactly as sent.

## Verify
`make ride-check`

## Phone test (📱)
Use the demo driver whose licence mobile is your phone (set it in the demo seed or ask an admin to edit it). Onboard with a demo vehicle whose owner mobile is a second phone; read the code from that phone. Check the status in the officer web.

Commit: `feat(rideapp): driver onboarding with licence and owner consent`, footer `Refs: RD2.3`.
