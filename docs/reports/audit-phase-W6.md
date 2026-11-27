# Audit of Phase W6 (Police fitness) — 2026-11-27

**Result: PASS WITH DEFERRED ITEMS.** W6.1, W6.2 and W6.3 were checked item by item by three independent read-only `subphase-auditor` runs (no tests run by the auditors: two pytest sessions on one test database collide). Every build item exists and is tested. The audit found 14 real defects and 9 smaller points; every real defect is fixed with a regression test.

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred | Result |
| --- | --- | --- | --- | --- | --- | --- |
| W6.1 Police divisions, routing, slots, booking | 20 | no e2e spec; manual tests W6.1-1…5 pending | 5 real: (B1) the day-reminder prefilter compared a UTC date with a Dhaka date, so a booking at 00:00–06:00 Dhaka was reminded late; (B2) a citizen could book again while the inspection was started but not completed; (B3) police could confirm a booking whose held slot had begun; (B4) a place of another division could be edited or added by a division-scoped administrator; (B5) two slot publishers at once gave a 500 | all five | ward map to be confirmed by the police; seeded places are placeholders; `BookingView.get` still routes (writes the division, audited); lock order of `confirm` differs from `request_booking` (no reachable deadlock) | PASS |
| W6.2 Inspection, countersign, Form-4 | 22 | citizen has no Form-4 button; no e2e spec; battery vs manufacturer needs a chassis-master field (W7) | 5 real: (B1) the inspection screen blocked recording a FAIL until the three ticks were set (the server asks for them only for a PASS), so a chassis mismatch could not be failed; (B2) `start_inspection` / the `reinspect` shortcut ran while the application was `FITNESS_FAILED` and never reopened the chain, and the whole fail → re-book → confirm → reopen path had no test; (B3) a PDF failure in the countersign aborted it; (B4) the NID check status showed the raw code; (B5) unknown verification key gave a generic error | B1–B4 (B5 left: generic `validation` code, harmless) | the Form-4 side-by-side check with the Gazette (manual W6.2-3); checks on `page.fitness` scope for verification/complete/countersign actions (division rule is enforced separately; low) | PASS |
| W6.3 Fitness renewal, dashboard, map | 21 | KPIs count renewals as applications; the map pins garages; no e2e spec; manual tests W6.3-1…6 pending | 4 real: (B1) after an early renewal the old certificate still sent renewal reminders and later the "expired" message; (B2) a vehicle whose only certificate was revoked could not renew (`FITNESS_RENEWAL_NO_CERTIFICATE`); (B3) a renewal whose countersign was refused could never be closed (the owner could not withdraw, a new renewal was blocked); (B4) hard-coded colours on the police map | all four | `legal_to_operate` in the citizen API means "fitness valid" only (ignores suspension or an overdue cycle); dashboard totals with an ALL scope include inspections without an application; reminder check-then-send has no lock (single beat) | PASS |

## Verification
- Baseline at the start of the audit: the Phase W6 close run at `8b0685c` — backend **1890 passed**, 4 skipped, coverage **94.20 %**; frontend **612 passed**; lint, hygiene, migrations check and build green.
- Final `make ci` after the fixes: **all gates passed** — backend **1899 passed**, 4 skipped, coverage **94.28 %**; frontend **613 passed**; lint (ruff, mypy, eslint, tsc, prettier), hygiene, migrations check and the production build green.
- Tests before → after: backend 1890 → 1899 (+9 in `police/tests/test_w6_audit.py`; the "no certificate" test became "a revoked-only vehicle can renew"); frontend 612 → 613 (a FAIL can be recorded without the ticks).
- `make e2e`: **not run** (no specs exist for booking, inspection, renewal, dashboard or map).

## Fixed in the audit
- **W6.1** (`police/selectors.py`, `services.py`, `views.py`): reminder window in local time; no second booking during an inspection; `SLOT_PAST` on confirm; place writes scoped by `division.manage`; slot publishing survives a concurrent publisher.
- **W6.2** (`compliance/services.py`, `InspectionPage.tsx`, `InspectionContextPanel.tsx`): the three ticks gate only a PASS in the UI; a new inspection of an application in `FITNESS_FAILED` needs the confirmed new booking (`REINSPECTION_BOOKING_REQUIRED`); the whole re-inspection path is tested end to end; a Form-4 PDF failure never undoes the countersign; NID check status translated.
- **W6.3** (`compliance/jobs.py`, `workflow/renewals.py`, `citizen/services.py`, `FleetMapPage.tsx`): superseded certificates stay quiet; revoked-only vehicles can renew; a renewal whose countersign was refused can be withdrawn (`can_withdraw`); map colours come from the theme variables.
- Docs: ADR-W-028/029/030 addendum, BUSINESS_RULES, API (error list), this report.

## Deferred (needs you, DSCC or a later sub-phase)
- DSCC/police: confirm the ward → division map and the real inspection places (address and position); decide whether an early renewal carries over the days left on the old certificate; check the Form-4 layout against Schedule IV.
- Later: battery comparison (needs a chassis-master field, W7); violation history and cases (W10); citizen Form-4 button; renewal vs application split in KPIs (W11.1); e2e specs for the whole phase.
- You: manual tests W6.1-1…5, W6.2-1…5, W6.3-1…6 and S3 (TODO.md section C), `make e2e`.

## Remaining risks
- `legal_to_operate` in the citizen vehicle API is a fitness-only flag; use `status_word` for the full eligibility.
- The reminder job is check-then-send: one beat process is assumed.
- A counter renewal needs `page.vehicles` and `application.create_counter`, held only by administrators.
- `BookingView.get` (citizen) writes the routed division on first read (audited).
