# DSCC Ride (ই-রিকশা যাত্রা): product and technical specification

This is the single source of truth for the ride app. Every RD prompt points to sections of this file. If a prompt and this file disagree, this file wins; record the difference in `rideapp/DECISIONS.md`.

## 1. What it is

**DSCC Ride** is a **separate mobile app** (Android and iOS) for hiring a licensed e-rickshaw in Dhaka South, and a **Ride** section in the existing officer web portal from which DSCC configures and monitors everything.

- **Riders** create an account with their mobile number. They can:
  - see the fare to any destination without booking;
  - request a ride now;
  - pre-book a ride for later;
  - track the e-rickshaw;
  - share the trip and press an emergency button;
  - rate the trip and complain.
- **Drivers** can join **only if they are already in the DSCC system**: a valid DSCC driving licence, driving a registered e-rickshaw whose owner confirms, by a code sent to the owner's phone, that this driver may drive it. Drivers then:
  - go online and receive nearby requests;
  - accept them, pick up, start the trip with the rider's PIN and finish it;
  - collect the fare shown in the app.
- **DSCC** (officer portal, Ride menu):
  - sets the fare tariff and all ride settings;
  - approves and suspends drivers, blocks abusive riders;
  - watches a live map of drivers, trips and emergency alerts;
  - handles complaints (and can turn one into an enforcement case);
  - reads reports.
- **Public homepage:** a small "ভাড়া দেখুন" (check the fare) box. Pick the start and end on a map or from a list, and see the DSCC fare. No login.

**Wording rule (everywhere: code comments, texts, docs, store listing):** this is **hiring** an e-rickshaw, like hiring a taxi: one vehicle for one hiring party per trip, at the DSCC fare. It is **not** ride-sharing or pooling. Never name another company's product in code, texts or docs.

## 2. Where things live

| Part | Location | Branch |
| --- | --- | --- |
| Server (API, rules, dispatch, realtime) | `backend/apps/ride/` (new Django app) + `backend/apps/ride_rt/` (ASGI realtime) | `master` |
| Officer web pages and homepage fare box | `frontend/src/features/ride/` and the homepage | `master` |
| Mobile app | `rideapp/` (new Flutter project, separate from `mobileapp/`) | `master` (or the `rideapp` worktree branch if a second account builds it in parallel; merge as in `MB-mobileapp-branch.md`) |

The ride app is a **client** of the server. Fares, rules, statuses and allowed actions come from the API. The app never computes a fare.

## 3. People and accounts

### 3.1 Sign-in for the app (decided, ADR-RD-01)

The app signs in with a **mobile number and a one-time SMS code**. There is no browser page and no password. This keeps sign-up under 30 seconds for people who read little.

- **Codes:**
  - `POST /api/v1/ride/auth/otp/start {mobile, purpose}` sends a 6-digit code with the existing SMS service and OTP rules (10 minutes, attempt limits, rate limits);
  - `POST /api/v1/ride/auth/otp/verify` returns a **ride access token** (JWT, 15 minutes, audience `ride`) and a **refresh token** (opaque, rotating, 60 days, stored hashed, bound to a device id, revocable).
- **Scope:** the ride token is accepted **only** on `/api/v1/ride/**` and the ride WebSocket. It never opens the citizen or officer APIs. Keycloak stays the identity system for the web portals.
- **Linking:** each ride account links to a `Person` (found or created by mobile). A driver's account is linked to the Person of their driving licence (§3.3). The officer portal shows the link.
- **Revocation:** DSCC can revoke all sessions of an account from the web. A blocked account's refresh fails at once.

### 3.2 Rider

Name (required), mobile (verified), optional e-mail, language (bn default / en), and up to 3 emergency contacts (name + mobile; each contact gets one SMS: "X added you as an emergency contact in DSCC Ride").

### 3.3 Driver onboarding (all checks on the server)

1. **Driving licence.** The driver enters the DSCC driving licence number and date of birth. The server finds a **valid** (issued, not expired, not suspended or cancelled) licence whose holder's date of birth matches. A code is sent to the **mobile recorded on that licence**, and the driver types it. If the app account's mobile differs from the licence mobile, the licence mobile wins for driver identity (both are kept).
2. **E-rickshaw.** The driver enters the registration number (Bangla or English digits; normalised as in the register). The server checks:
   - the registration is **ACTIVE**;
   - fitness is valid (`RIDE_BLOCK_IF_FITNESS_EXPIRED`);
   - there are no unpaid fines (`RIDE_BLOCK_IF_UNPAID_FINES`);
   - the vehicle is not frozen or reported stolen;
   - the vehicle's zone is inside a ride service area.
3. **Owner's consent.** A code goes by SMS to the **owner's registered mobile**:

   > "DSCC Ride: চালক {name}, লাইসেন্স {no}, আপনার ই-রিকশা {reg} চালাতে চান। রাজি থাকলে কোড {code} চালককে দিন।"
   > (DSCC Ride: driver {name}, licence {no}, wants to drive your e-rickshaw {reg}. If you agree, give the code {code} to the driver.)

   The driver types the code. The link is valid for `RIDE_VEHICLE_LINK_DAYS` (default 90; 0 = until revoked). If the driver is already the vehicle's registered driver in the register and `RIDE_SKIP_OWNER_OTP_FOR_REGISTERED_DRIVER` is on, this step is skipped.
4. **The owner can revoke** at any time:
   - by sending the SMS keyword, if the SMS gateway supports inbound messages;
   - in the citizen portal ("My vehicles → Drivers in DSCC Ride → Remove");
   - at a DSCC counter.
5. **Approval:**
   - with `RIDE_DRIVER_AUTO_APPROVE` on (default), a driver passing every check is approved at once;
   - otherwise the driver waits in the web queue "Drivers waiting for approval".
6. **One vehicle, one online driver.** Several drivers may be linked to one vehicle (shifts), but only one can be online on it at a time.
7. **Re-checks.** Every time the driver goes online, the server re-checks the licence, registration, fitness, fines, link and suspension. A failure keeps the driver offline and tells them why in plain words.

The driver's photo comes from the driving licence record. It is not uploaded in the app.

## 4. Fares (DSCC controls; versioned)

A **tariff** is a version with an effective date-time. A new version needs a second officer's approval (`RIDE_TARIFF_TWO_PERSON`, default on).

| Field | Example | Meaning |
| --- | --- | --- |
| `base_fare` | 30 | includes the first `base_km` |
| `base_km` | 1.0 | km included in the base fare |
| `per_km` | 12.50 | per km after `base_km` |
| `per_wait_min` | 1.00 | per minute of waiting beyond the free minutes |
| `free_wait_min` | 3 | free waiting at pickup |
| `min_fare` | 30 | floor |
| `booking_fee` | 0 | added to every app hire |
| `prebook_fee` | 10 | added to a pre-booking |
| `night_start`, `night_end`, `night_multiplier` | 22:00, 06:00, 1.25 | night rate |
| `zone_multiplier` | {zone: 1.0} | optional per zone of the pickup |
| `rounding` | 5 | round the final fare up to the nearest 1, 5 or 10 |
| `cancel_fee_after_arrival` | 0 | charged if the rider cancels after the driver has arrived and waited `free_wait_min` |

**Formula** (one function, `ride.fares.quote()`, used by the app, the homepage and the trip):

```
distance_km = road distance (§7.3)
fare = base_fare + per_km × max(0, distance_km − base_km)
fare = max(fare, min_fare) × night_multiplier(if night) × zone_multiplier(pickup zone)
fare = fare + booking_fee (+ prebook_fee if pre-booked)
fare = round_up(fare, rounding)
```

- **A quote** stores the tariff version, the inputs and the breakdown. It is valid for `RIDE_QUOTE_TTL_S` (300 s).
- **The fare is fixed at request** (`RIDE_FARE_FIXED_AT_REQUEST`, on). The rider pays the quoted fare plus waiting beyond the free minutes. A change of destination makes a new quote that the rider must accept.
- **Money** is in taka with 2 decimals in the database, and shown rounded as the tariff says.

## 5. Trips

### 5.1 States

```
QUOTED → REQUESTED → SEARCHING → ACCEPTED → ARRIVING → ARRIVED → ON_TRIP → COMPLETED
                         ↘ NO_DRIVER          ↘ CANCELLED_RIDER / CANCELLED_DRIVER / CANCELLED_DSCC
SCHEDULED (pre-booking) → (claimed by a driver: ACCEPTED at dispatch time) or → SEARCHING at dispatch time
```

- Every transition goes through one function with an allowed-transition table and a history row (who, when, where).
- `COMPLETED` needs the driver's "fare collected" tap (cash).

### 5.2 Dispatch (request now)

1. The rider requests with a valid quote. The server finds online, approved, free drivers within `RIDE_SEARCH_RADIUS_M` (1000) of the pickup, using Redis GEO with the latest locations (no older than 30 s), in the same service area, whose vehicle seats ≥ the rider's party size.
2. It offers the trip to the nearest `RIDE_OFFER_DRIVERS` (3) **at the same time** for `RIDE_OFFER_SECONDS` (20).
3. **The first accept wins:** an atomic claim (a database row lock on the trip, plus a Redis lock to stop double offers). The others get "taken".
4. **No accept:** widen to `RIDE_SEARCH_MAX_RADIUS_M` (3000) and offer the next nearest drivers. Stop after `RIDE_SEARCH_TIMEOUT_S` (120) → `NO_DRIVER`, and tell the rider kindly with a "try again" button.
5. A driver who declines or lets an offer expire is not offered the same trip again. Accept and decline counts are kept for reports only; there is no automatic punishment.

### 5.3 Pre-booking

- The rider picks a time from `RIDE_PREBOOK_MIN_MIN` (30 min) to `RIDE_PREBOOK_MAX_DAYS` (3 days) ahead. The fare is quoted with the tariff valid at the pickup time.
- With `RIDE_PREBOOK_DRIVER_CLAIM` on, drivers see open pre-bookings near their usual area and may **claim** one. A driver cannot hold two pre-bookings within 60 minutes of each other.
- At pickup time − `RIDE_PREBOOK_DISPATCH_MIN` (15):
  - a claimed booking becomes ACCEPTED and both are reminded;
  - an unclaimed one starts normal dispatch.
- A driver who drops a claimed booking less than 60 minutes before pickup is recorded for the report, and the booking goes back to dispatch.
- Reminders to the rider: 1 hour before and when the driver starts coming.

### 5.4 Pickup, start and end

- After accepting, the driver's location streams to the rider every `RIDE_LOCATION_INTERVAL_S` (5 s); the rider sees the e-rickshaw move and the time to arrive.
- **"Arrived"** is allowed only within 150 m of the pickup. Waiting time starts.
- **Start:** with `RIDE_START_PIN` on, the rider's app shows a 4-digit PIN and the driver types it, which proves the right person got in. With it off, the driver taps start.
- **During the trip,** a breadcrumb point is stored every 10 s (or every 30 m). The rider can **share the trip** (§6) and has an **emergency button** (§6).
- **End:** the driver taps "end". The app shows the fare (quote + waiting). The driver taps "fare collected", and the rider sees the receipt in the app.
- **Payment:** cash by default. A mobile-wallet payment through the existing payment gateway may be added later behind `RIDE_PAYMENT_METHODS`. Do not build it now.

### 5.5 Cancellation

- **Rider:**
  - free until `RIDE_RIDER_CANCEL_FREE_S` (120 s) after acceptance, or at any time before acceptance;
  - after the driver has arrived and waited `free_wait_min`, the `cancel_fee_after_arrival` is recorded as owed (shown at the next booking; never blocks an emergency).
- **Driver:** may cancel with a reason (rider not found after waiting, unsafe, vehicle problem). The trip goes back to dispatch if it was within 60 s of acceptance; otherwise the rider is told and offered a new search.
- **DSCC:** an officer can cancel any trip with a reason.

## 6. Safety

- **Share trip:** a link `https://<host>/erickshaw/ride/t/<token>` opens a no-login web page showing the e-rickshaw's registration number, the driver's first name and photo, and live location until the trip ends + 30 min. The token is unguessable (128-bit) and expires.
- **Emergency button (SOS):**
  1. A big red button on the trip screen, with a 3-second hold or confirm to avoid mistakes.
  2. It sends an SMS with the share link to the rider's emergency contacts and to `RIDE_CONTROL_ROOM_MOBILES`.
  3. It raises a loud **SOS alert** on the officer portal's live map for users with `ride.monitor`.
  4. It records the location.
  5. It offers to call 999 (the phone dialler; nothing automatic).
- **Rider phone privacy:** the driver sees the rider's mobile only between acceptance and trip end (`RIDE_SHOW_RIDER_PHONE` = during_trip), and the rider sees the driver's the same way. After the trip, numbers are hidden in both apps.
- **Ratings:** 1–5 stars plus tags, both ways. A driver whose average falls below `RIDE_LOW_RATING_ALERT` (3.5) over at least 20 trips appears in the "Drivers to review" list. Nothing is automatic.
- **Complaints:** the rider or driver picks a category and writes text; an optional photo goes into the complaint queue. An officer can resolve it, warn, suspend, or **create an enforcement case** against the vehicle using the existing enforcement service, which links the case to the trip.
- **Blocking:**
  - DSCC can suspend a driver or block a rider (a reason is required, audited, and the person is told in plain words with the DSCC help number);
  - a suspended driver is taken offline at once.

## 7. Technology decisions

### 7.1 Realtime (ADR-RD-02)

- A new service **`ride-rt`**: Django Channels on uvicorn, using the same Django code, Redis as the channel layer. It is added to docker compose and nginx (`/erickshaw/ride/ws/` with WebSocket upgrade).
- **Messages:**
  - driver → server: `location`, `offer.accept`, `offer.decline`;
  - server → driver: `offer`, `offer.taken`, `trip.update`;
  - server → rider: `trip.update`, `driver.location`, `eta`.
- **Fallback:** if the socket fails, both apps poll REST endpoints every 4 s, and the driver posts location every `RIDE_LOCATION_INTERVAL_S`.
- **Live locations** live in Redis GEO keyed by service area (TTL 60 s). They are **not** written to PostgreSQL except as trip breadcrumbs.

### 7.2 Push notifications (ADR-RD-03)

- **FCM** (Firebase Cloud Messaging) for Android and iOS, used only to wake the app: a new offer, a booking reminder, a trip update when the app is in the background.
- **Optional:** if `FCM_ENABLED` is false or no credentials are present, the driver app keeps an Android foreground service (persistent notification "অনলাইনে আছেন", you are online) with the socket, and the rider is reminded by SMS. The human creates the Firebase project and gives the files (see the README).

### 7.3 Maps and distance (ADR-RD-04)

- **Tiles:** OpenStreetMap through `flutter_map` with correct attribution and a proper `User-Agent`. Production must use DSCC's own tile server or a paid tile provider (OSM's public tiles are not for heavy app use). The tile URL is a server setting sent to the app (`RIDE_TILE_URL`).
- **Road distance:** a self-hosted **OSRM** container (`--profile ride`, Bangladesh extract from Geofabrik, bicycle-like profile). If OSRM is unreachable, fall back to straight-line distance × `RIDE_ROAD_FACTOR` (1.3) and mark the quote `approximate: true`.
- **Places:** a DSCC-managed list of landmarks (name bn/en, point, zone), editable in the web; plus search through a self-hosted Nominatim if `RIDE_GEOCODER_URL` is set; plus "drop a pin on the map". Reverse lookup of the pickup point uses the nearest landmark or the road name from OSRM.
- **Service areas** are PostGIS polygons (default: the DSCC zones). Requests outside are refused in plain words.

### 7.4 Location on the phone

- `geolocator` with high accuracy. The phone uses A-GPS automatically (GPS helped by mobile network data).
- **Driver:** location is sent only while online; on Android a foreground service with a visible notification. "Background location" permission is asked only for drivers, with a clear Bangla explanation screen before the system dialog.
- **Rider:** location "while using the app" only.

## 8. Settings (Master Settings → Ride; all versioned and audited)

`RIDE_ENABLED` (off until go-live), `RIDE_SERVICE_AREAS`, `RIDE_DRIVER_AUTO_APPROVE` (on), `RIDE_SKIP_OWNER_OTP_FOR_REGISTERED_DRIVER` (on), `RIDE_VEHICLE_LINK_DAYS` (90), `RIDE_BLOCK_IF_UNPAID_FINES` (on), `RIDE_BLOCK_IF_FITNESS_EXPIRED` (on), `RIDE_SEARCH_RADIUS_M` (1000), `RIDE_SEARCH_MAX_RADIUS_M` (3000), `RIDE_OFFER_DRIVERS` (3), `RIDE_OFFER_SECONDS` (20), `RIDE_SEARCH_TIMEOUT_S` (120), `RIDE_QUOTE_TTL_S` (300), `RIDE_FARE_FIXED_AT_REQUEST` (on), `RIDE_PREBOOK_MIN_MIN` (30), `RIDE_PREBOOK_MAX_DAYS` (3), `RIDE_PREBOOK_DISPATCH_MIN` (15), `RIDE_PREBOOK_DRIVER_CLAIM` (on), `RIDE_START_PIN` (on), `RIDE_RIDER_CANCEL_FREE_S` (120), `RIDE_LOCATION_INTERVAL_S` (5), `RIDE_ROUTE_RETENTION_DAYS` (180), `RIDE_SHOW_RIDER_PHONE` (during_trip), `RIDE_CONTROL_ROOM_MOBILES` (list), `RIDE_LOW_RATING_ALERT` (3.5), `RIDE_ROAD_FACTOR` (1.3), `RIDE_TILE_URL`, `RIDE_GEOCODER_URL`, `RIDE_PAYMENT_METHODS` (CASH), `RIDE_TARIFF_TWO_PERSON` (on), `RIDE_HOMEPAGE_FARE_BOX` (on), `RIDE_APP_MIN_VERSION` (forces an update), `RIDE_ANNOUNCEMENT_BN/EN` (a banner in the app).

Secrets (`FCM_*`, JWT signing key) are **environment variables**, never settings.

## 9. Permissions (role matrix)

| Permission | What it allows |
| --- | --- |
| `ride.view` | trips, drivers and riders lists |
| `ride.monitor` | live map and SOS alerts |
| `ride.manage_drivers` | approve, suspend, unlink |
| `ride.manage_riders` | block, unblock |
| `ride.tariff.edit` / `ride.tariff.approve` | tariff versions |
| `ride.settings.edit` | ride settings |
| `ride.complaints` | the complaint queue |
| `ride.reports` | reports and export |

All are zone-scoped like the rest of the portal.

## 10. API outline (the server builds it, `API.md` documents it)

```
# auth & profile
POST /api/v1/ride/auth/otp/start | /otp/verify | /refresh | /logout
GET|PATCH /api/v1/ride/me            POST /api/v1/ride/me/emergency-contacts
GET /api/v1/ride/config              (tariff summary, settings the app needs, tile URL, min version, announcement)
# fares & places
POST /api/v1/ride/quotes             GET /api/v1/ride/places?q=   GET /api/v1/ride/reverse?lat=&lng=
GET  /api/v1/public/ride/fare        (homepage; strict rate limit; no login)
# rider trips
POST /api/v1/ride/trips              GET /api/v1/ride/trips[/{id}]
POST /api/v1/ride/trips/{id}/cancel | /rate | /sos | /share | /complaint
# driver
POST /api/v1/ride/driver/onboard/licence | /licence/verify | /vehicle | /vehicle/verify
GET  /api/v1/ride/driver/status      POST /api/v1/ride/driver/online | /offline | /location
GET  /api/v1/ride/driver/offers      POST /api/v1/ride/driver/offers/{id}/accept | /decline
POST /api/v1/ride/driver/trips/{id}/arrived | /start {pin} | /end | /collected | /cancel
GET  /api/v1/ride/driver/prebookings POST /api/v1/ride/driver/prebookings/{id}/claim | /release
GET  /api/v1/ride/driver/earnings?period=
# realtime
WS   /erickshaw/ride/ws/?token=…     (ride JWT; driver or rider channel)
# officer web (Keycloak session, permissions §9)
/api/v1/ride/admin/{live,trips,drivers,riders,tariffs,places,areas,complaints,sos,reports,settings}
```

Every list is paginated. Every write is audited. Mobile numbers and licence numbers go only in POST bodies, never in URLs.

## 11. Screens

### 11.1 App

The look follows `rideapp/docs/mockups/ride-app-mockup.html`: big buttons, plain Bangla, a map, one main action per screen.

**Shared:** language choice → "আমি যাত্রী / আমি চালক" (I am a rider / I am a driver) → mobile number → code → name.

**Rider:**
- **Home:** map with the pickup point at the phone's location, and a "Where to?" box. Recent places and landmarks appear as large buttons.
- **Fare:** pickup and destination, distance, time, the **fare in big type**, the breakdown, "Hire now" and "Book for later", and "only check the fare".
- **Searching:** a calm animation, "finding a nearby e-rickshaw", and Cancel.
- **Driver coming:** the map with the moving e-rickshaw; the driver's photo, name, licence number and registration number in large type; the time to arrive; the PIN; call; cancel.
- **On trip:** the map, share, SOS.
- **Finished:** the fare, the breakdown, stars and tags, complaint.
- **Pre-bookings:** list and cancel.
- **Trip history; profile and emergency contacts; help** (DSCC help number, FAQ).

**Driver:**
- **Onboarding:** licence → code; e-rickshaw → owner's code; status (approved / waiting / refused with the reason).
- **Home:** a big **Online / Offline** switch; today's trips and fares; the announcement banner.
- **Offer:** a full-screen card with a 20-second countdown ring, the pickup distance, the destination, the **fare in big type**, and Accept / Decline. Sound and vibration.
- **Going to pickup:** map, "open directions" (the phone's maps app or an in-app line), call the rider, "Arrived".
- **Start:** enter the PIN.
- **On trip:** map, End.
- **Collect:** the fare in big type, then "Collected".
- **Pre-bookings:** nearby open ones and my claimed ones.
- **Earnings:** day, week, month.
- **Profile:** licence, vehicle, link expiry, help.

**Accessibility:**
- every tap target at least 48 dp;
- text scales to 200 % without overlap;
- icons always carry words;
- colours are not the only signal;
- works on 360×640 phones with 2 GB RAM;
- Bangla digits in Bangla mode.

### 11.2 Officer web (Ride menu)

- **Live map:** drivers online and busy, trips in progress, SOS in red with sound, filter by zone.
- **Trips:** search and filter; the detail page has the route on a map, the timeline and the fare breakdown.
- **Drivers:** waiting, approved, suspended; the detail page has the licence, linked vehicles, ratings, trips and complaints, and suspend / reinstate / unlink.
- **Riders:** block / unblock.
- **Tariff:** versions, a draft with a live calculator, approve.
- **Places and service areas:** landmarks and polygons.
- **Complaints:** queue, resolve, or create an enforcement case.
- **SOS log.**
- **Reports:**
  - trips per day and zone;
  - completed, cancelled and no-driver rates;
  - average pickup time;
  - fares total;
  - top and low-rated drivers;
  - pre-booking reliability;
  - all exportable.
- **Settings** (Master Settings → Ride).

## 12. Data protection

- Routes are deleted after `RIDE_ROUTE_RETENTION_DAYS`; the trip summary (start and end zone, distance, fare, times) is kept.
- Live locations are never stored outside Redis.
- Riders can delete their account from the app: the profile is anonymised and trip summaries are kept.
- A privacy notice in Bangla and English is shown in the app and on the homepage, and is required by the app stores.

## 13. Done means

1. A rider on one phone and a driver on another complete a real trip on the VM.
2. DSCC watches it on the live map and finds it in the reports.
3. A complaint becomes an enforcement case.
4. An SOS reaches the control room.
5. All tests are green.
6. The Android release APK and the iOS build are made; the store texts and the privacy notice are ready.
