# TODO.md — what is left

Rewritten 2026-12-24. Everything finished, with its notes, gaps, bugs and manual-test steps, is in [`docs/archive/TODO-until-2026-12-24.md`](docs/archive/TODO-until-2026-12-24.md) (older still: [`TODO-before-X.md`](docs/archive/TODO-before-X.md)).
Legend: `[ ]` open · `[~]` partly done · `[x]` done.

**Earlier order (2026-12-26, the human: "do everything"; A to C are done):** everything open in this file, in this order: A commit what is built → B the open code work (section 3) → C the walk of all 28 workflows by hand in Chrome (section 1a; closes X18 and the two open steps of X11) → D the mobile app, side by side with B and C.

**Task list of the human (2026-12-26, newest), in this order:**
1. [x] **Finish the mobile app** (`mobileapp/`).
   - [x] M5.1, M6.1 (prepared) and M7.1 built, committed (`03bd4a86`); the three APKs rebuilt
   - [x] The full browser suite on this code (2026-12-26): 124 tests, 111 passed at once; the other 13 failed from one cause (B-157, fixed) and passed again. `check_integrity` is clean
   - [x] Walk the citizen screens on the emulator (2026-12-26; B-158 to B-160 found)
   - [x] Audits M3, M4, M5, M6, M7 with their reports (`mobileapp/docs/audits/`)
2. [ ] **Read this whole file, check what is due and fix it.**
3. [ ] **DSCC Ride, as its own track:** the server part RD1.1–RD1.5, then the app `rideapp/` RD2.1–RD2.6 ([`rideapp/README.md`](rideapp/README.md) "Build order"; the app can start after RD1.2).
4. [ ] **Update every `.md` file** whose facts changed.
5. [x] `MANUALS.md` §19.2: the logins of the test system, `make qa-login`, the app files.

**Standing instructions of the human (every session follows them without asking):**
- After **every** phase: close it with `/phase-done <phase>` and audit it with `/audit-phase <phase>` (mobile app `/m-audit M<n>`, ride app `/r-audit RD2`), then start the next phase.
- Use best judgement for open decisions and record each one with its reason (`docs/DECISIONS.md`, `mobileapp/DECISIONS.md`, `rideapp/DECISIONS.md`).
- Keep this file, `STATUS.md` and the changelogs current; commit and push after every sub-phase, never with red tests.
- Test by hand in Chrome as well as with the suites; web and mobile work may go side by side, but only one backend suite at a time and no backend edits while it runs.
- Heavy runs use the whole machine, through `make`. Slow checks are split into independent parts that run side by side where that is safe; no check is left out.
- **Parked: everything on the live server** (upgrade, clock, `mobileapp/LIVE_TEST.md`, M6.1-3) until the human says otherwise.
- Passwords are never written into a tracked file: `make qa-login LOGIN=…` shows them on the human's own screen.

**Where the phone apps are:** `mobileapp/dist/` (git-ignored). `…-local-….apk` = laptop over USB, `…-wifi-….apk` = laptop over Wi-Fi at the address it was built with, `…-live-….apk` = live server. Rebuild: `make mobile-apk-local`, `make mobile-apk-wifi IP=<laptop address>`, `make mobile-apk-live`.

**What only the human can do:** the 📱 items in `mobileapp/TODO.md` (the mobile phases stay open until they are ticked), the release key (`mobileapp/README.md`, Signing), section 2 below.

**Left out by the human (2026-12-24):** X15 (local AI assistant). RD1 and RD2 were left out too and are back since 2026-12-26.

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
- [x] X11, two steps never walked by hand: the manufacturer company's own sign-in, and approving a second new model. Both done on 2026-12-26: maker's administrator signed in, renewed the licence and applied for "Dhaka Bahon 5"; committee vote, visit, two checklists, chair's decision; licence DSCC-MDL-2026-00002, quota 50.
- [x] Commit gate for the work of 2026-12-25/26: backend 5396, frontend 1243, build, lint, hygiene, mobile 259 (2026-12-26).
- [x] The browser suite (`make qa-run T=e2e`) on this code (2026-12-26, see the task list above).
- [~] **Mobile app**, 17 sub-phases. The details are in [`mobileapp/TODO.md`](mobileapp/TODO.md).
  - [x] M0.1–M2.2 built, phases M0–M2 audited (their 📱 items wait for the human)
  - [x] M3.1–M3.3 citizen: sign-up and home, applications, payments and fines: built
  - [x] M3 audit; the 📱 steps that an emulator can show
  - [x] M4.1 e-rickshaw registration · [x] M4.2 driving and garage applications · [x] M4.3 vehicles, licences, documents, renewals · [x] M4 audit
  - [~] M5.1 icon, signed APKs, demo script, local test (built; the signing key is the human's) · [x] M5 audit
  - [~] M6.1 test against the live server (prepared; parked by the human) · [x] M6 audit (the live test is parked)
  - [x] M7.1 plate and chip by NFC (with the simulator; a real chip needs the X13 hardware) · [x] M7 audit
  - [ ] 📱 checks on a real phone (the human)
- Skipped by the human (2026-12-25): the backend suite on one worker (`make test-be PYTEST_WORKERS=0`, about 6 h). So order-independence is not proven; the parallel runs pass.

## 1a. Walk of every workflow by hand in Chrome (X18's open exit criterion)

`[x]` only when the whole workflow was done by hand from start to end on the QA stack; `[~]` = part of it. What each one contains: `docs/test/TRACE_MATRIX.md`.

- [x] W01 officers, roles, first sign-in · [x] W02 citizen account · [x] W03 built-in roles · [x] W04 custom roles
- [x] W05 notifications · [x] W06 committees · [x] W07 manufacturer licence · [x] W08 model licence and quota
- [x] W09 chassis and chips (2026-12-26, from entry and CSV to the buyer's application with the sale code) · [x] W10 chassis protection (2026-12-26, APP-2026-000027 with an unlisted chassis; the switches) · [x] W11 online registration, sign-up to collection (2026-12-25/26, APP-2026-000013)
- [x] W12 counter registration (2026-12-26, APP-2026-000025: form sale, Form-1, papers, slip, the owner's password link) · [x] W13 NID cases and limits (2026-12-26) · [x] W14 payments, refund, reconciliation, Mushak (2026-12-26)
- [x] W15 police fitness · [x] W16 approvals and appeals
- [x] W17 after registration: transfer, duplicates, driver change, fitness renewal, cancellation (2026-12-26)
- [x] W18 driving licence · [x] W19 garage and charging licence · [x] W20 enforcement · [x] W21 smart plates and chips (simulator)
- [x] W22 assistant · [x] W23 dashboards, map, reports · [x] W24 audit, login and SMS logs · [x] W25 master settings and appearance
- [x] W26 public pages · [x] W27 printed documents (all 34 kinds on the screen) · [x] W28 Bangla and English on every page

**Found in this walk:** B-062 to B-162 in `docs/test/BUGS.md`, all fixed. Still open:
- [x] Latin digits on some Bangla screens (2026-12-26): policy versions and steps, homepage history, ward list, seats of a model, refund amount; other numbers were already converted by the translation layer. Record numbers (APP-…, plates' Latin form) stay as they are printed. The mobile number of an owner who signed up online shows as +880… (stored so; searches accept both forms).
- [ ] For DSCC: a duplicate plate before the first was handed over (G-019); a fitness renewed early loses the days left (G-020).

## 2. Needs the human

- [x] **Rule:** linking a garage of another zone on the vehicle page stays as it is (the human, 2026-12-24).
- [ ] (parked by the human, 2026-12-26) Deploy `master` to the VM (`DEPLOY.md`); then on the server: `make migrate`, `seed_roles --add-missing`, `seed_templates`, `seed_settings`, `manage.py remake_pdfs`; run the X12–X17 manual tests there. The mobile app needs this too: six of its addresses answer 404 on the live server (2026-12-26, `mobileapp/tool/live_check.sh`).
- [ ] (parked) The live server's clock is about 30 seconds slow (2026-12-26): on the VM run `timedatectl set-ntp true`. Authenticator codes live for 30 seconds, so a slow clock can refuse a right code.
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
- [x] Offence R19-BATTERY reads "অনুমোদিত ছাড়া ব্যাটেরি ব্যবহার"; "অনুমোদন ছাড়া ব্যাটারি ব্যবহার" is right (seed data and existing databases).

**Review of X16 and X17: low findings** (done 2026-12-26 with tests; ADR-X123)
- [x] X16: a draft chassis entered while the quota was off cannot be submitted once it is on again (decide: count at entry only?); entry and inspection read the switches one by one, not once.
- [x] X16: a typed vehicle used again as "existing" carries no `CHASSIS_NOT_IN_MASTER` flag; a match on the motor number alone names the chassis number in its message.
- [x] X16: a citizen's typed number writes a lookup row on every save and read, so the log counts too many.
- [x] X16: one failing record stops the nightly release of typed numbers and that day's form expiry (`typed_vehicles.void_after_appeal_window`).
- [x] X16: a typed chassis and the same number entered by a manufacturer at the same moment are not locked against each other.
- [x] X16, never built: battery fields and a maker list in the typed form, a maker filter in report 18, an alert for a duplicate while its switch is off, an announcement when a later-dated switch change starts.
- [x] X17: a file-store outage reads as "bad photo, upload a new one"; the card status decodes the photo at every call; the owner profile may show another photo than the card.
- [x] X17: `normalise_photos --dry-run` lists damaged files as fixable and does not look at `Person.photo_file`; three document pictures are still read with a silent size limit (`plate_print`, `mushak`, `checklist_documents`).
- [x] X17: the full path of the card's photo in the browser: `approvals.spec.ts` issues a registration, prints its card and finds the portrait in the PDF (2026-12-26).

**Deployment guide**
- [x] Boot unit path, full nginx server block, `dscc` user, mobile checks, missing `.env.prod.example` variables, tag-key volume, `package.sh` and `dist/`, section numbers (X11).

**System test (X18)**
- [x] The last exit criterion is met: every workflow was done in full by hand, 2026-12-25/26 (section 1a, `docs/test/REPORT.md` §9).
- [x] A full browser run (`make qa-run T=e2e`) and `check_integrity` after the fixes of the walk (2026-12-26).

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
- [x] RD1.1 · [x] RD1.2 · [~] RD1.3 (built; the full backend suite and the ★ review are still to do) · [ ] RD1.4 · [ ] RD1.5 · [ ] RD2.1–RD2.6 (`rideapp/TODO.md`)
- Left out: X15.1–X15.3
