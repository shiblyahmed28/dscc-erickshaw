# RD1.1 ★ — Ride core: models, settings, tariff and fare quotes, homepage fare box

> Ride phase RD1 (server and web, `master`) · Model: **Opus 5.5** · Review: ★ independent check · Depends on: X12 (pages in all three UI styles), X14, X16, X17, and the driving licence and registration modules. Spec: `rideapp/docs/RIDE_SPEC.md` (read all of it once; this sub-phase builds §4, §7.3, §8, §9 and the homepage box from §1).

## Read first
- `rideapp/docs/RIDE_SPEC.md`
- `CONTEXT_CLAUDE.md`, `AGENTS.md`, `STATUS.md`, `TODO.md`
- `backend/apps/core/settings_registry.py` (how to add a settings module)
- `backend/apps/iam/registry.py` and `role_matrix.py` (how to add permissions and menu items)
- `backend/apps/geo/` (zones, PostGIS)
- `backend/apps/finance/` (money helpers, rounding)
- the homepage code (X10.8, if built) and `frontend/src/features/` structure

## In
1. **Django app `apps.ride`** with models:
   - `Tariff` (versioned, §4 fields, `effective_from`, `status` DRAFT/APPROVED/RETIRED, `created_by`, `approved_by`);
   - `ServiceArea` (polygon, name bn/en, active);
   - `Place` (landmark: name bn/en, point, zone, active, sort);
   - `Quote` (inputs, tariff version, distance, duration, `approximate`, breakdown JSON, fare, `expires_at`, `created_for` account or anonymous).

   Write the migrations. Money is `Decimal(10,2)`.
2. **Settings module "Ride"** in Master Settings with every `RIDE_*` setting from spec §8: types, defaults, bn/en help text, validation, versioning and audit like the others. `RIDE_ENABLED` is off by default.
3. **Permissions** from spec §9 in the role matrix and the menu: Ride → Tariff, Places and areas, Settings. The other Ride menu items come in later sub-phases; register them now but hide them until built.
4. **Fare engine** `ride.fares.quote(pickup, drop, when, party_size, prebook)`: one pure function plus a thin service that stores a `Quote`.
   - Night window across midnight, zone multiplier by pickup zone, rounding up, minimum fare.
   - Refuse with plain messages when outside service areas, when pickup equals drop, or when the distance is below 100 m or above `RIDE_MAX_KM` (add this setting, default 25).
5. **Routing client** `ride.routing.distance(a, b)`:
   - OSRM (`OSRM_URL` env) with a 2 s timeout;
   - on failure, straight line × `RIDE_ROAD_FACTOR` with `approximate=True`;
   - cache by rounded coordinates for 10 minutes in Redis.

   Add an `osrm` service to `docker-compose.yml` under `--profile ride`, with a one-time `make osrm-prepare` that downloads the Bangladesh extract and builds the routing data. Document the disk and RAM it needs.
6. **APIs:**
   - `POST /api/v1/ride/quotes` (ride token; the auth class arrives in RD1.2, so make it pluggable and test with a fake);
   - `GET /api/v1/public/ride/fare` (anonymous, strict throttle, no stored account);
   - `GET /api/v1/ride/places`;
   - `GET /api/v1/ride/reverse`;
   - admin CRUD for tariffs (draft → approve by another user when `RIDE_TARIFF_TWO_PERSON`; an approved version is never edited, only replaced), places and areas.
7. **Web pages** (officer portal, classic style plus whatever X12 styles exist):
   - **Tariff:** list of versions, a draft form with a **live calculator** (pick two places or type km, see the breakdown), approve;
   - **Places and areas:** map with polygons and points, add and edit;
   - **Settings** tab Ride.
8. **Homepage fare box** (when `RIDE_HOMEPAGE_FARE_BOX` and `RIDE_ENABLED`): pick "from" and "to" from the landmark list or on a small map, then show the fare, distance and a line "ডিএসসিসি নির্ধারিত ভাড়া" (fare set by DSCC). Bangla first, works on a phone.
9. **Seed:** a demo tariff (the spec §4 example values), about 30 real Dhaka South landmarks with approximate public coordinates (Sadarghat, Lalbagh Fort, Gulistan, Motijheel, Dhaka Medical College, Ahsan Manzil, Bangladesh Secretariat, Azimpur, Jatrabari …), and a service area = all DSCC zones. Under `--profile demo` only.

## Not in this sub-phase
Accounts, drivers, trips, realtime, the app.

## Tests
- **Fare engine** table tests:
  - base only;
  - over base km;
  - minimum fare;
  - night across midnight (21:59, 22:00, 05:59, 06:00);
  - zone multiplier;
  - pre-book fee;
  - rounding 1/5/10;
  - very long trip refused;
  - pickup = drop refused;
  - outside the area refused.
- **Tariff:**
  - two-person approval;
  - an approved version is immutable;
  - the effective version is chosen by time;
  - a quote stores the version.
- **Routing:** OSRM ok, OSRM timeout falls back with `approximate`, cache hit.
- **APIs:** public fare throttle and anonymity; permissions on every admin endpoint; zone scope.
- **Frontend:** calculator, forms, homepage box (vitest).
- **E2E:** an admin drafts a tariff, a second admin approves it, and the homepage box shows the new fare.

## Verify
`make test-be && make test-fe && make lint && make e2e && make ci`

## Update docs
`docs/BUSINESS_RULES.md` (new "Ride" chapter: fares), `docs/API.md`, `docs/RBAC.md`, `docs/DECISIONS.md` (ADR-RD-04 maps and distance), `STATUS.md`, `TODO.md`, `rideapp/STATUS.md` (server part RD1.1 done).

## Manual test
Turn on `RIDE_ENABLED`, open the homepage, check the fare from Sadarghat to Gulistan, change the tariff, have a second admin approve it, and check again.

Commit: `feat(ride): tariff, fare quotes, settings and homepage fare box`, footer `Refs: RD1.1`.
