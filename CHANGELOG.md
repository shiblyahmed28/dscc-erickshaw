# Changelog

All notable changes, one entry per completed sub-phase. Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

Entry template:

```
## [P<n.m>] — YYYY-MM-DD — <sub-phase name>
### Added
### Changed
### Database (migrations: app/0003_…, app/0004_…)
### Docs
### Known gaps
```

## [RD1.3] — 2026-12-26 — E-rickshaw rides: trips, search for a driver, bookings, realtime
### Added
- Trips from the request to "fare collected" with a history row for every step; the search for a driver in rounds; bookings that drivers may take beforehand; PIN, waiting fee, cancelling by all three sides; positions in Redis only; the nightly deletion of old routes and unused quotes.
- The service **`ride-rt`** (web sockets, `/ride/ws/`) in both Compose files and nginx; the same over HTTP; push through Firebase, off by default.
- `make ride-sim` (one rider, three drivers) and `make ride-load`.
### Changed
- A suspended driver, or one whose consent ended, goes offline at once. An account with a trip under way cannot be deleted.
- The development and QA database has a larger lock table: eight parallel test databases ran out of it.
- New dependencies: `channels`, `channels-redis`, `uvicorn`, `websockets`.
### Database (migrations: ride/0003_trips)
### Docs
- ADR-RD-02, ADR-RD-03; `docs/API.md` (web socket), `docs/BUSINESS_RULES.md`, `docs/ARCHITECTURE.md`, `DEPLOY.md` §28.
### Bugs (found while testing, fixed)
- Quiet sockets were dropped at random: the Redis client's read limit equalled the wait for a message.
- A process could hold only 1,024 telephones (open files).
- `purge_demo_data` did not know the trip tables and stopped.
### Tests
- Load check on the development laptop: 2,000 drivers, one position every 5 s for 120 s: 47,992 positions, p50 2 ms, p95 7 ms, p99 66 ms, no line lost.
- Backend: `apps/ride`, `apps/iam`, `apps/core/tests` green (the last two in a run that shared the machine; its failures were fixed and run again). **Not run:** the full backend suite, the frontend suite, the browser specs and the ★ review (the human stopped the session).
### Known gaps
- `RIDE_FARE_FIXED_AT_REQUEST` = off has no effect. Push was tested only against a stand-in. The officer pages for trips are RD1.5.

## [RD1.2] — 2026-12-26 — E-rickshaw rides: phone sign-in, riders, driver onboarding
### Added
- The app's API: sign-in with a code, tokens of its own, profile, emergency contacts, deleting the account; joining as a driver with the driving licence and the owner's code; the check before every shift.
- Officer pages **Ride drivers** (approve, refuse, suspend, reinstate, end a consent) and **Riders** (search by mobile, block, sign out everywhere). A card with the ride drivers on the e-rickshaw's profile and in the citizen's *My e-rickshaws*, with *Remove*.
- `RIDE_JWT_SIGNING_KEY`, **required in production** (`DEPLOY.md` §28).
### Changed
- One-time codes of the ride app are counted apart from the portals, per address.
### Database (migrations: ride/0002_accounts_drivers, iam/0025_ride_otp_purposes)
### Docs
- ADR-RD-01; `docs/BUSINESS_RULES.md` (Ride: drivers); `docs/SECURITY.md`; `MANUALS.md` §36.
### Review
- `phase-reviewer`: pass with fixes. High, fixed: a suspended driver could delete the account and join again; emergency contacts could flood a number with texts; five sign-ins an hour for everybody behind one address. Medium, fixed: a refresh racing a block, zone officers acting on another zone's consents, an approval outside a transaction, a vehicle locked by repeated taps. Kept on purpose: the plain reason about an e-rickshaw (ADR-RD-01).
### Bugs (found in the walk, fixed)
- B-162: maps were drawn over the top bar and over open dialogs, on every page with a map.
### Known gaps
- There is no record of a *stolen* e-rickshaw in the system; only a held (frozen) chassis is refused.
- The text `RIDE STOP <registration>` from an owner is not built: the system receives no text messages.

## [RD1.1] — 2026-12-26 — E-rickshaw rides: tariff, fare quotes, settings, homepage fare box
### Added
- The app `ride`: tariff versions (draft, approval by a second person, start date), service areas, landmarks, fare quotes; 38 settings in the group Ride; 8 permissions of its own and `settings.dscc.ride`; a road-distance adapter (`integrations/routing`, OSRM, off by default: the distance is then estimated).
- Officer pages **Ride tariff** (with a calculator) and **Places and service areas**; the **fare box** on the public homepage. All of it is off until `RIDE_ENABLED` is switched on.
- `make osrm-prepare`, the Compose profile `ride`, `seed_ride_demo` (part of the demo seed), the test administrator `e2e.second@dscc.local`.
- `register_check` in `core/settings_services.py`: a module can check its own settings (area codes, search distances).
### Changed
- An upgrade no longer stops when an administrator has changed a regulated value; `seed_rules` names what it left alone (B-161).
- Setting lists of texts can have an allowed form (the control room's mobile numbers).
### Database (migration: ride/0001_tariff_places_quotes)
### Docs
- ADR-RD-04, ADR-RD-05; `docs/BUSINESS_RULES.md` (Ride: fares); `DEPLOY.md` §28; `MANUALS.md` §36.
### Review
- `phase-reviewer`: pass with fixes, no high finding. Fixed: two drafts at the same moment, an approval of numbers changed after they were read (409 `RIDE_TARIFF_CHANGED`), the missing production routing service, a transaction held open during routing, the browser spec leaving its fare in force, and ten low findings.
### Bugs (found in the walk, fixed)
- Four landmarks (Gulistan, Jatrabari, Kakrail, Chawkbazar) lay on roads between two ward outlines, so their fares would have been refused as outside the service area. The demo area closes such gaps, and a point on such a road takes the zone of the nearest ward.
### Known gaps
- The homepage fare box has a browser test and no unit test (the homepage is plain JavaScript without a test runner).
- The road map has not been downloaded, so real road distances are untested; the adapter is tested with recorded answers.
- `ride_quote` has no clean-up job yet (RD1.3).

## [Walk of the mobile app: server fixes] 2026-12-26
### Changed
- A licence application offers only the papers that belong to that licence, and always those DSCC's setting requires (B-158). A paper added earlier keeps its name.
- Licence papers carry their own names on the citizen's page, a licence form is "opened" and not "bought", and a message drops a separator with nothing beside it (B-159).
- The app's home screen asks for an unpaid form fee once (B-160).
- No migration. The app's own fixes: `mobileapp/CHANGELOG.md`.

## [Plate and chip taps for the officer app] 2026-12-26
### Added
- `/mobile/vehicles/<id>/tags/` and `…/simulate/` (M7.1, `tags.verify`), `check_tags` in the mobile profile, the message `PLATE_NOT_SMART`. No migration. Details: `mobileapp/CHANGELOG.md`.
### Changed
- The choice of language and look is saved in order, also when the tab is closed right after it (B-157).
- Policy versions and steps, homepage history, ward list, seats of a model and the refund amount follow the language's digits (the policy test expects Bangla digits now).

## [Walk of the workflows, low findings, mobile endpoints] 2026-12-26
Changed rule: a payment the payer cancels no longer sends "payment failed" (B-116; `test_fail_and_cancel_leave_the_invoice_unpaid` follows it: only a failure is announced).

Decisions: ADR-X123. Bugs: B-062 to B-156 (`docs/test/BUGS.md`). On a server: `make migrate` (notify 0011 to 0014, finance 0021), then `seed_templates` and `seed_roles --add-missing` (the driving licence issuing officer reads checklists).
- **Added:** renewal of a licence from the citizen portal; handover of duplicate plates and Blue Books; the citizen's home names a fitness or a licence that is about to end; after a passed inspection the page names the next step and opens it; a maker filter in report 18; battery fields and a maker list for a typed vehicle; an announcement when a later-dated chassis switch starts.
- **Added (mobile API):** `/citizen/home/`, `/citizen/my-applications/`, `/citizen/my-payments/`, `/citizen/my-licence-forms/`, `/citizen/mine/` (see `mobileapp/API.md`).
- **Changed tests:** the forgotten-password tests tick "e-mail" first (the server refuses an e-mail address with SMS chosen); two staff-link tests expect `/officer/…` paths (the links changed in `dbcaf27a`); tests of pages with record links give their reader the right to open them (B-144).
- **Fixed:** the low findings of the review of X16 and X17; what the walk found: refused actions that were offered, a paid slip that still said "pay now", questions nobody could answer, one-click verification of a bank slip, codes and Latin digits on Bangla screens, covered map labels, seeded texts that named payment companies that are off.
- **Tests changed:** two exam sheets posted at once: the second may now be told that the first waits (B-153).
- **Tests changed:** a match on the motor number alone is `MOTOR_EXISTS_IN_MASTER`; the chassis policy answer has `makers`; 97 notification events; the upload box shows no SHA-256; Bangla digits in the settings lists; new wording of the NID limit buttons.
- **Database:** `homepage.0002` (seeded texts), `enforcement.0012` (the wording of offence R19-BATTERY); both can be reversed. Run `seed_templates` after an upgrade: some message texts changed.
- **Checks:** backend 5396 passed, 31 skipped, 94 %; after that suite only the homepage texts and the names in the notification matrix changed (225 targeted tests pass); frontend 1243, build, lint, hygiene; mobile 259. **Not run on this code:** the browser suite.
- **Gaps:** G-019, G-020.

## [Review of X16 and X17] 2026-12-25
Report: `docs/reports/review-X16-X17.md`.
- **Security:** after a transfer the new owner can no longer download the previous owner's card (it was possible only with `CITIZEN_CAN_DOWNLOAD_CARD` on, default off). A file id is never enough to have somebody else's picture rewritten. A chassis check made without a sale code ends when the code is asked again.
- **Fixed (photos):** a wrong photo on an issued card can be replaced (new photo, then the free re-print); a licence renewal prints the new photo; a damaged photo is passed over; no licence or driver card with an empty photo box.
- **Fixed (chassis):** the bulk import follows the quota and component switches; a typed chassis number that differs from the vehicle fails the inspection; a tapped chip is always read; staff see why an exact number cannot be used.
- **Fixed (search):** a whole plate number in Bangla (ঢাকা দক্ষিণ-গ-০১-০০০০১) is found; the vowel signs made the search refuse it. Found while building mobile M2.2.
- **Tests changed:** two tests expected an empty search for a chassis that is not approved; they expect the reason now (X16 prompt 3.4). Two photo tests moved to the X17 brief: a photo that cannot be fetched stops the driver card (it printed an empty box), and an older photo no longer wins over the one sent with a new application (ADR-X122).
- **Tests:** `notifications.spec.ts` waits up to 5 minutes for its e-mail: the limit of 20 notification e-mails a minute can hold it back after a busy test.
- **Checks:** `make ci` green (backend 5337, frontend 1209); browser suite 122 passed and one time limit, corrected and passed again.
- **Gaps:** the low findings are in `TODO.md` §3.

## [X11 browser tests and documents] 2026-12-25
- **Changed:** the browser tests have a network of their own; `infra/e2e/forward.mjs` passes the localhost ports on to the services. Before, any container that started or stopped on the computer made Chrome drop its requests (`ERR_NETWORK_CHANGED`) and a test failed. Tried with 19 tests while containers were started and stopped on purpose: all passed.
- **Changed:** time limits of the browser tests: 15 s for something to show (was 5 s), 90 s for a test (was 30 s). What is checked is the same.
- **Changed (tests):** the sideways-scroll check is one test per screen width instead of one long test; same pages, same checks.
- **Fixed (tests):** specs that still expected an older rule or text (`applications`, `homepage-editor`), first menu waits, `appearance-editor` puts the colours back also after a failure, the set-password page is opened again when its form does not appear.
- **Mobile app:** M2.1 closed; the app side of M2.2 is built (`mobileapp/CHANGELOG.md`).
- **Docs:** README, ABOUT, MANUALS, TESTING, PROJECT_STRUCTURE, SMS and test reports, the shared memory and the trackers brought up to date.
- **Checks:** the full browser suite green twice in a row (123 passed, 1 skipped each); frontend 1206, build, lint; backend 5304 reused from `4244064` (no backend change). **Gap:** the backend suite on one worker is skipped (the human).

## [Area list and first-day test] 2026-12-25
- **Added:** DSCC's list of areas (mahallas) as seed data: 775 areas in all 75 wards, from its document of February 2021 (`docs/geo/README.md`). `seed_areas` runs in `seed_all`, loads a list once and never changes what an administrator edited. Before this a fresh installation had none.
- **Changed:** the area field of an address opens the whole list when nothing is typed (it showed 20) and the 100 best matches while typing; "Other" stays at the foot of the list; the arrow keys keep the row in view.
- **Added:** `make qa-fresh`: browser tests of the first day of a new installation (`fresh-setup.spec.ts`), on the empty `dscc-qa` stack only.
- **Fixed:** on a phone the account button in the top bar of the Path look was squeezed to a sliver (5 px wide at 360 px). A browser test (`wizard-phone.spec.ts`) checks it, and that the chat button covers none of the wizard's buttons.
- **Fixed:** an application without a number (a draft withdrawn before the form was bought) was an empty link in the lists and an empty title on its page; it reads "No number yet". Found by the accessibility spec.
- **Tested:** the demo data after an interrupted run: the second run completes it, the third adds nothing.
- **Gaps:** the document is from 2021, so places renamed since keep the old name; the English spellings are ours. Seeding the demo data after `--reset` is not tested.
- **Manual test (the human):** open any address form and scroll or search the area list.

## [Open items] 2026-12-25

The open items of `TODO.md` §3 (the human: "fix all open due tasks first"), each checked against the code.
- **Screens:** ending a committee seat asks first; "NID verified" and "link confirmed" replace their buttons once recorded (new field `applicant_verified` on the application, staff only); the two chassis searches of the counter's vehicle step say which list they search; the wizard's buttons keep clear of the chat button on a phone; empty choices in the police forms are labelled; "My profile" shows the roles and zones; Bangla digits in the garage form summary, the report list and the exam attempts.
- **Status words:** "Fee due" (was "Licence fee due", wrong at the learner fee) and "Completed" (was "Collected", wrong for a service request).
- **Errors that say why:** a super admin acting as a locked citizen reads that the account is locked (`ACT_AS_CITIZEN_UNAVAILABLE`); when the rights cannot be read the home page shows an error, not the dashboard.
- **Rules:** a role that an approval chain in use or an open task waits for cannot be switched off (`ROLE_HAS_WORK`); a garage is never linked twice to one vehicle (as main and as extra garage); all per-NID counts go to the national hub every night while the hub is on (`person.hub_resync`, 03:30).
- **Speed:** the chassis ↔ registration report reads owner, garage and ward in one query each instead of one per row.
- **Migration:** `notify.0010` moves rules for `ROLE:verification_officer` (a retired role) to `ROLE:officer`; the reverse changes nothing.
- **Closed, not faults:** a chassis claim token is tied to the person and to the sale, so a new sale ends it; a garage link closed on its first day keeps its end time (`ended_at`); the mobile default port is the citizen port of `.env.example`; `smoke-p0.1.sh` was fixed as I-18.
- **Changed test:** `x81FixedReports.test.tsx` expects Bangla digits in the report list (the rule above).
- **Checks (2026-12-25), stage by stage:** backend 5300 passed, 31 skipped, 93.97 %; frontend 1204; build; lint; migration forward and back. The report: 7 queries and about 1 s for 1,059 rows (3 s before).
- **Manual tests (the human):** end a committee seat; open a review task whose NID is verified; open "My profile" as a zone officer.

## [SMS provider: CloudXino] 2026-12-25

- **Changed (the human's decision, ADR-X121):** text messages go through CloudXino (`SMS_PROVIDER=cloudxino`, `SMS_API_KEY`, `SMS_API_SECRET`, optional `SMS_SENDER_ID`). The key and the secret are sent in headers, only to `cloudxino.com`.
- **Removed:** the sendmysms.net adapter and the settings `SMS_API_USER` and `SMS_HTTP_METHOD`. The tests of the old answers were rewritten for the new vendor's error codes; the test of the GET method went with the method.
- **On a server:** `DEPLOY.md` section 27; `scripts/vm/set-keys.sh` asks for the key and the secret.
- **Checks (2026-12-25):** every stage of the gate, one by one: backend 5292 passed, 31 skipped, 93.96 %; frontend 1201; build.
- **Manual test, open:** a real message has not been sent yet (`docs/SMS_TEST_CHECKLIST.md`): the key and the secret are typed by the human.

## [X11, part 2] 2026-12-25

The final review, continued. Findings I-65 to I-68: `docs/reports/final-review.md`.

- **Fixed:** the assistant no longer prints an empty hotline, address or website; a menu page that lies under another one (File a case, Counter payments, and so on) is now the only one marked as current, in all three looks; in City File on a phone the bell no longer covers the portal's name.
- **Tests added:** the three newer settings take effect (`REJECT_REASON_MIN_CHARS`, `CHASSIS_SALE_CODE_MIN_LENGTH`, `EXPORT_KEPT_HOURS`); browser specs for the SMS log (`sms-log`) and for the services after registration with the owner's fitness renewal (`workflows/service-changes`).
- **Test account added (dev only):** `e2e.police@dscc.local`, a Police administrator without a one-time code, for the browser specs. The seeder's test expects 14 users and two such accounts for that reason.
- **Expectations moved to a changed rule:** `citizen-apply` expects no legal deadline before Form-1 is complete (I-50); `driving-exam` takes an exam day inside the learner permit (I-11).
- **Test faults fixed:** `poth-process` pressed the approve key before the task had loaded and waited 10 minutes; every browser action now has a limit of 60 s, so a stuck step is named.
- **Deployment:** the tag-key file is mounted in the production stack (`TAG_KEYS_HOST_FILE`), the missing variables are in `.env.prod.example`, `package.sh` leaves out `dist/`, a full nginx site is in `infra/vm/nginx-new-server.conf`, and `DEPLOY.md` section 26 describes the upgrade to X11.
- **Documents:** API, BUSINESS_RULES, RBAC, SECURITY, MANUALS, ABOUT and README brought up to date.
- **Checks:** every stage of the gate passed on 2026-12-25, run one by one and not as one `make ci` (backend 5280 passed, 31 skipped, 93.95 %; frontend 1201; build).
- **Open:** one browser run hung once because the browser's requests for about 18 page modules never reached nginx (development server only; cause not found, not seen again).

## [X11, part 1] 2026-12-25

The final review, in progress. Every finding with its fix and test: `docs/reports/final-review.md` (I-01…I-64).

- **Decided by the human:** a garage of another zone stays allowed on the vehicle page; the same offence for one incident warns and must be confirmed; new features and design gaps are deferred.
- **Fixed, among others:** the operating zone follows the garage's ward when the applicant has no structured address; lists refresh after an inspection booking, checklist, committee or exam action; the approval SMS no longer gives a wrong next step (data migration `notify.0009`); the legal deadline is shown as due date; a frozen chassis no longer reads "available".
- **Acting as a citizen:** the home page no longer offers to add a mobile number to the admin's own account, and names the citizen.
- **Citizen account page:** words instead of codes, the history as named actions with a field-by-field change.
- **Public homepage:** the registration steps are in the real order (an existing site keeps its text: correct it in the homepage editor); the editor shows Bangla titles on a Bangla screen.
- **Everywhere:** a confirmation dialog forgets a cancelled reason; the citizen home shows an error, not an empty profile, when the account cannot be read.
- **Manual tests:** workflows 1–14, 16 and 17 walked in Chrome.
- **Checks:** every stage of the gate passed on 2026-12-25, run one by one and not as one `make ci` (backend 5274 passed, 31 skipped, 93.95 %; frontend 1198; build).
- **Test fault fixed:** two notification privacy tests failed when they ran first on a worker (a counted NID ending in 0001 is also in application number …-000001); they use a fixed NID and check the full number too.
- **Gaps:** workflow 15, three browser specs, deployment leftovers and the documents: `STATUS.md` "In progress".

## [Missing tests] 2026-12-24

- **Added browser specs:** the counter set-password link, then sign-in by the 01… number, and the link refused a second time (`counter-account`); a QR scanned while signed out opens the vehicle after sign-in (`qr-sign-in`); the registration fee, like the fitness fee, paid from the application screen (`counter-payments`); a company's chassis submitted, verified, approved and sold, then found by the citizen only with the right sale code (`manufacturer`).
- **Tightened:** `manufacturer` now looks for the application in the "waiting to issue" list itself, not anywhere on the page.
- **Added:** a backend test that a wider right to read score sheets does not widen who may book a driving exam (it fails with the fix removed).
- **Gaps:** no spec for setup from a fresh seed (it would wipe the dev database).

## [Document cleanup] 2026-12-24

- `TODO.md` and `STATUS.md` rewritten short; the full old copies are in `docs/archive/`.
- Removed obsolete files (in git history): the eight `README_*` / `REVISION_PACK_README.md` unzip notes, the stale `FILE-INDEX.md` tree dump, and the root `REVISION_W.md` (identical to `docs/REVISION_W.md`).

## [Manual-test walk, part 2] 2026-12-24

- **Fixed:** after a renewal year was waived (or a payment or chassis action), the vehicle profile kept showing the old state until reloaded: the refresh named a query that does not exist.
- **Checked in the browser:** waiving a renewal year; "waiting to issue" on My approvals; the `committee_member` and `manufacturer_user` menus.

## [Manual-test walk] 2026-12-24

- **Fixed:** the auditor saw a "chassis review" menu link to a page that refused them; the link now shows only with `chassis.verify` or `chassis.approve`. The fitness certificate printed "2 seats" in a Bangla document, and the invoice printed the quantity in Latin digits.
- **Checked:** every menu page opened in the browser as each staff and police role, `manufacturer_admin` and `committee_chair`; Blue Book, invoice and certificate rendered and looked at.
- **Checks:** `make ci` passed up to and including the backend tests (5248 passed, 31 skipped, 93.93 %); two frontend tests timed out under heavy machine load, and `make test-fe-ci build-fe` then passed (167 files).
- **Gaps:** `committee_member` and `manufacturer_user` menus not walked (subsets of the two above). The one-worker backend run was stopped at 10 % (about six hours); parallel runs pass.

## [Audit X10] 2026-12-24

- **Fixed:** `purge_demo_data` failed on a demo database (speedometer certificates); a development install with a real SMS gateway could text the invented demo numbers; `DEMO_KEEP_PASSWORDS` on production now fails the deploy check (`dscc.P008`) unless `ALLOW_DEMO_SEED`; the vehicle page let a zone officer assign another zone's garage; the QR page's citizen link ignored the deployment prefix; the assistant read a registration number's tail as an application number, rounded amounts to whole taka and kept phone numbers written with `,` or `/`; `restore.sh` rebuilds, so a rollback is not migrated forward by the newer images.
- **Deployment guides:** the manual zip command packed `admin_credentials.md`; upgrades now run `seed_roles --add-missing`; the Caddy recipe no longer loops; stale tag, port and URL rows corrected.

## [X10.1 review fixes] 2026-12-24

- **Security:** a role assignment now stays inside the scope where the actor holds `user.manage` (a zone-limited administrator could give themselves every zone; new code `SCOPE_CEILING`); `update_assignment` now runs the same grant check as adding; a super administrator's password, set-password link and role assignment are handled only by a super administrator (`SUPER_ADMIN_ACCOUNT`).
- **Roles:** reactivating a role applies the permission ceiling; the retired code `verification_officer` cannot be taken again.
- **Reports:** the report builder accepts the Reports page as well as the dashboard; the pipeline and manufacturer-licence reports no longer offer filters they ignore; module names and dates in report tables show in the screen's language.
- **Low findings left:** deactivating a role does not check approval policies or open tasks (L2); `ROLE:verification_officer` notification rules were not migrated (L4); the API assigns `ALL` when no scope is sent, only the screen pre-fills the role's default (L5); the X10.1 zone test is weak across modules (L6); the own-profile page does not show zones (L7); dashboard-only roles can still use the builder API (kept: police and maker roles rely on it).

## [Backlog fixes 3] 2026-12-24

Minor review findings that were still real defects, the weak tests (G7-1) and two missing browser checks.
- **Fixed:** staff could attach another person's file to a licence application by its id; driving exam bookings and scores were scoped by the widest exam permission held, not the one for the write; the Blue Book's "open fines" ignored VAT and part payments; a later accident step without a note erased the earlier note; a garage capacity of 0 was accepted; five reports of the current state offered a period they ignored; the officer's applicant block had no mobile when the profile had none (the form's number is used); Latin digits in booking times and date labels; an unlabelled blank in the police place box; the signed-out bell called the server; the two port settings' help said they were used.
- **Tests:** hollow garage, enforcement and accident tests now check product behaviour; new tests for the attach, capacity, accident-note and open-fines fixes; browser checks for "waiting to issue" and the driving pre-fill.
- **Left as design choices (not defects):** shared drafts between checklist fillers; `PAYMENT_ALLOW_MOCK` / `SMS_ALLOW_MOCK` for demo installs; suspension reason shown to the citizen; no applicant-against-member conflict check; refunds of application fees on withdrawal. **Not built (features):** zone-limited officers and licence applications (the human, 2026-12-24: later), a citizen Renew screen, map and ward pickers, report grouping and paging items.

## [Backlog fixes 2] 2026-12-24

Six decisions taken (ADR-X120) and the next batch of `TODO.md` gaps.
- **Changed:** the manufacturer form accepts any company e-mail (checked at issue); a vehicle made for a typed chassis is voided once its application is dead; citizen status words for a learner permit and a garage awaiting its visit.
- **Added:** waive an open or overdue renewal year from the vehicle's Dues; a list of licences waiting to be issued on "My approvals"; the driving form is pre-filled from the profile.
- **Fixed:** the renewal timeline showed a fixed 12 years; a driver profile listed a driving application twice; a client could send its own sealed-NID keys in a licence form; `+880` mobiles did not match in the person search; the fines report showed a refunded fine as paid and left VAT out of "unpaid"; a failed save of the look was silent and the choice stayed after sign-out.
- **Gaps:** low audit findings, hollow tests (G7-1) and missing browser specs remain (`TODO.md`).
- **Bugs found by the browser run and the by-hand checks, fixed:** City File and Path dashboards never showed the "chassis protections are off" banner (X16); the Path review pane's step list could not be scrolled by keyboard; the Path "down" tag met 4.19 : 1 only; "Issued" stayed English on the Bangla registration history; eight settings showed their key instead of a description; the manufacturer browser spec read only the first page of committees.
- **Browser tests:** full `make e2e` 104 passed, 9 failed; the 9 passed after the fixes, run with the classic look as default (the development database has "Path" as default, which the suite does not assume) and after `seed_roles --add-missing` (the examiner role lacked the B-045 grant). The full suite was not run a second time as a whole.
- **Manual checks (Chrome, 2026-12-24):** passed: warning-days setting and no adapter switches, Bangla counts, renewal timeline, driving application listed once, ward names, garage status words, driving form pre-fill (personal section and address line). Not checked: waiving a renewal year and the waiting-to-issue list (no matching data).
- **`make ci`:** green (backend 5225 passed / 31 skipped, coverage 94 %; frontend 1158; build).

## [Backlog fixes] 2026-12-24

Gaps from `TODO.md`, each checked against the code first.
- **Fixed:** waiving, closing and moving an annual renewal year took the cycle lock before the invoice lock, the reverse of a payment (possible deadlock); the invoice is now locked first.
- **Fixed:** a fitness renewal paid before its registration was cancelled or expired can no longer be inspected (`REGISTRATION_NOT_LIVE`); a measured reading below zero is refused.
- **Privacy:** the audit trail seals every `*_nid` key and numeric NID values; API answers to a signed-in caller carry `Cache-Control: private, no-store` unless the view sets its own.
- **Settings:** new `LIFE_WARNING_DAYS` (DSCC, registration; default 90 and 30) replaces the fixed list; the four `ADAPTER_*_ENABLED` switches, which nothing read, are removed.
- **Screens:** numbers put into Bangla sentences show Bangla digits; a ward named after its number is not written twice; the citizen's proposed inspection dates cannot be in the past (unless demo dates are on).
- **Documents:** ADR-X19…X23 added to the index of `docs/DECISIONS.md`.
- **Gaps:** items needing a decision, DSCC data, a provider, a server or hardware are unchanged (`TODO.md`). The `make ci` result is in `STATUS.md`.
- **Manual tests (the human):** open a Bangla screen with counts (bookings, slot publishing, approvals) and a ward list; in Settings check that the four adapter switches are gone and the warning-days setting is there.

## [X18 follow-up 2] 2026-12-23

- By-hand sessions for the remaining phase lists (`docs/test/EXPLORATORY.md` Session 7).
- Fixed: a result recorded before the booked exam day frees the booking (B-055); five Keycloak sign-in messages in Bangla (B-056); Bangla statuses and types in the assistant (B-057); the model section heading (B-058); the NID search refusal in plain words (B-059); garage numbers as issued and licence status in words in the officer list (B-060).
- Fixed: the highlighted dashboard tile's small text met 4.32 : 1 only (B-061). The reports browser test reads the fee names in the export, the rule since B-054.
- Tests: every one of the 82 untested error codes has a test (G-018 closed); the slow `FleetMastersPage` test fills fields at once.

## [X18 follow-up] 2026-12-23

- Both licence counter pages list the operator's own unsubmitted applications and take them up again (G-017). `GET` on `/driving/counter/applications/` and `/garage/counter/applications/`.
- `TRACE_MATRIX.md`: the business-rules table names each section's tests; 82 error codes without a test are recorded (G-018).
- Bugs fixed from the by-hand session (`EXPLORATORY.md` Session 6): the garage counter refused every applicant (B-046); refused fields are now named (B-047, B-050); the garage fee banner (B-048); number fields take Bangla digits (B-049); a started inspection slot is not offered (B-051); the signature is named as one (B-052); a checklist item that needs a photo is not called optional (B-053); payee, fee and payment method are words in the money reports (B-054).
- **Manual tests:** a garage licence and a citizen registration done by hand from start to finish; the rest of the phase lists in `TODO.md` are still pending.

## [X18-T9] 2026-12-23

Bugs B-017 to B-045 fixed (B-041: the apps were served without security headers); results and open items in `docs/test/REPORT.md`.
New permission `page.driving_exam` (B-045): an existing server runs `seed_permissions` and `seed_roles --add-missing`.
Full regression and the fixes it needed. Results: `docs/test/REPORT.md`.
- **Numbers typed in Bangla digits** are read: the shared `Input` turns them into ASCII in numeric, decimal and tel fields (inspection readings, B-032), and in the sign-up, contact and handover codes (B-025).
- **Bangla pages:** system history notes, the chassis-master check, dashboard payment methods, step numbers and the sign-in code label are translated (B-033, B-034, B-036); page titles fixed (B-029).
- **My approvals** opens on Unclaimed when Mine is empty (B-035). **Driving exam:** no booking or recording that the server would refuse (B-037); the summary carries each attempt's `run_id`.
- **Contrast:** `text-good`, `text-warn` and `text-bad` mix the colour with the theme's ink (B-030); `ok` colour classes renamed to `good` (B-031).
- **Homepage:** the assistant widget and footer headings have their styles again. **Registration card:** no "ready" line without a photo.
- **Server and tools:** B-017 to B-028 (`docs/test/BUGS.md`).
- **Manual tests:** two Chrome sessions on QA (`docs/test/EXPLORATORY.md`); what only a person can check is in `docs/test/HUMAN_CHECKLIST.md`.

## [X18-T8] 2026-12-22
Performance and operations, and the human's decisions of 2026-12-22.
- **Performance:** large QA data set (`seed_qa_load`, QA only) and `perf_smoke`; 28 endpoints now under 200 ms at p95. A query per row removed from the registrations, vehicles, cases and settings lists, the city read once (`core/city.get_city` cached), `DISTINCT` removed from the applications list, three indexes (`workflow.0021`, `finance.0020`, `fleet.0029`). Details in `docs/test/PERF.md`.
- **Production settings check:** `manage.py check --deploy` with `ENV=production` fails on DEBUG, a default secret key, hosts not set, the demo inspection date, the inspector countersigning, the mock payment and the mock NID (`dscc.P001` to `P007`).
- **Backup and restore drill** on the QA stack (`infra/scripts/qa-drill.sh`): identical row counts and file hashes after the QA volumes were deleted and restored.
- **First manufacturer administrator:** `create_admin` on creating a manufacturer; a set-password link goes to the company e-mail; checkbox in Settings → Manufacturers.
- **Citizen status filter:** DSCC setting `CITIZEN_HIDDEN_STATES`; the citizen sees the last visible status; a status where the citizen must act is never hidden.
- **Files of a failed transaction:** a tag export or import that rolls back deletes its object (`core/files.discard_objects`); `_store` also covers a failing audit write.
- **Bugs:** B-015 (my integrity rule showed six real objects as stray; I deleted them and restored them from the drill backup), B-016 (the slow lists).
- **Tests:** `core/tests/test_x18_prod_check.py` (12), `iam/tests/test_x18_company_admin.py` (4), `reports/tests/test_x18_queries.py` (5), two in `tags/tests/test_supplier.py`, two in `workflow/tests/test_w71.py`, one in `core/tests/test_integrity.py`.
- **Gaps:** G-013 (a load run with a real tool on the HTTPS rehearsal stack), G-014 (production check on the VM); G-012 closed.

## [X18-T7] 2026-12-22
Races, time, accessibility, browsers, and the human's decisions of 2026-12-22.
- **Partial collection (G-004):** a registration may be collected with only the Blue Book; `handover.collection()` is NONE, PARTIAL or COMPLETE, a second handover brings the plate and card, a banner in the handover panel says what is still to collect. Migration `fleet.0028` removes the one-delivered-handover-per-registration constraint. `test_w72.py` and `handover.test.tsx` moved to this rule on the human's decision (it was: one handover ends the collection).
- **30-working-day clock:** stopped when a registration-fee payment is reversed (paying again starts it from that day), restarted from the decision day when an appeal is overturned (`engine.reset_clock`, `engine.restart_clock`). Reports (SLA breaches, pipeline) now read `legal_due_on` first.
- **CSP (G-009):** System setting `SECURITY_CSP_MODE` (OFF, REPORT_ONLY default, ENFORCE); `core/csp.py`; `/api/v1/core/csp-headers/` for nginx `auth_request`, `/api/v1/core/csp-report/` logs violations; production nginx `csp_spa.conf` with a 204 fallback; `check-nginx-headers` guards it.
- **Bangla SMS:** System setting `SMS_SEND_BANGLA` (default off): a recipient who chose Bangla gets the SMS channel's Bangla message when it is written; empty falls back to English.
- **Accessibility (B-013):** menu and chip contrast, tab ARIA, a stray `div` in a `dl`, keyboard focus on scroll boxes, the tags tab list at 360 px.
- **B-014:** `check_integrity` no longer flags a licence-change application or an expired export file.
- **Tests:** race tests (3), midnight tests (4), CSP (6), Bangla SMS (1), clock (3), reports (1), integrity (2), handover (3 + 1 frontend); `e2e/a11y.spec.ts`, `e2e/browsers.spec.ts` (Firefox 3 passed, WebKit 1 passed, 2 skipped: G-011); `manufacturer.spec.ts` runs on a seeded database (G-008). semgrep and trivy run (G-010); `nidmock` Django 5.2.20.
- **Gaps:** G-011, G-012, ZAP and schemathesis not run, manufacturer admin password and e-mail not built. **Manual tests:** read the CSP report log before ENFORCE; check a Bangla SMS on the real gateway before turning `SMS_SEND_BANGLA` on.

## [X18-T6] 2026-12-22

- Fixed: Django 5.2.20 (7 CVEs); hostile filter values and ids now give 400 instead of 500 (`core/exceptions.py`, `core/input_guard.py`); names with brackets and similar signs are cleaned before they go to Keycloak (`iam/keycloak_admin.py`).
- Added: API fuzz loop, OpenAPI coverage test, upload and settings security tests, `make check-nginx-headers`.
- Gaps: no CSP on the app pages (G-009); ZAP, semgrep, trivy not run (G-010).

## [X18-T5] 2026-12-21

- Ran W05, W17–W23, W27: 43 browser tests, 1,561 backend tests; added PDF font tests (22 templates). No bug found.
- Gaps: PDFs not inspected by eye; report exports and dashboard figures not checked by hand.

## [X18-T4] 2026-12-21

- Ran W11–W16: 15 browser tests, 1,348 backend tests, NID storage and log check. No bug found; no code changed.

## [X18-T3] 2026-12-21

- Added: 256-combination chassis protection sweep; Bangla-digit import test; `qa_close_rounds.py` for the QA stack.
- Fixed: Bangla digits in the import's date (B-009); licensing spec restores the committee seats (B-008); B-006.
- Gaps: G-008 (manufacturer.spec skips on a seeded DB).

## [X18 gap fixes] 2026-12-21

- Fixed B-004: the automated tests use their own bucket when `S3_TEST_BUCKET` is set (QA stack sets it); `minio-init` creates it.
- Added `make check-realm` (Keycloak password policy), part of `make ci`.
- Open: B-006 (cause recorded for T3); gaps G-002, G-003, G-004, G-006 need a decision or T6.

## [X18-T2] 2026-12-21

- Added: generated RBAC matrix test (371 routes, 24 roles), custom-role and refund two-person tests.
- Fixed: a malformed vehicle id in the citizen fitness-renewal route returned 500, now a neutral 404 (B-007).
- Gaps: G-006, G-007; UI menu per role and write routes not run.

## [X18-T1] 2026-12-21

- Added tests: every master setting through the API; W01 disable at once and audit rows; Bangla/English key parity and existence. 40 browser tests green. No bug found.
- Gaps: exploratory sessions, SMS log, G-005.

## [X18-T0] 2026-12-21

- Added: isolated QA stack (`make qa-*`), `seed_qa`, `manage.py check_integrity`, `docs/test/`.
- Bugs fixed: from-zero `migrate` failed at `licensing.0008` (B-001); `seed-dev-users` stopped on a bracketed name (B-002); one env-dependent test (B-003).
- Browser suite on QA: 90 passed first run; the 13 that did not pass were rerun, 16 passed, 1 left (B-006). Open: B-004, B-006. Gaps G-002 to G-004.

## [X10.8] — 2026-12-13 — Homepage redesign and Homepage management
**What changed (one line):** the public homepage is drawn from content that DSCC staff edit in Master settings → Homepage management (draft, preview, publish, history), in the mockup's design, with fees read from the fee table by code.
### Added
- App `apps/homepage` (ADR-X119): `HomePage`, `HomeBlock`, `HomeNotice`, `HomeMedia`, `HomeSite` (the shared draft) and `HomeVersion` (immutable published snapshots); blocks Text, Steps, Checklist, Fee table, Picture guide, FAQ, Notices, Contact, CTA (+ Hero, Service cards, Status check, Help band); an HTML allowlist for rich text; images re-encoded (EXIF dropped), alt text in both languages required; signed 15-minute preview; restore; one advisory lock; every write audited (`homepage.*`).
- Public API: `GET /public/homepage/?lang=` (cached 60 s, dropped on publish), `GET /public/homepage/media/{id}/`, `POST /public/application-status/` (number and mobile must both match; one neutral answer otherwise; throttled by `HOMEPAGE_STATUS_RATE`). Officer API `/homepage/…` (overview with the editor's options, pages, blocks, media, site, notices, versions, restore, preview).
- Permissions `homepage.manage` and `homepage.publish` (module Administration; super admin and DSCC admin). Settings `CITY_OFFICE_HOURS_BN/EN`, `HOMEPAGE_IMAGE_MAX_MB`, `HOMEPAGE_STATUS_RATE`; environment `API_RATE_HOMEPAGE` (600/min for the public reads). Seed `seed_homepage` (in `seed_all`): 12 pages, 33 blocks, 3 notices, version 1 from the mockup.
- Officer screens (`features/homepage`): pages with drag or arrow reordering, block forms, media library, notices, history; hub card in Master settings; bn + en strings (194 keys).
- Public shell: one `index.html` with hash routes, `js/app.js`, `js/icons.js`, `js/screens.js` (nine drawn phone screens), the mockup's stylesheet in `site.css`, `nothi.css` and `poth.css` adapted; bundled fonts, no third-party request; "শুনুন" uses the browser's speech only; 17 px text, 48 px targets, no sideways scroll at 360 px; an error page with the hotline when the API is down.
- Tests: backend 61 (content, services, API, permissions, fees, media, status check, throttle), vitest 8, Playwright `homepage.spec.ts` (rewritten), `homepage-editor.spec.ts` (new), the style, assistant, ports and workflow specs moved to the new pages.
### Changed
- `pages/*.html`, `js/site.js` and `content/{faq,fees,notices,services,contact}.json` are removed; nginx redirects `/pages/x.html` to `#/p/x` (301, relative, so the prefix is kept). `check_homepage_links.py` also checks the keys the scripts use. The permission-count test (177 → 179) and the public-route allowlist moved with the new permissions and routes; the city-name scan test is satisfied by a neutral logo text.
### Database (migrations: homepage/0001_x108_homepage_content)
### Docs
- ADR-X119, API, RBAC, DATABASE (generated), MANUALS §15, README and SECURITY (the new rate), CONTEXT_CLAUDE.
### Known gaps
- Numbers in running text are editor-owned words, not placeholders from the rules tables. `/pages/unknown.html` shows the in-page "not found" with status 200. The notice list in the editor shows the English title. The human's look on a phone is still to do.
### Bugs
- Found and fixed: protocol-relative links accepted; the slug check lowercased first; restore lost notice PDFs, logo and hero; the public reads shared the 60/min anonymous limit; the browser cached the content for 30 s; `screens.js` not loaded. Open: none.
### Manual tests (the human)
1. Open the home page on a phone in Bangla and English; check the text size, the buttons, and that nothing scrolls sideways.
2. Open a service page; press "শুনুন" (speech needs a Bangla voice on the phone).
3. Settings → Homepage management: change a notice, Preview, Publish, reload the public page; restore version 1.
4. Status check with a real application number and its mobile; then with a wrong mobile (one neutral sentence).
Result: pending.

## [X16] — 2026-12-13 — Chassis protection switches in Master Settings
**What changed (one line):** the chassis protections are nine tick boxes in Master Settings → Chassis, read through one module; with one more switch a chassis number the master does not have can be typed, and it carries a red flag to the approver.
### Added
- `fleet/chassis_policy.py`: the only reader of the nine settings (`CHASSIS_PROTECT_SALE_CODE`, `…_FREEZE_ON_FAILED_ATTEMPTS`, `…_FREEZE_ON_DUPLICATE`, `…_QUOTA`, `…_COMPONENTS`, `…_MANUFACTURER_LICENCE`, `…_INSPECTION_SERIALS`, `…_CHIP`, and `CHASSIS_ALLOW_UNKNOWN`, off by default); one snapshot per transaction (`pinned()`); `turn_all_off` (one transaction, one audit row, one announcement; no "turn all on").
- Endpoints `GET fleet/chassis-policy/`, `POST fleet/chassis-policy/turn-all-off/`, `GET citizen/chassis-policy/` (two booleans only); setting versions carry `changed_by_name_bn/en`.
- Unknown-chassis path: the `manual` block of the vehicle step (applicant or counter), `Vehicle.model_name_text`, flag `CHASSIS_NOT_IN_MASTER` in the list, detail, verification, inspection, approval, Form-1 line and the new report 18 "Chassis not in the system"; the approver must answer add-to-master.
- Event `chassis.protection_changed` (e-mail and in-app, bn + en, SMS text); yellow banner on the settings page and the officer dashboard.
- UI: `ChassisProtectionPanel` (tick boxes, dependants greyed, confirm with reason, "Turn all protection off" with the list, the always-on list), `ManualChassisForm`, the citizen step hides the sale code when it is off.
- Tests: backend (policy 22, unknown chassis 38, switches 4, citizen step 4, report), vitest (picker 7, settings 8), Playwright `chassis-switches.spec.ts` (3).
### Changed
- Freeze creation, the sale-code requirement, the quota, the parts at entry, the licence validity, the inspection serials and the chip requirement are each behind their switch; uniqueness, USED, old freezes, rejected and reserved chassis and the audit stay always on.
### Database (migrations: fleet/0027_vehicle_model_name_text)
### Docs
- ADR-X118, BUSINESS_RULES §6d-4a, API, DATABASE, RBAC, MANUALS §35.
### Audit fixes (Phase X16 audit)
- The inspection page is given no `serial_checks` while the serials switch is off (it kept asking and previewing a FAIL); the plate fitting no longer demands the chassis chip tap while the chip switch is off; the manufacturer entry form stops asking for the parts when waived (`components_required` on `portal/me/`); the list chip of `CHASSIS_NOT_IN_MASTER` is red; a typed-chassis rejection test; the X17 card-photo e2e looks for a card that has the photo.
### Known gaps
- With the quota switch off the count never passes the licence total (a database constraint); "used quota" reports are then a lower bound. The independent ★ review in a fresh session is owed.
### Bugs
- None open. Found and fixed during the build: the claim response gained a key that broke the neutral shape (removed); an SMS text carried `{{ }}` placeholders (plain text).
### Manual tests (the human)
1. Settings → Manufacturer → Chassis protection: untick the sale code (give a reason); the banner appears on the page and on the dashboard; a citizen then finds a chassis by its number alone.
2. Tick "Allow chassis numbers that are not in the system"; at the counter type a chassis not in the master; check the red flag in the list, the inspection and the approval, answer "add to master", and see it in the chassis list.
3. "Turn all protection off", read the list in the dialog, confirm; tick the boxes back one by one.

## [X17] — 2026-12-13 — Owner photo on the registration card (bug fix)
**Root cause (one line):** the card read at most 3 MB of the stored photo and embedded what it got (a larger phone photo was cut off, and WeasyPrint's process-wide `LOAD_TRUNCATED_IMAGES` made the cut picture "decode" and print grey with no error), never applied the EXIF rotation, and looked the photo up by the application's applicant (a vehicle after a transfer had none).
### Added
- `apps/core/photos.py`: one helper to normalise (upright, RGB, no EXIF, within 1200 × 1500, JPEG q85), to read with a hard limit that raises, to check that bytes decode and to crop from the centre to the printed box.
- Photos and signatures are normalised **in place** (same `core_file` row) where they are attached: the Form-1 documents step, a document added after a return, licence applications, a person's photo document, the officer's owner-photo upload. Setting `KEEP_ORIGINAL_UPLOADS` (default off).
- The card's photo choice (`workflow.selectors.card_photo`): this registration's application first, whatever its state, then the owner's latest issued application, then a verified person photo; never a rejected document or the NID copy.
- `CARD_PHOTO_UNREADABLE` (bn + en); the card, the driver ID card and the licences print no empty box. `card-status/` returns `has_photo`; officers upload the owner photo (`POST card-owner-photo/`, audited).
- **Defective re-print** by the super administrator (`card.reprint_defect`, `POST card-reprint-defect/`): current cycle only, reason required, no fee invoice, linked to the old print (`fleet_document_print.reprint_of`, `reprint_reason`).
- `manage.py normalise_photos --dry-run | --apply` (idempotent, one line per file).
- Demo seed: invented, different cartoon faces for demo owners and licence applicants (no real people).
- UI: "Upload owner photo" and "Re-print (defective card)" in the card panel, bn + en.
### Changed
- `photo_for_profile` skips rejected documents. The card template sizes the photo in mm and no longer relies on `object-fit`.
### Database (migrations: fleet/0026_document_print_defect_reprint)
### Docs
- ADR-X117; `docs/BUSINESS_RULES.md` (photos and signatures); `docs/API.md`; `docs/RBAC.md`; `DATABASE.md`; `MANUALS.md` §34.
### Review (phase-reviewer, in session; PASS WITH FIXES, all high and medium fixed)
- High: the original object was deleted before the caller's transaction committed (now after commit); an unreadable application photo hid a good uploaded one and the upload button never appeared (candidates list, readable-only `has_photo`).
- Medium: the officer's photo upload took any `PERSON_DOC` file id (own, unused files only now); a PDF could be attached as a photo; the validators rewrote files on a GET (normalising is on write only, the row is locked); the two write endpoints were scoped by the read permission; tests added for each, for `_strict`, the rollback and the second re-print.
- Low, open (TODO.md): plate and signature readers of `plate_print`, `mushak` and `checklist_documents` still read with a silent limit (staff signatures and inspection photos, not person photos); a picture above 40 megapixels is refused as "not an image"; a 16-bit PNG converts without a warning; `CARD_PHOTO_UNREADABLE` wording says "owner's" on the driver card and licences too.
### Known gaps
- No `subject` (OWNER / DRIVER) column: a registration application has owner photos only (ADR-X117). The Blue Book prints no photo, so it has no photo test.
- The photo box is cropped to the box's own proportion (24:30, 13:16), not 3:4: the card layout is out of scope.
- `e2e/card-photo.spec.ts` is a smoke check on a demo registration (a portrait-proportioned image is on the printed card, skipped when no printable card exists); the full path (a phone-size photo uploaded by a citizen, card printed) is proved by the backend tests (the wizard save, the print and the PDF image). HEIC is refused (no `pillow-heif`).
### Bugs
- Found and fixed: the 3 MB cut, the missing EXIF rotation, the owner lookup after a transfer, and `LOAD_TRUNCATED_IMAGES` hiding truncation. Open: none known.
### Manual tests (the human)
1. Upload a 3–6 MB phone photo as the owner photo, take the application to registration, print the card: the face is in the box, upright.
2. On the VM, `normalise_photos --dry-run`, read the list, then `--apply`.
3. Re-print one old card with "Re-print (defective card)" as the super administrator: the new PDF has the photo.

## [Audit X13] — 2026-12-13 — Phase X13 audit (also the independent ★ review of X13.1 and X13.2)
### Fixed
- **X13.5/X13.1 (medium):** `TAG_ALERT_ROLES` did nothing (copied into the payload, read by nobody). New notification audience `TAG_ALERT` (the holders of the roles in the setting); `tag.clone_suspected`, `tag.tamper_open` and `plate.mismatch` use it. Default value unchanged (CRO and police administrator). The test that pinned the old fixed audiences moved to the new rule (ADR-X116).
- **X13.3 (medium):** a duplicate plate before the handover cancelled the new order and the replacement order did not gate the handover, so the registration could be handed over with no three-way check. A replacement order gates it too.
- **X13.3:** a check of a blocked or retired plate raised no `plate.mismatch`; the cancellation of an open order by a duplicate plate had no audit row; a plate on order was listed as an "old plate".
- **X13.4 (medium):** an administrator could name another organisation when registering a reader: the reader was created, then the response failed with a 500 and the credential was lost. Refused now (`READER_ORG_OTHER`).
- **X13.1 (medium):** a UHF EPC or TID of 49 to 60 characters overflowed the event's 48-character column (a 500 on an unknown tag). The API caps at 48.
- **X13.1:** `tag.tamper_open` had no `reason`, so its message body was empty.
- **X13.2 (medium):** the CRO, the collection desk and the police administrator held the right of their Tags tab (`tags.allocate`, `tags.plate_desk`, `tags.manage_readers`) but not `tags.view`, which the page needs: they could not open it. They hold `tags.view` now (run `seed_roles --add-missing` on an installed system).
- **X13.2:** a chip counted against one model's quota could be installed on a chassis of another model (`CHIP_MODEL_MISMATCH`); two row locks in `chips.py` locked the joined rows too (`of=("self",)`).
- **X13.5:** the alarms report counted a clone or tamper alarm (which names only the UID) and a blocked chassis chip in a blank zone, so a scoped officer never saw them; the zone is found through the tag's bound object.
### Tests added
- Plates: gate after a duplicate, cancellation audited, blocked plate alerts, plate on order not old. Readers: foreign organisation refused. Verification: long EPC, tamper reason, no key in the log, `TAG_ALERT_ROLES` drives recipients. Chips: model mismatch. Reports: clone and tamper alarms in the plate's zone, for a scoped officer. Roles: every role with a Tags-tab right holds `tags.view`.
### Docs
- `docs/DECISIONS.md` ADR-X116; `docs/BUSINESS_RULES.md` §6g (smart plates and chips); `docs/API.md` (the four X13.5 reports, seventeen in the catalogue); `DEPLOY.md` and `README.md` (`TAG_KEYS_FILE`, `TAG_SIMULATOR_ENABLED`, `TAG_ALLOW_SIMULATOR`); `CONTEXT_CLAUDE.md` (permission and setting counts); `docs/reports/audit-phase-X13.md`.
### Known gaps
- See the audit report "Deferred": alarm e-mail and SMS beyond `chassis.chip_mismatch` and `watch.hit`, the install tap before the line check, no plate-desk e2e, no tag specs under nothi and poth, UHF TAM1 is the test scheme until hardware, a loose key-file mode only warns.
### Manual tests (the human)
- Open the Tags page as the CRO (Allocations), as the collection desk (Plates) and as the police administrator (Readers); change "Roles that receive tag alerts" and cause a tamper-open tap with `tag_sim`; register a reader as a police administrator and try another organisation's id.

## [Audit X12] — 2026-12-13 — Phase X12 audit
### Fixed
- **X12.6 (high):** the nothi homepage had cream text on a paper bar once a nothi look was published (the published `--top` is paper); the bars, links, language switch, footer and poth hero now use `--top-ink`. Poth headings kept their font only before a look was published (the published stack names `Anek Bangla Variable` and `Archivo Variable`): the same files are declared under those names. `ui.js` no longer re-applies the style already shown. `e2e/homepage-style.spec.ts` (failing since X13.4) now expects the token as it resolves, checks contrast of the bars, a stubbed published look, and no longer depends on test order.
- **X12.4:** the nothi 14-day chart asks for the 14 days up to today and fills quiet days with zero; "my desk" counts Dhaka days and filters its tabs on the server; the licences register shows "N দিন বাকি".
- **X12.3:** the in-page citizen tabs are not shown beside poth's own navigation (nothi: phones only); one `aria-current` on the poth module tabs.
- **X12.2:** one unreadable stored theme row no longer returns 422 to every administrator (`theme_tokens.read_stored`).
- **X12.7:** the poth print rule no longer hides the stat tiles; stale lines in `UI_GUIDE.md`, `CONTEXT_CLAUDE.md` and `API.md` (`ui_style`); `frontend/e2e/.shots/` ignored.
- `test_w82_lifecycle.py`: two fixed NIDs replaced by `fake_nid()` (they collided with the factory counter in a parallel run).
### Tests
- Backend: `test_one_unreadable_stored_row_does_not_lock_the_editor`. Frontend: `lastDays` (2), a print-rule guard in `style.test.ts` (998 passed in all). E2E: `make e2e` 92 passed, 1 skipped; `make e2e-style FULL=1` nothi 90 and poth 90 passed; smoke poth 9, nothi 8, classic 2.
### Docs
- `docs/reports/audit-phase-X12.md`.
### Gaps / Bugs / Manual tests
- Gaps: listed in the report and in TODO.md "New from the X12 audit" (1 MB phone budget unmeasured, print checks, poth and nothi design gaps, editor lows).
- Bugs: none open from the audit; a chip test (`test_x132_chip.py` foreign key) is flaky in a full run (for the X13 audit); `poth-process.spec.ts` stalled four times after interrupted runs and passes alone.
- Manual tests (the human): the X12 tests of `[X12.1]`…`[X12.7]`, not done yet.

## [Audit X14] — 2026-12-13 — Phase X14 audit
### Changed
- The officer widget's clickable suggestions now include a lookup ("গ-০১-১২৩৪ কার?" / "Whose vehicle is GA-01-1234?"), as prompt §3.4 asks. The city name is left out of the text on purpose (X2.5, `noCityName.test.ts`).
### Tests
- Two backend tests (the chip in Bangla and English runs as an audited lookup); the frontend test asserts the chip.
### Docs
- `docs/reports/audit-phase-X14.md`.
### Gaps / Bugs / Manual tests
- Gaps: the lows listed in the report (substring compare in `guard.all_own`, denial wording, `tools` not passed yet).
- Bugs: none found in the code; no security defect.
- Manual tests (the human): the three X14 tests (see `[X14]`), not done yet.

## [X13.5] — 2026-12-13 — Reports, alerts, manuals, end to end (closes Phase X13)

### Added
- **Four reports** in the pre-built catalogue (numbers 14 to 17; read side `tags/reports.py`): chassis chips per manufacturer and model against the quota; smart plates and old plates per zone; mismatches, clones, tamper and blocked tags per day and zone; reader activity and the watch events each raised. Labels in `reports/labels.py` and `common.json` (bn, en); XLSX, CSV and PDF exports as for every pre-built report.
- **`watch.hit`** notification: one message for each new watch event (in-app and e-mail to the police inspectors of the division, in-app to case officers and the police administrator); the duty officers are texted only for the reasons in the new Police setting `WATCH_SMS_RULES` (none by default) and the roles in `WATCH_DUTY_ROLES`; new audience `WATCH_DUTY`.
- **Browser spec** `frontend/e2e/tag-readers.spec.ts`: register a reader, the credential shown once, a signed read, replay / wrong key / stale clock refused, the watch list, a person dismisses the event, the reader report, disable the reader.
- **Manuals** (`MANUALS.md` §33: manufacturer, plate desk, inspector, police, administrator); `docs/HARDWARE.md` §10: the acceptance test for real chips (a procedure; no result recorded). ADR-X115.
- Tests: `tags/tests/test_x135.py`, `tags/tests/test_x135_chips_report.py`.

### Changed
- The catalogue guards move from 13 to 17 reports (`test_x81_reports.py`, `test_x81_review.py`); the "every report filters by a status" guard now covers the thirteen of X8.1, because the four new reports have no row state (reason in ADR-X115). The e-mail-event count of the SMS guard moves from 94 to 95 (`watch.hit` has an e-mail and a short text; its sample value `subject` is added to the real-values test). Neither guard was loosened.
- The recipient of a duty SMS uses the phone on the staff account (staff have no person record).

### Known gaps
- **Checks:** `make ci` green (backend 4242 passed / 4 skipped, 93.92 %; frontend 995). `make e2e`: 89 passed, 2 failed, 1 skipped; the failures are the homepage-style specs for nothi and poth, open since X13.4 and unrelated (TODO.md Follow-ups). The new reader spec failed once on an ambiguous button name (fixed) and passes.
- **Gaps:** **no hardware acceptance test was run: no real chip or reader has arrived** (`docs/HARDWARE.md` §10 is the procedure; `docs/reports/hardware-acceptance.md` is not written); the e2e spec does not drive the simulator's chips and plates through the browser (the backend tests do), and the two UI styles other than the default are covered by the existing style specs only; the chips report ignores the period filter (it is a stock position); SMS to a duty officer needs a phone on their account.
- **Bugs:** none open from this sub-phase.
- **Manual tests (pending, the human):** read the manuals (§33) as each role; set `Watch reasons that also text the duty officers` to `TAG_FAKE`, give an inspector a phone number, send a bad read with `reader_sim send --bad wrong_answer` and check the text; open the four new reports in the Reports hub and export one; when chips arrive, run `docs/HARDWARE.md` §10.

## [X13.4] — 2026-12-13 — UHF reader gateway and watch list

### Added
- **Reader gateway** `POST /api/v1/tags/reads/` (no login: HMAC-SHA256 per reader, 60 s window, replay refused, rate limits, counts-only answer); vendor-neutral adapter `integrations/readers` (`GenericHttpAdapter`).
- **Reader registry** (`tags/readers.py`, tables `tags_reader`, `tags_readerbatch`, `tags_readerread`; migration `tags/0004_readers_and_watch`): handheld and fixed readers, credential shown once (no-store) and kept encrypted, rotate, disable; API `/tags/readers/`.
- **Watch list** (`tags/watch.py`, table `tags_watchevent`): rules unknown tag, blocked tag, fake tag, registration not in force, fitness expired, unpaid fines, moved plate, clone by distance and time; merged by window; acknowledge / dismiss (note required) / open a case; scoped by zone or police division; API `/tags/watch/`.
- **Permissions** `tags.manage_readers`, `page.watch`, `watch.manage`; **17 Police settings** (rules on/off, alert amount, windows, rates, EPC prefix).
- **Screens:** Tags page "UHF readers" tab; "Watch list" page with map, route `/watch`, menu item; bn and en.
- `manage.py reader_sim` (development only): `make-reader`, `send --plates / --bad`.
- Tests: backend `tags/tests/test_readers.py`; frontend `tags/readers.test.tsx`.
- Docs: ADR-X114, `docs/SECURITY.md`, `docs/HARDWARE.md` §9, `MANUALS.md` §32.

### Changed
- Permission count 173 → 176 in its guard test (three new permissions; not loosened). The exact permission set of `police_viewer` in `test_qr_resolve.py` gains `page.watch` (a read-only page; the role still holds no write permission); the PUBLIC allowlist of the RBAC test names `/api/v1/tags/reads/` (signed per reader, ADR-X114); `test_api.py` searches a tag by an 11-character UID prefix, because a random all-digit prefix of 10 characters was refused as a NID search (a flaky test since X13.1).

### Database (migrations: tags/0004_readers_and_watch)
- New tables `tags_reader`, `tags_readerbatch` (unique reader + signature hash), `tags_readerread`, `tags_watchevent`.

### Known gaps
- **Gaps:** no browser test of readers or the watch list (the development simulator endpoint does not drive them; backend and component tests cover the flow); "moved plate" is judged for handheld readers only and only inside one request's reads (a partner read in a later request is not matched back); the verify engine still writes one tag event per read (volume and retention follow-up); batch signatures are never pruned; vendor adapters other than the generic one are not built; the `watch.hit` notification is X13.5; the officer-app tap (M7.1) is not built.
- **Bugs:** none open. Found while testing and fixed: the "other vehicle seen" detail ignored body tags of another vehicle.
- **Checks:** `make ci` green (backend 4229 passed / 4 skipped, 93.91 %; frontend 995). `make e2e`: 88 passed, 2 failed, 1 skipped; the failures are `homepage-style.spec.ts` for nothi and poth (the published appearance CSS overrides the homepage's own surface colour), unrelated to this sub-phase and left open (TODO.md Follow-ups).
- **Manual tests (pending, the human):** `reader_sim make-reader --code gate-1 --kind FIXED --lat 23.71 --lon 90.40`, then `reader_sim send --reader gate-1 --plates` and `--bad wrong_answer`; open the watch list and check lines, proof column, acknowledge, dismiss and file a case.

## [X13.3] — 2026-12-13 — Smart plates: order, bind, fit, three-way check

### Added
- **Plate orders** (`tags/plates.py`, table `tags_plateorder`; migration `tags/0003_plate_orders`): tags drawn from personalised stock, QR snapshot, maker's print file (`templates/pdf/plate_order.html`), server-produced fit check. Number `PLO-YYYY-NNNNNN` (`numbering.plate_order_no`).
- **Bind** of the arrived plate (QR + plate NFC + plate UHF, all the ones ordered) and **fit** (QR + plate NFC + chassis chip when the chassis has one + photo); levels `QR_ONLY` / `QR_NFC` / `QR_NFC_CHIP`; `plates.check` for any officer.
- **Handover gate:** `PLATE_THREE_WAY_REQUIRED` while a new plate is ordered or bound but not fitted; registrations with no order (old plates) are not gated.
- **Duplicate plate** blocks the old tags and orders a replacement; **old plates** list with the deadline flag; automatic order on `registration.issued` (ISSUANCE) or at `handover.start` (HANDOVER).
- **API** `/tags/plate-orders/` (+ `bind`, `fit`, `pdf`), `/tags/plates/check/`, `/tags/plates/old/`.
- **Permission** `tags.plate_desk` (collection desk, CRO); **settings** `SMART_PLATE_FROM`, `PLATE_BIND_AT`, `BODY_TAG_REQUIRED`, `SMART_PLATE_DEADLINE`; **event** `plate.mismatch` (in-app, CRO and police admin).
- **Screens:** Tags page "Smart plates" tab (orders, bind, fit, check, old plates); bn and en.
- Tests: backend `tags/tests/test_plates.py`; frontend `tags/components/PlatesTab.test.tsx`.
- Docs: ADR-X113, `docs/SECURITY.md`, `docs/HARDWARE.md` §8, `MANUALS.md` §31.

### Changed
- Permission count 172 → 173 in its guard test (new permission; not loosened). `purge_demo_data` now clears plate orders and retires plate and body tags of the purged registrations.

### Database (migrations: tags/0003_plate_orders)
- One open order per registration and one non-cancelled NEW order per registration (partial unique).

### Known gaps
- **Gaps:** no browser test of the plate desk (the development simulator endpoint drives chassis chips only; backend tests cover the flow); the officer-app tap (M7.1) is not built; the UHF challenge answer is still the X13.1 test scheme until X13.4; a replacement plate's fitting is not gated; an automatic order with no stock is silently skipped (the desk orders by hand); no checkpoint use of plate reads yet (X13.4).
- **Bugs:** none open. Found while testing and fixed: the order kept the stale (not yet issued) tag objects; the check level counted a chip as present when none was required; `purge_demo_data` could not truncate `fleet_registration` while plate orders pointed at it.
- **Manual tests (pending, the human):** simulate plate batches (`tag_sim batch --kind PLATE_NFC --count 5`, likewise `PLATE_UHF`), set "Smart plates start from" to today, issue a registration, check that an order appears, bind the plate with the simulator's tap and read, try a swapped plate (it must fail and alert), fit with a photo, then complete the handover.

## [X13.2] — 2026-12-13 — Chassis chips: allocation, installing, inspection check (★)

### Added
- **Chip allocation** (`tags/chips.py`, tables `tags_chipallocation`, `tags_chipallocationline`, `tags_chipreplacement`; migration `tags/0002_chip_allocations`): DSCC allocates chips to a manufacturer's model within the MODEL licence quota (allocated chips never exceed `quota_total`; stock taken with `SKIP LOCKED`), optionally with chassis numbers from `CHASSIS_NUMBER_PATTERN`; PDF allocation sheet with a QR per row; hand-over and the manufacturer's signature (`PREPARED → HANDED_OVER → RECEIVED`).
- **Install** by the manufacturer: first tap checked like any tap (X13.1), photo of the plate with the chip, chip tied to the chassis when it is entered or at once if it exists; **replacement** requests decided by DSCC (old chip blocked, new chip issued).
- **Inspection check**: `POST /compliance/inspections/{id}/chip-check/` (server-produced, final, stored in `Inspection.verification["chassis_chip"]`); a failure freezes the chassis (`FreezeReason.CHIP_MISMATCH`, fleet migration `0025`), raises `chassis.chip_mismatch` and fails the inspection; a pass needs a recorded PASS. **Roadside check** from the vehicle profile (`POST /tags/vehicles/{id}/chip-check/`): alerts, never freezes. Owners get one neutral line.
- **API** `/tags/allocations/`, `/tags/replacements/`, `/tags/portal/allocations/` (+ receive, install, replacements, pdf), `/tags/simulator/` (development only).
- **Permissions** `tags.allocate`, `tags.install` (module manufacturer); grants: CRO, manufacturer roles, police inspector (`tags.verify`). **Settings** `CHASSIS_NUMBER_ASSIGNED_BY_DSCC`, `CHASSIS_NUMBER_PATTERN`, `CHASSIS_CHIP_REQUIRED`, `CHASSIS_CHIP_REQUIRED_FROM`. **Event** `chassis.chip_mismatch` (e-mail, in-app, short SMS).
- **Screens**: Tags page "Chip allocations" tab; manufacturer "Chassis chips" page; chip panel on the inspection screen; "চিপ যাচাই" on the vehicle profile; bn and en.
- Tests: backend `tags/tests/test_chips.py`, `compliance/tests/test_x132_chip.py`; frontend `tags/chips.test.tsx`, 3 in `fitness.test.tsx`; browser `e2e/chassis-chip.spec.ts` (genuine chip passes; swapped chip fails and freezes).
- Docs: ADR-X112, `docs/SECURITY.md`, `docs/HARDWARE.md` §7, `MANUALS.md` §30.

### Changed
- Permission count 170 → 172 and e-mail events 93 → 94 in their guard tests (new permissions and a new event; not loosened). Chassis numbers are stored normalised, so a generated number has no dashes.

### Database (migrations: tags/0002_chip_allocations, fleet/0025_freeze_reason_chip_mismatch)
- One chip per chassis number (partial unique); one open replacement per old chip.

### Known gaps
- **Gaps closed after the commit (2026-12-13):** the Blue Book now carries a "Chassis chip" line (present; checked at inspection on a date: outcome and date only, never the UID or a reason; kept in the snapshot); the install photo must be an image; a concurrency test of allocation (two threads, one served, no chip shared); the citizen endpoint test. **Gaps:** the roadside mismatch alerts but never freezes (by design); the chip result is final within one inspection; the allocation PDF is served by dedicated endpoints (a manufacturer cannot use the generic file route); the officer mobile app tap (M7.1) is not built (web paste or USB reader only); the manufacturer-install path (portal) is covered by backend and unit tests, the browser test uses the simulator's install (and reads the staff side only); a chassis with only a blocked chip fails every inspection until the replacement is installed (intended, fail closed);  the real chip and key ceremony is the human's.
- **Bugs:** none open. **Found by the in-session reviewer and fixed:** a chip installed on a chassis that came in by the file import or DSCC entry was never tied and the inspection passed unchecked (now `create_chassis` ties it and requires it; an installed but untied chip fails closed); an open or unreported tamper loop passed under policy WARN (a chassis chip must report closed); a garbled address, unknown key id or a plate's chip froze the chassis for good (now a retry); the roadside alert said the chassis was frozen (it now says not frozen and alerts only for a real mismatch); another maker could enter a number DSCC had given; a recorded result vanished from the screen after completion; the allocation size is capped at 5000. Found and fixed while building: number-series key over 64 characters; chassis numbers expected with dashes; a stale inspection object in tests; the `chip_check` action missing from the permission map; city name hard-coded in the allocation PDF and locale strings; a 61-character SMS text.
- **Manual tests (pending, the human):** simulate a batch (`tag_sim batch --kind CHASSIS_CHIP --count 5`), allocate 3 to a manufacturer model, hand over, sign in as the manufacturer and sign, install a chip with a photo, enter the chassis, run an inspection and tap the chip (pass); tap another chip (fail, chassis frozen, DSCC and Police alerted by e-mail and SMS); open the owner's view and check only the neutral line shows; request and approve a replacement; check both languages.

## [X13.1] — 2026-12-13 — Tag security core: keys, registry, verification, simulator

### Added
- **App `tags`** (`backend/apps/tags/`): `crypto.py` (AES-CMAC RFC 4493, NXP AN10922 diversification, AN12196 secure dynamic messaging: decrypt the PICC block, session MAC key, truncated MAC; only the `cryptography` library, checked in the tests against the published vectors), `keys.py` (key sets from the file named by `TAG_KEYS_FILE`; test keys only while the simulator is on; a key set never prints), `verification.py` (the NFC check and the UHF check), `supplier.py` (encrypted encoding file, signed manifest), `services.py` (batches, issue, bind, block, unblock; all audited), `simulator.py` and `manage.py tag_sim` (good and bad taps: wrong MAC, replay, counter backwards, tamper open, jump, unknown UID, foreign key; UHF wrong answer or none).
- **Tables** `tags_tagbatch`, `tags_tag`, `tags_tagevent` (append-only), migration `tags/0001_initial_registry` (applied, reversed and re-applied).
- **API** `/api/v1/tags/`: `options/`, `batches/` (+ `export`, `import-manifest`, `close`), `tags/` (+ `block`, `unblock`), `events/`, `verify/nfc/`, `verify/uhf/`. A NFC address travels in the POST body, never in a URL.
- **Permissions** `tags.view`, `tags.manage_batches`, `tags.block`, `tags.verify` and the setting right `settings.dscc.tags`; **settings** `TAG_COUNTER_MAX_JUMP`, `TAG_TAMPER_POLICY`, `TAG_CLONE_ACTION`, `TAG_ALERT_ROLES`; **events** `tag.clone_suspected`, `tag.tamper_open`; bilingual messages `TAG_*`.
- **Officer page** "Tags and chips" (Administration): batches (order, encoding file, manifest import, close), tags (search, filters, block and unblock with a reason, history), history of checks, and a "check a tap" form; bn and en.
- Docs: ADR-X111, `docs/SECURITY.md` "X13.1 Tag keys" (ceremony, rotation, incident steps), `docs/HARDWARE.md` (new), `MANUALS.md` §29.

### Changed
- Production env (`docker-compose.prod.yml`, `.env.prod.example`) passes `TAG_KEYS_FILE` and `TAG_SIMULATOR_ENABLED` (default off); production settings refuse the simulator unless `TAG_ALLOW_SIMULATOR=true` is also set (a demo install).

### Database (migrations: tags/0001_initial_registry)
- One live tag per kind per chassis or plate (partial unique constraint); a tag is bound to both a type and an id or to neither (check constraint).

### Known gaps
- **Gaps:** the UHF challenge answer uses a documented test scheme, not the ISO 29167-10 framing (until the hardware acceptance test, X13.5); the key file "encrypted at rest" and its read-only mount are a deployment requirement, not code; no `/t/…` landing page yet (X13.4); chassis and plate binding and the inspector and police role grants come in X13.2 and X13.3; **UHF is simulator-grade until X13.4:** the challenge comes from the reader, so only a repeat of the same challenge is caught (a recorded exchange replayed in turn would pass), and a wrong answer or a copied EPC flags and alerts but never blocks; the alarm events `tag.clone_suspected` and `tag.tamper_open` are in the notification catalogue (in-app only, to the CRO and the police administrator by default, editable in the rules; no SMS or e-mail text; `TAG_ALERT_ROLES` is only a payload hint) until X13.5; an unmeasured tamper loop (`II`, no letters) is not a failure; a key file readable by group or other only logs a warning; the batch import saves tags one at a time (slow for 100 000); the verify endpoint takes any chassis, plate or body id in the context without a zone check (X13.2 and X13.3 add the scope); the block-on-clone default lets an insider with an old link block a real tag (setting `TAG_CLONE_ACTION=FLAG` removes it).
- **Bugs:** none open. Found by the in-session review and fixed: a garbled UHF answer blocked a plate; a known EPC with another TID was not caught; a chip bound to another kind of object passed a context check; `select_for_update` also locked the batch row (now `of=self`); the Django admin could delete history (now read-only); a non-ASCII manifest signature gave a 500; UHF ids of other lengths were accepted; importing a manifest unblocked a blocked blank tag. Found and fixed while building: an unordered batch list after annotate; an invalid UUID filter returning 500; the verify endpoint answering 403 (not 405) on GET (fail-closed, tested).
- **Manual tests (pending, the human):** `manage.py tag_sim batch`, then a good tap and each bad tap with `--verify` (expect: good = PASS; `wrong_cmac` and `backwards` = FAIL and the tag blocked; `replay` = FAIL, not blocked; `tamper_open` = FAIL; `jump` = PASS with a flag); open the Tags page in both languages and block and unblock a tag with a reason; the real chip and key ceremony is done by the human only (the AI never sees keys).

## [X12.7] — 2026-12-13 — All styles end to end, print, docs

### Added
- **The whole browser suite in one style:** `make e2e-style STYLE=nothi|poth|classic FULL=1` (`infra/scripts/e2e-style-full.sh`) sets the style as the default look for everybody and turns user switching off, runs every spec, and puts the two settings back when it ends (a trap, also on failure). `SPECS="e2e/a.spec.ts …"` limits it. Without `FULL` the target still runs only the smoke walk.
- **Print:** an `@media print` block in `ui-styles.css` for City File and Path: black on white, no bars, tabs, filters, action rows, inbox list, toasts; pages and panels flow as blocks (Chrome does not split grid items, which left blank pages), rows and notes are not split, table heads repeat. `e2e/print-style.spec.ts` checks A4 width and print media in the three styles (no sideways scroll, white page, the shell hidden).
- **Pictures:** `docs/images/ui-styles/<style>-<dashboard|register|file|citizen>.webp` (12 images, 500 KB in all), taken by `e2e/style/screens.spec.ts` (runs only with `E2E_SHOTS=1`).
- `DEPLOY.md` §23 (setting the default look on the VM, trying `?ui=`, recolouring, the homepage, **`appearance.css` must not be cached by a front proxy longer than its ETag allows**, the full-style runs).
- Path: the revenue figure is a tile under the "আদায়" tab (inside the "মূল সংখ্যা" region), opening the same paid-invoice drill-down as the other looks (it had no entry in Path).

### Changed
- **First visit:** `UiStyleProvider` holds the page back (at most 1.5 s) until the appearance answer arrives when nothing is cached and there is no `?ui=`, so a first-time visitor never sees classic and then a swap that remounted the page and dropped what they had typed (sign-in callbacks, the sign-up form). A unit test covers it.
- Citizen wizard (`ApplyWizardPage`): its fixed back/next row sits above Path's tab bar on a phone and the page leaves room for both (the tab bar covered the "সংরক্ষণ করে এগিয়ে যান" button).
- Module and page tabs of Path and the page tabs of City File's citizen shell no longer shrink (their labels overlapped); City File's citizen tab row is hidden below 640 px where the bottom bar is shown. The services heading on both citizen homes links to the chooser (`/apply`), as the classic home's "নতুন আবেদন" button does. The narrow City File avatar has its own test id (two menus were drawn with the same one).
- **Specs, by role and label, not by classic classes** (never loosened; each new branch is by style): `getByRole('navigation').first()` (Path draws two navigations); `APPROVE_BUTTON` (classic "অনুমোদন", Path "অনুমোদন করে পাঠান", City File "স্বাক্ষর করে পাঠান"); `openFolderTab` (City File keeps a file's documents and payments in folder tabs); `officerMenu` (Path keeps the whole menu in the ☰ drawer); the dashboard headline, the colour skins and the user name (accessible name) are checked per style; the citizen greeting of Path (by the time of day); `main` instead of `navigation` on a phone-sized officer page; the two switching specs (`ui-style`) run only in the ordinary and classic runs.

### Gaps
- The "citizen home under 1 MB on a phone profile" check is still not automated (the dev server serves unbundled modules); to be measured on the production build with the phone profile (`make build-fe`, the sum of the files the home loads); the photo is 62 KB and the fonts of a style load only when it is on.
- Print was checked as PDF pages of an application in City File and Path, not every register and receipt screen one by one.
- Deploying to the VM and showing `?ui=poth` there is the human's step.

### Bugs found by the full runs and fixed
- Path: tab labels overlapped (flex shrink); the wizard's buttons hidden by the tab bar; City File citizen tabs overlapped on a phone; two `user-name` test ids in City File's header; sign-in callbacks and forms remounted by the first-visit style swap; Path had no revenue entry.

### Manual tests
- Show the three looks to two colleagues who know none of them and note which looks most like a professional product; recolour Path's primary to DSCC's red in the editor, publish, check a phone, restore; process an application with the keyboard in the Path inbox. Result: pending (human).

## [X12.6] — 2026-12-13 — Citizen portal and homepage in nothi and poth

### Added
- **Citizen home in Path** (`features/poth/CitizenHome.tsx`, branch in `apps/citizen/pages/HomePage.tsx`): a greeting by the Dhaka time of day, the yellow **"এখন আপনার কাজ"** card (the X9.4 next action: deadline at the top right, one charcoal button; the profile card while the profile is incomplete), the **journey** of that application as a vertical line (done charcoal, current yellow, to come hollow), the photo on a yellow block, small cards (my e-rickshaws, cases, dues) and the four "নতুন আবেদন" tiles with line circles that open `/apply?kind=…`.
- **Citizen home in City File** (`features/nothi/CitizenHome.tsx`): the ticket (application number and next step), the route line, a three-cell ledger (applications, e-rickshaws, dues) and the services as a numbered list.
- `Journey` (`features/citizen/components/Journey.tsx`): the tracker's stages as a line, used by the home and by `Tracker` under nothi and poth (classic keeps its list; test ids `tracker-steps`, `data-progress` and `aria-current` are the same). `NextStepBox` has a `tone` (`now`, `ticket`); `useCitizenHome` (one place for the hooks the home reads: actions, applications, tracker, vehicles, dues, cases).
- Other citizen pages (application detail, payments and fines, vehicles and licences, wizards, profile) take both styles through tokens and CSS: `data-portal="citizen"` on the shell, buttons, fields and selects at least 44 px high.
- **Photo:** `docs/images/erickshaw.png` (6 MB) as a 720 px WebP with transparency (62 KB) in `frontend/src/assets/` and `homepage/assets/`; the original is not bundled.
- **Homepage** (`homepage/`): `js/ui.js` (loaded first in every page) picks the style: `?ui=` (kept for the tab), else the administrator's default from `GET api/v1/core/appearance/` (same origin), else `HOME_UI` of `config.js` (new environment variable, default `classic`); it adds `css/poth.css` or `css/nothi.css` and then `api/v1/public/appearance.css`, so a published look reaches the homepage too (X12.2 gap closed). Poth: charcoal hero, headline with a yellow second line (`hero.title2`, hidden in classic), the photo on a yellow block, a road-marking strip, "আপনি কী করতে চান?" as large rows with line circles. Nothi: paper hero with a sindoor line, ruled numbered services. Self-hosted fonts (Anek Bangla, Archivo, Tiro Bangla) in `homepage/assets/fonts/`. Same pages and content.
- Tests: `features/citizen/citizenStyles.test.tsx` (next-action card and journey per state in both styles, the four tiles, tracker in all three), `e2e/homepage-style.spec.ts` (three styles: same cards and links, 360 px without sideways scroll, style kept across pages), `make homepage-check` (new key `hero.title2` in both languages).

### Changed
- `e2e/style/smoke.spec.ts`: the citizen heading accepts Path's greeting (it greets by the time of day) and checks the new home exists (the old assertion looked only for "স্বাগতম").

### Docs
- `docs/UI_GUIDE.md` §1a, ADR-X109, `MANUALS.md` §27, `DEPLOY.md` (`HOME_UI`), `.env.example`, `.env.prod.example`.

### Gaps
- The "citizen home under 1 MB on a phone profile" check is not automated: the dev server serves unbundled modules, so it needs the production build (measure `dist` with the phone profile in the X12.7 pass). The photo is lazy and 62 KB; the three fonts of a style load only when that style is on.
- The homepage's first paint uses `HOME_UI` until the appearance API answers (a short flash when the administrator's default differs); the Appearance editor's colours for the homepage are the tokens `--bg --surface --ink --line --radius --signal --top`, not every homepage colour.

### Manual tests
- Open `…/citizen/?ui=poth` and `?ui=nothi` after signing in: the next-action card, the journey, the four tiles; the homepage at `/?ui=poth` and `/?ui=nothi` on a phone. Result: pending (human).

## [X12.5] — 2026-12-12 — Poth officer screens

### Added
- **Path dashboard** (`features/poth/`, `DashboardPage` branch): a crumb with the weekday and date, a greeting for the Dhaka time of day, the filter bar, a **StatRow** (the officer's own work in the signal colour, then registered, eligible and in review: the same numbers and drill-downs as `KpiRow` through `kpiItems`, a sparkline on registered), sub-tabs (today, pipeline, zones, collections), **"আবেদনের পথ"** (the steps of one service as the stations of a transit line, waiting count over each, mean wait under it, the busiest station yellow with a flag; a station opens the inbox at that step; vertical below 700 px), the officer's top five tasks and one line per zone.
- **Split inbox** (`PothInbox`, `TaskPane`, `/approvals` under poth): the list on the left (chips আমার / দেরি / আজ / নেওয়া যায় / সব with counts, search, items with age, number, zone dot, service and step), the selected task on the right without a page change, with a mini transit line, the review page's own panels (`RegistrationAreaPanel`, `ApplicationSections`, `Documents`, `ApplicantChecks`, history) and a **bar that stays in view** that holds the existing `DecisionPanel` (or `HandoverPanel` at the handover gate). The choice is in the URL (`?selected=<task>&view=&type=&step=&q=&page=`). Keys: **J / K** next and previous, **A** approve, **R** return; they press the bar's own buttons (`data-action`), never fire while typing, with a modifier, or while a dialog is open. Below 1000 px the list and the detail take turns, with a back button. A task that leaves the list moves the selection on by itself. The approving button reads "অনুমোদন করে পাঠান".
- **Registers with facets** (vehicles, owners, drivers, licences): a facet column with the number of rows each choice would give, chips of what is applied (✕ takes one off), status tabs with counts, a sticky table header, a column chooser kept in the browser (`DataTable` `hiddenColumns`), the licence's remaining-days bar (red at 7 days or less), and on a phone a "ফিল্টার" sheet. A facet sets the page's own filter state, so the query is the form's (tests compare them).
- **API (read only):** `GET /workflow/approval-tasks/?step=<n>`; `GET /reports/pipeline/?service=<TYPE>` adds `services` (the policies with open work), `service` and `steps` (count, mean wait, busiest), scoped like the rest of the pipeline and cached per service.
- Tests: `features/poth/poth.test.tsx` (keys, dates, StatRow = KpiRow, transit line and its link, split inbox URL, keys and stacking, facets and counts, the vehicles facet query), backend `test_approval_api.py` (step filter, transit line counts and scope), `e2e/style/poth-process.spec.ts` (two applications approved from the inbox with the keyboard; a register filtered by a facet). `workflow-helpers.reachFinalApproval` (split out of `issueFromInspection`).

### Changed
- `DecisionPanel`: buttons carry `data-action` (approve, reject, return) and the approving label differs under poth. `Documents` and `ApplicantChecks` moved from `TaskReviewPage` into `ReviewPanels` (no change on screen).

### Bugs
- Found by the new test and fixed before commit: the vehicles page used `digits` before it was defined (a crash under poth only).

### Docs
- `docs/UI_GUIDE.md` §1a, ADR-X108, `MANUALS.md` §26, `docs/API.md` (regenerated).

### Gaps
- Profiles and reports get the poth panels through CSS only (definition lists, sticky bar); no new layouts. New gate pairs for the X12.5 colours (zone lines, yellow on the dark bar) are not in the contrast gate yet. Facet counts are one request per choice (zones, wards): fine for the current masters, a counting endpoint is the follow-up if a list grows past a few dozen choices. The independent ★ review is owed at the end of X12.

### Manual tests
- Open `…/officer/?ui=poth`, check the dashboard numbers against `?ui=classic`, click the busiest station, work through two tasks with J, K, A, R, resize below 1000 px, filter the vehicle register with the facets and compare with the classic form. Result: pending (human).

## [X12.4] — 2026-12-12 — Nothi officer screens

### Added
- **Dashboard in nothi** (`DashboardPage` branch on `useUiStyle()`): a kicker with the zones in scope, a greeting for the Dhaka time of day, and a **lede sentence** built from the numbers (`lib/lede.ts`; none, one and many, Bangla and English). `Ledger` replaces `KpiRow` (same data and drill-downs: both read `lib/kpiItems.ts`); `MyDesk` ("আমার টেবিল": my open tasks as a register with file number, applicant and zone, service, the step as a stamp, the age in days with late ones in sindoor; tabs all / overdue / due today); `ZoneBars` (registered against quota); `InkBars` (14 days of new registrations, today in sindoor); the activity feed stays.
- **File view** (`features/nothi/FileView.tsx`, `stepOf.ts`): `FileHead` (file number, service line, meta, a round stamp "ধাপ n / m"), `FileFolder` (accessible tablist; empty folders are not shown; the page can choose the tab it opens on), `NoteSheet` (numbered notes from the workflow), `DecisionBox`. Used by the officer review (`/approvals/:id`: tabs file, documents, checks, inspection, payments, progress, history; it opens on the inspection tab when the step needs one), the application page (`/applications/:id`) and, as a file head, the licence-application review. The decision box holds the existing `DecisionPanel`, so it offers exactly the moves the API gave; in nothi the approving button reads "স্বাক্ষর করে পাঠান" (same action, same confirmation).
- **`FilterSentence`** on vehicles, owners and drivers (`PersonListPage`) and licences: the filter as a sentence ("দেখান: ব্যক্তি, এনআইডি যাচাই … লেখা মিলবে …") bound to each page's own filter state, so it sends the same query as the classic form. (Garages and cases have no filter form to turn into a sentence.)
- CSS (`ui-styles.css`): plates bordered and numbers in the number face (`PlateBadge` has `data-slot="plate"`), plain register tables with a heavy head rule, and `--chart-main: var(--ink)` so charts draw in ink (`readChartTokens` reads `--chart-main`, falling back to `--brand`).
- Tests: `features/nothi/nothi.test.tsx` (Ledger = KpiRow, lede in both languages, `FilterSentence` query equals the form's, stamp, hidden empty tabs, decision box actions); `e2e/style/nothi-process.spec.ts` (one application to issuance in nothi; runs with `make e2e-style STYLE=nothi`).

### Changed
- `KpiRow` builds its tiles from `kpiItems` (no change on screen). `DecisionPanel` reads the style only for the label of the approving button.

### Follow-up fixes (same day, gaps from X12.2 to X14)
- The licence-application review is a file view in nothi (folder tabs: file, documents, checks, payments, history; the task's moves in the decision box); its sections are now constants shared by both layouts (classic unchanged, its tests untouched).
- Documents are paper tiles with a tick when verified (CSS on `data-slot="doc"`); the note sheet lists the steps still to come, faded.
- `radioKeys`: arrow keys move between the radio-style buttons of the appearance editor (X12.2 gap). The assistant button and window sit above poth's bottom tab bar on a phone (X12.3 gap). `DEPLOY.md` §22: the proxy must not cache `appearance.css` (X12.2 gap). A test that the cases on the officer assistant's person card follow the officer's police division (X14 gap).

### Docs
- `docs/UI_GUIDE.md` §1a, ADR-X107, `MANUALS.md` §25, `DEPLOY.md` §22.

### Known gaps
- Garages, charging points, parking areas and cases are lists without a filter form, so no sentence there; profile and report pages take the style through the tokens, chart palette and table rules only (no layout of their own); documents are tiles, not picture thumbnails.

### Manual tests (for the human)
- `?ui=nothi`: dashboard (numbers equal classic's), a register's sentence filter, an application and a review file at 1440 and 360 px; process one application with "স্বাক্ষর করে পাঠান". Result: _pending_.

## [X12.3] — 2026-12-12 — Shells for nothi and poth

### Added
- **Poth officer frame** (`shared/layout/PothOfficerLayout.tsx`): a 58 px charcoal bar with the logo, the modules as tabs (yellow underline on the active one; the approvals count as a yellow pill), the command search, notifications, language and an avatar (yellow initial, opens the profile) with the style button and sign-out; under it a white sub-header with the crumb (module and Bangla date), the page title in the heading font and the module's pages as underline tabs. Below 820 px the modules move into a slide-in drawer opened by ☰.
- **Nothi officer frame** (`NothiOfficerLayout.tsx`): a dark ink rail of text with module headings and a marigold bar on the current page; a paper top bar with the Bangla and the English date, search, language and user; a drawer below 900 px; the user box shrinks to the avatar below 640 px.
- **Citizen frame** (`CitizenShell.tsx`): poth has a white bar with the logo, pill navigation and the avatar, and a bottom tab bar of five on a phone; nothi has a paper bar over a ruled line of text links. Links show for a signed-in citizen only; the pages are `citizenNav.ts`.
- `ShellDrawer` (a sheet: focus trapped, Escape closes and returns focus, closes on navigation), `OfficerNav` (text menu used by the rail and the drawers), `officerShell.ts` (`useOfficerGroups`: **one menu for all three styles**, filtered by the same permissions; `useActiveModule`; `usePageTitle`).
- The command palette (`GlobalSearch`) also finds the menu's **pages** by name when a shell passes them (`pages`, `variant="bar"`); classic passes none and is unchanged.
- `formatBanglaCalendar` / `banglaDate` (`shared/i18n/banglaCalendar.ts`): the revised Bangladesh calendar, tested for 14 April, 15 and 16 November, 10 December, the turn of the year and a leap year.
- The field app carries `data-portal="field"`: larger type in nothi and poth. Footer: the style switch in the new officer frames (the skin switch stays classic's).
- Tests: `shared/layout/shells.test.tsx` (frame per style, **the same menu items per role in all three styles**, palette keyboard flow, drawer focus trap and Escape, citizen frames), `banglaCalendar.test.ts`, `e2e/style/shell.spec.ts` (four widths with no sideways scroll, navigation by bar, rail or drawer, Ctrl+K).

### Changed
- `OfficerLayout` and `CitizenLayout` choose the frame by style; the classic code is the old code, moved into `ClassicOfficerLayout` / `ClassicCitizenLayout` without change. `UserMenu` has a `compact` form. `e2e/helpers.ts` `loginAsOfficer` and the style smoke spec take the first navigation (the new frames have two).

### Docs
- `docs/UI_GUIDE.md` §1a (shells), ADR-X106, `MANUALS.md` §23.

### Known gaps
- Login, 403, 404 and offline pages take the style's colours and fonts through the tokens only; no layout of their own. Page actions in the poth sub-header: pages still place their own buttons. The assistant widget can sit over the citizen tab bar on a phone. Bell counts besides approvals are not shown as module pills.

### Manual tests (for the human)
- Every portal (officer, citizen, field, login) at 1440, 1024, 768 and 360 px in nothi and poth: no sideways scroll, menus complete. Result: _pending_.

## [X12.2] — 2026-12-12 — Appearance editor in Master settings (চেহারা ও রং)

### Added
- `AppearanceTheme` (`core_appearance_theme`): per style a draft (one per author), the published look (one per style, DB constraint) and archived versions, numbered when published. Built-in values (`theme_tokens.DEFAULTS`) apply until something is published; nothing is copied into the database for a style nobody edited, and a published look stores only the values that differ from the built-in ones, so later changes to the built-in rest still reach users.
- Server-side rules (`core/theme_tokens.py`): 24 tokens (18 colours `#RRGGBB`, radius 0–18 whole px, three fonts from a fixed list of six bundled fonts, text size normal/large). A hex colour, a whole number and a font id are the only things that can reach CSS; unknown tokens, `red`, `#FFF`, `url(...)`, strings with `;`/`}` and non-integers are refused with `THEME_INVALID`. The CSS is re-validated when it is rendered, so a hand-edited row cannot inject either.
- Contrast gate: 14 pairs (text on page, cards and selected rows, muted text on cards and page, links and error text, top bar, side menu, current menu item, button text, signal button at 4.5:1; approved/in progress/rejected colours on cards at 3:1, WCAG 2). Publishing is refused with `THEME_CONTRAST` and the failing pairs; a pair of the style's own built-in colours is never held to the minimum (classic's amber is 2.95:1 and ships), any change to either colour is.
- API: `GET /core/appearance/themes/`, `PUT …/themes/{style}/draft/`, `POST …/publish/`, `GET …/history/`, `POST …/restore/` (restore copies an old version into the caller's draft). Public `GET /public/appearance.css` (ETag, `Cache-Control: public, no-cache`, cached in the server cache and cleared on publish); `?draft=<id>` returns the author's own draft (private, no-store; 404 for anyone else). `GET /core/appearance/` also names the fonts a published look uses.
- Permissions `appearance.manage` (page: draft, history, restore) and `appearance.publish` (action); both go to the super admin and the DSCC admin. Every draft save, publish and restore is audited with the old and new tokens.
- Editor at *Master settings → Appearance* (`/settings/appearance`): default look and "users may choose" (the X12.1 settings), a picker and hex box for each colour, font, corner and size controls, a live preview (an officer page and a citizen card in the chosen values), the contrast list with the same numbers the server checks, reset to defaults, keep as draft, publish (off while any pair fails), version history with restore.
- `<link rel="stylesheet" href="…/public/appearance.css">` in the officer, citizen and field `index.html`; `--font-size-base` token (15 px classic, 15.5 px nothi/poth, 17 px "large"); per-font loaders (`src/shared/style/fonts/loaders.ts`) replace the two per-style font modules, and a font a published look names is fetched on demand.
- `make check-theme` (in `make ci`): `scripts/check_theme_defaults.py` fails when the server's built-in values differ from the palettes in `tokens.css`.
- Tests: `backend/apps/core/tests/test_x122_themes.py` (57 with X12.1's), `frontend/src/features/appearance/appearance.test.tsx`, `e2e/appearance-editor.spec.ts`.

### Review (in-session `phase-reviewer`, no high findings)
- Fixed: a trailing newline passed the hex check (`fullmatch` now); three readability pairs were missing; two administrators publishing at once could end in a 500 (per-style advisory lock); a publish froze the whole look (now only differences are stored); a reader racing a publish could cache the old CSS for an hour (60 s limit); the ratio was rounded before the decision; one unreadable stored row would have broken everyone's stylesheet (skipped and logged); `?draft=` needs a signed-in author; restore is noted in the audit row. `appearance.manage` is an action permission so the read-only auditor does not get it.
- Left, recorded: arrow-key movement on the two radio-style button rows (Tab and Enter work); the Logo tab links to the settings hub, not the city page.

### Changed
- Existing tests moved with their rule: permission count 163 → 165, the public-endpoint list in `test_x101_rbac.py` (one more public path), and `test_x121_appearance.py` / `style.test.ts` expect the new `fonts` key of the public appearance payload.

### Database (migrations: core/0019_x122_appearance_theme)

### Docs
- `docs/UI_GUIDE.md` §1a, ADR-X105, `MANUALS.md` §24, `docs/API.md`, `docs/RBAC.md`, `DATABASE.md` (generated).

### Known gaps
- The public homepage does not link `appearance.css` (it has its own variables until X12.6).
- The stylesheet is revalidated by the browser on each load (ETag), not cached by nginx: a 304 is cheap, and a publish is seen at once.
- The "Logo and images" tab only points to the city identity settings; there is no second logo editor.
- Dark variants of nothi and poth stay a follow-up.

### Manual tests (for the human)
- Recolour *Path*, publish, open a second browser: the new colours show. Try a pale text colour: publish stays off. Result: _pending_.

## [X12.1] — 2026-12-11 — Style framework: classic, nothi, poth

### Added
- Settings group *Appearance* (admin only, permission `settings.dscc.appearance`): `UI_STYLE_DEFAULT` (starts `classic`), `UI_STYLE_USER_SWITCH` (true), `UI_STYLES_ENABLED` (all three). The default must be on the list, checked against the value now and every later scheduled version (`core/appearance.py`).
- `GET /api/v1/core/appearance/` (public): default, styles on offer, whether users may choose.
- `GET` and `PATCH /api/v1/iam/me/preferences/` carry `ui_style` (`""` follows the default); validated against the settings, audited (`UPDATE iam.user`; language and theme changes are audited now too). `iam_user.ui_style`.
- Frontend `src/shared/style/`: registry, `UiStyleProvider`, `useUiStyle()`, `UiStyleSwitch` (with a picture of each style), `StyleButton` (officer header), `CitizenStyleSwitch` (footer, profile), `UiStyleSync` (the account's choice wins after sign-in), per-style font modules; the inline pre-paint script in the officer, citizen and field `index.html`.
- `tokens.css`: `--primary-ink`, `--font-head`, `--font-num`, `--signal`, `--signal-ink`, `--line-strong`, `--tab-mark`, `--z1…--z5` (classic = today's look) and the `nothi` and `poth` palettes; `ui-styles.css`: shape and type of buttons (new `signal` variant), inputs, tabs, dialogs, sheets, `StatusChip` (pill with a dot / stamp), `PageHeader` (optional `kicker`), `DataTable`, empty and error states, focus rings.
- `make e2e-style STYLE=classic|nothi|poth` (`e2e/style/smoke.spec.ts`: sign-in, dashboard, a register, an application, citizen home with `?ui=`); `e2e/ui-style.spec.ts` (classic downloads none of the new fonts, `?ui=` restyles, a choice follows the officer to another browser).
- New packages, fonts only: `@fontsource-variable/anek-bangla`, `@fontsource/noto-sans-bengali`, `@fontsource-variable/archivo`, `@fontsource/tiro-bangla`, `@fontsource/ibm-plex-mono`.

### Changed
- `--font-sans` is in a plain `@theme` block (not `inline`) so a style can replace it; the value is unchanged.
- The skin switch and `dark:` styles apply under classic only; toasts and charts follow the style.
- Existing tests moved with their rule: the permission count 162 → 163 and the public-endpoint list in `test_x101_rbac.py` (one new public path). No other test changed.

### Database (migrations: iam/0024_user_ui_style)

### Docs
- `docs/UI_GUIDE.md` §1a, ADR-X104, `MANUALS.md` §23, `docs/API.md`, `docs/RBAC.md`, `DATABASE.md` (generated).

### Known gaps
- Layouts are the classic ones in all three styles (X12.3 on); the homepage has no per-style stylesheet yet (X12.6); the Keycloak sign-in pages are not styled.
- Classic shows two new controls (the officer's palette button, the citizen footer's "Look"), which is the feature; otherwise its CSS is untouched.
- Dark variants of nothi and poth: follow-up (as the prompt says).

### Manual tests (the human)
1. `…/officer/?ui=poth` and `?ui=nothi`: the whole app changes colour, type and shape, nothing is broken (look at a register, a form, a dialog, a map page).
2. Master settings → Appearance: set the default to Path, sign in with another account: Path. Take Path off the list: the switch loses it, a user who had it sees the default.
3. Pick a look as an officer, sign in from another browser: the same look. Same as a citizen (footer).

## [Phase X14] — 2026-12-13 — Assistant limits (closed)

Tag `phase-X14`. One sub-phase, X14 (2026-12-11, ADR-X103): the citizen assistant answers only with the caller's own data or the public bank, and every other request for a record gets one fixed sentence; the officer assistant looks up by role and zone, audited, in the officer portal's own endpoint.

### Exit check (2026-12-13)
- Citizen red-team suite: `test_the_red_team_list_gets_nothing_and_cannot_tell_what_exists` asserts at least 60 asked messages (8 identifiers × templates × real and invented, plus phrases and injection strings), the same answer for a real and an invented value, the same number of queries, and no secret in the reply. `apps/assistant` 131 passed.
- Officer lookups follow role and zone and are audited (`test_x14_officer.py`, `test_x14_scope.py`).
- `make ci` green on 2026-12-13 with X14's code in the tree (backend 4094 passed / 4 skipped, coverage 93.86 %, frontend 972 passed, build); reused, no code changed for the close.
- **Not done: the independent ★ review in a fresh session (`Refs: X14 review`), and `/audit-phase X14`.** Both are owed (ADR-X38: they run at the end of a phase, in a fresh session).

### Gaps
- A person's name, or a relative written in Latin-letter Bangla, is not recognised in a citizen's message (the reply still comes from the caller's own data or the public bank); case, invoice and receipt numbers are not looked up by the officer assistant.
- The independent review and the phase audit (above).

### Bugs
- None open. The in-session reviewer's 2 medium and 8 low findings were fixed in X14.

### Manual tests (pending, the human)
- (1) as a citizen, own status, then another demo owner's NID and registration number → one fixed sentence; (2) as a zone-3 officer, "০১৭১২৩৪৫৬৭৮ কার নম্বর?" for a zone-3 and a zone-1 person; (3) as super admin, the same two.

## [Phase X13] — 2026-12-13 — Smart plates and chassis chips (closed)

Tag `phase-X13`. Sub-phases X13.1 (tag security core ★), X13.2 (chassis chips ★), X13.3 (smart plates), X13.4 (UHF reader gateway and watch list), X13.5 (reports, alerts, manuals). ADRs X111 to X115.

### Delivered
- **Tag security core:** keys held outside the repository (key ceremony is the human's), registry of tags, verification of NFC (rolling MAC, replay counter, tamper loop) and UHF reads (proven or not), a development simulator that is refused in production unless `TAG_ALLOW_SIMULATOR`.
- **Chassis chips:** allocation within the model's quota, signed hand-over, install with a first genuine tap, check at the fitness inspection (another chassis's chip, a copy or an open tamper loop fails the inspection and freezes the chassis; the owner is told nothing of why), roadside check, replacement.
- **Smart plates:** orders, binding on arrival, the three-way check (QR, plate chip, chassis chip) that gates the handover, check levels, duplicate plate, old plates and their deadline.
- **UHF readers and the watch list:** one HMAC credential per reader (shown once), signed ingest with replay and clock checks, eight read rules, a watch list where only a person closes an event, the `reader_sim` tool.
- **Reports, alerts, manuals:** four reports (14 to 17), the `watch.hit` notification (SMS to duty officers only by setting), manuals §33, the hardware acceptance procedure.
- Tests at close: backend 4242 passed (93.92 %), frontend 995 passed; `make e2e` 89 passed, 2 failed, 1 skipped.

### Known gaps (whole phase)
- **Gaps:** **no real chip, reader or key was used: everything ran on the simulator** and no hardware acceptance test was run (`docs/HARDWARE.md` §10 is the procedure; `docs/reports/hardware-acceptance.md` is not written); UHF proof is simulator-grade until real TAM1 chips are tested; the mobile app's NFC tap (M7.1) waits on the mobile track; the independent ★ reviews of X13.1 and X13.2 and `/audit-phase X13` are owed (fresh session).
- **Bugs:** none open in X13. Open and unrelated: `e2e/homepage-style.spec.ts` fails for the nothi and poth looks when a published appearance exists (TODO.md "Follow-ups").
- **Manual tests (pending, the human):** the per-sub-phase lists in the entries `[X13.1]` to `[X13.5]` (allocate, hand over, install, inspect with the right and a swapped chip, plate order and fit, reader and watch list, the duty SMS, the four reports); the hardware test when chips arrive.
- **Needed from DSCC / the human for later:** real chips and readers, the key ceremony, the SMS provider fix for the X10.7 checks.

## [Phase X12] — 2026-12-13 — Three UI styles and the Appearance editor (closed)

Tag `phase-X12`. Sub-phases X12.1 (style framework), X12.2 (Appearance editor ★), X12.3 (shells), X12.4 (City File officer screens), X12.5 (Path officer screens ★), X12.6 (citizen portal and homepage), X12.7 (all styles end to end, print, docs). ADRs X104 to X110.

### Delivered
- Three looks, **classic** (unchanged), **City File** (nothi) and **Path** (poth), chosen by the administrator's default, the user's own choice and `?ui=` for a tab; the same data, actions and permissions in each; no backend business logic changed (settings, the user preference, the public appearance values and the theme model only).
- The **Appearance editor** (Master settings): colours, fonts and radius per look, a contrast gate enforced by the server, a live preview, versions and restore, published as `appearance.css` (ETag, `no-cache`).
- Officer screens in each look (dashboard, inbox, registers, file view, command search), the citizen portal and the public homepage in each look, print stylesheets, 44 px targets in the citizen portal, no sideways scroll at 360 px.
- Tests: unit tests per look; `make e2e-style STYLE=… FULL=1` runs the whole browser suite in one look (ADR-X110); the print, homepage and Appearance round-trip specs.

### Exit check (Part D)
- Switching (default, choice, `?ui=`) and classic unchanged: `ui-style.spec`, the style unit tests, the three full runs.
- Recolour and publish, a low-contrast colour refused by the server: `appearance-editor.spec`, backend tests of the contrast gate.
- **`make e2e` and both full-style suites green twice in a row** (2026-12-13: classic 87, nothi 87, poth 87 passed, two rounds; menus match per role in all looks, `rbac*.spec`). `make ci` green on the closing code (backend 3967 passed / 4 skipped, coverage 93.80 %, frontend 965 passed).

### Gaps
- The independent ★ reviews of X12.2 and X12.5 (a fresh session, `Refs: X12.2 review`, `Refs: X12.5 review`) and the phase audit (`/audit-phase X12`) are owed.
- The "citizen home under 1 MB on a phone profile" check is manual (production build); print was checked as pages of an application, not every receipt and register.
- Deploying to the VM and showing `?ui=poth` there; the homepage's first look is `HOME_UI` until the appearance answer arrives.

### Bugs
- All found and fixed in the phase (see each sub-phase); none open. The full runs found overlapping tabs, hidden wizard buttons, duplicate test ids, a first-visit remount and a missing Path revenue entry (X12.7).

### Manual tests (pending, the human)
- Show the three looks to two colleagues who know none of them and note which looks most like a professional product; recolour Path's primary to DSCC's red in the editor, publish, check a phone, restore; process an application with the keyboard in the Path inbox (MANUALS §25 to §28).

## [X14] — 2026-12-11 — Two assistants: citizens see only their own data, officers their portal access

### Added
- `POST /assistant/officer/message/`: lookups of a person (NID, mobile, owner or driver number, name), vehicle (registration, plate, chassis), application and licence, with the matching page's permission and zone scope; one audit row (`assistant.lookup`) per record shown.
- Citizen answers for own vehicles and licences and own appointments; officer question *find a person*.
- The officer widget says *Officer assistant* and shows example lookups.

### Changed
- `POST /assistant/message/` is removed; the citizen portal and the homepage call `/assistant/citizen/message/` (staff refused there).
- A citizen message that points at another's record, asks about a relative's records or for a list gets one fixed sentence.
- The officer's refusal is now "You do not have permission to see this information" (was "Your role may not search vehicles"; the test moved with the rule). `ASSISTANT_ENGINE` chooses the officer engine only.
- Refactors without a change of behaviour: `fleet.selectors.profile_vehicles`, `workflow.search.vehicle_matches`, `workflow.selectors.visible_applications` are now shared by the pages and the assistant.
- Unanswered questions holding a plate, chassis or application number are no longer stored, and an officer's message is never stored.

### Bugs found by the in-session review and fixed
- A name an officer typed was kept in the unanswered report.
- A role with only the fitness or enforcement page could find a vehicle by part of its number, which the portal does not offer.
- Words beside an unknown number matched an owner's name; a 10/13/17-digit chassis was read as a NID only; a number followed by টাকা/taka was read as an amount; fullwidth digits passed the own-record check; a licence status showed as a raw code.

### Docs
ADR-X103, `docs/SECURITY.md` §5d, `docs/API.md`, MANUALS §22.

### Known gaps
- A person's name in a citizen's message is not recognised; the answer then comes from the caller's own data or the public bank.
- A relative written in Latin-letter Bangla ("amar bhai er abedon") is not recognised; again only the caller's own data can be returned.
- Case, invoice and receipt numbers are not looked up by the officer assistant.

### Manual tests (pending the human)
1. As a citizen: ask your own status, then type another demo owner's NID and registration number (one fixed sentence).
2. As a zone-3 officer: "০১৭১২৩৪৫৬৭৮ কার নম্বর?" for a person of zone 3 and one of zone 1. A person is city-wide as on the people pages; the zone-1 person's vehicles are counted, not listed.
3. As super admin: the same two numbers; both with full vehicles.

## [X10.7] — 2026-12-11 — Real SMS and OTP test: tooling and fixes (live checks pending)

### Added
- `make sms-preflight` (`manage.py sms_preflight`): provider, gateway address, user, whether a key is set (never the key), OTP settings, DNS and TLS to the gateway, worker, beat (a mark left by the every-minute SMS sweep) and the last five outbox statuses.
- `SMS_ONLY_TO` (env, comma-separated mobiles): while set, a real gateway texts only these numbers, so a live test cannot reach invented sample numbers.
- `docs/SMS_TEST_CHECKLIST.md` (laptop and VM) and `docs/reports/sms-live-test.md` (results: pending).

### Changed
- `make e2e` refuses a stack that is not on `SMS_PROVIDER=mock`; the test settings pin the mock and clear the key.
- `make test-be` accepts `ARGS=`.
- `make test-be-path` runs in parallel on every CPU thread (the human, 2026-12-11; AGENTS.md §10a, CLAUDE.md).

### Bugs found and fixed
- A number that could not be read was still posted to the gateway as an empty field; it is now refused without a call. The test that encoded the old behaviour moved to the new rule (live check 6).
- With `SMS_ENABLED` off, sign-up and password reset by SMS answered "code sent" and sent nothing; they now answer `OTP_SMS_OFF` (live check 7).
- The test suite took `SMS_PROVIDER` and the key from the developer's `.env`.

### Database
No migration.

### Known gaps
- The eight live checks have not run: they need the human's phone and key.
- Two texts are still Bangla for a Bangla-language account (the set-password link; the "login mobile changed" notice, kept in X9.3's review). To be judged on a real phone.
- With SMS off, handover codes and staff-sent set-password links by SMS are still dropped without saying so.
- The setting `ADAPTER_SMS_ENABLED` is registered but nothing reads it.

### Manual tests
- The eight checks of `docs/SMS_TEST_CHECKLIST.md`: **pending**.

## [Docs] — 2026-12-10 — Next prompts and order (X12–X15, M7.1)
Documents only; no product code.

### Added
- Prompts X12 (three UI styles and the Appearance editor), X13 (smart plates and chassis chips), X14 (assistant limits), X15 (local AI for officers) and M7.1 (NFC tap), `docs/prompts/NEXT_ORDER.md`, `README_NEXT.md` and two UI mockups.

### Changed
- The order of the remaining work; X10.8 now needs X12 and X11 runs last.
- The playbook and the slash commands know X12.1–X12.7, X13.1–X13.5, X14 and X15.1–X15.3; the mobile app counts 17 sub-phases.

## [DOC1] — 2026-12-10 — Screenshots for the technical proposal and the Bangla user manual
Documentation task, not a sub-phase of Revision X. No product code changed.

### Added
- `make docs-shots` → `dist/docs-screens.zip` (git-ignored): the selected screens in English and Bangla, page 1 of six generated documents, the officer mobile app's four screens (when an Android emulator is running), `manifest.json` and `manifest.md`. It runs on a throwaway Compose project (`dscc-shots`) with mock payment and SMS; the dev stack is not touched.
- `frontend/e2e/docs/` (shot list, capture spec, setup script, manifest builder, README) and `scripts/docs/` (the mobile screens). The Playwright project `docs-shots` is not part of `make e2e`.

### Gaps
- Not captured because not built: S-37, S-38 (X13), S-39 (X15), S-40 (X12), A-05 to A-08 (the citizen app has sign-in only).
- The PDFs are one image each, not one per language (the system produces them in Bangla).
- S-06 is the citizen's profile page (the citizen wizard has no owner step); S-31 is the zone dashboard (the revenue reports have no chart); S-07 sets the per-NID rule to BLOCK for that shot only (the default accepts and flags).
- Manual test: the human looks through the images before they go into the proposal and the manual.

## [X10.5 follow-up] — 2026-12-09 — The three gaps found when X10.5 was checked against its prompt
### Added
- **Contact link on "I did not understand".** The fallback reply of a visitor and a citizen now carries a "যোগাযোগ" / "Contact" link to the homepage's contact page (`/pages/contact.html`; the widget opens it as a plain link under the deployment prefix). An officer gets the contact answer as the third suggested question instead (the homepage may be on another origin than the officer portal).
- **Homepage FAQ mode.** `homepage/js/assistant.js` (loaded by `site.js` once the content is ready; same origin, no framework, text set with `textContent`) opens the same chat for a visitor who is not signed in; links map to the homepage or the citizen portal. Strings in `content/bn.json` and `en.json` (`assistant.*`); styles in `site.css`; the corner button leaves the footer's last line free.
- **Screen for the unanswered questions:** officer menu *Assistant questions* (`/admin/assistant-questions`, permission `assistant.view_log`, DSCC admin and super admin): totals, share answered, the questions with a count.
### Checks
- Backend `apps/assistant` 96 passed (3 new: fallback link for visitor and citizen in both languages, officer chip); frontend 876 passed (4 new); `make lint` clean; `make homepage-check` ok; e2e `assistant.spec.ts` (3, one new for the homepage) and `homepage.spec.ts` (11) passed. **Full gates, 2026-12-10:** `make ci` green (hygiene, lint, migrations, backend 3851 passed / 4 skipped / coverage 93.74 %, frontend 876 passed, build); `make e2e` **79 passed**, none skipped or flaky (the 7 specs that failed on full dev garages now pass: the dev database's four sample garages were raised to capacity 200).
### Changed
- `.pre-commit-config.yaml`: the large-file hook (2 MB) exempts the human's `docs/images/erickshaw.png` (6 MB source artwork, X10.8 and M5.1), so `make hygiene` and `make ci` pass; the picture itself is untouched and still staged.
### Gaps
- No browser walk of the new screen by the human yet; the officer fallback has no link by design (two-origin deployments).

## [X10.5] — 2026-12-09 — Help chatbot without an AI model (citizen and officer, Bangla and English)
### Added
- `apps/assistant`: an `Engine` interface and the `RuleEngine` (`ASSISTANT_ENGINE=rule`); language detection (the user's choice wins), a normaliser (Bangla digits, spelling variants, stemming, synonyms, stop words), a matcher (idf overlap with a `difflib` ratio, a typing-mistake correction) and two banks of **140 questions** each (same ids; fees, limits and city words are placeholders read from the fee table, rules and settings).
- Data intents: for a citizen, next steps, status of an own application number, dues, cases, expiry dates, nearest office; for an officer, find a vehicle by registration number (Bangla or English digits, plate letter and digit groups), open tasks, today's counts. Each uses the pages' own selectors, so scope and permission are the pages'; a citizen's refusal is neutral (rule 19).
- `POST /api/v1/assistant/message/` (a visitor gets public answers only; throttled by the setting `ASSISTANT_RATE`, 30/min), `GET /api/v1/assistant/unanswered/` (`assistant.view_log`). New permission `assistant.view_log` (super admin, DSCC admin); `assistant.use` existed. Settings `ASSISTANT_ENGINE`, `ASSISTANT_MIN_CONFIDENCE` (45), `ASSISTANT_RATE`.
- The chat widget in both portals (floating button, window, chips, link buttons, typing indicator, Bangla by default, 360 px, keyboard, Escape, no third-party script); officer portal behind `assistant.use`.
- ADR-X102; MANUALS.md §22 (how to add questions); ABOUT.md.
### Checks
- Backend 3848 passed, 4 skipped, coverage 93.74 %; frontend 872 passed; build ok; lint, migrations, docs and homepage checks ok; reverse migration `assistant zero` and forward ok. `make hygiene` fails only on the human's staged `docs/images/erickshaw.png` (6 MB over the 2 MB limit), so the gates were run one by one. `make e2e`: 70 of 78 on the first run; the 8 failures were the shell spec (the floating button covered the footer: fixed, 5 rem of room in both layouts, re-run green) and 7 specs that need a garage with a free place (the dev database's garages are full; not related).
### Changed
- `iam/tests/test_admin_api.py`: the permission count is 162 (was 161); `test_x101_rbac.py`: the public chat endpoint is on the allowlist (it answers a visitor with public answers only).
### Database (migrations: assistant/0001_assistant_log)
- New table `assistant_assistantlog` (intent, confidence, matched id, language, audience, answered, text ≤ 300 kept only for an unanswered question with no long number or e-mail).
### Gaps
- ~~The homepage FAQ widget is not built~~ built in the follow-up above. The bank is edited as JSON by a developer; no screen for it (out of scope).
- Accuracy is measured on 51 sample questions per language written by the same hand as the bank (51/51 both); a real set of questions from the log will be harder. Re-measure after the first weeks of use.
### Bugs
- Open, not from this sub-phase: 7 e2e specs (`channels`, `citizen-apply`, `counter-payments`, `enforcement-qr`, `fitness-renewal`, `fitness`, `fleet`) fail on a dev database whose garages are full. Found and fixed while building: the floating button covered the footer's theme switch; the fleet search read a plate with a Bangla conjunct (`দক্ষিণ`) as a chassis number, so the assistant retries with the plate's letter and digit groups (the fleet search is unchanged); an anonymous "what should I do next" matched the public accident entry, so a visitor's question is ranked against the citizen entries too and answered with a sign-in hint.
### Manual tests (for the human)
- Citizen portal: ask 10 Bangla and 10 English questions (fees, documents, renewal, fines) and *আমার পরবর্তী করণীয় কী?* as a demo citizen with a waiting application; check the button leads to the right page.
- Officer portal: type a registration number in Bangla digits (for example a demo vehicle's) and open the result; ask for open tasks and today's counts; sign in as a role without `assistant.use` and check there is no button.
- Admin: ask something odd, then open `GET /api/v1/assistant/unanswered/` as an administrator and see it listed; type a phone number into the chat and check it is not listed.

## [Deploy] — 2026-12-09 — Live server upgraded for the mobile app
- `spectrumbd.net/erickshaw` runs commit `b38798a` (mobile sign-in clients and `/mobile` through M1.3; no migrations). Backup before it: `backups/vm/20261209_092540` on the server.

## [M2.1] — 2026-12-09 — Officer files a case (mobile app)
_Committed with targeted tests only: the full `make ci` was stopped half way and `make e2e` was not run._
### Added
- `GET /api/v1/mobile/offences/`, `POST /api/v1/mobile/cases/preview/` and `POST /api/v1/mobile/cases/` (the web's filing service and idempotency; photos as evidence). Mobile profiles list cases and warn of unpaid fines; the vehicle profile names the driver's licence.
### Database (migrations: none)

## [M1.3] — 2026-12-09 — Officer profiles (mobile app)
### Added
- `GET /api/v1/mobile/profile/<vehicle|person|licence>/<id>/` (the web's profile data and scope, bilingual sections and warnings) and `GET /api/v1/mobile/files/<id>/` (a picture's bytes under `core.files.can_access`).
### Database (migrations: none)

## [M1.2] — 2026-12-09 — Officer QR scan (mobile app)
### Added
- `POST /api/v1/mobile/scan/`, over the web QR resolver's permission (`profile.view_via_qr`), rate limit and logs; messages `BAD_QR`, `UNKNOWN_QR`, `REVOKED_QR`.
### Changed
- `fleet.qr_views._log` is now `log_resolution`, shared by both.
### Database (migrations: none)

## [M0.3] — 2026-12-09 — The server part of the mobile app
### Added
- Keycloak clients `officer-mobile` (reused, now enabled) and `citizen-mobile`, PKCE, redirect `bd.gov.dscc.erickshaw:/oauthredirect`; `GET /api/v1/mobile/health/` and `/mobile/me/`; 403 `WRONG_APP_ROLE`; development-only `KEYCLOAK_EXTRA_ISSUERS`.
### Changed
- The endpoint allowlist of `test_x101_rbac.py` has the two new endpoints (public health; one's own account).
### Database (migrations: none)
### Docs
- `docs/API.md`, `DEPLOY.md` §21, `.env.example`, `README.md`; the app's own records are in `mobileapp/`.

## [X10.6] — 2026-12-09 — VM deployment guide for `https://spectrumbd.net/erickshaw/`

### Added
- `docs/DEPLOY_VM_GUIDE.md`; a section for the VM 36.255.69.12 at the top of `DEPLOY.md`; `infra/vm/` (nginx snippet, systemd unit); `scripts/vm/` (backup, restore, rehearsal); `make up-rehearsal`, `e2e-prefix`, `down-rehearsal`.
- The mock NID portal as an opt-in production service (ADR-X99), loopback only.
- `scripts/check_prod_env.py` in `make ci`: a setting the backend reads must reach production.
- Setting `TRUSTED_PROXY_COUNT`.

### Bugs found and fixed
- Production: `PUBLIC_BASE_URL` never reached the backend, so QR codes, mail links and PDF links pointed at `localhost`.
- Production: the web image did not build (`homepage/` was excluded); live payment and key rotation settings were not passed on.
- Under a prefix: signed file links, the rate limit's client address and the homepage addresses were wrong.
- Keycloak required STARTTLS whatever `EMAIL_USE_TLS` said; a kept seed password that Keycloak had seen stopped the next start.
- The production database made a `nidmock` user with the development password.
- The release zip packed `.venv` and `.tools` (530 MB, now 14 MB).

### Docs
- `docs/reports/deploy-rehearsal.md`, `docs/DEPLOY_SPECTRUMBD.md` (blockers resolved), ADR-X99, ADR-X100, `NEW_DEPLOY.md` (pointer).

### Known gaps
- Nothing has been run on the VM. Its facts (free ports, memory, whether outbound mail is still blocked) are unchecked. `officer-mobile` redirect under the prefix is unchecked.

## [X10.4] — 2026-12-09 — demo data in its own container; the administrators always seeded

### Added
- `seed_demo` (`apps/core/demo_data/`): the demonstration data set built through the real services (`--scale`, `--reset` on a demo-only development database). Compose service `demo-seed` (profile `demo`, dev and prod), `make demo-seed`, `make up-demo`. The demo sheet `backups/demo-sheet.md` (git-ignored) lists logins, registration numbers, QR links, the sale codes of the free chassis and licence numbers; no passwords.
- `seed_org_admins`: the DSCC and police administrators from `DSCC_ADMIN_*` and `POLICE_ADMIN_*` when the stack starts.
- Settings `ALLOW_DEMO_SEED`, `DEMO_STAFF_PASSWORD`, `DEMO_KEEP_PASSWORDS`, `DEMO_SHEET_DIR`. A demonstration install with a real SMS gateway never texts the demo block `013000…`.

### Changed
- ADR-X97: a seeded administrator's password (the super admin's too) is **temporary and set once**; `DEMO_KEEP_PASSWORDS=true` keeps the old behaviour (permanent, set on every start). The W1.1 test moved to this rule.
- `make migrate`, `seed`, `seed-starter`, `demo-seed`, `up-demo` and `lint` run at full CPU speed.

### Database
- No migration.

### Docs
- ADR-X97, ADR-X98; README, DEPLOY §19a, MANUALS, `.env.example`, `.env.prod.example`, CLAUDE.md.

### Bugs (found by the full-scale run, fixed)
- No demo citizen could sign in: filing at the counter had already made the account, so the seed skipped the password and the verified link. The tests missed it because on-commit tasks do not run in a test transaction. Regression test added.

### Known gaps
- The annual renewal report ("Dues and overdue renewals") stays empty: a cycle opens 60 days before the first anniversary. "Renewals due" = two fitness certificates and one garage licence ending soon, written directly (the only direct writes).
- In progress: new registration, vehicle change, driving, garage, manufacturer licence and licence renewal only (no transfer, duplicate or model approval).
- BUET speedometers are not in the base stack (no official list; ADR-X98).
- Idempotency is by fixed identities, not a `demo_batch` marker; `--reset` works only when every person is a demo person.
- The production `demo-seed` service was validated as configuration only, not run.

### Checks
- `make ci` green: backend 3694 passed, 4 skipped, coverage 93.67 %; frontend 860; build ok. `make e2e` 76 passed. A full-scale run on a throwaway compose project; a repeat run changed none of 147 tables.

### Manual tests (the human, open)
- `make up-demo` on a fresh project; as admin: dashboard, map, reports; scan a demo QR; sign in as a demo citizen and a demo manufacturer.

## [X10.3] — 2026-12-09 — full audit, block A6: the workflow specs, `make ci`, `make e2e` twice (X10.3 done)

### Added
- `frontend/e2e/workflows/README.md`: the 13 workflows of the prompt §5, each mapped to the spec that proves it.
- `workflows/registration-services.spec.ts` (workflow 3): transfer (fee, consent, DSCC) keeps the plate, a duplicate plate replaces the QR, the fitness renewal says "too early".
- `workflows/homepage-to-application.spec.ts` (workflow 13): homepage card → sign-in → back on the right application.

### Changed (specs extended)
- `driving-exam.spec.ts` (workflows 4, 8): a case on the driving licence from its profile's "File case" (the QR's target), paid, reversed, FILED again.
- `manufacturer.spec.ts` (workflow 7): the quota increase is decided by a model committee (quota +10) instead of being withdrawn; a second model is applied for, tested and approved. A shared `passRun` and `MODEL_FORM`.
- `garage.spec.ts` (workflow 9): a garage with a charging point (both site checklists, two licences); a suspended licence hides the garage from the picker, reinstating shows it.
- `notifications.spec.ts` (workflow 10): the owner's SMS is SENT in the SMS log and on its page.
- `workflow-helpers.ts`: `issueFromInspection` split out of `issueViaApi`; `upload`, `approveTask`, `waitForState`, `ownerMobileOf` exported.

### Bugs
- None found in the application code in A6. Test-setup findings fixed: a manual walk's active committee made `manufacturer.spec.ts` step aside (workflows 6 and 7 silently unproven); a database without a card signatory could not print a card.

### Known gaps
- `citizen-apply.spec.ts` step 11 (workflow 1): the citizen books, the chain runs to issuance, the Blue Book and the card PDFs are checked, and the handover code from the owner's e-mail ends at COLLECTED. A development database may have no card signatory, so the spec makes the e2e officer the card signatory for the run and puts the old choice back.
- Runs (tested commit `6c39a58`): `make ci` green (backend 3681 passed, 4 skipped, coverage 93.61 %; frontend 860; build ok); `make e2e` 76 passed, then 76 passed again straight after (0 failed, 0 skipped, 0 flaky).
- X0 not re-audited in X10.3 (declined in block A1); lows of every block stay open in TODO.md. Full list: `docs/reports/audit-X10.3.md`.
- Expiry is proven by the backend (`apps/geo/tests/test_x73_licensing.py`); the browser uses a suspension.

### Manual tests
- Workflows 1, 6, 8 and 9 by hand in the browser, following `MANUALS.md` (prompt §9; the human). Result: pending.

## [X10.3] — 2026-12-09 — full audit, block A3, A4 and A5 fixes (X4–X9, H1)

### Fixed
- **A3 (X5.4):** the recorded buyer whose account link is not verified yet is refused neutrally but **never counted as a wrong guess**: their own tries cannot freeze their own chassis or alert DSCC and police (ADR-X44 point 6; caused by block A1's verified-link rule).
- **A4 (X7, high):** the per-NID limits follow the ticks of the garage application: a charging-only application takes a CHARGING place only (CHARGING was never counted; every garage application counted as GARAGE).
- **A4 (X7):** a garage or charging point counts only while its licence is live, so an expired licence can be renewed at the limit. A place with no licence keeps counting.
- **A4 (X7):** garage and charging licences carry the ward of the premises, so ward- and zone-scoped readers see them.
- **A4 (X6):** a live learner permit takes a place of the DRIVING limit (its application waits in ISSUED, which is not an open state): no second permit, no second licence.
- **A5 (X8.1):** revenue reports 1–4 offer the states their rows are in (payment received, refund paid out) instead of the invoice's states, which always gave 0.00.
- **A5 (X8.2):** `make sms-test` waits for the first try (and sends itself if no worker took the row) instead of reporting PENDING as a refusal; the provider's last cut keeps a link text whole (`SMS_LINK_MAX_CHARS`).
- **A5 (H1, high):** production: `/assets/` serves the homepage's files and falls back to the apps' bundles, so the apps' JavaScript no longer answers 404 (`infra/nginx/test.sh` checks it live).
- **A5 (H1, high, docs):** `docs/DEPLOY_SPECTRUMBD.md` §1.1: the front proxy talks to the stack's HTTPS ports (the stack redirects plain HTTP without the prefix); the missing `map $connection_upgrade` added; new blocker item 7.
- **A5 (H1):** switching the homepage language no longer shows the content twice.

- **The human's request (2026-12-09):** the super administrator opens `/officer/manufacturer/models` acting as a manufacturer. The page reads two APIs and the browser sent the act-as header only to `/fleet/portal/`; `/manufacturing/portal/` refused with "act as a manufacturer required". The header now goes to both (`shared/api/actAs.ts`; tests `actAs.test.ts`, `iam/tests/test_super_admin.py`).

### Tests changed with a rule
- `notify/tests/test_x82_sms.py` (the provider's last guard cuts at the widest limit, `SMS_LINK_MAX_CHARS`: the cut at the plain limit was the bug that broke the set-password link).
- `person/tests/test_x26_nid_limits.py` (the DRIVING breakdown has the new `learner_permits` part).
- `driving/tests/test_x62_exam.py` (the second exam is a second person's: one person holds one learner permit at a time).
- `workflow/tests/test_x32_licence_apps.py` (the warn test sets the charging limit to WARN too: it passed only because CHARGING was never counted).

### Bugs
- Found 10 (3 high, 7 medium), fixed 10; plus the super administrator's models page (fixed). Lows: TODO.md blocks A3–A5 (open).

### Manual tests
- Citizen with an unverified link types their chassis number five times: refused each time, the chassis is not frozen. Result: pending.
- Charging-only garage application, then a second garage application at garage limit 1: accepted. Result: pending.
- Reports → Revenue by application → status "Payment received": rows shown. Result: pending.
- Homepage: switch the language twice: five cards, not ten. Result: pending.
- Sign in as Super Admin → Manufacturer → Models (`http://localhost:8090/officer/manufacturer/models`) → pick a manufacturer: the models and applications show. Result: pending.
- On the VM (X10.6): the front proxy of §1.1 and a login under `/erickshaw/`. Result: pending.

### Known gaps
- `infra/nginx/test.sh` (`make nginx-test`) is not part of `make ci`.

## [X10.3] — 2026-12-08 — full audit, block A2 fixes (X3)

### Fixed
- A licence is not issued or renewed while its application, renewal or licence fee is reversed or refunded (`licence_apps.assert_fees_stand`, called from the generic issue and the manufacturer issuer); a reversed application or renewal fee flags the application `APP_FEE_REVERSED` for the officers. Paying again lets it go on. A licence already made is still returned on a repeat.
- Renewing an EXPIRED licence whose subject (or company) already holds a newer live licence answers 409 `LICENCE_ALREADY_HELD` instead of a server error.
- A checklist reading below zero is refused (a horn at -5 dB passed a max-only limit), unless the item sets a negative lower bound.
- The Settings menu and the Roles page know the DSCC driving, chassis and refund settings rights: a role holding only one of them gets the Settings menu, and "select all" never grants any `settings.*` right (`isSettingsRight`). This also closes block A6's only medium.

### Bugs
- Found 4 (medium), fixed 4. Lows: TODO.md block A2 list (open).

### Manual tests
- Reverse a paid renewal fee in Revenue, then try to approve the renewal: refused with the fee message; the application shows "Application fee payment reversed". Result: pending.
- Roles page: tick "select all" in Administration: no Settings right is ticked. Result: pending.

### Known gaps
- A reversed application fee does not send the application back to APP_FEE_DUE (no such transition in the graph): it is flagged and the issue waits for the fee instead.

## [X10.3] — 2026-12-08 — full audit, block A1 (X0–X2) (in progress: blocks A2–A6 to come)

### Fixed
- A NID can no longer be sent in a search address: the whole API refuses it (`core/nid_guard.py`) and the browser does not send it.
- Zone-scoped counter staff see and take the fees of applications without a vehicle; taking money follows the zone of `payment.record_counter`, not of `page.revenue`; a paper receipt number cannot be used twice for one payee (ADR-X96).
- Approval and issuance check the garage's licence and that the garage is in use, not only its status.
- The buyer-NID chassis claim needs a verified account link (ADR-X95).
- National hub: told when a licence is suspended, reinstated, cancelled, closed, expired or renewed. A driver card, a garage and a charging point count once with their licence.
- Blue Book: refreshed on new dues, reversed and refunded payments and overdue years; drivers and garage changed on the vehicle page show under the same number (ADR-X94).
- The SMS prefix follows the city code unless `SMS_SENDER_PREFIX` is set.
- Compose (dev and prod) now passes the SMS and one-time-code variables to the containers; before, only `SMS_PROVIDER` arrived, so the real gateway could not be set up and a demo install with mock SMS could not start (`SMS_ALLOW_MOCK`). `SMS_SENDER_PREFIX` is passed only when set. An existing `.env` or `.env.prod` now takes effect for these lines.

### Tests changed with a rule
- `person/tests/test_api.py` (a full NID in a query is refused, not "no result"); `finance/tests/test_mushak.py` (each payment has its own receipt number); `citizen/tests/test_x22_chassis_claim.py` (the buyer needs a verified link).

### Known gaps
- The city name on the homepage and the page titles is fixed text (deferred to X10.8, the human).
- Low findings: TODO.md "New from X10.3 block A1".

## [Fresh-database walk] — 2026-12-08

The dev database was emptied (backup `backups/dscc_20261208_120303.sql.gz`) and the workflows walked again in a browser.

- **Walked:** staff users and committee; manufacturer licence, model, chassis, sale; garage licence; registration **without a driver**, fitness, approvals, handover; a driver named later; police case and fine; driving licence with a fail and a retake; duplicate Blue Book; suspend and reinstate; permission sweep; every menu page of 18 staff and 4 citizen accounts at 1280 px and 390 px.
- **Fixed:** the automatic "chassis free" check showed **failed** on every submitted registration; an approver without "view all" saw "something went wrong" right after approving; duplicate plate, Blue Book and cancel requests showed the officer **no reason and no GD number**; raw status codes on profiles and the manufacturer report; raw key for the undecided-fee flag; the driver could not be named without a driver profile; two requests refused to users without the right; geography tabs scrolled the page on a phone; offence spelling (migration `enforcement/0011`).
- **Changed:** every role covers all zones by default, now also the seeded dev users (`approver.z1@` stays limited); "Add person" removed from Driver profiles (ADR-X91). No "BRTA" anywhere; person fields renamed `other_licence_*` (migrations `person/0009`, `notify/0008`; ADR-X90). The police verify nothing of DSCC's; DSCC staff keep their rights during a police stage (ADR-X88, narrowed).
- **Tests changed with the rule:** `test_seed_dev_users` (all zones), `PersonListPage.test` (no add button on Drivers), the Bangla-PDF assertions (ADR-X89), the driver-profile expectations and e2e specs (ADR-X89, X90).
- **Decided (ADR-X92):** factory visit done and checklists only after the committee approves the documents; police GD number compulsory for a lost plate or Blue Book; licence holders told of suspension, reinstatement and cancellation, with the reason (three new events). Inspection date and Mushak serial unchanged.
- **Temporary (ADR-X93):** System setting `DEMO_ANY_INSPECTION_DATE`: past times and early completion of inspections, visits and exam bookings, for demonstrations; ignored by the production settings; slot lists also show begun and past times while it is on (targeted tests only). Switch it off before go-live.
- **Tests changed with the rule:** "lost" requests in the request, billing, self-paid and case tests now give a GD number; e-mail event count 90 → 93; the request dialog test.
- **Gaps:** TODO.md "Fresh-database walk". **Manual tests:** the human repeats `MANUAL_TESTING.md`.

## [Decisions and papers] — 2026-12-08

- Police stages no longer verify DSCC documents; the police inspector reads cases; the garage site visit stage needs the visit and passed checklists; the Blue Book cover no longer says registration is free (ADR-X88).
- All PDFs in Bangla only; no BRTA line; garage and charging licences print premises and owner; `manage.py remake_pdfs` (ADR-X89).
- A driver profile is created by a submitted driving licence application only; vehicle drivers need none; profiles without an application are flagged (ADR-X89).
- Tests moved to the new rules (reasons in ADR-X88/X89): case rights of the police inspector, site visit approval, BRTA line, driver profile creation and assignment.

## [Manual testing] — 2026-12-08

- Added `MANUAL_TESTING.md` (end-to-end guide by role, no passwords) and then walked every flow in a real browser: users, committee, manufacturer licence and model, chassis and sale, garage licence, e-rickshaw registration with fitness and handover, police case and fines, driving licence with a failed and a passed exam. Test users are in the git-ignored `MANUAL_TEST.md`. No migration, no new permission, no new setting.
- **Security fixes:** a manufacturer login could read the city dashboard (ADR-X85); cached dashboard answers could show revenue to a user without the right, and shared map and zone answers across scopes (ADR-X87).
- **Blocking fixes:** garage inspector and driving examiner could not finish their own stage (ADR-X84); an owner who signed up by e-mail had no contact, so the handover code could not be sent (ADR-X87); the handover started on SMS even with no mobile; **Record an absence** appeared only after a score sheet was signed; booking an exam did not show the score-sheet button until a reload.
- **Other fixes:** zone and ward lists for dashboard holders (ADR-X86); the driving applicant was told "done" with the exam still to come, and the exam date and place were missing (ADR-X87); the exam and garage-visit lists showed state codes and applications that were not waiting (the exam list now holds only those at the exam stage; the `/driving` list test is new); untranslated names (garage papers and options, missing chassis fields, battery type, NID check result, missing registration paper, exam result); an empty optional controller number read "does not match"; year written `২,০২৬` and Latin digits on Bangla pages; a needless 403 when a police inspector opens a vehicle profile.
- **Tests changed with the rule:** `test_x94_next_action` (a driving application in `ISSUED` without a driving licence now waits, ADR-X87), `drivingExam.test.tsx` (Bangla digits), `OfficerLayout.test.tsx` (ADR-X85), the role matrix (ADR-X84).
- **Gaps and open findings:** TODO.md, "Follow-ups" → "New from manual testing". **Manual tests:** the human repeats `MANUAL_TESTING.md`.

- **Homepage:** the DSCC emblem (`homepage/assets/logo.png`) replaces the round "DSCC" text in the header of every homepage page, with a Bangla and English description. Checks: `make homepage-check`, e2e `homepage.spec.ts` 11 passed.

- **Checks (all of the above):** `make ci` green (backend 3605 passed, 4 skipped, coverage 93.61 %; frontend 847; build); `make e2e` 73 passed, 1 skipped, and the skipped `manufacturer.spec.ts` passed on its own afterwards. Review: self.

## [X10.2] — 2026-12-08 — All ports from `.env`; the mock NID portal on its own port with a new look

- **Ports:** `CITIZEN_PORT`, `OFFICER_PORT`, `KEYCLOAK_HOST_PORT`, `NIDMOCK_PORT`, `MAILPIT_UI_PORT`, `MINIO_CONSOLE_PORT`, `MINIO_API_PORT`, `DB_HOST_PORT` (the old `*_HOST_PORT` names still work). Address lines left empty in `.env` are built from them: portals, API, Keycloak (issuer, redirects, web origins), homepage links, download links, e2e. `make ports` (also at the end of `make up`) prints them and warns about a stale line; `make up-prefix` takes the ports too.
- **No hard-coded port:** `scripts/check_ports.py` in `make compose-check` (so in `make ci`) refuses a literal `localhost:<published port>` and checks that a configuration with other ports keeps no default. Removed from Compose, nginx, scripts, settings, e2e specs and the IAM tests' issuer.
- **Mock NID portal:** published on `NIDMOCK_PORT` (8030), served at `/`; `/nidmock/…` on both portals answers 302. New look in the homepage's colours with the bundled Noto Sans Bengali, marked "মক / Mock — ডেমো ব্যবহারের জন্য": sign-in page, dashboard counts, search, record page with the hub's latest reports for that NID, themed admin; no sideways scroll at 360 px. Own cookie names; the rate limit no longer believes `X-Forwarded-For`. The backend's NID check is unchanged.
- **Tests:** nidmock 37 (tests moved to the new addresses, ADR-X83; new: dashboard, hub history, sign-in, cookies, routing, rate limit); e2e `ports.spec.ts`; `make e2e-ports` (9080/9090/9030 and Keycloak 9081, then restores): 35 passed; two homepage-config port checks in `make nginx-test`.
- **Checks:** `make ci` green (backend 3590 passed, 4 skipped, coverage 93.59 %; frontend 843 passed; build ok); `make e2e` 74 passed; `make e2e-ports` 35 passed; nidmock 37 passed; `make up-prefix` answered 200 through the proxy. Review: self.
- **Docs:** README (ports, URLs), `.env.example`, DEPLOY §20, DEPLOY_SPECTRUMBD §3, nidmock README, ADR-X83, CONTEXT_CLAUDE.
- **Bugs:** found and fixed — the IAM tests failed if Keycloak's port changed (issuer written out); `files-audit.spec.ts` and the smoke scripts had fixed ports. Open: none.
- **Gaps:** the System settings `CITIZEN_PORT` / `OFFICER_PORT` still show their registry defaults, not the running ports (nothing reads them); the "verification history" is the hub's latest report per city and kind, not a log of checks; the smoke scripts read `.env` only (an address set in the shell is not seen) and were not run; production ports are X10.6.
- **Manual tests (the human):** (1) empty the stale address lines in `.env` (DEPLOY §20), `make down && make up`, `make ports` shows no warning; (2) open `http://localhost:8030/`, sign in, search three NIDs; (3) set `CITIZEN_PORT=9080`, `make down && make up`, open `http://localhost:9080/`, sign in as a citizen, check an e-mail link says 9080; set it back. Result: pending.

## [X10.1] — 2026-12-08 — Roles and permissions: custom roles, zones, menu visibility, RBAC test

- **Built:** the Reviewer (`verification_officer`) merged into the Officer (`officer`: union of rights, rank 30; migrations `iam/0023`, `workflow/0020`, `notify/0007`, reversible through an audit-row ledger; the old role stays, inactive, and cannot be switched on again); role **default zones** (`iam/0022`: `default_scope_type`, `default_scope_ids`) shown and edited on the Roles page and pre-filled when a role is given to a user; zone names on the Users list and the user page; the Roles page gets the organisation picker (super admin), permission search, and deactivate/activate; only the super admin edits the Super admin and Admin roles; the officer home needs `page.dashboard` (otherwise the first allowed page, or the 403 page); role descriptions follow the human's names; `docs/RBAC.md` §10, the generated role matrix and the generated "permission → API operations" list; MANUALS §2A "How to create a custom role"; ADR-X82.
- **Tests:** `iam/tests/test_x101_rbac.py` (endpoint walk with a documented allowlist; the role matrix on the seeded roles and on one API operation per page; zone A/B/all-zones; the merge migration forward, twice and back; the workflow migration both ways; cache invalidation; an admin cannot edit the admin roles or give rights they lack; default zones; the copy fix); frontend `shared/layout/rbac.test.tsx` (menu per role, landing without the dashboard, 403 for a forbidden URL), `AssignmentEditor.test.tsx`, four new `RoleEditorPage` tests; e2e `rbac-custom-role.spec.ts` (custom driving role with zone 1, a new user, the menu and a Manufacturer URL); `rbac.spec.ts` now reloads before checking what was saved.
- **Endpoints without a permission, fixed:** `GET /api/v1/police/` (the DefaultRouter's browsable root answered any signed-in user; now a SimpleRouter). Every other operation names a permission or is on the documented allowlist (18 public, 22 signed-in self-service or checked in the view, the citizen portal).
- **Bugs:** found and fixed — creating a role "from an existing role" added the copied rights back after the user unticked some (`create_role`; the old e2e missed it because the page kept its own ticks after the redirect). Open: none.
- **Decisions:** the human kept ADR-R-022 (2026-12-08): `dscc_admin` keeps finance and approval rights and the administrator override; the prompt's "no finance or approval actions" for the Admin is not built.
- **Review (in-session `phase-reviewer`): PASS WITH FIXES, no high.** Fixed: the retired reviewer left the Roles list and its old assignments read `ENDED` (an inactive role's assignment); `notify/0007` depends on `iam/0023` and a switched-off reviewer rule adds no channel; `workflow/0020` moves only open tasks (finished tasks keep their role); the merge's re-run guard compares ledger and undo rows; a retired role's permissions cannot be changed; the page-by-page matrix check asserts at least one API operation per role and 72 of 82 in all; zone A/B/all-zones also on the vehicle and registration lists; tests for `notify/0007` (rename, union, inactive rule, reverse), the workflow migration on application steps and open/finished tasks and an empty run; the role editor refuses empty default zones before saving; the police-division and manufacturer scope labels in bn and en; the e2e deactivates its role. Low, open (TODO.md): a role's default scope is not checked against its organisation kind; the dashboard pipeline's `through("officer")` does not filter the step code.
- **Gaps:** the person's own "My profile" page does not list their zones (the admin user page and list do); the zone-scope check covers applications, vehicles and registrations by test and the other record lists by reading the code (invoices, cases, licences are not in the zone test); police divisions and manufacturer scopes are not offered in the role editor's default zones.
- **Checks:** `make ci` green (backend 3590 passed, 4 skipped, coverage 93.59 %; frontend 843 passed; build ok); e2e `rbac-custom-role.spec.ts` and `rbac.spec.ts` green.
- **Manual tests (the human):** (1) log in as each seeded role and look at the menu; (2) create "Driving desk Zone-1" with only driving pages and zone 1, give it to a test user, log in as them, open a Manufacturer URL directly (expect অনুমতি নেই); (3) change that role's permissions and refresh the user's page (the menu changes). Result: pending.

## [Phase X9] — 2026-12-08 — Final check and documents (closed)

Exit check: `make ci` green (backend 3540 passed, 4 skipped, coverage 93.57 %; frontend 831 passed; build ok, commit `33d8dd3`); `make e2e` run twice, 69 passed each (10 min). Tags `phase-X9` and `revision-X`.
- **Delivered:** the end-to-end check of every module (X9.1), officer-side citizen account management (X9.3), the next step and tracker for every application (X9.4), the starter data, seven role manuals and the final documents (X9.2).
- **Gaps:** 5 licensed demo garages, not 6; the starter committee has no members; manuals for seven roles; X9.4 has had a self-review and gap closing but no independent review (the phase audit covers it); `next_step` costs one query per list row; the low findings of the X9.3 review are in TODO.md; `SIGNUP_MAX_PER_IP_PER_HOUR` is 60 in `.env`, so a third e2e run within the hour fails with 429 (set 300, dev only).
- **Bugs:** none open that block the phase.
- **Manual tests:** pending (the human): X9.2 `seed-starter` on a test database, X9.3 account actions on a real citizen, X9.4 the four checks of its prompt.

## [X9.2] — 2026-12-07 — Starter data, manuals and final documents

`make ci` green: backend 3540 passed (4 skipped), coverage 93.57 %, frontend 831 passed, build ok; `make e2e` not run (the change adds no screen). 3 new backend tests (`core/tests/test_x92_seed_starter.py`).
- **Added:** `seed_starter` (`make seed-starter`, opt-in compose service `seed-starter` in the profile `starter`): through the real workflow, 20 vehicles waiting at different steps (fitness fee to collected), 10 drivers with licences (9 driving, 1 learner), 2 makers with models and chassis (two sold with codes written to the git-ignored `backend/starter_sale_codes.local.txt`), a committee, 4 cases (two fines paid); idempotent; refuses outside `DEBUG` + `PAYMENT_MODE=mock`; invented NIDs of 10, 13 and 17 digits (never 999). `MANUALS.md` §21: guides for seven roles (citizen, counter operator, DSCC verification officer, CRO and issuing officer, police inspector, manufacturer, administrators). README, ABOUT and DEPLOY say how to load it. ADR-X80.
- **Changed:** `.gitignore` ignores `*.local.txt`; the README no longer says `seed-demo` is removed.
- **Gaps:** the prompt asks for 6 garages (one with charging): a garage exists only by a licence (REVISION_X §2 item 6), so the seed uses the licensed demo garages of `seed_geo` (5) and does not make more; manuals cover seven roles, not twelve (the human's decision: narrower); the committee is formed without members (a seat needs a user who holds the seat's permission: seat them under Administration → Committees); `/phase-done X9` was done afterwards (tags `phase-X9` and `revision-X`).
- **Bugs:** none open.
- **Manual tests:** reset a test database (ask first), run `make seed`, then `make seed-starter`, sign in as three roles (an administrator, a verification officer, a citizen). Result: pending.

## [X9.4] — 2026-12-07 — Citizens see the status of every application and what to do next

`make ci` green: backend 3517 passed (4 skipped), frontend 831 passed, build ok; e2e `citizen-apply.spec.ts` passed. Backend: 9 new tests (`test_x94_next_action.py`); frontend: tracker, list line, to-do card and officer panel tests; e2e `citizen-apply.spec.ts` extended (the fee on the to-do card, the button, paying changes the next step).
- **Added:** `citizen/next_actions.next_action` (one answer for every state; ADR-X79, the mapping table in BUSINESS_RULES); `next_step` on the citizen list rows, the tracker (citizen and officer, licence applications too) and `GET /citizen/actions/`; tracker `progress` per step and `waiting_for`; the next-step box, the to-do card, the next-step line on the list, the officer's "Waiting for" panel; the tracker on the licence application page; the "Next step" sentence at the end of six application e-mails.
- **Changed:** the citizen tracker endpoint now serves licence applications too. The old `next_action` `{bn, en}` field stays as it was (the new field is `next_step`).
- **Gaps:** the text message does not carry the next step (60 characters); templates an administrator already edited keep their text, others change after `seed_templates`; the payment of a citizen's own checkout is not walked in e2e (an officer's mock payment is used).
- **Bugs:** none open.
- **Manual tests:** the four in the prompt (§10). Result: pending.

## [X9.3] — 2026-12-07 — Citizen account management (officer side)

- **Added:** the page `/citizen-accounts` (permission `page.citizen_accounts`): search by name, mobile, e-mail, application, registration or licence number, or by NID (POST); filters; CSV export (audited). One profile page per account with the tabs identity, applications, licences and vehicles, payments, cases, notifications and history. Actions, each its own permission and audited: edit details, change mobile / e-mail / username (reason; the citizen signs in with the new contact at once; the old contact is told), reset link by SMS or e-mail, temporary password (super admin only), lock / unlock (reason), sign out everywhere, relink to another person. Eight permissions, the setting `CITIZEN_ACCOUNT_CHANGES_PER_HOUR`, the audience `ACCOUNT_HOLDER` and four notification events (4 e-mail events more: 84→88; permissions 153→161). ADR-X78.
- **Changed:** the Keycloak realm allows a username change (`editUsernameAllowed=true`), which Keycloak otherwise refuses even for the admin client. Run `make kc-config` on an existing server.
- **Checks:** backend 45 new tests; frontend 7 new tests (827 in all); e2e `citizen-accounts.spec.ts` (change mobile, sign in with the new one, the old one refused, lock, unlock) green.
- **Gaps:** the independent ★ review (fresh session) is pending; the X9.1 review too. A staff account is never listed (by design).
- **Bugs:** found and fixed while building: Keycloak "read-only username" (the realm setting above); drafts hidden from the applications tab for the all-city scope.
- **Manual tests:** change a real citizen's mobile and sign in with it; send a reset link by SMS and by e-mail; set a temporary password and check the forced change. Result: pending.

## [X9.1] — 2026-12-07 — End-to-end check of every module

`make ci`: backend 3446 passed, 4 skipped, coverage 93.69 %. `make e2e` run A: 67 passed, 0 failed; run B (same hour): 6 failed with 429 (sign-up limit), closed in the second pass below.
- **Added:** e2e specs `garage`, `reports`, `accident`, `chassis-protection`; the citizen steps in `licensing.spec.ts`.
- **Fixed:** the first garage licence of a database with demo licences failed with `LICENCE_NUMBER_TAKEN` (`licensing/numbers.next_licence_no` steps over taken numbers); clock-dependent `test_xr2_review.py`; counter-collision flake in `test_services.py`; the licensing spec's cleanup (it left an active committee and made later specs skip).
- **Second pass:** `make e2e` green twice in a row (68 + 68); `SIGNUP_MAX_PER_IP_PER_HOUR` (dev-only override); `fitness-renewal.spec.ts` (early refusal); **fixed: the session-start flush fixture wiped the development database** (now wraps `django_db_setup` and refuses a non-test database).
- **Gaps:** the renewal chain after the window opens (a Police setting) is covered by the backend suite only; independent ★ review pending.
- **Bugs:** 4 found and fixed (above); none open.
- **Manual tests:** watch `manufacturer.spec.ts` headed; one citizen journey end to end. Result: pending.

## [XR-6] — 2026-12-07 — Close of the XR review pass (full `make ci` and `make e2e`)

`make ci` **green**: backend 3446 passed / 4 skipped (coverage 93.67 %), frontend 820 passed, build ok (before XR-0: 28 failed, 11 errors). `make e2e`: 62 passed, 1 red. Report `docs/reports/review-XR-6.md`.
- **Fixed:** `infra/scripts/parallel-lint.sh` used `set -o pipefail` under dash, so `make lint-be` (and `make ci`) always failed; five stale e2e specs (sign-up channel choice after X8.2, exam slots, the QR route `/q/` and the counter owner's account, the licensing spec's dead route and staff-made citizen call).
- **Gaps (as of XR-6; `licensing.spec.ts` was closed in X9.1):** the specs drain the three seed garages' places and the 60-an-hour sign-up limit (X9.1). The dev database's sample garages were raised to capacity 200.
- **Bugs:** none open in product code.
- **Manual tests:** none new; those of X2–X8.2 and H1 stay pending.

## [XR-5] — 2026-12-07 — Review of H1 (public homepage, `/erickshaw/` prefix)

PASS WITH FIXES (`docs/reports/review-XR-5.md`). **Fixed:** the citizen chooser honours the homepage card's `kind` (e-rickshaw → its page; a licence card is marked, never started); the track card opens the citizen's applications; `make nginx-test` works again and tests the generated `config.js` (set and default); the default `HOME_APPLY_URL_TEMPLATE` was mangled; unknown homepage pages show the homepage's own 404; the production bundle's API base follows `PUBLIC_BASE_PATH`; the Blockers in `docs/DEPLOY_SPECTRUMBD.md` are now honest. **Gaps:** no Medium font weight; inline styles on the 404 page blocked by the CSP; a prefixed production build and a login under the prefix are unproven. **Bugs:** 8 fixed. **Manual tests:** H1 §10 are the human's, plus one login under `make up-prefix`/a prefixed build.

## [XR-4] — 2026-12-07 — Review of X8.1, X8.2 ★ (reports, SMS) and the X8 audit

PASS WITH FIXES (`docs/reports/review-XR-4.md`, `docs/reports/audit-phase-X8.md`). **Fixed:** a one-time code (or set-password token) is erased from the SMS outbox once its row is final; the provider-fault alert hour counts from now and is claimed under a lock; OTP limits are counted and written under a per-contact lock; no SMS `Message` says SENT when SMS is switched off; production refuses `SMS_PROVIDER=mock` unless `SMS_ALLOW_MOCK=true`, an unknown provider and a non-https gateway URL; XLSX and CSV exports carry the Bangla headings. One X8.2 test moved to the new rule (it asserted the code stayed in the outbox after sending: rule 17). **Gaps:** see the report's Deferred list (per-event SMS setting not registered; X8.1 ignored filters, report 13 refunds). **Bugs:** 6 fixed, none open that is new. **Manual tests:** X8.2 §10 are the human's.

## [XR-3] — 2026-12-07 — Review of X7.1, X7.2, X7.3 (garage and charging licence)

PASS WITH FIXES (`docs/reports/review-XR-3.md`). **Fixed:** the vehicle "garage licence ended" flag now follows the licence (suspended, cancelled or ended), not the mirror column (ADR-X59 point 3); the holder gets one expiry message, not two; two missing X7.1 tests (charging ticked without its section; limits per kind). **Tests:** garage, notify, fleet, geo, licensing apps — 832 passed. **Gaps:** hand-made charging points (decision for the human), Rule 11(7) not enforced, N+1 queries on the garage map. **Bugs:** 2 fixed, none open. **Manual tests:** none new.

## [XR-2] — 2026-12-07 — Review of X6.1 ★, X6.2, X6.3 (driving licence)
### Fixed
- X6.1: the counter entry is one transaction (a refused form left a person and an application holding the per-NID place); the driving age is checked at the creation as well as the submit (ADR-X77; the counter test that expected 201 for a child now expects 422 — the rule changed, not the test's strictness); `DL_MIN_AGE` has no code default.
- X6.2: a recorded sitting ends its booking `DONE` (the retake could not be booked); a retake booking is `EXAM_SCHEDULED` again and a cancelled one goes back to `EXAM_FAILED`; the exam writes lock the application first (two sheets at once broke the cap); the exam date is bounded (`DL_EXAM_DATE_INVALID`); the exam is scoped by every exam permission; the outcome is translated.
- X6.3: migration `licensing/0009_xr2_legacy_card_validity` — a mapped old driver card keeps its own last day and is `EXPIRED` when it has passed (it had five new years and stayed ACTIVE).
- Tests that could not fail were tightened (the retired type, the old rows readable, the age message, the migration-reverse case `licensing → 0007`). The photo test's setup after ADR-X76; a `mypy` guard in `person.services`. The RBAC generated section regenerated.
### Added
- `apps/driving/tests/test_xr2_review.py` (17): the wrong role on verification, the resubmit's one invoice, the neutral DRIVING-limit refusal, the exam API's 403/404 cases, the concurrency of two sheets, the validity setting, the assignment rule with an expired and a suspended licence.
### Gaps
- See TODO "New from XR-2" (QR for mapped cards, Blue Book, NID date-of-birth mismatch, double SMS to check in XR-4).
### Manual tests
- Repeat X6.2's: fail, then book the retake from the exam page. X6.1: a counter entry with a wrong field, then corrected, is accepted.

## [XR-1] — 2026-12-07 — Review of X5.5 (manufacturer reports)
### Fixed
- Tests: production counts compared with independent database counts (sold, registered, frozen present); the row cap and `truncated` flag; citizen and permissionless-role refusals on both endpoints. Page: approved and frozen columns, translated model status.
### Gaps
- Filters and export on the fixed lists: reports 10 and 11 of the X8.1 catalogue; verify in XR-4.
### Manual tests
- None new (the X5.5 manual test stays with the human).


## [XR-0] — 2026-12-07 — Review: test-suite leaks #2 and #3

Verified, not rebuilt: the session-start database flush and the `requests.post` guard (`4fd2ea5`) are on `master`; 831 tests green across the guards, `iam`, `notify`, `person` and `reports`. **Gaps:** full-suite order-independence proof is XR-6. **Bugs:** none open. **Manual tests:** none. Report: `docs/reports/review-XR-0.md`.

## [X8.2] — 2026-12-05 — Real Bulk SMS (sendmysms.net), the OTP at registration and the text next to every e-mail

### Added
- **The real SMS gateway** — `integrations/sms/providers.py` turns `SendMySmsSender` from a stub
  that raised `NotConfigured` into a working adapter for **sendmysms.net**: a form-encoded `POST`
  to `SMS_API_URL` (the key travels in the body, never in a URL and never in a log; `GET` is
  possible but then the URL is not logged either), the answer parsed as JSON, the phone normalised
  with `iam.contact.normalise_mobile` and sent in the `SMS_PHONE_FORMAT` the settings ask for
  (`LOCAL` = `01XXXXXXXXX`, `E164` = `8801XXXXXXXXX`). The HTTP call goes through a **seam**
  (`_post`/`_get`), so the test replaces it without a new dependency.
- **The outcome of a send** — `integrations/sms/base.py` gains `SmsOutcome` (`OK`,
  `PROVIDER_FAULT`, `PERMANENT`, `RETRY`) and `SmsResult` (the outcome and the provider's own
  words). The gateway's answers are mapped: `status == "OK"` → `OK`; *"Wrong username or API-Key"*
  and *"You do not have enough SMS credit"* → `PROVIDER_FAULT` (stop retrying, tell the
  administrator); *"Incorrect phone number"* and *"Message can not be blank"* → `PERMANENT` (no
  retry); a network error, a timeout, a non-JSON answer or an HTTP 5xx → `RETRY`.
- **The real outbox** — `notify.SmsMessage` (the migration `notify/0005_x82_sms_outbox.py`) is one
  row per text message: the event, the recipient, the phone **in full** (ADR-X01), the text, the
  status (`PENDING`, `SENT`, `FAILED`, `FAILED_PERMANENT`, `FAILED_PROVIDER`), the attempts, the
  provider's answer, the next attempt and the flag that says whether the text is a one-time code.
  The row is written **before** the gateway is called, so a message that never arrives can be
  seen, retried and explained.
- **The retry with a back-off** — `apps/notify/tasks.py` sends the row and retries it at 1, 5 and
  15 minutes, up to `SMS_RETRY_MAX`. The retry is **idempotent**: the row is locked while it is
  being sent and the status leaves `PENDING` only after the gateway has answered, so two workers
  cannot both send.
- **The alarm when the gateway is broken** — a provider fault raises the event
  `sms.provider_fault`: an e-mail to `SMS_LOW_CREDIT_ALERT_EMAIL` and an in-app message to the
  administrators, **at most once an hour**, so one wrong key does not fill the inbox.
- **The one-time code at registration, by SMS or by e-mail** — the sign-up screen now asks
  **which** channel the code should come by (it used to guess from the typed contact), the answer
  is stored on the code, and only the chosen channel is used. The code is hashed
  (`PII_HASH_PEPPER`), compared in constant time, valid `OTP_TTL_MINUTES` (10) minutes, locked
  after `OTP_MAX_ATTEMPTS` (5) wrong tries, not re-sent before `OTP_RESEND_SECONDS` (60), and
  limited to `OTP_MAX_SMS_PER_PHONE_PER_HOUR` (5) per phone per hour. **A new code kills the old
  one** — the older open rows are marked used when a new one is issued, instead of only being
  shadowed by the newest. The answers stay the same whether or not the account exists.
- **The short text next to every e-mail** — `apps/notify/sms_texts.py` holds the English text of
  **all 84** events that send an e-mail (and of `manufacturer.decided`, which is SMS-only), each
  within `SMS_MAX_CHARS` (60) **including** the `DSCC:` prefix. The text lives in the `Template`
  row, so an administrator can edit it in Settings → Notifications. Two rules the texts follow:
  **a number is never cut** (the cut happens at a word boundary and keeps every run of digits
  whole) and **no link in a text** (the citizen opens the portal).
- **The SMS log** — the officer's page `/admin/sms-log` (the permission
  `notification.sms_log_view`, the module Administration) shows every text message the system sent
  or tried to send: the date, the event, the recipient's phone **in full**, the text, the state,
  the attempts and the provider's answer, with filters and paging. A one-time code is shown as
  *"OTP (hidden)"* and never as the code. There is **no resend button**: the log is a record, not
  a control.
- **The command and the make target** — `python manage.py sms_test <phone>` sends
  `DSCC: test SMS` through the configured provider and prints the provider's answer (never the
  key); `make sms-test PHONE=01XXXXXXXXX` wraps it, the `mail-test` pattern.
- **The settings** — `SMS_PROVIDER`, `SMS_API_URL`, `SMS_API_USER`, `SMS_API_KEY`,
  `SMS_HTTP_METHOD`, `SMS_TIMEOUT_SECONDS`, `SMS_MAX_CHARS`, `SMS_PHONE_FORMAT`,
  `SMS_SENDER_PREFIX`, `SMS_RETRY_MAX`, `SMS_LOW_CREDIT_ALERT_EMAIL` and `SMS_LINK_MAX_CHARS` in
  the environment; `SMS_ENABLED` and `SMS_ENABLED_<EVENT>` in the **registry** (the administrator
  can turn the text messages off, one event or all of them, without touching the environment). The
  start-up **fails** when `SMS_PROVIDER=sendmysms` and the URL, the user or the key is empty.
- **The tests** — `apps/notify/tests/test_x82_sms.py` (the adapter, the phone normalisation, the
  limit and the cut), `test_x82_sms_log.py` (the log page, the command, the permission),
  `test_x82_event_sms.py` (every e-mail event has a text, the limit holds, the seed is idempotent,
  an edited text is never overwritten), `apps/iam/tests/test_x82_otp.py` (the one-time code) and
  `frontend/src/features/notify/pages/SmsLogPage.test.tsx` (the page).

### Changed
- **`notify.defaults` no longer holds the text messages.** The e-mail and in-app texts stay; the
  short English text of every event lives in `notify/sms_texts.py`, in one place, so the length
  limit can be checked for all of them at once. The rules (who gets what, on which channel) stay
  in `defaults.py`.
- **The seed gives every e-mail event the SMS channel** — `seed_templates` adds the channel to the
  rules that already carry the e-mail (the recipients who get the e-mail are the ones who get the
  text) and creates the SMS template. It is **idempotent**: a second run changes nothing.
- **`Template` gains `is_edited`** (the migration `notify/0006_template_is_edited.py`), set when
  an administrator saves a change through the template editor. The seed then **never** overwrites
  an edited row — the administrator's own words survive a re-run.
- **The notification matrix** (`/admin/notifications`) uses the short English text when a channel
  is switched on, instead of copying the e-mail body (far too long for a message).
- **The limit of a text message is the setting** `SMS_MAX_CHARS` — `services.queue_message` warns
  when a body is longer, instead of the hard-coded 160.

### Fixed (found by the full suite, at the source — no test was weakened)
- **A handover's one-time code was killed by another handover's code.** The rule "one open code
  per contact and purpose" applies to the purposes where a resend *replaces* the older code
  (sign-up, reset, adding a contact). A handover code belongs to **its** handover and is checked
  against its own row (`otp.verify_id`), so two vehicles handed over to the same person keep two
  working codes. The rule now covers `iam.otp.REPLACING_PURPOSES` only.
- **The demo purge could not empty the new outbox.** `notify.SmsMessage` points at the event log,
  so `purge_demo_data` could not truncate it ("cannot truncate a table referenced in a foreign
  key constraint"). The table is now in `TRANSACTIONAL_MODELS`.
- **A stale test contradicted ADR-X61.** The dashboard test asserted that the licence
  applications do **not** count in the reports; ADR-X61 changed that in X8.1. The test now
  asserts the new truth and says so in its docstring.
- **The garage licence test failed after 22:00.** It booked a site-visit slot at a fixed hour,
  with a fallback to a fixed morning hour when the day was nearly over — the fallback hour had
  already passed. The slot is now the next whole hour, and in the last hour of the day it is
  booked for tomorrow and the appointment's day is moved back (a visit cannot be marked done in
  the future).
- **The gateway's last guard cut a number in half.** The adapter cut the text with a raw slice.
  It now uses the safe cut (`integrations.sms.text`), which cuts at a word boundary and keeps
  every run of digits whole — a one-time code can never be broken there.

### Database (migrations: notify/0005_x82_sms_outbox.py, notify/0006_template_is_edited.py)
- `notify_sms_message` — the outbox of the real gateway (the event, the recipient, the phone, the
  text, the state, the attempts, the provider's answer, the next attempt, the one-time-code flag).
- `notify_template.is_edited` — True once an administrator has changed the text.

### Docs
- `docs/DECISIONS.md` — ADR-X64 (the SMS contract: an outcome, not an exception), ADR-X65 (the
  text of every e-mail event; the SMS-only events keep their own), ADR-X66 (the registration
  one-time code by SMS or by e-mail; a login code needs a Keycloak provider, which is **not**
  built — the ADR and the gap say so).
- `docs/API.md` — the SMS log endpoint, the one-time-code request with its channel, the template's
  `is_edited`.
- `docs/SECURITY.md` — the key never leaves the body of the request; the one-time code is never
  shown, never stored in plain text and never logged.
- `docs/BUSINESS_RULES.md` — the length of a text message, the cut, the channel choice at
  registration, the hour of the gateway alarm.
- `STATUS.md`, `TODO.md`, `ABOUT.md`, `MANUALS.md`, `CONTEXT_CLAUDE.md`, `DEPLOY.md` — the state
  of the phase, the manual tests and the deployment of the gateway.

### Known gaps
- **A login one-time code by SMS is not built.** Keycloak's citizen flow
  (`dscc-citizen-email-otp`, bound to no client) uses the built-in
  `email-authenticator-no-enrollment` — e-mail only. A SMS code at login needs a custom Keycloak
  authenticator provider; `infra/keycloak/providers/` is empty. The **registration** code is
  built; the ADR and the gap say what a login code would need.
- **A text message is English only.** The gateway carries ASCII for now, and a Bangla message
  costs more. The Bangla column of the SMS template holds the English text.
- **A message longer than the limit is cut, not refused.** The cut is at a word boundary and never
  breaks a number, but a very long reason or a very long date can still push the text over.
- **`make ci` and `make e2e` are still the human's gate**, and the manual tests of the plan
  (a real key in `.env`, a real message, a wrong key) are pending.
- **The X8 phase audit and X9 are deferred** by the human's decision of 2026-12-05, in favour of
  the public homepage (H1): the independent X8.2 review (★), `/audit-phase X8`, X9.1 (the
  end-to-end check) and X9.2 (the starter data and the final documents) are all still owed and
  are recorded in `TODO.md` under "Deferred by the human".

## [M pack] — 2026-12-05 — The Phase M pack: the officer app's documents, prompts and commands

### Added
- **`mobileapp/`** — the DSCC Officer mobile app's documents: `ABOUT.md`, `AGENTS.md`, `API.md`,
  `ARCHITECTURE.md`, `CHANGELOG.md`, `DATABASE.md`, `DECISIONS.md`, `INDEX_FILE.md`,
  `INSTRUCTIONS.md`, `README.md`, `STATUS.md`, `STRUCTURE.md`, `TESTING.md`, `TODO.md`,
  `UI_GUIDE.md`, and the eleven prompts under `mobileapp/docs/prompts/` (M0.1 to M4.1).
  `mobileapp/TODO.md` is the memory between the chats; `mobileapp/INDEX_FILE.md` is the index.
- **`.kilo/commands/`** — the four Kilo Code commands: `/m-where` (where the work is),
  `/m-subphase` (run one sub-phase), `/m-check` (check the work) and `/m-audit` (audit the phase).
- **`README_MOBILE.md`** — the install note, and what to delete if the earlier mobile pack
  (`dscc-revision-M-pack.zip`, 29 Nov) was unzipped.

### Changed
Nothing in the running system: **no application code comes with the pack.**

### Database
None.

### Docs
- `TODO.md` — the Phase M block: the order (M0.1 → M4.1), what Phase M expects the back office to
  have finished first, and why it is not built here.

### Known gaps
- **Nothing is built.** The Flutter project is created in M0.1, and it is created by the human, in
  Kilo Code, on the phone, with a free model, the Flutter toolchain, `adb` and a physical device —
  none of which this environment has. The prompts and the commands are written for that workflow,
  so building them here would be the wrong shape of the work, not a faster one.
- **Phase M is not in Revision X**; it comes after the tag `revision-X`.

## [Tests] — 2026-12-06 — The full backend suite is order-dependent

### Changed
- **`docs/prompts/X9.1-end-to-end.md` was rewritten** so it can be handed to another session or
  another model. It now names the ten modules and the chain each spec must walk, the rules for the
  specs (one seeded user per spec, wait on the outcome not on a timeout, the Node-library
  constraint on the Playwright files), the state of both suites, and the blocker below as the
  first task.

### Known gaps
- **The backend suite passes in pieces and fails together.** The full run on 2026-12-06
  (1h28m) gave `28 failed, 3353 passed, 4 skipped, 11 errors`. Every failing file passes **in
  isolation** — `apps/person/tests/test_x26_nid_limits.py` (10),
  `apps/person/tests/test_nid_check.py` (6), `apps/iam/tests/test_keycloak_admin.py` (1 failed +
  11 errors) and `apps/workflow/tests/test_services.py` (1). The cause is **shared state leaking
  between apps**, not broken code. Until the leak is found and fixed, a red suite cannot be told
  apart from a real regression, so this is X9.1's first task.
- **The e2e suite is thin** — 30 spec files, but 19 of them hold a single test. The deep chains
  (the manufacturer's committee stage, the driving exam's fail/retake/pass, a case filed by QR,
  the licensing engine's appointments and committees) have no coverage at all.
- **`make ci` and `make e2e` have never been run green by a human.** They remain the gate.

## [H1] — 2026-12-05 — The public homepage: a government-portal site for the citizens, in Bangla and English

### Added
- **The homepage itself** — a new folder `homepage/` holds nine pages (`index.html` and eight
  under `pages/`), one stylesheet, one script, the bundled fonts and the content files. It is
  **static**: no framework, no npm package, no build step, no third-party host. The files in the
  repository are the files nginx serves.
- **The pages** — the home page (top bar, header, menu, hero with two buttons, the five service
  cards, the four-step "how to apply" strip, the notice board and a short "about"), **Services**
  (one section per service: who can apply, the papers, the steps and the fee), **Fees and rules**
  (eleven rows with the note that a fee may change), **Notices** (newest first, three now, the
  files under `homepage/assets/notices/`), **FAQ** (thirteen real questions in `<details>`
  accordions), **Contact**, **Address**, **Sign in** (the citizen and the officer portal) and a
  **404**.
- **The two languages** — Bangla by default, English on one click. The texts live in
  `homepage/content/bn.json` and `en.json` and are pulled in by `data-i18n`; the choice is
  remembered in `localStorage` in a `try`/`catch`, and the page works when the storage is blocked
  (a Playwright test does exactly that).
- **The content as data** — `faq.json`, `fees.json`, `notices.json`, `services.json` and
  `contact.json` sit next to the two language files. An administrator changes a notice, a fee or
  an answer by editing a JSON file; no code is touched (`MANUALS.md` says how).
- **The shared shell** — the top bar, the header, the menu and the footer are built by
  `js/site.js` from one template, so no page repeats the markup and the menu is changed in one
  place. The icons are inline SVG written for this project.
- **The runtime configuration** — `homepage/config.template.js` becomes `config.js` when the
  container starts (`infra/nginx/10-homepage-config.sh`, `envsubst`, into the `homepage-out`
  volume, served at `/config.js` with `no-cache`). It carries `HOME_BASE_PATH`,
  `HOME_CITIZEN_URL`, `HOME_OFFICER_URL`, `HOME_SIGNUP_PATH`, `HOME_APPLY_URL_TEMPLATE` and
  `HOME_DEFAULT_LANG` — all six with a default, so a missing variable falls back to the
  development value.
- **The registration cards** — the four registration cards and the fifth "track your application"
  card lead to the citizen portal with the right `kind` (`erickshaw`, `driving`, `manufacturer`,
  `garage`), and the citizen portal's chooser (`/citizen/apply`, X3.2) takes it. A visitor who is
  not signed in is sent to the sign-in or the sign-up and comes **back** to the chosen application
  (the `sessionStorage['dscc.returnTo']` path the portals already had).
- **The bundled fonts** — Noto Sans Bengali, Regular and Bold, as `woff2` in
  `homepage/assets/fonts/`, with `font-display: swap`. No Google Fonts link and no other
  third-party request: a Playwright test collects every request and fails if one leaves the host.
- **The nginx changes** — on the citizen origin (the port 8080) `/`, `/index.html`, `/pages/`,
  `/css/`, `/js/`, `/assets/`, `/content/` and `/config.js` serve `homepage/`; the old 302
  `/` → `/citizen/` is gone. `/citizen/`, `/api/`, `/static/`, the files and everything else keep
  their behaviour, and the officer origin still redirects to its own app. gzip is on, the assets
  are cached for seven days, the HTML and `config.js` are `no-cache`, and the security headers are
  added (`infra/nginx/homepage_headers.conf`, included in every homepage location — nginx's
  `add_header` in a `location` **replaces** the inherited ones, so the four headers live in one
  file).
- **The production image** — `frontend/Dockerfile.prod` copies the homepage into the image and
  renders the configuration when the container starts, so the production stack serves the same
  pages under `/erickshaw/` with no separate site to maintain.
- **The prefix support** — `VITE_BASE_PATH` is one build variable for the three things that must
  not drift apart: the Vite `base`, the router's `basename` and the OIDC redirect URIs. The
  homepage's own links are relative, so the same files work at `/` and at `/erickshaw/`.
- **The local prefix simulation** — `infra/nginx/prefix-proxy.conf` and `make up-prefix` serve
  everything under `http://localhost:8080/erickshaw/`, so the prefix can be tested without
  touching the VM.
- **The deployment guide** — `docs/DEPLOY_SPECTRUMBD.md`: the front-proxy example for the VM, the
  **28 places the prefix matters** with the value each one must have, the Keycloak client table,
  the local simulation and the **Blockers**.
- **The tests** — `frontend/e2e/homepage.spec.ts` (eleven tests: the five cards, the language
  switch and its memory, the blocked storage, the card links and their `kind`, the sign-in page,
  the FAQ, the contact and address pages, the fee table, the 404, the 360 px width without a
  sideways scroll, the keyboard, and no third-party request) and
  `scripts/check_homepage_links.py` (the relative links resolve, the anchors have a target, the
  `data-i18n` keys exist in **both** language files, the two key sets are equal, every image has
  an `alt`, and nothing looks like a secret).

### Changed
- **The citizen origin's root is now the homepage**, not a redirect to the citizen portal. The
  e2e spec `frontend/e2e/two-ports.spec.ts` was updated for that one line, with a note: the
  other lines of that spec (the cross-redirects, the API on both origins) are unchanged and still
  pass.
- **The frontend build takes the prefix.** `vite.config.ts`, `src/shared/mountApp.tsx` and
  `src/shared/auth/oidcConfig.ts` read `VITE_BASE_PATH`; the value is empty in development, so
  nothing changes there.

### Fixed
- **The homepage would have lost its security headers.** nginx's `add_header` in a `location`
  block replaces every inherited one, so the homepage's locations (which set their own
  `Cache-Control`) would have dropped the four headers the server level declares. They now live
  in `infra/nginx/homepage_headers.conf` and are included in all eight homepage locations.

### Database
None — the homepage reads nothing and writes nothing.

### Docs
- `docs/DECISIONS.md` — ADR-X67 (the homepage is static files, not an app), ADR-X68 (the
  configuration is generated at container start, never hand-edited), ADR-X69 (one set of files
  serves `/` and `/erickshaw/`; the prefix is a build variable for the apps).
- `docs/DEPLOY_SPECTRUMBD.md` (new) — the proxy, the 28 prefix settings, the simulation, the
  blockers.
- `.env.example`, `DEPLOY.md` — the six `HOME_*` variables and the `VITE_BASE_PATH` build
  argument.
- `ABOUT.md`, `MANUALS.md`, `CONTEXT_CLAUDE.md`, `STATUS.md`, `TODO.md` — the public pages, how
  an administrator edits the content, the system map and the state of the phase.
- `docs/UI_GUIDE.md` — the homepage's theme tokens.

### Known gaps
- **The official logo and the emblem are placeholders.** The prompt puts the official files out of
  scope; the human adds them to `homepage/assets/`.
- **The reference site could not be opened** from this environment, so the layout follows the
  description in the prompt (a top bar, a header, a menu bar, a banner, service cards, a notice
  board, a steps strip and a footer). The human's manual test 1 compares it with
  `rickshaw.gov.bd` and writes the differences under **Gaps**.
- **The content is edited by hand.** There is no CMS: a notice or a fee needs a deploy. That is
  the honest answer for a demonstration portal, and the prompt puts a CMS out of scope.
- **The prefix is not tested against the real Keycloak.** The local simulation covers the
  homepage, the apps' `base` and the router's `basename`; the Keycloak client's redirect URIs and
  the backend's `FORCE_SCRIPT_NAME` are configuration and are listed in
  `docs/DEPLOY_SPECTRUMBD.md`, not exercised by the tests.
- **`make ci` and `make e2e` are still the human's gate**, and the manual tests of the prompt
  (the look on a phone, the language switch, the four cards while logged out, the sign-in tab and
  the prefix simulation) are pending.
- **The X8 phase audit and X9 are still deferred** (the human's decision of 2026-12-05): the
  independent X8.2 review (★), `/audit-phase X8`, X9.1 and X9.2 are owed and are recorded in
  `TODO.md` under "Deferred by the human".

## [X8.1] — 2026-12-04 — The thirteen pre-built reports, their exports and their screens

### Added
- **The thirteen pre-built reports** — `apps/reports/catalogue.py` holds `REPORTS`, a catalogue of
  `ReportSpec` rows (the key, the number, the title and the description in both languages, the
  permissions that open it, the filters it accepts, the columns in order and the builder): 1
  revenue by application or request · 2 revenue by registration and ward · 3 revenue summary ·
  4 licence fee revenue by module · 5 dues and overdue renewals · 6 registrations by zone and
  ward · 7 pipeline and clock breaches · 8 fitness inspections · 9 driving licences · 10
  manufacturer licences and quota · 11 chassis ↔ registration · 12 garages and charging points ·
  13 fines. Two endpoints read that one catalogue: `GET /reports/fixed/reports/` (the list, scoped
  to the caller's permissions) and `GET /reports/fixed/reports/{key}/` (the run, scoped inside the
  builder).
- **The common filters** — the seven the prompt asks for: the period (with its own range), the
  zones, the wards, the module and the status. The filters are part of the filter's **identity**,
  so the cache key and the echo of the filters carry them.
- **The export of a pre-built report** — `POST /reports/fixed/reports/{key}/export/` queues an
  XLSX, a CSV or a PDF with the filters the screen used, and the file is built from **the same
  rows the screen showed**. `ReportExport` gains `report_key` and `filters`, so the queue, the
  worker, the download and the purge job need no second path (ADR-X62).
- **The screen for the thirteen** — one generic page (`FixedReportPage`), one filter bar and one
  export panel serve all thirteen; the report's own `columns` and `filters` decide what is shown
  and what is offered, so a new report needs a new spec row and not a new page. The reports list
  shows the numbered catalogue with each report's description. The column labels, the totals
  labels and the module names are in **both** languages.
- **The tests** — `apps/reports/tests/test_x81_reports.py` (one test per report, the revenue
  consistency test, the export tests), `test_x81_revenue_consistency.py` (the trend and the
  summary read the same rows), `test_x81_licence_applications.py` (the licence applications
  count), `test_x81_filters.py` (the module and the status narrow every report) and
  `frontend/src/features/reports/x81FixedReports.test.tsx` (the catalogue, the page, the labels,
  the filters, the period in the query string and the empty table).

### Changed
- **The reports and the dashboards count the licence applications** — ADR-X32's debt, paid
  (ADR-X61). `application_qs` and `rows_applications` no longer leave the licence chain out, so
  a driving, manufacturer, garage or model application is in the applications report and in the
  dashboard's numbers.
- **The buckets know both state vocabularies** — "in review" is the registration chain's
  `IN_REVIEW_STATES` **and** the licence chain's `LICENCE_IN_PROGRESS_STATES`; "approved" adds
  the licence chain's `ISSUED`. Before, a bucket written for registrations called every licence
  application "not in review" and every issued licence "not approved".
- **Each chain's clock is read where that chain keeps it** — the registration chain writes
  `Application.sla_due_on` at the submit, the licence chain sets no such column and its deadline
  is the **open task's** `due_on`. The report reads both and calls the result the **effective
  deadline**; the application's own wins when it has one. The task's cached `sla_state` is not
  read — the nightly job may be a day behind.
- **The reports have a `module` filter** — the ten system module codes, beside the date, the
  zone, the ward and the status. No domain model carries a module, so it is **derived per row**
  (`reports/report_modules.py`): an application by its type, a licence by its kind, a fee by its
  code — and the licence fees carry the module in their prefix (`MFR_*`, `DL_*`, `GAR_*`,
  `CHG_*`). The module is part of the filter's identity, so it is in the cache key and in the
  echo of the filters.
- **The export of a pre-built report needs the report's own permission**, not just
  `report.export` — checked at the queue, at the build and at the download, so a caller who
  **loses** the revenue permission cannot still fetch a revenue export they queued earlier
  (ADR-X62).

### Database (migrations: reports/0006_x81_fixed_report_export.py)
- **`reports.ReportExport` gains `report_key` and `filters`** — the key of the pre-built report
  the export is of (empty for a saved definition) and the filters it was asked for, kept so the
  worker builds the file from the same rows the screen showed. Exactly one of `definition` and
  `report_key` is set.

### Fixed
- **The revenue consistency test file never ran** — it asked for a fixture (`full`) that lived in
  a sibling test module, so every test in it errored at setup. The fixture now lives in the
  reports' `conftest.py`, where the two modules that use it can both reach it, and the three
  expectations that were hard-coded are now derived from the data (they had the fleet's revenue
  and the new payment's amount mixed up).
- **The module filter was applied by only eight of the thirteen reports** — so the common
  filters the prompt asks for did not narrow every report: the revenue rows, the revenue
  summary, the licence-fee revenue, the registrations, the pipeline and the summary each read
  their own module instead of the one asked for. A report knows its own module — the
  registrations report is the registration module's — so asking for another module's rows gives
  an empty report; the reports that span modules (the revenue ones, the pipeline) narrow by the
  row's own module.
- **The reports' test fixture wrote a growing area code** — `R1000` is five characters into a
  four-character field, which failed once a session created enough registrations. The area code
  is the **zone's** code copied at issue, so the fixture now copies the zone's.

### Docs
- **ADR-X62** — the thirteen reports are a catalogue of fixed specs; one export path serves both
  kinds of export.
- **ADR-X61** — the reports count the licence applications; each chain's clock is read where that
  chain keeps it.
- **ADR-X60** and **ADR-X59` added to the ADR index.
- `docs/API.md` — the two fixed-report endpoints and the export endpoint.

### Known gaps
- The report builder's **saved** definitions still have their own path: a saved definition's
  export is built from its dataset, not from a report's rows, and the two share the queue, the
  worker and the download — but the fixed report's export is the one that carries the filters.
- The frontend's **generated API schema** (`src/shared/api/schema.d.ts`) **has** been
  regenerated — the three new endpoints are in it (`make api-types` was run). The reports feature
  hand-writes its own types, so nothing was blocked by the delay.
- The reports' own **masking** is none (REVISION_X §3), but the export's **retention** is only
  the purge job's `EXPORT_KEPT_FOR`; there is no per-caller revocation of a file already made.

### Manual tests
- **Pending** (the human's): open each of the thirteen reports for last month; export two of
  them.
- **`make ci` and `make e2e` are still the human's gate.**

## [X7 audit] — 2026-12-04 — Audit of the garage and charging licence phase

The phase's own audit (`docs/reports/audit-phase-X7.md`): **30 findings reported** (12 for X7.1,
6 for X7.2, 12 for X7.3), every one verified against the code before it was accepted. **20 were
accepted as defects** (F1–F15 and the four tests T1–T4) and **all are fixed**; **eleven were
dismissed** as not faults; **six** are follow-ups for a later phase (F16–F21), each recorded in
`TODO.md`. Nothing was deferred.

The audit found no design flaw — it found the **seam** between X7.2 and X7.3. X7.2 hid a garage
whose licence had *ended* (a **date**); X7.3 made the **licence itself** decide (a **status**).
The two answers had to agree, and in three places they did not.

### Added
- **Three tests the prompts asked for** — `apps/garage/tests/test_x72_garage_licence.py`:
  - **the issue is atomic** (T1) — a failure in the second place leaves neither a licence nor a
    place behind (the file's own docstring claimed it; nothing would have caught a regression);
  - **the garage licence carries its paper and its QR** (T2) — and the QR resolves to the
    licence's own profile;
  - **the licence alone hides the garage** (T3) — the expiry's test expires the licence and
    leaves the mirror column alone, and a second test suspends the licence with a future day.

### Fixed
- **The demo adoption did not advance the canonical licence counter** — it built the number
  itself, so the first real garage licence of the year collided with an adopted one
  (`LICENCE_NUMBER_TAKEN`). It asks the canonical series now.
- **The charging point the licence creates had no owner**, so it never counted against the
  per-NID charging limit. The owner is the applicant now.
- **`make simulate-application` was broken** — it made a licence-less garage, which the retired
  creation forbids. It builds its garage **with a licence**, like every other place now.
- **The e2e specs were broken** — they made a garage by hand. They **pick** a garage the seed
  licensed now; the map-click and the ward detection are still tested, on the garage's edit page.
- **Two write paths were not audited** — the place's licence columns and the garage's charging
  columns. Both write an audit row now, with the dates as text so the row stays JSON.
- **Only two of the prompt's four photos were required** — the two charging ones (the chargers
  and the meter) were never asked for. All four are required by default, and the charging ones
  follow the charging point's tick.
- **Three dead functions in `apps/garage/services.py`** — one of them re-implemented the engine's
  limit logic and could drift. Removed.
- **`GAR_WARD_OVERRIDE_REASON_REQUIRED` was registered and documented but never raised** — the
  garage module raises its **own** code now and names the offending field. The test that asserted
  the old, vaguer code was **updated to the new, more specific one** (not weakened).
- **The guard against a hand-made garage sat only at the HTTP edge** — it is in the **service**
  now, so no caller can mint one.
- **The adoption's hard-coded fallbacks** — the number pattern and the validity are read from the
  registry's default.
- **The site-visit helper booked a fixed hour of the day**, so the test failed once the day
  moved past it. It books an hour that has not passed yet.

### Docs
- `docs/API.md` — the counter form is `POST` (the table said `PUT`), and `ownership` is
  `OWN`/`RENT` (the table said `OWNED`/`LEASED`).
- `docs/RBAC.md` — the picker endpoints that **exist** are named (`GET /citizen/garages/approved/`
  and `GET /workflow/wizard/garages/`); the one named before did not exist.
- `docs/DECISIONS.md` — ADR-X58 point 5 says what ADR-X59 point 3 superseded (the licence
  decides, not the place's mirror column).
- `TODO.md` — the X7.3 block has a "Gaps" subsection, as the prompt §11 asks.

### Known gaps
- Six follow-ups for a later phase: F16 (a garage application has no operating zone), F17 (the
  premises form has no map pin), F18 (the ward override is unreachable from the UI), F19 (the
  map's GeoJSON is N+1 heavy), F20 (no "forward" action on an approval task — engine-wide), F21
  (re-linking a vehicle to the garage it is already in succeeds even if the licence was
  cancelled — defensible, and now stated).

## [X7.3] — 2026-12-04 — Garage licences in registration and on the map

The last piece of the garage and charging point licence: the **licence decides** whether a
garage can be chosen, the **garage comes only from a licence** (no manual creation anywhere),
the **licence number is shown where the approval number was**, and the **demo places get their
own licences** so the demo keeps working (ADR-X59).

### Added
- **The licence's view of a place** — `backend/apps/geo/licensing_view.py`: `is_licensed(place)`,
  `licence_status(place)` and the licence's own number and last day. The place's mirror columns
  (`licence_no`, `licence_valid_to`) are only a **copy** — the **licence** decides. A suspended
  licence on an approved garage means the garage is not licensed, whatever its columns say.
- **The demo adoption** — `backend/apps/geo/licensing_adoption.py`: the demo places (the
  `is_sample=True` garages and charging points) get their own licences, with the demo marker
  `GEO_PLACE:<KIND>:<id>` in `legacy_reference`, the numbers from the settings
  (`LICENCE_NUMBER_PATTERN_GARAGE`, `LICENCE_NUMBER_PATTERN_CHARGING`) and the validity from
  `LICENCE_VALIDITY_GARAGE` / `LICENCE_VALIDITY_CHARGING`. The function is **idempotent** — a
  second run finds the licences and stops — and `forget_adopted` removes exactly what the
  adoption wrote, so the migration is reversible. The **field-data import places** (the ones that
  came in as data, not as samples) are **not** adopted: they earn their licence through the X7.2
  application.
- **The tests** — `apps/geo/tests/test_x73_licensing.py` (21 cases), `apps/workflow/tests/
  test_x73_garage_licence.py` (5) and `apps/fleet/tests/test_x73_garage_licence.py` (6), plus the
  frontend's `features/map/components/licenceLayers.test.tsx` (6).

### Changed
- **`geo/place_services`** — the garage's licence columns are **not writable by hand**: the
  fields whitelist refuses them (`TypeError: unknown garage fields`), so the mirror can only be
  written by the licence itself.
- **`geo/place_views`** — `GarageViewSet.creatable` is **False**: `POST /geo/garages/` is refused
  with `GARAGE_CREATION_RETIRED` (403). A charging point and a parking area keep their manual
  creation — the rule names the **garage**.
- **`geo/selectors.pickable_garages`** — the picker offers only garages whose licence is **live**
  (active, not suspended, not cancelled, not expired) and that are **not full**; a place whose
  licence has ended drops out of the pick.
- **`workflow/steps.validate_zone_garage`** — the registration form refuses a typed `garage_id`
  that is not licensed (`GARAGE_LICENCE_INACTIVE`); for an **online citizen** the refusal is
  **neutral** (rule 19 — whether a garage holds a licence is not the citizen's to learn).
- **`fleet/services.assign_garage`** — a vehicle cannot be linked to a garage without a live
  licence (`GARAGE_LICENCE_INACTIVE`), a backdated link included.
- **`geo/serializers` and `geo/selectors.garages_geojson`** — the garage list and the map carry
  the licence's number, its **status** and the garage's **free places**; the map's tooltip shows
  the licence number or "লাইসেন্স নেই".
- **`frontend/src/features/map/components/GarageClusterLayer.tsx`** — a licensed garage with no
  zone colour gets the map's base colour `#1f6fd1`, never the grey `#6b7280` that the legend
  gives to the unlicensed.
- **`fleet/management/commands/seed_fleet_masters.py`** — the seed adopts the demo places'
  licences after it makes them, so a fresh database is consistent with the migration.

### Database (migrations: `geo/0010_demo_place_licences`)
- **`geo/0010_demo_place_licences`** — the demo places' licences (a data migration; reversible, and
  idempotent — it does nothing when the licences already exist).

### Fixed
- **The demo licence number kept its `{SEQ:5}` placeholder** — the number builder re-inserted the
  matched text from the placeholder's **start**, so the sequence was never filled in.
- **The demo adoption took every garage in the database (824), not the demo ones** — the query
  had no `is_sample` filter.
- **The licence query in the picker matched nothing** — the nested `OuterRef` resolved against
  the inner queryset.
- **The mirror column alone was not enough** — X7.2's hiding was date-driven, so a garage whose
  licence was **suspended** could still be picked.
- **The test builder stole the garage's owner** — when a test built a garage without one, the
  builder made a person for the licence's holder and **also** set that person as the garage's
  owner. The holder is now the licence's alone; the garage keeps the owner the test chose.
- **The builder's licence started today** — a test that travels back in time (the SLA and the
  clock tests do) found the garage unlicensed. The builder backdates it, the way the world's
  maker licence is backdated (X3.1, ADR-X31).
- **The world's garage had no owner and so no licence** — it now has a garage owner of its own,
  and the tests that counted people were updated to the new truth (**not** weakened: the submit
  still creates exactly the owner and the two drivers).
- **Four tests assumed a licence-less garage** — the licensing test that issues its own, the
  per-NID limit test (which now also asserts that a garage **licence** counts toward the limit
  in its own right), the SLA and clock tests and the purge test.

### Docs
- `docs/DECISIONS.md` (**ADR-X59**), `docs/API.md`, `docs/BUSINESS_RULES.md`, `docs/RBAC.md`,
  `docs/UI_GUIDE.md`, `docs/reports/SYSTEM_INVENTORY.md`, `DATABASE.md`, `ABOUT.md`,
  `CONTEXT_CLAUDE.md`, `TODO.md`, `STATUS.md`.

### Known gaps
- The **manual tests** are the human's to run and record (pick a licensed garage in the
  registration, refuse an unlicensed one, create a garage by hand and see it refused, look at
  the map's colours and the licence numbers).
- The **manual garage creation** is retired, so a garage now comes **only** through the X7.2
  licence application — the officers' "add garage" button is gone.
- The **licence PDF** for a garage is still the generic X3.1 PDF (no garage-specific title or
  note) — the same gap X7.2 recorded.
- `make ci` and `make e2e` are the human's gate.

### Tests
- **Backend** — the whole suite in Docker: **3212 passed, 4 skipped, 0 failed** (1:24:06). The
  module's own files: `apps/geo/tests/test_x73_licensing.py` (21 cases), `apps/workflow/tests/
  test_x73_garage_licence.py` (5) and `apps/fleet/tests/test_x73_garage_licence.py` (6).
- **Frontend** — the whole suite: **796 tests in 126 files, all passing**, plus the new
  `features/map/components/licenceLayers.test.tsx` (6).

## [X7.2] — 2026-12-04 — Garage and charging point licence: the site visit, the decision and the licences

The second half of the garage and charging point licence: the **site visit**, the **CRO's
decision**, the **licence fee** (one invoice, the lines `GAR_LIC` and/or `CHG_LIC`), the
**licences** and the **places** they belong to, the **renewal**, the **expiry** and the
inspector's own screen. One application may issue **two licences** (a garage and a charging
point) and create **two places** (ADR-X58).

### Added
- **The licences** — `backend/apps/garage/issue.py`: the module **owns** its issue (registered with
  `application_issue.register_issuer`), one transaction, **idempotent** (a repeat of the stage
  returns the same licences and places untouched). Each licence is issued for its own kind
  (`GARAGE`, `CHARGING`), its number and its 12-month validity come from the settings
  (`LICENCE_VALIDITY_GARAGE`, `LICENCE_VALIDITY_CHARGING`), and its subject is the place.
- **The places** — the garage and the charging point are created **with** the licences, status
  `APPROVED`, each carrying its licence's number and last day. A garage that also holds a charging
  point carries the charging licence's number and last day in its two charging columns (that
  pair of columns is the link between the two places — there is no foreign key).
- **The fee** — `workflow/engine.py::register_fee_lines` / `fee_lines_of`: a module answers with
  its own fee lines. The garage module answers `GAR_LIC` and/or `CHG_LIC` by the application's
  ticks, so **one invoice carries both** when both were asked for. The fee must stand — a payment
  reversed or refunded after it moved the application on stops the issue (`GAR_FEE_NOT_PAID`).
- **The chain's tail** — `seed_policies._garage_chain()` gained the decision and the issue:
  `SITE_VISIT (garage_inspector) → DECISION (TASK, cro, entry AWAITING_DECISION) → LICENCE_FEE
  (PAYMENT) → ISSUE (SYSTEM)`. The **gate failures** are shown in the review payload before the
  click (`approvals.gate_failures`): the visit must be done and the checklist must have passed.
- **The renewal** — `backend/apps/garage/renewal.py`: the renewal is the generic one
  (`LICENCE_RENEWAL`, the fees `GAR_RENEW` / `CHG_RENEW`, `licensing.services.renew`), but the
  module adds that **the place follows the licence** — the garage's (or the charging point's) own
  last day is the licence's last day. The hook runs inside the renewal's transaction, so a
  failure there fails the renewal.
- **The expiry** — `backend/apps/garage/expiry.py`: the module listens to the generic
  `licence.expired` and adds its own event `garage.licence_expired`, so the owner's message names
  the garage. When the licence has ended the **garage is hidden from new applications**
  (`geo.selectors.pickable_garages`) and the **vehicles linked to it are flagged** on the officer
  lists.
- **Three notifications** — `garage.licence_fee_due` (the licence fee is due after the CRO's
  decision), `garage.licence_issued` (the licence itself) and `garage.licence_expired` (the
  licence ended), all reaching the **APPLICANT** (the licence's holder) by SMS, EMAIL, IN_APP and
  PUSH. Their context holds the application number, the fee, the licence number, the kind and the
  last day — never a NID, a mobile number or an address.
- **The inspector's screen** — `GET /garage/site-visit/applications/` (`backend/apps/garage/
  site_visit.py`) and the frontend page `/garage/site-visit` (`GarageSiteVisitPage.tsx`): the
  garage applications the inspector may reach, each with what it asks for (the **garage** /
  **charging** chip) and its checklist kinds. Opening the visit shows the shared X3.3
  **appointment panel** (the booking) and the shared X3.3 **checklist panel** (the site's own
  checklist) — no new shared code was needed.
- **The API** — `GET /garage/site-visit/applications/` (the inspector's list).
- **ADR-X58** — one garage application may issue two licences; the places are created with them,
  and the expiry is driven by the place's own last day.

### Changed
- **`fleet/selectors.py`** — the vehicle list annotates the last day of the garage's licence, and
  **`fleet/serializers.py`** turns it into the flag `garage_licence_expired` (and shows
  `garage_licence_valid_to`). The officer's list says which vehicles sit at a garage whose
  licence has ended.
- **`geo/selectors.pickable_garages`** — only garages whose licence has not ended are offered to
  citizens and to the application forms.
- **`geo/place_services`** — the status change returns a fresh locked object, so a caller reads
  the licence's own last day after the write and not a stale one.
- **`licensing/appointments.py`, `licensing/checklists.py`, `licensing/gates.py`,
  `licensing/appointment_views.py`** — the shared X3.3 panels now carry the garage module's
  checklist kinds (`GARAGE_SITE`, `CHARGING_SITE`) and the `SITE_VISIT` purpose.
- **`workflow/licence_views.py`** — the review payload carries the gate failures, so the officer
  sees *why* the approve button is disabled before clicking it.

### Database (migrations: `geo/0009_garage_licence_columns`)
- **`geo/0009_garage_licence_columns`** — the `Garage.licence_no` and the `Garage.licence_valid_to`
  columns (the garage's own licence; the charging columns already existed) (reversible).

### Fixed
- **A stale read after a place's status change (MEDIUM)** — `place_services.set_place_status`
  returned the object it had before the write, so a caller that read the new licence's last day
  read the old one. It returns a fresh locked object now.
- **The vehicle list did not say that a garage's licence had ended (MEDIUM)** — the fleet's
  serializer read a field the queryset never annotated, so the flag was always false. The
  queryset annotates it now and the serializer compares it with today.
- **`mypy` did not narrow the optional date in the fleet serializer** — `bool(last_day) and …` is
  not a narrowing for mypy; the annotation is explicit now.

### Docs
- `docs/DECISIONS.md` (**ADR-X58**), `docs/API.md`, `docs/RBAC.md`, `docs/BUSINESS_RULES.md`,
  `docs/UI_GUIDE.md`, `docs/reports/SYSTEM_INVENTORY.md`, `DATABASE.md`, `CONTEXT_CLAUDE.md`,
  `TODO.md`, `STATUS.md`.

### Known gaps
- The **licence PDF** for a garage or charging point is the **generic** X3.1 licence PDF — it
  carries the number, the holder and the QR, but the module has no title or note of its own yet.
- The **hub report** lists the licence, but a garage licence is not a vehicle, so it does not
  count towards a hub's quota — a charging hub's own report is X7.3's business.
- The **licence fee is invoiced on the chain's payment stage**, not at the application — the
  applicant pays `GAR_APP` first and `GAR_LIC` after the decision.
- The **counter page** still points at the **shared** payment panel of X2.3, not at a
  garage-specific one.
- The **manual tests** are the human's to run and record (apply for both, the site visit, the
  decision, the fee, the licence, the renewal, the expiry).
- `make ci` and `make e2e` are the human's gate.

## [X7.2] — 2026-12-04 — Garage and charging point licence: the site visit, the decision and the licences

### Tests
- **Backend** — the whole suite in Docker with the whole machine (`pytest -q -n logical --dist
  worksteal`): **3177 passed, 4 skipped, 0 failed** (25m25s). The module's own file
  `apps/garage/tests/test_x72_garage_licence.py` (28 cases): the fee lines, the fee must stand,
  the two licences, the two places, the idempotency, the renewal, the expiry, the gate failures,
  the inspector's list and its permissions.
- **Frontend** — the whole suite: **789 tests in 125 files, all passing**. The module's own file
  `features/garage/garageSiteVisit.test.tsx` (4 cases): the list, the chips, the panels, and the
  disabled approve button with the gate failures.
- **Lint** — `ruff format --check` and `ruff check` clean; `mypy apps config` clean (811 files);
  `tsc --noEmit` clean; `make docs-gen` regenerated and `make check-docs` in sync.

## [X7.1] — 2026-12-04 — Garage and charging point licence: the application and the verification

The garage and charging point licence application (X7.1): one application covers a garage and/or a charging point — the fee `GAR_APP` first, then the module's own five-section form, the papers, and the DSCC verification. The chain reaches the **site visit**; the visit's screen, the CRO's decision, the `GAR_LIC` fee and the licences are **X7.2**.

### Added
- **The module `backend/apps/garage`** — `application_form.py` (the module **owns** its form: the request ticks `wants_garage` / `wants_charging`, the premises, the garage, the charging point, the safety — registered with `licence_apps.register_form`), `services.py` (the form rules, the ward from the map pin, the override reason), `serializers.py`, `views.py` (the staff options, the citizen options, the counter entry, the verification panel), `urls.py`, `enums.py`, `notifications.py`.
- **The chain** `SUBMIT → VERIFICATION (licence_verification_officer, gate DOCS_VERIFIED, entry UNDER_VERIFICATION, done AWAITING_ISSUE) → SITE_VISIT (garage_inspector)` — seeded by `seed_policies._garage_chain()`; the generic X3.2 chain it replaces is recorded in `_OLD_CHAINS`.
- **The per-NID limits of the two kinds** — the application takes a place of the **garage** limit and/or the **charging** limit, by its ticks. The module registers its own rule (`workflow/licence_apps.register_limit_kinds`), and the engine reserves each kind in turn. The **charging counter**, which the X2.6 TODO said was missing, is now registered (`person/counters.py::charging`, `person/apps.py`).
- **The charging point's owner** — `ChargingPoint.owner_person` → `person.Person` (PROTECT). The charging point's owner is the applicant of the licence, and the hub report needs to name them.
- **The papers of the garage and of the charging station** — the four photos (`garage_photo_front`, `garage_photo_inside`, `garage_photo_chargers`, `garage_photo_meter`), the `electricity_meter` and the `government_approval` join the document catalogue (`workflow/required_documents.py::GARAGE_DOCUMENTS`) and the `LICENCE_DOCS_GARAGE_LICENCE` setting. The **charging station's** papers are required **only** when the charging tick is on (`required_documents.wants_charging_of`).
- **Three notifications** — `garage.fee_due`, `garage.returned` and `garage.approved`, all reaching the **APPLICANT** by SMS, EMAIL, IN_APP and PUSH. Their context holds the application number, the fee, the kind applied for and the reason — never a NID, a mobile number or an address.
- **The API** — `/garage/options/`, `/garage/citizen/options/`, `/garage/counter/applications/` (+ `/form/`, `/documents/`, `/submit/`), `/garage/verification/{id}/`.
- **The frontend** — the citizen's five-section garage form (the garage and charging cards follow the ticks), the officer's garage sections and the garage verification panel (the mock NID portal's result), the counter page (`/garage/counter`, `application.create_counter`), the `garage` menu item and the `garage` i18n namespace in Bangla and English.
- **Four new refusal codes** — `GAR_FORM_INVALID`, `GAR_FORM_INCOMPLETE`, `GAR_NO_LICENCE_KIND_REQUESTED`, `GAR_WARD_OVERRIDE_REASON_REQUIRED`.
- **ADR-X56** — the garage application has its own chain, its own form and its own papers; the generic engine is tested on the types that still carry it.

### Changed
- **`engine._check_licence_chain`** accepts a chain that ends at a **site visit** with no issuing step (`ends_at_visit`), and skips the licence-fee check for it — the `GAR_LIC` fee is X7.2's business.
- **`workflow/licence_apps`** — `register_limit_kinds` / `limit_kinds` / `_reserve_kinds`: a module may register the per-NID limit kinds its application takes a place of. A type with no rule keeps the one kind of `NID_KIND`.
- **`workflow/required_documents`** — `documents_for` and `by_key` take the `wants_charging` flag, so the required list of a garage application follows the tick.
- **`licensing/serializers.py`** — `_PermitSerializer.status` is now a `ChoiceField` of `LicenceStatus.choices` (it was a plain `CharField`, which made the generated OpenAPI schema type it as a bare `string` and broke the frontend's typecheck).

### Database (migrations: `geo/0008_charging_point_owner`)
- **`geo/0008_charging_point_owner`** — the `ChargingPoint.owner_person` column (reversible).

### Fixed
- **The pre-existing frontend typecheck error** at `LicenceProfilePage.tsx:189` (`_Permit.status` typed as `string`) — fixed at the **source** in the backend serializer, not with a cast; the OpenAPI schema and `schema.d.ts` were regenerated.
- **`common.yes` / `common.no` do not exist at the root of the `common` namespace** — the garage namespace gained its own `application.yes` / `application.no`, and the panels use them.
- **A real bug in `iam/0019_x34_committee_organisation`** (found by the migration reversibility test, pre-existing and **not** caused by X7.1) — the reverse deleted the committee organisation with the ORM, whose collector walks the references of an organisation across *every* app (the licences of a manufacturer, the fees of a treasury, the reports of a committee) to honour the PROTECT on those foreign keys. Every one of those apps depends on an iam migration **after** `0019`, so Django had already unapplied them and dropped their tables; the collector then asked a table that was no longer there and the reverse died with `relation "licensing_licence" does not exist`. The delete is now raw SQL, scoped to `iam_organisation` — nothing outside iam is touched, and nothing outside iam can still point at the organisation because those tables are gone by then. **The test was not weakened** (AGENTS.md rule 14): it now passes.

### Docs
- `docs/DECISIONS.md` (**ADR-X56**), `docs/API.md`, `docs/RBAC.md`, `docs/BUSINESS_RULES.md`, `docs/UI_GUIDE.md`, `docs/reports/SYSTEM_INVENTORY.md`, `CONTEXT_CLAUDE.md`, `TODO.md`, `STATUS.md`.

### Known gaps
- The **site visit's own screen and checklist** are X7.2 — X7.1 reaches the step, but the inspector's booking screen does not exist yet. *(closed by X7.2)*
- The **`GAR_LIC` fee, the CRO's decision and the licences** (and their PDFs) are X7.2. *(closed by X7.2)*
- The application carries **no licence kind** yet (`licensing.Licence` of kind GARAGE / CHARGING is X7.2's), so it makes **no hub report** yet.
- The module has **no renewal** — a garage licence renewal belongs to X7.2 with the licence itself.
- The counter page points at the **shared** payment panel of X2.3, not at a garage-specific one.
- The **manual tests** are the human's to run and record (apply for both as a citizen, verify as the DSCC).
- `make ci` and `make e2e` are the human's gate.

### Tests
- **Backend** — the whole suite in Docker with the whole machine (`pytest -n logical --dist worksteal`): **3149 passed, 4 skipped, 0 failed** (32m37s). Before the `iam/0019` fix (see **Fixed**) the same run was 3145 passed / 4 skipped / **3 failed** — the three `test_migrations_reverse.py` cases on `iam`; the file's 24 cases all pass now.
- `apps/garage` — the module's own tests (the API, the application, the notifications); the generic engine's tests now ride on the **renewal** and the **manufacturer** (the same rules, on the types that still carry the generic engine — nothing weakened, AGENTS.md rule 14); the frontend `features/garage/garage.test.tsx` — 6 tests.
- **Frontend** — the whole suite: **785 tests in 124 files, all passing** (65s). Typecheck, ESLint and `format:check` clean; `vite build` green.

## [Phase X6 audit] — 2026-12-04 — Audit of the driving licence phase
The `/audit-phase X6` run: every sub-phase prompt checked against the code, the tests and the documents. **PASS with deferred items** — 75 items checked, 7 gaps built, 18 bugs fixed, every sub-phase PASS. The report is `docs/reports/audit-phase-X6.md`.

### Fixed
- **The learner permit and the driving licence carried no photo (HIGH).** The photo arrives as an *application* document and the licence PDF prints the *person's* photo document; nothing copied it across, so every driving licence went out without a face. `person.services.copy_photo_from_application()` copies the newest photo document onto the person at issue time (a person who already has a photo keeps their own).
- **The mock NID check never ran for a driving application (HIGH).** The verification officer's screen always said "not checked yet". The driving application now registers the check and the submit runs it.
- **A passed applicant could sit the exam again (HIGH)**, and a later failure un-passed them. A passed application is refused another attempt (`DL_EXAM_ALREADY_PASSED`).
- **`record_absence` bypassed every retake rule (HIGH)** — the wait, the cap and the permit's validity. The absence now goes through the same gates as an attempt.
- **`raise_flag` wrote the application with no audit record (MEDIUM).** A system that flags an applicant as under-age is a write the city may be asked about.
- **`next_attempt_no` could collide with an existing attempt (MEDIUM)** — a 500 instead of a clean refusal.
- **The assignment refusal was not audited (MEDIUM)**, though the docs say it is.
- **The old `DriverLicence` rows were never mapped to DRIVING licences (MEDIUM)** — a migrated driver had a card but no licence in the new system.
- **The closed learner permit had nowhere to be shown (MEDIUM).** ADR-X54 says it stays readable "on the driving licence's page"; the API had no such field. `LicenceDetailSerializer` gained `learner_permit` and the licence profile page shows it.
- **The driving licence's issue was not atomic (MEDIUM)** — the licence was created and the permit closed in two steps, so a failed close left a second live document behind. The issue, the close and the driver-profile link are now one transaction.
- **`DL_EXAM_SLOT_FULL` did not exist (LOW)** — the X3.3 engine raises `SLOT_FULL`; the docs named a code that no code ever raised.
- **`DL_EXAM_PASS_PERCENT` sat in the wrong settings group (LOW)** — the only `DL_` setting outside `driving`. The group is a UI grouping and the checklist engine reads the setting by its key, so nothing else changed.
- **The exam result's SMS did not name the application (LOW)** — an applicant with two driving applications could not tell which one the message was about.
- **The driving events had no PUSH channel (LOW)** — all six now declare SMS, EMAIL, IN_APP and PUSH.
- **The exam result had no delivery test at all (LOW)** — seven tests now prove that each of the six driving events reaches the applicant by SMS, in the inbox and on the phone, and that no context carries a NID, a mobile number or an address.
- **The counter asked for the blood group twice (LOW)** — and threw the applicant's copy away, because the blood group belongs to the driver's profile, not to the person's identity. It is asked once now, in the form, as a select from the server's list.
- **The new notification tests could not find the `examiner` fixture (MEDIUM).** The file imported the learner permit's fixtures and the exam's helpers but not the exam's `examiner` fixture, so four of the seven delivery tests never ran their body — the delivery was unproven, which is the very thing the file was written to prove.
- **A person test still expected the old role set (MEDIUM).** The audit gave `person.nid_verify` to the `licence_verification_officer` (the officer must be able to run the check on the driving application), and `test_the_default_roles_that_may_press_verify_nid` still listed the six roles from before. The test was updated, not weakened: it names the seventh role and says why.
- **Ten doc contradictions fixed** — `docs/API.md` (the error codes, the `learner_permit` field), `docs/BUSINESS_RULES.md` (the channels, the settings group, the slot code), `docs/UI_GUIDE.md` (the counter's blood group), `docs/reports/SYSTEM_INVENTORY.md` (the counts, the channels, the counter) and `ABOUT.md`.

### Added
- **`learner_permit` on the licence's detail** — `{id, licence_no, status, status_reason, valid_from, valid_until}`, or `null` for a licence with no permit (ADR-X54).
- **The audit's regression suite** — `backend/apps/driving/tests/test_x6_audit_regressions.py` (20 tests) and `backend/apps/driving/tests/test_x62_notifications.py` (7 tests).
- **ADR-X55** — the driver's minimum age is the `DL_MIN_AGE` setting, **not** the gazetted `MIN_AGE` (which governs the e-rickshaw *owner*). The two are never reconciled automatically, and the age always comes from `Person.date_of_birth` — never from the NID's digits.

### Database
- **`core/0017_x62_exam_pass_percent_group`** — the data migration that moves `DL_EXAM_PASS_PERCENT` from the `licence` group to the `driving` group (and back).
- **`licensing/0008_x63_map_legacy_driver_licences`** — the data migration that maps each old W9.2 driver card to a DRIVING licence carrying `legacy_reference = "DRIVER_CARD:<uuid>"` (and back).

### Docs
- `docs/reports/audit-phase-X6.md` (the report), `docs/DECISIONS.md` (**ADR-X55**), `docs/API.md`, `docs/BUSINESS_RULES.md`, `docs/UI_GUIDE.md`, `docs/reports/SYSTEM_INVENTORY.md`, `ABOUT.md`, `TODO.md`, `STATUS.md`.

### Known gaps
- The manual tests of X6.1, X6.2 and X6.3 are the human's to run and record.
- The **independent X6.1 review** (★, a fresh session, ADR-X20/ADR-X38) is still owed — the audit does not replace it.
- `make ci` and `make e2e` are the human's gate.

### Tests
- `apps/driving` **140 passed** (27 new), with `apps/notify` and `apps/licensing` **402 passed** together; the migration reversibility **22 cases** passed; the frontend **123 files / 779 tests passed**; `ruff check`, `ruff format --check` and `mypy apps config` clean over 816 files; `makemigrations --check` clean; the **whole backend suite 3108 passed, 4 skipped, 0 failed** in Docker with the whole machine (`pytest -n logical --dist worksteal`, 32 minutes); the generated doc sections (RBAC, API, DATABASE) in sync.

## [X6.3] — 2026-12-04 — Driving licence: the issue, the lifecycle, the retirement of the old card
The DSCC e-rickshaw **driving licence** itself: the fee after the exam, the issuing officer's decision, the licence with its photo, QR and note, the learner permit's closing, the renewal, the suspend/reinstate/cancel and expiry, the assignment rule — and the retirement of the legacy W9.2 driver card (ADR-X54).

### Added
- **The driving tail of the chain** — `EXAM → LICENCE_FEE (PAYMENT, DL_LIC, entry LICENCE_FEE_DUE) → DECISION (TASK, dl_issuing_officer, entry AWAITING_DECISION) → ISSUE_LICENCE (SYSTEM, entry ISSUED)`. The `dl_issuing_officer` role existed (it held no policy until now); it decides with a reason and may disapprove.
- **The driving issuer** (`backend/apps/driving/issue.py`) — issues the **DRIVING** licence (not the learner permit) at the chain's last issue step: the photo, the QR and the note `এটি বিআরটিএ ড্রাইভিং লাইসেন্স নয়` / *This is not a BRTA driving licence*, valid `LICENCE_VALIDITY_DRIVING` (60 months), numbered `{CITY}-DL-{YYYY}-{SEQ:6}`. It is **idempotent** — an application that already has its DRIVING licence gets that one back. It **closes the learner permit** (`ACTIVE → CLOSED`, the reason `DL_SUPERSEDED_BY_DRIVING_LICENCE`, with a `CLOSED` event) and keeps it readable. The `DL_LIC` fee must stand: a reversed or refunded payment stops the issue (`DL_FEE_NOT_PAID`).
- **The driver profile link** — `person.services.ensure_driver_profile()` is called for the applicant, so the licence's holder has a driver profile; the licence is visible on it (`driving_licence` on the driver summary, and a section on the driver's profile page).
- **New settings** — `DL_RENEWAL_REQUIRES_MEDICAL` (on) and `DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT` (off), in the `settings.dscc.driving` group, with their Bangla and English names, descriptions and bounds.
- **New business-rule messages** — `DL_FEE_NOT_PAID`, `DRIVER_CARD_RETIRED`, `APPLICATION_TYPE_RETIRED` and the rest of the retirement codes. All neutral.
- **Notifications** — `driving.licence_issued` (audience APPLICANT, SMS is a key event), registered in all three notify files with its Bangla and English names and bodies. The context carries no NID, no mobile and no address.
- **Frontend** — the driving licence section on the driver's profile page (the number, the expiry, the expired and suspended chips) in Bangla and English.

### Changed
- **`apps/workflow/management/commands/seed_policies.py`** — the driving chain gains the fee, the decision and the second issue; the policies of the retired types are **closed, not deleted** (`deactivate_retired_policies`).
- **`apps/workflow/licence_apps.py`** — `DRIVER_CARD` is retired: it can no longer be created (`APPLICATION_TYPE_RETIRED`).
- **`apps/person/licences.py`** — `apply_driver_licence` refuses the retired type (`DRIVER_CARD_RETIRED`); the old rows and the old PDF endpoint stay readable.
- **`apps/fleet/services.py`** — `assign_driver` refuses a driver with no **valid** DRIVING licence when `DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT` is on. The refusal is neutral and audited.
- **`apps/licensing/checklists.py`** — the **L4 fix**: a section of a `DL_EXAM` template with no pass mark of its own is judged by the kind's own setting (`SECTION_PASS_FALLBACK` / `section_pass_mark`), so a published template with no section mark no longer passes everybody.
- **`apps/workflow/engine.py`** — `_check_licence_chain` works from the **first** issue of the chain, so a chain with two issuing steps (the driving one) has a stage to enter; before, only a chain with exactly one issuing step was accepted and the driving policy was refused (`POLICY_INVALID`).
- `apps/fleet/profiles.py` and `apps/fleet/profile_serializers.py` — the driver summary carries the driving licence.

### Database
- **No new migration.** Everything reuses the X3.1 licence models and the X6.1/X6.2 ones; `makemigrations --check` is clean.

### Docs
- `TODO.md` (X6.3 ticked, the L4 follow-up closed), `STATUS.md` (`Revision X: 29/36`, next X7.1), `docs/DECISIONS.md` (**ADR-X54**), `docs/API.md`, `docs/RBAC.md` (generated), `docs/BUSINESS_RULES.md`, `docs/UI_GUIDE.md`, `docs/SECURITY.md`, `DATABASE.md` (generated), `ABOUT.md`, `docs/reports/SYSTEM_INVENTORY.md`, `CONTEXT_CLAUDE.md`.

### Known gaps
- The issuing officer has no screen of their own: the decision is made on the shared review page.
- The citizen has no page of their own for the driving licence or the renewal (only the staff driver profile shows it).
- The renewal has no reminder job of its own (the X3.1 licence reminders cover the expiry).
- The old driver's PDF is still served but is not listed on the new licence's page.
- The manual tests (pay the `DL_LIC` fee, approve with a reason, open the PDF, scan the QR and file a case, renew) are the human's to run and record.

### Tests
- `backend/apps/driving` 113 passed — **27 new for X6.3**: the chain's shape, the issue's idempotency, the fee standing, the permit's closing, the renewal's dates, the medical gate (on and off), the assignment setting (on and off), the retired type, the QR that leads to the licence's profile, the case's payer, and the exam's per-section pass mark (the L4 fix). `apps/person` (the rewritten W9.2 file — the tests **moved** with the behaviour, nothing weakened, AGENTS.md rule 14) and `apps/workflow` green. `ruff`, `ruff format` and `mypy` clean over 814 files; `makemigrations --check` clean. The frontend: **123 files / 775 tests passed**, typecheck, lint and `format:check` clean. The **whole backend suite**: **3078 passed, 4 skipped, 1 failed** — the failure is `test_migrations_reverse.py` (`iam`), the pre-existing parallel collision between two xdist workers reversing the `iam` migrations on the same `--reuse-db` database (the file passes alone and the collision reproduces on the pre-X6.3 baseline). Three defects were found by these gates and fixed before the commit: the chain validator refused a chain with **two** issuing steps (the driving one), so the driving policy was refused (`POLICY_INVALID`); the seed's policy test still expected the retired `DRIVER_CARD` type to have an active policy (it now expects none, and a new test covers that a leftover policy is closed rather than deleted); and the frontend's `noCityName` test caught the new labels naming the city ("ডিএসসিসি ড্রাইভিং লাইসেন্স") — they now take `{{cityShort}}` like every other string that names the city (X2.5).

## [X6.2] — 2026-12-04 — Driving licence: the exam
The DSCC e-rickshaw **driving exam**, run by the `dl_examiner` on the X3.3 engine (the exam centre, the published slot and the score sheet). The exam comes **after** the learner permit and the driving licence itself is out of scope (X6.3).

### Added
- **A new table `driving_exam_attempt`** (`backend/apps/driving/models.py`) — the thin record of *an attempt*: which number it was, when, who took it, how it ended (`PASS` / `FAIL` / `ABSENT`), the signed score sheet (`run`) and the appointment the applicant did not come to (`appointment`). The marks themselves stay in the shared X3.3 engine (`licensing.ChecklistRun` and its answers); the attempt row is what the rules count. Unique `(application, attempt_no)`.
- **The exam rules** (`backend/apps/driving/exam.py`) — the eligibility check, the slot booking and cancellation, the attempt record, the pass/fail decision over the three parts of the `DL_EXAM` checklist (written, oral, practical), the retake wait, the attempt cap and the absence rule. Every number is read from master settings at use time.
- **The exam stage** — a new `EXAM` step in the driving chain, a `TASK` stage for the role `dl_examiner` with the gate `EXAM_SETTLED` and `allow_reject`. The stage waits for a time: the application stays `ISSUED` (the permit is held) until the exam is booked, then it is `EXAM_SCHEDULED`; the settled result is `EXAM_PASSED`.
- **A new gate `EXAM_SETTLED`** (`backend/apps/driving/gates.py`), registered from the driving module's own `AppConfig.ready` — the module owns the rule, so it registers it. The new message `GATE_EXAM_SETTLED` is neutral.
- **New settings** — `DL_RETAKE_WAIT_DAYS` (7), `DL_MAX_ATTEMPTS` (3) and `DL_MISSED_COUNTS_AS_ATTEMPT` (on), in the existing `settings.dscc.driving` group with their Bangla and English names, descriptions and bounds.
- **New business-rule messages** — `DL_EXAM_NOT_ELIGIBLE`, `DL_EXAM_ATTEMPTS_EXHAUSTED`, `DL_EXAM_WAIT_NOT_OVER`, `DL_EXAM_PERMIT_EXPIRED`, `DL_EXAM_NOT_BOOKED`, `DL_EXAM_ALREADY_RECORDED` and `DL_EXAM_NO_ATTEMPT`. All neutral; none of them names the applicant's details.
- **Notifications** — `driving.exam_result` (audience APPLICANT, SMS is a key event), registered in all three notify files with its Bangla and English names and bodies. The context carries the outcome, the attempt number, the attempts left and the next date — never a NID, a mobile or an address.
- **The examiner's API** (`backend/apps/driving/exam_views.py`, `exam_serializers.py`) — six endpoints under `/api/v1/driving/exam/`: the list of applications awaiting the exam, the summary of one (the permit, the attempts, the appointment, the pass mark), the booking, the cancellation, the attempt (the score) and the absence. Permission `appointment.schedule`.
- **Frontend** — the examiner's screen (`/driving/exam`, the `driving` officer menu group), the exam API layer, the `drivingExam` nav item (bn + en) and the `exam` i18n block (bn + en).

### Changed
- **`apps/workflow/transitions.py`** — a new type-aware `can_move_for(current, to, app_type)`. `ISSUED` is terminal for every licence chain except the driving one, which may go on to `EXAM_SCHEDULED`, `EXAM_PASSED` and `EXAM_FAILED` (ADR-X53). `set_state` uses it. No other licence chain changes.
- **`apps/workflow/engine.py`** — `_check_licence_chain` accepts a driving chain whose step after the issue is the exam, and `complete_application` knows that the driving chain may end in `EXAM_PASSED`, `EXAM_FAILED` or `REJECTED` rather than `ISSUED`.
- **`apps/licensing/enums.py`** — a new `is_open_for_work(app)`: every licence application is open while it is on its way, and the driving one is open in `ISSUED` as well (the permit is held and the exam is still to come). `apps/licensing/appointments.py` and `apps/licensing/checklists.py` use it in place of the raw `LICENCE_IN_PROGRESS_STATES` test.
- **`apps/workflow/management/commands/seed_policies.py`** — the driving chain gains the `EXAM` step; X6.1's learner-permit chain joins `_OLD_DRIVING_CHAINS`, so re-seeding replaces it idempotently rather than leaving two chains.
- **`apps/core/management/commands/purge_demo_data.py`** — the driving exam attempts go with the other demo data.
- The OpenAPI schema (`frontend/src/shared/api/schema.d.ts`) gained the six exam paths; the diff is purely additive.

### Database
- `driving/0001_initial_exam_attempt` — the `driving_exam_attempt` table (new app, initial migration). Reversible: the reverse drops the table.

### Docs
- `TODO.md` (X6.2 ticked), `STATUS.md` (`Revision X: 28/36`, next X6.3), `docs/DECISIONS.md` (ADR-X53), `docs/API.md` (the driving exam endpoint group), `docs/RBAC.md` (generated), `docs/BUSINESS_RULES.md` §6d-7, `docs/UI_GUIDE.md` §11k-2, `docs/SECURITY.md`, `DATABASE.md` (generated), `ABOUT.md`, `docs/reports/SYSTEM_INVENTORY.md`, `CONTEXT_CLAUDE.md`.

### Known gaps
- The driving licence itself (X6.3) is not built: the `DL_LIC` fee and the `DRIVING` licence kind still belong to X6.3.
- The citizen has no page of their own for the exam; the examiner's screen is the entry point and the score sheet is the shared checklist screen.
- The manual tests (an applicant sits and passes, an applicant fails and retakes, an applicant runs out of attempts) are the human's to run and record.

### Tests
- `backend/apps/driving` 60 passed — the eligibility rules with the settings changed (the wait, the cap, the absence), the pass and the fail paths, the slot booking concurrency (the row lock reused from X3.3), the permit-expiry gate and the notifications. The full backend suite: **3062 passed, 4 skipped, 1 failed** — the failure is `test_migrations_reverse.py` (`iam`), a pre-existing parallel collision between two xdist workers reversing the `iam` migrations on the same `--reuse-db` database while the other worker queries `licensing_licence`; the file passes alone and the collision reproduces on the pre-X6.2 baseline (it dates back to Phase 7.2). `ruff`, `ruff format` and `mypy` clean over 776 files. The frontend: 123 files / 775 tests passed, typecheck and lint clean.

## [X6.1] — 2026-12-04 — Driving licence: the learner permit
The DSCC e-rickshaw **learner permit**, online and at the counter. The `DRIVING_LICENCE` application type is re-purposed from X3.2's fee-first DRIVING licence to the learner permit (ADR-X51); the exam (X6.2) and the driving licence itself (X6.3) are out of scope.

### Added
- **A new backend app `backend/apps/driving/`** — the learner permit module (REVISION_X §4 gives driving licence its own app):
  - `application_form.py` — the two form sections (`personal`: name in Bangla and English, father, mother, mobile, e-mail, blood group; `address`: address, ward, thana, district, post code), registered with `licence_apps.register_form` so the citizen's ordinary save endpoint drives it.
  - `services.py` — the minimum-age check (`DL_MIN_AGE`, 18) from `Person.date_of_birth` via `Person.age_on`; the age is **never** derived from the NID digits. `Flag.AGE_CHECK` is raised at the save (the submit's refusal rolls back its own writes). The refusal is neutral: `DL_TOO_YOUNG`, rule code `MIN_AGE`.
  - `views.py` / `urls.py` — the counter entry (`/driving/counter/applications/`, `…/documents/`, `…/submit/`, permission `application.create_counter`), the staff options (`/driving/options/`, `page.applications`), the citizen options (`/driving/citizen/options/`), the verification screen (`/driving/verification/{id}/`) and the learner permit (`/driving/applications/{id}/permit/`).
  - `apps.py` — wires the form and the issuer hook (`application_issue.register_issuer`), following the manufacturer's pattern.
- **The counter entry** — the first `channel=COUNTER` caller: `licence_apps.create(..., channel=Channel.COUNTER)` sets `assisted_by`. The person is found by NID or created. The same form, the same age check and the same papers as online. The counter role is **`data_entry_operator`** (`counter_operator` does not exist in the IAM registry, ADR-X21 item 4).
- **The chain** — `SUBMIT → LEARNER_FEE (PAYMENT, DL_LEARNER) → VERIFICATION (TASK, licence_verification_officer) → ISSUE (SYSTEM, ISSUE_LICENCE)`, replacing X3.2's generic licence chain for `DRIVING_LICENCE`. The form now opens **at the creation** (no fee-first gate) and the `DL_LEARNER` fee is invoiced **after** the submit — the one licence whose fee does not come first (ADR-X51). `LICENCE_KIND[DRIVING_LICENCE] = LEARNER`; the per-NID limit kind stays `DRIVING`.
- **The learner permit** — a `LEARNER` licence, valid `LICENCE_VALIDITY_LEARNER` (90 days), numbered `{CITY}-LRN-{YYYY}-{SEQ:6}`, with the photo, the QR and the note **`শুধুমাত্র শেখার জন্য; রাস্তায় যাত্রী পরিবহন করা যাবে না`** / *For learning only; passengers may not be carried on the road.* (ADR-X52).
- **Settings** — a new group `settings.dscc.driving` with `DL_MIN_AGE` (18), `DL_REQUIRE_EDUCATION` (off) and `DL_REQUIRE_TRAINING` (off); the new permission `settings.dscc.driving` (`dscc_admin`).
- **Notifications** — `driving.fee_due`, `driving.returned` and `driving.approved` (audience APPLICANT, SMS among the channels), registered in all three notify files. The context carries no NID, no mobile and no address.
- **Frontend** — the citizen's driving form (two sections, each saved on its own, the blood group a select whose choices come from the server's options, the refused fields named), the officer's driving panels on the shared review page (the mock NID check result and the learner permit with its PDF), the counter page (`/driving/counter`), the `driving` menu group and route, and the `driving` i18n namespace (bn + en).

### Changed
- `apps/workflow/licence_apps.py` — `DRIVING_LICENCE` no longer has an app fee at creation and opens its form immediately; its licence kind is `LEARNER`. The manufacturer and the garage paths are untouched.
- `apps/workflow/management/commands/seed_policies.py` — the driving chain replaces the generic one idempotently.
- `apps/licensing/documents.py` — the LEARNER note is the exact text above.
- `frontend/src/features/licenceApps/pages/LicenceApplicationPage.tsx` and `LicenceAppReviewPage.tsx` — the driving form and the driving panels are rendered beside the manufacturer's; the shared pages still carry the other types.
- The OpenAPI schema (`frontend/src/shared/api/schema.d.ts`) gained the eight driving paths; the diff is purely additive.

### Docs
- `TODO.md` (X6.1 ticked), `STATUS.md` (`Revision X: 27/36`, next X6.2), `docs/DECISIONS.md` (ADR-X51, ADR-X52), `docs/API.md` (the driving endpoint group), `docs/RBAC.md` (generated), `docs/BUSINESS_RULES.md` §6d-6, `docs/UI_GUIDE.md` §11k, `docs/SECURITY.md`, `DATABASE.md` (generated), `ABOUT.md`, `docs/reports/SYSTEM_INVENTORY.md`, `CONTEXT_CLAUDE.md`.

### Known gaps
- The exam (X6.2) and the DRIVING licence issue (X6.3) are not built: the `DL_LIC` fee and the DRIVING licence kind still belong to X6.3.
- The legacy W9.2 driver card (`apps/person/licences.py`, `DRIVER_CARD`) still runs beside this module; X6.3 retires it.
- The counter payment is not taken on the driving page — the counter panel of X2.3 records it, and the page says so.
- The manual tests (apply online and apply at the counter, each ending in a learner permit) are the human's to run and record.

### Tests
- `backend/apps/driving` 35 passed (the counter entry, the age check, the limit, the options, the permit, the citizen options). A regression over workflow, licensing, notify, iam, core, manufacturing, person, finance and driving: **2153 passed, 4 skipped**. `ruff`, `ruff format` and `mypy` clean over 782 files. The frontend: 122 files / 771 tests passed, typecheck and lint clean.

### Fixed
- The X3.1 licence test asserted the **old** LEARNER note's wording; it now asserts ADR-X52's exact text.
- The notify completeness test requires a file that emits an event whose code is a variable to be listed in `DYNAMIC_EMITS`; `driving/notifications.py` is now, with its three codes.

## [Phase X5 audit] — 2026-12-04 — Phase X5 audited: 4 bugs and 1 gap fixed
The phase audit proved that everything the X5 prompts asked for exists and works. Every sub-phase is PASS; the report is [`docs/reports/audit-phase-X5.md`](docs/reports/audit-phase-X5.md). Tag `phase-X5-audited`.

### Fixed
- **The Police read every manufacturer's NIDs (ADR-X49).** `report.operations` is a generic "run fleet and zone reports" permission that the Police roles hold too, so holding it was enough and the scope fell back to "everything": the X5.5 fixed reports answered 200 with every manufacturer's rows, including the owner's and the buyer's NID in full. The audience is now the organisation — the DSCC sees every manufacturer, a manufacturer its own rows, everybody else none. The `MODEL_LICENCES` dataset follows the same rule, and the `CHASSIS` dataset's NID columns are empty for everyone else while its four earlier columns stay readable.
- **A closed sale was still a sale.** `manufacturing.selectors._current_sales` kept a closed sale as a fallback while the `CHASSIS` dataset took only the current one, so the chassis ↔ registration list showed a sale date and a buyer NID for an unsold chassis. Both take the current sale now.
- **A MANUFACTURER scope filtered the wrong column.** The scope holds organisation ids (the validator in `iam/apps.py` checks them against `Organisation`) but the reports filtered `Manufacturer.pk__in`, so a scoped officer saw nothing at all.
- **The two X5.5 endpoints were unbounded.** They now cap at `RUN_MAX_ROWS` (1000) and report `truncated`, like the builder's run; the totals still count every row.
- **The model's own status reached nobody (ADR-X50).** `model_status` was in the production row but in no column and no filter, so a withdrawn model looked exactly like an approved one. It is now a column of the `MODEL_LICENCES` dataset and of the fixed report's table, shown beside the licence's status, and each status has its own filter.
- **Four `mypy` errors in the X5.5 code** and two stale docstrings in `fleet/services.py`. `mypy apps config` is clean over 768 files.
- **The X5 migrations were not reverse-tested.** `fleet/0021`, `fleet/0022`, `fleet/0023` and `iam/0020` now run backwards and forwards again.

### Docs
- `docs/API.md`, `docs/BUSINESS_RULES.md` §6d-5, `docs/UI_GUIDE.md` and `docs/DECISIONS.md` (ADR-X46 amended, ADR-X49 and ADR-X50 added) match the code.

### Known gaps
- Nothing new. The deferred items are the ones the phase already had: M1 of X5.2, ADR-X44 point 9, ADR-X46's and ADR-X50's judgement calls, the manual tests of every sub-phase, no demo speedometer seeded, no browser spec for the X5.5 page, and `e2e/manufacturer.spec.ts` skipping itself while a committee is active.

### Tests
- `apps/reports` + `apps/manufacturing` 203 passed (16 new audit regressions), the migration reversibility 20 passed (+4 X5 cases), the frontend 121 files / 766 tests passed, `ruff` and `mypy` clean. The whole backend suite and `make e2e` are the human's gate.

## [Phase X5] — 2026-12-04 — Manufacturer licence and model approval closed
The phase is closed with all five sub-phases built: X5.1 (company application, documents, first model), X5.2 (committee, factory visit, licence and the company login), X5.3 (renewal, more models, a larger quota), X5.4 (chassis quota, part numbers, sale code, silent check, freeze) and X5.5 (production against quota, chassis ↔ registration). Tag `phase-X5`.

### Delivered
- A manufacturer applies as a company, is checked by a committee and a factory visit, and gets a model licence, a quota and a portal login; the renewal, a second model and a larger quota work from the portal.
- A chassis needs its part numbers and a plate photo, takes one place of the quota, is sold with a one-time code or the buyer's NID, and is frozen and alerted to DSCC and the Police on five wrong checks or a duplicate number.
- The reports show production against the quota and which registration number went to which chassis, for DSCC and for each manufacturer (its own rows only).
### Gaps
- The human's manual tests of X5.1 to X5.5 are still pending (the reports, the sale code as a citizen, the freeze by wrong codes, the DSCC alert).
- The fixed reports have no filters and no export of their own; the builder's saved reports carry that. The totals count the rows shown, not the whole table.
- No browser spec for the X5.5 officer page (backend and screen tests only).
- A chassis that DSCC staff create or import takes no quota and needs no part numbers or photo (ADR-X44 point 9) — the human decides whether to keep that.
- The company-e-mail refusal (M1 of X5.2) tells a paying applicant which addresses already have an account.
### Bugs
- Fixed during the phase: the `MODEL_LICENCES` dataset was visible to nearly every staff role (`chassis.view` is held widely) and is now visible only with `page.manufacturer` or `report.operations`; the dataset's saved filters were advertised but not applied, so a filtered report returned more rows than it should.
- Open: no known high.
### Manual tests
- Pending (human): the X5.5 reports as DSCC and as the demo manufacturer, and an export of the MODEL_LICENCES dataset; the X5.4 sale code as a citizen, the freeze by wrong codes and the DSCC alert; the X5.3 second model and larger quota; the X5.2 committee, visit and company login; the X5.1 application.
### Verify
- `make ci` green on the last Docker run (2026-12-03, X5.4): backend 2967 passed / 4 skipped, coverage 94.14 %, frontend 760; e2e 45 passed, 1 flaky. X5.5 was verified without Docker (a local venv + uv + a local PostGIS): `apps/reports` 113 passed, the X5.5 file 16 passed, the frontend 765 passed, lint and build green. The failures that remain need the `minio` or the `db` host and fail the same way on the parent commit — no regression. The whole backend suite was not run to the end, so the human's `make ci` is still the gate for the phase.

## [X5.5] — 2026-12-03 — Manufacturer reports: production against quota, chassis ↔ registration
### Added
- Report "Production against quota" (`GET /api/v1/reports/fixed/manufacturer-production/`): one row per (manufacturer, model) with the licence number and status, the valid-until date, the quota total / used / remaining and the chassis counts (created, approved, sold, registered, frozen), plus totals over the rows shown.
- Report "Chassis and registration" (`GET /api/v1/reports/fixed/chassis-registrations/`): chassis number, manufacturer, model, status, sale date, buyer NID, registration number, owner name and NID, zone and ward.
- Officer page "Manufacturer production and quota" (`/reports/manufacturer-production`) with both tables and the quota tiles.
- Report builder dataset `MODEL_LICENCES`: the same production rows as a dataset, with the filter set of the other datasets.
- The CHASSIS dataset gains the columns `manufacturer_code`, `model_name`, `approval_status`, `sale_date`, `buyer_nid`, `registration_no`, `owner_name`, `owner_nid`, `zone`, `ward`, `frozen`.
### Changed
- The quota numbers come from the MODEL licence, not from the chassis count (ADR-X46): a chassis DSCC staff created takes no quota place, so the two are shown side by side and never mixed.
- A model without a licence is listed with an empty quota (never a zero).
- The rows are grouped by the approved model (`approved_model`), not by the free-text model field.
- The new reports are readable with `report.operations` (DSCC) or `page.manufacturer` (a manufacturer, its own rows only). No new permission: the count stays 149.
### Removed
- Nothing.
### Database
- `reports/0005_x55_model_licences_dataset` (the new dataset choice on `ReportDefinition.dataset`; reversible, no data change). Servers: `migrate`, restart worker and beat.
### Docs
- ADR-X46 (the grouping key, the quota source, the model without a licence, the scoping, the NIDs in full). `docs/API.md`, `docs/RBAC.md`, `DATABASE.md` and the frontend types regenerated.
### Fixed
- The `MODEL_LICENCES` dataset is visible only to the roles that may read the report (`page.manufacturer`, `report.operations`); it is hidden from a police officer.
- The saved filters of the `MODEL_LICENCES` dataset are applied again: a capacity or a status filter narrows the rows, and a filter on a zone or a ward — which a production row does not carry — is refused with `REPORT_FILTER_UNSUPPORTED` instead of silently returning more rows than the filter asks for.
### Verify
- Backend: `apps/reports` 113 passed, `apps/reports/tests/test_x55_manufacturer_reports.py` 16 passed. Frontend: 765 passed (5 new), lint and build green. The migration was applied, reversed and applied again, and the three generated doc sections are up to date.
- Verified without Docker (a local venv + uv + a local PostGIS). The failures that remain are the object-storage and host ones — the PDF renderers need the `minio` host and five `apps/citizen/tests/test_clarification.py` tests need the `db` host, and neither runs outside Docker. Each of them fails the same way on the parent commit `8333a0b`, so there is no regression. The whole backend suite was not run to the end (it is slow without Docker); the human's `make ci` remains the gate.
### Gaps / Bugs / Manual tests
- Gaps: the two new reports have no filters and no export of their own (they use the builder's saved reports for that); the totals count the rows shown, not the whole table.
- Bugs: none known.
- Manual tests (pending, human): open both reports as DSCC and as the demo manufacturer, then export the MODEL_LICENCES dataset to Excel.

## [X5.4] — 2026-12-03 — Chassis protection: quota, part numbers, sale code, silent check, freeze
### Added
- A manufacturer's chassis takes one place of the model licence quota (typed or imported); given back on draft delete, model change and final rejection.
- Required at entry: motor, controller, battery and speedometer serials and the chassis plate photo (import column `speedometer_serial`, picture `<chassis_no>_plate.jpg`).
- Sale record (`manufacturer.sales`): one-time sale code or buyer NID, dealer, date, invoice number; invoice PDF with the code once, reprint without it, new code stops the old one.
- Freeze after `CHASSIS_FAILED_ATTEMPTS_FREEZE` (5) wrong checks in `CHASSIS_FAILED_WINDOW_HOURS` (24), or a duplicate chassis or motor number; unfreeze with a reason (`chassis.unfreeze`); events `chassis.suspicious_attempt`, `chassis.mismatch`.
- Inspection "parts match": plate photo and each recorded number; a mismatch fails the inspection and is listed on the defect notice.
- Settings `CHASSIS_FAILED_ATTEMPTS_FREEZE` (5), `CHASSIS_FAILED_WINDOW_HOURS` (24), `CHASSIS_SALE_CODE_LENGTH` (10).
### Changed
- A model without a valid model licence gets no chassis. Passing an application's inspection needs every recorded part number answered.
- Tests moved to the new rules (ADR-X44): manufacturer chassis tests give a model licence and the part numbers; inspection helpers answer the parts; the permission count is 149; browser specs answer the parts.
### Removed
- Nothing.
### Database
- `fleet/0024_x54_chassis_protection`, `licensing/0007_x54_chassis_protection`. Servers: `migrate`, `seed_permissions`, `seed_roles --add-missing`, `seed_settings`, `seed_templates`, restart worker and beat.
### Fixed
- Review fixes before the commit: the defect notice no longer prints a recorded part number; a refused check on a frozen chassis costs the same queries as any other; only a free chassis can be frozen by wrong codes; `purge_demo_data` handles sales and attempts; a staff change of the sale fields closes the sale record; a quota used up in between reads "quota full".
### Verify
- `make ci`: backend 2967 passed / 4 skipped, coverage 94.14 %, frontend 760, build green. Migrations `fleet/0024` and `licensing/0007` applied, reversed and applied again on the development database. `make e2e`: 45 passed, 1 flaky (`approvals.spec.ts` stalled once while opening a task from the inbox, after the inspection had completed, and passed on retry); that spec then passed 2 of 2 with retries off.
### Gaps / Bugs / Manual tests
- Gaps: part numbers are not checked for being unique; the chassis dialog does not show the quota left; whoever knows an approved chassis number can freeze it with wrong codes (by design); a staff vehicle record with a duplicate number is refused without freezing; the claim token still has no age limit (X2.2).
- Bugs: found and fixed before the commit: the six review points above; another maker's empty sale request answered 400 instead of 404; a part-number answer was demanded even for a failing inspection. Open: no known high; the lows under "New from X5.4" in `TODO.md`.
- Manual tests (pending, human): record a sale, use the code as a citizen, try wrong codes on another chassis until it freezes, check the alert as DSCC.

## [X5.3] — 2026-12-03 — Manufacturer: renewal, more models, quota
### Added
- Manufacturer portal applications (`/api/v1/manufacturing/portal/applications/`): licence renewal (`MFR_RENEW`), a new model and a larger quota (`MODEL_APP`), paid online; permission `manufacturer.apply` (`manufacturer_admin`).
- Model approval chain: submit → document check → committee round (`COMMITTEE_MODEL`) → issue; the chair sets the quota (added to the quota for a larger-quota request); a model licence closed because its quota was used opens again. Setting `MODEL_APPROVAL_REQUIRES_VISIT` (off).
- Portal screens "Licence and models" (licence, quota left per model, applications) and the application page; notifications `manufacturer.model_decided`, `.model_licensed`.
### Changed
- A renewal updates the manufacturer record and reactivates a company suspended only for expiry. Committee members reach the checklists of their committee's applications. A company user attaches only own uploads.
- The seeded model-approval chain replaces the unedited X3.2 officer chain; a model chain without a committee step is refused.
- Tests moved to the new rules (ADR-X43): `fleet/tests/test_x11_models.py` (interim review) removed, its still-valid checks are in `manufacturing/tests/test_x53_company.py`; the manufacturer portal tests make models directly; the X3.2 model-approval test puts an officer chain back.
### Removed
- The portal's direct model creation (`POST /fleet/portal/models/`), `/fleet/model-review/`, the Models tab of Chassis review and the permission `model.review`.
### Database
- `fleet/0022_manufacturer_suspended_for_expiry`, `fleet/0023_retire_interim_model_review` (pending models → `WITHDRAWN`), `iam/0021_x53_retire_model_review` (removes the role grants of `model.review`), `licensing/0006`. Servers: `migrate`, `seed_permissions`, `seed_roles --add-missing`, `seed_settings`, `seed_policies`, `seed_templates`, restart worker and beat.
### Verify
- `make ci`: backend 2922 passed / 4 skipped, coverage 94.13 %, frontend 752, build green. Migrations `fleet/0022`–`0023`, `licensing/0006` and `iam/0021` applied, reversed and applied again on the development database. `make e2e`: 40 passed and 6 failed on the retired-permission bug below; after the fix the five spec files holding them were rerun, 7 of 7 passed (the whole suite was not repeated).
### Gaps / Bugs / Manual tests
- Gaps: chassis batches do not consume the quota yet, and administrator-made models have no model licence (X5.4 decides); a return or rejection of a model application at the officer stage does not notify the company's users (only committee decisions and the issue do); the licence holder also sees the company's model application in the citizen portal (changes are refused there); online payment only.
- Bugs: found and fixed before the commit: the citizen application page answered 500 after a helper was renamed; the portal's form-options action replaced the view's HTTP `OPTIONS` handler; the licence holder could change a company's model application from the citizen portal; a larger quota could be approved for a suspended company; roles kept the retired `model.review` grant, so a DSCC administrator could no longer give `cro` or `verification_officer` (found by the browser suite). Open: none known; lows in `TODO.md` "New from X5.3".
- Manual tests (pending, human): as the demo manufacturer, apply for a second model and get it approved; then ask for a larger quota.

## [X5.2] — 2026-12-03 — Manufacturer: committee, factory visit, licence and account
### Added
- Post-visit committee round in the manufacturer chain, with the gates `VISIT_DONE` and `CHECKLISTS_PASSED` on approval; state `VISIT_SCHEDULED` while a visit is booked.
- The chair's model quota (kept on the round, printed in the minutes); the member-secretary records the visit (done or not held) on the round page.
- Issue of a manufacturer licence: organisation, manufacturer, MANUFACTURER and MODEL licences with PDF and QR, approved model, `manufacturer_admin` login with set-password e-mail. Permission `manufacturer.issue_licence` (role `licence_issuer`), setting `MFR_ISSUE_STEP_ENABLED` (on), task `manufacturing.issue_licence`, officer Issue panel.
- Notifications `manufacturer.decided`, `.fee_due`, `.awaiting_issue`, `.licence_issued` (the visit date uses `appointment.scheduled`).
- Browser spec `e2e/manufacturer.spec.ts`: application to the company login adding a chassis.
### Changed
- The seeded manufacturer chain gains the post-visit round; unedited X3.2 and X5.1 chains are replaced. The licence application page shows the company login e-mail.
- The application form refuses a company contact e-mail that already signs in (neutral text).
- Tests moved to the new rules (ADR-X42): the X5.1 test that ran an officer-registered organisation to `ISSUED` now stops at the committee round (X5.2 tests cover the rest); the committee decide call carries `quota`; the permission count is 147.
### Removed
- `application_issue.can_issue` (a module now takes over the issue stage with `register_issuer`).
### Database
- `licensing/0005_committeeround_quota`. Servers: `migrate`, `seed_permissions`, `seed_roles --add-missing`, `seed_settings`, `seed_policies`, `seed_templates`, restart worker and beat.
### Verify
- `make ci`: backend 2902 passed / 4 skipped, coverage 94.13 %, frontend 749, build green; migration `licensing/0005` applied, reversed and applied again; `make e2e` 46 of 46 (one new spec).
### Gaps / Bugs / Manual tests
- Gaps: the quota is not enforced when chassis are added (X5.4); no renewal or further models (X5.3); the set-password e-mail can be sent again only from the user's admin page; the form's e-mail check reads this system's users (Keycloak is checked at issue); manufacturers an administrator already created are not matched with applications; a lost automatic issue task leaves the application waiting without a notice (the issuer can still issue); the applicant cannot withdraw while under committee review (older).
- Bugs: found by the in-session review before the commit and fixed: a company name over 150 characters stranded a paid application; a licence could be issued after the fee payment was reversed; the issuer could send the company login to any unused address; officers outside the committee could answer its checklist gates; a broker outage failed the payment request when automatic issue was on; the notification context of the new events reused the names of the W4.1 one (found by the type check). Open: the applicant can probe which e-mails have an account through the company-email refusal (ADR-X42, rate limited, for the human to decide); lows in `TODO.md` "New from X5.2".
- Manual tests (pending, human): walk one application through with three committee users and the chair, then log in as the new manufacturer and add a chassis.

## [X5.1] — 2026-12-03 — Manufacturer licence application
### Added
- Master list of BUET-approved speedometers (maker, model, approval number and date, valid until, certificate, active): officer page `/speedometers`, permissions `page.speedometers`, `speedometer.manage`.
- The manufacturer licence application online: company with the factory on the map, owners and directors (NIDs sealed), the first model; limits from the settings; only a listed speedometer; eleven company papers and four model photos.
- Committee documents stage in the manufacturer chain; labelled read-only view for the officer, the committee and the applicant.
- `licence_apps.register_form` for module forms; `GET /citizen/manufacturer-options/`; file purpose `SPEEDOMETER_CERT`.
### Changed
- The citizen's manufacturer card opens an application. Chain: submit → document check by `licence_verification_officer` → committee → licence fee → issue; an unedited X3.2 chain is replaced.
- `LICENCE_DOCS_MANUFACTURER_LICENCE` default is the §8.1 list (an untouched setting gets a new version). A manufacturer is no longer offered a driver's papers.
- A manufacturer application now waits in `AWAITING_ISSUE` until X5.2 makes the company (ADR-X41). The X3.2 test that issued such a licence was moved to this rule; the test that expected the card closed now expects it open; the X3.4 return test now attaches the required papers before resubmitting.
### Removed
- Nothing.
### Fixed
- A resubmission of a returned licence application through the staff or the general citizen endpoint skipped the form and paper checks (the paper gap dates from X3.2); the checks now sit in `approvals.resubmit`.
- Found by the in-session review before the commit: unsaved form edits left behind by Submit; a refused submit not naming the fields; `seed_policies` replacing a chain edited in place; `"nan"` coordinates; a retired speedometer hidden in the select; a future approval date accepted into the list; the data migration's reverse touching a later version.
### Database
- `core/0016_alter_file_purpose`, `manufacturing/0001_initial`, `manufacturing/0002_manufacturer_documents` (data, reversible). Servers: `migrate`, `seed_permissions`, `seed_roles --add-missing`, `seed_settings`, `seed_policies`.
### Verify
- `make ci`: backend 2875 passed / 4 skipped, coverage 94.12 %, frontend 743, build green; `make e2e` 45 of 45 (no spec covers the new screens).
### Gaps / Bugs / Manual tests
- Gaps: no visit, post-visit round or issue (X5.2, which must register the issue provider and finish waiting applications); licence applications have no zone, so only all-zones holders of `licence_verification_officer` get the task; no browser spec for this form; no demo speedometer is seeded.
- Bugs: found and fixed before the commit (listed under Fixed). Open: no known high or medium; the review lows in `TODO.md` "New from X5.1".
- Manual tests (pending, human): add a speedometer with a certificate; as a new citizen with a demo company start a manufacturer application, pay `MFR_APP`, save the three parts, upload sample PDFs and photos, submit; as the verification officer return it, resubmit, forward it to the committee.

## [Phase X4 audit] — 2026-12-03 — audit of X4.1 and X4.2, independent review of X4.1 (`docs/reports/audit-phase-X4.md`, ADR-X40)
### Changed
- The repeat fine follows the driver who pays (the human's decision). Fines no longer count among the invoices that stop plate and card printing; with the block setting on they stop it. Zone-scoped officers name only a vehicle's own driver and open no driving licence. The accident form offers the drivers of the accident's day and any driver found by number; the list is paged.
### Fixed
- High: an unpaid fine (even somebody else's) blocked plate and card printing whatever the setting.
- Medium: filing could deadlock with a service request, transfer or renewal; the repeat fine was charged for another driver's offence; an accident description typed in one language was hidden in the other; a driver found by number could not be named for a vehicle; the accidents list showed only 25; a person's "unpaid fines" included other people's.
- Low: notices state what is to be paid (VAT, balance); a reminder skipped for a pending payment is not used up; a transfer no longer moves the violation count; the register's owner wins over a named one; fuller accident audit row; report shows a vehicle without a plate; stale API, UI guide, security and inventory text.
- The four enforcement migrations that X4.1 reformatted are restored byte for byte.
### Database
- No migration.
### Verify
- `make ci`: backend 2857 passed / 4 skipped, coverage 94.10 %, frontend 736, build green; `make e2e` 45 of 45.
### Gaps / Bugs / Manual tests
- Gaps: `TODO.md` "New from the X4 audit" (lows left open). Bugs open: no known high or medium. Manual tests: all pending (human).

## [Phase X4] — 2026-12-03 — Traffic enforcement: closed (tag `phase-X4`)
### Delivered
- X4.1 file-case screen (QR, profile, search), payer rules fixed at filing, the citizen's cases and fines page, case notices and fine reminders, the unpaid-fine block; X4.2 accidents with vehicles, people and statuses, cases and accidents on profiles, the inspector's panel, the police dashboard, the Blue Book and the datasets.
### Exit check (playbook Part D)
- Right payer, citizens pay, history on profiles and the Blue Book: proven by automated tests, not a hand run (`test_x41.py`: payer rules, the citizen pays and the case settles; `test_x42.py`: profile history and Blue Book records).
- Run now: `apps/enforcement`, `apps/reports`, the Blue Book, inspection-context and police-dashboard tests: 266 passed. `make check-migrations` (no changes, system check clean), `make check-docs` (sections up to date), `make hygiene` (clean). The system map's counts match the code (144 permissions, 25 default roles, 117 settings, 21 scheduled jobs).
- Test results reused (AGENTS.md §10a rule 2): tested tree = commit `2c4ecaa`; only documents changed since. `make ci`: backend 2843 passed / 4 skipped, coverage 94.07 %; frontend 734; build green. `make e2e` 45 of 45.
### Gaps
- Not checked by hand in a browser, and no browser spec covers the filing, citizen or accident screens.
- A recorded accident's details cannot be edited; no "record accident" button on a vehicle profile; no screen links an accident to a case.
- The unpaid-fine block does not stop annual renewal payments, requests already under way or a fresh driving-licence application (X6); a new owner is not told why they are refused.
- Case officers and inspectors do not reach the owner and driver profile buttons (no `page.owners` / `page.drivers`); the citizen case list shows 100 without paging.
- No fines report yet (X8.1); push and SMS defaults of the accident notice are X8.2.
### Bugs
- Fixed: the X4.1 review findings (2 high, 3 medium, 7 low); the licence foreign key that broke reversing `iam`; the upload "Remove" button submitting the surrounding form.
- Open: no known high or medium bug. X4.1's independent review and the phase audit are still to run (ADR-X38).
### Manual tests
- **All pending** (not run by the human): X4.1 (file and pay a fine, identified driver pays, the block) and X4.2 (an accident with two vehicles, both profiles and Blue Books, the statuses).

## [X4.2] — 2026-12-03 — Accidents and enforcement records on profiles and reports (ADR-X39)
### Added
- Accident screens (list, record, detail): several vehicles and people with injuries, place, ward, police station, photos; statuses REPORTED → UNDER_INVESTIGATION → CLOSED / FORWARDED (`accident.manage`).
- Cases, fines and accidents on the vehicle, owner, driver and driving-licence profiles; the inspector's panel (was a stub); police dashboard figures; CASES dataset columns offence, payer, payer type, payment status, ward, zone.
- The involved driver is told of an accident; each involved vehicle's owner and zone officers too.
### Removed
- The accident API's single `vehicle`, `driver_profile`, `owner_person` and `vehicle_chassis`, and the statuses FILED, SETTLED, WITHDRAWN, FORWARDED_TO_COURT.
### Changed
- The accident API has `vehicles`, `people`, `files` instead of one vehicle, driver and owner. The ACCIDENTS report follows the list's reading rights (`case.view` too) and lists every plate; `case.view` reads accidents.
### Fixed
- The "Remove" button of the file upload submitted the form around it: after a failed upload it could file a case (X4.1 screen) or record an accident.
### Database (migrations: enforcement/0008_x42_accident_involvement, 0009_x42_accident_data, 0010_x42_accident_drop_single)
### Upgrade
- `migrate`, `seed_permissions`, `seed_roles --add-missing`, `seed_templates`; restart `worker` and `beat` (DEPLOY.md §18).
### Existing tests moved to the new rules
- Accident tests assert the involved-vehicle row and the new statuses; permission count 143 → 144; the dashboard's "cases not available" test and fixture now expect the figures; the Blue Book event test gained the new event; the inspection context's `violations` is now available (was the stub).
### Review
- Self-review (not ★).
### Docs
- ADR-X39, BUSINESS_RULES, API, RBAC, DATABASE, README, DEPLOY §18, ABOUT, SYSTEM_INVENTORY, CONTEXT_CLAUDE map.
### Verify (2026-12-03)
- `make ci`: all gates green (backend 2843 passed / 4 skipped, coverage 94.07 %, frontend 734, build); `make e2e`: 45 of 45; migrations `0008`–`0010` reversed and re-applied, and a test carries an old row through them.
### Gaps
- No screen edits an accident's details after recording (photos can be added while open); no "record accident" button on a vehicle profile; an accident cannot be linked to a case on the screen.
- Zone-scoped recording officers search vehicles only, so they type other people by name.
- No accident entry on the citizen portal; no browser spec for the accident screens; not checked by hand in a browser.
### Bugs
- Open: none known.
### Manual tests (result: pending)
- Record an accident with two vehicles as `police.admin@dscc.local`; open both vehicle profiles and the Blue Book; move it to under investigation and then closed.

## [X4.1] — 2026-12-03 — Traffic cases and fines: filing, payer rules, citizen page ★ (ADR-X37)
### Added
- File-case screen (`/enforcement/new`): from a QR scan (vehicle or driving licence), a profile or a search (NID only in a POST body); payer and amounts shown first; several offences make one case each, all or none; place, time, ward, notes, photos.
- Subject `DRIVING_LICENCE`; the payer, the payer's role and the vehicle's owner of that day are fixed on the case.
- Citizen page "মামলা ও জরিমানা" (`/citizen/cases`): own cases, pay, receipts.
- Settings (Police): `ENF_DRIVER_PAYS_WHEN_IDENTIFIED` (off), `ENF_UNPAID_FINE_BLOCKS_SERVICES` (off), `ENF_FINE_DUE_DAYS`, `ENF_FINE_REMINDER_DAYS`, `ENF_FINE_OVERDUE_REMINDER_DAYS`.
- Notification `fine.due_reminder` (daily job), audience `VEHICLE_OWNER`; push everywhere, SMS to the payer for a filed case and a due fine.
### Changed
- A fine falls due after the setting, not a fixed 7 days. A case officer or inspector opens the profile of a driving licence. The case list and page show the plate or licence, the payer in full, place, time, ward and notes.
### Removed
- Unused permissions `case.action_suspend`, `case.action_fine`.
### Fixed
- The "mark settled" help said the unpaid invoice stays payable; it is cancelled (X1.3).
### Database (migrations: enforcement/0007_x41_case_payer_place, iam/0020_x41_retire_case_actions, notify/0004_x41_case_notices)
### Upgrade
- `migrate`, `seed_permissions`, `seed_settings`, `seed_templates`; restart `worker` and `beat` (DEPLOY.md §17).
### Docs
- ADR-X37, BUSINESS_RULES, API, RBAC, DATABASE, README ("After updating (X4.1)"), DEPLOY §17, ABOUT, SYSTEM_INVENTORY, CONTEXT_CLAUDE map.
### Review (in-session `phase-reviewer`: PASS WITH FIXES, 2 high, 3 medium, 7 low)
- High fixed: a division-scoped officer who scanned a plate got a 404 (now the filing form); the retry key changed after any error, so a lost answer could bill twice.
- Medium fixed: repeat fine missed across driver and driving-licence cases; migration `enforcement/0007` could not be reversed; missing tests.
- Lows fixed: HTTP OPTIONS shadowed by the options action; zone officer's search; a non-paying driver told to pay on an ownerless vehicle; audit fields; citizen list order; payer read under the vehicle lock; migration notes.
- Found by `make ci`: a foreign key from the case to the licence made `enforcement` depend on `licensing`, which changed the migration plan and broke reversing `iam` past 0019. The key is gone (`subject_id` already holds the licence); the case stores `licence_no`.
### Existing tests moved to the new rules
- Permission count 145 → 143 (retired permissions); the driver summary's key set gained `driver_profile_id`.
### Gaps
- No accident screens or enforcement history on profiles (X4.2). Case officers and inspectors hold no `page.owners` / `page.drivers`, so they reach a driver or owner case through the search or the licence QR, not those profile buttons.
- With the block on, a new owner after a transfer is refused (neutral text) because of the previous owner's unpaid fine; nothing explains it to them.
- A request already under way is not stopped by a later fine; a fresh driving-licence application (not a renewal) is not blocked (X6).
- Citizen case list: newest 100, filed cases first, no paging. No browser spec for filing or the citizen page; not checked by hand in a browser.
### Bugs
- Open: none known.
### Verify (2026-12-03)
- `make ci`: all gates green (backend 2829 passed / 4 skipped, coverage 94.01 %, frontend 729, build); `make e2e`: 45 of 45; migrations reversed and re-applied.
### Manual tests (result: pending)
- Open a demo plate's QR (phone or its link) as `police.admin@dscc.local` (or `inspector@dscc.local` for a zone Z3 plate), file a case, log in as the owner, pay it, see the case settled.
- Turn on "the identified driver pays", file with a driver, check both portals; turn on the unpaid-fine block and try a duplicate plate.

## [Phase X3 audit] — 2026-12-03 — audit of X3.1–X3.5 (`docs/reports/audit-phase-X3.md`, ADR-X36)
### Added
- Setting `LICENCE_SIGNATORY_USER` (Settings → Signatory) signs every licence PDF; the licence profile lists the documents of its applications; an applicant may withdraw while the licence fee is unpaid.
### Changed
- Whoever may open licences may scan their QR; the auditor opens the settings hub, read-only; "select all" on the Roles page leaves out master-settings rights; a right held only through a committee seat does not count for the permission ceiling; checklist photos are pictures only; dashboards and the applications report leave licence applications out.
### Fixed
- High: the renewal of a lapsed licence skipped the per-NID limit; the auditor had no way to the settings pages.
- Medium: appeals skipped the limit; warn flags were discarded; citizen notices linked to a 404; a replaced rejected document blocked verification; a typed checklist limit beside a setting was ignored; waiting committee rounds told nobody; the ward filter, the invoice tile and others (the report lists all).
### Upgrade
- No migration. On an existing server: `seed_permissions`, `seed_roles --add-missing`, `seed_settings`; then choose the licence signatory.
### Gaps / Bugs / Manual tests
- Gaps: `TODO.md` "New from the X3 audit", including two mediums (no online appeal for licence applications; settings in unexpected module tabs). Bugs open: no known high. Manual tests: all pending (human).

## [Phase X3] — 2026-12-03 — Shared licensing engine: closed (tag `phase-X3`)
### Delivered
- X3.1 one licence record for all modules (numbers and validity from settings, lifecycle, expiry job, PDF, QR); X3.2 licence applications on the workflow engine (fee first, verification, decision, licence fee, issue); X3.3 appointments with slots that are never overbooked, and versioned scored checklists with PDF; X3.4 committees (seats, votes, quorum, chair decision, minutes); X3.5 modules in the menu, settings and roles.
### Exit check (playbook Part D)
- Each part proven by a test application (automated tests, not a hand run): licence record and applications (`test_licences.py`, `test_x32_licence_apps.py`), appointments and checklists (`test_x33_*.py`), committees (`test_x34_*.py`). Menu, settings and roles by module: `test_x35_modules.py`, `iam/tests/test_registry.py` and the frontend suite.
- Run now: the licensing tests, the X3.2 application tests, the module tests and the registry tests: 269 passed. `make check-docs` (sections up to date), `make check-migrations` (no changes, system check clean), `make hygiene` (clean). The system map's counts match the code (145 permissions, 25 default roles, 111 settings, 33 states, 20 scheduled jobs).
- Test results reused (AGENTS.md §10a rule 2): tested tree = commit `a828683`; only documents changed since. `make ci`: backend 2769 passed / 4 skipped, coverage 93.99 %; frontend 723; build green. `make e2e` 45 of 45.
### Gaps
- No module uses the whole engine yet: module forms and licence providers come in X5–X7, and no seeded chain has a committee stage (X5.2). Appointments and checklists do not move an application's state. No one test takes a single application through all five parts.
- Licence applications have no operating zone, so only all-zones officers get their tasks. Decided: zone and ward officers should handle them (build later, TODO "Decided by the human").
- No screen for citizen appointments or licence renewal; reports and dashboards do not count licence applications (X8.1); committee and appointment reminders and the licence SMS defaults are missing (X8.2); the driving licence menu group is hidden until X6; `person.DriverLicence` is not moved (X6).
- Open low review findings of X3.1–X3.4: listed per sub-phase in `TODO.md`.
### Bugs
- Fixed: everything under [X3.1]–[X3.5] and [X3.4 follow-up], including the high findings of the X3.1 and X3.4 reviews.
- Open: no known high or medium bug, except the documented zone-less licence applications (X3.2 M1); the lows listed in `TODO.md`.
### Manual tests
- **All pending** (not run by the human): X3.1–X3.5 and the retired committee check (TODO "Waiting for the human: manual tests" and each sub-phase).

## [X3.4 follow-up] — 2026-12-02 — Retired committees
### Changed
- Retiring a committee ends all its seats: the members lose access to its rounds, documents and minutes and leave its scheduled visits; using it again seats nobody. The screen asks before retiring.
### Decided, no change
- The first opener of a not-yet-made licence or checklist PDF keeps the right to download it.
### Decided, to build later
- Zone- and ward-scoped officers should handle licence applications (TODO.md).
### Manual tests
- Take a committee out of use and check that a former member no longer sees its past rounds. Result: pending.

## [X3.5] — 2026-12-02 — Modules in the menu, settings and roles
### Added
- Ten modules (`core.modules`) on every permission, settings group and menu item, with registry tests.
- Officer menu grouped by module, collapsible; module landing pages (`/modules/<module>`) with scoped counts (`GET /reports/modules/<module>/`) and page links.
- Default DSCC roles `licence_verification_officer`, `dl_examiner`, `dl_issuing_officer`, `garage_inspector`, `licence_issuer` (25 roles).
### Changed
- Settings page: one tab per module instead of DSCC / Police / System. It opens only for who may change a master setting: `page.settings` alone (auditor) no longer opens it.
- The role matrix groups by the new modules, in the menu's order. Tests that encoded the old groups, tabs and module codes were moved to the new rule (menu links, settings tabs, role matrix).
### Database
- No migration. On an existing server: `seed_permissions` (module values) and `seed_roles --add-missing`.
### Docs
- ADR-X35, `docs/RBAC.md`, `docs/UI_GUIDE.md` §5, `ABOUT.md`, `docs/API.md`.
### Gaps
- Driving licence has no page yet (X6), so its menu group is hidden. The licensing roles are in no approval chain yet (X5–X7). The auditor keeps `page.settings` for the single settings pages.
### Manual tests
- Log in as each default role and check the menu shows only its modules; create a custom role with only Driving licence permissions. Result: pending.

## [X3.4] — 2026-12-02 — Committees ★
### Added
- Licence committees (one active per purpose: manufacturer licences, model approvals) with a chair, a member-secretary and members, formed under Administration → Committees.
- Organisation kind and role kind `COMMITTEE` (one Committee organisation), roles `committee_member` and `committee_chair`; DSCC and Police users may also hold committee roles. Permissions `page.committee`, `committee.vote`, `committee.decide`, `committee.secretary`, `committee.manage` (145; 20 roles).
- Workflow stage kind `COMMITTEE` (`COMMITTEE_DOCUMENTS`, `COMMITTEE_POST_VISIT`): rounds, votes with remarks, quorum `COMMITTEE_QUORUM_PERCENT` (50), the chair's decision (approve, reject, return), a new round after a resubmission or an overturned appeal.
- Member-secretary: set or move the factory visit, attach papers (file purpose `COMMITTEE_FILE`), close the round. Minutes PDF.
- Screens: my committee work, the round page (application read only, votes, decision, secretary), committee administration, a committee panel on the licence review page. A user without a dashboard lands on the committee work.
- Notifications `committee.round_opened`, `committee.decided` (committee members; e-mail, in-app, push). Dev only: `make simulate-committee`.
### Changed
- The officer reject and return actions share their code with the chair's decision. The deciding stage of a licence chain may be a committee stage. `purge_demo_data` removes rounds, votes and papers (committees and seats stay).
### Database (migrations: `core/0015`, `iam/0017`–`0019`, `workflow/0019`, `licensing/0004`; reversible, tried on the dev database)
### Docs
- ADR-X34, `docs/API.md`, `docs/BUSINESS_RULES.md` §6f, `docs/RBAC.md`, `docs/SECURITY.md`, `DATABASE.md`, `ABOUT.md`, `README.md`.
### Gaps
- No seeded chain has a committee stage and manufacturer applications are not open yet (X5.2 adds both); the chair sets no quota yet (X5.2). The approval-policy editor has no control for committee stages.
- No reminder for members who have not voted (X8.2). The applicant is not checked against the committee's members (conflict of interest).
### Manual tests
- As super admin or DSCC admin, create a committee with three users; run `make simulate-committee`; vote as each; decide as chair; open the minutes. Result: pending.
### Independent ★ review (2026-12-02; fresh `phase-reviewer`, session not cleared; PASS WITH FIXES: 0 high, 3 medium, 10 low)
- Fixed, medium: (M1) the DSCC admin got 404 on a Committee account's profile, postings, signature and logins; (M2) a police administrator sitting on a committee could give committee roles, and any police administrator could revive an ended one; (M3) a licence chain could be saved without its issue or fee stage, with registration statuses or starting at the committee, and then strand or fail at run time (now refused: `POLICY_LICENCE_SUBMIT`, `_ISSUE`, `_FEE`, `_STATE`).
- Fixed, low: whoever opened the minutes first kept the right to download them after leaving the committee; the committee list ignored the all-city rule; a cancelled round's audit row had no actor; the create-user form showed no organisation chosen for a DSCC admin (now the City Corporation is preselected).
- Open lows: TODO.md, X3.4.
### Decided after the build (2026-12-02)
- The DSCC administrator, like the super admin, manages Committee-organisation accounts and grants committee roles (sees the committee roles, does not edit them).
- Officers who may open an application see the committee's votes before the decision: intended.
### Fixed
- In-session ★ `phase-reviewer`: PASS WITH FIXES (1 high, 5 medium, 11 low), all before the first commit. High: a DSCC or Police user's committee seat gave city-wide appointment and checklist rights (a committee role now gives no scope). Medium: an ended seat kept access through visit assignments; no committee chain (nor any licence chain) could be saved or re-activated through the policy API (`POLICY_NO_DECISION` asked for REGISTERED); the notification link opened the wrong portal; moving the visit dropped other officers and the place, and any old round could do it; the isolation test used a DSCC user as the external member. Lows: committee row locked when a round opens and is decided; the simulator needs DEBUG; no link to the officer review page for who cannot open it (one X3.3 screen test moved to that rule); the dashboard is not requested before the user is known; my own remarks stay when I change my vote.

## [X3.3] — 2026-12-02 — Appointments and scored checklists ★
### Added
- Appointment places and time slots (bulk publish by weekday and time, holidays skipped), appointments of licence applications (schedule, move, cancel, done, missed) with history; a slot cannot be overbooked (row lock and a database check). A withdrawn, rejected or cancelled application cancels its appointments.
- Scored checklists: versioned templates (yes/no, score, measured number, text, photo required, weights, pass marks per section and overall), runs filled and signed with PASS/FAIL, limits read from the settings at signing, a PDF; five starter templates (`seed_checklist_templates`: factory, model test, driving exam, garage site, charging site).
- Settings `DL_EXAM_PASS_PERCENT` (60) and `SPEEDOMETER_TOLERANCE_PERCENT` (10); 6 permissions (140); notification events `appointment.scheduled/changed/cancelled` (e-mail, SMS, in-app, push) and the audience "assigned officers"; file purpose `CHECKLIST_PHOTO` (pictures only).
- Screens: my appointments, appointment places and slots, appointment and checklist panels on the licence-application review page, checklist list, fill-and-sign page, template editor.
- API under `/api/v1/licensing/`: appointment places, slots, appointments, officers, application options, checklist templates and runs.
### Changed
- `workflow.transitions` has end hooks (run when an application ends refused). `purge_demo_data` removes appointments, slots and checklist runs (places and templates stay).
### Database (migrations: `licensing/0003_x33_appointments_checklists`, `core/0014_x33_checklist_photo_purpose`; reversible)
### Docs
- ADR-X33, `docs/API.md`, `docs/BUSINESS_RULES.md`, `DATABASE.md`, `ABOUT.md`, `CONTEXT_CLAUDE.md`.
### Fixed
- In-session ★ `phase-reviewer`: PASS WITH FIXES (0 high, 8 medium, several low). Fixed: (M1) section and item codes are small letters, digits and `_` only (a "." made signing crash or silently drop a mandatory item); (M2) a cancelled appointment no longer opens the application's appointments and checklists to its officers; (M3) one reachability rule for reads and writes, and only DSCC and Police users can be assigned; (M4) tests for an unassigned zone holder (runs and pictures); (M5) the screens read every page of slots, appointments and runs, and an already started slot of today is not offered; (M6) newly added officers and a new end time are told; (M7) the move form changes officers and records the reason; (M8) the application's checklists open from "my appointments" (assigned officers outside the review page's scope had no way in). Lows: reasons and answered values in the audit rows; item names in the refusals in both languages; a malformed template is a refusal, not a server error; a run cannot hang on a cancelled appointment; a new place needs its time; labelled inputs.
### Bugs
- Found by `make ci`: a latent test-isolation bug from X3.1. Its parallel numbering test runs eager Celery tasks in threads, which can leave Celery's process-wide "inside a task" flag set; a later `result.get()` on the same worker (`core/tests/test_celery.py`) then failed, depending on how tests were spread over workers. Reproduced 4 of 4 with that pair; `backend/conftest.py` now resets the flag before every test (0 of 6 after). No application code changed.
- Found while building: the demo purge did not know the new tables (fixed); two serializer names would have collided with existing API components (renamed). Open: none known.
### Gaps
- Appointments and checklists do not move the application's state; the module chains do (X5–X7). Citizens have no appointment screen yet.
- Only the verification officer and CRO hold the new rights; the examiner, inspector and committee roles come with X3.4/X3.5.
- No appointment reminders (X8.2). The template editor takes setting codes as text.
- For X5 to X7: several signed runs per application and kind are allowed (a FAIL can be followed by a new PASS): define which counts; a driving exam run needs no appointment and the screen never links one (X6.2: attempts, retake wait, exam link); an issued application does not cancel a future appointment; a RETURNED application's appointment can be cancelled but not moved.
### Manual tests
- Create an exam centre with slots for next week; fill a demo garage checklist with a photo; print the PDF. Result: pending.
### Independent ★ review (2026-12-02, fresh session; PASS WITH FIXES: 0 high, 4 medium, 11 low)
- Fixed, medium: (M1) a closed slot could never be opened or published again: new `appointment-slots/{id}/reopen/` (`appointment.manage_places`, audited) and a button; (M2) an officer who lost the role blocked every move of their appointments: the form says who is left out and sends only assignable officers; (M3) an officer who reached an application only by assignment and took themself off during a move got a 500 although the move was saved; (M4) the places screen had no English address, no ward and no way to edit a place.
- Fixed, low: a huge number or one that rounds past the column in a checklist answer or template was a 500, and a weight that rounds to 0.00 was accepted (typed numbers are now rounded to two places before the checks; settings are not); an impossible date filter (`2026-02-30`) was a 500; remarks and the appointment note are audited; the slot list has a unique order for paging; the reason the system writes when an application ends is a code the screens show in Bangla or English (it was English text).
- Open lows: see TODO.md, X3.3.
- Manual tests added: close a slot and open it again; edit a place (English address, ward). Result: pending.

## [X3.2] — 2026-12-02 — Licence applications on the workflow engine ★
### Added
- Application types MANUFACTURER_LICENCE, MODEL_APPROVAL, DRIVING_LICENCE, LICENCE_RENEWAL (GARAGE_LICENCE gets its own kind); number series MLA, MDA, DLA, GLA, LRA; 13 neutral states (APP_FEE_DUE, FORM_OPEN, SUBMITTED, UNDER_VERIFICATION, UNDER_COMMITTEE_REVIEW, VISIT_SCHEDULED, EXAM_SCHEDULED, EXAM_PASSED, EXAM_FAILED, AWAITING_DECISION, LICENCE_FEE_DUE, AWAITING_ISSUE, ISSUED) with tracker text and their own transition table (ADR-X32).
- Fee-first gate (`workflow/licence_apps.py`): an application starts in APP_FEE_DUE with only its fee invoice; the paid hook issues the number and opens the form; form, documents and submit are refused before (`LICENCE_FORM_CLOSED`). Submit checks the per-NID limit again and the required documents, then starts the policy. Withdraw cancels an unpaid fee.
- SYSTEM stage action `ISSUE_LICENCE` (`licensing/application_issue.py`, idempotent, a data provider per type) and `licensing.services.renew`.
- Licence chains in `seed_policies` (submit → verification → decision → licence fee → issue).
- 12 fee codes from REVISION_X §5 (MFR_APP, MFR_LIC, MFR_RENEW, MODEL_APP, DL_LEARNER, DL_LIC, DL_RENEW, GAR_APP, GAR_LIC, GAR_RENEW, CHG_LIC, CHG_RENEW) in `FeeCode`, `seed_fees` and the master-settings fees page (three new groups).
- Licence document types and the settings `LICENCE_DOCS_<TYPE>` (required document keys per type, 5 settings).
- Per-NID limits: `nid_limits.register_part`; open licence applications and active licences count toward the DRIVING, GARAGE, CHARGING and MANUFACTURER limits.
- API: `/citizen/licence-applications/` (list, create; `{id}/`, `form/`, `documents/`, `submit/`, `withdraw/`; own only, neutral 404), `GET /workflow/licence-applications/{id}/` (staff review payload).
- Screens: officer licence-application review page (applicant in full, form sections, documents with verify/reject, payments panel, history, approve/return/reject); citizen chooser "নতুন আবেদন" with four cards, citizen licence-application page (fee first), licence applications on the citizen Applications page; licence types in the approvals inbox filter and the policy editor.
### Changed
- Citizen navigation: five tabs (Home, Applications, Vehicles and licences, Payments and fines, Profile); the e-rickshaw registration start moved to `/apply/erickshaw` (the chooser is at `/apply`); the X3.1 licences tab is part of "Vehicles and licences". Tests moved: the nav test (five tabs) and `e2e/citizen-apply.spec.ts` (clicks the chooser card first).
- Officer actions accept the licence states (`approvals.REVIEWABLE`); a resubmitted licence application with nothing to reopen goes to UNDER_VERIFICATION; registration checks are not run on licence applications.
- The approval audit row records the application's real state after the decision (unchanged for registrations).
- Notification type labels for the licence types and for FITNESS_RENEWAL and the W8.1 services, which had none.
### Database (migrations: `finance/0019_x32_licence_fee_codes`, `workflow/0018_x32_licence_types_states`; choices only)
### Docs
- ADR-X32; `docs/API.md`, `docs/BUSINESS_RULES.md`, generated sections; `CONTEXT_CLAUDE.md`.
### Fixed
- In-session ★ `phase-reviewer`: PASS WITH FIXES (0 high, 5 medium, 9 low). Fixed: (M1) licence applications no longer also appear in the citizen registration list; (M2) a citizen cannot start a manufacturer licence before X5 registers what its licence carries (`LICENCE_TYPE_NOT_OPEN`, refused before any fee; the card shows "opens soon"), so no fee is taken for an application that could never be issued; (M3) the citizen create takes only driving, garage, manufacturer and renewal (a model approval comes from the manufacturer portal) and has the draft throttle; (M4) a paid fee whose hook failed emits `application.stage_resume_failed` and is opened by `licence_apps.retry_open` from the stalled-payment job; (M5) a resubmit checks the required documents, with a test of return → resubmit → issued; (L) unsubmitted licence applications are hidden from ALL-scope staff; FORM_OPEN can only move to SUBMITTED or UNDER_VERIFICATION; the decision audit has the right "before" state.
- Tests moved to the new rules (no assertion loosened): `person/tests/test_x26_nid_limits.py` (the DRIVING breakdown has the `licences` and `open_applications` parts; five counted kinds are reported to the hub instead of three), `finance/tests/test_fee_api.py` (28 fee rows).
### Independent review (2026-12-02, fresh `phase-reviewer`, session not cleared): PASS WITH FIXES (0 high, 3 medium, 10 low)
- (M1) licence applications have no operating zone, so only all-zones officers handle them: documented (ADR-X32, BUSINESS_RULES §6d, TODO); X7 sets the zone from the garage's ward.
- Fixed (M2): a test that a renewal is applied once; (M3) the citizen page offers the licence fee payment in LICENCE_FEE_DUE; (L7) a rejected document must be replaced before the submit; (L8) the withdraw rule in BUSINESS_RULES matches the code; (L9) the citizen history shows the return reason; (L12) `ABOUT.md` and the system inventory list the licence settings, fees and types.
- Open (TODO): renewal window, type-aware transitions, reversal of licence fees, renewal button, raw section keys on the review page, CHG_LIC and the CHARGING kind in GARAGE_LICENCE (X7).
### Gaps
- Module forms, their sections, checks and data providers come with X5–X7; the citizen page shows documents and submit only.
- An unpaid licence application never expires; it counts against the per-NID limit until withdrawn (an expiry setting may follow).
- The licence fee has no deadline job like the registration fee's.
- `attach_documents` does not check the file's purpose and type as the registration wizard does (review low).
- Double counting risk for later modules: GARAGE counts garages, open garage applications and garage licences; DRIVING counts the old driver licences and the new ones (X6, X7 must keep one source each).
- Reports and dashboards do not count licence applications yet (X8.1).
- The rejection letter keeps registration wording for licence types (module letters with X5–X7).
- No counter (staff) screen to start a licence application yet; the service takes `channel=COUNTER` (X5–X7).
- New default roles of REVISION_X §10 (licence_verification_officer, …) come with X3.5; the chains use the verification officer and the CRO.
### Manual tests
- As a citizen, open the chooser; start a garage licence; see the fee screen first. Result: pending.

## [X3.1] — 2026-12-02 — Licence core: one licence record for all modules ★
### Added
- New app `licensing` (ADR-X31): `Licence` (kinds MANUFACTURER, MODEL, LEARNER, DRIVING, GARAGE, CHARGING; holder person and/or organisation; generic subject; ward; status ACTIVE, EXPIRED, SUSPENDED, CANCELLED, CLOSED; dates; issued by; quota; parent; source application; PDF) and `LicenceEvent` (history, a claim key for job writes). Services `issue`, `suspend`, `reinstate`, `cancel` (reason required, event, audit, PDF remade after commit), `use_quota` (row lock; a MODEL licence closes when its quota is used), `sync_manufacturer_licence`.
- Numbers and validity from settings: `LICENCE_NUMBER_PATTERN_<KIND>` (defaults `REVISION_X.md` §7, through the new `core.numbering.pattern_number`: `{CITY}`, `{YYYY}`, `{SEQ:n}`), `LICENCE_VALIDITY_<KIND>` (`12M`, `90D`, `60M`), `LICENCE_REMINDER_DAYS` (30, 7, 1): 12 settings in the DSCC group `licence`.
- Nightly job `licensing.daily` (01:15): ACTIVE or SUSPENDED licences past their last day become EXPIRED; reminders at each reminder day, once. Notification events `licence.expiring`, `licence.expired` (names, catalogue, bn/en defaults: holder and company by e-mail and in-app; licence officers in-app on expiry).
- QR target type `LICENCE`: the QR on a licence opens `/licences/<id>` for staff with `profile.view_via_qr`; citizens get nothing.
- Base licence PDF (`templates/pdf/licence.html`): Bangla labels with English, city identity and logo, holder photo, QR, issuing officer and signature, "এটি বিআরটিএ ড্রাইভিং লাইসেন্স নয়" on the driving licence and "learning only" on the learner permit; a slot for each module's own block (`documents.KIND_BLOCKS`).
- Permissions `page.licences`, `licence.suspend`, `licence.reinstate`, `licence.cancel` (134 permissions; granted to the CRO; administrators hold them all).
- API: `GET /api/v1/licensing/licences/` (filters kind, status, ward, expiring, q), `GET …/{id}/`, `GET …/{id}/pdf/`, `POST …/{id}/suspend|reinstate|cancel/`; citizen `GET /api/v1/citizen/licences/`, `GET /api/v1/citizen/licences/{id}/pdf/`.
- Officer pages: licence list (menu "Licences") and licence profile (details, holder in full, history, PDF, QR, actions). Citizen portal tab "আমার লাইসেন্স" (own licences, PDF download).
### Changed
- The manufacturer licence is a MANUFACTURER licence record; the number and date on the manufacturer are its mirror (ADR-X31). `fleet.manufacturers.licence_valid` / `assert_licence_valid` also need the record to be valid, so a suspended or cancelled licence stops chassis work. Creating or changing a manufacturer keeps the record in step.
- The hourly manufacturer job only suspends; the reminders and the expiry notice come from the licence job (`manufacturer.licence_expiring` / `manufacturer.licence_expired` are no longer sent). Tests moved: `fleet/tests/test_manufacturer_portal.py` (two tests now check the licence events; reason in ADR-X31).
- `fleet.qr_services.target_token`: a live QR token for any target. `person.services.photo_data_uri` is public (cards and licences).
- `purge_demo_data` deletes licences and records the kept manufacturers' licences again.
- The citizen portal has six tabs (the nav test now expects six, with the licences tab).
- A manufacturer licence typed with only an end date starts one validity before it (setting `LICENCE_VALIDITY_MANUFACTURER`), never after today (`numbers.valid_from_for`).
- Tests moved to the new rule (no assertion loosened): `workflow/tests/test_issuance.py` counts the plate's QR tokens (`target_type="VEHICLE"`), because the manufacturer's licence now has its own LICENCE token; the shared test `World` dates its manufacturer's licence 90 days back, so the clock tests that travel to a fixed earlier day still find a licence that had started.
### Database (migrations: `licensing/0001_initial`, `licensing/0002_manufacturer_licences` (data: the demo manufacturers' licences), `fleet/0021_qr_target_licence`)
- Reversible; tested `migrate licensing zero` and `migrate fleet 0020`, then forward again.
### Docs
- ADR-X31; `docs/API.md`, `docs/RBAC.md`, `DATABASE.md` (generated sections and licensing notes), `docs/BUSINESS_RULES.md`, `CONTEXT_CLAUDE.md` system map.
### Fixed
- (found while building) the PDF job locked the licence row with nullable joins (`FOR UPDATE cannot be applied to the nullable side of an outer join`); it locks only the licence row now.
- (found while building) two sample manufacturers got the same typed licence number from `seed_fleet_masters` (`SAMPLE-LIC-` + 6 letters); the seed now uses the whole name, and the adoption writes a suffixed number back to the manufacturer so the mirror and the record agree.
- In-session ★ `phase-reviewer`: PASS WITH FIXES (1 high, 3 medium, 6 low). Fixed: (H) `seed_fleet_masters` now records the sample manufacturers' licence (a fresh server had none, so their chassis work was blocked); (M) after a cancellation the manufacturer page no longer fails every edit with 409 and never brings the licence back; a new number on a suspended licence is refused (`LICENCE_STATUS_INVALID`); a licence suspended before it expired stays suspended when a new date is typed; (M) tests for those and for a past date; (L) reinstate checks the last day under the row lock; the data migration carries a frozen copy of its code and its reverse removes every LICENCE QR token. Open lows in TODO.
### Gaps
- No licence is issued by a module flow yet: applications are X3.2, module flows and kind-specific PDF blocks X5–X7.
- `person.DriverLicence` (W9.2) is not moved onto the new record (X6). No per-NID counters for MANUFACTURER and CHARGING here (X5, X7).
- SMS defaults for the licence events come with X8.2 (in-app and e-mail now).
- A pattern changed from one with `{YYYY}` to one without starts a new series at 1; a clash with an older number is refused by the unique number (409), not renumbered.
- The officer menu item sits in the Registration group until X3.5 groups the menu by module.
- The licence profile has no "documents" section yet: a licence's documents are its application's, which come with X3.2.
### Independent review (2026-12-02, fresh `phase-reviewer`, session not cleared): PASS WITH FIXES (0 high, 2 medium, 6 low)
- Fixed (M1): a suspension that has since expired is not lifted by typing a new number on the manufacturer page either (`services._held_back`, shared with the same-number path).
- Fixed (M2): the expiry job and every quota use remake the PDF after commit (it prints the status and the number used).
- Fixed (L1): a reminder missed on a night the job did not run goes the next night (one-day look-back; `days_left` is the real count; the claim key still stops repeats).
- Fixed (L2): `use_quota` locks the company licence before the model licence (the order `issue` uses).
- Fixed (L3): an old or another company's number typed on the manufacturer page is refused (409 `LICENCE_NUMBER_TAKEN`) before anything is closed.
- Fixed (L6): `manufacturer.licence_expiring` / `manufacturer.licence_expired` are labelled "no longer sent" in the notification matrix.
- Open (TODO): L4 the reverse of `licensing/0002` does not restore a suffixed manufacturer number and would fail if a MODEL licence points at an adopted one (the migration is committed; not edited, hard rule 12); L5 check the six citizen tabs at 360 px in the manual test.
### Manual tests
- Open the licence list and the manufacturer licence migrated from demo data; print it (PDF); scan the QR on your phone (signed in as staff: the profile opens; as a citizen: nothing). Result: pending.

## [Phase X2 audit] — 2026-12-02 — audit of X2.1–X2.6 (`docs/reports/audit-phase-X2.md`)
### Fixed
- X2.4: a forwarded or withdrawn case now refreshes the Blue Book (the book kept showing the fine as filed and open); one registration's failed refresh no longer stops the refresh of the others.
- X2.5: the public logo may only name a file uploaded for no other purpose (a person's document image could be made public by pasting its id); the city query is refetched after any setting save; the garage form's one-coordinate fallback uses the city's map centre.
- X2.6: system checks `person.E003` (a mistyped `HUB_FAIL_MODE` no longer fails open silently), `person.E004` (hub on without `HUB_URL` or `HUB_API_KEY`) and warning `person.W001` (production with the hub off: the per-NID limits count this city only).
- X2.2: creating or changing a chassis with a sale code is one transaction (a refused code left the chassis behind); `docs/API.md` described the old `GET /citizen/chassis/`.
- X2.2 (decision "option a", ADR-X30): `POST /fleet/vehicles/` takes a picked approved chassis (`chassis_master`) for every new vehicle and types numbers only for `acquired_by=MIGRATION`; a PATCH of numbers only for migrated vehicles; the staff page has two modes; old tests and two e2e specs moved to the typed (migrated) path.
- X2.3: a malformed `?application=`, `?registration=` or `?payer=` on the invoice list is a 400, not a 500; the bank-slip button is disabled without the payee permission.
### Gaps / Bugs / Manual tests
- Gaps: the follow-ups under "New from the X2 audit" in `TODO.md` (one needs a decision: the staff vehicle create API still takes a typed chassis). Bugs open: none high. Manual tests: all X2 lists still pending (human).

## [Phase X2] — 2026-12-02 — Agreed changes and foundations: closed (tag `phase-X2`)
### Delivered
- X2.1 no masking for staff anywhere (NIDs sealed at rest, secrets still hidden); X2.2 driver optional, chassis and garage only picked, silent chassis lookup for citizens; X2.3 counter payments from the application screen; X2.4 the Blue Book in Bangla with cases and fines, refreshed in place; X2.5 the city identity as settings; X2.6 per-NID limits for five kinds through one service, a mock national hub of hashes and counts, and the redesigned mock NID portal with 300 records.
### Exit check (playbook Part D)
- No masking, secrets hidden: X2.1 (★, two reviews). Driver optional, no manual chassis or garage, silent lookup: X2.2. Counter payments, Bangla Blue Book, city settings, per-NID limits with hub: X2.3–X2.6. TODO, STATUS and the CONTEXT_CLAUDE system map are current.
- Test results reused (AGENTS.md §10a rule 2): tested tree = commit `c81e777` (X2.6 review fixes); only documents changed since. `make ci`: backend 2492 passed / 4 skipped, coverage 93.83 %; frontend 677; build green. `make e2e` 45 of 45. `make nidmock-test` 29 OK (X2.6). Run now: `make check-docs` (sections up to date), `make check-migrations` (no changes, system check clean), `make hygiene` (clean).
### Gaps
- Deferred review findings and follow-ups in TODO: X2.1 independent review (2 medium, 8 low; deferred by the human, including the NID in a person-list query string), "New from X2.3 and X2.4", "New from X2.6" (garage and licence-expiry hub reports, nightly resync, gate wording, one NID form for a real hub, demo NIDs with hub counts).
- Decision open: part payment at the counter (X2.3). The hub is a mock; payments stay mock; the city's structural identifiers stay DSCC (ADR-X28).
- Not looked at in a browser: the City settings page and logo upload (X2.5), the NID portal and the hub admin (X2.6).
### Bugs
- Fixed: everything under [X2.1]–[X2.6] and [X2.6 review], including the citizen wizard that lost uploads saved in a row (the unexplained X2.3 e2e failure).
- Open: no known high bug; the deferred medium items of the X2.1 review (NID in a GET query string of the person lists) and the lows listed in TODO.
### Manual tests
- **All pending** (not run by the human): X2.1–X2.6 (TODO "Waiting for the human: manual tests").

## [X2.6 review] — 2026-12-02 — Independent review of X2.6
### Fixed
- A transfer reports the seller (`requested_by`) to the hub as well as the buyer.
- The nightly owner scan leaves an owner as it is when the hub cannot be asked (new `skipped` count; the scan test's expected result gained it); after a failed call the hub is not asked again for `HUB_DOWN_SECONDS` (15, new setting in Compose and `DEPLOY.md`).
- A citizen's view of their counter application shows the neutral refusal instead of the officer's limit errors (counts, cities, hub), and no buyer count in a transfer form.
- The automatic `NID_LIMIT` check warns when the hub is down and lists the cities.
- `manage.py check` refuses `HUB_ENABLED` with an empty `NATIONAL_NID_PEPPER` or one equal to `PII_HASH_PEPPER` (`person.E001`, `person.E002`).
### Checks
- `make ci` green (backend 2492 passed / 4 skipped, coverage 93.83 %, frontend 677, build); `make e2e` 45 of 45; `make lint` clean.
### Gaps
- Left as Follow-ups (TODO.md "New from X2.6"): gate wording when the hub blocks, duplicate queued reports, a vitest for the wizard fix, an eager retry test, one agreed NID form for a real hub, demo NIDs that carry hub counts.

## [X2.6] — 2026-12-02 — Per-NID limits, national hub (mock) and the mock NID portal
### Added
- **`person/nid_limits.py` (ADR-X29):** `NidLimitService.check(person, kind)` and `.reserve(...)` (person-row lock inside the caller's transaction) for five kinds (`NidLimitKind`: ERICKSHAW, DRIVING, GARAGE, CHARGING, MANUFACTURER), each with BLOCK or WARN; local counters registered per app (`register_counter`: workflow e-rickshaws, person driving licences and garages); the other cities' counts from the national hub; `LimitResult` with `cities`, `hub_ok`, `hub_warning`, `refusal(citizen=…)`.
- **Settings group `nid_limits`** (DSCC owner, permission `settings.dscc.nid_limits`, 130 permissions): `NID_LIMIT_DRIVING`, `_GARAGE`, `_CHARGING`, `_MANUFACTURER` (default 1) and their `_MODE` (BLOCK/WARN, default BLOCK). E-rickshaws keep the rule `MAX_REG_PER_NID`.
- **National hub adapter** `integrations/intercc`: `HttpInterCcRegistry` (`report`, `totals`, timeout, `X-API-Key`, hash only in the JSON body) and the in-memory mock; settings `NATIONAL_NID_PEPPER`, `HUB_ENABLED`, `HUB_URL`, `HUB_API_KEY`, `HUB_TIMEOUT_SECONDS`, `HUB_FAIL_MODE`, `HUB_CACHE_SECONDS`; `pii.national_nid_hash` (refuses an empty pepper or the local one).
- Celery task `person.report_nid_counts` (retry with backoff), queued after commit by every status change (`transitions.set_state`, applicant and a transfer's new owner); `manage.py hub_sync`.
- Flag `HUB_UNAVAILABLE` (hub down, ALLOW); messages `NID_KIND_LIMIT_EXCEEDED`, `NID_HUB_UNAVAILABLE`, `WARN_HUB_UNAVAILABLE`, `WARN_ONLINE_NEEDS_REVIEW`.
- **Mock hub** (`nidmock/hub`): cities (code, names, API key stored as SHA-256), counts per city, hash and kind; `POST /api/v1/hub/report/` and `/totals/` (key → city, field whitelist, own city only); admin with totals per city and kind; `seed_hub` (DSCC, DNCC, CCC and demo counts).
- **Mock NID portal redesign** (`nidmock/records/portal.py`): Bangla/English search (NID by POST, part of a NID, names) and record view with a photo placeholder, at `/nidmock/`; the admin moves to `/nidmock/admin/`, the login stays `/nidmock/login/`. `seed_records` makes 300 invented records: the 200 demo NIDs (same names, parents and birth dates) and 100 with 10, 13 and 17 digits, all with addresses in Dhaka South wards.
- Officer UI: the approval panel lists the registrations per other city and warns when the hub could not be reached; the task page shows the `HUB_UNAVAILABLE` chip; the applications filter has the flag; Settings → Per-NID limits (bn + en).
- Tests: `person/tests/test_x26_nid_limits.py` (34: kinds and modes, settings, hub totals, fail modes, payload, HTTP adapter, timeouts, cache key, lock race), `workflow/tests/test_x26_hub.py` (6: sixth e-rickshaw, DNCC counts, hub down ALLOW/BLOCK, approval panel, report after commit), `citizen/tests/test_x26_neutral_limit.py` (3), `nidmock` `hub/tests.py` and portal and seed tests in `records/tests.py` (28 in all), frontend approval-panel tests (2).
### Changed
- `workflow.limits.check_nid` is the e-rickshaw view of the service (same breakdown, plus `cities`, `hub_ok`); every refusal goes through `refusal()`; the online owner step and an online submission give a citizen the neutral refusal (BLOCK) or a neutral warning (WARN), never counts; the citizen transfer maps `NID_HUB_UNAVAILABLE` to its neutral refusal too.
- `person.selectors.intercc_count` asks the hub (by the national hash) instead of the stub.
- `intercc` mock keyed by national hash, kind and city; `test_limits.py` moved to the national hash (ADR-X29); permission count 129 → 130; nidmock seed test 200 → 300 records and the admin path.
- Dev Compose turns the hub on (mock in `nidmock`); production Compose leaves it off.
### Database
- Main system: no migration (settings rows: `seed_settings` 8, `seed_permissions` 1, `seed_roles --add-missing`). `nidmock`: `hub/0001_initial` (City, Count).
### Docs
- ADR-X29; `docs/BUSINESS_RULES.md` §6 and §6b; `docs/SECURITY.md`; `docs/API.md` (hub); `DEPLOY.md` §16; `README.md`; `ABOUT.md`; `docs/reports/SYSTEM_INVENTORY.md`; `nidmock/README.md`; `docs/RBAC.md`, `DATABASE.md` (generated); `.env.example`.
### Fixed
- **The citizen wizard lost uploaded files** when several uploads saved in a row (`ApplyWizardPage.persist` cleared the step's local edits after any save, even newer ones); the cause of the unexplained `citizen-apply.spec.ts` failure in X2.3. Same guard as the counter wizard.
### Checks
- `make ci` green (backend 2485 passed / 4 skipped, coverage 93.83 %, frontend 677, build); `make lint` clean; `make nidmock-test` 29 OK; `make e2e` 44 of 45, the failing spec found the bug above and passed alone after the fix (the full run was not repeated: sign-up limit).
### Review
- In-session `phase-reviewer`: PASS WITH FIXES (0 high, 5 medium, 10 low). Fixed: counts per city in the counter officer's refusal and warning text; reports after registration status changes; `seed_hub` on every `nidmock` start; the hub's own rate limit; the citizen's view without counts (one neutral `NEEDS_REVIEW` line); tighter tests and an HTTP report-body test; `HUB_CACHE_SECONDS` in Compose; no hash search in the hub admin; the import page text. The rest are Follow-ups in `TODO.md`.
### Gaps
- Garage changes and a driving licence's date-based expiry do not report to the hub on their own: the next change of the person or `hub_sync` sends them. Charging and manufacturer licences count only other cities until X7 and X5 register their counters; the licence applications that call `reserve` come with X3.2 onward.
- No nightly hub resync job (the report task retries; `hub_sync` by hand).
- The hub is a mock: no real inter-city contract, keys or pepper exchange.
### Manual tests
- (1) Open http://localhost:8080/nidmock/, sign in, search three records (a full NID, part of one, a name), open one, switch to English. (2) Open the hub admin (`/nidmock/admin/hub/count/`) and see DSCC's totals change after a registration. Result: _pending_

## [X2.5] — 2026-12-02 — City identity settings
### Added
- **Settings group `city`** (DSCC owner, permission `settings.dscc.city`): `CITY_CODE`, `CITY_NAME_BN/EN`, `CITY_SHORT_BN`, `PLATE_CITY_BN/EN`, `CITY_ADDRESS_BN/EN`, `CITY_WEBSITE`, `CITY_HOTLINE`, `CITY_LOGO`, `MAP_CENTER_LAT/LNG`, `MAP_DEFAULT_ZOOM`. Defaults are today's DSCC values. New validation on settings: a text may be required and match a pattern; a decimal has a range.
- **`core/city.py`** (ADR-X28): the one reader (`get_city`, `fill`, `registration_prefix`, `text_context`, `pdf_context`, `message_values`, `public`, `logo_bytes`, `check_logo`).
- **`{city}` token in the numbering service:** registration and driver numbers start with the city code; a search term with that prefix is read as a registration number; numbers already issued keep theirs.
- **Public endpoints** `GET /api/v1/core/city/` and `GET /api/v1/core/city/logo/` (no sign-in, cacheable, nothing secret).
- **Frontend:** `useCity()` and `CityProvider`; translation variables `{{cityName}}`, `{{cityShort}}`, `{{cityCode}}`; `Logo` and `BaseMap` follow the settings; a logo upload control in Settings → City identity; `cityWords` test helper.
- Tests: `core/tests/test_x25_city.py` (15 with the scan), `test_x25_city_scan.py`; frontend `city.test.tsx`, `noCityName.test.ts`, `CityLogoInput.test.tsx`.
### Changed
- Every PDF template and the e-mail frame print the city from the settings (15 templates); the plate and card use the city's logo, name, website and address; the logo is the uploaded image or the bundled one.
- SMS and OTP texts, the messages of `core/messages.py`, the applicant's status wording, the notification default texts, the Mushak supplier, the signatory office, the SMS sender (`SMS_SENDER_NAME` or the city code), the OpenAPI title, the `DEFAULT_FROM_EMAIL` default and the sample plate numbers read the city.
- The plate number prefix comes from `PLATE_CITY_BN/EN` unless a number format was saved in the editor.
- 26 locale files: the corporation's name and short name are variables (values only; the first values are today's, so nothing changes before the answer arrives).
- Old tests moved to the new rule (ADR-X28): the permission count (129), `OrgBrand`, `payments` and `chassisSelection` frontend tests.
### Removed
- The fixed corporation name in templates, messages, SMS texts, the status wording, `OFFICE_BN` and `PLATE_WEBSITE` in `fleet/documents.py`, and the fixed `DSCC-ER` and `DSCC-DRV` prefixes.
### Fixed
- A notification sample was read from the database at import time (found by `manage.py check -W error::RuntimeWarning`; a test guards it).
### Database
- No migration. `seed_settings` creates the 13 city rows; `seed_permissions` and `seed_roles --add-missing` give the DSCC administrator `settings.dscc.city`.
### Docs
- ADR-X28; `docs/API.md`, `docs/BUSINESS_RULES.md`, `docs/UI_GUIDE.md`, `docs/RBAC.md` (generated), `ABOUT.md`, `README.md`, `DEPLOY.md` §15, `docs/reports/SYSTEM_INVENTORY.md`, `CONTEXT_CLAUDE.md`, `.env.example`.
### Gaps
- Notification texts already saved in a database keep their old words.
- The structural identifiers (`OrganisationKind.DSCC`, role and permission names, payee code, `DSCC_BIN`, settings group names, the state `UNDER_DSCC_VERIFICATION`) stay; the scan allow-lists enum display labels, geo tracing tools and default organisation and payee rows, each with a reason.
- The English short name is the city code. An existing server's `SMS_SENDER_NAME` row seeded as "DSCC" stays. Old PDFs keep the words they were printed with. The Form-1 addressee line no longer ends with ", ঢাকা".
- Not looked at in a browser: the City settings page, the logo upload and the map re-centring.
- One flake seen once: `test_ping_task_eager` in a mixed parallel run (passes alone and in two `make ci` runs).
- Checks: `make ci` green (backend 2438 passed / 4 skipped, coverage 93.84 %, frontend 675, build); `make e2e` 45/45; `make lint` clean.
### Bugs
- None open.
### Manual tests
1. Switch Settings → City identity to a test city and look at an invoice, a receipt and the Blue Book PDF; a new application's number starts with the new code. (pending)
2. Upload a PNG logo: sign-in pages, side bar and new PDFs show it; "use the bundled logo" brings the old one back. (pending)
3. Change the map centre: the maps open there. (pending)
4. Put everything back to the DSCC values. (pending)

## [X2.4] — 2026-12-02 — Blue Book in Bangla with cases and fines
### Added
- **Blue Book PDF in Bangla only** (`templates/pdf/blue_book.html`): Bangla labels and values (master `*_bn` fields), Bangla digits and dates, "৳ ১,২৩৪.০০" amounts; English only for stored codes (registration, chassis, motor, case, invoice, certificate and garage numbers) and the model name; "চালক নেই" without a driver. NID, mobile and address in full (ADR-X01).
- **New sections:** fitness, renewals and dues (with the total owed), services history (services, suspensions, reinstatements, cancellations, plate changes), **cases and fines** (date, case no., offence, amount, status, open fines), accidents.
- **Regeneration after every change, same number** (ADR-X27): `fleet/bluebook_events.py` refreshes the snapshot's `records` block and renders the PDF again after a suspension, reinstatement, cancellation, service, case filed/settled/reopened, fitness result, accident, or an invoice paid/cancelled; `documents.refresh_blue_book` (one lock, an audit row, the old PDF kept).
- `fleet/bluebook_records.py` (data), `bluebook_view.py` (Bangla display), `bluebook_labels.py` (status words; a test fails for an enum value without one).
- Tests: `workflow/tests/test_x24_bluebook.py`, `fleet/tests/test_x24_labels.py` (13).
### Changed
- `workflow.issuance.regenerate_documents` refreshes the records first, so a regenerated book is never older than its data.
- Two tests moved to the Bangla rule with the reason in ADR-X27: `test_issuance.py` (no "Blue Book" / "Garage and charging" text; Bangla digits for the NID and mobile) and `test_x22_registration.py` ("চালক নেই" without "No driver").
### Removed
- The English half of every Blue Book label and the English dates.
### Database
- No migration (the snapshot is JSON; `records` is a new key).
### Docs
- ADR-X27; `docs/BUSINESS_RULES.md`, `docs/reports/SYSTEM_INVENTORY.md`, `CONTEXT_CLAUDE.md` (system map).
### Gaps
- The nightly `renewal.due` / `renewal.overdue` jobs do not refresh the books; the book prints the date of its last refresh and a paid renewal refreshes it.
- A Blue Book printed before X2.4 has no `records` until its next event (no back-fill).
- Accident rows appear as soon as `EnfAccident` has them; the screens are X4.2.
- Bangla words cannot be asserted in the PDF text (`pypdf` reorders vowel signs): tests check the rendered HTML, and the PDF for digits and codes.
- The cover's city name is fixed Bangla text until X2.5.
- Checks: `make ci` green (backend 2423 passed / 4 skipped, coverage 93.81 %, frontend 665, build); `make e2e` 45/45; `make lint` clean.
### Bugs
- None open.
### Manual tests
1. File a case on a demo vehicle, open its Blue Book and read the cases section. (pending)
2. Print the A5 layout with many cases and years: tables break across pages, nothing is cut off. (pending)
3. Suspend and reinstate a demo registration: the status lines appear in the services history. (pending)

## [X2.3] — 2026-12-01 — Counter payments from the application screen
### Added
- `ApplicationPaymentsPanel` on the officer application and task screens: every invoice of the application (all stages) with its status, "Record payment" (cash with receipt, pay order, bank slip, test mobile banking), receipts printed from the panel; `RecordPaymentForm` shared with the counter page.
- Finance menu item "Counter payment" (`payment.record_counter`): search open invoices (UNPAID and PARTIAL) by invoice no., application no., name, mobile, or NID by `POST /finance/invoices/search/` (a GET with a NID is refused).
- `GET /finance/invoices/?application=<id>`, `status=OPEN`; `selectors.search_invoices`, `invoices_of_person_nid`.
- Tests: `finance/tests/test_x23_counter.py` (every stage listed, search by each key with PARTIAL, NID only by POST, police-division scope, grants, the staff receipt rule), `finance/counterX23.test.tsx`, e2e `counter-payments.spec.ts`; `iam.testing.give_counter_rights`.
### Changed
- The `officer` role holds `page.revenue`, `payment.record_counter` and `payment.record_dscc` (it starts counter applications and now takes their payments).
- **Staff receipt rule (decided by the human):** a receipt number on a transfer or duplicate request marks the invoice paid only for a user with `payment.record_counter` and the payee's own permission (403 `PAYEE_OPERATOR_REQUIRED` otherwise). ADR-X26.
- A police user with a division scope now sees the treasury's invoices of that division's applications (before, a division scope matched no invoice).
- `make api-types` regenerated (`/finance/invoices/search/`).
- Counter search by mobile in every written form: `01…` and `+8801…` match the payer's mobile; a bare 13-digit `8801…` is still refused in a URL (NID length, rule 2) and the POST search tries it as a mobile as well as a NID (`selectors.invoices_of_nid_or_mobile` replaces `invoices_of_person_nid`).
- Tests that filed a paid invoice as a plain staff user give that user the counter rights; `test_forms.py::test_only_an_operator_of_the_payee_takes_the_form_fee` refuses a CRO (the `World` factory's actor is an operator now; same assertions); four reports tests use the `cro` role as the user without revenue access (the officer has it now).
### Removed
- The old invoice-number-only, UNPAID-only counter search.
### Database
- No migration. Seeds: `seed_permissions`, `seed_roles --add-missing` (a server needs them for the officer's new grants).
### Docs
- ADR-X26; UI_GUIDE, BUSINESS_RULES, SECURITY; RBAC and API sections regenerated (`make docs-gen`).
### Gaps
- All payments stay mock (no gateway). The panel takes the exact balance (no part payment at the counter). Licence-application payments reuse the panel from X3.2.
- One unexplained e2e failure: `citizen-apply.spec.ts` failed twice (try and retry) in the first full run, at the step after the documents upload; it passed alone and in the next two full runs (45/45). Not reproduced; no X2.3 file touches the citizen flow.
- Checks: `make ci` green (backend 2410 passed / 4 skipped, coverage 93.81 %, frontend 665, build); `make e2e` 45/45 (final code); `make lint` clean.
- The `officer` default grants reach an existing server only through `seed_roles --add-missing`: now in README ("After updating (X2.3)") and `DEPLOY.md` §14.
### Bugs
- None open. Found and fixed: a `+8801…` mobile matched no invoice (and a bare `8801…` was refused as a NID); a police division scope matched no invoice; the `World` factory change hid a refusal test (moved to a CRO user); `make api-types` had not been run.
### Manual tests
1. Create a counter application and pay the registration fee from its screen; print the receipt. (pending)

## [X2.2] — 2026-12-01 — Registration: driver optional, no manual chassis or garage, silent chassis lookup
### Added
- `POST /citizen/chassis/` (number + sale code in the body; or the citizen's own NID as the recorded buyer): the same neutral answer for an unknown, unsold, registered, blocked, unapproved chassis or a wrong code, and a signed claim token on a match. Throttle `CHASSIS_LOOKUP_RATE` (10/min, per user and per IP; `.env.example`, Compose, README).
- Sale record writes: `sale_code` and `buyer_nid` (write-only, kept as keyed hashes in the existing `claim_code_hash` / `sold_to_nid_hash`) on the chassis create/update API (`chassis.manage`), `chassis_services.set_sale`, `pii.code_hash`; `sold` in the chassis API.
- The officer's chassis search shows the full status (approval, sold, buyer person, registered, frozen); both garage pickers show `capacity` and `free_places`, officers also `status`.
- Blue Book prints "চালক নেই · No driver" when the snapshot holds no driver.
- Tests: `citizen/tests/test_x22_chassis_claim.py` (right code, identical answers for every miss, buyer NID path, throttle per user and per IP, the vehicle step needs the proof, hashes never audited), `workflow/tests/test_x22_registration.py` (driver-less issuance and Blue Book text, typed chassis refused, officer status, garage picker, sale API), frontend tests for the picker and the garage step.
### Changed
- A driver is optional on both channels (`DRIVER_REQUIRED` removed). A chassis is only picked from the approved master (`CHASSIS_MASTER_REQUIRED` at the counter, the neutral refusal online); a garage is only picked (`GARAGE_REQUIRED`); submit creates no garage and no manual vehicle link.
- The citizen's old whole-number search (`GET /citizen/chassis/`) is replaced by the claim above.
- `owner_nid` in the wizard's vehicle lookup and the duplicate-chassis check now needs `page.owners` or `page.drivers` (X2.1 review, low item).
- Old tests that encoded the typed chassis, the typed garage, the required counter driver and the citizen search were moved to the new rules (reasons in ADR-X25); none was loosened. The test factories pick a chassis and an approved garage; `vehicle_new` takes `claim_user` for an online pick.
- e2e: helpers `makeChassis` / `makeGarage` create the chassis (with a sale code) and an approved garage through the API; the counter and citizen specs pick them.
### Removed
- Manual chassis entry (`ChassisPicker` "enter manually", the typed vehicle form, the `CHASSIS_NOT_IN_MASTER` flag at filing, `CHASSIS_IN_MASTER`), inline garage creation (`PlaceForm` in the wizard, `_GARAGE_KEYS`, `_new_garage_errors`, `GARAGE_FIELD_UNKNOWN`) and the "owner is the garage owner" tick. The approver's add-to-master question stays for applications that already hold a typed vehicle.
### Database
- No migration: `sold_to_nid_hash` and `claim_code_hash` already existed on `fleet_chassismaster`.
### Docs
- ADR-X25; DATABASE, RBAC and API sections regenerated (`make docs-gen`).
### Gaps
- Nothing sets a sale code in the manufacturer's flow yet (X5.4): until then DSCC staff set it through the chassis API, and a citizen can register only a chassis whose sale record is set. Freezing after repeated failures and alerts are X5.4.
- The registration card and Form-1 have no driver field, so only the Blue Book prints "No driver".
- The person-list `?q=` NID-in-URL item stays in TODO Follow-ups (deferred by the human).
### Bugs
- Found and fixed while building: none open. The sub-phase removes a way for a citizen to tell a known chassis from an unknown one (the old whole-number search listed it).
### Manual tests
1. Apply online without a driver; print the Blue Book: "চালক নেই". (pending)
2. Try a wrong sale code three times: the same message each time. (pending)

## [X2.1] — 2026-12-01 — No masking anywhere ★
### Added
- `pii.plain_nid` (the one display path for a NID), `pii.seal` / `pii.seal_nid` / `pii.unseal` (a NID in stored JSON stays encrypted: key `nid_sealed`).
- `audit.SECRET_KEYS` + `SECRET_SUFFIXES`: the audit log hides secrets only (passwords, one-time codes and hashes, tokens, keys, peppers, signatures, `nid_hash`); the list is a constant that no setting changes. `audit.open_sealed`: the audit detail shows a sealed NID in full.
- Frontend `NidValue` (the full NID with a copy button) replaces `MaskedNid`.
- Tests: full NID per format (serializers, profiles, search, inspection context, Blue Book, Form-1 and receipt PDFs by text extraction, OWNERS CSV/XLSX export, audit view); the audit still hides a password and an OTP; the secret list is setting-independent; a citizen cannot read another person's record; no route takes a NID parameter; the person leak guard finds realistic NIDs (`test_leak_guard.py`).
### Changed
- Staff see NID, mobile, email and address in full on every screen, PDF (Blue Book, Form-1, receipt, invoice, Mushak-6.3), report and export (OWNERS: `nid_last4` → `nid`), the delivery log, the handover screen and the audit log (ADR-X01, ADR-X12). API fields renamed: `nid_masked` → `nid`, `owner_nid_masked` → `owner_nid`, inspection `nid.masked` → `nid.nid`, Blue Book snapshot `nid_masked`/`mobile_masked` → `nid_sealed`/`mobile`, public receipt `payer_masked` → `payer_name_bn`/`payer_name_en`.
- The public receipt page shows the payer's name in full (it still never shows a NID, mobile or address); a citizen sees the full NID they typed for a driver being added (the name stays hidden until approval).
- OTP and handover contact hints hold the contact in full; the payment scrub keeps `msisdn`; the basic-details audit records the values, not only "set"; `check_duplicate_phones` prints the number.
- `PERSON_EXISTS` no longer echoes the NID (rule 2: no NID in an error); the officer's typed number is shown instead.
- The person test guard (`person/tests/conftest.py`) checks every stored NID, not only 999-prefixed ones.
- Benchmark and limit-test fixtures store a real encrypted NID instead of `b"x"`.
### Removed
- `POST /person/persons/{id}/reveal-nid/`, `services.reveal_nid`, the message `REVEAL_REASON_REQUIRED`; the permissions `person.view_full_nid` and `person.view_mobile` (130 → 128 permissions); `MaskedField`, `pii.mask_*`, `pii.redact`, `contact.mask`, `mask_address`; the setting `AUDIT_REDACT_FIELDS`; `MaskedNid` and its reveal hook; locale keys `nid.masked`, `nid.reveal*`, `nid.hide`, `nid.shownFor` (new: `nid.copy`, `nid.copied`).
### Database (migrations: iam/0015_x21_remove_masking_permissions, iam/0016_x21_target_hint_full, fleet/0020_x21_target_hint_full)
- `iam 0015` removes every grant of the two permissions and deactivates them (reverse restores the default grants); `target_hint` of `iam_otp` and `fleet_document_handover` grows from 80 to 254 characters. All three reversed and re-applied on the dev database.
### Docs
- ADR-X24 (how no masking was built: sealed NIDs, the secret list, what stays out); ADR-X01 lists what was removed. SECURITY, RBAC, API, DATABASE, BUSINESS_RULES, UI_GUIDE, MANUALS, ABOUT, PROJECT_STRUCTURE, SYSTEM_INVENTORY, AGENTS and CONTEXT_CLAUDE no longer describe masking; generated sections regenerated (`make docs-gen`).
### Gaps
- Blue Book snapshots and PDFs made before X2.1 keep their masked values (they are what was printed); audit rows written before X2.1 keep `<redacted>` for the personal data hidden then.
- Notification texts still carry no NID, mobile or address (bodies go through outside providers and the delivery log; ADR-X24 (5)).
- A saved report that used the old `nid_last4` column of OWNERS drops that column (choose `nid`).
- The person factories still make 999-prefixed NIDs (ADR-X02 asks for realistic ones); the guard now works for both. Changing the factories is a wider test change (follow-up).
### Bugs
- Found by the ★ review (PASS WITH FIXES, 0 high, 4 medium), fixed: (M1) one unreadable NID blob broke whole lists and PDFs; `plain_nid` and the Blue Book print now fall back to an empty NID with a log line; (M2) the citizen NID-try throttle counted every resend of a saved driver NID; it now counts only NIDs not already saved (test); (M3) three UI strings (bn and en) still said the NID or personal data was masked; (M4) invoice and Mushak-6.3 PDFs had no full-NID test (added). Low, fixed: a text-sealed NID was dropped by the audit; staff NID changes now audited sealed; `iam 0016`/`fleet 0020` reverse by cutting long hints first; stale comments; a vacuous settings check; secret list adds `authorization`, `cookie`, `credential(s)`, `session_key`. Open: see Gaps.
### Manual tests
- **Pending (the human):** (1) open a person profile, a Blue Book PDF and an export: full NID and mobile; (2) open the audit log after a password reset: no password or code visible.

## [Phase X1] — 2026-12-01 — Stabilise: closed (tags `phase-X1`, `phase-W-closed`)
### Delivered
- X1.1 security holes S1–S3 and the per-NID counting allowlist; X1.2 garage integrity and the approved-garage gate; X1.3 enforcement money (dated fines, invoices built once, reversal and refund re-open a case); X1.4 loose ends (retired fee, REGULARISE on the NEW chain, failure alerts, small bugs); X1.5 W8 and W11 closed, reference documents generated from the code. The phase audit (`docs/reports/audit-phase-X1.md`) found and fixed a citizen self-paid-fee hole and gaps in all five.
### Exit check (playbook Part D)
- All five items met. Test results reused (AGENTS.md §10a rule 2): tested tree `cc5d144`, only documents changed since. `make ci`: backend 2373 passed / 4 skipped, coverage 94 %; frontend 657 passed; build green. `make e2e` 44 of 44. Run now: `make check-docs` (three sections up to date), `make check-migrations` (no changes, system check clean).
- G4-6 (garage approval number) was never in X1.2's scope: X7.3 closes it (the licence number replaces it).
### Gaps
- Deferred audit findings and follow-ups in TODO ("New from the X1 audit", "New from X1.5", "New from X1.4", "New from X1.3", "New from X1.1"); screens X4, X6 and X7 still have to build (file a case, accidents, driver and garage licences).
- Not decided: may a staff user without the counter-payment permissions file a request with a receipt number (recommended: require them; X2.3 at the latest). DSCC: REGULARISE papers. Police: fine amounts.
### Bugs
- Fixed: everything listed under [X1.1]–[X1.5] and [Audit X1]. Open: the deferred low findings; no known high or medium security or money bug apart from the staff-receipt question above.
- A server that ran code from before the audit: check for counter payments created by citizen accounts.
### Manual tests
- **All pending** (not run by the human): X1.1–X1.5, the audit's three, the W8 and W11 lists.

## [Audit X1] — 2026-12-01 — Phase X1 audit
### Fixed
- **Security (predates X1):** a citizen could mark their own transfer or duplicate request fee as paid by sending a receipt number (SUCCESS counter payment, receipt, Mushak and revenue, no money). Refused in the portal, in the request service and in finance.
- Garages: a future start date escaped the capacity count (API no longer takes it); the vehicle page linked unapproved garages; ending one application closed another's place; a bad typed garage was a 500; a rounded map pin counted as moved; citizen garage refusals revealed status.
- Two new drivers with one NID were accepted at the step and failed at submit.
- A new fine kept the old repeat fine when only the fine was changed (repeat offenders paid less); the enforcement page showed an error to roles that cannot read cases.
- Failure alerts: a failed reversal said the fee was paid; two alerts pointed to buttons that do not exist; a fitness failure was called closed. Three unused serializers; the retired fee in the fee list.
- Generated API list: routes nobody can call and the 404 catch-all removed; in-view extra permissions named; `make docs-gen` stops on an error. Stale statements in BUSINESS_RULES, RBAC, API, DATABASE, the inventory and ABOUT.
### Changed (tests moved to the new rule)
- `fleet/tests/test_api.py::test_assign_garage_and_owner_is_garage_owner` uses approved garages; `finance/tests/test_fee_api.py` expects 16 fee codes without the retired one; `frontend/e2e/fleet.spec.ts` approves its new garage before assigning it from the vehicle page.
### Checks
- `make ci` green in 972 s: backend 2373 passed / 4 skipped, coverage 94 %; frontend 657 passed (104 files); build and `check-docs` green. `make e2e` 44 of 44 in 332 s. 19 new backend tests and 1 frontend test; each fix had a failing test first where it changed behaviour. Earlier runs: one `make ci` stopped at hygiene because report files were edited while the hooks ran; one browser run failed 1 of 44 (`fleet.spec.ts` assigned a PENDING garage from the vehicle page; it now approves it first).
### Gaps
- Deferred findings in TODO "New from the X1 audit". Dev DB: the four unedited failure-alert templates were reseeded.
### Manual tests
- As a citizen, send a transfer with a made-up receipt number (API): the invoice stays unpaid. Move a vehicle to a garage from the vehicle page: only approved garages are offered. Change a fine with an equal repeat fine: the new repeat fine follows. Result: pending.

## [X1.5] — 2026-12-01 — Close W8 and W11, make the documents true
### Added
- Generated sections in `docs/RBAC.md`, `docs/API.md` and `DATABASE.md` (tables and every status value) from the code: `make docs-gen`, and `make check-docs` in `make ci` (`manage.py gen_docs`, ADR-X22).
### Changed
- The cases report shows what the case list shows; the accidents report needs `accident.record`; the bookings report's number column is the application number; the CSV export has a UTF-8 BOM.
- Tests moved to the new rules: none had to change; new tests only.
### Removed
- Stale hand-written lists: the old RBAC role table and approval table, never-built endpoint rows (`/ops/…`, report catalogue/run/schedules, assistant, public complaints) and the Revision R endpoint design section in `docs/API.md`; the hand-written enum list in `DATABASE.md`; the table, enum, role and API lists in the inventory (now pointers).
### Fixed
- **Security (W8.1):** a portal transfer without a consent file answered differently for a known and an unknown buyer NID. Files are now checked first, and must be the asker's own application uploads.
- A service filed while its fee is unset is flagged `FEE_PENDING_DSCC`. The "due soon" dues list keeps years inside their grace period. The owner report applies its zone, ward and capacity filters for all-zone users. A refunded invoice is no longer reported as due.
- Documents: fee table and transfer rules (BUSINESS_RULES), suspend and driver-change rows (API), fee, notification, workflow and settings statements (inventory §3–§8), and the four false "Gaps: none" lines in this file.
### Migrations
- None.
### Checks
- 20 new backend tests (audit regressions and the document generator). `make lint` green; `make ci` green in 982 s, `check-docs` included: backend 2354 passed / 4 skipped, coverage 94 %; frontend 656 passed (104 files); build green. `make e2e` 44 of 44 in 332 s.
### Review
- `subphase-auditor` for W8.1, W8.2 and W11.1 (as the prompt asks): their findings were checked in the code, nine fixed with tests, the rest listed in TODO "New from X1.5". Self-review for the rest (not a ★ sub-phase).
### Gaps
- The follow-ups in TODO "New from X1.5". The hand-written parts of the documents explain behaviour and may still lag in places the generated sections do not cover; SYSTEM_INVENTORY §1, §2 and §9–§12 were not surveyed again.
### Bugs
- Found and fixed: the ones above. Open: the audit follow-ups.
### Manual tests
- (1) The W8 and W11 lists in TODO "Waiting for the human". (2) Check three random endpoints from the generated list in `docs/API.md` in the browser or with curl. Result: pending.

## [X1.4] — 2026-12-01 — Loose ends: retired fee, REGULARISE chain, dead code, small bugs
### Added
- REGULARISE requires `vehicle_proof` (proof that the e-rickshaw on the road is the applicant's).
- Rules (in-app, e-mail, push; bn and en) for the six failure events that notified nobody: appeal letter, rejection letter, form number, stage resume, issuance documents, fitness failure.
- `NotoSans-Bold-Latin.ttf` (Latin subset) for the word E-RICKSHAW on the Gazette Form-3 plate.
### Changed
- REGULARISE runs the same staged chain as NEW (new policy version; ADR-X21).
- The browser sign-up helper fails at once on any refusal, naming `OTP_RATE_LIMIT` and `OTP_MAX_PER_IP_PER_HOUR=200` (README, `.env.example`); its test role is `e2e_clerk_*`.
- Tests moved to the new rules: the print/change fee test uses `OWNER_CHANGE`; the "no refund VAT" Mushak test no longer waits for P4.3; the matrix "internal event" case uses `invoice.paid`; test helpers add `vehicle_proof` for REGULARISE.
### Removed
- The `OWNER_INFO_CHANGE` fee (retired, rows and old invoices kept); the `zone_clerk_*` roles (users moved to `data_entry_operator`); five unused UI components (`select`, `dropdown-menu`, `separator`, `card`, `tooltip`); the unused number sequences `complaint_no` and `plate_serial` with their tests; stale docstrings and the `TODO(P3)`/`TODO(P4.3)` markers.
### Fixed
- An inspection photo sent through the API answered 500; now it is stored, and only an image the inspector uploaded is accepted.
- Part refunds that added up to the whole invoice could give back 1 paisa too much VAT.
- The Mushak VAT summary showed `refund_vat` 0.00 whatever was refunded.
### Migrations
- `finance 0018` (retire `OWNER_INFO_CHANGE`, reversible; applied, reversed, applied on the dev database); `iam 0014` (remove `zone_clerk_*`; reverse is a no-op, they were test leftovers). Dev DB: `seed_policies` (REGULARISE v2) and `seed_templates` run; 26 `zone_clerk_*` roles removed.
### Checks
- New regression tests (photo, refund VAT, retired fee, REGULARISE walk to handover, failure messages, `zone_clerk_*` migration, Form-3 fonts, one frontend test). `make lint` green; `make ci` green in 1064 s: backend 2334 passed / 4 skipped, coverage 94 %; frontend 656 passed (104 files); build green. `make e2e` 44 of 44 in 337 s. A first browser run failed 1 of 44: the wrong-code spec expects a refusal but used the helper that now fails on refusals; it uses a plain click, same assertions; both gates were run again.
### Review
- Self-review (not a ★ sub-phase).
### Gaps
- Which papers a REGULARISE application needs is a default DSCC should confirm. Calendar and rule changes still report no affected deadlines. The unbound Keycloak e-mail-code flow stays in the realm file (removing it needs a realm re-import to check). Other events without a rule (information, not failures) are for X8.2. `fitness.refused`, `registration.documents_needed` and `scan.recorded` stay internal.
### Bugs
- Found and fixed: the three above and the one-time-code limit hanging a browser run. Open: none known.
### Manual tests
- (1) Create a REGULARISE application at the counter and walk it to issuance. (2) Print Form-3 and check the Bangla text and the word E-RICKSHAW. Result: pending.

## [X1.3 review] — 2026-12-01 — Independent review of X1.3
### Fixed
- A refund of an overpayment (a second payment on a fine already paid, never counted on the invoice) marked the fine REFUNDED, re-opened the settled case and let it be withdrawn with the money still held. Refunds of overpayments no longer count, in finance's REFUNDED check (`refunds.record_payout`) and in the case's money-held check.
- A test now fails if the offence version's VAT flag is ignored (fee row VAT on, offence off → no VAT).
- The offence services check `settings.police.enforcement` themselves (hard rule 21), not only the API view. Offence codes are ASCII only.
- A filing re-checks under the lock that the offence is still in use. A suspension can link only an open (FILED) case, the same rule as the case page's button.
- The cases report's zone filter and the case notifications' zone also use the application of an unregistered vehicle.
### Checks
- 5 new regression tests (`test_money.py`). `make ci` green in 967 s: backend 2308 passed / 4 skipped, coverage 94 %; frontend 655 passed; build green. `make e2e` 44 of 44 in 338 s.
### Review
- `phase-reviewer` agent on commit `ac48a57`, run from the session that built X1.3 (not cleared; the agent starts without that history). Verdict: PASS WITH FIXES (0 high, 2 medium fixed, 7 low: 6 fixed, 1 in TODO). It confirmed the five fixes of the in-session review and the lock order.
### Manual tests
- Unchanged from `[X1.3]`. Result: pending.

## [X1.3] — 2026-12-01 — Enforcement money: offence master, fine invoices, reversal, locks ★
### Added
- Offence fines as effective-dated versions (`enf_offence_fine`: fine, repeat fine, VAT flag), edited by the police administrator on the new Police settings page "Offences and fines" (`/settings/offences`): list, add an offence, change a fine from a date (dry run first), put in or out of use. API: `offence-types` POST/PATCH, `versions/`, `change-fine/`, `delete-fine/`. `seed_offences` (in `seed_all`).
- Repeat fine for the same offence against the same subject within `ENF_REPEAT_WINDOW_DAYS` (365, Police setting; replaces the unused `ENFORCEMENT_DEFAULT_FINE`).
- Reversal and refund hooks: a reversed payment or a refund paid out puts a SETTLED case back to FILED; new event `enforcement.case_reopened` (owner, e-mail and in-app). New finance hook `register_refunded_hook`.
- Permissions `case.view` (read-only cases and evidence; `officer`, `cro`; `officer` also gets `page.enforcement`) and `registration.suspend_for_case` (`cro`): 130 permissions. Suspend takes `case_id`; the status history links the case.
- Finance manual-cancel guard: a fine invoice is closed through its case, never cancelled by hand.
### Changed
- A fine invoice is built once from the offence version (`create_invoice(unit_amounts=…, vat_off=…)`) and carries the registration of a vehicle case (zone revenue, arrears). VAT only when the FINE fee row and the offence both allow it; FINE fee row VAT and Tax off by default.
- Transitions lock the invoice, then the case. Withdraw only while no money is held; manual settle and forward to court cancel an unpaid invoice; part-paid cannot be settled or withdrawn; every move waits for a payment on its way.
- `case_officer` no longer holds `settings.police.enforcement` (hard rule 21).
- Tests moved to the new rule: the permission count is 130; the case page's suspend button needs `registration.suspend_for_case` and sends `case_id`; offence fixtures no longer set `fine_amount`; the enforcement seed helper runs `seed_offences`; `DYNAMIC_EMITS` lists `enforcement/services.py`.
### Fixed
- G5-1 fine amounts editable and versioned; R19-SIGNAL Bangla corrected. G5-2 no invoice rewrite; the FINE fee lookup no longer breaks with several versions. G5-3 locks and the reversal hook. G5-4 the suspend link is offered only to holders of the permission; read-only roles can open cases.
### Migrations
- `enforcement 0004` (schema, exclusion constraint), `0005` (data: first versions, rule reference, Bangla fix), `0006` (drop `enf_offence_type.fine_amount`, reversible); `finance 0017` (FINE VAT/Tax off on untouched rows); `iam 0013` (grant removed). Applied, reversed and applied again on the dev database.
### Checks
- 40 new backend tests (`enforcement/tests/test_money.py`) and 3 frontend tests. `make ci` green in 987 s: backend 2303 passed / 4 skipped, coverage 94 % (`enforcement/services.py` 94 %, `offences.py` 95 %); frontend 655 passed (104 files); build green. `make e2e` 44 of 44 in 337 s. Earlier `make ci` runs stopped at an eslint auto-fix, a mypy narrowing in a test, and once on coverage of `services.py` (88 %, more tests added). `make lint` green.
### Review
- ★ `phase-reviewer` agent (account A, same session not cleared; the agent starts without its history): PASS WITH FIXES. Fixed: 1 high (case.view users could not open the case page, so the suspend-for-case button was unreachable), medium (withdraw judged by status not money held after a partial refund; forward to court ignored a payment on its way), low (manual cancel guard, suspension checks the case, dead fixture, more tests, comment wording). Recorded as gaps: unregistered vehicles' fines outside zone revenue, re-billing after a refund, offences page editing.
### Gaps
- Fines of vehicles with no registration are not in zone revenue or arrears (the invoice cannot carry the application, ADR-X19); a reopened case after a refund has no payable invoice (re-billing: X4.1); a forwarded part-paid fine stays open; the offences page does not edit names, rule reference or description, has no VAT choice when adding and no delete of a scheduled fine (API has them, except naming fields are PATCH only); the old `ENFORCEMENT_DEFAULT_FINE` row may remain in `core_setting` (not read); `case.action_suspend` overlaps `registration.suspend_for_case` (X1.4); fine amounts are defaults, not from the Gazette (Police to confirm).
### Bugs
- Found and fixed: G5-1 to G5-4 and the review findings. Open: none known.
### Manual tests
- (1) As police admin, change the fine of one offence (from tomorrow, or today if the current version started earlier); file a case; check the invoice amount. (2) Pay it at the counter, reverse the payment, see the case FILED again. Result: pending.

## [X1.2] — 2026-12-01 — Garage integrity
### Added
- Final approval and issuance need the vehicle's garage to be APPROVED; officers see the garage and its status on the application.
- `VehicleGarage.ended_at` / `ended_reason`; `ward_overridden` on garages, charging points and parking areas; file purpose `GARAGE_PHOTO` with an access rule (staff with the garage permission, in their area); setting group "Garage" with permission `settings.dscc.garage` (128 permissions).
### Changed
- Pickers and the form accept only approved garages with a free place (the counter used to accept pending ones). `GARAGE_BLOCK_AT_CAPACITY` is on by default. Unknown new-garage keys are refused.
- Tests moved to the new rule: shared helpers approve the form's garage as DSCC would; the shared test garage is approved; the dev simulator approves it before the final approval; browser tests do the same (`approveGarage`); the permission count is 128.
### Fixed
- G4-1 capacity checked under a garage row lock. G4-2 places freed on reject, withdraw, cancel, expiry and registration cancel (restored by an overturned appeal). G4-3 the photo must be a real image upload; the purge deletes garages before files. G4-4 area and address line are kept. G4-5 an edit no longer loses a ward chosen by hand; the capacity setting has correct Bangla.
### Migrations
- `core 0012`, `core 0013` (setting group and default), `fleet 0019`, `geo 0007`; applied, reversed and applied again on the dev database.
### Checks
- 21 new garage tests (17 failed before the fixes). `make ci` green in 1004 s: backend 2267 passed / 4 skipped, coverage 94 %; frontend 652 passed (103 files); build green. `make e2e` 44 of 44 (run before a type-annotation-only fix in `transitions.py`). Two earlier `make ci` runs stopped at a blank line in `docs/DECISIONS.md` and at that type error. The purge was tested on the test database, not the dev data.
- Review: self-review (not a ★ sub-phase).
### Gaps
- No screen uploads a garage photo; the garage owner's access comes with X7. The final approver (`cro`) lacks `garage.manage`, so another officer approves a typed garage; the review screen has no approve button. A citizen who picks a garage by id still gets a non-neutral garage message. The edit form does not show that a ward was chosen by hand. Applications in progress with a pending garage now wait for its approval.
### Bugs
- Found and fixed: G4-1 to G4-5. Open: none found.
### Manual tests
- (1) Fill a garage to capacity at the counter; the next application cannot choose it. (2) Reject one application; the place is free again. (3) Edit a garage with a manual ward; the ward stays. Result: pending.

## [X1.1 review] — 2026-12-01 — Independent review of X1.1 (account A)
### Fixed
- **Correction:** `[X1.1]` said a drivers step without the `drivers` key keeps the saved drivers. It did **not**: the save step rebuilt the list as empty before the check ran, and the X1.1 test saved an empty list first so it could not notice. It does now, for online and counter drafts.
- Citizen chassis search needs the whole number and shows little; a chassis that cannot be picked, or a number held in the chassis master, answers neutrally; duplicate-number warnings and other vehicles' ids are removed from citizen responses.
- Portal driver change: every refusal that depends on a person is the same neutral one.
- At most two driver NIDs looked up per online step; `CITIZEN_NID_TRY_RATE` 20/hour (ADR-X17).
- The citizen profile and application-list calls had no throttle at all; the throttle settings now reach the containers through both Compose files.
- The wizard's zone "used" figure follows the same allowlist as the quota check; a test now fails if the submit-time ownership check is removed.
### Changed (tests moved to the new rule)
- `test_w81_extras.py::test_the_portal_never_takes_a_person_id_for_a_new_driver` expects the neutral refusal.
### Checks
- New regression tests failed before the fixes. `make lint` green; `make ci` green in 923 s: backend 2245 passed / 4 skipped, coverage 94 %; frontend 650 passed (103 files); build green. `make e2e` 44 of 44 in 330 s. The first `make ci` stopped at an extra blank line in `docs/DECISIONS.md` (fixed).
### Review
- Done by a `phase-reviewer` agent on account A. The calling session was not cleared first (it had built X1.1); the agent started without that history. Verdict: PASS WITH FIXES (3 high, 6 medium, all fixed; low ones in TODO.md).
### Manual tests
- As a citizen: type part of a chassis number (nothing shows), then the whole number; save the drivers step twice and check the drivers stay. Result: pending.

## [X1.1] — 2026-12-01 — Security holes S1–S3, per-NID counting, missing driver key, gender ★
### Fixed
- **S1:** a citizen's Form-1 step no longer reveals another person: a known NID or any person other than the citizen's own gets one neutral refusal `CITIZEN_NEUTRAL_REFUSAL` (DSCC settings `CITIZEN_NEUTRAL_REFUSAL_TEXT_BN/EN`); staff steps unchanged.
- **S2:** citizens cannot attach an existing vehicle; at submit an existing vehicle must be the application owner's (`VEHICLE_NOT_OWNERS` for staff, neutral for citizens), also checked on the counter vehicle step.
- **S3:** a manufacturer's own model starts `PENDING`, needs a valid licence and the allowed seats, and is approved or rejected by `model.review` (Chassis review → Models, `/fleet/model-review/`); `fleet 0018`.
- **Counting:** only NEW and REGULARISE count toward the per-NID limit and the zone quota (allowlist `LIMIT_COUNTED_TYPES`); thread test: two parallel submits at limit − 1 under BLOCK, one passes.
- A drivers step without the `drivers` key keeps the saved drivers; submit no longer fails without it.
- The citizen driver form chooses gender from the master list (no preset `MALE`); model status labelled in the masters table and the manufacturer portal.
### Added
- API throttles (ADR-X16): `API_RATE_USER` 600/min, `API_RATE_ANON` 60/min, `CITIZEN_STEP_RATE` 60/min; health, public zones and the mock checkout exempt. Permission `model.review` (127 permissions; verification officer, CRO, DSCC admin). Two DSCC citizen settings.
### Changed (tests moved to the new rule)
- `fleet/tests/test_manufacturer_portal.py`: models a manufacturer adds are approved by DSCC (`approved_model` helper) before chassis use them, because S3 makes portal models PENDING. Count test 126 → 127.
### Checks
- `make migrate`: `fleet 0018` applied, reversed and applied again; dev DB seeded (`seed_permissions`, `seed_roles --add-missing`, `seed_settings`). `make ci` green in 923 s: backend 2227 passed / 4 skipped, coverage 94 %; frontend 648 passed (102 files); build green. `make e2e` 44 of 44 in 331 s.
- Also fixed: `test_w81.py` gave its driver a fixed NID that `fake_nid` can also hand out (failed once in a full parallel run).
### Review
- `phase-reviewer` (★, in this session): PASS WITH FIXES. Fixed: formatting, staff vehicle check and its tests, default throttles on public views, model status labels, seat re-check at approval, pending model reported as not found, quota allowlist, missing key on counter drafts, docstring, UUID lookup, stronger tests. Follow-ups: see TODO.md. **A review in a fresh session (ADR-X14) is still required before X1.2.**
### Known gaps
- The citizen vehicle step still tells a citizen about duplicate chassis/motor numbers and the chassis master (X2.2 builds the silent chassis lookup). A portal driver-change NID refusal is not neutral yet.
### Manual tests
- As a citizen, type a demo owner's NID as a new driver: only the neutral message. As a manufacturer, add a model: PENDING; approve it as DSCC. `docs/SECURITY.md` lists S1–S3 as fixed. Result: pending.

## [Tooling] — 2026-12-01 — Faster checking (ADR-X15)
### Changed
- `AGENTS.md` §10a: which checks to run (documents only, reuse, once, e2e only when needed); `/subphase`, `/audit-phase`, `/phase-done`, `CLAUDE.md`, the playbook point to it.
### Fixed
- No daily e-mail cap with `EMAIL_MODE=mailpit`; browser sign-up steps fail at once on a 429. Checks: `make ci` green in 942 s (backend 2198 passed / 4 skipped, coverage 94 %, frontend 647); `make e2e` 44 of 44 in 340 s.

## [Tooling] — 2026-11-30 — Eight test workers; one account
### Changed
- `PYTEST_WORKERS` defaults to `logical` (8 workers on this laptop, was 4): backend tests 781 s against 885–919 s, same results (ADR-X13).
- All phases run on account A; reviews and audits stay required (ADR-X14).

## [Phase X0 complete] — 2026-11-30 — Housekeeping and shared memory
### Delivered
- One branch `master` (tag `pre-X`); shared memory for two accounts (`CONTEXT_CLAUDE.md`, `/handoff`, `/catchup`); X-aware commands; short trackers; Revision X rules and ADR-X01…X10, X12; old prompts removed.
### Exit check (`X_PLAYBOOK.md` Part D)
- Only `master` locally and on GitHub, `pre-X` pushed: pass. Old prompts removed with reasons, AGENTS rules: pass. `make ci` green (on `5b4f5c4`), trackers and system map: pass. Tag `phase-X0`: this commit.
- `CONTEXT_CLAUDE.md`, `/handoff`, `/catchup` work from both accounts: **pending** (`/handoff` has run; `/catchup` not tested; the human chose to close).
### Gaps
- The code still masks (X2.1). `make e2e` last 43 of 44 (daily e-mail cap, which also counts Mailpit mail); rerun pending in the X0 audit. `stash@{0}` is local only, with three changes no X prompt covers.
### Bugs
- Fixed: committed coverage temp files; force-push forms auto-allowed; outdated and false statements; items lost from `TODO.md`; commands that would have reintroduced masking. Open: the e-mail cap in Mailpit mode.
### Manual tests
- Pending: X0.1, X0.2 (`/catchup` and `DSCC_AGENT_ACCOUNT` in both accounts), X0.3.

## [Audit X0] — 2026-11-30 — Phase X0 audit
### Fixed
- Commands and review agents that would have reported unmasked data as a fault; agents no longer run tests; reviews can read commits.
- `.claude/settings.json`: only the exact `git push origin master` and `git push origin --tags` are auto-allowed.
- False statements in living documents (reveal reason, full-NID search, public verify page, mock NID, branch, GitHub Actions, removed prompts).
- `TODO.md`: items lost when it was shortened are back; the stash record now lists a third change.
### Added
- Checks: `make ci` green on the fixes; `make e2e` 44 of 44 on 2026-12-01 (the baseline failure was the daily e-mail cap).
- ADR-X12 (the human): no masking anywhere, with no exception; X2.1 prompt and `REVISION_X.md` updated. `docs/reports/audit-phase-X0.md`.
### Database
- No migrations; no application code changed. Masking leaves the code in X2.1.
### Known gaps
- The daily e-mail cap also counts Mailpit mail (follow-up). Manual tests of X0.1–X0.3 pending.

## [X0.3] — 2026-11-30 — Revision X rules in AGENTS and docs, old prompts removed
### Added
- ADR-X01…X10. `AGENTS.md` hard rules 19–23.
### Changed
- `AGENTS.md`: rules 2 and 17 (no masking for staff; secrets hidden), `REVISION_X.md` wins, Revision X is current. Masking in the code stays until X2.1.
- `docs/prompts/README.md` rewritten; Revision X notes in `REVISION_W.md` (both copies), `REVISION_R.md`, `WORKPLAN.md`; links updated (paths only in `.claude/`).
- Statements about today's masking marked _(until X2.1)_ in DATABASE, MANUALS, API, BUSINESS_RULES, SECURITY, UI_GUIDE, RBAC, PROJECT_STRUCTURE.
### Removed
- 64 prompts: all P (41) and R (17), W9.1, W9.2, W10.1, W10.2, W12.1, W12.2 (git tag `pre-X`). `HOW_TO_USE.md` and `CLAUDE_CODE_PLAYBOOK.md` moved to `docs/archive/`.
### Fixed
- `SECURITY.md` and `BUSINESS_RULES.md` said the mock NID portal accepts only NIDs starting with 999; it accepts any 10, 13 or 17 digits.
### Database
- No migrations; no application code changed.
### Checks
- `make migrate`: nothing to apply. `make ci` (includes the backend and frontend tests and lint): all gates passed in 1072 s; backend 2195 passed, 4 skipped, coverage 94 %; frontend 647 passed (102 files); build green. `make e2e` not run. After the run only this result text was added to CHANGELOG and STATUS.
### Known gaps
- The code still masks (X2.1). History keeps its old wording and file names. Three Python docstrings name removed prompts (follow-up).
### Manual tests
- Read the `AGENTS.md` hard rules; `ls docs/prompts`. Result: pending.

## [X0.2] — 2026-11-30 — Shared memory for two Claude accounts, X-aware commands, shorter trackers
### Added
- `CONTEXT_CLAUDE.md` (system map and handoff log), `/handoff`, `/catchup`; exact copies `docs/archive/TODO-before-X.md` and `STATUS-before-X.md`; ADR-X-001.
### Changed
- `/subphase`, `/where`, `/phase-done`, `/audit-phase` and both agents handle X IDs; the older ID handling stays. `CLAUDE.md` read order; `AGENTS.md` §10b (two accounts, handoff).
- `TODO.md` 1539 → 271 lines (the X checklist and open items); `STATUS.md` 199 → 71 lines.
- `/resume` renamed to `/catchup` in `README_X.md`, `REVISION_X.md`, the playbook and the X0.2 prompt.
### Fixed
- `.claude/settings.json`: the allow rule for `git push origin master` also matched its `--force` forms; they are now denied. `git pull --ff-only` is allowed.
### Database
- No migrations; no application code changed.
### Known gaps
- The new commands still have to be tried in both accounts. `subphase-auditor` still says it may run tests (follow-up).
### Manual tests
- `/catchup` in the other account names X0.3 and the last commit; `echo $DSCC_AGENT_ACCOUNT` prints A and B. Result: pending.

## [X0.1] — 2026-11-30 — Merge kilocode into master and clean the repository
### Added
- The Revision X pack (`README_X.md`, `docs/REVISION_X.md`, `docs/prompts/X*.md`) and the two discovery reports. Tag `pre-X`.
### Changed
- `master` fast-forwarded by 42 commits and pushed; `kilocode` deleted locally and on GitHub. No history was rewritten.
### Removed
- The untracked `docs.zip` (with the human's approval: 116 of 123 files identical to the repository, 5 differed by one blank line, 2 were drafts with unfilled placeholders).
- Three temporary `backend/.coverage.*` files. They were committed and pushed in `89d7caa` ("Starting X") while `make ci` was running; that commit stays in history.
### Fixed
- `.gitignore` now ignores `.coverage.*`.
- This laptop only: the git hook and `.tools/` pointed at the old folder `dscc-erickshaw-kilocode`; rebuilt with `make setup-dev`.
### Checks
- `make ci` on `18c2874`: all gates passed in 1108 s; backend 2195 passed, 4 skipped, coverage 94 %; frontend 647 passed (102 files); build green. After it, only the three temporary files and one `.gitignore` line changed; it was not run again. `make e2e` was not run.
### Known gaps
- `stash@{0}` is kept: it was not fully redone (see `TODO.md`, X0.1).
### Manual tests
- Check `master` and tag `pre-X` on GitHub; run `make up` and open both portals. Result: pending.

## [Docs] — 2026-11-30 — Documentation brought up to date through W8
### Changed
- `docs/reports/SYSTEM_INVENTORY.md` refreshed (summary, a new section on manufacturers, garages and charging stations and driver licences, build status, counts, quality, gaps, recommendations; sections not surveyed again are named in its header).
- `README.md`, `ABOUT.md`, `STATUS.md`, `TODO.md`, `DATABASE.md`, `AGENTS.md` (live position), `CLAUDE.md` (full-speed note), `MANUALS.md`, `DEPLOY.md` (§13, upgrade to the W8 code and a warning), and in `docs/`: API, BUSINESS_RULES, ARCHITECTURE, RBAC, WORKPLAN, TESTING, PROJECT_STRUCTURE, UI_GUIDE, GLOSSARY.
- Not changed on purpose: dated audit reports, prompt files, agent command files. Decisions of the day are ADR-W-034 to ADR-W-038 in `docs/DECISIONS.md`.
### Fixed (documents that said more than the code does)
- `DATABASE.md`: the driver-licence table name and columns; there is **no** licence fee type; there is no garage approval-number column.
- The inventory's earlier "EXISTS" for garage and charging-point management is now PARTIAL.
- `ABOUT.md` and `MANUALS.md` listed built features as planned.

## [Audit W8.2] — 2026-11-30 — Renewals and registration actions (docs/reports/audit-phase-W8.md)
This corrects the `[W8.2]` entry below, which said no bug was known.
### Fixed
- An owner who renewed fitness on time could be marked overdue and blocked from renewing for months: the year counted only a certificate issued within 60 days before the anniversary (the human's rule now: valid on the year's first day, or issued during the year).
- An invoice could be cancelled while its payment was on the way; the money then could not be refunded.
- Finance could cancel a renewal invoice and leave the year unpayable; a cancelled registration could get a new live QR.
- Two job runs could bill a year twice, and a run beside an officer could overwrite a waiver or a moved invoice.
- Renewal notices went to the current owner for a bill only the former one could pay, and paid years were reminded; a debt left the officer dues when the registration ended; one failing end-of-life warning stopped the rest; in-app and cancellation notices gave no reason; opening a year was not audited; police saw DSCC invoice numbers on renewal years.
### Changed
- A racing browser test (`fleet.spec.ts`) now checks the rule of ADR-R-004: a viewer who may see the full NID gets it without a prompt, and after "Hide" only the mask is left. It expected the mask at once and passed only when it looked before the number arrived (it failed in this audit's first browser run).
- Weak tests replaced: a search of the source text, a two-approval test that approved nothing, a window test on a hand-made certificate (its rule is gone).
### Gaps
- Waiting for DSCC: the end of the economic life also waives overdue years and cancels their unpaid invoices.
- Follow-ups: `CycleTimeline` shows 12 years from a fixed number; a possible lock-order deadlock between payment and waiver (suspected, not reproduced); the earlier-seeded notification texts do not change.
- Cancellation can still be completed by one admin (the human's decision).

## [Audit W8.1] — 2026-11-30 — Services after registration (docs/reports/audit-phase-W8.md, ADR-W-038)
### Fixed
- A request pending across a transfer could be applied to the **new** owner; it is now refused at approval and unpaid ones are withdrawn.
- A request whose fee payment was reversed could still be approved.
- A transfer never reached an end, and one that failed after approval was stuck: both are checked before approval and end when applied (a cancellation too).
- Cancelling a registration left its unpaid requests and their bills open.
- Starting a transfer or cancellation, re-issuing a QR, regenerating documents and a counter fitness renewal were scoped by the vehicles page, not by their own permission.
- A new owner could have no owner profile; the driver profile showed no request numbers; a service request could ask the chassis question or offer a Form-1; the portal's refusal of a transfer told about the buyer; an unpaid request showed as "Draft" on its portal page; the re-pricing of the transfer fee was not audited.
### Changed
- `officer` may create counter requests and `data_entry_operator` opens vehicle pages (the human's decision; existing databases: `seed_roles --add-missing`).
- A change of the owner's name needs a proof document, marked verified by the officer (the human's decision).
- Tests that encoded the old rules were moved: a transfer ends `COLLECTED`; name changes in tests carry a proof; the role-copy tests add `page.approvals`. Three weak tests were made real (one could never fail).
### Gaps
- Not fixed, in `TODO.md`: the design of a portal transfer (the seller cannot see or withdraw it; the buyer is billed); the same data editable without a fee; `OWNER_INFO_CHANGE` still priced; a ward move uses today's number format; lock order in a driver change; an inactive service fee files free without a flag.
- Nothing was looked at in a browser.

## [W8.2] — 2026-11-30 — Renewals and registration actions, checked against the prompt (ADR-W-037)
### Added
- The owner profile lists the owner's renewal request numbers (`REN-…`) with the vehicle, the year and its state (`renewals[]` in the owner summary; only vehicles the officer may see, no money).
- The exact-field test of the owner profile (`test_profiles_api.py`) now expects `renewals`; it still requires the exact list.
- Tests for the 4,000 + VAT renewal, for "overdue never suspends", for who may start a cancellation and that starting one cancels nothing, for the renewal window and for the owner profile.
### Changed
- A new fitness certificate counts for a renewal year when issued inside the renewal window of the rules (`RENEWAL_REMINDER_DAYS`, largest value). The code had a fixed 60 days.
### Docs
- `docs/API.md`, `docs/BUSINESS_RULES.md`, `docs/DECISIONS.md` (ADR-W-037: a manual cancellation keeps its two approvals), `ABOUT.md` (renewal settings; it wrongly said renewal invoices carry print fees).
### Bugs
- **Fixed:** the fixed 60-day window; the owner profile showed no renewal numbers; the `ABOUT.md` print-fee line.
- **Open:** none known in W8.2.
### Known gaps
- The one-year simulation ran inside a transaction that was rolled back, so it left no data in the development database.
- No browser test of renewals; the owner profile list was not looked at in a browser. It shows at most 50 years.
- The end-of-life warnings (90 and 30 days) are still fixed in `compliance/jobs.py`.
- A database seeded earlier keeps its old `registration.suspended` message (no reason in it, and Bangla "বিলম্বিত" where "স্থগিত" is meant). `seed_templates --reset` restores **all** templates, edited ones too.
### Manual tests
- Move a year ahead and pay a renewal: _pending (human)_. Paying alone leaves the year open; it is compliant only with a new fitness certificate as well.

## [FX2] — 2026-11-30 — Browser tests green (44 of 44)
### Changed
- The booking helper now fails at once, naming the status, when set-password is refused (it used to wait out the 5-minute test limit).
- `appeals`, `approvals`, `billing` and `fitness` follow the current flow (separate invoices, fitness fee before booking, verification then CRO); the R1.3 area correction is done on the screen again.
- `frontend/e2e/README.md`: the suite needs the police setting `COUNTERSIGN_SAME_OFFICER_ALLOWED` on in the **development** database (one test officer inspects and countersigns; the human's choice). The two-officer rule stays tested by the backend.
### Bugs fixed
- A failed inspection offered a re-inspection button that always failed; the page now says why (`reinspection_block`), and with re-inspection off the server no longer asks for a booking that would be refused too.
- "Correct area" was offered when the server would refuse it; it follows `can_correct_area`.
### Known gaps
- The browser `fitness` test checks that a re-inspection is refused; a successful one is covered by the backend only (it is off by default and the test officer cannot change police settings).
- The specs still run one at a time (shared officer, mailbox and development database).

## [tooling] — 2026-11-30 — Test runs use the whole machine in every session (ADR-W-036 amendment)
### Changed
- `make ci`, `make test-be`, `make test-fe` and `make e2e` hold the CPU's performance mode while they run, when on mains power (`infra/scripts/full-speed.sh`; `FULL_SPEED=0` turns it off). Your previous power mode comes back afterwards.
- `make lint` runs the backend and frontend checks side by side.
- `AGENTS.md` §10a tells every session to run tests this way.
- Measured: the frontend tests took 60 s at full speed and 71 s in `balanced` mode. Side-by-side lint saved little (50 s → 48 s); more vitest workers saved nothing (59 s both ways), so that was not added.
### Known gaps
- The browser tests still run one at a time: they share one test officer, one mailbox and the development database.

## [tooling] — 2026-11-30 — Faster test runs (ADR-W-036)
### Changed
- Backend tests run in parallel on every CPU thread (`pytest-xdist` 3.8.0, development only); `PYTEST_WORKERS=0` runs them one at a time. The backend image has `libharfbuzz-subset0`. Rebuild it: `docker compose build backend`.
- First full run: 16 minutes instead of 64 (same dev laptop; the faster run also had `performance` power mode).

## [W8.1] — 2026-11-30 — Services after registration, completed against the prompt (ADR-W-035)
### Added
- Owners ask for owner-data, battery and driver changes in the portal; the officer sees the old and requested values on the review page; unpaid requests can be withdrawn; type names in both languages.
- A ward change re-formats the plate number with the same serial and keeps the old one; `SERVICE_DOCS_FREE` is applied; owner and driver changes issue a new Blue Book; driver profiles list driver-change requests.
### Changed
- **A transfer is charged 500 + VAT and needs only DSCC verification** (was: no fee, verification officer and CRO). `test_requests.py` follows the new chain; tests that used `TRANSFER` as the example of a pending fee use another pending fee.
### Fixed
- A submitted unpaid request was hidden from its creator by an earlier change today; an address with a new area kept the old ward; the portal would have shown the name behind a typed NID.
- Any new migration in six apps broke existing databases (`enforcement 0001/0002` depended on `__latest__`; fixed with the human's approval, no table or data change).
### Database (migrations: fleet/0017_registration_number_history; dependency lines of enforcement/0001, 0002)
### Upgrade
- Run `migrate`, `seed_fees` (prices the untouched TRANSFER fee), `seed_policies` (new transfer chain), `seed_templates`.
### Known gaps
- See TODO.md W8.1: who pays a transfer started online, other vehicles after a ward move, no e2e spec, not checked in a browser.
- **Tests:** `make ci` green: backend 2156 passed / 4 skipped, coverage 93.60 %, frontend 643 passed, build green. e2e not yet run.
- **Manual tests:** pending.

## [FX3, report builder] — 2026-11-30 — Exports that are right (W11.1)
### Fixed
- The PDF's headings followed another column order than its cells; its header text was corrupt Bangla.
- Owners, cases, accidents, chassis and invoice reports could list a record more than once and inflate totals; seat capacities were added up; the vehicle ward showed an id.
- Filters were silently ignored (now applied, or refused); a bad id answered 500; "today" was the default and hid dues and stock reports; editing lost the capacity filter.
- An export expired after 5 minutes; the "export ready" link led nowhere; a retried export showed FAILED then READY and stored the exception text; several error codes had no message (500).
- Scope: the revenue report used the dashboard's scope; the paper-forms report was open to other organisations; vehicle arrears showed the Police DSCC's money; downloads were not audited.
### Changed
- New defaults: period "all dates"; exports kept 24 hours, their files then removed daily; limits 1,000 preview rows and 20,000 export rows. Case and accident reports use the same scope as the lists. `reports.test.tsx` expects the new default period.
### Added
- Zone and ward lists in the report builder (instead of typed ids); a notice when a preview is cut.
### Known gaps
- Not checked in a browser.
- **Tests:** `apps/reports` 84 passed; report screens 4 passed. `make ci` not run.
- **Manual tests:** PDF and XLSX export in the browser. Result: _pending_

## [FX3, renewals and suspension] — 2026-11-30 — Reinstate, open invoices, REN numbers (ADR-W-034)
### Added
- `POST /fleet/registrations/{id}/reinstate/` and `GET …/history/`; the event `registration.reinstated`.
- Vehicle page: suspend and reinstate with a reason, the status history, the renewal request numbers; officer dialog for owner-data, battery and driver changes.
- A `REN-` number for each renewal year.
### Fixed
- Cancellation and end of life left renewal invoices payable; a transfer left the coming year's invoice with the old owner.
- The zone's officers heard nothing of a suspension or cancellation; the suspension message had no reason. Suspension is audited as `SUSPEND`.
- One failing record stopped a nightly compliance job; two runs could send the same renewal reminder.
- The profile's application list hid unpaid requests.
### Database (migrations: compliance/0006_cycle_request_no)
### Known gaps
- Renewal years opened earlier have no number. Stored notification templates keep their old text and audiences. Not checked in a browser.
- **Tests:** compliance, notify, fleet, requests: 272 passed; w82: 21 passed; registration, finance, profiles screens: 69 passed (then 13 registration tests with the new dialog). `make ci` not run.

## [FX3, service requests] — 2026-11-30 — Services after registration work through the API
### Fixed
- A request with files answered 500; `files` is now `{document_key: file_id}` (the caller's own application-document upload).
- Adding a new driver failed after payment (assigned before the driver profile existed). Driver, age, shift, "is this driver assigned" and the battery values are now checked before a fee is charged.
- A battery change dropped capacity, voltage and brand and wrote no history without a serial number; it now goes through `replace_battery`.
- An unpaid request could be filed twice (also transfer, duplicate and cancel requests); it showed as an editable draft ("Continue", "buy the form", editable basic details) and was missing from the application list.
- Owner data changes skip no check any more (type, length, Bangla fields, address).
### Changed
- New request numbers: `FTR-` (fitness renewal), `OWC-` (owner data), `DRC-` (driver change). `FIT-`, `OWN-`, `DRV-` stay the certificate and profile series (D4). Old numbers are unchanged. `test_w81.py` and `test_w63.py` assert the new prefixes.
- `test_w81.py` used the battery type `LFP`, which does not exist (`LIFEPO4`), and added a driver to a shift that was taken; both are now refused, so the tests use a real type and free the shift. Its test NID starts with 999.
### Known gaps
- No officer or citizen screen for these requests (FX3 G6-1), so no officer button to withdraw an unpaid one.
- **Tests:** `test_w81.py` 25 passed; workflow, fleet, citizen, compliance 747 passed (before the last two small fixes, whose test is among the 25). `make ci` not run.

## [FX3, screens 1] — 2026-11-30 — Enforcement case page; two small screen fixes
### Added
- Case page `/enforcement/:id`: offence, fine invoice, evidence (open, add), settle, send to court, withdraw, and suspend the registration (only with `registration.suspend`).
### Fixed
- The case list had an empty offence column and a row that opened "page not found".
- Editing a saved report lost its passenger-capacity filter.
- The fees page did not list the owner-data, vehicle and driver change fees.
### Known gaps
- Filing a case and recording accidents still have no screen. Not checked in a browser.
- **Tests:** vitest for enforcement (4), reports and settings (58), citizen (33) passed; typecheck and eslint clean.

## [FX3, notifications] — 2026-11-30 — Accident and case messages; who is fined
### Fixed
- Accident and enforcement-case events built no message (their builder needed an application). DSCC (the zone's officers and CROs) now hears of accidents, besides the owner; a fine paid also announces the settlement.
- After a transfer the owner at issue was fined, and accidents followed the old owner. The current owner is fined; an accident stores that day's owner.
- An accident needs a vehicle, driver or owner and a date not in the future; officer names no longer fall back to the email address.
- Bangla: "case settled" read as "imprisoned", "suspended" as "delayed"; one misspelling. Suspending an inactive registration answered "unexpected server error".
- The case "cancel registration" link pointed at no route and is removed (cancelling is a CANCEL request).
### Known gaps
- Existing databases keep the old Bangla in stored templates (admins may have edited them): correct them in Settings → Notifications, or `seed_templates --reset`, which overwrites all edits. Accidents recorded before this change have no stored owner.
- **Tests:** notify, enforcement, reports, fleet, person, w82: 373 passed. `make ci` not run.
- **Manual tests:** record an accident, check the DSCC officer's notification. Result: _pending_

## [FX3-SEC, rest + W9.2 backend] — 2026-11-30 — Scope on writes; the driver licence flow works
### Fixed
- Suspend and service requests were scoped by the vehicles page, not by the permission that allows them. A garage could be created in, or moved into, another zone.
- **No driver licence was ever issued:** approval now issues it (record, PDF, `COLLECTED`).
- Licence requirements trusted the caller (NID verified, training, BRTA licence) and any file id; they now read the records and accept only the caller's own person-document upload or the person's own documents.
- The apply API answered 500 with a file id or date; a misspelt required item broke every application (the setting now refuses it); expiry used `min(day, 28)`; the SLA used a setting that does not exist; two applications could be filed at once; no driver age check; a licence or after-registration service counted against the per-NID vehicle limit.
- The licence PDF had corrupted text; Bangla dates were empty. The duplicated service branch in `complete_application` is gone (FX4-1).
### Changed
- `POST /person/drivers/{id}/apply-licence/` takes only the three upload ids.
- `test_apply_succeeds_when_required_items_present` uploads a real file: a random id satisfying a requirement was the hole.
### Known gaps
- The rewritten Bangla wording of the licence needs a human check. Zone-scoped officers still cannot see licence requests (they have no zone); the licence screens, licence history on profiles, the 0-fee type and the `DRIVER_CARD` type/labels decision are open (FX3-W9.2).
- **Tests:** workflow, person, core, notify, police, citizen: 1011 passed; geo 227 with w81/w82 passed. `make ci` not run.
- **Manual tests:** apply for and approve a licence on localhost, read the PDF. Result: _pending_

## [FX3-SEC, part] — 2026-11-30 — Security and money fixes from the W8.1–W11.1 check
### Fixed
- **Critical:** `POST /enforcement/fines/pay/` could mark any invoice paid. Removed; fines are recorded through the finance payment services.
- **Critical:** cases, evidence and accidents were not scoped by police division or zone; filing accepted any division.
- Evidence accepted any file id and the same file twice; now only the officer's own `EVIDENCE` upload, audited, with the case row locked. Officers who may manage a case can open its evidence.
- Retry keys were shared between users, not tied to the body, not claimed before the work and never expired.
- Report export files could be downloaded through the generic file route without the expiry or requester check.
- Typed text could run as a formula in XLSX and CSV exports; an id value no longer crashes the XLSX export.
- Police users saw DSCC invoices in profile dues (ADR-W-018).
### Changed
- `test_evidence_immutability` now attaches an `EVIDENCE` file uploaded by the officer: the old rule (any file) was the hole. The unused `enforcement/permissions.py` is removed.
### Known gaps
- Report item 7 (licence requirement bypass; scope of garage writes, service requests and suspend) is still open, as are the rest of the check's findings.
- **Tests:** affected apps 1208 passed, 4 skipped (before the last 8 tests, which pass). `make ci` not run.
- **Manual tests:** none new.

## [FX2, part] — 2026-11-30 — Citizens can sign in (D8, ADR-W-033)
### Fixed
- Citizens were asked to set up an authenticator app after their password. The TOTP step now also skips logins with the new realm role `citizen`; sign-up and counter accounts give it (an account that cannot be marked is not kept). Staff are still asked.
- Mobile-number citizens were stopped on "Update Account Information": the Keycloak user profile no longer requires an email.
- A counter account never adopts a leftover login that has, or is waiting for, a staff sign-in; the four admin seed commands remove the `citizen` role from a login they turn into staff.
### Changed
- `configure.sh` updates a running realm (profile, role, TOTP condition) and fails if the result differs. New command `mark_citizen_logins` for existing accounts (DEPLOY.md §12).
- `test_seed_dev_users`: the old rule "only `mfa-exempt-e2e` is ever assigned" is replaced: only the e2e officer holds it, and only citizen logins hold `citizen` (ADR-W-033).
- `citizen-apply.spec.ts`: Bangla-only names (W5.3).
### Known gaps
- A citizen who already finished the forced authenticator setup keeps being asked for the code (2 skipped logins on the dev database, cause not checked).
- `SignupIPThrottle` (60 requests an hour per address, fixed in code) is reached when the citizen e2e specs are rerun several times within an hour. Unchanged.
- **Manual tests:** sign in as a citizen made at the counter (set-password link, then password only). Result: _pending_

## [FX2, part] — 2026-11-30 — Counter application e2e specs
### Changed
- `e2e/applications.spec.ts` follows rules that changed after it was written: Bangla-only Bangla fields (W5.3); submit ends in `FITNESS_FEE_DUE` and the counter receipt is its own document row (W5.x). R1.3: no officer task is open right after submit (W5.1), so the spec now expects the area correction to be refused (403) there; the successful correction stays covered by `test_registration_area.py`, and the screen step returns with the new flow helper.
### Known gaps
- **Bug, open (FX2-3a, D8):** citizens cannot sign in: Keycloak demands authenticator-app setup after the password. The D7 code limit works.
- **Bug, open:** the application page shows "correct area" even when no officer task is open, and the API then refuses it.
- **Tests:** `applications` 2 passed; the citizen specs 4 failed, 1 passed (FX2-3a). Full `make e2e` and `make ci` not run.
- **Manual tests:** none new.

## [FX2] — 2026-11-30 — e2e fixes (in progress: 5 of 16 failing specs fixed)

### Fixed
- **Payment:** the pay request (officer and citizen) accepted only BKASH, NAGAD, ROCKET and SSLCOMMERZ, so EkPay, Janata, Dhaka, BRAC, MTB, Community, Shimanto and DBBL Nexus could not be used (since W3.1). It now accepts every online channel except MOCK; the view still decides which are offered. API types regenerated.

### Tests
- Specs moved to current rules: citizen sign-in has a password (W2.1), Bangla fields refuse Latin letters (W5.3, `banglaTag`), the designated super administrator has its own refusal (ADR-W-025; the last-administrator rule itself is unchanged). `channels` now prints the server's answer when a payment is refused. New backend test for the channel choices.

### Changed (decision D7)
- New `OTP_MAX_PER_IP_PER_HOUR`: one-time codes per client address per hour, 5 as before. Only `config/settings/dev.py` reads it from the environment; production is fixed at 5. The limit per contact and the resend wait are unchanged. Tests added (54 citizen-account tests green, lint clean).

### Gaps
- The local `.env` line (`OTP_MAX_PER_IP_PER_HOUR=200`) is not set yet: the human adds it.
- 11 specs still red: old approval chain (4), counter wizard (2), one-time-code hourly limit (5, decision D7). `make e2e` has not been run as a whole after these fixes. `make ci` was not re-run after this change (lint and 96 payment and citizen tests green).

## [FX1] — 2026-11-30 — `make ci` fixes after the system inventory

### Fixed
- **Person API returned HTTP 500** for every person who is not a driver (create, edit, lookup, verify NID), since W10.2. The counts now filter on the driver profile only when there is one; filtering on `None` would also have credited driverless cases to that person.
- **Vehicle profile always showed 0 violations and 0 accidents** (the serializer had `default=0` and nothing filled it). The counting now lives in `enforcement/selectors.py`, shared by the person, vehicle and profile payloads.
- `purge_demo_data` failed on `person_driver_licence`; it now also removes enforcement cases, evidence, accidents and report export files (offence types and saved report definitions stay).
- **Nobody could apply for a driver licence:** `driver.apply_licence` was not registered. Added, granted to `officer` and `data_entry_operator` (and the administrators).
- `registration.service_done` was emitted but not in the notification catalogue; added with bn/en names and a default rule (applicant: e-mail + in-app).
- `apps/enforcement/__init__.py` added.

### Tests (each change moves a test to the current rule; none is loosened)
- Permissions 124 → 126 (`report.export` rule set of W11.1 and the new `driver.apply_licence`); fee codes 16 → 17 (W10.1 added `FINE`); the frozen vehicle-profile keys gain `violation_count`, `accident_count` (W10.2). The two "thirteen codes" tests were renamed.
- Migration reverse test: runs deferred constraint checks immediately, as separate real migrations would (checked on a scratch database: the migrations themselves reverse correctly, so no committed migration was edited).
- Age-limit test: its birthday helper failed on the 29th–31st of a month; fixed, with month-end and leap-day cases.
- Enforcement tests seed the offence types when missing: a flushing test plus `--reuse-db` left the next run without the rows migration 0002 seeds.
- New: counts for an owner-only person ignore driverless rows.

### Database
No migration. Dev database: `seed_permissions`, `seed_roles --add-missing`, `seed_templates` run.

### Checks
`make ci` green: backend 2041 passed, 4 skipped, coverage 92.76 %; frontend 628 passed; lint, hygiene, migration check and build green. e2e is FX2.

### Gaps / manual tests
See TODO.md, FX1.

## [W8.2] — 2026-11-27 — Yearly renewal fee, dues on profiles, suspend/cancel
**Added:** `apps/fleet/registration_services.py` (`suspend_registration`: sets ACTIVE → SUSPENDED with reason, appends `RegistrationStatusHistory`, audits, keeps QR tokens and driver assignments — reversible unlike cancellation, emits `registration.suspended` event); `workflow/registration_views.py` (`POST /api/v1/fleet/registrations/{id}/suspend/`, gated on `registration.suspend`, returns the updated registration); `apps/notify/event_names.py` + `apps/notify/catalogue.py` + `apps/notify/defaults.py` (`registration.suspended` event, bn/en); `workflow/tests/test_w82.py` (10 tests: suspend service, suspend API, permission refusal, non-active refusal, empty-reason refusal, suspension notification event, cycle 1 has no renewal invoice, cycle 2 renewal invoice amounts).
**Changed:** none.
**Database:** none (no new models or columns; reuses `Registration.status`, `RegistrationStatusHistory`, `VehicleStatus.SUSPENDED`).
**Docs:** TODO.md (W8.2 ticked with gaps/bugs/manual tests), CHANGELOG (this entry), STATUS.md.
**Checks:** ruff check/format + mypy clean on changed files; `apps/workflow/tests/test_w82.py` 10 passed. Notify completeness test has a pre-existing `registration.service_done` gap (not caused by this sub-phase).
**Gaps:** renewal request number not linked to cycles (ApplicationKind.RENEWAL_FEE exists but no REN- application is created when a cycle renewal invoice opens); notify completeness test has pre-existing `registration.service_done` gap.
**Bugs:** none open.
**Manual tests:** time-travel a year and pay a renewal. Result: pending.

## [W9.1] — 2026-11-27 — Garage management (admin)
**Added:** `apps/geo/models.py` (`Garage.occupied_count()` counts vehicles with a current primary garage link whose period contains today; `Garage.over_capacity` warns when capacity is reached); `Garage.photo_file` FK to `core.File`; `apps/geo/serializers.py` (`GarageSerializer` gains read-only `occupied_count`, `over_capacity`, `photo_file_id`; `GarageWriteSerializer` accepts `photo_file_id`); `apps/geo/selectors.py` (`garages_geojson` now includes `occupied_count` and `over_capacity` in map properties); `apps/geo/place_services.py` (`photo_file_id` added to garage FIELDS); `apps/core/settings_registry.py` (`GARAGE_BLOCK_AT_CAPACITY` BOOL default False); `apps/core/messages.py` (`GARAGE_AT_CAPACITY`); `apps/fleet/services.py` (`assign_garage` blocks when garage is at capacity if setting is on); `apps/geo/tests/test_occupancy.py` (5 tests).
**Changed:** none.
**Database:** `person 0008_w92_driver_licence`, `geo 0006_w92_garage_photo`.
**Docs:** TODO.md (W9.1 ticked with gaps/bugs/manual tests), CHANGELOG (this entry), STATUS.md.
**Checks:** ruff check/format clean on changed files; `apps/geo/tests/test_occupancy.py` 5 passed; existing `apps/geo/tests/test_places.py` + `test_addresses.py` 28 passed (no regressions).
**Gaps:** _(corrected in X1.5; this line said "none")_ no screen uploads a garage photo (open, X7); no screen shows occupancy or the approval number (open, G4-6, G6-3, X7). The capacity race, unfreed places, unchecked photo id and dropped fields were fixed in X1.2.
**Bugs:** none open.
**Manual tests:** add a garage with a map pin and photo; select it in Form-1; block-at-capacity setting. Result: pending.

## [W9.2] — 2026-11-27 — Driver licence management
**Added:** `apps/core/numbering.py` (`driver_licence_no()` → DL-YYYY-NNNNNN); `apps/core/settings_registry.py` (`DRIVER_LICENCE_VALIDITY_MONTHS` INT default 12); `apps/core/messages.py` (`APPLICATION_NOT_APPROVED`, `ACTIVE_LICENCE_EXISTS`, `DRIVER_PROFILE_NOT_FOUND`, `LICENCE_NOT_FOUND`, `REQUIRED_ITEM_MISSING`); `apps/person/enums.py` (`LicenceStatus`); `apps/person/models.py` (`DriverLicence` with licence_no, issue/expiry dates, status, file, one-active-licence-per-driver constraint); `apps/person/licences.py` (`apply_driver_licence` → DRAFT application DLC-YYYY-NNNNNN + start officer policy + required-item validation against `DRIVER_LICENCE_REQUIRED_ITEMS`; `issue_driver_licence` → DriverLicence record + PDF + set COLLECTED); `apps/person/views.py` (`POST /person/drivers/{id}/apply-licence/`, `GET /person/drivers/{id}/licence-pdf/`); `apps/person/serializers.py` (`ApplyLicenceSerializer`, `ApplicationSerializer`, `DriverLicenceSerializer`); `templates/pdf/driver_licence.html`; `apps/person/tests/test_licence.py` (10 tests).
**Changed:** `apps/person/views.py` (Channel import from workflow.enums).
**Database:** `person 0008_w92_driver_licence`.
**Docs:** TODO.md (W9.2 ticked with gaps/bugs/manual tests), CHANGELOG (this entry), STATUS.md.
**Checks:** ruff check/format clean on changed files; `apps/person/tests/test_licence.py` 10 passed; `apps/person/tests/test_card.py` 8 passed (no regressions).
**Gaps:** _(corrected in X1.5; this line said "none")_ open: no screen to apply for or print a driver licence, no licence history, expiry job, suspend or renew; the PDF shows an expired licence as active; zone-limited officers cannot see licence requests (G5-7, G5-8, G6-4). Rebuilt by X6.
**Bugs:** none open.
**Manual tests:** apply for a driver licence as a driver; officer approves; download PDF card. Result: pending.

## [W10.1] — 2026-11-27 — Enforcement: Rule 19 cases, evidence, fines ★
**Added:** `apps/enforcement/` app — `models.py` (`EnfOffenceType`, `EnfCase`, `EnfEvidence`); `enums.py` (`CaseStatus`, `SubjectType`); `services.py` (`file_case`, `settle_case`, `forward_to_court`, `withdraw_case`, `attach_evidence`, `invoice_paid_hook`); `serializers.py`, `views.py` (`/api/v1/enforcement/` — offence-types, cases with file/settle/forward-to-court/withdraw/attach-evidence actions, evidence, fines/pay), `permissions.py` (division-scoped `EnforcementPermission`), `selectors.py`, `urls.py`, `admin.py`, `apps.py` (registers `invoice_paid_hook` on finance invoice paid); `migrations/0001_initial.py`, `migrations/0002_seed_offence_types.py` (10 Rule 19 offence types); `tests/test_enforcement.py` (15 tests: case filing, scope by division, evidence immutability, settle/withdraw, invoice payee, audit, events, permission refusal, notification events).
**Changed:** `apps/finance/enums.py` (`FeeCode.FINE` → `TREASURY_FEES`); `apps/finance/management/commands/seed_fees.py` (FINE fee type); `apps/core/settings_registry.py` (`ENFORCEMENT_DEFAULT_FINE` POLICE setting); `apps/iam/registry.py` (`settings.police.enforcement` permission + `case_officer` role grant); `apps/core/messages.py` (enforcement error codes: `PERMISSION_REQUIRED`, `OFFENCE_NOT_FOUND`, `DRIVER_NOT_FOUND`, `OWNER_NOT_FOUND`, `SUBJECT_TYPE_INVALID`, `EVIDENCE_FILE_NOT_FOUND`, `CASE_ALREADY_CLOSED`, `FINE_FEE_NOT_CONFIGURED`); `apps/notify/event_names.py` + `apps/notify/catalogue.py` + `apps/notify/defaults.py` (enforcement.case_filed/settled/forwarded/withdrawn events, bn/en); `backend/config/settings/base.py` (added `apps.enforcement`); `backend/config/api_router.py` (added `enforcement` route).
**Database:** `enforcement 0001_initial`, `enforcement 0002_seed_offence_types`.
**Docs:** TODO.md (W10.1 ticked with gaps/bugs/manual tests), CHANGELOG (this entry), STATUS.md.
**Checks:** ruff check/format clean on changed files; `apps/enforcement/tests/test_enforcement.py` 15 passed. Notify completeness test has a pre-existing `registration.service_done` gap (from W9, not caused by this sub-phase).
**Gaps:** _(corrected in X1.5; this line said "none")_ fixed in X1.3: fine amounts in a migration, rewritten fine invoices, no locks or reversal hook, unguarded suspend link. Open: no screen files a case (G6-5, X4.1); the ★ review of that build was never recorded (X1.3 was reviewed).
**Bugs:** none open.
**Manual tests:** file a case as police case officer; verify division scoping; pay fine invoice; verify case auto-settles. Result: pending.

## [W10.2] — 2026-11-27 — Accidents to DSCC, violation history on profiles
**Added:** `apps/enforcement/models.py` (`EnfAccident` — accident_no, vehicle/driver/owner FKs, police_division, accident_date, location, description, status, related_case, reported_by); `apps/enforcement/enums.py` (`AccidentStatus`, `CLOSED_ACCIDENT_STATUSES`); `apps/enforcement/services.py` (`record_accident` — creates accident, audits, emits `accident.recorded`); `apps/enforcement/views.py` (`AccidentViewSet` — list/retrieve/create, gated on `accident.record`); `apps/enforcement/serializers.py` (`AccidentSerializer`, `AccidentInput`); `apps/enforcement/urls.py` (`/api/v1/enforcement/accidents/`); `apps/enforcement/migrations/0003_w102_accident.py`; `apps/enforcement/tests/test_accident.py` (6 tests: record, event emission, permission refusal, API create, vehicle accident count, person accident count).
**Changed:** `apps/core/numbering.py` (`accident_no()` → `ACC-YYYY-NNNNNN`); `apps/notify/event_names.py` + `apps/notify/catalogue.py` + `apps/notify/defaults.py` (`accident.recorded` event, bn/en); `apps/person/serializers.py` (`violation_count`, `accident_count` on `PersonDetailSerializer`); `apps/fleet/serializers.py` (`violation_count`, `accident_count` on `VehicleDetailSerializer`); `apps/fleet/profile_serializers.py` (`violation_count`, `accident_count` on `VehicleProfile`); `apps/police/dashboard.py` (`_accidents()` adds accident counts by status cut by division to `dashboard()`); `apps/enforcement/serializers.py` (`EnfCaseSerializer.actions` returns suspend/cancel URLs for open cases against a vehicle with a live registration — DSCC suspend/cancel links from violation history).
**Database:** `enforcement 0003_w102_accident`.
**Docs:** TODO.md (W10.2 ticked with gaps/bugs/manual tests), CHANGELOG (this entry), STATUS.md.
**Checks:** ruff check/format clean on changed files; `apps/enforcement/tests/test_accident.py` 6 passed; `apps/enforcement/tests/test_enforcement.py` 11 passed; `apps/police/tests/test_w63.py` 12 passed (no regressions).
**Gaps:** _(corrected in X1.5; this line said "none")_ open: no accident screen, no accident status life cycle, profiles return counts only, the inspector's violation history is a stub, the police dashboard screen does not show the figures the API computes (G5-5, G5-6, G6-6). Rebuilt by X4.2.
**Bugs:** none open.
**Manual tests:** record an accident as police case officer; check DSCC notification; verify accident appears on vehicle, owner and driver profiles; check police dashboard shows accident counts; check enforcement case shows suspend/cancel actions. Result: pending.

## [W11.1] — 2026-11-28 — Reports and dynamic report builder
**Added:** permission-filtered dataset catalogue and report rows; bilingual builder and fixed-report pages; totals; async XLSX, CSV, and PDF exports with requester-only status/download and expiry; fixed revenue-by-payee/channel report; bilingual export-ready notification; report-specific tests and deployment instructions for the public demo on the demo server.
**Changed:** dataset queries now apply the effective scope for the permission that grants access to that dataset; saved definitions remain organisation-local, and only their creator may edit, delete, or change sharing. Updated the OpenAPI-generated frontend types and documented the builder, permissions, and screens. Added optional host-port overrides to development Compose for an isolated, loopback-only staging stack; the existing default development ports are unchanged. The public demo runs separately as `dscc-prod`, with Gmail configured and mock payments enabled; the loopback Mailpit staging stack remains separate.
**Removed:** none.
**Fixed:** fitness report scoping through the inspection's application ID; vehicle report access through its actual dataset permission and correct zone relation; chassis and booking report row construction; an invalid `offence_code` serializer field that prevented OpenAPI schema generation.
**Database:** no new migration in this remediation; the existing `reports 0004_w11_1_report_definitions` migration supplies report definitions and exports.
**Docs:** `API.md`, `RBAC.md`, `UI_GUIDE.md`, `SECURITY.md`, `README.md`, `TODO.md`, `STATUS.md`.
**Checks:** reports + enforcement targeted tests 31 passed; frontend tests 628 passed; frontend typecheck passed; `make api-types` passed. Default, staging and production Compose configurations validate. On `.12`, backend/worker/beat are healthy after restart, and the externally requested Officer and Citizen routes return 200 after HTTPS redirects. Database verification confirms the newly designated super admin has 125/125 active permissions; the former bootstrap account's role was ended through the user-management service and its Django admin flags were cleared. The remaining DSCC admin has 120/125 active permissions. Keycloak and Django are configured for Gmail SMTP (`smtp.gmail.com:587`, STARTTLS), but setup email delivery remains blocked because outbound connections to ports 587, 465 and 25 time out from the VM. The tracked deployment guide documents credential variable names and their private file location, not secret values. `make lint` remains blocked by 17 mypy findings in untouched fleet/enforcement files. `make e2e` completed with 25 passed and 18 failed in workflow, citizen-auth, payment, and RBAC specs; no report-module cause is confirmed.
**Gaps:** Human report-build/share/export/access/expiry checks and super-admin sign-in/TOTP/act-as remain pending; the VM/network provider must allow outbound SMTP and the remaining DSCC admin setup action must be resent. The mypy and e2e failures must be resolved before production release. This public demo uses mock payments and synthetic data only. The previous `.107` public demo remains online with an unresolved admin mismatch; it was not changed during this public deployment.
**Bugs:** fixed the report scope and OpenAPI issues listed above; no open report-builder defect confirmed.
**Manual tests:** build and save two reports, share one, export in supported formats, verify requester access and expiry, and confirm Police division scoping; sign in as the designated super admin and complete TOTP. Result: public portal routes, sole super-admin assignment and permissions verified; setup email delivery, human sign-in/act-as and report-page checks remain pending.

## [W8.1] — 2026-11-27 — Services after registration
**Added:** service application types `OWNER_CHANGE`, `VEHICLE_CHANGE`, and `DRIVER_CHANGE`; `create_service_request` builds a DRAFT application linked to the original application, issues its service-fee invoice, attaches documents, and starts the payment → DSCC verification flow; `apply_service_effect` applies owner-data, battery-history, and driver-assignment changes in one transaction with history and audit; registration service-request API gated on `application.create_counter`.
**Changed:** `workflow/requests.py` and required-document specs now include the three service types; seeded fee types and notification/business error codes cover them. Ownership transfer (`TRANSFER`) remains on its existing P3.5 chain.
**Database:** `finance 0015_w81_service_fee_types`, `workflow 0017_w81_service_application_types` (reversible enum choices).
**Docs:** DATABASE.md §4, API.md, TODO.md, STATUS.md.
**Checks:** `manage.py check`, migration check, Ruff, mypy, and targeted workflow/finance tests were green at W8.1 completion.
**Gaps:** citizen self-service is deferred; ward-change plate reformatting is not a separate service; e2e was not written.
**Bugs:** none open.
**Manual tests:** create each request from a live registration, pay, approve as DSCC verification officer, confirm owner/battery/driver history changes, and verify NID remains unchanged. Result: pending.

## [W5.3] — 2026-11-27 — Form-1 (Schedule I) application and Bangla PDF
**Added:** `core/language.py` (the Bangla input rule: Bangla fields refuse Latin letters while `INPUT_LANGUAGE` is `BN_ONLY`; person fields and the garage's Bangla name and address; error `BANGLA_ONLY`); education list of Schedule I item 9 (PSC … PhD, Other + text); the applicant's battery serial and capacity on the vehicle step; `workflow/upload_quality.py` (resolution and sharpness of the NID copy, photos and signature; settings `DOC_MIN_WIDTH_PX`, `DOC_MIN_HEIGHT_PX`, `SIGNATURE_MIN_WIDTH_PX`, `SIGNATURE_MIN_HEIGHT_PX`, `DOC_BLUR_MIN_SCORE`, `NID_OCR_HINT` off; errors `DOCUMENT_TOO_SMALL`, `DOCUMENT_NOT_IMAGE`; flag `DOCUMENT_BLURRY`); the required `signature` document; `workflow/form1.py` and `templates/pdf/form1.html` (the Schedule I PDF in Bangla, one page, NID masked, signature picture, made after submit, link endpoints `GET /workflow/applications/{id}/form1/` and `/citizen/applications/{id}/form1/`, audited); "Form-1 (PDF)" buttons on the citizen and officer application pages; battery panel, signature slot and education text box in the screens; e2e helper `images.ts` (real PNGs); labels for the flags `FORM_FEE_OUTSIDE_SYSTEM` and `DOCUMENT_BLURRY`. ADR-W-026.
**Changed:** (requested after the first build) the address input of the owner and driver forms, present and permanent, is now "Full address (write in Bangla)" (পূর্ণ ঠিকানা), and the stored address text is "full address, area, ওয়ার্ড নং <ward number in Bangla digits>", which items 7 and 8 of Form-1 print; the Form-1 PDF is Bangla only (labels, declaration, date, age, signature caption): English shows only for data (items 2, 10, 12, 13, 14 and numbers such as the application, insurance and receipt numbers); a test fails if any other English word appears; education values PRIMARY → PSC and BACHELOR → HONOURS (migration `person 0007`, reversible); test fixtures use Bangla text in the Bangla fields; the e2e counter spec uses the W5.2 sell dialog and uploads the signature.
**Database:** `person 0006_w53_education_list`, `0007_w53_education_map`, `workflow 0013_w53_form1_file` (reversible).
**Checks:** `make ci` green (backend 1783 passed / 4 skipped, coverage 94.36 %; frontend 591); e2e not run.
**Docs:** ADR-W-026, DATABASE.md, docs/API.md, docs/BUSINESS_RULES.md, docs/SECURITY.md, docs/UI_GUIDE.md §11e, ABOUT.md, TODO.md (manual tests W5.3-1…5), STATUS.md.
**Gaps:** the NID-copy OCR hint is a setting that is off (no OCR engine installed, none added); the blur score is a heuristic; the battery is compared with the manufacturer's record only in W6.2; the PDF is not yet regenerated with the fitness certificate (W6.2); layout not compared side by side with the printed Gazette (manual test W5.3-4); e2e not run; the Bangla rule covers person and garage fields only.
**Bugs:** none open; found and fixed: the officer screens had no label for the flag `FORM_FEE_OUTSIDE_SYSTEM` (W5.2); the e2e helpers uploaded 1×1 pictures that the new resolution check refuses; the sharpness filter copies the border rows, which made a blurred picture look sharp (the border is now left out).
**Manual tests:** TODO.md section C, W5.3-1 to W5.3-7. Result: not done yet.

## [W-025] — 2026-11-27 — The super administrator can do everything
**Added:** `iam/super_admin.py` (`ensure()` repair, act-as helpers); the account `SUPER_ADMIN_EMAIL` (default `admin@dscc.local`) is repaired after every migrate (`post_migrate`), by `seed_super_admin` (also without a password) and so at every `docker compose up`; `SUPER_ADMIN_PROTECTED` (cannot disable it, end or narrow its role); the super admin acts as a manufacturer (`X-Act-As-Manufacturer`, `/fleet/portal/`) and as a citizen (`X-Act-As-Citizen`, `/citizen/`); the citizen client accepts a super admin; `GET /iam/act-as/citizens|manufacturers/`; "act as" pickers, banner and header injection in both portals (frontend `shared/actAs`); the manufacturer menu shows for the super admin; the complete manual test list in TODO.md section C (S1–S9 and W0.1–W5.2). ADR-W-025.
**Changed:** `docker-compose.yml` and `docker-compose.prod.yml` default `SUPER_ADMIN_EMAIL` to `admin@dscc.local` and pass it to every backend container (never the password); `.env.example` documents it; `seed_super_admin` without a password now repairs the database side instead of skipping.
**Checks:** `make ci` green (backend 1763 passed / 4 skipped, coverage 94.37 %; frontend 588); the repair hook skips backward migrations and runs in a savepoint (found by the reverse-migration test).
**Tests:** `iam/tests/test_super_admin.py` (13: repair, protection, every permission at every scope, both payees, act-as manufacturer, act-as citizen through the real token path, pickers, other staff refused); frontend `actAs.test.tsx` and layout tests.
**Gaps:** whether Keycloak's citizen flow sends the super admin an email code is untested (manual test S6); the Keycloak user `admin@dscc.local` exists only if `SUPER_ADMIN_PASSWORD` was set once; e2e not written for act-as.
**Manual tests:** TODO.md section C, S1–S9. Result: not done yet.

## [W4.1-fix] — 2026-11-27 — Manufacturer portal shown to staff it is not for
**Fixed:** a DSCC administrator (who holds every permission, including `page.manufacturer`) saw the three manufacturer portal pages, but the API answers 403 to anyone outside a manufacturer organisation, so the pages showed only "Something went wrong · Try again". The menu items now show only for users of a manufacturer organisation (`organisationKind` on the menu item), and the pages show "This page is for manufacturer accounts" (`PortalGate`) instead of the generic error. Tests added (layout, gate).
**Checks:** frontend vitest, typecheck and lint green; no backend change.

## [W5.2] — 2026-11-26 — Buy Form: online, counter, pay order, legacy
**Added:** `workflow/forms.py` (basic details, form-fee invoice, number on payment through a paid hook, counter cash and pay order through `finance.payments`, legacy paper forms, expiry job, report rows); model `FormPurchase`; event `FORM_BOUGHT`; flag `FORM_FEE_OUTSIDE_SYSTEM` (kept to the end); permission `form.mark_legacy_paid`; notification `form.bought` (and `form.expired`); API `POST /workflow/drafts/{id}/sell/`, `PUT …/basic/`, `POST /workflow/drafts/legacy/`, `PUT /citizen/applications/{id}/basic/`, `GET /reports/forms-outside-system/`; daily job `workflow.expire_forms` (07:15, setting `FORM_EXPIRY_DAYS`); citizen Buy the form page, officer Sell the form dialog (cash, pay order, legacy), forms-outside-system page, bn/en strings; e2e `forms.spec.ts`; the application number on the receipt.
**Changed:** the application number is issued when the form fee is paid or marked paid, not at draft (`application_no` empty until then, unique when set); Form-1 steps and submit need FORM_BOUGHT; the form invoice holds the form fee only and the REG_FEE stage raises the registration fee itself after the fitness countersign (closes W5.1 gap 1); the counter wizard no longer asks for the fee receipt of a registration; a bought form with no Form-1 does not count against the per-NID limit; `start_draft` takes the basic details; the mobile in the basic details is masked for staff without `person.view_mobile`.
**Removed:** the automatic submit after the form payment (`citizen/hooks.py`), `move_to_awaiting_payment`, `billing.awaiting_form_fee`.
**Database:** `workflow 0012_w52_form_purchase` (reversible; `application_no` unique becomes a partial constraint; the reverse needs unique numbers, so run it only on a database without unpaid drafts).
**Docs:** ADR-W-024, DATABASE.md, docs/API.md, docs/RBAC.md, docs/BUSINESS_RULES.md, docs/UI_GUIDE.md §11d, ABOUT.md, TODO.md, STATUS.md.
**Checks:** `make ci` green (backend 1751 passed / 4 skipped, coverage 94.33 %; frontend 582); e2e not run.
**Gaps:** `FORM_EXPIRY_DAYS` stays 0 until DSCC sets a period; which statuses a citizen must not see is open (needs DSCC); the online payment page does not return to the application; no reminder before a form expires; a legacy form has no printed acknowledgement; e2e not run (new `forms.spec.ts`, updated `citizen-apply`/`workflow-helpers`; `billing`, `channels`, `payments` specs unchecked against the fee split).
**Bugs:** none open; found and fixed: the wizard's flag recomputation removed the legacy flag; an unpaid counter draft would be left behind if recording the money failed; the draft's basic mobile was returned unmasked (found in self-review).
**Manual tests:** see TODO.md (W5.2): citizen buy and receipt, counter cash and pay order, legacy with remark and the report page, form validity text. Result: not done yet.

## [W5.1-fix] — 2026-11-26 — Clock notices no longer lost or scanned
**Fixed:** the decision-clock job warns for the nearest threshold reached and not yet sent (a missed day no longer loses the warning; the notice carries the real days left and the `threshold`); no warning after the due date. The sent state is kept on the application (`decision_warned_days`, `decision_overdue_notified`, `review_notified`), claimed with a conditional update, so the job and `_enter_review` no longer scan `EventLog.payload` and two runs send a notice once.
**Database:** `workflow 0010_w51_notice_flags`, `0011_w51_notice_flags_backfill` (flags set from events already sent; reversible, checked 0011 → 0009 → latest).
**Checks:** workflow + notify tests 358 passed (2 new); `make ci` green (backend 1725 passed / 4 skipped, coverage 94.36 %; frontend 579).
**Gaps:** the lock-order gap (mock-pay vs gateway callback) is still open.

## [W5.1] — 2026-11-26 — Workflow engine for the new flow: statuses, stages, tracker, checks, routing
**Added:** the 20 statuses of REVISION_W §2 with bn/en labels, citizen flag and next-action text; `workflow/transitions.py` (allowed-transition table, `set_state` as the only writer) and `workflow_application_status` (status history); stage kinds on policy steps (TASK, PAYMENT, BOOKING, SYSTEM; `code`, `organisation_kind`, `fee_code`, `auto_skip_rule`, `system_action`, entry/done/reject states); payment stages raised on activation and finished once by the finance paid hook (`engine.on_invoice_paid`, `resume_payment_step`), booking (`confirm_booking`), system actions (`FITNESS_DOCUMENTS`, `ISSUANCE`), the applicant's SUBMIT step; auto-skip `STRAIGHT_THROUGH_TO_CRO`; `checks.py` (AGE, NID_LIMIT, CHASSIS_FREE, DUPLICATE, NID_MOCK, DOC_QUALITY) with `workflow_check_result`; the Rule 4(3) clock (`formally_received_on`, `legal_due_on`, daily `workflow.decision_clock`, events `application.decision_warning`/`decision_overdue`, DSCC setting `DECISION_ESCALATE_ON_DUE`); `kind` and `root_application` with per-kind request numbers (`core.numbering.request_no`); NEW_REGISTRATION policy in `seed_policies` (versions the old NEW policy); citizen and staff tracker APIs with typed schema (`TrackerSerializer`); citizen `Tracker` UI and `features/applications/states.ts`; `workflow/simulation.py` and `make simulate-application`; ADR-W-023.
**Changed:** AWAITING_PAYMENT, SUBMITTED, IN_REVIEW, APPROVED and ISSUED are gone (mapped by `workflow 0009`); the wizard keeps a DRAFT with its form-fee invoice; the applicant may withdraw until the fitness fee is paid and after a failed inspection; a failed inspection keeps the chain waiting at the inspection step (no letter); `collection_desk` holds `page.approvals` and `approval.act`; KPI "in review" counts every status between submit and the decision, "approved" = REGISTERED and later (`reports 0003`); compliance reuses the stage's fitness invoice; old-flow tests moved onto the new chain.
**Database:** `workflow 0008_w51_stages_status_history_checks`, `workflow 0009_w51_map_old_states`, `reports 0003_w51_kpi_view_new_states` (reversible; checked forward, back to `workflow 0007`/`reports 0002` and forward on a scratch database).
**Fixed (review, phase-reviewer: PASS WITH FIXES):** a failure in the paid hook rolled back the payment (now a savepoint + `application.stage_resume_failed` + retry); engine status changes, step finishes, checks and the clock start were not audited; a payment step could pick an unpaid invoice before a paid one; the clock started on the day the stage opened instead of the payment day; the transition table let any in-progress status reach REGISTERED; a failed inspection cancelled every later step (dead end); the citizen tracker had no API test and the staff tracker no zone test; tracker schemas were untyped; "30 working days" was hard-coded in UI and setting texts; loosened test assertions made exact again. Found while fixing: `select_for_update` over a nullable join in the new retry path.
**Gaps:** the online wizard and the counter still take the form and registration fees in one invoice before submit (W5.2/W7.1 split them), so the REG_FEE stage finishes at once; booking, inspection screens, Form-1/Form-4 PDFs and OTP handover are later sub-phases (their stages exist and are completed by helpers); re-inspection after a failed fitness is W6.2 (until then the applicant withdraws); NID_MOCK reads the person's verification mark, the NID service is not called at submit; SLA breaches in reports still use `sla_due_on` (submit + 30), not `legal_due_on`; the low review findings are listed under TODO W5.1 follow-ups; e2e not run (none written for W5.1).
**Checks:** `make ci` green (backend 1723 passed / 4 skipped, coverage 94.36 %; frontend 579; `makemigrations --check` clean; build); e2e not run.
**Bugs:** none open; found and fixed: see Fixed.
**Manual tests:** `make simulate-application PAUSE=2`: the command prints every status from FITNESS_FEE_DUE to COLLECTED and the officer tracker address (`/api/v1/workflow/applications/<id>/tracker/`); open it while signed in as a DSCC administrator and reload between steps (the simulated owner has no citizen account, so the citizen page is checked with an own online application: its tracker shows the steps and "Pay the fitness fee"). Result: not done yet. After updating run `migrate`, `seed_settings`, `seed_policies`, `seed_roles --add-missing`, then restart `worker` and `beat`.

## [Phase W2 complete] — 2026-11-26 — Accounts & notifications (tag `phase-W2`)
**Delivered:** W2.1 citizen accounts by mobile or email with one-time codes, passwords, reset, second contact, counter-made accounts and officer relink (ADR-W-016); W2.2 the notification matrix, the `notify_event` catalogue, the SMS provider interface with mock outbox and provider stubs, and the push placeholder with devices (ADR-W-017).
**Exit check:** `make ci` green (1574 backend, coverage 94.87 %; 551 frontend); `makemigrations --check` clean; both portal ports healthy. The independent review of W2.1 (high and medium findings) is closed.
**Gaps (phase):** signing in by a second contact only works for an email; citizens made before W2.1 must use "Forgot password"; real SMS and push providers (phases I and M); the counter contact is unproven so the NID link stays unverified; the unique-phone index needs a duplicate check on real data; no e2e run for W2.1 or W2.2 (the citizen sign-in specs were rewritten and have never run); a matrix column added in the page is stored only once a cell in it is on.
**Bugs:** none open (review fixes of W2.1 and test-code bugs of W2.2 fixed).
**Manual tests pending (human):** W2.1 sign-up/sign-in/reset/counter link/second contact; W2.2 matrix → SMS in the outbox (see each entry).

## [Phase W3] — 2026-11-26 — Money: payees, channels, refunds, reconciliation (closed, tag `phase-W3`)
**Delivered:** W3.1 payees (DSCC, government treasury), 11 payment channels, pay order, payee-gated recording, per-payee Mushak; W3.2 refunds (maker-checker, VAT), statement reconciliation, counter day, revenue from payments.
**Gaps:** real channel adapters and statement formats (phase I); refunds recorded, not sent to a gateway; treasury BIN and channel logos (DSCC data); dashboard feed not payee-scoped; no FINE fee code yet; same statement importable twice; e2e for W3.1 and W3.2 not run; `/audit-phase W3` pending.
**Bugs:** none open (reviewer findings of both sub-phases fixed with tests).
**Manual tests:** pending, see TODO W3.1 and W3.2 (run `seed_permissions` and `seed_roles --add-missing` first).

## [Gap fixes W0–W4] — 2026-11-26
**Fixed:** a bank statement cannot be imported twice (`finance 0014`); a cash refund leaves the operator's drawer and is refused after the day is closed; the refund screen takes an amount (partial refund); the dashboard activity feed shows the Police only the treasury's payments; thumbnails of chassis pictures in the manufacturer's page and the review page (a colleague of the same manufacturer may view them); the import check looks inside the picture files; the manufacturer is warned 30 and 7 days before the licence ends (job, notice, banner, `licence_days_left`); `GET counter-days` writes nothing; relink endpoint test and `check_duplicate_phones`.
**Security fix:** manufacturer roles no longer hold `document.view` and `files.can_access` keeps manufacturer people to their own files (`fleet 0015` removes the grant from seeded roles).
**Not fixable now:** see TODO.md section B (DSCC data, later sub-phases, decisions, server, your clean-up). F4 (a FINE fee) belongs to W10.1.
**Manual tests:** see TODO.md section C.

## [TODO fixes] — 2026-11-28 — Gaps and bugs from TODO.md that could be fixed now
**Fixed:** (1) a reversed **registration-fee** payment returns the application to "Registration fee due", closes the officers' open tasks and makes the later steps wait; paying again continues the chain (`workflow/reversals.py`, finance reversed hook; event `application.reg_fee_reversed`, bn + en defaults); the test that only expected the CRO's fee gate to refuse was moved to this rule because the application no longer stays at the CRO. (2) a reversed **form-fee** payment cancels a bought, unsubmitted form; a submitted application keeps going with the sticky flag `FORM_FEE_REVERSED`. (3) the zone-quota "approved, not yet issued" count follows `zones.zone_of` (ZONE_SOURCE), like issuance. (4) citizen `legal_to_operate` is the whole eligibility, not the fitness alone. (5) the citizen application page shows the Form-4 button (`form4_available`) and "re-inspections left" after a failed inspection (the booking panel opens in "Fitness failed" too). (6) `BookingView.get` no longer saves the routed division. (7) the fitness-renewal reminder locks the certificate and re-checks before sending. (8) `settings_store.ensure_base`: a second simultaneous first writer continues with version 1 instead of a 500. (9) daily purge of the mock SMS outbox (`notify.purge_sms_outbox`, `SMS_OUTBOX_RETENTION_DAYS`, default 14). (10) reverse-migration tests for `workflow 0008…0016`, `reports 0003`, `police`, `compliance`, `fleet 0016`, `iam 0012`.
**Not fixed (needs DSCC or a later phase):** clock restart after a reversed fee or an overturned appeal (DSCC decision); `FITNESS_VALIDITY_MONTHS` duplicate (ADR-W-015, wider change); scoping inspection actions by `inspection.record` (low); Bangla area names, receipt verify link, CSP header, Bangla SMS texts, set-password link resend; profile list of 20 applications (W11.1); e2e and manual tests.
**Bugs:** none open.
**Manual tests:** pending: reverse a registration-fee payment in Finance (application back to "Registration fee due", pay again, it continues); open a Form-4 application as the owner with "Citizen can see Form-4" on.

## [Phase W7 audit] — 2026-11-28
**Fixed (13):** W7.1: open payments protect an invoice from the deadline job; the CRO's `FEE_PAID` gate reads the registration-fee invoice; the refund request covers every instalment; a garage change locks the zone and frees claimed tasks; an overturned appeal restores sibling steps; a failed reminder is retried; the Garage heading follows the permission. W7.2: the quota gate and issuance share the zone (`workflow/zones.py`); a handover checks its own code and closes after five wrong tries (`HANDOVER_LOCKED`); handover scope by `registration.handover`; running applications get the `HANDED_OVER` gate.
**Checks:** `make ci` all gates green: backend 1950 passed, 4 skipped, coverage 94.28%; frontend 625 passed; lint, hygiene, migrations check and build green; e2e not run. Report: `docs/reports/audit-phase-W7.md`.
**Docs:** `DEPLOY.md` brought up to the Revision W release: new variables (`SUPER_ADMIN_*`, two-origin portals, `SMS_PROVIDER`), the renamed roles of the seeded administrators, what is not covered (no real SMS, payments or NID), and a new §12 "Upgrading an existing deployment to the Revision W release" (backup, upgrade, new nightly jobs, checks, what only a person can set up, the handover at the collection desk, tools that must not run on production, the way back).
**Manual tests:** pending (W7.1-1…6, W7.2-1…4).

## [Phase W7] — 2026-11-28 — DSCC decision and issuance closed (W7.1, W7.2)
**Delivered:** the registration-fee deadline, reminder and auto-cancel; straight-through that re-reads the checks; the verification officer's garage change; the decision clock, checks and status history on the DSCC review screens; appeals that reopen the rejecting step; a refund request on a rejection after payment (W7.1). Issuance by zone source, the Gazette Form-3 plate, free first documents, the registration number on Form-1 and Form-4, the OTP handover and the citizen download settings (W7.2).
**Exit check:** `make ci` green at `bb540df` (backend 1940 passed / 4 skipped, coverage 94.27 %; frontend 625); migrations consistent; both ports answer; `make simulate-application` reached COLLECTED. e2e not run.
**Gaps (open):** no Playwright specs for the fee, verification, garage change, appeal, refund or handover paths; a reversed form-fee payment keeps the application number; the NID check reads the person's mark; one appeal per application; the police division is not re-routed on a garage change; the registration-fee reminder is a single message; the owner's contact for the handover has no "verified" flag; Form-3 not compared with the Gazette side by side; no handover list page.
**Bugs:** none open. Fixed during the phase: the nightly cancel's lock order against a payment, error isolation and part-paid invoices in it, a refund approvable during the appeal window, an overturned appeal skipping verification, silent step reopening, the citizen card and Blue Book downloads ignoring the DSCC settings.
**Manual tests:** pending for the human: W7.1-1…6 and W7.2-1…4 (TODO.md section C).

## [W7.2] — 2026-11-28 — Issuance, Form-3 plate template and OTP handover
**Added:** `ZONE_SOURCE` at issuance; the DSCC setting `PLATE_TEMPLATE` and the Gazette Form-3 plate (`templates/pdf/plate_form3.html`); `fleet_document_handover` and `workflow/handover.py` (start, resend, verify, cancel) with the `HANDOVER` code purpose, permission `registration.handover`, gate `HANDED_OVER`, event `registration.handed_over` and the Handover panel on the Collection task; the registration number on Form-1; ADR-W-032.
**Changed:** the first plate and the first card are free (a reprint pays); `regenerate_documents` also remakes Form-1; the citizen portal offers the card and the Blue Book only when the DSCC settings allow; the COLLECTION step ends only with the handover (`make simulate-application` uses `complete_simulated`); the old R5.2 plate and card tests follow the new fee rule.
**Database:** `fleet 0016_w72_handover`, `iam 0012_w72_handover` (reversible).
**Checks:** `make ci` all gates green: backend 1940 passed, 4 skipped, 2 warnings, coverage 94.27%; frontend 625 passed; lint (ruff, mypy, eslint, tsc, prettier), hygiene, migrations check and build green; e2e not run
**Docs:** ADR-W-032, DATABASE.md, docs/API.md, docs/RBAC.md, docs/BUSINESS_RULES.md, docs/UI_GUIDE.md §11i, ABOUT.md, TODO.md (manual tests W7.2-1…4), STATUS.md.
**Gaps:** the owner's contact is the recorded one (no verified flag); Form-3 not checked against the Gazette side by side; no handover list page; no e2e spec; only the first issue has a handover.
**Bugs:** none open; fixed: the card and Blue Book downloads ignored the DSCC settings.
**Manual tests:** TODO.md section C, W7.2-1 to W7.2-4. Result: not done yet.

## [W7.1] — 2026-11-27 — Registration fee, DSCC verification and CRO decision
**Added:** `workflow/regfee.py` and the daily job `workflow.registration_fee_deadlines` (the DSCC settings `REG_FEE_DEADLINE_DAYS`, `REG_FEE_REMINDER_DAYS` and `REG_FEE_AUTO_CANCEL` now act: due date on the invoice, one reminder, automatic cancel; events `application.reg_fee_due_soon` and `application.reg_fee_cancelled`, email and in-app, Bangla and English); `workflow/garage_change.py` and `POST /workflow/applications/{id}/garage/` (+ `GET garage-options/?q=`), permission `application.change_garage` (verification officer); `POST …/recheck/`; refund request on a rejection after the registration fee was paid (`finance.refunds.request_for_rejection`); the Decision clock, Automatic checks, Garage and Status history panels on the DSCC review page; ADR-W-031.
**Changed:** straight-through re-runs the automatic checks and needs the NID check to pass; an appeal overturned at verification reopens the verification step (audited) instead of the final approval; `billing.capacity_of` refuses to guess the fee class; `checks.run_all` records who asked; a refund of a rejected application cannot be approved while the applicant can still appeal.
**Database:** `workflow 0016_w71_reg_fee_reminder` (`workflow_application.reg_fee_reminded_on`; reversible).
**Checks:** `make ci` all gates green: backend 1924 passed / 4 skipped, coverage 94.31 %; frontend 620 passed; lint (ruff, mypy, eslint, tsc, prettier), hygiene, migrations check and build green; e2e not run
**Docs:** ADR-W-031, DATABASE.md, docs/API.md, docs/RBAC.md, docs/BUSINESS_RULES.md, docs/UI_GUIDE.md §11h, ABOUT.md, TODO.md (manual tests W7.1-1…6), STATUS.md.
**Review (phase-reviewer ★):** PASS WITH FIXES, all high and medium fixed: lock order of the nightly cancel against a payment, error isolation and part-paid invoices in the job, the refund before the appeal window ends, quota/active checks and task reassignment on a garage change.
**Gaps:** no Playwright spec; one registration-fee reminder per application; a reversed form-fee payment keeps the application number; the NID check reads the person's mark; one appeal per application; the police division is not re-routed on a garage change.
**Bugs:** none open.
**Manual tests:** TODO.md section C, W7.1-1 to W7.1-6. Result: not done yet.

## [Phase W6 audit] — 2026-11-27
**Fixed (14):** W6.1: day-reminder window in Dhaka time; no second booking while an inspection is under way; `SLOT_PAST` when confirming; place writes need `division.manage` over the division; concurrent slot publishers. W6.2: the three ticks gate only a PASS in the UI; a new inspection after a failure needs the confirmed new booking (`REINSPECTION_BOOKING_REQUIRED`); a Form-4 PDF failure never undoes a countersign; NID check status translated. W6.3: no reminder or "expired" message from a superseded certificate; a vehicle with only revoked certificates can renew (`FITNESS_RENEWAL_NO_CERTIFICATE` removed); an owner can withdraw a renewal whose countersign was refused; police map colours from the theme.
**Checks:** `make ci` green: backend 1899 passed / 4 skipped, coverage 94.28 %; frontend 613. Report: `docs/reports/audit-phase-W6.md`.
**Gaps:** see the report (deferred and remaining risks). **Manual tests:** pending (W6.1-1…5, W6.2-1…5, W6.3-1…6, S3).

## [Phase W6] — 2026-11-27 — Police fitness closed (W6.1, W6.2, W6.3)
**Delivered:** police divisions, ward routing, inspection slots and booking (W6.1); the inspector's screen with comparison and three ticks, countersign rules, re-inspection by Police setting, editable checklist and Form-4 (W6.2); fitness renewal with reminders, expired = not legal to operate, police dashboard and map (W6.3).
**Exit check:** backend 1890 passed / 4 skipped, coverage 94.20 %; frontend 612 passed; `make lint`, `make hygiene`, migrations check and production build green; ports 8080 and 8090 answer; `make simulate-application` reached COLLECTED. e2e not run.
**Gaps (open):** the ward → division map is a guess to be confirmed by the police; seeded inspection places are placeholders; the citizen portal has no Form-4 button or "re-inspections left" text; an early renewal loses the days left on the old certificate; a counter renewal needs permissions only administrators hold; application KPIs count renewals as applications; the map pins garages, not vehicles; no e2e specs for booking, inspection, renewal, dashboard or map; Form-4 layout not yet checked side by side with the Gazette.
**Bugs:** none open. Fixed during the phase: booking `DONE` never set, the simulator broke on the same-officer rule, checklist edits could drop the Form-4 items, a failed earlier inspection forced a re-inspection on the next application.
**Manual tests:** pending for the human: W6.1-1…5, W6.2-1…5, W6.3-1…6 (TODO.md section C) and S3.

## [W6.3] — 2026-11-27 — Fitness renewal, police dashboard and map
**Added:** the application type `FITNESS_RENEWAL` (number `FIT-YYYY-NNNNNN`, linked to the original application) with its own chain (fitness fee → booking → inspection → Traffic countersign → Form-4), `workflow/renewals.py` (`status`, `create_fitness_renewal`), `compliance/renewals.py` (fitness state `VALID`/`EXPIRING`/`EXPIRED`/`NONE`, window, open renewal); the Police setting `FITNESS_RENEWAL_REMINDER_DAYS` (60, 30, 7), the job `compliance.fitness_renewal_reminders` (03:00, part of `run_all`/`simulate-days`) and the event `fitness.renewal_due` (email and in-app, Bangla and English); `GET`/`POST /citizen/vehicles/{id}/fitness-renewal/` and `GET`/`POST /fleet/registrations/{id}/fitness-renewal/`; `registration.fitness` on the citizen vehicle list; `page.police_dashboard` with `GET /police/dashboard/` and `GET /police/map/` (`police/dashboard.py`, cut by police division); Officer pages Police dashboard and Police map; **Renew fitness** on My e-rickshaws; latitude and longitude of an inspection place (editable in Police divisions, seeded places put inside their division); ADR-W-030.
**Changed:** a renewal ends at `COLLECTED` through the new allowed transition `FITNESS_COMPLETED → COLLECTED` (no decision, nothing issued); renewals are left out of the per-NID limit, the zone quota and the Form-1 zone usage; inspections of a renewal are kind `ANNUAL` and count for the gates; `_reinspection_needed` looks only at the application's own inspections.
**Database:** `police 0002_w63_place_location`, `workflow 0015_w63_fitness_renewal_type` (choices only); both reversible.
**Checks:** `make lint` and `make hygiene` green (ruff, mypy, eslint, tsc, prettier), migrations check clean and reversible, backend full run 1889 passed / 4 skipped (no coverage; the coverage-gated `test-be-ci` was still running at commit), frontend 612 passed (one unidentified failure in the first coverage run under load, not seen in two more runs), production build green; e2e not run
**Docs:** ADR-W-030, DATABASE.md, docs/API.md, docs/RBAC.md, docs/BUSINESS_RULES.md, docs/UI_GUIDE.md §11g, ABOUT.md, TODO.md (manual tests W6.3-1…6), STATUS.md.
**Gaps:** an early renewal loses the days left on the old certificate; a counter renewal needs permissions only administrators hold; application KPIs count renewals as applications; the map pins garages, not vehicles; seeded places are placeholders; no e2e spec; no SMS for the reminder unless the matrix cell is switched on; Form-1 is not regenerated for a renewal.
**Bugs:** none open. Found and fixed: a failed inspection of an earlier application would have forced a re-inspection (refused by default) on the next application of the vehicle.
**Manual tests:** TODO.md section C, W6.3-1 to W6.3-6. Result: not done yet.

## [W6.2] — 2026-11-27 — Inspection, countersign and Form-4 PDF
**Added:** the inspector's "Application and checks" panel (`InspectionContextPanel`): application and booking, manufacturer data against the applicant's entries with mismatches marked, documents gallery, masked NID, violation panel (none until W10), the three ticks (documents, NID, chassis) and notes; `GET /compliance/inspections/{id}/context/`, `PUT …/verification/` (`workflow/inspection_context.py`); the checklist editor page (Police → Inspection checklist); countersign rules (`COUNTERSIGN_SAME_OFFICER_ALLOWED`, `COUNTERSIGN_SAME_DIVISION_ONLY`, `POLICE_DIVISION` scope); re-inspection settings (`REINSPECTION_ALLOWED`, `REINSPECTION_MAX`, `REINSPECTION_FEE_AGAIN`) and `approvals.reopen_inspection`; Form-4 with the five Schedule IV items in order and signatures; `FITNESS_DOCUMENTS` makes Form-4 and Form-1 again with the certificate; citizen `GET /citizen/applications/{id}/form4/` (setting `CITIZEN_CAN_SEE_FORM4`, audited); the booking becomes Inspected when the inspection starts; ADR-W-029.
**Changed:** an application's inspection cannot PASS without the three ticks; `FITNESS_VALIDITY_MONTHS` is read from the Police setting; every inspection after a failure follows the re-inspection settings whatever `kind` is sent; the application of an inspection must belong to the vehicle; a checklist version must keep the five Schedule IV codes, unique codes, known limit rules and start after the version in force; the super administrator is exempt from the countersign rules (human decision); `engine.assignment_covers` honours `POLICE_DIVISION`; the older fitness tests run with `open_police_rules()` (same officer may countersign, re-inspection allowed) because those defaults are now off; the simulator uses `simulated_countersign()`.
**Database:** `compliance 0005_w62_inspection_verification` (`verification`, `notes`; reversible).
**Checks:** see TODO.md W6.2 and STATUS.md for the final `make ci` numbers.
**Docs:** ADR-W-029, DATABASE.md, docs/API.md, docs/RBAC.md, docs/BUSINESS_RULES.md, docs/UI_GUIDE.md §11f, ABOUT.md, TODO.md (manual tests W6.2-1…5, S3 changed).
**Gaps:** no citizen button for Form-4 or for the re-inspection left (API only); the applicant's battery is not compared; comparison labels live in Python; no e2e spec; the rule-table `FITNESS_VALIDITY_MONTHS` is unused; a failed PDF is only logged; Form-4 layout checked by text, not side by side with the Gazette.
**Bugs:** none open. Fixed: the simulator broke on the same-officer rule; booking `DONE` was never set; review findings (kind bypass, application of another vehicle, checklist validation, fee-again test).
**Manual tests:** TODO.md section C, W6.2-1 to W6.2-5 and S3. Result: not done yet.

## [W6.1] — 2026-11-27 — Police divisions, routing, inspection slots and booking
**Added:** app `police` (ADR-W-028): `PoliceDivision` (Motijheel, Wari, Lalbagh, Ramna), `PoliceDivisionWard` (the ward map, seeded by judgement and marked "to review"), `InspectionPlace`, `InspectionSlot` (capacity under a row lock), `InspectionBooking` (slot or up to three proposed dates; REQUESTED → CONFIRMED / CANCELLED / NO_SHOW; one open booking per application); routing of the application to the division of the garage's ward when the BOOKING step opens (and by hand for an unmapped ward); services for publish/close slot, request, confirm, reschedule, cancel, no-show, claim (every write audited); `TASK_ASSIGNMENT` (shared queue or least busy) and `BOOKING_MODE` now act; reminders (job `police.send_booking_reminders` every 15 minutes, settings `BOOKING_REMINDER_DAY_HOURS` 24 and `BOOKING_REMINDER_SOON_HOURS` 2); `POLICE_DIVISION` scope validator; permissions `page.police_bookings`, `booking.manage`, `slot.manage`, `division.manage`; seven `booking.*` notification events with default texts and the audience `DIVISION_STAFF`; staff API `/api/v1/police/…`, citizen API `…/applications/{id}/booking/`; Officer pages (bookings, slots, divisions with ward map and places) and the citizen "Inspection time" panel.
**Changed:** `engine._open` routes the application when the BOOKING step opens; seed_all runs `seed_police`.
**Database:** `police 0001_w61_police_booking`, `workflow 0014_w61_police_booking` (reversible).
**Docs:** ADR-W-028, DATABASE.md, docs/API.md, docs/RBAC.md, docs/BUSINESS_RULES.md, ABOUT.md, TODO.md.
**Gaps:** the ward map is a guess to be confirmed by the police; placeholder places; a citizen cancels and books again to change a time; `DONE` is set in W6.2; no e2e spec for booking; no map picker for places.
**Bugs:** none open.
**Manual tests:** TODO.md section C, W6.1-1 to W6.1-5. Result: not done yet.

## [Phase W5 audit] — 2026-11-27 — fixes found by the audit
**Fixed:** W5.1: a staged policy (payment, booking, system steps) could not be re-activated through the API and the policy editor could not save it; the decision-warning notice hard-coded "30 working days" (now the rule `DECISION_SLA_WD`); the officer timeline lacked labels for the skipped-step, appeal-decided and form-bought events; checks were not re-run when a returned application was resubmitted; a paid payment stage that did not move on had no retry (new job `workflow.resume_stalled_payments`, every 15 minutes, and a command); a staged chain without a deciding step is refused. W5.2: bought forms that were not submitted counted in zone quota use and the "in review" figure; withdraw and payment locked in opposite orders (deadlock risk); a zone-less bought form was visible and editable to all-zone staff; a bank deposit was recorded as an online purchase; the receipt PDF could lack the application number; one paper receipt number could take two form fees; `form.expired` had no default notification; the report now follows zones for zone-scoped viewers. W5.3: Form-1 printed blank vehicle items when a duplicate chassis was only flagged; the Bangla rule was bypassable through free-text addresses, education text, the garage master screens and the basic details; a document added after a return skipped the picture checks and the audit; WebP pictures skipped the checks; very large pictures could use much memory and a Redis outage turned a save into an error; the signature caption lacked "ও সিল"; the PDF buttons could be blocked as pop-ups on phones; `NID_AUTO_CHECK` was never read (now honoured after the submit commits, result shown, nobody marked verified); the citizen profile edit page had no education; the citizen tracker showed no status or history. ADR-W-027.
**Tests:** 24 new backend tests (`workflow/tests/test_w5_audit.py`), new frontend tests (policy roles, event labels, tracker status and history).
**Deferred:** see TODO.md "Follow-ups from the Phase W5 audit".

## [Phase W5] — 2026-11-27 — Application lifecycle: engine, Buy Form, Form-1 (closed, tag `phase-W5`)
**Delivered:** W5.1 the 20 statuses, stage kinds, status history, automatic checks, the Rule 4(3) clock, request numbers and the tracker (ADR-W-023); W5.2 Buy Form online, at the counter, by pay order and for legacy paper forms, the number on payment, the fee split and the forms-outside-system report (ADR-W-024); W5.3 Form-1 with the Bangla rule, education list, full address, battery, picture-quality checks, signature and the Bangla Schedule I PDF (ADR-W-026). Also in this phase window: the clock-notice fix, the manufacturer-portal fix and the super administrator (ADR-W-025).
**Exit check:** `make ci` green at `f2189e9` (backend 1783 passed / 4 skipped, coverage 94.36 %; frontend 591); `makemigrations --check` clean; citizen (8080) and officer (8090) ports answer; `make simulate-application` runs a new application from the form purchase to COLLECTED (APP-2026-000026).
**Gaps (phase):** booking, inspection screens, Form-4 and the re-inspection are W6.x; the OTP handover is W7.2; straight-through checks and appeals reopening are W7.1; reports' SLA breaches still read `sla_due_on` (W11.1); `FORM_EXPIRY_DAYS` is 0 until DSCC sets a period; which statuses a citizen must not see needs DSCC; the NID-copy OCR hint is only a setting; the PDF is not regenerated with the fitness certificate yet (W6.2); the battery is compared with the manufacturer's record in W6.2; e2e specs are written or updated but `make e2e` has not been run since W2.1; a dev database whose Mushak rows predate the per-payee sequences needs the sequence raised (see Bugs).
**Bugs:** fixed in the phase: lost clock warnings and event-log scans (index replaced by flags), the unreadable hook failure on reverse migrations, a blank officer page from a stale Vite cache (restart or touch the file), the manufacturer pages for staff, an unmasked mobile in the basic details, the sharpness filter border. Found by the exit check and repaired in the dev database only: the treasury Mushak-6.3 sequence was behind rows made before W3.1 introduced per-payee sequences (`MUSHAK63-GOB_TREASURY-2026-27` raised to 26); a fresh database is not affected. Open: none.
**Manual tests (pending, the human):** TODO.md section C: S1–S9, W5.1-1…4, W5.2-1…9, W5.3-1…7, and the older W0–W4 items.

## [Phase W4] — 2026-11-26 — Manufacturers and chassis (closed, tag `phase-W4`)
**Delivered:** W4.1 manufacturer licence rules, capacities (2 or 4 passengers), organisation per manufacturer, portal for models and chassis, Excel/CSV + ZIP-images import into DRAFT, submit; W4.2 verification officer then CRO review per row or batch, returns with reasons, Form-1 search only approved chassis of a licensed manufacturer.
**Gaps:** no first manufacturer admin created with the manufacturer; staff-imported manufacturers have no licence; no photo previews; imports only add; no 30-day licence warning; no SLA or escalation for waiting chassis; Disapproved is final; e2e for W2.1 to W4.2 not written or run; `/audit-phase W4` pending.
**Bugs:** none open.
**Manual tests:** pending, see TODO W4.1 and W4.2 (run `migrate`, `seed_permissions`, `seed_roles --add-missing` first).

## [W4.2] — 2026-11-26 — Chassis approval: DSCC verification, CRO approval
**Added:** the review of submitted chassis in two steps on the chassis rows (ADR-W-022): verification officer (`chassis.verify`) marks rows Verified, Returned or Rejected, the CRO (`chassis.approve`) Approves or Disapproves the verified ones, per row or per batch; reasons are required to return, reject or disapprove; permissions `page.chassis_review`, `chassis.verify`, `chassis.approve` (given to `verification_officer`, `cro`, `dscc_admin`); API `/fleet/chassis-review/`; `fleet 0014` (`review_note`, `verified_by/at`, `decided_by/at`); review page (menu "Chassis review"); events `chassis.batch_verified` and `chassis.batch_reviewed`.
**Changed:** a submission now notifies holders of `chassis.verify` (was `chassis.manage`); the manufacturer's chassis page shows the reviewer's reason; the Form-1 search needs an ACTIVE manufacturer with a valid licence for an available chassis; a returned row that is submitted again goes back to the start of the review.
**Fixed:** nothing outside this sub-phase.
**Gaps:** no SLA or escalation for waiting chassis; photo count only on the review page; Disapproved is final; approving does not re-check the licence; lists capped at 300; e2e for W2.1 to W4.2 not written or run.
**Manual tests:** see TODO W4.2. Result: not done yet. After updating run `migrate`, `seed_permissions` and `seed_roles --add-missing`.

## [W4.1] — 2026-11-26 — Manufacturer portal: licence, capacities, models, chassis batches
**Added:** manufacturer licence rules and the hourly expiry job; allowed seats per manufacturer (`fleet_manufacturer_capacity`); one organisation per manufacturer; the portal (`/fleet/portal/…`): models, chassis drafts (by hand or Excel/CSV with a ZIP of pictures), batches (`fleet_chassis_batch`), submit; chassis fields controller no., speed limiter, horn, speedometer, approval status; settings `CHASSIS_MAX_SPEED_LIMITER_KMH` (25) and `CHASSIS_MAX_HORN_DB` (40); permissions `page.manufacturer`, `manufacturer.chassis_manage`; events `manufacturer.licence_expired`, `chassis.batch_submitted`; screens My models, My chassis, Import chassis list; `make_manufacturer_sample`; ADR-W-020, ADR-W-021.
**Changed:** seats are passengers, 2 or 4, on chassis and vehicle (CHECK constraints; the earlier "seats include the driver" rule is retired); creating a manufacturer needs a licence number and date; Form-1 chassis search finds only APPROVED chassis; staff do not see manufacturers' drafts; manufacturer roles no longer hold `chassis.view`; nginx takes a 210 MB body on the import endpoint only.
**Gaps:** first manufacturer users are made by hand; staff-imported manufacturers have no licence until edited; approval is W4.2; no photo preview; imports only add; no 30-day licence warning; e2e for W2.1 to W4.1 not written or run.
**Manual tests:** see TODO W4.1. Result: not done yet.

## [W3.2] — 2026-11-26 — Refunds, reconciliation, day-close, revenue from payments
**Added:** refunds (`finance_refund`; ask, decide, pay out; VAT included; maker-checker; `REFUND_ENABLED_TREASURY`, `REFUND_REQUIRES_TWO_PEOPLE`); statement reconciliation (`finance_recon_batch/line`, CSV import, matching, exceptions, `make mock-statement`); counter day (`finance_counter_day`, close, verify, lockout); screens Refunds, Reconciliation, Counter day and "Ask a refund" on payments; ADR-W-019.
**Changed:** revenue (Q11, trends, KPI, day totals) is read from SUCCESS payments minus refunds paid out and no longer carries the "interim" label or flag; a payment with a live refund cannot be reversed.
**Gaps:** real statement formats (phase I); refunds are recorded, not sent to a gateway; partial refunds only by API; same statement importable twice; cash refunds not in the drawer total; no pagination on the new lists; no e2e for W3.2.
**Manual tests:** see TODO W3.2. Result: not done yet.

## [W3.1] — 2026-11-26 — Payees and payment channels
**Added:** `finance_payee` (DSCC, Government treasury) on fee types, invoices and Mushaks; `finance_channel` master and the 11 payment buttons (bKash, EkPay, Janata, Dhaka, BRAC, MTB, Community, Shimanto, DBBL Nexus and Card, counter, pay order); pay-order recording (`/finance/payments/pay-order/`); `/finance/channels/` and `/finance/payees/`; permissions `payment.record_dscc` and `payment.record_police`; per-payee Mushak sequence and supplier; payee on receipts and invoice PDFs; payment page with payee, breakdown and channel grid; pay-order form on the counter page; ADR-W-018.
**Changed:** counter, bank-slip, pay-order, verify, reverse and mock-pay need the payee's permission; the Police organisation sees only the treasury's invoices, payments, Mushaks and revenue; the form fee is not subject to VAT by default (the version in force); `/citizen/pay/channels/` also returns the buttons; `seed_fees` seeds payees and channels.
**Gaps:** real adapters for the new channels (phase I); channel logos and the treasury BIN (DSCC data); dashboard feed not payee-scoped; no FINE fee code yet; e2e not run.
**Manual tests:** see TODO W3.1. Result: not done yet. After updating run `seed_permissions` and `seed_roles --add-missing`.

## [W2.2] — 2026-11-26 — Notification matrix, SMS adapter, push placeholder
**Added:** `notify_event` catalogue (auto-registered, completeness test); the notification matrix (API, page, permission `notification.manage`); audiences `ROLE:<code>` and `ORGANISATION:<code>`; SMS provider interface with mock, BulkSMSBD and SendMySMS classes (stubs raise `NotConfigured`); setting `SMS_SENDER_NAME`; `SMS_PROVIDER` / `SMS_TEST_ENGLISH`; mock outbox table and page `/dev/sms-outbox`; PUSH channel, status `PENDING_DEVICE`, `notify_device` and its API; ADR-W-017.
**Changed:** the SMS sender signature is `send(to, text, sender)` (one-time codes and event SMS go through it); a failed provider keeps the message queued with the reason; `/notify/meta/` lists four channels.
**Gaps:** real SMS and push providers (phases I, M); no e2e run for W2.2; a matrix column added in the page is not stored until a cell in it is on; SMS texts copied from in-app text may be long.
**Manual tests:** see TODO W2.2. Result: not done yet.

## [W2.1] — 2026-11-26 — Citizen accounts: email or mobile, OTP, password, one per NID
**Added:** `iam_otp`; contact validators and a disposable-domain list; public APIs for code, sign-up, password reset and the counter set-password link; add the second contact (`/iam/me/contact/…`, `contacts` on `/iam/me/`); officer relink of a citizen account (`person.verify_nid`, reason, audit, sessions ended); account for the owner of a counter application (task `iam.create_counter_account`, setting `COUNTER_ACCOUNTS_ENABLED`); worker task `iam.deliver_message`; citizen pages: register, forgot password, set password, add contact; ADR-W-016.
**Changed:** the citizen client signs in with username and password (no emailed login code); Keycloak sign-in labels; realm `registrationEmailAsUsername` off; `iam_user.phone` unique among citizens; throttle 60/h per address.
**Removed:** `/public/citizen-signup/` and its email-only tests (replaced by the new tests).
**Fixed:** (review) try counter race, timing oracle, Keycloak/DB drift when adding an email, lost counter link, Keycloak 409, relink sessions, token in the address bar.
**Gaps:** sign-in by a second contact only for email; older citizens use "Forgot password"; SMS stays the mock until W2.2; e2e written but not run; counter contact unproven (NID link unverified); unique-phone index needs a duplicate check on real data.
**Manual tests:** see TODO W2.1. Result: not done yet.

## [Phase W1 complete] — 2026-11-25 — Organisations & access (tag `phase-W1`)
**Delivered:** W1.1 organisations, organisation-scoped roles and delegated admins (DB triggers, ceiling, 18 roles); W1.2 versioned master settings split DSCC / Police / System; W1.3 police branding, header user box, two portal origins (citizen 8080, officer 8090).
**Exit check:** `make ci` green (1504 backend, coverage 94.90 %; 537 frontend), e2e 39 passed, `make nginx-test` ok.
**Gaps (phase):** `POLICE_DIVISION` scopes and divisions in the header (W6.1); fees and notification matrix not in the generic settings registry (W3.1, W2.2); Bangla names of areas; two-origin production untried on a server (Keycloak issuer, MinIO CORS); uploaded organisation logos (W4.1); date pickers on plate and card pages.
**Bugs:** none open (reviewer findings of W1.1 and the wizard save race fixed).
**Manual tests pending (human):** W1.1 organisation/role checks, W1.2 settings tabs, W1.3 two-port checks (see each entry).

## [W1.3] — 2026-11-25 — Police branding, header user box, two portal ports
**Added:** two portal origins (dev: citizen `:8080`, officer `:8090`; `CITIZEN_PORT`, `OFFICER_PORT`, `CITIZEN_BASE_URL`, `OFFICER_BASE_URL`); `apps/core/links.py`; dev Nginx `dev.conf.template` + `dev_common.conf`; prod second server block and `nginx.prod.common.inc.template`; `make nginx-test`; `OrgBrand` (police logo and header text), header user box (`headerDetails`); e2e `two-ports.spec.ts`.
**Changed:** QR links, notification links, setup-email redirects and payment return URLs use the portal's own origin; payment return validation accepts both portal origins; Keycloak clients per origin (`configure.sh`); dev CORS/CSRF for both ports; Vite HMR follows the page's port; e2e officer specs on `:8090`, citizen specs on `:8080`; README URLs and config table.
**Fixed:** tests no longer depend on the container's portal URLs.
**Gaps:** two-origin production untried on a server (Keycloak issuer and file links stay on `PUBLIC_BASE_URL`); uploaded organisation logos come with W4.1; police divisions in the header with W6.1; no CSP header exists today.
**Manual tests:** open both ports on laptop and phone, police user sees the logo, `/officer/` on the citizen port jumps to the officer port, a QR code opens on the officer port, a setup email links to the officer port. Result: not done yet.

## [Gap fixes W0.1–W1.2] — 2026-11-25
**Fixed:** wizard saves race (overlapping saves from quick uploads were sent in parallel and an older reply discarded newer edits; now one at a time, newer local edits kept; test); granting a role now applies the permission ceiling; offices are listed to DSCC users and the super admin only.
**Added:** `import_areas --min-confidence`; an effective date for the registration number format (`settings_store.schedule`, `save_format(effective_from)`, `get_format(on)`, date field and scheduled notice on the page).
**Data:** dev DB: areas re-imported with a confidence floor of 0.3 (550 active).
**Finding:** the e2e failures after W1.1 came from the dev stack being recreated mid-run, not from flaky specs; on the restored stack 35 of 36 passed and the one retry was the wizard race above.
**Verification:** `make ci` green (backend 1501 passed, 4 skipped, coverage 94.89 %; frontend 533 passed).
**Gaps still open:** Bangla names of areas; `POLICE_DIVISION` scopes (W6.1); fees and notification matrix in the registry (W3.1, W2.2); date pickers on the plate and card pages; moving `claude-code-autopilot/`, `dist-release/`, `admin_credentials.md` out of the project folder (by hand).

## [W1.2] — 2026-11-25 — Master settings split: DSCC, Police, System
**Added:** versioned `core_setting` (`owner_org`, `effective_from/to`, `reason`, exclusion constraint; migration `core/0011`); `core/settings_registry.py`, `settings_store.py`, `settings_services.py`; `seed_settings` (in `seed_all`); `GET /core/settings/`, `/{key}/history/`, `POST /{key}/versions/` (dated, dry run); permissions `settings.dscc.registration|citizen|licence`, `settings.police.fitness|countersign|assignment`, `settings.system`; settings hub tabs (DSCC, Police, System) with registry-driven forms, history and a dated change dialog; ADR-W-015.
**Changed:** the number format, plate, card, signatory, BIN and chassis-field settings read and save through the store (history per key); `dscc_admin` holds every permission except the Police and System settings; `police_admin` holds the Police settings and no `page.settings`; the settings menu item and route open for any settings permission; organisation admin roles receive new default permissions on every seed.
**Removed:** `Setting.objects.update_or_create(code=...)` as the way to save a setting (use the store).
**Fixed:** none beyond the above.
**Verification:** `make ci` green (backend 1498 passed, 4 skipped, coverage 94.90 %; frontend 532 passed; lint, mypy, migrations check, build); e2e settings, rbac, profiles pass; the full e2e suite was not re-run (still intermittent, W0.1).
**Gaps:** most new keys are recorded, audited and listed but read by later sub-phases (ports W1.3, booking/countersign W6.x, input language W5.3, citizen visibility W5/W7); the structured settings are saved "from today" by their own pages; fees and the notification matrix stay on their own pages; `make e2e` still intermittent.
**Bugs:** none open.
**Manual tests (human):** change a DSCC setting from tomorrow and check history and today's value; sign in as the police admin and see only the Police tab; the DSCC admin cannot see it. Result: pending.

## [W1.1] — 2026-11-25 — Organisations, organisation-scoped roles and admins
**Added:** `iam_organisation` (DSCC, Bangladesh Police, Government treasury, citizens; one per manufacturer later); organisation, `rank_bn/en` on users; `organisation_kind` and `is_org_admin` on roles; scope types `POLICE_DIVISION` and `MANUFACTURER`; 18 default roles (collection_desk, report_viewer, police_admin, police_operator, manufacturer_admin, manufacturer_user are new); permissions `org.user_manage` and `org.manage`; `/iam/organisations/`; header data on `/iam/me/`; `seed_super_admin` (`SUPER_ADMIN_EMAIL` / `SUPER_ADMIN_PASSWORD`, dev and prod compose); `scoping.own_organisation` and `scoping.organisation_queryset`; `apps.iam.testing` helpers; migrations `iam/0008-0010`, `notify/0002`; ADR-W-014; tests: grant matrix, delegation, scopes, audit walker, role-mapping migration, super-admin seeding, form tests.
**Changed:** the Revision R role codes are now reviewer→verification_officer, approver→cro, operator→data_entry_operator, tax_officer→finance_officer, admin→dscc_admin, inspector→police_inspector, traffic_countersigner→police_countersigner, enforcement_officer→case_officer, police→police_viewer (data migration, seeds, policies, notification audiences, dashboard, tests, e2e); users and roles are listed and changed only inside the actor's organisation (super admin: all); staff profile, signature, photo, posting and login-event routes follow; seeded DSCC administrators no longer hold the police chain roles (administrator override); users page and form show organisation and rank.
**Removed:** old role codes everywhere; the dev user `approver.senior` is not recreated.
**Fixed:** none beyond the review findings (profile routes across organisations).
**Review (phase-reviewer ★):** FAIL then fixed (see TODO.md W1.1).
**Verification:** `make ci` green (backend 1482 passed, 4 skipped, coverage 94.90 %; frontend 528 passed; lint, mypy, migrations check, build); e2e after the change: 33 passed, 2 flaky, 1 failed on the first run, the three failing specs (rbac, fleet, payments) pass after `seed_all`; the full e2e suite was not re-run (still intermittent, W0.1).
**Gaps:** `POLICE_DIVISION` scope unusable until W6.1; `dscc_admin` still has every permission until W1.2; migration 0009 ends police-role assignments of mixed DSCC accounts; offices are not organisation-scoped (reference data); e2e still intermittent; existing environments must re-run `seed_all` and restart `worker` and `beat`.
**Bugs:** none open.
**Manual tests (human):** police admin creates an inspector and is refused a DSCC user; super admin from `.env` signs in. Result: pending.

## [W0.2] — 2026-11-25 — Re-baseline the docs to Revision W
**Added:** ADR-W-001…013; `DATABASE.md` §3 (as built, real table names) and §4 (W design tables marked `[W<id>]`); Revision W sections in BUSINESS_RULES §11, RBAC §9, API §14, SECURITY §11, WORKPLAN, GLOSSARY, ABOUT; the W sub-phase list in TODO.md; migrations `core/0010_w02_retire_rules` and `fleet/0012_w02_drop_qrtoken_signature` (both reversible).
**Changed:** superseded markers on R6.1, R7.1, P4.3, P5.4, P5.5, P6.x, P8.x, P9.x; AGENTS.md gets the Revision W line; chassis records now require a seat count (2–… as before, 1–12 check; manufacturers' 2/4 in W4.1); the application invoice is form + registration fee only (11,615 with VAT for 4 passengers) and a yearly renewal is the renewal fee only (5,750); e2e specs follow.
**Removed:** `QR_SIGNING_PRIVATE_KEY` (settings, compose, `.env` examples, `gen-secrets.sh`, docs) and `fleet_qrtoken.signature`; rules `SEAT_CAPACITY_DEFAULT`, `FIRST_ISSUE_PRINT_FEES`, `RENEWAL_INCLUDES_PRINT_FEES` (rows, schemas, fixture, code); dev role `senior_approver` and user `approver.senior` from `seed_dev_users`; `claude-code-autopilot/` and `_merge/` from git.
**Fixed:** none in product code beyond the retirements.
**Verification:** `make ci` green (backend 1432 passed, 4 skipped, coverage 94.91 %; frontend 525 passed; lint, migrations check, build); migrations reversed and re-applied (`migrate fleet 0011`, `migrate core 0009`); e2e billing, citizen-apply and approvals pass after restarting worker and beat; the full e2e suite was not re-run (still intermittent, see W0.1).
**Gaps:** old sections of the changed docs are kept as history until their sub-phase rewrites them; the dev DB still has the old senior role; e2e is intermittently red (W0.1); `claude-code-autopilot/`, `dist-release/`, `admin_credentials.md` should be moved out of the project folder by hand.
**Bugs:** found and fixed: `seed_dev_users` decorator slip; the Celery worker must be restarted after this change (it held the deleted rules in memory). None open.
**Manual tests (human):** read ABOUT.md and the ADR list and confirm they match the decisions. Result: pending.

## [W0.1] — 2026-11-25 — Clean baseline, data reset, area list
**Added:** `make setup-dev` (pre-commit in `.tools/`, git-ignored); `import_areas` management command (`--dry-run`, `--skip-invalid`) and `skip_errors` in the area import service; e2e: global setup waits for the sign-in token and fails loudly; ADR-W-000.
**Changed:** `purge_demo_data` removes every garage, the SAMPLE manufacturers/models/chassis/batteries and restarts all number series; also handles NID checks and staff photo/signature files; Playwright runs with one worker (the specs share one officer, inbox and bell); e2e specs updated to the current behaviour: print fees and 15 % VAT in the application invoice (11,845) and the fitness fee (1,150), `paid_ref` is the payment number, mock checkout path built from the payment number, full NID shown to holders of `person.view_full_nid` (R2.2), admin holds every permission (ADR-R-020), chassis list first with a manual-entry button and the approver's chassis decision (R3.2), area required for every new person (R1.3).
**Removed:** `make seed-demo` (back with W12.1); e2e checks of the retired public verify page.
**Fixed:** garage create / counter submit returned HTTP 500 (`GAR-000001` collision after a purge); purge failed on `person_nid_check` and staff signature files; e2e global setup never created the E2E area.
**Data:** dev database purged, masters re-seeded, 630 areas imported from `docs/geo/derived/areas_draft.xlsx` (21 rows skipped: 2 repeats, 19 without a ward).
**Verification:** `make ci` green (backend 1435 passed, 4 skipped, coverage 94.92 %; frontend 525 passed; lint, migrations, build); e2e: NOT fully green: 32 passed, 2 flaky, 2 failed in the last full run (intermittent, each spec passes alone); details in TODO.md.
**Gaps:** skipped area rows and OCR-like area names need the human's clean-up; areas have no Bangla names; reviewer session not run (self-checked, not ★); `docs/images/*` changes belong to the human.
**Bugs:** none open in the product code; e2e is intermittently red in the full serial run (first failure differs per run: counter application, citizen apply), each spec passes alone.
**Manual tests (human):** area pick fills ward and zone; Settings → Geography → Areas list; counter application with a new garage. Result: pending.

## [Session 2026-11-24] — summary of the other work done

Closed phases R2, R3, R4 (tags `phase-R2`, `phase-R3`, `phase-R4`). Admin role holds every permission; `seed_admins` and the `seed-admins` compose service create `SEED_ADMIN_EMAILS` (default `shiblyahmed28@gmail.com`, `sis.sumon@gmail.com`) with admin and approval-chain roles (DEPLOY.md, README, ADR-R-020). Vehicle capacity comes from the chassis seats with no 2-or-4 limit (migration `fleet/0009`). Add-chassis dialog marks required fields; the vehicle tab shows all chassis details after a pick. Sample BIN `1234567890101` set in the dev database only. Execution order changed by the human to R5.1 → R5.2 → R5.3 → P4.2 → P4.3 so the plate and card PDFs can be demonstrated first.

## [Snapshot] — 2026-11-24 — before Phase R07

Git tag `snapshot-2026-11-24-pre-R07` on commit `a4919ea` (P4.2 done): 28 of 41 sub-phases, phases 0–3 and R2–R5 closed, backend 1429 tests, frontend 525 tests, lint and migrations clean. The human will change the payment rules in a new phase **R07**; `ABOUT.md` records how payments work today. **Gaps:** unchanged from P4.2 (no real channel, no PDF attachment in e-mail, reversal does not call the provider, e2e E11 not run, `make ci` stops at the missing `pre-commit`). **Bugs:** none open. **Manual tests pending (human):** the P4.2, R5.2 and R5.3 lists.

## [P4.2] — 2026-11-24 — Payment channels

**Added:** `finance_payment` and `finance_receipt` (migration `finance/0009`); `PaymentGateway` interface with a **mock** gateway (hosted checkout: Success / Fail / Cancel / Delay), manual cash/bank, and bKash, Nagad, SSLCommerz and Rocket adapters that are structure-only (`TODO(PAYMENT-DOCS)`, off unless `PAYMENT_<CHANNEL>_ENABLED=true` with credentials; Rocket routes through SSLCommerz by default); `finance/payments.py` (start, return, callback, `confirm_with_query`, `apply_success`, cash, bank deposit and verify, reversal, poller `finance.poll_payments` every 5 minutes, late-SUCCESS recovery); receipts `RCP-YYYY-NNNNNN` with a bilingual PDF and a masked public verify page; staff and citizen API; notifications `payment.received/failed/reversed/mismatch`; citizen Pay page (channel cards, bank slip), return page with polling, My payments; officer Payments list (filters, requery, verify, reverse, provider data without secrets) and Counter payment; `docs/integrations/PAYMENTS.md`, ADR-024, e2e E11 (written, not run).
**Changed:** every settlement (the old `mock_pay`, counter receipt, online, bank) now creates a payment row and a receipt and ends in `apply_success` → `invoices._settle` (the paid hooks, Mushak-6.3 and cycle recompute are unchanged); `Invoice.paid_ref` is the payment number and the paper receipt number is `Payment.reference`; a paid online application invoice submits the application through a hook and a failed submission never undoes the payment; reversal hooks cancel the Mushak-6.3 and recompute the cycle; the citizen dues page links to the Pay page; production compose defaults to `PAYMENT_MODE=live`.
**Review (phase-reviewer ★, FAIL then fixed):** high: an unauthenticated return URL could cancel a pending payment (the hint no longer ends a payment; late SUCCESS on a given-up payment is recorded as `LATE_SUCCESS` and alerted); production defaulted to the mock gateway (prod refuses `PAYMENT_MODE=mock` unless `PAYMENT_ALLOW_MOCK=true`; `get_gateway("MOCK")` only in mock mode); open redirect via a backslash in the return URL (urlsplit check, staff `return_url` input removed). Medium: stale paid attempt rolled back; optional merchant reference; idempotency race (re-check under the lock); spoofable client IP; incomplete secret scrubbing; same-person slip verification (maker-checker, amount re-check); unchecked slip file; NULL payer matching; separate throttle scope for the public receipt; rejected slip frees its number; Q-based filters.
**Gaps:** no real adapter is written (no merchant accounts or documentation; contract tests skipped until recorded sandbox fixtures exist); Rocket route open; the receipt e-mail carries a link, not the PDF (no attachments in notify); reversal does not call the provider (refunds are P4.3) or reopen a submitted application; e2e E11 not run (Playwright image offline); the prompt's "E7" is the old numbering (the existing E7 is the P3.4 registration test, P4.2 is E11); sandbox payment not tested (no credentials); `make ci` stops at the missing `pre-commit`.
**Verification:** lint clean; migrations check clean; backend full run 1422 passed + 7 failures (tests pinned to the old mock/counter `paid_ref`, the purge table list, the prod settings import) fixed and re-run green; frontend 525 passed; build green.
**Bugs:** none open. **Manual tests (pending, human):** pay through every mock channel with Success / Fail / Cancel / Delay (Delay resolves after about a minute); counter cash and its receipt; a bank slip verified by a second person; reverse one payment; check Mailpit for the payment e-mail.

## [Phase R5] — 2026-11-24 — closed (tag `phase-R5`)

R5.1 number format and Bangla calendar, R5.2 licence plate, R5.3 registration card. Exit gates: lint (ruff, mypy, eslint, tsc, prettier) clean, migrations check clean, `fleet/0011` reverses and re-applies, backend 1375 and frontend 514 tests green.
**Gaps:** plate size and artwork and the card rules text await DSCC confirmation; CR80 rules print at about 4 pt; no image-diff snapshots; e2e not run; `make ci` stops at `pre-commit` (not installed on this host); fee-band boundary (more than 2 passengers) still in code. **Bugs:** none open (capacity "2 or 4", admin-on-tasks and the empty signatory dropdown were fixed during the phase). **Manual tests pending (human):** R5.1 number format and two issuances; R5.2 print plate on A5 and scan QR; R5.3 A6 double-sided, CR80 proof, correct the draft rules; sample signatures replaced by real ones before production.

## [R5.3] — 2026-11-24 — Registration card PDF

**Added:** two-page card (front, rules on the back) in A6 and CR80 portrait: header, owner photo from the application, serial (application number), registration number, vehicle type and seats, name, father, mother, **full NID**, ward, address, expiry dates (both calendars), owner QR, hologram circle, signatory; `fleet/card_settings.py` (colour `#F4EE9A`, size, dates, crop marks, rules text with a stdlib sanitiser and a Gazette-based DRAFT default with rule numbers); `workflow/card_print.py`; endpoints `card-status`, `card-fee-invoice`, `print-card`, `card-pdf`, `card-settings/` (+ `preview/`), citizen `/citizen/vehicles/{id}/card/`; permissions `registration.print_card`, `settings.card_manage` (catalogue 99); officer print panel for the card, Settings → Registration card (rules editor, live preview, draft and too-long warnings), citizen "Download the card"; `seed_sample_signatures` (dev) gives the seeded administrators a generated sample signature and sets them as signatories; ADR-R-023.
**Changed:** the print gate is shared by plate and card (`PrintKind`); `fleet_document_print` is unique on `(invoice, doc_type)` so one renewal invoice pays for a plate and a card (migration `fleet/0011`).
**Gaps:** the rules text is a DRAFT (DSCC to confirm; ABOUT.md, TODO.md); CR80 rules print at about 4 pt (text cannot be larger on 54 × 85.6 mm: shorten the rules if that is too small); CR80 fit is an estimate, not a measurement; no image-diff snapshot; the owner photo is the application PHOTO only (changes come with R6.1); e2e not run; `make ci` still stops at the missing `pre-commit`.
**Bugs:** found and fixed while building: card URLs were not wired at first (caught by tests). None open.
**Manual tests (pending, human):** print the A6 card double-sided and check front/back alignment; switch to CR80 and print a proof; read the drafted rules in Settings → Registration card, correct them and save; with the sample signature, print a plate and a card.

## [R5.2] — 2026-11-24 — Licence plate PDF

**Added:** DSCC yellow licence plate (Bangla, A5 landscape by default; application number, logo, login-only QR from the vehicle token, original e-rickshaw icon `docs/images/erickshaw-icon.svg`, green band, website, red number line, expiry dates in both calendars, hologram circle, signatory block); `fleet_document_print` (migration `fleet/0010`); `fleet/plate_settings.py` and Settings → Licence plate (colour, A5/A4/custom size, label, dates, live PDF preview); `workflow/plate_print.py` (gate, print-fee invoice, print record, audit); endpoints `print-status`, `print-fee-invoice`, `print-plate`, `plate-settings/` (+ `preview/`); permission `settings.plate_manage` (catalogue 97); print panel on the registration card; ADR-R-022.
**Changed:** the plate is no longer made at issuance or by "regenerate"; `plate-pdf` serves the latest print (404 before the first); the plate sheet and `PLATE_SIZE_MM` are removed; citizens download the latest printed plate only; `purge_demo_data` includes the print table; unused `fleet/plates.py` removed.
**Fixed (asked by the human):** "Passenger capacity must be 2 or 4" on Review and Submit (`fleet.create_vehicle` still limited to 2 or 4; any capacity of at least 1 now); admin and super admin now act on every approval task ("This task is not assigned to you" no more).
**Gaps:** plate size and artwork still need DSCC's confirmation (A5 default is a proposal); the application-number text is the system number (`APP-…`), DSCC may want a different one; pypdf drops some Bangla conjuncts so PDF text tests compare digits, dates and the number only; the PNG snapshot test checks colours at fixed points rather than an image diff; the approved-model master keeps its 2-or-4 rule; e2e not run.
**Bugs:** none open. **Manual tests (pending, human):** print on A5 paper and scan the QR with a phone (it opens the login page); change colour and dates in Settings → Licence plate and reprint; as admin, open a task that is not yours and approve it; save Review and Submit with a 5-seat chassis.
**Also fixed:** Settings → Signatory showed an empty dropdown because only staff with an uploaded signature are listed and nobody had one; the page now lists all staff (those without a signature greyed out) and explains how to upload one.
**Verification:** the R5.1 baseline backend run was stopped when R5.2 work began; after the work: lint, migrations check, backend 1366 passed at 95.08 %, frontend 512 passed, build green. `make ci` itself stops at the missing `pre-commit` on this host.

## [R5.1] — 2026-11-24 — Number format and Bangla calendar

**Verification note:** committed at the human's request while the final full backend run (`make test-be-ci`) was still running; lint, migrations check, frontend (508 passed) and the targeted backend suites (fleet, workflow, iam, reports, core) were green. **Run `make test-be-ci` once before starting R5.2.**

**Added:** `fleet/numbering_format.py` (settings, formatter, preview, search tokens, global serial), `core/bangla_calendar.py` (`format_date_bn`, `format_gregorian_bn`), permission `settings.number_format_manage` (catalogue 96), API `/fleet/number-format/` (+ `preview/`), page Settings → Registration number with live preview and the card label setting, `chassis_info` in the vehicle step and a read-only "Chassis details" block in the vehicle tab.
**Changed:** issuance builds the number from the setting (ward of the application's registration area, one global 5-digit serial, refusal at the limit); registration search is by parts of the number (bn/en digits, any separator) and a chassis match is kept; tests that pinned `…-GA-0001` now expect `…-GA-01-00001`.
**Fixed:** nothing outside scope. **Gaps:** the plate PDF still shows the old 4-digit serial layout until R5.2; no DB unique constraint on the global serial (the sequence guarantees it; a constraint would clash with legacy rows); `looks_like_number` can treat a dashed chassis number as a number, the chassis match is kept so nothing is lost.
**Review (phase-reviewer):** fixed: length and shrink validation of the format, serial rollback/concurrency tests, audit rows in `seed_admins`, local date in preview. Reviewer items kept as gaps: the fee-band boundary (more than 2 passengers pays the 4-passenger fee) is in code, not in `core_regulatory_rule`, and needs DSCC confirmation; migration `fleet/0009` cannot be reversed once a vehicle has a capacity other than 2 or 4; `plates.looks_like_plate`/`normalise` are now unused (remove in R5.2); a single-part search term (`00001`) only searches chassis numbers; `ZONE_NUMBER` renders 0 for a zone without a number; `seed_admins` defaults to the two named emails by the human's decision, so a production deployment must set `SEED_ADMIN_EMAILS` if that is not wanted. The plate PDF still prints the old layout until R5.2.
**Manual tests (pending, human):** change the format to number mode without prefix, preview, set it back; issue two registrations and see 00001 and 00002.

## [Phase R2 + R3 + R4] — 2026-11-24 — closed

**Delivered:** R2 staff profile and signatory, police role with login-only QR, document viewer; R3 manufacturer and chassis master with Excel import, chassis selection in applications, mock NID portal with Verify NID; R4 VAT and Tax engine, Mushak-6.3 and VAT reports. Also in this stretch: admin holds every permission, seeded administrators, capacity from chassis seats.
**Exit check:** full backend run 1338 passed, 1 failed (Mushak role test, fixed afterwards), coverage 95.0 %; after the later seat-capacity change the fleet, finance and workflow suites were re-run (114 + 437 passed); frontend 505 passed; `make lint` and `make check-migrations` clean. e2e not run.
**Gaps:** refund VAT in the summary until P4.3; reports and dues filters offer capacity 2/4 only; e2e not run in this phase.
**Bugs:** none open. **Manual tests pending (human):** R3.1-R4.2 checks listed per sub-phase in TODO.md.

## [R4.2++] — 2026-11-24 — Capacity from the chassis

A chassis is no longer refused for its seat count: capacity = seats - 1 (min 1), any number; fee bands <=2 / >2 passengers; migration `fleet/0009_vehicle_capacity_positive` (reversible while no vehicle has a capacity other than 2 or 4... forward only data-safe). Tests rewritten from "3 is refused" to "0 is refused", plus an any-seat-count test. **Gaps:** reports and dues filters still offer capacity 2/4 only; approved models still 2 or 4.

## [R4.2+] — 2026-11-24 — Admin gets every permission; seeded administrators

**Built:** role `admin` holds all 95 permissions and `seed_roles` keeps `admin` and `super_admin` complete; command `seed_admins` and compose service `seed-admins` (dev and prod) create `SEED_ADMIN_EMAILS` (default `shiblyahmed28@gmail.com`, `sis.sumon@gmail.com`) as `admin` + approval-chain roles, all zones, setup email from Keycloak; `make seed-admins`; Add-chassis dialog marks required fields (`1e56df3`); two settings tests made independent of `.env`. Docs: DEPLOY.md §4/§6/§11.7, README, RBAC.md, ADR-R-020.
**Tests:** `test_seed_admins.py` (3), admin/super_admin completeness, replaced "admin has no finance or approval actions".
**Gaps:** the approval engine still needs the step's role code (so the chain roles are granted to the seeded admins); segregation of duties for admin is gone by decision. **Manual tests:** run `docker compose up -d`, check `docker compose logs seed-admins`, open the setup mail in Mailpit, sign in at `/officer/`.

## [R4.2] — 2026-11-24 — Mushak-6.3 and VAT reports

**Built:** `finance_mushak63` (migration `0008_r42_mushak63`); `finance/mushak.py` issues the document from a paid hook inside the paid transaction, gap-free serial per fiscal year (`MUSHAK63-<fy>`), cancel with reason, PDF (Bangla, BIN-pending watermark, signatory block, amount in words) made after commit and regenerable, register queryset scoped by zone, VAT summary, CSV/Excel export (formula-guarded); BIN and supplier settings (`finance.tax_manage`); permissions `finance.mushak_view`, `finance.mushak_cancel`; endpoints `/finance/mushak/…`, `/finance/vat-summary/`, `/finance/mushak-settings/`, `/citizen/invoices/{id}/mushak/`; `test_pay_invoice --last` dev command; officer page `/mushak` (register + VAT summary), BIN card in Settings → VAT and Tax, citizen download button; bn/en strings.
**Tests:** `finance/tests/test_mushak.py` (20: serial, rollback gives the number back, 8 parallel payments, 30 Jun → 1 Jul Dhaka rollover, cancel, PDF content, scope, summary arithmetic, export, permissions, citizen), `features/finance/mushak.test.tsx`.
**Gaps:** `refund_vat` in the summary is 0 until P4.3; Reviewer accepted gaps: invoices with no VAT (exempt fee types) get no Mushak-6.3 by design (confirm with DSCC); invoices paid before R4.2 have none (no backfill); the summary's `refund_vat` is wired in P4.3; export has no row cap. (refund records); no scheduled/e-filing export to NBR; PDF signature image optional.
**Bugs:** none open. **Manual tests:** pay an invoice with `docker compose exec backend python manage.py test_pay_invoice --last`, open `/officer/mushak`, set a BIN in Settings → VAT and Tax, regenerate, check the watermark is gone (result: pending the human).

## [R4.1] — 2026-11-24 — VAT and Tax on every fee
### Added
- `finance_tax_setting`: VAT rate (default 15 %), labels, Tax as a percentage or a fixed amount per unit (default **0**, hidden while zero unless the setting says to show it), effective-dated and never edited in place (same versioning as fees and rules, exclusion constraint, super admin only for back-dating). Settings → **VAT and Tax**: rates in force, history, a change with the server's dry-run summary, and a calculator.
- Every fee type has `vat_applicable` / `tax_applicable` (default on; editable on Settings → Fees). New fees `PLATE_PRINT` 100, `CARD_PRINT` 100 and `OWNER_INFO_CHANGE` 1,000 in master settings; settings `FIRST_ISSUE_PRINT_FEES` and `RENEWAL_INCLUDES_PRINT_FEES` (both on) add the plate and card print lines to the registration invoice and to each yearly renewal invoice.
- `finance/tax.py`: one calculation for quotes and invoices (HALF_UP to whole taka, `Decimal` only): a 1,000 fee shows VAT 150 and total 1,150; with Tax 15 % total 1,300. Each invoice line stores the rates, labels and amounts it was issued with and the invoice stores `vat_total`, `tax_total`, `show_tax`; database CHECKs keep the totals honest, so changing the setting later never alters an issued invoice. `refund_breakdown()` splits a refund into fee, VAT and Tax (for P4.3).
- API `/finance/tax/`, `/finance/tax/versions/{id}/`, `/finance/tax/preview/`, `/finance/quote/`; fee quote with VAT and total; permission `finance.tax_manage` (admin; catalogue 93).
- Citizen payment and application screens show base, VAT (rate), Tax (only when charged) and **Total payable (VAT incl.)**; the invoice PDF has the same breakdown in Bangla and English.
### Changed
- Invoice totals everywhere include VAT; the application-stage invoice is now `(100 + 10,000 + 200 print) + VAT = 11,845`, a renewal `(5,000 + 200) + VAT = 5,980`. Existing tests updated for the new totals; `seed_fees` now also creates the default tax setting; the rules seed has 26 rules.
### Database (migrations: finance/0005_r41_vat_tax, 0006_r41_tax_exclusion, 0007_r41_default_tax_setting)
### Docs
- DATABASE.md, API.md, RBAC.md, BUSINESS_RULES.md, DECISIONS.md (ADR-R-018), ABOUT.md.
- **Gaps:** Tax stays 0 until DSCC finance confirms a legal basis; `refund_breakdown` is not wired yet (P4.3); revenue reports still sum amounts that now include VAT (VAT reports are R4.2); no staff invoice detail screen (the PDF has the breakdown); the citizen dues list shows balances without a breakdown; `OWNER_INFO_CHANGE` is billed from R6.1; e2e not written/run; Bangla wording needs native review.
- **Bugs:** one found and fixed during tests (print fees alone made an application "fee due"); none open.
- **Manual tests (pending, human):** change VAT to 10 % from tomorrow and check today's quote is still 15 %; set Tax to 15 % and back to 0 %; read one invoice PDF in Bangla.

## [R3.3] — 2026-11-24 — Mock NID portal and "Verify NID"
### Added
- `nidmock/`: a separate Django project that stands in for the Election Commission service (dev/demo only, not in the production stack): own database `nidmock`, own admin login, `X-API-Key`, records with Bangla/English names, parents, date of birth, addresses and ACTIVE/BLOCKED status (no photo), Excel/CSV import (all or nothing), 200 synthetic seed records, rate limit. **Synthetic only:** every NID must start with 999 (refused everywhere unless `NIDMOCK_ALLOW_ANY=true`). `POST /nidmock/api/v1/verify/` answers VERIFIED, PARTIAL (with the differing fields), NOT_FOUND or BLOCKED; names are compared without case, punctuation, honorifics (Md., Mst., মোঃ, মোছাঃ, Mohammad variants) and extra spaces, the date of birth exactly, NID digits in Bangla or English.
- Compose service `nidmock` (profile `nidmock`, also in `app`/`backend`), Nginx `/nidmock/`, `infra/postgres/init/02-nidmock.sh`, `make nidmock-up`, `nidmock-seed`, `nidmock-admin`, `nidmock-test`.
- Main system: `integrations/nid` `MockNidPortalChecker` (settings `NID_VERIFY_PROVIDER`, `NIDMOCK_URL`, `NIDMOCK_API_KEY`, timeout), `person_nid_check` (history; result and differing field **names** only), permission `person.nid_verify` (catalogue 92), endpoints on persons, applications and the counter wizard, and the **Verify NID** button with its result (NID verified / Partially matched with a table / NID not verified / blocked) on the application review, the counter person step and owner, driver and vehicle-owner profiles. VERIFIED fills the existing "NID checked" mark. Advisory: it never blocks.
### Changed
- The `db` service in `docker-compose.yml` gets `NIDMOCK_DB_PASSWORD` (its container is recreated once; the volume is kept); `.env.example` and the README config table list the new variables.
### Database (migrations: person/0005_r33_nid_check; the mock portal has its own `records/0001_initial` in its own database)
### Docs
- `nidmock/README.md`, API.md, DATABASE.md, RBAC.md, SECURITY.md, DECISIONS.md (ADR-R-017), README.
- **Gaps:** the owner-information-change application (R6.1) is not built, so its button waits for R6.1 (the service function is ready); e2e not written/run (Playwright image offline); no mock portal in the production stack by design; the entered-versus-on-record table shows only right after the check; no real EC adapter (P9.2); Bangla wording needs native review.
- **Bugs:** none open.
- **Manual tests (pending, human):** `make nidmock-up`, `make nidmock-admin`, `make nidmock-seed`; add a record at `http://localhost:8080/nidmock/` and check it from an application with exact data, one wrong name and an unknown NID; stop the portal and check the "service unavailable" message.

## [R3.2] — 2026-11-24 — Chassis selection in applications
### Added
- Vehicle step: search the DSCC chassis list (4+ characters of a chassis or motor number, counter and citizen wizards) and pick an available chassis; the vehicle data is filled **on the server** from the record (numbers never taken from the client). Used, reserved and blocked chassis are listed with a clear reason; chassis whose seats − 1 is not 2 or 4 cannot be picked. "Chassis not found: enter it manually" keeps the old form.
- Lifecycle: submit reserves the chassis under a row lock (a second application fails with `CHASSIS_NOT_AVAILABLE` and its whole submission rolls back), rejection and withdrawal free it, the issuance transaction marks it USED (and fits its initial battery on the vehicle), an overturned appeal reserves it again or flags the application.
- Master setting `CHASSIS_FIELDS_EDITABLE` (Settings → Chassis information; off by default): with it on, colour, year, capacity, battery and model can be changed after selection; every change is audited with before and after, stored on the vehicle and shown to reviewers as "edited after selection". The numbers stay locked.
- Manual entries are refused when they match the master, flagged `CHASSIS_NOT_IN_MASTER`, shown to approvers in a red banner with the typed data; the final approval asks "Add this chassis to the master?" (Yes: choose the manufacturer, a USED record is created; No: a reason), recorded on the application.
- Vehicle profile: chassis origin badge, the manufacturer's chassis photos next to the owner-provided photos, edits badge.
### Changed
- `workflow` test factory `vehicle_new` now picks a chassis from the master by default (manual entries use `manual=True`); the flag set of the duplicate-number test gained `CHASSIS_NOT_IN_MASTER`; the vehicle profile key set gained `chassis`.
### Database (migrations: fleet/0008_r32_vehicle_chassis_link, workflow/0007_r32_chassis_decision)
### Docs
- API.md, DATABASE.md, RBAC.md, BUSINESS_RULES.md, SECURITY.md, DECISIONS.md (ADR-R-016: seats include the driver, decided by the human).
- **Gaps:** e2e not written/run (Playwright image offline); no expiry hook (no EXPIRED state); a re-application for a chassis whose vehicle was left by a rejected application is flagged as a duplicate and creates no second vehicle (existing duplicate rule); Bangla wording needs native review.
- **Bugs:** three found and fixed during tests (stale vehicle instance after linking; approver's answer overwritten by the engine's save; duplicate-vehicle check missing for master picks); none open.
- **Manual tests (pending, human):** citizen application on a phone with a master chassis; counter application with a manual chassis, approve and add to the master; turn on the editable setting, edit the colour, check the audit and the badge.

## [R3.1] — 2026-11-24 — Manufacturer and chassis master
### Added
- Chassis master: `fleet_chassismaster` (chassis and motor numbers stored **normalised and unique**: case, spaces, dashes and Bangla digits ignored; the typed text is kept), statuses AVAILABLE / RESERVED / USED / BLOCKED with database CHECKs, edit lock (RESERVED and USED take remarks only), block with a reason, delete only while AVAILABLE, never reused (a number that is already a vehicle cannot enter the master). Seat capacity defaults from the new rule `SEAT_CAPACITY_DEFAULT` (3).
- Batteries: `fleet_battery` (initial battery of a chassis, or a replacement), `fleet_vehiclebattery` (history, one current set per vehicle), `fleet_chassisphoto`, `fleet_chassisimportbatch`. Services `reserve_chassis`, `release_chassis`, `mark_chassis_used` (also fits the initial battery on the vehicle) are ready for R3.2.
- API `/fleet/chassis/` (list/search/filter, create, edit, delete, block, unblock, photos, template, import dry run/apply, batches, rollback) and `/fleet/vehicles/{id}/batteries/`, `/replace-battery/`; permissions `chassis.view`, `chassis.manage`, `chassis.import` (catalogue 91).
- Excel/CSV import: template with an instructions sheet, every error listed by row (duplicates in the file or database, unknown manufacturer with an option to create it, bad year/seats/battery values), applied as one batch, rolled back while every row is still AVAILABLE. `manage.py make_chassis_sample` writes a two-manufacturer, 200-row sample file for the manual test.
- UI: Settings → Chassis information (list with status chips and filters, detail with battery and photos, add/edit, block/unblock, import dialog) with its own sidebar entry for `chassis.view`; manufacturers form with code, phone, email and contact person (no licence); battery history and "Replace battery" on the vehicle profile.
### Changed
- `fleet_manufacturer`: `code`, `phone`, `email`, `contact_person` added; licence columns stay optional and are hidden in the UI.
- Rule seed now has 24 rules; the police role also holds `chassis.view` (read only).
### Database (migrations: fleet/0007_r31_chassis_master)
### Docs
- DATABASE.md, API.md, RBAC.md, BUSINESS_RULES.md, DECISIONS.md (ADR-R-015).
- **Gaps:** e2e not written/run (Playwright image offline); manufacturer chassis photos are not yet on the vehicle profile (R3.2 links chassis and vehicle); chassis seats allow 1-12 while the vehicle table still allows 2 or 4 (R3.2 reconciles); no Django-admin pages for the new tables; Bangla wording needs native review.
- **Bugs:** one found and fixed during tests (seat capacity 0 silently became the default); none open.
- **Manual tests (pending, human):** generate and import the sample file (dry run, apply, roll back, apply again); block and unblock a chassis; replace a vehicle's battery and read the history; check the list as reviewer and police (no add/edit buttons).

## [R2.3] — 2026-11-24 — Document and photo viewer
### Added
- `DocumentViewer` (shared): images zoom/rotate/fit, PDFs in the browser viewer, next/previous with buttons and arrow keys, "open in new tab"; `DocumentGallery` thumbnails. File link `GET /core/files/{id}/url/?inline=1` returns the type and name and asks for `Content-Disposition: inline` (5-minute signed link). Permission `document.view` (all staff roles, any zone; catalogue 88).
- Wired into the application detail page, the approval task screen (documents first, with verify buttons beside View), and the owner, driver and vehicle profiles (Documents sections; vehicle photos grouped "Owner provided"); owner/driver header photo = the PHOTO of the latest issued application, else the person's photo (profile payloads `documents`, `photo_file`, `photo_source`).
### Changed
- File access for person documents, vehicle photos and application documents no longer depends on the page permission or the zone.
### Database
- none.
### Docs
- API.md, RBAC.md, SECURITY.md.
- **Gaps:** the "Manufacturer" photo group waits for R3.1/R3.2; the citizen portal has no viewer yet (citizens still open files through their own download links); the task screen puts documents first rather than in a tab; e2e not run/written (Playwright image offline); thumbnails fetch one signed link per file (fine for tens of files).
- **Bugs:** none open.
- **Manual tests (pending, human):** approve an application by looking only at its documents inline (desktop and phone); open an owner profile and a vehicle profile as `police@dscc.local` from another zone and see photos.

## [R2.2] — 2026-11-24 — Police role, login-only QR links, 30-day sessions
### Added
- QR = `{PUBLIC_BASE_URL}/q/{token}` (opaque, no data, no signature). `fleet_qr_token` has `target_type` (VEHICLE plate / OWNER card) and `target_id`; owner tokens on demand (`fleet.qr_services.owner_token`, card printing is R5.3). Resolver `GET /api/v1/qr/{token}/resolve/` (sign-in required; staff with the new `profile.view_via_qr` get the profile path, citizens a neutral note, unknown and revoked tokens an identical 404; 60/min/user) and `ops_qr_resolution` log. Officer-app page `/q/:token`; Nginx redirects `/q/<token>` to `/officer/q/<token>`.
- Role `police` (view owner and vehicle profiles in all zones, full NID, no writes), dev user `police@dscc.local`; permission `profile.view_via_qr` (catalogue 87) for every role that opens profiles (not the auditor).
- Keycloak: Remember Me with 30-day lifespans, client `officer-long` (police, same MFA flow), disabled PKCE client `officer-mobile`; `make kc-config` now creates/repairs them on an existing realm; backend accepts both `azp` values.
### Changed
- Holders of `person.view_full_nid` see the full NID at once (no reason dialog); `reveal-nid` takes an optional reason (still audited).
- **Retired:** `/public/verify/*` and `/public/qr-public-key/` answer 410; the `/verify` placeholder app, `VerifyLayout`, `QR_VERIFY_BASE_URL`, Ed25519 signing of QR codes (`QR_SIGNING_PRIVATE_KEY` stays configured but unused).
### Database (migrations: fleet/0005_r22_qr_targets, fleet/0006_r22_qr_targets_backfill, ops/0003_r22_qr_resolution)
### Docs
- API.md, SECURITY.md, DECISIONS.md (ADR-R-004/005 as built), RBAC.md, README, BUSINESS_RULES.
- **Gaps:** the 30-day session is configured but not proven on a real server (needs the human); any staff member can tick Remember Me (Keycloak cannot limit it by role); owner/card QR is created on demand only: nothing prints it until R5.3; the field scan app still reads vehicle tokens only; `QR_SIGNING_PRIVATE_KEY` can be dropped from production config later; e2e not run (Playwright image offline); the full-NID reveal is still audited (see ADR-R-005 note).
- **Bugs:** none open. Review (phase-reviewer) findings fixed: stale e2e verify test, API types regenerated, citizen client session cap restored, police role pinned to an exact set (no mobile), unused `VerifyThrottle` removed, docs that still called the Ed25519 key critical, 30-day-session risk and token-liveness note written into SECURITY.md.
- **Manual tests (pending, human):** `make dev-https`; open a plate QR with a phone camera, sign in, land on the vehicle profile; sign in as `police@dscc.local` (first visit `/officer/?long=1`) and try to edit; scan a card QR as a citizen; confirm the 30-day session in Keycloak.

## [R2.1] — 2026-11-24 — Staff profile, signatory setting, fitness sign-off names
### Added
- `iam_staffprofile` and `iam_posting`, `core_setting`; services `iam.services.profiles` (two tiers: staff change only phone, email, emergency contact, address and own photo; `staff.manage_profiles` changes the rest; the signature is admin-only: PNG ≤ 500 KB, 200–1600 px) and `iam.signatory` (plate/card/mushak signatory + printed title and office; default প্রধান রাজস্ব কর্মকর্তা / ঢাকা দক্ষিণ সিটি কর্পোরেশন; a signatory must have a signature and cannot lose it while chosen). Email change updates Keycloak and sends the verify-email link. Permissions `staff.edit_own_profile`, `staff.manage_profiles`, `settings.signatory_manage` (catalogue 86). File purposes `STAFF_PHOTO`, `STAFF_SIGNATURE` (private; owner and managers read).
- API: `/iam/me/profile/` (+ `photo/`), `/iam/users/{id}/profile/` (+ `signature/`, `photo/`), `/iam/users/{id}/postings/`, `/iam/signatory/`; users carry `has_signature`.
- Frontend: My profile page (user-menu link), user detail tabs Profile / Postings / Signature, Settings → Signatories with a signature-block preview, fitness inspection screen shows **who inspected and who countersigned** with designations and dates; certificate API/PDF carry both names and designations (bn / en).
### Changed
- Certificate PDF designation prints Bangla and English.
### Database (migrations: core/0009_r21_staff_profile, iam/0007_r21_staff_profile)
### Docs
- API.md, DATABASE.md, RBAC.md.
- **Gaps:** e2e not run/written for this sub-phase (Playwright image cannot be pulled offline); the signatory is not read by any printed document yet (R4.2/R5.2/R5.3 call `iam.signatory.resolve`); signature must be re-uploaded by an admin, no crop tool; the task-review fitness panel does not show the sign-off block (inspection screen does); the staff address uses `geo.address` through a lazy import (iam sits below geo); Bangla wording needs native review; the staff NID is stored but not shown in full anywhere.
- **Bugs:** none open.
- **Manual tests (pending, human):** edit your own profile as an officer and try to change the designation (the form shows it read-only; the API refuses); as admin upload a signature and set it as card signatory (Settings → Signatories); open a fitness certificate PDF and an inspection and check inspector and countersigner names.

## [R1.3] — 2026-11-24 — Structured addresses and the map
### Added
- `geo.address.resolve_address` (area → ward + colour zone; ward override flagged, zone stays the area's; "Other" with ward + unlisted queue; outside DSCC for the permanent address; owner present address inside DSCC) and `person.addresses` (person create/update). Address columns on `person_person` and `geo_garage`; `workflow_application.registration_area/ward/ward_overridden` snapshotted from the owner's present address, which decides the application zone and queue scope; `POST /workflow/applications/{id}/registration-area/` lets a reviewing officer correct it (audited, reason).
- Lookups for every address form: `GET /geo/lookup/areas|wards/` (any signed-in user). Map: `/geo/admin-zones/geojson/`, `/geo/areas/geojson/`, label points on wards/areas, area `lon/lat`.
- Frontend: shared `AddressFields` (searchable keyboard combobox, editable ward, zone swatch, ward-changed notice, Other, outside-DSCC toggle) used in the person form (counter wizard owner/driver, person pages, citizen setup), citizen profile, garage form; `RegistrationAreaPanel` (badge "ward changed by applicant" + correction) on the application and task review screens; map: tick box "Administrative zones (01–10)", ward number labels at zoom ≥ 13, area names at zoom ≥ 15, search by area / ward / plate; legend line.
### Changed
- The wizard's owner step and the citizen profile require the present address area (inside DSCC). Map search label now "plate, area or ward".
### Database (migrations: geo/0005_r13_structured_addresses, person/0004_r13_structured_addresses, workflow/0006_r13_structured_addresses)
- Nullable FKs and text columns only; reverse tested.
### Docs
- API.md, DATABASE.md.
- **Gaps:** e2e written (applications spec incl. badge + correction, citizen profile area) but not run here (Playwright image cannot be pulled offline); the zone step of the wizard still shows a zone choice although the server now derives the zone from the owner's area; an existing person without a structured present address (legacy) gives no registration area; the backend does not force an area on a new owner (the screens do); person profile screens show the computed address text only; garage ward is still decided by the map pin, the area is informational; Bangla UI wording needs native review.
- **Bugs:** none open. Found and fixed: a ward-only edit on a person with an area did not set the override flag; `correct_registration_area` referenced an undefined state tuple.
- **Manual tests (pending, human):** citizen application on a phone: pick an area, check ward and zone, change the ward, submit; officer review shows the yellow badge, correct the area; map: tick administrative zones, zoom in for ward numbers and area names, search an area name.

## [R1.2] — 2026-11-24 — Areas (মহল্লা/এলাকা) master
### Added
- `geo_area` (names en/bn, aliases, colour-zone override, source, import batch), `geo_areaimportbatch`, `geo_unlistedarea`; services in `area_services.py` (single save, per-ward text box with preview diff and apply, Excel/CSV import with dry run and rollback by batch, unlisted-area queue, search ranking with Bangla-digit/space-insensitive matching); the effective colour zone is derived (override, else ward default).
- API: `/geo/areas/` (search/list/create/patch), `/geo/wards/{id}/areas/text/` and `…/bulk-text/`, `/geo/areas/template/`, `/geo/areas/import/`, `/geo/areas/batches/` (+ rollback), `/geo/areas/unlisted/` (+ add, dismiss). Permissions `geo.area_manage`, `geo.area_add_unlisted` (catalogue now 83).
- `extract_areas_from_map` (`apps/geo/map_labels.py`): reads the map's reversed, char-by-char text, merges, filters roads/rivers/wards/legend, scores confidence, assigns wards by the R1.1 georeference; produced `docs/geo/derived/areas_draft.xlsx` (651 rows, 632 with a ward, all 75 wards covered). Never imports automatically.
- Settings → Geography: **Areas** tab (search, ward filter, zone override select, ward text-box editor with diff, import dialog with template, dry run, batches and rollback) and **Unlisted areas** tab, bn/en.
### Changed
- Runtime dependency `openpyxl 3.1.5` (+ `et-xmlfile 2.0.0`), ADR-R-014; `mypy` ignores its missing stubs. `test_permission_catalogue` expects 83 codes.
### Database (migrations: geo/0004_areas)
- Three tables, two unique constraints (ward + lower English name; ward + Bangla name for Bangla-only rows), a "has a name" check. Reverse tested.
### Docs
- API.md, DATABASE.md, RBAC.md, DECISIONS.md (ADR-R-014), `docs/geo/README.md`.
- **Gaps:** the draft Excel is raw (fragments and landmarks remain; no Bangla names); unlisted areas receive data only after R1.3; an area is scoped by its ward's zone; Bangla UI wording needs native review.
- **Bugs:** none open; fixed: name normalisation stripped Bangla vowel signs.
- **Manual tests (pending, human):** correct ~20 rows of `areas_draft.xlsx`, add Bangla names for one ward and import (dry run first); type areas for one ward and check the diff; override one area's zone; roll an import back.

## [R1.1] — 2026-11-23 — Colour zones, administrative zones, 75 wards, boundaries
### Added
- DSCC's real geography from the Nov 2026 zone map: 4 colour zones (Purple/Green/Blue/Orange, codes Z1–Z4, `zone_number` 1–4, plate letters ক/খ/গ/ঘ), 10 administrative zones (Zone 01–10) and 75 wards with their administrative zone and default colour zone (`assignment_source = MAP_JUDGEMENT`). Fixture `dscc_geography.json`; `seed_geo` upgrades old SAMPLE rows in place (ids kept) and never overwrites edited rows.
- Ward boundaries traced from the PDF (`apps/geo/tracing.py`, `trace_wards_from_pdf`): 14 graticule ticks, georeferencing RMS 0.52 m (max 0.82 m); all 75 wards `DSCC_MAP_TRACED`; committed as `fixtures/wards.dscc_map_traced.geojson` (symlinked at `docs/geo/derived/wards_traced.geojson`).
- Commands `import_ward_boundaries` (replaces `import_wards`; `--dry-run`, `--boundary-source`), `rebuild_zone_geometry`, `export_geo_preview` (→ `docs/geo/derived/preview.html`); `docs/geo/README.md`; ADR-R-013.
- Master settings: zone number and plate letters editable on the zone card; wards table shows who set the colour zone and the boundary source (bn/en).
### Changed
- Removed `generate_sample_wards`, the sample outline and admin-zone fixtures and their tests (replaced by `test_dscc_geography.py`, `test_tracing.py`); old geo tests now assert the real counts (19/18/26/12 wards per colour zone).
- `GEO_DSCC_BBOX` default `90.33,23.65,90.53,23.80` (the real outline reaches 90.512 °E). `assign_wards` marks a moved ward `MANUAL`; changing a ward's admin zone or shape recomputes admin-zone boundaries.
- Dev-only dependencies (not in the production image): PyMuPDF 2.1, numpy 2.5.5, scipy 1.18.1.
### Database (migrations: geo/0003_colour_zones_ward_sources)
- `geo_op_zone.zone_number` (unique, NULL), `geo_ward.assignment_source`, `boundary_source` widened to varchar(20) on all geo tables (+ `DSCC_MAP_TRACED`). Reverse tested.
### Docs
- DATABASE.md, docs/API.md, docs/DECISIONS.md (ADR-R-013), README (bbox), `docs/geo/README.md`.
- **Gaps:** geodash.gov.bd unreachable (DNS), so no official boundaries: all wards are traced (≈10–25 m accuracy, thin overlap slivers, ≈0.02 km² total); wards 7, 63, 73 colour zones are map judgement until confirmed; the 3 sample garages keep their sample positions (their ward link is not recomputed); sample routes/roads/slow areas stay SAMPLE; the admin-zone tick box and area overrides come in R1.3/R1.2; the preview was generated but not viewed in a browser (extension offline).
- **Bugs:** none open. Found and fixed: PyMuPDF raises its own error type for a missing PDF (now a clean `Tracing failed` error); bottom latitude label sits 36 pt off its tick.
- **Manual tests (pending, human):** open `docs/geo/derived/preview.html` and compare with the PDF; confirm wards 7, 63, 73 and the grey area near 63; change the Purple colour in Settings → Geography and back; note any ward whose shape looks wrong in TODO.md.

## [R0.1] — 2026-11-23 — Adopt revision, align docs, remove demo data
### Added
- `purge_demo_data --yes` (dev only: refuses unless `DEBUG` and `ALLOW_PURGE=true`) and `make purge-demo`: deletes people, vehicles, applications, registrations, invoices, files (rows and MinIO objects), audit/event rows, notifications, scans, number sequences, citizen accounts and non-SAMPLE garages/places; keeps masters, seeds and staff users; refreshes the KPI view and report cache. Tests: `core/tests/test_purge_demo_data.py` (4 tests + refusals, idempotence).
- `ABOUT.md` (purpose, portals, roles, configurable items list), ADR-R001…R012 in `docs/DECISIONS.md`, `ALLOW_PURGE` setting (`.env.example`, README).
### Changed
- `_merge/AGENTS.md` and `_merge/WORKPLAN.md` merged (gaps/bugs/manual-tests rule, Revision R pointer, Revision R section in the work plan); `_merge/` removed.
- Design contract for Revision R: `DATABASE.md` §18, `docs/BUSINESS_RULES.md` §10, `docs/RBAC.md` §8, `docs/API.md` §13, `docs/SECURITY.md` §10. No models, migrations, endpoints or UI changed.
- `TODO.md`: R sub-phases inserted in execution order, P4.2/P4.3/P5.4/P5.5/P6.1/P6.2/P7.1/P8.1 marked amended, F1/F2 added; `STATUS.md`: next = R1.1.
### Gaps
- The totals ("overall x/41") do not yet include the 16 R sub-phases; the human decides the new total. Permission code names in `docs/RBAC.md` §8 are proposals. Keycloak accounts of purged citizens are not deleted (they relink at next sign-in).
### Bugs
- Found and fixed while building: Postgres refuses `TRUNCATE` on tables referenced by masters even when the links are null (`person_person`, `core_file` now deleted with `DELETE`), and deferred FK events blocked `TRUNCATE` in the same transaction (`SET CONSTRAINTS ALL IMMEDIATE`). Open: none.
### Manual tests
- [ ] Log in to the officer portal; dashboards show zero data without errors.
- [ ] Read `ABOUT.md` and the ADR list; confirm they match your decisions.

## [deploy] — 2026-11-22 — Compose-only production deployment
### Added
- `docker-compose.prod.yml`, `.env.prod.example`, `frontend/Dockerfile.prod` (built apps in nginx), `infra/nginx/nginx.prod.conf.template` (single origin: apps, `/api`, `/auth`, `/<bucket>/`), `bootstrap_admin` command (+ tests), `infra/scripts/smoke-prod.sh`, `infra/scripts/package.sh` and `make package` / `make prod-config`.
- `DEPLOY.md` (zip, `scp`, SSH tunnel, unzip, configure, deploy, operate, back up, troubleshoot) and `MANUALS.md` (how each feature works).
- Self-signed HTTPS in the `web` image (`infra/nginx/25-selfsigned-cert.sh`, port 443, HTTP redirects to HTTPS) because the browser sign-in (PKCE) needs a secure context; optional `mailpit` service (profile `mailtest`, behind `/mailpit/`); `DEPLOY.md` covers the VM 36.255.69.107 (SSH port 2222) and how to give an admin the approval-chain roles.
### Changed
- `beat` uses the backend environment (it needs the PII keys); smoke script checks HTTPS and the new service-state format; package script skips caches, old zips and `admin_credentials.md`; `.env.prod.example` has `PUBLIC_HTTPS_PORT`.
- Backend image runs `collectstatic`; `prod.py` has `DJANGO_SECURE_COOKIES` and refuses `EMAIL_MODE=mailpit`; `keycloak-config` retries the admin login while Keycloak imports the realm and relaxes SSL for plain-HTTP public addresses; `packaging` added to the base requirements (kombu needs it); `.gitignore` keeps `.env.prod.example` and ignores `dist-release/`; `compose-check` also validates the prod file.
### Docs
- ADR-032, README (Deploy section, documentation map), PROJECT_STRUCTURE, TODO (P7.3 part done), STATUS.
### Known gaps
- No TLS, encrypted backups, monitoring or restore drill yet (P7.3); MinIO is still the archived upstream.

## [P5.3] — 2026-11-22 — Map view
### Added
- `/map`: zones with live badges (registered · eligible · operating now), wards shaded by a metric, garage clusters with a scoped vehicles drawer, charging/parking points, routes, restricted roads, slow areas, heat and recent-scan layers, plate search (bn/en), legend, layer choices kept in the browser, GPS toggle disabled until P9.
- API: `/reports/map/{heat,scans,locate}/`, `/geo/garages/{id}/vehicles/`, `bbox`/`zoom` (simplify + cache) on layer GeoJSON, `label_point`/`windows`/ward `observed` in the map summary.
- `map_benchmark` command (not run; skipped by the human).
### Changed
- The dashboard map card shows the same badges and a click filters the dashboard by that zone.
### Docs
- API, UI_GUIDE (§8), TESTING (E12), DECISIONS (ADR-012), README.
### Known gaps
- Heat and scans look sparse on dev data; production needs its own tile server; garage cluster layer is checked by hand (mocked in vitest).

## [P4.1] fix — 2026-11-22
### Fixed
- A counter application whose receipt was uploaded as a scan without typing the receipt number failed at submit with "This invoice cannot be paid now." (the wizard accepts either, the new invoice payment required the number). The payment is now recorded with the number, or `SCAN-<file id>` when only the scan exists; with neither, the clear message "Enter the counter receipt number." is shown. Test added.

## [P5.2] — 2026-11-22 — Admin dashboard & zone dashboards
### Added
- API: `/reports/activity/` (scoped alert and activity feed), `/reports/pipeline/` (application funnel counts), `/reports/zone/{code}/` (zone KPIs, ward table, top garages); `windows` in `/reports/kpis/`.
- UI: the admin dashboard (headline, filters in the URL, seven drill-down KPI tiles, zone map and cards, revenue / channel / pipeline / registrations charts with text summaries and data tables, approvals inbox, alerts and activity, 60 s auto-refresh), the zone dashboard (`/zones/:code`, `/zone-dashboard`) and a generic drill-down list page (`/dashboard/list/:kpi`); `shared/charts` (ECharts wrapper and option builders); `dashboard` locale (bn + en). Dependency added: `echarts` 6.1.0 (lazy-loaded; `echarts-for-react` not used).
- e2e E12.
### Changed
- **Revenue is hidden from users without `page.revenue` / `report.revenue`** (kpis, Q11, revenue trend); the zone officer in the P5.1 scope test no longer sees revenue.
- The sample placeholder dashboard is gone; the shell e2e checks the real headline.
### Fixed
- `ops.record_scan` judged eligibility and the restricted-road validity on the UTC date instead of Dhaka's (a scan between 18:00 and 24:00 UTC could be wrongly NOT_ELIGIBLE); regression test added.
### Docs
- API (activity, pipeline, zone, revenue gate), UI_GUIDE §8, TESTING (E12).
### Known gaps
- Pipeline is drawn as horizontal bars (the funnel's Bangla labels were unreadable); it follows the default approval policy. Zone map has no click-to-filter or observed badges yet (zone cards filter); the ward filter does not narrow applications or revenue; the e2e `shell.spec.ts` "switches language and theme" test flakes under load; only 4 of 12 theme/language/device screenshots were inspected; the dev database is sparse (6 registrations), so charts look empty.

## [P5.1] — 2026-11-21 — Status view & KPI layer
### Added
- `ops_field_scan`, `ops_registration_last_seen` and `ops.services.record_scan` (zone at the point, 20 m restricted-road flag, results OK / NOT_ELIGIBLE / OUT_OF_ZONE / REVOKED_QR / UNKNOWN_QR, idempotent by `client_uuid`, event `scan.recorded`).
- Views `rpt_current_ownership`, `rpt_vehicle_status` (SQL twin of the eligibility rules, parity-tested) and materialised `rpt_kpi_daily` (flows per day and zone); beat refresh every 15 min; `make refresh-kpis`.
- `reports`: filters (zones, wards, capacity, periods incl. financial year), selectors for Q1-Q13, KPIs, drill-downs, trends and the map summary; interim revenue module (`revenue.py`); definitions in both languages; scope by `page.dashboard`; 60 s cache cleared by events.
- API `/reports/{kpis,questions,map-summary,trends,drilldown/{kpi}}/`; `kpi_benchmark` command (scratch database).
### Changed
- Nothing existing changed behaviour.
### Database (migrations: ops/0001_field_scan, ops/0002_registration_last_seen, reports/0001_reporting_views, reports/0002_state_models)
- Scan tables and the views above (all reversible).
### Docs
- DATABASE §14, BUSINESS_RULES §8 (Q10/Q11 as built), API, ARCHITECTURE §5/§5b, TESTING, README.
### Known gaps
- **The full benchmark (50,000 vehicles, 1,000,000 scans) was not completed:** a host disk I/O error made Postgres restart during the first attempt. At 20,000 vehicles / 200,000 scans the measured times were KPIs ≈ 160-250 ms, questions ≈ 780 ms, drill-down page ≈ 145 ms, map summary ≈ 550 ms (over its 500 ms target before the last optimisation). Linear extrapolation puts KPIs near the 500 ms target at 50,000 vehicles; this is not demonstrated.
- Revenue is interim (invoices) until P4.2; Q10 `penalised` is null until P6.2; no per-day history of stock numbers; ward filter does not apply to application and revenue numbers (zones only); trend for registrations ignores the ward and capacity filters.

## [P4.1] — 2026-11-21 — Invoices, dues & annual renewal cycles
### Added
- `finance_invoice` / `_line`, invoice service (`create_invoice`, `cancel_invoice`, `mock_pay`, `record_counter_payment`, `apply_payment_amount` for P4.2), amount in words (Bangla/English, lakh/crore), bilingual invoice PDF with QR.
- Application-stage invoice (`FORM` + `REG_2P/4P`) replacing the JSON form-fee check behind gate `FEE_PAID`; counter receipt number records it paid; transfer/duplicate request invoices; withdrawal cancels an unpaid invoice.
- Fitness invoice at inspection start; `FITNESS_FEE_UNPAID` blocks completion while `FITNESS_FEE_BEFORE_INSPECTION` is on.
- Annual cycles 2–12 (`compliance/cycles.py`): generator, COMPLIANT/OVERDUE status, reminders at 60/30/7 days, waive; fitness expiry and end-of-economic-life jobs (`compliance/jobs.py`, beat 01:00/01:30/02:30/02:45); `make simulate-days`.
- API: invoices, dues (+summary, CSV), annual cycles (+waive), citizen invoices/dues; vehicle `dues` block and owner totals in the profiles; notification templates for `invoice.created`, `renewal.due`, `renewal.overdue`, `fitness.expired`, `registration.life_ending`.
- UI: Dues & invoices page, 12-box cycle timeline, fee panel on the inspection page, citizen Dues tab; e2e E10.
### Changed
- Citizen payment covers form + registration fee (৳১০,১০০). Test helpers that complete inspections pay the fitness fee first. E5 finds its task through the inbox search.
### Database (migrations: finance/0003_invoices, finance/0004_backfill_application_invoices, compliance/0004_invoice_links)
- Invoice tables; `compliance_annual_cycle.invoice_id` becomes a FK (+ `reminders_sent`, `overdue_notified`, `waive_reason`); `compliance_inspection.invoice_id`.
### Docs
- DATABASE §8/§10, BUSINESS_RULES §3/§4.3, ARCHITECTURE §5/§5b, API, UI_GUIDE §13, TESTING (E10, time travel; later E-numbers shifted), README.
### Known gaps
- Money is only recorded by the mock and by counter receipt numbers (an honour system until P4.2); no manual-invoice form in the UI (API only); re-inspections are not billed again (DSCC to decide); the approvals inbox shows only the oldest tasks on page 1 (needs paging or search); dues are scoped through vehicles, so an application invoice appears to officers only once its vehicle exists.

## [P3.6] — 2026-11-21 — Notifications
### Added
- `apps/notify`: bilingual templates and event rules (editable), data-driven subscriber for every catalogued event, audiences (applicant, owner, new owner, drivers, task assignees/claimant, escalation, `ZONE_ROLE:`, `USER:`, `PERMISSION:`), whitelisted contexts (no NID or mobile), restricted template engine with save-time validation, HTML+text email layout, in-app messages, mock SMS channel (to Mailpit), Celery send with backoff 1/5/15/60/240 min then FAILED, beat sweeper, resend without duplicates, Gmail per-minute/day caps with a 90% warning (`notify.daily_cap_near`).
- API: templates (+preview), event rules, meta, delivery log (+resend), `/notify/me/`, `/citizen/notifications/`.
- UI: bell with unread badge in both portals, notifications page, Settings → Notifications (templates, rules, log). e2e E9.
- `seed_templates` (32 templates, 22 rules) in `seed_all`.
### Database (migrations: notify/0001_notification_models)
- `notify_template`, `notify_event_rule`, `notify_message` (unique per event, recipient, channel).
### Changed
- Test suite turns the notify subscribers off by default (marker `notifications` turns them on).
### Docs
- ARCHITECTURE §5b, DATABASE §13, API, SECURITY §5b, RBAC, UI_GUIDE §12, TESTING (E9 now notifications; payments E10), README.
### Known gaps
- Real Gmail delivery untested here; no push/WhatsApp; payment/renewal notifications arrive with P4 (data-only); in-app polling, no websockets.

## [P3.5] — 2026-11-21 — Limits, rejection & appeals
### Added
- `workflow/limits.py`: per-NID limit (Rule 4(8)) and zone quota (Rule 3). Count = live registrations + approved-not-issued + other open applications (SUBMITTED/IN_REVIEW/RETURNED) + declared other-CC + inter-CC registry (mock); WARN flags and emits `nid_limit.flagged`, BLOCK refuses at submission and final approval; mode and limit read when the check runs. Gates `NID_LIMIT_OK` and `QUOTA_AVAILABLE` on the final step; the approver acknowledges a WARN with a comment; issuance re-checks under locks (person → zone → vehicle) and fails safely.
- Nightly `workflow.nid_limit_scan` (02:00 Asia/Dhaka), Owners "Over the NID limit" filter, `nid_limit.owner_flagged`.
- Rejection letter PDF (bilingual, appeal right and deadline), notice date (7 working days) and appeal deadline (10 working days).
- Appeals: filed by the citizen or at the counter once per application within the window; decided by a user with `appeal.decide` whose rank is strictly higher than the rejecter's (UPHELD final / OVERTURNED reopens the final step for a different approver); decision letter; officer inbox and citizen portal.
- TRANSFER, DUPLICATE_PLATE, DUPLICATE_BLUE_BOOK, CANCEL started from a registration (counter and citizen) with effects on ownership history, Blue Book, QR and cycles; `fleet.transfer_ownership`, `fleet.registration_services`.
### Database (migrations: workflow/0004_limit_quota_gates, workflow/0005_appeals, iam/0006_p35_default_grants)
- `workflow_appeal`; `ApprovalTask.excluded_user`; event type `APPEAL_DECIDED`; gates added to existing default policies; `officer` gets `registration.transfer` / `registration.cancel`, `admin` gets `appeal.decide`.
### Changed
- Live registrations now count against the per-NID limit; test suite turns the rejection-letter subscriber off by default.
### Docs
- DATABASE §6/§9, BUSINESS_RULES §4/§6/§9, API, RBAC, TESTING, ADR-031.
### Known gaps
- `declared_regs_other_cc` has no input; e2e lacks NID WARN/BLOCK and senior-overturn (backend tests cover them); no breakdown banner on the owner profile; fees for the new types not billed (P4).

## [P3.4] — 2026-11-21 — Registration issuance
### Added
- Atomic issuance on `application.approved` (NEW/REGULARISE): `DSCC-ER-YYYY-NNNNNN`, per-zone plate serial (`ঢাকা দক্ষিণ-গ-০০০১` / `Dhaka South-GA-0001`), dates from the rules **on the issue date** (valid 12 years − 1 day, capped at the economic life), status history, Ed25519-signed QR token, Blue Book snapshot, annual cycle 1, vehicle REGISTERED, application ISSUED; idempotent; failure leaves APPROVED with `issuance.failed` and "Retry issuance".
- PDFs after commit: plate (zone colour, white Bangla text, QR), A4 print sheet, Blue Book (A5, from the snapshot); fitness certificate regenerated with the registration number and QR; `regenerate`, `reissue-qr`.
- `compliance/eligibility.py` (the single definition, BUSINESS_RULES §5), public `GET /public/verify/{token}/?s=` (throttled 60/min/IP) and `/public/qr-public-key/`, registrations API, retry-issuance, citizen own-vehicle documents, plate search (bn/en), vehicle profile `registration`/`fitness`/`eligibility` filled.
- UI: Registration panel on the application, registration card on the vehicle profile, Registrations list, citizen "My e-rickshaws" with plate/QR/downloads, plate in global search.
- Zone area-code immutability enforced once a registration uses it.
### Database (migrations: fleet/0004_registration_models, compliance/0002–0003_registration_models)
- `fleet_registration`, `fleet_registration_status_history`, `fleet_qr_token`, `fleet_blue_book`, `compliance_annual_cycle`.
### Dependencies
- `segno==1.6.6` (pure-Python QR images; no native libraries). Backend image must be rebuilt.
### Changed
- Settings `QR_SIGNING_PRIVATE_KEY` (required in production), `QR_VERIFY_BASE_URL`, `PLATE_SIZE_MM`; `gen-secrets.sh` prints the QR key.
- Tests: automatic issuance off by default (`@pytest.mark.automatic_issuance`), geo test restores the area-code registry, E5 now ends ISSUED and covers E7.
### Docs
- DATABASE §7–8, BUSINESS_RULES §5/§7, API, SECURITY §4, DECISIONS ADR-030, README.
### Known gaps
- Driver card QR; verify page (P6.1); plate size/artwork unconfirmed; real QR key not generated; NID-limit/quota re-check at issuance (P3.5).

## [P3.3] — 2026-11-21 — Fitness inspection & certificate
### Added
- Compliance: inspection centres, versioned checklist (v1: 10 items), inspections with measured values and the limit stored at inspection time, fitness certificates (`PENDING_COUNTERSIGN → VALID`, `issued_on` = countersign date, `valid_until` = +`FITNESS_VALIDITY_MONTHS` − 1 day); services `start_inspection`, `record_results`, `complete_inspection`, `countersign_certificate`, `refuse_countersign`, `revoke_certificate` (for P6.2), `request_reinspection`, `create_checklist_version`; events `fitness.*`.
- Gates `INSPECTION_PASSED` (Inspector step) and `FITNESS_COUNTERSIGNED` (Traffic step); `POST /workflow/approval-tasks/{id}/countersign/` countersigns and approves in one transaction; `fitness` summary on the task detail.
- Schedule IV certificate PDF and bilingual defect notice PDF; `/compliance/*` API; citizen `/citizen/applications/{id}/inspection/` and defect-notice link.
- Officer UI: Fitness page, inspection form with live Pass/Fail preview, task-screen fitness panel, vehicle-profile fitness section; citizen outcome and notice.
### Database (migrations: compliance/0001_fitness_models, workflow/0003_fitness_gates)
- Six compliance tables; `compliance_checklist_item.limit_rule` (rule code of a measured item) beyond the original design; `fee_status` placeholder on the certificate. `workflow/0003` adds the two gates to existing default NEW/REGULARISE policies (reversible).
### Changed
- Chain tests walk the new gates; E5 runs a real inspection and countersign.
### Docs
- DATABASE §8, BUSINESS_RULES §4.5, RBAC §5, API.
### Known gaps
- Vehicle profile API `fitness` is still null (UI reads certificates directly); no Start inspection on the Fitness page; registration no. on the certificate waits for P3.4; fee billing P4; annual cycles P4.1.

## [Change] — 2026-11-21 — DSCC logo and optional NID (requested outside a sub-phase)
### Added
- The DSCC emblem (`docs/dscc.png` → `frontend/src/assets/dscc-logo.png`) replaces the "DSCC" text in the officer sidebar and the citizen header, and is the favicon of the four entries (`shared/layout/Logo.tsx`).
- A NID is optional for officers: `person.create` and the counter wizard (owner and driver entry, "No NID" button) accept a person without one, and Add e-rickshaw has "Add a new owner" (quick form, creates the owner profile). `POST /person/persons/similar/` and a "these people may be the same" hint; flag `NID_MISSING`; gate `NID_PRESENT` (off by default); owner profile shows "not checkable" instead of the meter; the NID can be added later without a reason.
### Database (migrations: person/0003_nid_optional)
- `person_person.nid_hash`, `nid_encrypted` nullable, `nid_last4` blank. Reversing the migration fails while people without a NID exist (add their NIDs or remove them first).
### Changed
- `test_resaving_an_unchanged_new_person_keeps_the_stored_nid`: a forged last four now yields "no NID" (flagged) instead of an invalid step; the property that a NID can never be forged is unchanged.
### Docs
- DATABASE (`person_person`), API, BUSINESS_RULES §6a, SECURITY §1.
### Known gaps
- Merging a person created without a NID into the record that later gets the same NID is not automatic (the NID add refuses with `PERSON_EXISTS`; a merge tool would be its own sub-phase).
- The citizen driver step still shows the NID field (optional on the server, filled or empty).

## [P3.2] — 2026-11-21 — Approval engine, inbox, clarifications, escalation, SLA
### Added
- `core.events` (`emit`, `@subscriber`, after-commit dispatch, Celery wrapper) and `core_event_log`.
- Models: `ApprovalPolicy`, `ApprovalStep`, `ApplicationStep` (snapshot), `ApprovalTask`, `Escalation`, `Clarification`; `Application.policy`, `restart_step_no`.
- `workflow/engine.py` (policy snapshot, parallel/ANY_ONE/ALL/MIN_N, eligibility, completion, SLA refresh, policy validation), `gates.py` (`DOCS_VERIFIED`, `FEE_PAID`), `sla.py`, `approvals.py` (claim, release, approve, reject, return, clarify, escalate, reassign, resubmit, document/NID/link verification), `approval_policies.py`; Celery beat `workflow.refresh_sla` hourly; `seed_policies` (default chains) and five dev users (`reviewer`, `inspector`, `traffic`, `approver`, `approver.senior`).
- API: approval tasks (+ counts, targets), policies (+ validate, roles), workflow progress, citizen/counter clarification answers, add document, resubmit.
- Frontend: Officer inbox, task review screen with decision panel, policy editor (Settings), sidebar count badge; citizen question and returned-application cards; `approvals` namespace (bn/en); e2e E5.
### Changed
- Submit starts the workflow; withdrawing cancels open tasks. `page.approvals` holders can open the application of their task and its documents (zone-scoped). The dev-user test expects 11 users.
### Database (migrations: core/0008_event_log, workflow/0002_approval_engine)
### Docs
- API, DATABASE §9, RBAC §5, ARCHITECTURE §5b, BUSINESS_RULES §4.1.
### Known gaps
- No seeded role holds `approval.reassign` (only `super_admin`); only `approver` holds `approval.escalate`/`approval.view_all`; `admin` lacks `approval.act` (grants unchanged, DSCC decision).
- Resubmission after a return covers documents and a note only; re-editing vehicle/owner data is a future sub-phase.
- E5 grants one e2e user all four roles instead of four separate sign-ins; `person.spec`/`rbac.spec`/`shell.spec` flake under load (pass alone).
- `FITNESS_COUNTERSIGNED` gate arrives with P3.3; NID-limit BLOCK and quota checks at approval with P3.5.

## [P3.1] — 2026-11-21 — Citizen Portal: profile, apply online, track
### Added
- `apps/citizen`: `link_or_create_person` (neutral refusal), contact/identity profile updates with identity lock, online draft/step/confirm/mock-pay/withdraw services, own-record selectors and citizen-safe timeline, `/api/v1/citizen/*` (object-level 404s, staff 403), throttles (5 drafts/day, 30 uploads/hour, 5 NID-link attempts/hour).
- Workflow: flag `CITIZEN_LINK_UNVERIFIED`, `move_to_awaiting_payment`, withdraw from AWAITING_PAYMENT/SUBMITTED, online rules (owner forced to the citizen, drivers optional, no counter receipt/paper form, own files only, approved garages only); `PAYMENT_MODE` setting.
- Frontend: Citizen Home, Profile, new application, 5-step mobile wizard with sticky action bar, Payment, My applications, Application detail with timeline and withdraw, My e-rickshaws, `citizen` namespace (bn/en); `WizardModeProvider` so the P2.3 step components serve both portals; e2e E4.
### Changed
- `FileUpload`/`uploadFile` take an optional endpoint; wizard lookups pick their address by mode.
### Database
- No migration (`iam_user.person` and `person_link_verified` exist since P2.1).
### Docs
- API (citizen section), BUSINESS_RULES §4.1 and §9, SECURITY, UI_GUIDE §11, DATABASE note, README config table.
### Known gaps
- An unknown NID is created while a known one with a wrong birth date is refused, so NID existence could be probed by trial (limited to 5 attempts/hour per account).
- Application detail does not list uploaded documents; officers cannot yet mark `person_link_verified` (P3.2).
- Full-suite e2e flakes under load: `person.spec.ts`, `shell.spec.ts`, and once `applications.spec.ts` (a second photo upload not reflected; all pass alone).

## [P2.4] — 2026-11-21 — Profiles (360°), timeline, global search, driver ID card
### Added
- `core/pdf.py` (WeasyPrint, embedded Noto Sans Bengali) and `core.files.store_generated`; `templates/pdf/driver_card.html` (CR80 85.6×54 mm, bilingual).
- `person_driver_card` history; `person.services.issue_driver_card` (re-issue needs a reason, old card kept LOST/REVOKED, audit ISSUE); `POST …/issue-card/`, `GET …/card-pdf/`.
- `core/timeline.py` registry with fleet, person and workflow sources; `GET /fleet/vehicles/{id}/timeline/`, `/person/persons/{id}/timeline/`.
- `GET|POST /api/v1/search/` (persons, vehicles, applications; NID by hash through POST only).
- Frozen profile payloads: `GET /fleet/vehicles/{id}/profile/`, `/person/owners/{id}/summary/`, `/person/drivers/{id}/summary/` (zone-scoped, hidden counts, NID meter levels).
- Frontend: Vehicle/Owner/Driver profile pages, `Timeline`, `GlobalSearch`, print styles, `profiles` namespace (bn/en); e2e `profiles.spec.ts`.
### Changed
- `/vehicles/:id` is now the profile page (old detail page removed); Owners/Drivers list rows open the new profiles; `fleet.spec.ts` and the owners list test follow.
- WeasyPrint/fontTools loggers set to WARNING.
### Database (migrations: person/0002_driver_card)
### Docs
- API, DATABASE, ARCHITECTURE §7, UI_GUIDE §6–7, README (font licence).
### Known gaps
- The NID meter counts declared registrations elsewhere plus open applications only; directly created vehicles count from P3.4.
- No `files.can_access` rule for card PDFs (the endpoint is permission-checked and presigns directly).
- Full-suite e2e flakes under load: `shell.spec.ts` (pre-existing) and occasionally `person.spec.ts` (passes alone).

## [P2.3] — 2026-11-21 — Assisted entry wizard (counter application)
### Added
- `apps/workflow`: `Application`, `ApplicationDocument`, `ApplicationEvent` (append-only); enums for type, state, channel, flags, documents, events; `required_documents.py`.
- Services: `start_draft`, `save_step` (stores even incomplete steps; restores a saved NID by last four digits), `validate_all`, `submit_application` (one transaction: owner, vehicle + photos, garage + primary link, drivers + assignments, documents, SLA = 30 working days, event + audit; full rollback), `withdraw_draft`, `record_event`; step validators with bn/en errors and warnings; flags (`DUPLICATE_CHASSIS/MOTOR`, `OVER_NID_LIMIT`, `NID_UNVERIFIED`, `QUOTA_FULL`, `MISSING_FITNESS`; owner below `MIN_AGE` blocks).
- `person.selectors.nid_registration_count` with a registered-counter list (workflow registers open applications).
- API: `/workflow/drafts/` (+ steps, submit, withdraw), `/workflow/applications/` (+ detail, timeline), `/workflow/wizard/…` lookups for the operator role; application documents downloadable with `page.applications`.
- Frontend: Applications list with filters, "My drafts", six-step wizard (autosave every 30 s, resume), review with flags and declaration, confirmation + print acknowledgement, read-only application detail; `PersonEntry`; bn/en `applications` namespace; e2e E3 `applications.spec.ts`.
### Changed
- `PersonForm`, `VehicleForm`, `PlaceForm` gained embedded options (nothing created by them in the wizard); `useModels`/`useWardsGeoJson`/`useWards` can be disabled.
### Database (migrations: workflow/0001_application_models)
- Application tables with indexes `(state, op_zone)`, `(applicant_person)`, partial `(sla_due_on)`; reversible.
### Docs
- API (drafts/applications/wizard), DATABASE §9, BUSINESS_RULES §4.1 and §6, RBAC, UI_GUIDE §10 (wizard pattern).
### Known gaps
- Reviewer session pending; duplicate-vehicle applications need Phase 3 handling; acknowledgement is a print view (PDF in P3.4).

## [P2.2] — 2026-11-20 — Vehicles, ownership, garages & driver assignments
### Added
- `apps/fleet`: `Manufacturer`, `ApprovedModel`, `Vehicle` (normalised unique chassis/motor, `*_raw`, DRAFT), `VehiclePhoto` (history, one current per view), `VehicleOwnership`, `VehicleGarage`, `DriverAssignment`; services (duplicate check with 409, ownership + owner profile on create, DRAFT-only chassis/motor edits with a reason, photo replacement, primary-garage change, driver assignment with FULL/DAY/NIGHT rules and age check, end assignment, `transfer_ownership` stub for P3.5); selectors with zone / ward-of-primary-garage / creator scoping.
- `apps/geo`: `Garage`, `ChargingPoint`, `ParkingArea` with ward detection from the map pin, audited ward override, status changes, GeoJSON.
- API under `/fleet/` and `/geo/` (see docs/API.md); `check-duplicates`; vehicle photos downloadable with `page.vehicles`.
- `seed_fleet_masters` (SAMPLE manufacturers, models, garages, charging points, parking areas), run by `seed_all`.
- Frontend: Vehicles list/add/edit/page (photo slots, assign-driver and assign-garage dialogs), Garages & charging (list + map, add/edit with click-to-place pin), Settings → Manufacturers & models, `LocationPicker`, `PersonPicker`; bn/en `fleet` namespace; e2e `fleet.spec.ts`.
### Changed
- `RequirePermission`/`guarded` already accept several codes (P2.1); menu entries Vehicles and Garages are live.
### Database (migrations: geo/0002_garage_charging_parking, fleet/0001_fleet_models, 0002_fleet_relations, 0003_period_exclusions)
- Four exclusion constraints as reversible raw SQL (one owner, one primary garage, one driver per vehicle+shift, one vehicle per driver+shift); capacity CHECKs; partial unique index for current photos.
### Docs
- API, DATABASE §5/§7 (as built), RBAC (vehicle/garage scoping), BUSINESS_RULES §9 (assignment rules final).
### Known gaps
- Reviewer session pending; `operator` cannot list vehicles; seeded masters are SAMPLE; ownership transfer in P3.5.

## [P2.1] — 2026-11-20 — Person registry
### Added
- `core/pii.py`: NID normalise/validate (10, 13 or 17 digits; Bangla digits ok), AES-256-GCM `encrypt`/`decrypt` with key ids and `PII_OLD_KEYS`, HMAC-SHA256 `nid_hash`, `mask_nid`, `mask_mobile`; `MaskedField` serializer field.
- `apps/person`: `Person`, `OwnerProfile`, `DriverProfile`, `PersonDocument`, `TrainingRecord`; services (create with 409 on a known NID, update with NID-change reason, profiles with `OWN-`/`DSCC-DRV-` numbers, documents, training, NID verification `off`/`manual`/`api`, audited reveal); selectors (hash lookup, search).
- `integrations/nid`: `NidVerification`, `MockNidVerifier` (NIDs ending `0000` fail), `get_verifier`, `verify_mode`.
- API `/person/persons/` (+ `lookup/` POST, `reveal-nid/`, `verify-nid/`, `profiles/`, `documents/`, `training/`), `/person/owners/`, `/person/drivers/`; PERSON_DOC files readable by staff with `page.owners`/`page.drivers`.
- Frontend: Owners, Drivers, Add person (NID first), person page (masked NID with reason-and-30-second reveal, documents, training, driver details), edit; `NidInput`; bn/en `person` namespace; e2e `person.spec.ts`.
### Changed
- `iam_user` gains `person` and `person_link_verified`; production settings refuse to start without the PII keys; frontend `ApiError` carries `data`; `RequirePermission` accepts several codes.
### Database (migrations: person/0001_person_registry, iam/0005_user_person_link)
- Person tables with trigram GIN indexes on names; reversible.
### Docs
- ADR-007 (blob format, rotation), API, DATABASE §6, BUSINESS_RULES §9, RBAC, SECURITY §1, README.
### Known gaps
- Reviewer session mandatory (PII) and pending; no photo upload in the Add-person form; key-rotation runbook in P7.1; real NID service in P9.2.

## [P1.4] — 2026-11-20 — Rules, fees & calendar admin
### Added
- Versioning engine (`core/versioning.py`): changes close the version in effect and open a new one; versions in effect are never edited; future versions editable/deletable; back-dating only for a super admin with a reason; dry run.
- Fees: `finance_fee_type` (overlap-proof), `seed_fees` (Schedule II, FORM from 2026-11-03, four undecided fees inactive at 0), `get_fee` / `fee_for_registration` / `fee_for_renewal`.
- Services and audit for rule, fee and calendar changes; calendar CSV import (preview, all-or-nothing commit); `is_super_admin` on `/iam/me/`.
- API: `/core/rules/…`, `/core/calendar/…`, `/finance/fee-types/…`, `/finance/fees/quote/`.
- Frontend: Settings hub, Rules (schema-driven), NID-limit WARN/BLOCK card, Fees, Working calendar with CSV wizard, shared change dialog with dry-run summary; bn/en `settings` namespace; e2e `settings.spec.ts`.
### Database (migrations: finance/0001_initial, finance/0002_fee_period_exclusion)
- `finance_fee_type` with `EXCLUDE (code, daterange)`; reversible (`migrate finance zero`).
### Docs
- ADR-017; API, DATABASE, BUSINESS_RULES, UI_GUIDE, README.
### Known gaps
- Four fees await DSCC amounts; `affected_deadlines()` is a stub until P3; reviewer session pending.

## [P1.3-followups] — 2026-11-20 — Review gaps
### Added
- Admin zones: `POST/PATCH /geo/admin-zones/` (number, names, `is_active`; audited) and an "Admin zones" tab in Settings → Geography.
- Routes / restricted roads / slow areas lists hide inactive rows by default (switch to show them, "Inactive" chip) and the form has an Active switch.
### Changed
- The frontend image was rebuilt with `npm ci` (lockfile consistent with the new Leaflet dependencies).

## [P1.3] — 2026-11-20 — Geo masters
### Added
- Models `OpZone`, `AdminZone`, `Ward` (75, number 1–75), `Route`, `RestrictedRoad`, `SlowArea` with GiST indexes and `boundary_source`; `iam_office.op_zone` / `admin_zone` links.
- Services: colour contrast + status-colour check (`core/colour.py`), quota with approval reference, area-code immutability hook, derived zone boundaries, audited bulk `assign_wards`, ward update, `import_ward_features`, route / road / slow-area saves with GeoJSON validation (type, validity, `GEO_DSCC_BBOX`, optional repair); slow-area speed from rule `SLOW_AREA_SPEED_KMH`.
- Sample data: `generate_sample_wards` (75 deterministic, non-overlapping wards), `seed_geo`, `import_wards`, `import_admin_zones`; `seed_all` runs `seed_geo`; zonal offices linked to zones.
- API: `/geo/op-zones|admin-zones|wards|routes|restricted-roads|slow-areas/` (+ `/geojson/`, `/wards/assign/`), public `GET /public/zones/`; zone/ward lists are scope-filtered.
- RBAC: real OP_ZONE / WARD / OFFICE id validation through a registry; `permission_map` values may list several codes (union of scopes); dev users: `officer@` on Z3, new `approver.z1@`.
- Frontend: `BaseMap`, `ZoneLayer`, `GeoJsonLayer` (`shared/map`), Settings → Geography (zones with colour/contrast/plate preview and quota, ward table with bulk move, routes / restricted roads / slow areas with GeoJSON upload or paste and preview), office zone selects, zone/ward pickers in the user-role form; bn/en `geo` namespace; e2e `geo.spec.ts`.
- Dependencies: `leaflet`, `react-leaflet`, `@types/leaflet` (ADR-012), pinned exactly.
### Changed
- Sample zone colours Z2/Z4 darkened to pass the 4.5:1 rule (ADR-016).
### Database (migrations: geo/0001_initial, iam/0004_office_zone_links)
- Six geo tables; two nullable FKs on `iam_office`. Reversible.
### Docs
- ADR-016, DATABASE §4–5, API (`geo`, `/public/zones/`), UI_GUIDE §8 (map layers), README (sample data, `import_wards`), TODO, STATUS.
### Known gaps
- Everything geographic is SAMPLE; no admin-zone write UI; layer lists show inactive rows; area-code check inert until P3.4.

## [P1.2] — 2026-11-20 — Identity & access (RBAC)
### Added
- Permission catalogue in code (`apps/iam/registry.py`, 81 codes: 17 PAGE · 58 ACTION · 2 FIELD · 4 REPORT) and 11 default staff roles; `seed_permissions`, `seed_roles` (`--reset-defaults`), `seed_offices`; `make seed` runs them.
- Models `Office`, `Role`, `Permission`, `RolePermission`, `UserRole` (scope + validity, check constraints), `User.posting_office`.
- `effective_access` (union of roles valid today, ALL dominates, `super_admin` = everything; 60 s cache with per-user/global versions), `HasPermission` (fail closed), `ScopedQuerySetMixin` / `scope_queryset`; `/iam/me/` now returns permissions and scopes.
- Keycloak-backed user administration (create with temporary password or emailed link, update, enable/disable with session revoke, reset password, resend setup) with guard rails (last admin, self-disable, self-lockout, super_admin grants) and compensation on partial failure.
- API: users, user roles, roles, role permissions, permission catalogue, offices, login events (`docs/API.md`).
- Frontend: `useAccess`, `<Can>`, `RequirePermission`, permission-filtered menu, Users / Roles (permission matrix with diff) / Offices / Login history pages, bn+en `iam` namespace; generated `schema.d.ts`.
- E2E journey E2; test-only scoping app `apps/core/testing`; `grant` test fixture.
### Changed
- Audit, file upload and file download endpoints use `audit.view`, `file.upload` and `page.audit` instead of `IsStaffUser`; `HasPermission` lives in `apps/core/permissions.py` and `iam` registers its checker at start-up (core never imports iam).
- `apps/iam/services` is a package. Dev users get roles from `seed_dev_users`; new `operator@dscc.local`.
### Database (migrations: iam/0003_rbac_models)
- Office, role, permission, role-permission, user-role tables, `iam_user.posting_office_id`. Reversible.
### Docs
- RBAC, API, DATABASE §4, TESTING, README, TODO, STATUS.
### Known gaps
- Zone/ward/office ids are not validated until P1.3; auth events are not audited yet.

## [P1.1] — 2026-11-20 — Core framework
### Added
- `apps.core`: `BaseModel`/`MasterModel` (`stamp(actor)`), `BusinessRuleError` and `ConflictError` with the `business_rule`/`conflict` envelope types, bilingual message catalogue with Bangla digits.
- Regulatory rules: `core_regulatory_rule`, per-code JSON schemas, cached `rules.get/int_/bool_/nid_limit`, `seed_rules` (22 codes, 23 rows; `REG_VALIDITY_YEARS` 5 then 12 from 2026-11-01).
- Working calendar: `core_working_day` (exceptions only), `calendar.add_working_days` and helpers, `seed_calendar` (six fixed 2026 holidays, all flagged to verify).
- `core_number_sequence` with concurrency-safe `numbering.next_number` and the numbering helpers.
- Files: `core_file`, MinIO storage (internal and public presign clients), magic-byte type check, `POST /core/files/`, `GET /core/files/{id}/url/`.
- Audit: append-only `core_audit_log`, `AuditContextMiddleware`, `audit.record` with recursive PII redaction, `GET /core/audit-logs/` and detail.
- `make seed` runs `seed_all`. New settings `S3_PUBLIC_ENDPOINT`, `FILE_MAX_MB`, `FILE_URL_EXPIRES_SECONDS`, `TRUSTED_PROXY_COUNT`, `AUDIT_REDACT_FIELDS`, `AUDIT_RAISE_ON_FAILURE`.
- Frontend: shared `DataTable` (TanStack Table v9), Audit log page (`/admin/audit`) with filters and before/after diff, `FileUpload` + `useFileUrl`, dev-only `/officer/dev/upload`, locale namespaces `audit` and `files`.
- Dependencies: `filetype` (magic-byte detection), `jsonschema` now pinned.
### Changed
- `IsStaffUser`/`IsCitizenUser` moved to `apps/core/permissions.py` (`iam.permissions` re-exports) to keep `core` independent of `iam`.
- Root `conftest.py` clears caches before every test.
### Database (migrations: core/0001_extensions … core/0007_audit_log)
- Extensions, regulatory rule (+ gist exclusion constraint), working day, number sequence, file, audit log. All reversible (`migrate core zero` verified).
### Docs
- ADR-014, ADR-015; DATABASE §3, API (core rows, envelope types), BUSINESS_RULES §2, README (seeding, holidays), AGENTS §6.
### Known gaps
- Fixed holidays unverified, moveable holidays missing; audit alerting and DB grants in P7.1; hand-written frontend API types until `make api-types`.

## [docs] Single-branch workflow and progress tracking

- Added `STATUS.md`; AGENTS.md §10b makes the agent update TODO.md and STATUS.md every sub-phase and start every report with Completed / Next.

- Work happens on `master` only: no feature branches or merges; commit per sub-phase, tag `phase-<n>` per phase (AGENTS.md §8, playbook, HOW_TO_USE, prompt headers).

## [P0.1] — 2026-11-20 — Repository & Docker stack
### Added
- `docker-compose.yml` (project `dscc`, network `dscc_net`): PostGIS 16, Keycloak 26.8.2 + its own Postgres, Redis, MinIO (+ `minio-init` bucket/user bootstrap), Mailpit, Nginx placeholder; health checks on every service; app services (`backend`, `worker`, `beat`, `frontend`) declared behind the `app` profile.
- `infra/minio/Dockerfile`: MinIO server and `mc` built from source (upstream no longer publishes images).
- `.env.example`, `Makefile` (stack, DB, mail-test, smoke, backup/restore, guarded `nuke`, placeholders for P0.2/P0.3 targets), `infra/scripts/{gen-secrets,mail-test,smoke-p0.1}.sh`.
- `mail-test.sh` lets a caller-set `EMAIL_MODE` override `.env` (keeps the smoke test off Gmail).
- `.gitignore`, `.gitattributes`, `.editorconfig`, `.pre-commit-config.yaml` (hygiene hooks + gitleaks), folder skeleton, `STATUS.md`.
### Docs
- PROJECT_STRUCTURE (minio Dockerfile, nginx placeholder, script names); README quick start and "Using Gmail for email"; ADR-001 infrastructure image pins and the MinIO exception.
### Known gaps
- Gmail delivery verified by the human (not by the agent).
- `make ci` does not exist yet; it arrives in P0.5. P0.1's gate is `make config` + `make smoke` + `pre-commit run --all-files`.
- Cold `docker compose up` occasionally aborts with "keycloak-db is unhealthy" on a loaded machine; re-running `make up` fixes it (health-check tolerance raised).
- MinIO upstream is archived: no security fixes; decide before production (P7.1/P7.3).
- First `make up` builds MinIO (~17 min); Keycloak cold start ~2.5 min.

## [P0.5] — 2026-11-20 — Quality gates (local CI)
### Added
- **`make ci`**, the single local gate: `wait-healthy` → `hygiene` (pre-commit incl. gitleaks + Compose validation for every profile) → `lint` → `check-migrations` → `test-be-ci` → `test-fe-ci` → `build-fe`, built from individual targets (`lint-be`, `lint-fe`, `compose-check`, …); runs inside the Compose containers and **fails when a container is down** (no false green).
- `infra/scripts/wait-healthy.sh` / `make wait-healthy`; `make build-images` (backend, frontend, Keycloak); `make audit` (pip-audit + npm audit, report only until P7.1).
- **Coverage gates:** backend `fail_under = 80` (`pyproject.toml`; 94.9% now; XML + HTML reports), frontend `src/shared` 60% lines/statements (`vitest.config.ts`; 66.5% now).
- Phase 10 (GitHub Actions CI/CD): `docs/prompts/P10.1-github-actions-ci.md`, TODO/WORKPLAN/playbook/how-to entries; **ADR-029**; README "Repository settings" (protect `master`).
### Changed
- **GitHub Actions is not part of Phase 0** (project lead's decision): workflows, Dependabot, PR template, badge and `actionlint` moved to P10.1. Sub-phase total is now 41 (11 phases).
- `make test-be` is plain `pytest -q` (coverage only in `make test-be-ci`); `make lint`/`make test` use the strict targets; `make config` is an alias of `make compose-check` (also validates the `e2e` profile).
- `AGENTS.md` §4 and `CLAUDE.md`: `make ci` is the local gate; reports state the finished sub-phase, next work and next sub-phase.
### Docs
- P0.5 prompt rewritten for the local gate; `docs/TESTING.md` §4; `docs/PROJECT_STRUCTURE.md`; notes in P7.1/P7.3 that workflows come in P10.1.
### Known gaps
- Nothing is verified remotely until Phase 10; run `make ci` before every commit.
- `make ci` needs the stack up (`make up`); e2e stays separate (`make e2e`, needs `make seed-dev-users` and Keycloak on Mailpit).
- Gates demonstrated locally: a temporary failing test turned `make ci` red; a skipped suite tripped the backend coverage gate (20.8% < 80%); the frontend gate failed at a temporary 95% threshold; a stopped worker made `wait-healthy` fail.

## [P0.4] — 2026-11-20 — Keycloak & authentication
### Added
- **Keycloak image** (`infra/keycloak/Dockerfile`): Keycloak 26.8.2 + email-OTP provider `26.7.2-KC26.8.2` (SHA-1 checked against Maven Central) + the `dscc` login/email theme (bn/en, DSCC colours, bundled Hind Siliguri, localized lockout and code-email texts).
- **Realm `dscc`** (`infra/keycloak/realm/realm-dscc.json`): staff flow (password + mandatory TOTP; realm role `mfa-exempt-e2e` for e2e only), passwordless citizen flow (Username Form + email code, 6 digits / 5 min / 3 attempts / 60 s resend), clients `officer-portal`, `citizen-portal`, `field-app` (public, PKCE S256, direct grants off, `dscc-api` audience) and `backend-admin` (service account), password policy, brute-force lockout, events, i18n, relaxed user profile.
- **`keycloak-config`** one-shot service + `make kc-config` (SMTP from `EMAIL_MODE`, admin secret, redirect URIs), `make kc-export`, `make seed-dev-users`.
- **Backend:** `KeycloakJWTAuthentication` (RS256, cached JWKS with one refetch on unknown `kid`, `iss`/`aud`/`exp`/`nbf`/`azp`), user linking and provisioning rules, `keycloak_admin.py`, `GET /api/v1/iam/me/`, `PATCH /api/v1/iam/me/preferences/`, `POST /api/v1/public/citizen-signup/` (always 202, throttled), `iam_login_event` (+ `kc_event_id`) with the beat task `iam.sync_login_events`, `seed_dev_users`, `IsStaffUser`/`IsCitizenUser`, bilingual 401/403/503 error codes.
- **Frontend:** OIDC Authorization Code + PKCE (`oidc-client-ts` + `react-oidc-context`, `sessionStorage`), silent renew with one retry on 401, `RequireAuth`, callback and signed-out pages, user menu with sign out, language/theme sync with `/iam/me/`, citizen landing page, registration form (react-hook-form + zod) and protected `/citizen/home`; the Officer and Field apps are fully behind login.
- **Tests:** backend 82 (token validation matrix, linking, provisioning, `/me/`, signup, login events, admin wrapper, seed command), frontend 58, e2e 17 (staff login without TOTP, forced TOTP enrolment and TOTP login, citizen register + emailed code, lockout bn/en, guards), `infra/scripts/smoke-p0.4.sh`.
### Changed
- `e2e` runs with `network_mode: host` (the browser must reach Keycloak at `http://localhost:8081`); backend pytest forces `--ds=config.settings.test` (the container's env var used to override it); DRF default authentication is the Keycloak JWT class (session auth only in dev).
- Removed the P0.3 e2e workarounds (extra Nginx listener, Vite `allowedHosts`, `nginx` in `DJANGO_ALLOWED_HOSTS`).
### Docs
- ADR-001 and ADR-013 (provider, flows, `mfa-exempt-e2e`), ARCHITECTURE §3, SECURITY §2/§9, API (`/iam/me/`, preferences, citizen-signup), DATABASE (`kc_event_id`), PROJECT_STRUCTURE, README (dev users, TOTP, Gmail switch).
### Known gaps
- Gmail delivery through Keycloak is for the human to verify (Keycloak is on Mailpit).
- A full `make nuke` fresh start was not run (it deletes volumes); the realm import was verified on a fresh Keycloak, and `kc-config` + `seed-dev-users` on the live stack.
- The code-mail subject cannot contain the code (the provider passes only the realm name); the code is in the body.
- Keycloak's "invalid user" message at the Username Form still reveals whether an address is registered.
- Auth events are not in the audit log yet (P1.1).

## [P0.3] — 2026-11-20 — Frontend shell
### Added
- `frontend/`: Vite 8 multi-page React 19 + TypeScript (strict, `noUncheckedIndexedAccess`) app with four entries (`officer`, `citizen`, `field`, `verify`), served through Nginx at `/officer/ /citizen/ /field/ /verify/` (`/` redirects to `/officer/`); dev SPA-fallback plugin; HMR through port 8080 (`/__hmr`).
- Theme system: three skins (DSCC/Light/Dark) as CSS variables on `<html data-skin>`, Tailwind v4 utilities (`bg-surface`, `text-ink`, `bg-brand`, `border-line`, ...), shadcn/ui primitives mapped onto the skin, `ThemeProvider` + footer `ThemeSwitch`, no flash on load.
- i18n: i18next/react-i18next (`bn` default, `en`), locale files for `common`, `nav`, `errors`, `validation`, `বাং | EN` switch, `format.ts` (Bangla digits, Indian grouping, money incl. কোটি/লাখ, Dhaka-timezone dates, plates, `pickLang`).
- Layouts and routing: Officer (sidebar from static `menu.ts`, top bar, footer with version/backend status/theme switch), Citizen, Field, Verify; lazy placeholder pages for every menu item, in-app 403/404, per-app error boundary with request ID, sample dashboard KPIs.
- Shared components: `PageHeader`, `KpiTile`, `StatusChip`, `ZoneSwatch`, `PlateBadge`, `EmptyState`, `LoadingState`, `ErrorState`, `ConfirmDialog`, `PlaceholderPage` + shadcn primitives.
- API client (`apiFetch`, error envelope -> `ApiError`, `X-Request-ID`, 15 s timeout, `setAuthTokenGetter` hook), React Query defaults, `useApiError`, placeholder `schema.d.ts` + `make api-types`.
- Tooling: ESLint 9 flat config (typescript-eslint, react-hooks, jsx-a11y), Prettier, Vitest + Testing Library (45 tests), Playwright e2e in Docker (`make e2e`), pre-commit hooks for the frontend, `infra/scripts/smoke-p0.3.sh`.
- Compose: `frontend` service (node:22-alpine, bind mount + `node_modules` volume, health check) and on-demand `e2e` service; Nginx routes with websocket upgrade.
### Changed
- `.env.example`: `COMPOSE_PROFILES=backend,frontend`, `VITE_APP_VERSION`. Makefile `test-fe`, `e2e`, frontend parts of `lint`/`fmt`/`api-types` are real; BE/FE guards work whatever `COMPOSE_PROFILES` holds.
### Docs
- ADR-001 frontend versions and the two deliberate non-latest pins (TypeScript 5.9, ESLint 9); README (frontend section), `docs/PROJECT_STRUCTURE.md` (Tailwind v4 files), `docs/UI_GUIDE.md` (token class names).
### Known gaps
- No login or permission-based menu yet (P0.4 / P1.2); menu items already carry `permission` codes.
- `@tanstack/react-table` is the new v9 major (installed only).

## [P0.2] — 2026-11-20 — Backend skeleton
### Added
- `backend/`: Django 5.2.19 project `config/` (settings base/dev/test/prod, env via django-environ, `_email.py` for `EMAIL_MODE`), 12 app skeletons with the standard layout, `integrations/{payments,sms,nid,intercc}` Protocols, Dockerfile (`python:3.14-slim-bookworm`, GDAL/GEOS/PROJ + WeasyPrint libs, non-root `app`), pinned `requirements/{base,dev,prod}.txt`, `docker/entrypoint.sh` (waits for the DB, no auto-migrate).
- `iam.User` (UUID pk, email login, `keycloak_sub`, bilingual names, language/theme) + `iam/0001_initial`; `AUTH_USER_MODEL='iam.User'`; Django admin registration.
- Core plumbing: request-ID middleware, JSON logging with `request_id`, `StandardPagination` (25/100), bilingual error envelope (`api_exception_handler`, catch-all 404 under `/api/v1/`), health endpoints `/api/v1/health/live/` and `/api/v1/health/` (database, redis, s3, keycloak, celery), Celery app + `core.ping` task, OpenAPI at `/api/schema/` and Swagger at `/api/docs/`.
- Compose: `backend`, `worker`, `beat` (profiles `app` and `backend`, health checks, code bind-mounted); Nginx routes `/api/`, `/admin/`, `/static/` (Docker-DNS resolver, `X-Request-ID`, `X-Forwarded-*`, 10 MB body limit).
- Makefile: real `migrate`, `makemigrations`, `shell` (shell_plus), `test-be`, `lint`/`fmt` (ruff + mypy), `createsuperuser`, `celery-ping`; pre-commit ruff + ruff-format; `infra/scripts/smoke-p0.2.sh`.
- Tests (29): settings, health, error envelope, request id, user model, pagination, celery.
### Changed
- Python 3.14 instead of 3.12 (ADR-018 verified); `COMPOSE_PROFILES=backend` in `.env.example`; `backend` no longer waits for Keycloak to be healthy.
### Docs
- ADR-001 package versions; README quick start and stack table; AGENTS.md §6 (Python 3.14); DATABASE.md §4 note; `docs/API.md` `/health/live/`.
### Known gaps
- GDAL 3.6.2 (bookworm): `gis.W001` silenced; revisit in P7.1.
- Auth is `SessionAuthentication` only (admin); Keycloak JWT arrives in P0.4. No CI yet (P0.5).
- `gunicorn`/prod image not exercised.

## [P0.1-review-2] — 2026-11-20 — Second review of P0.1 (fresh session)
### Changed
- `infra/scripts/smoke-p0.1.sh` waits (up to `SMOKE_WAIT`, default 240 s) for every service to be healthy, so `make up && make smoke` no longer fails spuriously while Keycloak starts.
- Makefile: `migrate`, `makemigrations`, `shell`, `test*`, `e2e`, `lint`, `fmt`, `seed*`, `api-types` now run in the backend/frontend container when it is running and print "Not available yet" otherwise (as the P0.1 prompt specified); `make help` works without `.env`.
- `.env.example`: `COMPOSE_PROFILES` comment now names the real profile (`app`).
### Known gaps
- Cold MinIO build (~17 min) still exceeds the "~3 minutes" target; accepted exception (ADR-001), CI caching in P0.5.
- Not verified by the agent: Gmail delivery, Keycloak admin console login (human checks).

## [P0.1-review] — 2026-11-20 — Review fixes on `master`
### Changed
- Published ports bind to `BIND_HOST` (default `127.0.0.1`); Postgres stays localhost-only.
- App services receive explicit per-service environment instead of the whole `.env` (frontend: `VITE_*` only; beat: no mail/S3 secrets).
- Keycloak imports realms only from `infra/keycloak/realm/` (was the whole `infra/keycloak/`); realm path updated in TODO, PROJECT_STRUCTURE, P0.4 prompt.
- `make backup` / `make restore` rewritten: restore drops and recreates the database, stops on first error, single transaction; both accept `DB=<name>`.
- `minio-init` no longer swallows errors; verifies the policy is attached.
- MinIO Dockerfile: base images pinned by digest, sources verified against commit SHAs, BuildKit cache mounts.
- `mail-test.sh` and the smoke test parse `.env` with `infra/scripts/lib-env.sh` (no shell execution; handles unquoted values with spaces) and no longer put credentials on process command lines.
### Added
- Smoke checks: app S3 user access and denial elsewhere, port exposure, `make nuke` refusal, backup/restore round trip on a scratch database.
- README config table and ports table completed; ADR-018 (Python 3.14); ADR-001 MinIO pins.
### Known gaps
- Follow-ups for P0.2–P0.5 and P7.1 recorded in `TODO.md`.

## [Unreleased]

### Changed
- Citizen login now uses an emailed one-time code; email is sent through Gmail SMTP (ADR-013 supersedes ADR-005). Updated README, DATABASE (citizen email required, phone optional), ARCHITECTURE, SECURITY, WORKPLAN, TODO, TESTING, API, RBAC, PROJECT_STRUCTURE.

### Added
- docs/prompts/P0.1-repo-docker.md and docs/prompts/HOW_TO_USE.md.
- Project documentation pack: README, AGENTS, CLAUDE, DATABASE, TODO, docs/* (work plan, structure, architecture, business rules, RBAC, API, UI guide, security, testing, decisions, glossary).
