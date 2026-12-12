# RD2.2 — Rider: map, fare, hire now, pre-book, track, PIN, finish, rate

> Ride phase RD2 · Model: **Sonnet 5.5** · Depends on: RD1.3, RD2.1 · Spec: §4 (quotes), §5, §11.1 (rider screens), §7.3–7.4.

## Read first
- `docs/RIDE_SPEC.md` §4, §5, §7, §11.1
- `docs/mockups/ride-app-mockup.html` (rider screens)
- `lib/core/` from RD2.1

## In
1. **Map widget** (`flutter_map`): the tile URL from `/ride/config`, attribution visible, a "my location" button, a pickup pin that the rider can drag, and the route line returned by the server if present.
2. **Location:** "while using" permission with a Bangla explanation first; if refused, the rider can still pick the pickup on the map or from places.
3. **Home:** the map, then "কোথায় যাবেন?" (where to?), then search (places list + geocoder results from the server) or "pick on map". Recent places are stored locally (no server).
4. **Fare screen:**
   - from `POST /ride/quotes`: fare in big type, distance, time, breakdown (expandable), and "approximate" shown when the server says so;
   - buttons "এখনই ডাকুন" (hire now), "পরে বুক করুন" (book for later; date and time picker within the server limits), and "শুধু ভাড়া দেখলাম" (only checking, which goes back home);
   - a party size selector (1–4, limited by the server).
5. **Searching:** a calm animation with the time elapsed and Cancel; NO_DRIVER → a kind message, "Try again" (new quote) and the DSCC help number.
6. **Driver coming:** the e-rickshaw moving on the map (socket `driver.location`, smooth animation between points), ETA, the driver's photo, first name, licence number and registration number in large type, **PIN in large digits**, Call (dialler), Cancel (shows the fee warning from the server if any).
7. **On trip:** the map with the route so far, share and SOS buttons (placeholders until RD2.5), the destination label.
8. **Finished:** the fare from the server (quote + waiting), the breakdown, "pay the driver in cash", stars + tags, an optional comment, complaint (form: category, text).
9. **Pre-bookings:** list with status, Cancel; the detail shows the claimed driver when known.
10. **History:** past trips with the fare and date; the detail has the route if still kept.
11. **Realtime client** `RideSocket`: connect with the token, auto-reconnect with backoff, resume by last event id, **fallback to polling** `GET /ride/trips/{id}` every 4 s when the socket is down; a small "connection weak" chip.
12. The trip state on the screen always comes from the server; the app restores the right screen after being killed and reopened mid-trip.

## Not in this sub-phase
SOS and share sending (RD2.5), push, driver screens.

## Tests
- Controllers: quote, hire, cancel, pre-book (limits come from the server), state restore after restart, the socket→polling fallback.
- Widget: every screen at 360×640 and text scale 2.0; the fare shows exactly the server's number (no client math), with Bangla digits in bn.
- A fake socket test: driver location updates move the marker; reconnect replays the state.

## Verify
`make ride-check`

## Phone test (📱)
Run the stack with the simulator `scripts/ride_sim.py --drivers 3`. On the phone, check a fare, hire, watch a simulated driver come, read the PIN to the simulator, finish and rate. Then pre-book for 35 minutes later and cancel it.

Commit: `feat(rideapp): rider fare, hire, pre-book and live tracking`, footer `Refs: RD2.2`.
