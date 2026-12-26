# DSCC Ride — TODO

Legend: `[ ]` not started · `[~]` in progress · `[x]` done. For each, write "Built by: <model>", "Checked by: <model or –>", "Manual test: waiting/passed".

## RD1 — server and web (master)
- [x] RD1.1 ★ Ride core: tariff, quotes, settings, homepage fare box — Built by: Opus 5.6 · Checked by: phase-reviewer (pass with fixes, all medium fixed) · Manual test: waiting
  - Gaps: no unit test for the homepage box (browser test only); road data not downloaded, distances are estimates until `make osrm-prepare`
  - For RD1.2/RD1.3: a clean-up job for `ride_quote` (it keeps start and end points), also at account deletion (spec §12)
  - To confirm with DSCC: one person with `ride.tariff.edit` may put aside a version that two people approved but that has not started; somebody who edited a draft before the last editor may approve it
  - A service area drawn or imported from ward outlines must not leave out the roads between them (the demo area closes these gaps)
  - Input guards kept in code (ADR-RD-05): multipliers 0.5 to 5, 250 m for "near a landmark"
- [x] RD1.2 ★ Phone sign-in, riders, driver onboarding with the owner's code — Built by: Opus 5.6 · Checked by: phase-reviewer (pass with fixes, 3 high and 4 medium fixed, 1 kept by ADR-RD-01) · Manual test: waiting
  - Gaps: no "stolen" record in the system, so only a held chassis is refused; the owner's text `RIDE STOP <registration>` needs a gateway that receives texts
  - To confirm with DSCC: the words of the texts to owners and drivers; whether an officer of any zone of a driver may suspend them (built so)
  - Manual test: sign in and join on a phone when RD2.1 and RD2.3 exist; the owner's text on a real phone
- [x] RD1.3 ★ Dispatch, trips, pre-booking, realtime — Built by: Opus 5.6 · Checked by: **waiting** (independent review and the full backend suite were not run: the human stopped the session) · Manual test: `make ride-sim` ok
  - [ ] First thing next session: the full backend suite, then the ★ review (`phase-reviewer`), then fixes
  - [ ] `RIDE_FARE_FIXED_AT_REQUEST` = off has no effect: build it or remove the setting (RD1.5)
  - [ ] Push was tested only against a stand-in: it needs the human's Firebase project
  - [ ] No officer page for trips yet: `POST /ride/admin/trips/{id}/cancel/` is there, the pages are RD1.5
- [ ] RD1.4 Safety, ratings, complaints, enforcement link — Built by: – · Checked by: –
- [ ] RD1.5 Live monitoring, trips, SOS, reports — Built by: – · Checked by: –
- [ ] RD1 audit (`/audit-phase RD1`)

## RD2 — app (rideapp/)
- [ ] RD2.1 Scaffold, flavors, theme, languages, phone sign-in, role choice — Depends on RD1.2
- [ ] RD2.2 Rider: map, fare, hire, pre-book, track, PIN, finish, rate — Depends on RD1.3, RD2.1
- [ ] RD2.3 Driver onboarding: licence, vehicle, owner's code, status — Depends on RD1.2, RD2.1
- [ ] RD2.4 ★ Driver: online, offers, pickup, PIN start, end, collect, pre-bookings, earnings — Depends on RD1.3, RD2.3
- [ ] RD2.5 SOS, share, emergency contacts, push, background location, reconnect — Depends on RD1.4, RD2.4
- [ ] RD2.6 Accessibility, low-end phones, store texts, privacy notice, release builds, field test — Depends on all
- [ ] RD2 audit (`/r-audit RD2`)

## Gaps, bugs, follow-ups
(none yet)
