# Order of the remaining work (12 December, after X12.6)

> **History since 2026-12-25.** Track A is done except X11 (at its end), X15 and RD1 (left out). The human put the mobile app (Track M) back on the list: M2.1 is closed, M2.2 in progress. The live position is in `STATUS.md`, `TODO.md` and `mobileapp/STATUS.md`.

★ means: after the sub-phase, `/clear`, then an independent check in a new session.

## Track A — web system (`master`)

### First: finish the earlier pack

| # | Prompt | Model |
| --- | --- | --- |
| 1 | X12.7 (last X12 sub-phase), then `/phase-done X12` and `/audit-phase X12` | Sonnet; Opus for the audit |
| 2 | X13.1 – X13.5 smart plates and chassis chips ★, then `/audit-phase X13` | Opus |
| 3 | X14 assistant limits ★ | Opus |

If X10 is not closed yet (X10.7, X10.1 ★ review, `/phase-done X10`, `/audit-phase X10`), do that before X13.

### Then: the new pack (12 December)

| # | Prompt | Model | Notes |
| --- | --- | --- | --- |
| 4 | **X17** owner photo on the card (bug fix) ★ | Sonnet | small; do it first so the next demo shows photos |
| 5 | **X16** chassis protection switches ★ | Opus | X13 is built by now, so the chip check becomes one of the switches (`CHASSIS_PROTECT_CHIP`); the prompt covers this |
| 6 | Deploy to the VM and run the manual tests of X12 – X17 | — | DSCC sees the current system |
| 7 | **RD1.1 – RD1.5** ride server and officer web pages (★ on 1.1 – 1.3), then `/audit-phase RD1` | Opus 1.1 – 1.3, Sonnet 1.4 – 1.5 | the pages must work in all three UI styles from X12 |
| 8 | X10.8 homepage redesign (optional) | Sonnet | may add the ride fare box to the new homepage |
| 9 | X15 local AI for officers (optional) ★ | Opus | |
| 10 | X11 final review, **last**; add F3 workflows 19 – 21 (chassis switches, card photo, ride trip end to end) | Opus | |

## Track M — citizen and officer app (`mobileapp/`)

Unchanged: M2.1 gate → M2.2 → M3.1 – M3.3 → M4.1 – M4.3 → M5.1 → M6.1 → M7.1. M7.1 (NFC plate and chip) can start once X13 is done. The hire feature is not in this app.

## Track R — DSCC Ride app (`rideapp/`, can be the second account)

Starts after step 7 has reached RD1.2: RD2.1 needs RD1.2, RD2.2 needs RD1.3, and RD2.5 needs RD1.4.

Order: RD2.1 → RD2.2 → RD2.3 → RD2.4 ★ (Opus) → RD2.5 → RD2.6 → `/r-audit RD2`.

If two accounts work at the same time, give Track R its own worktree branch `rideapp` and merge as in `MB-mobileapp-branch.md`.
