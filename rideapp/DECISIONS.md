# DSCC Ride — decisions

The server-wide ADRs (ADR-RD-01 sign-in, ADR-RD-02 realtime, ADR-RD-03 push, ADR-RD-04 maps) live in `docs/DECISIONS.md`. App-only decisions go here, as: number, date, decision, reason, alternatives.

- 2026-12-26 (RD1.3): the web socket takes the token in a header or the first message, not as `?token=`; no Redis lock beside the row lock; the simulator is `make ride-sim`, not `scripts/ride_sim.py`. Reasons: ADR-RD-02.
