# STATUS.md — where the project stands

Rewritten 2026-12-24. Earlier detail (completed sub-phases, session log, decisions): [`docs/archive/STATUS-until-2026-12-24.md`](docs/archive/STATUS-until-2026-12-24.md). What is left: [`TODO.md`](TODO.md).

## Now

| | |
| --- | --- |
| Current phase | None open. Revision X (X0–X9) 38/38; X10, X12, X13, X14, X16, X17, X18 and X10.8 done |
| Last work | 2026-12-24: gap fixes, X10 closed and audited, browser walk by role, document cleanup |
| Next | **X11** final review (the human switches to Opus) |
| Git | one branch, `master`; recent commits and the `phase-X10` tags are **not pushed** |
| `make ci` | code of `dae8271`: every stage passed, not in one run (backend 5249 passed, 31 skipped, 94 %; frontend 1160 and build in a rerun after timeouts) |
| Browser suite | full classic run on the code of `dae8271` (2026-12-24): 115 passed, 1 skipped, 0 failed |
| Demo server | `https://spectrumbd.net/erickshaw/` runs an older commit |
| Left out | live SMS checks, X15, the rest of the mobile app, RD1 and RD2 |

## Next to-do (top 3, from TODO.md)

1. X11 final review.
2. The human: the X11 decisions (`docs/reports/final-review.md`); deploy and push.
3. Backend suite on one worker.

## In progress

**X11:** F0 (inventory) done 2026-12-24; F1–F6 not started. Resume from `docs/reports/final-review.md`.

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
| X10 Hardening, demo data, deployment | **in progress (6/7: X10.1–X10.6; tags `x10.3-audited`, `x10.6`)** — X10.1 ★ → X10.2 → X10.3 → X10.4 → X10.5 → X10.6 → X10.7; prompts `docs/prompts/X10.*.md` | exit check in `X_PLAYBOOK.md` Part D |
| X14 Assistant limits (1) ★ | **done (1/1)** — closed 2026-12-13, tag `phase-X14`; independent ★ review and `/audit-phase X14` owed | `docs/prompts/X14-assistant-scope.md` |
| X12 Three UI styles and the Appearance editor (7; X12.2 and X12.5 ★) | **7/7 done, audited** — closed 2026-12-13, tag `phase-X12`; audited 2026-12-13, tag `phase-X12-audited` (`docs/reports/audit-phase-X12.md`) | `docs/prompts/X12-ui-three-styles.md` |
| X13 Smart plates and chassis chips (5; X13.1 and X13.2 ★) | **5/5 done, audited** — closed 2026-12-13, tags `phase-X13`, `phase-X13-audited`; built with the simulator, no real chip tested | `docs/prompts/X13-secure-plates-and-chassis-chips.md` |
| X10.8 (optional) | **done 2026-12-13** — homepage redesign and Homepage management (ADR-X119) | `docs/prompts/X10.8-homepage-redesign.md` |
| X15 Local AI for officers (optional, 3; X15.2 ★) | **not started** — needs X14 | `docs/prompts/X15-local-ai-officer-assistant.md` |
| X11 Final review (optional, F0–F6) | **in progress** — F0 done | `docs/prompts/X11-final-review.md` |
| **Mobile app (Phase M, citizens and officers)** | **in progress (7/17 built: M0.1–M1.3 audited, M2.1 built, not closed)** — M0–M7; built with Claude Code only; own memory in `mobileapp/STATUS.md` and `mobileapp/TODO.md`; on `master`, one session at a time, taking turns with the web track | `/m-audit M<n>` per phase; order in `docs/prompts/NEXT_ORDER.md` |

Earlier phases (0–5, R0–R5, W0–W8, W11): see the archive. Tags `phase-0`…`phase-3`, `phase-R2`…`phase-R5`, `phase-W1`…`phase-W7(-audited)`, `phase-W8-audited`, `pre-X`.

## Blockers / waiting on DSCC or the human

See `TODO.md` §2 and §4.

## Session log (last 10)

| Date | Sub-phase | What happened |
| --- | --- | --- |
| 2026-12-24 | Documents | `TODO.md` and `STATUS.md` rewritten, old copies archived, obsolete markdown files removed |
| 2026-12-24 | Browser walk | menus by role, documents, waiver and licence list; fixed the auditor link, two document texts, stale vehicle page |
| 2026-12-24 | X10 closed | X10.1 review and phase audit fixed; tags `phase-X10`, `phase-X10-audited` |
| 2026-12-24 | Backlog fixes 1–3 | six decisions (ADR-X120) and the gap batches |
| 2026-12-23 | X18 | full system test finished; `docs/test/REPORT.md` |
