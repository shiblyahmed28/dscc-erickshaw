# TODO.md — what is left

Rewritten 2026-12-24. Everything finished, with its notes, gaps, bugs and manual-test steps, is in [`docs/archive/TODO-until-2026-12-24.md`](docs/archive/TODO-until-2026-12-24.md) (older still: [`TODO-before-X.md`](docs/archive/TODO-before-X.md)).
Legend: `[ ]` open · `[~]` partly done · `[x]` done.

**Current sub-phase:** **X11** final review, in progress: what is left, in order, is in `STATUS.md` "In progress".

**Left out by the human (2026-12-24):** X15 (local AI assistant), RD1 and RD2 (ride server pages and ride app).

## 1. Next

- [~] **X11** final review, blocks F0–F6 (`docs/prompts/X11-final-review.md`). The inventory and its state are in [`docs/reports/final-review.md`](docs/reports/final-review.md).
  - [x] F0 inventory; the human's decisions D-01…D-05
  - [x] Code fixes I-01…I-68, each with a test: committed, all gate stages green
  - [x] Walk of all workflows in Chrome; 15 (the three looks) by browser specs and screenshots
  - [x] Browser specs: services after registration, renewal, SMS log
  - [x] Tests for the three new settings; F6 deployment leftovers; documents
  - [x] Two more fixes: the phone top bar, applications without a number (I-69, I-70); five browser specs corrected (I-72)
  - [x] The browser tests' own network (I-71): 19 tests passed while containers were started and stopped on purpose
  - [x] Clean-up of the dev database
  - [x] Full browser suite green twice in a row (123 passed each); tag `final-reviewed`
- [x] Live SMS check with CloudXino (ADR-X121): done by the human, confirmed 2026-12-25.
- [ ] **Mobile app** (the human put it back on the list, 2026-12-25; started the same day beside the X11 browser runs). 8 of 17 sub-phases are built. The details are in [`mobileapp/TODO.md`](mobileapp/TODO.md); build with `/m-subphase <ID>`, check with `/m-check <ID>`, audit a phase with `/m-audit M<n>`.
  - [x] M2.1 officer files a case (closed 2026-12-25; its phone check is the human's)
  - [x] M2.2 officer: home, search, my cases, tasks (2026-12-25)
  - [x] M2 audit (2026-12-25; its 📱 items wait for the human)
  - [ ] M3.1–M3.3 citizen: sign-up and home, applications, payments and fines
  - [ ] M4.1–M4.3 citizen: registration, driving and garage applications, vehicles and services
  - [ ] M5.1 release build and phone test
  - [ ] M6.1 sync test with the live server
  - [ ] M7.1 secure tags by NFC (needs the X13 hardware)
  - [ ] 📱 checks on a real phone (the human)
- Skipped by the human (2026-12-25): the backend suite on one worker (`make test-be PYTEST_WORKERS=0`, about 6 h). So order-independence is not proven; the parallel runs pass.

## 2. Needs the human

- [x] **Rule:** linking a garage of another zone on the vehicle page stays as it is (the human, 2026-12-24).
- [ ] Deploy `master` to the VM (`DEPLOY.md`); then on the server: `make migrate`, `seed_roles --add-missing`, `seed_templates`, `seed_settings`, `manage.py remake_pdfs`; run the X12–X17 manual tests there.
- [x] Push `master` and the tags: pushed with the tag `final-reviewed`.
- [ ] By hand: scan a QR with a phone, the home page's read-aloud button, a printout on paper (also `docs/test/HUMAN_CHECKLIST.md`).
- [ ] **Before go-live:** switch off the System setting **Demo: inspections on any date** (`DEMO_ANY_INSPECTION_DATE`, ON in the dev database, ADR-X93; the production settings ignore it).
- [x] Area (mahalla) list: DSCC's list of February 2021 is seed data now (775 areas, `seed_areas`).
- [ ] DSCC: confirm the area list is still current (it is from 2021; places renamed since keep the old name) and check the English spellings, which are ours.
- [ ] Dev database: the `auditor` role holds `appearance.manage`, which the default does not give (remove on the Roles page).
- [ ] Hardware for X13: chips and housings, plate maker, readers, key ceremony, acceptance test (`docs/HARDWARE.md`), legal approval of the plate.

## 3. Open code work

None of these blocks the checks. Checked again on 2026-12-25: finished and outdated items were removed. **Deferred by the human** (D-03, `docs/reports/final-review.md`) means: known, not a fault, not to be built now.

**Tests**
- [x] Browser specs (2026-12-24): every stage fee from the application screen (`counter-payments`); manufacturer → approval → sale code → citizen's chassis check (`manufacturer`); the counter set-password link and sign-in by the 01… number (`counter-account`); a QR scanned while signed out (`qr-sign-in`). A second account for the same NID being refused was already covered (`citizen-apply`).
- [x] Browser spec for setup from a fresh seed: `frontend/e2e/fresh-setup.spec.ts`, run with `make qa-fresh` on the empty `dscc-qa` stack only (2 passed, 2026-12-25).
- [ ] Watch: `rbac-custom-role` was slow once; one unexplained `manufacturer.spec` hang (G-016), perhaps the network fault I-71.
- [x] Independent ★ reviews of X16 and X17 (2026-12-25): 1 high and 9 medium findings, all fixed ([report](docs/reports/review-X16-X17.md)).

**Behaviour**
- [~] Zone-limited officers cannot handle licence applications: they carry no operating zone (decided: build later).
- [~] Deferred by the human (D-03): inspection history on profiles; garage photos and occupancy on the list; a screen for a driver change that adds a new person; the driver card QR following the current vehicle; a screen for registrations declared in another city; the rest of that list.
- [ ] SMS and push texts of older events are copies of the in-app text: the wording needs DSCC. (The set-password link: staff can send it again from the account page.)
- [~] Demo data: an interrupted run resumes and a third run adds nothing (tested on `dscc-qa`, 2026-12-25). Seeding after `--reset` is not tested yet.
- [~] Low findings of the X10.3, X12, X13, X3, X5 and XR-2 reviews: the real defects found are fixed (CHANGELOG `[Backlog fixes 3]`, `[Open items]`); the rest was read as design choices and small features, not each checked again in the code.
- [ ] Older W8–W11 items (FX and G lists), partly overtaken by X4, X6 and X7.

**Texts**
- [ ] Offence R19-BATTERY reads "অনুমোদিত ছাড়া ব্যাটেরি ব্যবহার"; "অনুমোদন ছাড়া ব্যাটারি ব্যবহার" is right (seed data and existing databases).

**Review of X16 and X17: low findings**
- [ ] X16: a draft chassis entered while the quota was off cannot be submitted once it is on again (decide: count at entry only?); entry and inspection read the switches one by one, not once.
- [ ] X16: a typed vehicle used again as "existing" carries no `CHASSIS_NOT_IN_MASTER` flag; a match on the motor number alone names the chassis number in its message.
- [ ] X16: a citizen's typed number writes a lookup row on every save and read, so the log counts too many.
- [ ] X16: one failing record stops the nightly release of typed numbers and that day's form expiry (`typed_vehicles.void_after_appeal_window`).
- [ ] X16: a typed chassis and the same number entered by a manufacturer at the same moment are not locked against each other.
- [ ] X16, never built: battery fields and a maker list in the typed form, a maker filter in report 18, an alert for a duplicate while its switch is off, an announcement when a later-dated switch change starts.
- [ ] X17: a file-store outage reads as "bad photo, upload a new one"; the card status decodes the photo at every call; the owner profile may show another photo than the card.
- [ ] X17: `normalise_photos --dry-run` lists damaged files as fixable and does not look at `Person.photo_file`; three document pictures are still read with a silent size limit (`plate_print`, `mushak`, `checklist_documents`).
- [ ] X17: `card-photo.spec.ts` only looks for a picture on one demo card; the full path (upload, issue, print) has backend tests only.

**Deployment guide**
- [x] Boot unit path, full nginx server block, `dscc` user, mobile checks, missing `.env.prod.example` variables, tag-key volume, `package.sh` and `dist/`, section numbers (X11).

**System test (X18)**
- [ ] One exit criterion is open: not every workflow was done in full **by hand** (`docs/test/REPORT.md` §9). The full browser run it also names belongs to the end of X11.

**Found in the X11 walk**
- [x] All fixed 2026-12-25 (CHANGELOG `[Open items]`).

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
- [x] X10.1 · [x] X10.2 · [x] X10.3 · [x] X10.4 · [x] X10.5 · [x] X10.6 · [x] X10.7 (live check by the human, 2026-12-25) · [x] X10.8
- [x] X12.1–X12.7 · [x] X13.1–X13.5 · [x] X14 · [x] X16 · [x] X17 · [x] X18
- Left out: X15.1–X15.3, RD1.1–RD1.5, RD2
