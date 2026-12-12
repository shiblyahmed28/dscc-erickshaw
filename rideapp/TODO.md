# DSCC Ride — TODO

Legend: `[ ]` not started · `[~]` in progress · `[x]` done. For each, write "Built by: <model>", "Checked by: <model or –>", "Manual test: waiting/passed".

## RD1 — server and web (master)
- [ ] RD1.1 ★ Ride core: tariff, quotes, settings, homepage fare box — Built by: – · Checked by: –
- [ ] RD1.2 ★ Phone sign-in, riders, driver onboarding with the owner's code — Built by: – · Checked by: –
- [ ] RD1.3 ★ Dispatch, trips, pre-booking, realtime — Built by: – · Checked by: –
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
