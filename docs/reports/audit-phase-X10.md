# Audit of Phase X10 (2026-12-24)

Method: the ★ review of X10.1 (`phase-reviewer`) and one read-only `subphase-auditor` each for X10.2–X10.6, all on the code as it stood at `257f087`; findings acted on in `e706224`. X10.7 is deferred by the human's decision of 2026-12-24 (the live SMS checks stay owed) and was not audited. The optional X10.8 was built and is not part of this pass. No deploy was made (the human's decision).

## Result per sub-phase

| Sub-phase | Findings | Fixed | Left |
| --- | --- | --- | --- |
| X10.1 | 2 medium, 7 low, 1 older (super admin) | both medium, the older one, L1, L3 | L2, L4, L5, L6, L7 |
| X10.2 | 5 low | the port settings' help text | mobile default ports, dev CORS for a LAN address, nidmock admin pages in English, `smoke-p0.1.sh` stale check, the port guard's pattern |
| X10.3 | 6 prompt items, 8 follow-ups | QR citizen link; garage assignment outside the officer's zone | see "Left" below |
| X10.4 | 1 broken, 4 medium or low code, 4 low | demo purge, demo texts, `DEMO_KEEP_PASSWORDS` check, lost CHANGELOG heading | re-seed after reset, interrupted-run resume, pending-application and renewal coverage of the demo set, one weak test |
| X10.5 | 1 medium, 3 low | application numbers, amounts, phone digits | officer answers name `MANUALS.md` without a link |
| X10.6 | 3 high, 8 medium or low-medium, 8 low | rollback rebuild, upgrade permission grants, old release tag, zip packing `admin_credentials.md`, Caddy loop, stale SpectrumBD rows, `/opt/dscc` note | see "Left" below |

## Left (recorded in `TODO.md`)

- **X10.3:** no browser test pays every stage from the application screen; the manufacturer → sale code → citizen registration chain is not one test; the specs need `COUNTERSIGN_SAME_OFFICER_ALLOWED` set by hand on a fresh seed; `REJECT_MIN_CHARS` and the sale-code length are constants; the chassis claim token never expires; a garage link ended on its start day keeps no dates; hub counts can go stale; a failed access query shows the dashboard shell.
- **Rule question:** the vehicle page can link a garage of another zone (only for a user who may reach both zones) without moving the vehicle's operating zone, against Rule 9(2). Deciding between refusing it and moving the zone is the human's.
- **X10.6:** the boot unit assumes `/opt/dscc-erickshaw`; `make-env.sh` leaves the default seeded administrators (intended, ADR); no full nginx server block for a new server; the rehearsal did not run the guide's commands; no `dscc` user; mobile clients and mobile health check missing from the guide; four variables missing from `.env.prod.example`; tag-key volume not in Compose; `package.sh` keeps `dist/`; two sections numbered 20 in `DEPLOY.md`.

## Checks

| Check | Result |
| --- | --- |
| `make ci` at `e706224` | green: backend 5247 passed, 31 skipped, coverage 93.93 %; frontend 1158 |
| `make e2e-style STYLE=classic FULL=1` at `e706224` | 111 passed, 2 failed (a wrong button name in a test added today; a look-switching test that cannot pass in a full-style run, where switching is off) |
| The two specs after `31458cf` | `citizen-apply` passed in a classic full-style run; `ui-style` 2 passed with the classic default and switching on. The whole suite was not run again, and not twice in a row |

## Manual tests for the human

The X10.7 live SMS checks; the X10.1–X10.6 manual tests listed in `TODO.md`; on the VM, check that `admin_credentials.md` was not copied to `/opt/dscc`.
