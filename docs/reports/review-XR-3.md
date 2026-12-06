# Review XR-3 — X7.1, X7.2, X7.3 (garage and charging licence)

Reviewed 2026-12-07 (Sonnet 5.5): three read-only `subphase-auditor` agents, then every finding
checked in the code before it was acted on. Tests: `apps/garage apps/notify apps/fleet apps/geo
apps/licensing` — 832 passed. ruff, mypy clean on the touched apps.

| Sub-phase | Items | Done | Partial | Missing | Broken | Fixed | Deferred | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| X7.1 | 20 | 17 | 3 | 0 | 0 | 2 (tests) | 3 | PASS WITH FIXES |
| X7.2 | 17 | 14 | 3 | 0 | 2 | 2 | 3 | PASS WITH FIXES |
| X7.3 | 15 | 12 | 3 | 0 | 0 | 0 | 5 | PASS |

## Found and fixed
1. **Medium (X7.2) — the vehicle "garage licence ended" flag read the mirror column**
   (`garage.licence_valid_to`), so a suspended or cancelled licence, or one whose dates ended, did not
   flag the vehicles (ADR-X59 point 3: the licence decides). `fleet/selectors.vehicle_queryset` now
   annotates an `Exists` over the live licence; the serializer flags a linked garage with no live
   licence. *Tests:* `test_the_vehicles_of_an_expired_garage_are_flagged` (moved: the mirror alone no
   longer flags; the licence ending does — the old test passed for the wrong reason),
   `test_a_suspended_licence_flags_the_vehicles_of_its_garage`.
2. **Medium (X7.2) — the holder was told twice on expiry** (generic `licence.expired` and
   `garage.licence_expired`). The generic context is silent for GARAGE and CHARGING licences.
   *Test:* `test_the_holder_gets_one_expiry_message_not_two`.
3. **Tests missing (X7.1):** the negative case "charging ticked, charging section absent → refused"
   (`test_a_ticked_charging_point_without_its_charging_section_is_refused`) and "limits per kind"
   (`test_a_garage_only_application_leaves_the_charging_limit_free`).

## Checked and found sound
Fee-first `GAR_APP` (no literal amount), at-least-one tick, per-kind NID counters, one invoice with
`GAR_LIC`/`CHG_LIC` lines, atomic issue (`test_the_issue_is_atomic`), fee-stands check, licence
validity from settings, place created only through the licence (`by_licence=True`), renewal moves the
place, picker uses a licence `Exists` (suspended / expired tests change only the licence), capacity
block, neutral citizen refusal, `GARAGE_CREATION_RETIRED` at view and service, no garage route in the UI,
`geo.0010` adoption idempotent and reversible (the audit called its test empty: it does migrate back to
0009 and forward again, which runs the reverse; it asserts nothing, kept as is).

## Deferred (TODO Follow-ups)
- **Decision for the human:** `POST /geo/charging-points/` and parking areas can still be made by hand,
  with hand-typed `licence_no` (ADR-X59 keeps it, pinned by a test; REVISION_X §8.4 could be read to
  forbid it). Not changed.
- X7.1: Rule 11(7) — `has_electricity_connection` may be false and a charging application still submits;
  the conditional meter/provider check in `_charging` is dead code (the serializer already requires both).
  `MAX_CHARGERS` (100) and the capacity cap (10,000) are code constants.
- X7.1: creation takes a place of both limit kinds until the ticks are known (documented, tested).
- X7.2: `_assert_fee_stands` passes when no invoice line exists; no lock-order test; premises coordinates
  failing only at issue time; `renewal._write_charging_valid_to` finds the garage by number with `.first()`.
- X7.3: N+1 queries in `garages_geojson`, `_licence_props` and the garage serializer's `licence_status`;
  `live_licence` may pick a SUSPENDED row over a newer ACTIVE one while the picker's `Exists` disagrees;
  charging-point layer has no `free_places`/`licence_status` chip; the picker keeps the mirror
  `licence_valid_to` as an extra AND; reverse of `geo.0010` leaves the demo owner and the number sequence.
