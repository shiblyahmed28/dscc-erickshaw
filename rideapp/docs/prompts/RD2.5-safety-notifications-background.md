# RD2.5 — SOS, share trip, emergency contacts, push notifications, reconnect

> Ride phase RD2 · Model: **Sonnet 5.5** · Depends on: RD1.4, RD2.4 · Spec: §6, §7.2.

## Read first
- `docs/RIDE_SPEC.md` §6, §7.2
- `rideapp/README.md` "What you must arrange" (Firebase)

## In
1. **SOS** on the rider's and the driver's trip screens:
   - a big red button; hold for 3 seconds (a circular progress) **or** tap then confirm;
   - it sends to the server with the current location;
   - it shows "সাহায্যের বার্তা পাঠানো হয়েছে" (help message sent) and a big "৯৯৯-এ কল করুন" (call 999) button (dialler);
   - if offline, it keeps retrying in the background until sent, and shows that clearly.
2. **Share trip:** get the link from the server, then the system share sheet with a ready Bangla text.
3. **Emergency contacts** (rider profile): up to 3, using the phone's contacts picker if allowed or typing; the server sends each one SMS.
4. **Push (FCM)**, only if the Firebase files are present (`--dart-define=FCM=true`):
   - register the token with `/ride/me` devices;
   - handle: new offer (driver, high priority, opens the offer card), pre-booking reminder, trip update;
   - Android channels: "offers" (sound, high), "trips", "general";
   - without FCM, the app runs exactly as RD2.4 (foreground service).
5. **Local notifications** for: driver arrived, trip finished, pre-booking reminder (also scheduled locally as a backup).
6. **Reconnect polish:**
   - exponential backoff with jitter;
   - resume;
   - socket health shown only when bad;
   - all screens survive a 2-minute network loss mid-trip.
7. **Permissions UX:** one "permissions" page in the profile that shows location, notifications and background, with a button to open settings.

## Not in this sub-phase
Store release.

## Tests
- SOS: hold timing, confirm path, offline retry until success, the 999 button exists.
- Push handlers route to the right screen (fake messages); the app works with FCM disabled.
- Share text content (bn/en).
- Reconnect: a 2-minute fake outage, then state restored.
- Widget tests at 360×640 and text scale 2.0.

## Verify
`make ride-check`

## Phone test (📱)
- Press SOS during a test trip (tell the control-room mobile owner first). The emergency contact gets an SMS with a working share link, and the officer web shows the red alert.
- With FCM set up, put the driver app in the background and request a ride: the driver phone rings.

Commit: `feat(rideapp): SOS, share trip, contacts, push and reconnect`, footer `Refs: RD2.5`.
