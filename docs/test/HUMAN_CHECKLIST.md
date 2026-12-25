# HUMAN CHECKLIST — X18

What a person must do or decide. A browser run by Claude on the QA stack covered the screens (see `REPORT.md`); these items need a real person, a real service or a DSCC decision. Tick and date each when done.

## A. Decisions for DSCC (nothing is built until you decide)

- [ ] **Citizen status list.** `CITIZEN_HIDDEN_STATES` (Settings → Citizen) starts empty, so a citizen sees every status. Choose which of the 31 statuses to hide. Statuses where the citizen must act can never be hidden.
- [ ] **Bangla SMS.** `SMS_SEND_BANGLA` is off. Confirm that the SMS provider delivers Unicode, what it costs per message and the length limit, then switch it on and edit the Bangla text in Settings → Notifications.
- [ ] **Content-Security-Policy.** `SECURITY_CSP_MODE` is `REPORT_ONLY`. After a few weeks on the live server, read the violation log (`/api/v1/core/csp-report/` rows) and decide `ENFORCE`.
- [ ] **Inspection actions.** Verification, completion and countersigning are guarded by `page.fitness`, not by `inspection.record` or `fitness.countersign` (the division rule is enforced separately). Decide whether to narrow the permission (a business and RBAC rule).
- [ ] **NID check at submit.** With `NID_VERIFY_PROVIDER=mock` the check reads only the person's verification mark. Decide how the real NID service is called at submit and what happens when it is down.
- [ ] **Self-declared registrations in another City Corporation.** `declared_regs_other_cc` can be set only in the database. Decide whether staff or citizens record it, and where.
- [ ] **Driver card QR.** Decide whether the QR on a driver's card points to the driver's current vehicle.
- [ ] **Bangla area names.** Imported areas without a Bangla name print their English name in items 7 and 8 of Form-1. Add the Bangla names in Settings → Geography (data work for DSCC).
- [ ] **Fifth zone.** The brief named a Zone 5; the system has Z1 to Z4 (G-003). Confirm that there is no fifth zone.

## B. Before go-live (on the real server)

- [ ] **Real NID access.** Contract, keys and the production adapter (`NID_VERIFY_PROVIDER`, `NID_ALLOW_MOCK` off).
- [ ] **Real payment gateway.** Merchant account, callback URL, `PAYMENT_MODE` not `mock`, `PAYMENT_ALLOW_MOCK` off; one live payment and one refund by a person.
- [~] **Real SMS.** Live check with CloudXino on the laptop done (the human, 2026-12-25). Left: the same on the VM, and **rotate the SMS key** that was shared during development, and keep it out of the repository.
- [ ] **Production settings check.** Run `ENV=production python manage.py check --deploy` on the VM (G-014); it must print no `dscc.P0xx` error.
- [ ] **Backups on the VM.** Run `scripts/vm/backup.sh` and `restore.sh` once on a copy and compare row counts (the drill so far ran on the QA stack with its own script).
- [ ] **HTTPS.** Certificates, hostnames, HSTS; then the signed-in WebKit smoke (G-011) on the HTTPS stack.
- [ ] **Load run with a real tool** (k6 or locust) against the HTTPS stack through nginx (G-013); watch p95 and errors.
- [ ] **Sizing.** Server, database and map-tile capacity for the expected users; the QA numbers are in `PERF.md`.
- [ ] **Retention and privacy.** Retention periods for audit rows, files and logs; who may read the audit log.
- [ ] **Remove sample data.** No `SAMPLE`, `LOAD` or `demo.` rows or users on the live database; `purge_demo_data` is refused in production by design.

## C. Things only a person at a screen can judge

- [ ] **Printed documents.** Print one Blue Book, plate and card, Form-1, Form-3 and a driving licence on real paper; check fonts, photo, QR, stamp and margins. Scan each QR with a phone (it must open the officer login page).
- [ ] **Bangla wording.** Read the citizen status names, the notification texts and the error messages for tone and spelling.
- [ ] **Colours and zones.** Zone colours on the map and in the legend agree with the DSCC list.
- [ ] **Exploratory sessions.** Two people spend an hour each, one as a citizen on a phone and one as a counter officer, with no script.
- [ ] **Screen reader.** Walk the citizen application with NVDA or TalkBack once; axe found no violation, but axe is not a screen reader.
- [ ] **Old manual tests** listed in `TODO.md` under "New from manual testing" and "Fresh-database walk".

## D. After X18

- [ ] The QA stack was stopped with `make qa-down`; its volumes are kept. Delete the folder `backups/qa-drill` (git-ignored) when you no longer need it.
- [ ] Not done in X18: a wipe and re-seed of QA (`bash infra/scripts/qa.sh reset` deletes its volumes, so it is yours to decide) and a clean redeploy.
- [ ] Confirm with DSCC that a manufacturer's login may see the names and NIDs of the owners of its chassis.
