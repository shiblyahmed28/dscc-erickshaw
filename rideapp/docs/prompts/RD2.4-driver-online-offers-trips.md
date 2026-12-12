# RD2.4 ★ — Driver: online, offers, pickup, PIN start, end, collect, pre-bookings, earnings

> Ride phase RD2 · Model: **Opus 5.5** (background location, sockets, timing) · Review: ★ · Depends on: RD1.3, RD2.3 · Spec: §5, §7.1, §7.4, §11.1 (driver screens).

## Read first
- `docs/RIDE_SPEC.md` §5, §7
- `docs/mockups/ride-app-mockup.html` (driver screens)
- `lib/core/realtime/` from RD2.2

## In
1. **Driver home:**
   - a big **Online / Offline** switch, today's trips and fare total, the announcement banner;
   - on "Online" the server re-checks and returns either OK or the reasons, which are shown plainly;
   - pick the vehicle if more than one is linked.
2. **Location while online:**
   - `geolocator` stream (high accuracy, distance filter 10 m) sent over the socket every `RIDE_LOCATION_INTERVAL_S` from `/ride/config`, or by REST when the socket is down;
   - **Android:** a foreground service notification "অনলাইনে আছেন — ই-রিকশা যাত্রা" (you are online — DSCC Ride) with an Offline action;
   - **iOS:** background location mode with the blue bar;
   - before asking "allow all the time", a Bangla explanation screen; if refused, online works only with the app open, and the app says so;
   - goes offline automatically if location is off for 60 s.
3. **Offer:**
   - a full-screen card over anything in the app, a countdown ring for the server's seconds, sound and vibration;
   - pickup distance and place, destination, **fare in big type**, party size;
   - Accept / Decline; "taken" → a small message.
   - If the app is in the background on Android, the foreground notification becomes a heads-up "নতুন যাত্রী" (new rider) that opens the card. Push comes in RD2.5.
4. **Going to pickup:** map with the rider's pin, "দিক দেখান" (show directions) → the phone's maps app via `geo:`/maps URL, Call rider, "পৌঁছেছি" (I have arrived; the server checks the 150 m rule and shows the reason if refused).
5. **Waiting:** a timer since arrival, with the free minutes from the server.
6. **Start:** PIN boxes (4) → start; 5 wrong attempts lock as the server says.
7. **On trip:** map, destination, End.
8. **Collect:** the server's final fare in big type and "ভাড়া পেয়েছি" (fare collected) → done, back home (still online).
9. **Cancel** with reasons (from the server list).
10. **Pre-bookings:** nearby open list (time, pickup, destination, fare), Claim / Release, my claimed list, reminders inside the app.
11. **Earnings:** day, week and month totals and the trip list (from the server).
12. **Robustness:**
    - kill and reopen → the right screen (state from the server);
    - phone locked during a trip → location keeps going (foreground service);
    - network lost → a "no connection" chip, location queued for at most 2 minutes and then dropped (stale);
    - battery: no GPS when offline.

## Not in this sub-phase
SOS, share and push (RD2.5).

## Tests
- Controllers: online re-check failures, offer accept race (server says taken), arrived refused, PIN lockout, cancel, claim overlap refused, state restore.
- Location service: the interval follows the config; stops when offline; the stale queue is dropped.
- Widget: offer card countdown, every screen at 360×640 and text scale 2.0.
- An integration test with a fake server: online → offer → accept → arrived → PIN → end → collected.

## Verify
`make ride-check`

## Phone test (📱)
Two phones: rider (RD2.2) and driver. Do a real trip around the block on the VM (`live` flavor):
- lock the driver phone during the trip, and check that the rider still sees it moving;
- turn mobile data off for 30 s and on again;
- finish and collect.

Commit: `feat(rideapp): driver online, offers, trips, pre-bookings and earnings`, footer `Refs: RD2.4`.
