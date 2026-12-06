# Audit — Phase X3 (Shared licensing engine)

Date: 2026-12-03. Tag audited: `phase-X3` (`19cdfa4`). **Result: PASS WITH DEFERRED ITEMS** (see "Result" at the end).

Method: one read-only `subphase-auditor` per sub-phase (told not to run tests and not to write to the database; five ran side by side). Every high and medium finding was checked in the code before fixing; low findings that are only listed under "Deferred" were mostly not re-checked. The X rules of `REVISION_X.md` §3 were checked too; no masking, neutral-refusal or hard-coded-value breach was reported. The audit ran in the session that closed the phase (not cleared); the auditors started fresh.

## Baseline (reused, not re-run: AGENTS.md §10a rule 2)

Tested commit `a828683`. Since then only `*.md` files changed.
- `make ci`: green; backend 2769 passed / 4 skipped, coverage 93.99 %; frontend 723 passed; build green.
- `make e2e`: 45 of 45.

## Sub-phases

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred (human / DSCC / later phase) | Result |
| --- | --- | --- | --- | --- | --- | --- |
| X3.1 Licence core ★ | 28 | licence profile had no documents section; no signatory on the paid path | 3 medium | both gaps, all 3 medium, 2 low, stale docs | police opening a licence from its QR (X4.1); lows | pass, deferred items |
| X3.2 Licence applications ★ | 24 | WARN flags never stored; no citizen appeal | 1 high, 6 medium (+1 raised from low) | the high, 6 medium, 2 low, stale docs | **citizen appeal for licence applications** — **Fixed in X9.1 H.4 (5)** (ADR-X74); lows | pass, deferred items |
| X3.3 Appointments and checklists ★ | 35 | none in scope | 1 medium | the medium, 3 low | lows | pass |
| X3.4 Committees ★ | 36 | waiting rounds notified nobody | 2 medium | both, 1 low | lows | pass |
| X3.5 Modules | 23 | auditor lost the way to the settings pages | 1 high, 3 medium | the high, 2 medium, stale docs | **settings that sit in the wrong module tab** (medium); lows | pass, deferred items |

## Decisions the human took during the audit (ADR-X36)

1. A **licence signatory** setting (`LICENCE_SIGNATORY_USER`) signs every licence PDF.
2. An approved applicant **may withdraw instead of paying** the licence fee (no deadline job).
3. The auditor reaches the settings pages through a **read-only hub**.
4. **"Select all"** on the Roles page leaves out the rights that change master settings.

## Fixed

| Commit | What |
| --- | --- |
| `5f08f51` X3.1 | licensing roles may scan a licence QR; licence signatory setting; documents section on the licence profile; ward filter for licensing roles; `?expiring=²` was a 500; group label said "Driver licence"; stale ABOUT and inventory lines |
| `6976ca2` X3.2 | **(high)** the renewal of a lapsed licence skipped the per-NID limit (two live driving licences were possible); an overturned appeal skipped it; WARN and hub-unavailable results were discarded; no way out of an unpaid licence fee; citizen notices linked to a page that answers 404; the dashboard and the applications report counted licence applications; a rejected document that had been replaced still blocked verification; no default throttle; missing document type names; stale docs |
| `e341e20` X3.3, X3.4 | a typed limit or pass mark beside a setting was silently ignored; moving a dated visit wiped its place and times; a past start time today was accepted; a PDF passed as a checklist photo; **a committee seat's rights passed the permission ceiling** (an administrator could turn them into city-wide rights); members were not told of an already open round; chair's designation fallback |
| `c0bace2` X3.5 | **(high)** the auditor could no longer navigate to the settings pages; "select all" ticked master-settings rights; the "Unpaid invoices" tile opened the payments page; stale docs |
| `442f44c` X3.2 | type error in the appeal fix, found by `make ci` |

Each fix has a regression test except: the label and document wording, the review-page flag chips, the ward-less lows in docs, the chair designation fallback, the invoice tile and the revenue tab. The new tests were run with the fixes in place; I did not first watch each fail without its fix.

Tests moved to a new rule (not loosened): the list of roles that may scan a QR (now also licence openers), the signatory screen (four selectors), the sample-signature kinds, the settings menu item (shown to `page.settings` holders).

## Deferred

Listed in `TODO.md`, "New from the X3 audit". The two mediums:
- **Citizens cannot appeal a rejected licence application online** (the notice tells them to appeal; only a counter filing works). The rejection letter and the module pages come with X5–X7.
- **Some settings sit in an unexpected module tab** (refund switches and chassis limits under Registration, driving-exam settings under Licensing): the module belongs to the settings group, and moving a setting changes who may change it. **Fixed in X9.1 H.4 (4)** (ADR-X72): the chassis limits moved to the Manufacturer module, the refund switches to the Finance module, and the driving-exam settings had already moved to the driving group in X6.1/X6.2.

Waiting on the human: the manual tests of X3.1–X3.5 (all pending); nothing of this phase was looked at by hand in a browser.

## Remaining risks

- No one test takes a single application through all five parts; no seeded chain has a committee stage (X5.2).
- Licence applications have no operating zone (known, build later).
- Whether a licence that was suspended and then expired should allow a fresh application or a renewal is not decided (question for DSCC, X6).
- On an existing server: `seed_permissions`, `seed_roles --add-missing`, `seed_settings`, then choose the licence signatory in Settings → Signatory. No migration.

## Result

Run after the fixes, on commit `442f44c`:
- `make ci`: green; backend **2795 passed** / 4 skipped (before: 2769), coverage **94.00 %** (before: 93.99 %); frontend **724** (before: 723); build green. The first run failed in type checking (an error in the audit's own appeal fix), fixed in `442f44c`.
- `make e2e`: **45 of 45**.
- Not run: `make nidmock-test` (nothing under `nidmock/` changed).

Exit check (playbook Part D) holds: each of the five parts is proven by automated tests with a test application, menu, settings and roles are grouped by module, and the trackers and system map are current.
