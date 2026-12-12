# RD1.5 — DSCC monitoring: live map, trips, SOS, reports

> Ride phase RD1 · Model: **Sonnet 5.5** · Review: independent check, then `/audit-phase RD1` · Depends on: RD1.4. Spec: §11.2, §9.

## Read first
- `rideapp/docs/RIDE_SPEC.md` §11.2
- the existing map page (Leaflet) and reports framework
- the X12 style rules if built (pages must work in every style)

## In
1. **Live map** (`ride.monitor`):
   - online free drivers, busy drivers, trips in progress (pickup → driver → drop), pre-bookings starting soon;
   - zone filter; counts in the header;
   - updates over a staff WebSocket group, or polling every 5 s as a fallback;
   - **SOS alerts:** a red banner with sound, the list on the side, acknowledge / close with notes, a click centres the map.
2. **Trips:** list (filters: date, zone, state, driver, vehicle, rider mobile in a POST search); the detail page has the route polyline, the timeline, the fare breakdown with the tariff version, ratings, complaints, and DSCC cancel.
3. **Drivers and riders pages** from RD1.2, now with trip history, rating, complaints and acceptance figures.
4. **Reports** in the reports framework, exportable to Excel and PDF:
   - trips per day and per zone;
   - completion, rider-cancel, driver-cancel and no-driver rates;
   - average and 90th-percentile pickup time;
   - fares total and average;
   - pre-booking reliability;
   - top and low-rated drivers;
   - complaints by category;
   - SOS count and time to acknowledge.
5. **Dashboard tiles:** "online drivers", "trips today" and "open SOS" on the officer dashboard for users with ride permissions.
6. **Announcement and minimum version:** a settings page with a preview of the in-app banner (`RIDE_ANNOUNCEMENT_*`, `RIDE_APP_MIN_VERSION`).

## Tests
- Permissions and zones on every page and endpoint.
- Live updates with the fake socket; the SOS sound plays only once per alert; acknowledge is audited.
- Report figures against a fixed seeded data set (exact numbers).
- Pages render in every UI style that exists; no horizontal overflow at 1280 px.
- **E2E:**
  - a seeded trip appears on the live map and in the trip list;
  - an SOS banner appears and is acknowledged;
  - a report exports.

## Verify
`make test-be && make test-fe && make lint && make e2e && make ci`

## Update docs
`MANUALS.md` (the Ride monitoring section), the Bangla user manual's officer part (one page), `STATUS.md`, `TODO.md`. Then run `/audit-phase RD1`.

Commit: `feat(ride): live monitoring, trips, SOS handling and reports`, footer `Refs: RD1.5`.
