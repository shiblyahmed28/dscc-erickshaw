# STATUS.md — where the project stands

Rewritten 2026-12-24, updated 2026-12-26. Earlier detail (completed sub-phases, session log, decisions): [`docs/archive/STATUS-until-2026-12-24.md`](docs/archive/STATUS-until-2026-12-24.md). What is left: [`TODO.md`](TODO.md).

## Now

| | |
| --- | --- |
| Current phase | None open. Revision X (X0–X9) 38/38; X10, X12, X13, X14, X16, X17, X18 and X10.8 done |
| SMS provider | CloudXino (ADR-X121); live check done by the human (confirmed 2026-12-25) |
| Last work | 2026-12-26: the mobile app is built and its phases M3 to M7 are audited (`mobileapp/docs/audits/`); RD1.1 (ride tariff and fares) and RD1.2 (phone sign-in, riders, driver onboarding) are built and reviewed; RD1.3 (trips, realtime) is built, its review waits; the walk of the web workflows and of the app found B-062 to B-162, all fixed |
| Next | DSCC Ride, server part: check RD1.3 (full backend suite, ★ review), then RD1.4 and RD1.5 (`TODO.md`, task list of the human) |
| Git | one branch, `master`; everything is committed and pushed |
| `make ci` | its stages, run apart on the QA stack on 2026-12-26 for RD1.2: backend 5720 passed, 36 skipped, 94 %; frontend 1297, build, lint, hygiene; `ride-tariff` and `ride-drivers` in the browser. In one run: 2026-12-25 |
| Browser suite | 2026-12-26 on this code: 124 tests; 111 passed at once, 13 failed from one cause (B-157) and passed after the fix |
| Demo server | `https://spectrumbd.net/erickshaw/` runs an older commit |
| Left out | X15. RD1 and RD2 are back on the list since 2026-12-26. Everything on the live server is parked by the human |

## Next to-do (top 3, from TODO.md)

1. DSCC Ride: the full backend suite (`make qa-run T=test-be`) and the ★ review of RD1.3, then RD1.4 (`docs/prompts/RD1.4*.md`) and RD1.5; close and audit the phase without asking.
2. The due items of `TODO.md` that need no live server.
3. The ride app RD2.1 to RD2.6 (`rideapp/`).

## In progress

RD1.3 (trips, search for a driver, bookings, web socket) is built and committed; the human stopped the session. **Not run on it:** the full backend suite, the frontend suite, the browser specs, the ★ review. Run and green: `apps/ride`, `apps/iam`, `apps/core/tests`, lint, types, `make ride-sim`, `make ride-load`. Nothing is known to be red.

- **Watch:** one browser spec hung once because the browser's requests to the development server stalled (cause found on 2026-12-25: the browser shared the computer's network, and any container that starts or stops makes Chrome drop its requests, `ERR_NETWORK_CHANGED`; it now has its own network, `infra/e2e/forward.mjs`). Never edit a file while a browser run is on: the development server reloads.
- 58 role grants left open on `e2e.officer@dscc.local` by aborted runs of 11–12 December were closed (the human agreed): only `dscc_admin` is open. After an aborted run, close what it left.
- The browser specs expect the classic look: run a single one with `make e2e-style STYLE=classic FULL=1 SPECS=e2e/<name>.spec.ts`.

## Temporary setting to change later

**Before go-live (ADR-X93):** the System setting **Demo: inspections on any date** (`DEMO_ANY_INSPECTION_DATE`) is ON in the dev database.

## Phases

| Phase | Status | Tag |
| --- | --- | --- |
| X0 Housekeeping and shared memory | done, audited (pass with deferred items); `/catchup` from both accounts not shown | `phase-X0`, `phase-X0-audited` |
| X1 Stabilise | **done, audited** (5/5; manual tests pending) | `phase-X1`, `phase-X1-audited`, `phase-W-closed` |
| X2 Agreed changes and foundations | **done, audited** (pass with deferred items; 6/6; manual tests pending) | `phase-X2`, `phase-X2-audited` |
| X3 Shared licensing engine | **done, audited** (pass with deferred items; 5/5; manual tests pending) | `phase-X3`, `phase-X3-audited` |
| X4 Traffic enforcement | **done, audited** (pass with deferred items; 2/2; manual tests pending) | `phase-X4`, `phase-X4-audited` |
| X5 Manufacturer licence and model approval | **done, audited, reviewed (XR-1, Sonnet)** (pass with deferred items; 5/5; 4 bugs and 1 gap fixed; manual tests pending) | `phase-X5`, `phase-X5-audited` |
| X6 Driving licence | **done (3/3), audited, reviewed (XR-2, 2026-12-07, Opus 5.5; X6.1 ★ independent review done)** — tag `phase-X6-audited` | X6.1 (the learner permit), X6.2 (the exam), X6.3 (the issue and the lifecycle) |
| X7 Garage and charging licence | **done (3/3), audited, reviewed (XR-3, Sonnet)** — 30 findings reported, 20 accepted, **all fixed**, nothing deferred; the report is `docs/reports/audit-phase-X7.md` | `phase-X7`, `phase-X7-audited` |
| X8 Reports and notifications | **done (2/2), audited and reviewed** (XR-4, 2026-12-07; tags `phase-X8`, `phase-X8-audited`; X8.2 ★ independent review done) | X8.1 (the thirteen reports, the filters, the exports and the screen), X8.2 (the real SMS gateway, the OTP at registration and the text next to every e-mail) |
| X9 Final check and documents | **done (4/4: X9.1, X9.3, X9.4, X9.2)** — tags `phase-X9`, `revision-X`; audited 2026-12-08 (`phase-X9-audited`) | exit check 2026-12-08: `make ci` green (backend 3540 passed, coverage 93.57 %, frontend 831), `make e2e` 69 passed twice |
| X10 Hardening, demo data, deployment | **done, audited** — closed 2026-12-24 (the live SMS checks of X10.7 left out) | `phase-X10`, `phase-X10-audited` |
| X14 Assistant limits (1) ★ | **done (1/1)** — closed 2026-12-13, tag `phase-X14`; independent ★ review and `/audit-phase X14` owed | `docs/prompts/X14-assistant-scope.md` |
| X12 Three UI styles and the Appearance editor (7; X12.2 and X12.5 ★) | **7/7 done, audited** — closed 2026-12-13, tag `phase-X12`; audited 2026-12-13, tag `phase-X12-audited` (`docs/reports/audit-phase-X12.md`) | `docs/prompts/X12-ui-three-styles.md` |
| X13 Smart plates and chassis chips (5; X13.1 and X13.2 ★) | **5/5 done, audited** — closed 2026-12-13, tags `phase-X13`, `phase-X13-audited`; built with the simulator, no real chip tested | `docs/prompts/X13-secure-plates-and-chassis-chips.md` |
| X10.8 (optional) | **done 2026-12-13** — homepage redesign and Homepage management (ADR-X119) | `docs/prompts/X10.8-homepage-redesign.md` |
| X15 Local AI for officers (optional, 3; X15.2 ★) | **not started** — needs X14 | `docs/prompts/X15-local-ai-officer-assistant.md` |
| X11 Final review (optional, F0–F6) | **done** 2026-12-25, tag `final-reviewed`; I-01…I-72 fixed. Open: the review of X16 and X17 (I-09), and two steps not walked by hand (the company's own sign-in, approving a second new model; browser tests cover both) | `docs/prompts/X11-final-review.md` |
| **Mobile app (Phase M, citizens and officers)** | **in progress (14/17 built, M0–M2 audited; M5.1 in progress)** — M0–M7; built with Claude Code only; own memory in `mobileapp/STATUS.md` and `mobileapp/TODO.md`; on `master`, one session at a time, taking turns with the web track | `/m-audit M<n>` per phase; order in `docs/prompts/NEXT_ORDER.md` |

Earlier phases (0–5, R0–R5, W0–W8, W11): see the archive. Tags `phase-0`…`phase-3`, `phase-R2`…`phase-R5`, `phase-W1`…`phase-W7(-audited)`, `phase-W8-audited`, `pre-X`.

## Blockers / waiting on DSCC or the human

See `TODO.md` §2 and §4.

## Session log (last 10)

| Date | Sub-phase | What happened |
| --- | --- | --- |
| 2026-12-26 | RD1.3 | trips, search for a driver, bookings, web socket service `ride-rt`; full suite and review still to do |
| 2026-12-26 | RD1.2 | phone sign-in, riders, driver onboarding with the owner's code; three high review findings fixed; B-162 |
| 2026-12-26 | Mobile M3–M7 audits, RD1.1 | mobile app closed and audited (`ddac67b6`); ride tariff, fares, settings and homepage fare box built, reviewed and fixed; B-161 |
| 2026-12-25 | X11 (end), M2.1, M2.2 | DSCC's area list and the first-day test (`4244064`); first full browser runs read and fixed; the tests' own network; M2.1 closed, app side of M2.2 built; all documents brought up to date |
| 2026-12-25 | SMS, open items | CloudXino replaces sendmysms (`93bc682`), live check by the human; open items of `TODO.md` §3 (`3a7dce2`) |
| 2026-12-25 | X11 (part) | code fixes I-01…I-64 with tests; workflows 1–14, 16 and 17 walked in Chrome; the red backend test found and fixed; all gate stages green |
| 2026-12-24 | Documents | `TODO.md` and `STATUS.md` rewritten, old copies archived, obsolete markdown files removed |
| 2026-12-24 | Browser walk | menus by role, documents, waiver and licence list; fixed the auditor link, two document texts, stale vehicle page |
| 2026-12-24 | X10 closed | X10.1 review and phase audit fixed; tags `phase-X10`, `phase-X10-audited` |
| 2026-12-24 | Backlog fixes 1–3 | six decisions (ADR-X120) and the gap batches |
| 2026-12-23 | X18 | full system test finished; `docs/test/REPORT.md` |
