# RD1.3 ★ — Dispatch, trips, pre-booking and realtime

> Ride phase RD1 · Model: **Opus 5.5** · Review: ★ independent check (concurrency) · Depends on: RD1.2. Spec: §5, §7.1, §7.2, §10.

## Read first
- `rideapp/docs/RIDE_SPEC.md` §5 and §7
- the Celery setup and beat schedule
- `docker-compose.yml`, the nginx config and `infra/vm/nginx-spectrumbd.conf`
- the existing state-machine pattern (`apps/workflow` transition function)

## In
1. **Models:**
   - `Trip` (rider, driver, vehicle, quote, party size, pickup/drop points and labels, scheduled_for, state, pin hash, times for each state, fare quoted/waiting/final, cancel reason and by, payment method, collected_at);
   - `TripEvent` (history);
   - `TripOffer` (trip, driver, sent_at, expires_at, answer);
   - `TripPoint` (breadcrumb, retention job).
2. **State machine:** one function with the allowed-transition table from spec §5.1, writing history. A test enumerates every pair: allowed or refused.
3. **Locations:** driver online/offline and location (REST and WebSocket) → Redis GEO per service area with a TTL. Busy and free sets. Refuse locations outside the area, with accuracy > 100 m, or that jump faster than 60 km/h (log these, do not move the driver).
4. **Dispatch (request now)** as spec §5.2:
   - a Celery task or an asyncio loop in `ride-rt` (choose one, write an ADR);
   - parallel offers, the first accept wins with a row lock plus a Redis lock, widening, timeout → NO_DRIVER;
   - only drivers passing the RD1.2 re-check;
   - one active trip per driver and per rider.
5. **Pre-booking** as spec §5.3: create, claim/release by a driver (overlap rule), a beat job that dispatches at T − N minutes, reminders, late-drop recording.
6. **Pickup, start and end** as spec §5.4: arrived within 150 m, PIN (4 digits, hashed, 5 attempts), waiting fee, end, collected → COMPLETED, receipt. Cancellation rules as spec §5.5, plus DSCC cancel.
7. **Realtime service `ride-rt`:**
   - Django Channels + uvicorn, Redis channel layer, JWT auth from RD1.2;
   - groups per driver, per rider and per trip;
   - messages as spec §7.1;
   - heartbeats; reconnect with resume (the client sends the last event id, and the server replays the current trip state).

   Add it to compose (`ride-rt`, also in the production compose). In nginx, `location ^~ /erickshaw/ride/ws/` with `proxy_http_version 1.1`, the `Upgrade`/`Connection` headers and a long read timeout. Update `infra/vm/nginx-spectrumbd.conf` and `docs/DEPLOY_VM_GUIDE.md`.
8. **REST fallback** endpoints for every message: polling for offers and the trip, posting location.
9. **Push (optional):**
   - an `apps.ride.push` sender using FCM HTTP v1 with a service-account JSON from env (`FCM_CREDENTIALS_FILE`, `FCM_ENABLED`);
   - a no-op when disabled;
   - sent for a new offer, a pre-booking reminder, and a trip update while no socket is connected.
10. **Retention job:** delete `TripPoint` older than `RIDE_ROUTE_RETENTION_DAYS`; anonymise deleted accounts.

## Not in this sub-phase
Safety features, ratings, complaints and the monitoring web (RD1.4–RD1.5); the app.

## Tests
- **State machine:** every pair.
- **Dispatch:**
  - nearest first;
  - seats filter;
  - re-check filter;
  - parallel offers;
  - **two drivers accepting at the same moment → exactly one wins** (a real concurrency test with threads and a transactional DB);
  - widening;
  - timeout;
  - a declined driver is not re-offered.
- **Pre-booking:**
  - min/max window;
  - claim overlap;
  - dispatch at T − N;
  - an unclaimed booking dispatches;
  - a late drop goes back to dispatch;
  - reminders.
- **PIN:** right, wrong, lockout. **Arrived:** distance rule. **Waiting fee.** **Cancellation** fee rules.
- **Location filter:** accuracy, speed jump, outside the area.
- **WebSocket** (Channels test communicator): auth required, wrong audience refused, the offer flow end to end, reconnect replay.
- **Push:** called when no socket, no-op when disabled.
- **Load sanity:** 2,000 simulated drivers sending locations every 5 s for 2 minutes on the dev machine, with p95 location handling under 50 ms (a `make ride-load` script using asyncio clients; the result goes in the docs).

## Verify
`make test-be && make lint && make ci` plus `make ride-load` (paste the summary).

## Update docs
`docs/ARCHITECTURE.md` (the ride-rt service and Redis GEO), `docs/DECISIONS.md` (ADR-RD-02 realtime, ADR-RD-03 push, the dispatch-loop choice), `docs/API.md` (REST and WebSocket messages), `docs/DEPLOY_VM_GUIDE.md` (ride-rt, OSRM, nginx WebSocket), `STATUS.md`, `TODO.md`.

## Manual test
With two terminals running the included `scripts/ride_sim.py` (one rider, three drivers), watch a trip go from request to completed. Kill one driver mid-offer and watch the offer pass to another.

Commit: `feat(ride): dispatch, trips, pre-booking and realtime service`, footer `Refs: RD1.3`.
