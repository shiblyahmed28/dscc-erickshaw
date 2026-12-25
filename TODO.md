# TODO.md — what is left

Rewritten 2026-12-24. Everything finished, with its notes, gaps, bugs and manual-test steps, is in [`docs/archive/TODO-until-2026-12-24.md`](docs/archive/TODO-until-2026-12-24.md) (older still: [`TODO-before-X.md`](docs/archive/TODO-before-X.md)).
Legend: `[ ]` open · `[~]` partly done · `[x]` done.

**Current sub-phase:** **X11** final review, in progress: what is left, in order, is in `STATUS.md` "In progress".

**Left out by the human (2026-12-24):** live SMS checks (X10.7), X15 (local AI assistant), the rest of the mobile app, RD1 and RD2 (ride server pages and ride app).

## 1. Next

- [~] **X11** final review, blocks F0–F6 (`docs/prompts/X11-final-review.md`). The inventory and its state are in [`docs/reports/final-review.md`](docs/reports/final-review.md).
  - [x] F0 inventory; the human's decisions D-01…D-05
  - [x] Code fixes I-01…I-68, each with a test: committed, all gate stages green
  - [x] Walk of all workflows in Chrome; 15 (the three looks) by browser specs and screenshots
  - [x] Browser specs: services after registration, renewal, SMS log
  - [x] Tests for the three new settings; F6 deployment leftovers; documents
  - [ ] Full browser suite green twice in a row; tag `final-reviewed`
- [ ] Live SMS check with CloudXino (ADR-X121): the human does it later (`docs/SMS_TEST_CHECKLIST.md`); the key and the secret are in the local `.env`.
- [ ] Backend suite on one worker (`make test-be PYTEST_WORKERS=0`, about 6 h): order-independence is not proven; parallel runs pass.

## 2. Needs the human

- [x] **Rule:** linking a garage of another zone on the vehicle page stays as it is (the human, 2026-12-24).
- [ ] Deploy `master` to the VM (`DEPLOY.md`); then on the server: `make migrate`, `seed_roles --add-missing`, `seed_templates`, `seed_settings`, `manage.py remake_pdfs`; run the X12–X17 manual tests there.
- [~] Push `master` and the tags: pushed up to X11 part 2; the tag `final-reviewed` follows at the end of X11.
- [ ] By hand: scan a QR with a phone, the home page's read-aloud button, a printout on paper (also `docs/test/HUMAN_CHECKLIST.md`).
- [ ] **Before go-live:** switch off the System setting **Demo: inspections on any date** (`DEMO_ANY_INSPECTION_DATE`, ON in the dev database, ADR-X93; the production settings ignore it).
- [ ] Before go-live: load the area (mahalla) list; a fresh installation has none. Imported areas also need Bangla names.
- [ ] Dev database: the `auditor` role holds `appearance.manage`, which the default does not give (remove on the Roles page).
- [ ] Hardware for X13: chips and housings, plate maker, readers, key ceremony, acceptance test (`docs/HARDWARE.md`), legal approval of the plate.

## 3. Open code work

None of these blocks the checks. Checked again on 2026-12-25: finished and outdated items were removed. **Deferred by the human** (D-03, `docs/reports/final-review.md`) means: known, not a fault, not to be built now.

**Tests**
- [x] Browser specs (2026-12-24): every stage fee from the application screen (`counter-payments`); manufacturer → approval → sale code → citizen's chassis check (`manufacturer`); the counter set-password link and sign-in by the 01… number (`counter-account`); a QR scanned while signed out (`qr-sign-in`). A second account for the same NID being refused was already covered (`citizen-apply`).
- [ ] No browser spec for setup from a fresh seed: it would wipe the dev database. It needs a throwaway stack.
- [ ] Watch: `rbac-custom-role` was slow once; one unexplained `manufacturer.spec` hang (G-016).
- [ ] Independent ★ reviews of X16 and X17: right after the tag `final-reviewed`, with the `phase-reviewer` agent (the human, 2026-12-25).

**Behaviour**
- [~] Zone-limited officers cannot handle licence applications: they carry no operating zone (decided: build later).
- [~] Deferred by the human (D-03): inspection history on profiles; garage photos and occupancy on the list; a screen for a driver change that adds a new person; the driver card QR following the current vehicle; a screen for registrations declared in another city; the rest of that list.
- [ ] SMS and push texts of older events are copies of the in-app text. The set-password link is not re-sent by itself after the delivery gives up (staff can send it from the citizen's account page).
- [ ] X10 audit lows, not checked again: chassis claim token expiry; same-day garage link loses its dates; hub counts can go stale; mobile default ports; `smoke-p0.1.sh`; demo re-seed and resume gaps.
- [ ] Low findings of the X10.3, X12, X13, X3, X5 and XR-2 reviews (design choices and small features).
- [ ] Older W8–W11 items (FX and G lists), partly overtaken by X4, X6 and X7.

**Deployment guide**
- [x] Boot unit path, full nginx server block, `dscc` user, mobile checks, missing `.env.prod.example` variables, tag-key volume, `package.sh` and `dist/`, section numbers (X11).

**System test (X18)**
- [ ] One exit criterion is open: not every workflow was done in full **by hand** (`docs/test/REPORT.md` §9). The full browser run it also names belongs to the end of X11.

**Found in the X11 walk, small, not fixed**
- [ ] Two near-identical chassis search fields in the counter's vehicle step; ending a committee seat has no confirmation; the NID-verified buttons stay after use.
- [ ] Latin digits in form summaries, report list numbers and attempt numbers on Bangla pages.
- [ ] The driving licence status reads "licence fee due" at the learner fee; finished service requests read "collected"; the "chassis registrations" report takes about 3 s for 1,041 rows.
- [ ] The chat bubble covers the edge of the wizard's save button; the "no permission" page a super admin sees when acting as a locked citizen could say why.

## 4. Open questions for DSCC

- [ ] Final ward → zone mapping, the 4 official colours, boundary data (the project ships SAMPLE geography, ADR-016); confirm wards 7, 63, 73.
- [ ] Zone quotas (Rule 3). Annual fitness: DSCC centre or partner workshops?
- [ ] Fees for duplicate plate/Blue Book, transfer, late renewal; pending fees and holidays.
- [ ] Refund policy. Does the end of the economic life forgive overdue renewal years (today: yes)?
- [ ] Merchant accounts per channel; Rocket route. Real payment, push and NID providers.
- [ ] Official copy of S.R.O. 392-Law/2026; the BIN; data retention; hostnames, TLS, backup storage, production SMTP; offline records to import.

## 5. Sub-phase checklist (done)

- [x] X0.1 · [x] X0.2 · [x] X0.3
- [x] X1.1 · [x] X1.2 · [x] X1.3 · [x] X1.4 · [x] X1.5
- [x] X2.1 · [x] X2.2 · [x] X2.3 · [x] X2.4 · [x] X2.5 · [x] X2.6
- [x] X3.1 · [x] X3.2 · [x] X3.3 · [x] X3.4 · [x] X3.5
- [x] X4.1 · [x] X4.2
- [x] X5.1 · [x] X5.2 · [x] X5.3 · [x] X5.4 · [x] X5.5
- [x] X6.1 · [x] X6.2 · [x] X6.3
- [x] X7.1 · [x] X7.2 · [x] X7.3
- [x] X8.1 · [x] X8.2 · [x] H1
- [x] XR-0 · [x] XR-1 · [x] XR-2 · [x] XR-3 · [x] XR-4 · [x] XR-5 · [x] XR-6
- [x] X9.1 · [x] X9.3 · [x] X9.4 · [x] X9.2
- [x] X10.1 · [x] X10.2 · [x] X10.3 · [x] X10.4 · [x] X10.5 · [x] X10.6 · [~] X10.7 (live checks left out) · [x] X10.8
- [x] X12.1–X12.7 · [x] X13.1–X13.5 · [x] X14 · [x] X16 · [x] X17 · [x] X18
- Left out: X15.1–X15.3, RD1.1–RD1.5, RD2, mobile M2.1–M6.1 (its own list: `mobileapp/TODO.md`)
