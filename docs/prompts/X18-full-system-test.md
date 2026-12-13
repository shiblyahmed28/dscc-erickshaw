# X18 — Full system test: every workflow, every role, every kind of test; find, fix and prove

> Revision X · Phase X18 (one prompt, run in **stages** across several sessions) · Model: **Opus 5.5** for stages T0, T2, T3, T6 and T9; Sonnet 5.5 is fine for T1, T4, T5, T7 and T8 · Depends on: everything up to **X16** (and X17 if built). Not built yet, and **out of scope**: the mobile app (M2.2+), the DSCC Ride app and server (RD), X10.8, X11 and X15. Do not test or build them; list them in the report as "not in scope".

## How to run this prompt

This is too big for one session, so it is split into **stages T0–T9**. Each stage:

1. ends with a commit;
2. updates `docs/test/PROGRESS.md`;
3. stops with a short report.

**To start or continue,** say: `Read docs/prompts/X18-full-system-test.md and docs/test/PROGRESS.md, then run the next unfinished stage.` After each stage: `/clear`, then the same sentence.

If a stage finds more bugs than it can fix in one session:
- fix the S1 and S2 bugs first;
- write the rest in `BUGS.md`;
- mark the stage `[~]`;
- the next session continues the same stage.

## 0. Rules for the whole of X18

1. **Separate test stack; never the dev database.**
   - Run everything in its own compose project: `docker compose -p dscc-qa --profile demo …`, on its own ports from `.env.qa` (copy `.env.example` and shift every port by +200, e.g. 8280, 8290, 8281, 8230).
   - Never run `down -v`, `flush`, `DROP` or `migrate zero` on the dev project `dscc` or on the VM.
   - `make qa-up`, `make qa-reset` and `make qa-down` are added in T0 and only ever touch `dscc-qa`.
2. **No real messages, no real money.**
   - SMS goes to the SMS log and a dev sink; e-mail goes to Mailpit (add it to the qa compose only, if there is no mail sink yet); payments use the mock gateway.
   - Never use the real sendmysms key in X18. Real-SMS checking was X10.7.
3. **Never weaken, skip, delete or loosen a test, lint rule, threshold or check** to make something pass. Flaky tests are fixed, not retried until green.
4. **Business rules are not yours to change.**
   - If a "bug" is really a question about what DSCC wants (a fee, a deadline, who may approve), do not change the behaviour. Write it in `GAPS.md` with the options and ask the human at the end of the stage.
   - Bugs where the code contradicts `docs/BUSINESS_RULES.md`, `docs/RBAC.md`, an ADR or a prompt's acceptance list are fixed.
5. **Every fix gets a regression test** that fails before the fix and passes after, and one line in `BUGS.md` with the test name.
6. **Secrets and personal data:**
   - never print `.env*`, `admin_credentials.md`, tokens, OTP codes, TOTP secrets or passwords in reports, screenshots or commits;
   - screenshots blur any OTP, password or TOTP QR (reuse the DOC1 overlay helper).
7. **Evidence or it did not happen.** Every ✅ in the report points to a test name, a command output or a screenshot path. Unrun things are marked "not run" with the reason.
8. **Git:** `master` only, one commit per stage (more if a stage is split), footer `Refs: X18-T<n>`. Push.

## 1. What to produce (all under `docs/test/`)

| File | Content |
| --- | --- |
| `PROGRESS.md` | the stage checklist T0–T9 with `[ ]` `[~]` `[x]`, date, model, commit |
| `TEST_PLAN.md` | scope, environment, data, the workflow list (§3), the kinds of test (§4), entry and exit criteria |
| `TRACE_MATRIX.md` | one row per workflow step and per business rule → the tests that cover it (unit / API / E2E / exploratory), with ✅ or a gap |
| `RBAC_MATRIX.md` + `rbac_matrix.csv` | every role × every permission/page/action: expected vs actual (API and UI) |
| `BUGS.md` | ID, severity (S1 data loss, security or money wrong · S2 a workflow blocked · S3 wrong result with a work-around · S4 cosmetic), steps, expected, actual, cause, fix commit, regression test, status |
| `GAPS.md` | missing features, unclear rules, decisions for DSCC, each with options and a recommendation |
| `EXPLORATORY.md` | the session notes of the manual (exploratory) tests: what was tried, what looked wrong, screenshot paths |
| `HUMAN_CHECKLIST.md` | what only a person can test (real phone SMS, a real printer, a real NFC tag and reader, the authenticator app on a phone, the VM over the internet), with steps and a results table to fill in |
| `REPORT.md` | the final report (§6) |
| `screens/` | screenshots (git-ignored, zipped by `make qa-evidence`) |

New automated tests go in:
- `backend/tests/system/` (pytest, API level, one file per workflow);
- `frontend/e2e/system/` (Playwright, one spec per workflow);
- `frontend/src/**/__tests__` for component tests.

## 2. The test data

T0 builds one **QA seed** (`manage.py seed_qa`, idempotent, qa project only) on top of the demo seed:
- every built-in role with one user each;
- **two custom roles** (one wide, one narrow) and a user with **two roles**;
- officers in **different zones** (at least Zone 1 and Zone 5) and one "all zones" officer;
- two committees with members and a chair;
- two manufacturers: one licensed with two approved models and quota, one with an expired licence;
- chassis in every state: AVAILABLE, RESERVED, SOLD with a sale code, USED, FROZEN, REJECTED, plus chips and plate tags from X13 (simulated);
- citizens:
  - one with nothing;
  - one at the per-NID limit;
  - one with an application in each workflow state;
  - one with unpaid fines;
  - one with only an e-mail address;
- a garage applicant, a driving-licence applicant, examiners, inspectors and police officers (two, so countersign can be tested);
- tariffs and fees as in Master Settings; inspection slots for the next 14 days.

Officers who need TOTP get a **test-only TOTP secret** stored in `.env.qa` (never committed), so Playwright can compute codes. Document this in `TEST_PLAN.md`.

## 3. The workflows to cover end to end

Each workflow is tested at **three levels**:
- **(a) API test** (pytest, through the real endpoints and permission classes);
- **(b) browser E2E** (Playwright, through the UI, the happy path plus the main refusals);
- **(c) exploratory "manual" session** (see §4.2).

For each one, cover the happy path, every refusal or return path, and the notifications sent.

| ID | Workflow | Must also check |
| --- | --- | --- |
| W01 | Super admin creates officers, assigns roles and zones, resets a password, disables a user; officer first sign-in with TOTP enrolment | a disabled user is refused at once (API and session); password policy; login events logged |
| W02 | Citizen sign-up by SMS code and by e-mail code; sign-in; forgot password; profile edit; super admin changes a citizen's mobile, e-mail or password (X9.3) | OTP expiry (10 min), attempt limits, resend timing, rate limits; neutral answers for existing/unknown accounts |
| W03 | **RBAC**: every built-in role | see §4.3 |
| W04 | **Custom roles**: create, edit, narrow and widen permissions, zone limits, delete; a user with two roles | the change takes effect on the next request; the menu matches the API; an audit row for every change |
| W05 | **Notifications**: every event in the notification catalogue | the SMS text, length and language; the e-mail; the in-app notification; the SMS log row; a retry after gateway failure; no SMS for events switched off in settings |
| W06 | Committee set-up, membership, voting, chair decision, minutes PDF | quorum rules, a member cannot vote twice, a non-member cannot vote |
| W07 | **Manufacturer licence**: apply → document vote → factory visit → decision → fee → licence | return and resubmit; refusal letter; expiry blocks chassis selection (if that switch is on) |
| W08 | **Model licence and quota**: model approval, quota, quota increase request | quota counted and enforced per X16 switch |
| W09 | **Chassis**: entry one by one and by CSV import, components, chip writing (X13), sale record, sale code to the buyer | CSV with errors, duplicates inside the file and against the database, Bangla digits |
| W10 | **Chassis protection (X16)**: every switch on and off, "turn all off", unknown chassis allowed and not allowed, the flag through verification, inspection and approval, the add-to-master decision | the always-on rules (unique, USED never reused, old freezes stay, reserved not selectable); neutral citizen messages with the same timing |
| W11 | **E-rickshaw registration online**, from sign-up to collection: form, NID check, documents, application fee, verification (pass and return), fitness fee, inspection booking, police inspection with chip and plate check (X13), countersign by a second officer, approval, registration fee, card, Blue Book and plate printed (owner photo present, X17), collection | each fee invoice once only; states can't be skipped by calling the API directly; the documents show the right data and QR |
| W12 | **Counter registration**: NID lookup (known and new person), scan, desk payment, receipt, day close, then the same queue as online | a counter operator can't approve; the day close totals match the receipts |
| W13 | **NID**: verified, not found, data mismatch, per-NID limit in "refuse" and "flag" modes | the NID is never in a URL or a log; encrypted at rest (check the DB column) |
| W14 | **Payments**: online mock success, failure, cancel, duplicate callback, late callback, amount tampering; counter payment; refund with a second approver; reconciliation; Mushak 6.3; receipts and their public QR check | money is never double counted; a tampered amount is refused; the receipt token page shows only what it should |
| W15 | **Police fitness**: slot set-up, booking and re-booking, checklist templates, inspection pass and fail, re-inspection, countersign, the same officer cannot countersign | `COUNTERSIGN_SAME_OFFICER_ALLOWED` off; `DEMO_ANY_INSPECTION_DATE` behaviour when off (the production setting) |
| W16 | **Approvals and appeals**: approve, reject with letter, appeal, appeal decision | only the approver role; reasons required |
| W17 | **After registration**: renewal, ownership transfer, duplicate plate (old tag revoked, X13), cancellation | invoices and documents for each |
| W18 | **Driving licence**: learner fee, permit, written, oral and practical marks, fail and retake, licence with QR | pass marks from settings; an examiner can't approve a licence |
| W19 | **Garage and charging licence**: apply, verify, site visit checklist, decision, fee, licence, shown on the map | |
| W20 | **Enforcement**: case from a QR scan and from a plate search, accident record, fine invoice, SMS to the owner, payment settles the case, speedometer records | a case officer sees only their zone |
| W21 | **Smart plates and chips (X13)** with the tag simulator: SUN message verified, replay refused, counter rollback refused, tamper status, three-way check mismatch raises a case, UHF checkpoint read | keys never in logs or API responses |
| W22 | **Assistant (X14)**: citizen own-data answers, the red-team set, officer lookups with permission and zone | identical answers for existing and unknown identifiers |
| W23 | **Dashboards, zone dashboard, map, reports**: figures match the seeded data exactly; every report exports to Excel and PDF | zone scoping of every figure |
| W24 | **Audit log, login events, SMS log** | each action of W01–W23 left the right audit row |
| W25 | **Master settings**: every setting saves, versions, audits and takes effect; the appearance editor and the three UI styles (X12), with contrast validation | bad values refused; a user with no permission can't see the page or the API |
| W26 | **Homepage and public pages**: services, fees, notices, FAQ, contact, sign-in choice, public QR and receipt verification | works without login; no private data |
| W27 | **Every generated PDF**: Form-1, card, Blue Book, plate form, receipts, licences, permits, certificates, letters, minutes | Bangla text shaping, no missing glyphs, QR resolves, the photo is present, the page size is right |
| W28 | **Bangla and English** on every page | no untranslated keys, Bangla digits where expected, no layout breakage |

If you find a workflow or a menu item that is not on this list, add it as W29+ and cover it the same way.

## 4. The kinds of test

### 4.1 Existing suites first

- Run `make test-be`, `make test-fe`, `make lint`, `make e2e` and `make ci` on the qa stack.
- Record the counts and the coverage.
- Every red test at the start is bug B-001…

### 4.2 "Manual" exploratory testing (done by you, through a real browser)

For each workflow W01–W28, run a scripted-but-exploratory session with Playwright in **headed-equivalent mode**: real browser, slow-mo, a screenshot after every action. Then:

- **look at the screenshots yourself** and write what looks wrong in `EXPLORATORY.md`: overflow, cut-off text, untranslated keys, wrong digits, wrong labels, missing photos, a button that does nothing, a confusing message, an empty state without help, a page that needs scrolling to find the main action, a broken image or a wrong date format;
- try what a real user would do wrong:
  - double-click submit;
  - browser back after submit;
  - refresh mid-wizard;
  - open the same application in two tabs;
  - paste Bangla digits;
  - leave required fields empty;
  - upload a 10 MB photo, a PDF named .jpg, or an HEIC;
  - let the session expire mid-form;
  - change the language mid-form;
- do every session at **1280×800 and at 390×844** (phone), and in **all three UI styles** for the officer pages.

Turn every finding into a bug, a gap, or "fine as is, because…".

### 4.3 RBAC and access tests (generated, not hand-written one by one)

- Build the matrix from the permission registry and the role matrix: role × permission × endpoint × page.
- **API:** for every endpoint, call it as every role (and as an anonymous user, a citizen and a different citizen) and compare the result (200/403/404) with the expected matrix. Include **object-level checks**:
  - citizen A must not read, change or pay for citizen B's application, invoice, vehicle, document, receipt or notification by changing an id;
  - an officer of Zone 1 must not see Zone 5 records;
  - a manufacturer must not see another manufacturer's chassis.
- **UI:** for every role, the menu shows exactly the allowed pages, a direct URL to a forbidden page shows the "no permission" page, and forbidden buttons are absent.
- **Custom roles:** the generator also runs for the two seeded custom roles and the two-role user.
- **Two-person rules:** inspect ≠ countersign; refund requester ≠ approver; tariff/fee changes where a second approver is configured.
- Write the result to `RBAC_MATRIX.md` and `rbac_matrix.csv`. Every mismatch is a bug, S1 if it exposes data or money.

### 4.4 Security tests

- **Dependencies:** `pip-audit`, `npm audit --omit=dev`, and `bandit -r backend/apps`. Use `semgrep --config auto` and `trivy image` on the built images only if they are installed; otherwise note "not run".
- **Authentication:** OTP brute force (limits hold), password reset abuse, session fixation, logout really ends the session, a disabled user's token refused, a citizen token on staff APIs refused, and the reverse.
- **Input:**
  - XSS in every free-text field that is shown back (name, address, comments, complaint text, settings text, homepage content);
  - SQL-injection-like strings in every search;
  - path traversal in file names;
  - file upload checks: type sniffing, size, image bombs, SVG with script refused.
- **Headers and transport** on the nginx config: CSP, X-Content-Type-Options, frame options, cookie flags (Secure, HttpOnly, SameSite), CSRF on state-changing endpoints, CORS limited to the known origins.
- **Rate limits:** OTP, login, public fare and QR checks, chassis lookup.
- **Data:**
  - the NID is encrypted in the database (inspect the column);
  - no NID, mobile, OTP or token in any log line (capture the logs of the whole E2E run and grep them);
  - no secret in the built frontend bundle (`grep` the dist for key-like strings).
- **OWASP ZAP baseline** against the qa stack, if Docker can pull `zaproxy/zap-stable`. Otherwise note "not run".

### 4.5 API contract and robustness

- Export the OpenAPI schema and check that every endpoint is documented.
- If `schemathesis` can be installed in the qa venv, fuzz the API with valid tokens for two roles. 500 errors are bugs; 4xx with a clear error code is fine. Otherwise, write a small fuzz loop over the schema yourself.
- Every error response has the standard error shape with a code and bn/en messages.

### 4.6 Concurrency, time and jobs

- **Concurrency:** double submit of an application; two payments of one invoice at the same moment; two officers deciding the same item; two applicants claiming the same chassis; two counters closing the same day. Exactly one wins, and nothing is double counted.
- **Time:** with `freezegun`, test expiries and reminders (licence and registration expiry, renewal reminders, OTP expiry, sale code expiry, slot booking windows, fitness validity, late fees), across midnight and across Bangla and Gregorian date displays.
- **Celery jobs and beat:** every scheduled job runs once on the qa stack and does what it says; a failing job retries and is logged.

### 4.7 Data integrity

Write `manage.py check_integrity` (read-only) with SQL or ORM checks that must always hold:
- no vehicle without an owner;
- no two vehicles with one chassis or motor number;
- no USED chassis without a vehicle;
- every paid invoice has exactly one payment, and receipts add up to the day closes;
- no application in an impossible state for its documents and fees;
- every issued document has a print record;
- the quota used equals the chassis count per model;
- no orphan files.

Run it after every stage on the qa database. Any finding is a bug.

### 4.8 Accessibility, layout and browsers

- Run `@axe-core/playwright` on every page (officer, citizen, public) in each UI style. Serious and critical violations are bugs.
- Check keyboard-only use of the main forms, visible focus, and labels on every input.
- Run layout checks at 360, 768, 1280 and 1920 widths: no horizontal scroll, no overlapping text.
- Run the E2E smoke suite (sign-in, one application, one payment) on **Chromium, Firefox and WebKit**.

### 4.9 Performance smoke

- Seed a **large data set** in the qa project only: 50,000 vehicles, 80,000 applications and 200,000 invoices, generated in batches.
- Measure the p95 of the 20 most used list and detail endpoints, the dashboard and three reports. Target under 800 ms (record the numbers).
- Use locust or k6 if available, otherwise a short asyncio script: 50 concurrent users for 5 minutes on the citizen home, the application detail and the officer queues. Record errors and p95.
- Look for N+1 queries with the Django test query counter on the main lists and add `assert_num_queries` tests where they are fixed.

### 4.10 Operations

- `makemigrations --check`; migrate a fresh database from zero; migrate the demo database forward.
- **Backup and restore drill** on the qa stack: database dump and MinIO files → wipe the qa volumes (qa project only) → restore → `check_integrity` → spot-check a document download.
- **Production settings check** (`manage.py check --deploy` plus a custom check). Fail if any of these is wrong for `ENV=production`:
  - `DEBUG` must be off;
  - `DEMO_ANY_INSPECTION_DATE` must be off;
  - `COUNTERSIGN_SAME_OFFICER_ALLOWED` must be off;
  - the mock NID and the mock payment must not be enabled;
  - allowed hosts must be set;
  - the secret key must not be the default.

## 5. Stages

| Stage | Work | Model |
| --- | --- | --- |
| **T0** | Read the docs (`docs/BUSINESS_RULES.md`, `docs/RBAC.md`, `docs/API.md`, `MANUALS.md`, the X12–X16 prompts and audits); qa stack (`.env.qa`, `make qa-*`, Mailpit); QA seed; `TEST_PLAN.md`; `TRACE_MATRIX.md` skeleton from the business rules and the workflow list; `check_integrity`; run the existing suites (§4.1) and log the failures as bugs | Opus |
| **T1** | W01, W02, W24, W25, W26, W28: API tests, E2E and exploratory sessions; fix | Sonnet |
| **T2** | W03, W04: the RBAC matrix generator (§4.3), custom roles, two-person rules; fix every mismatch | Opus |
| **T3** | W06–W10: committee, manufacturer, model, quota, chassis, **all chassis protection combinations**; fix | Opus |
| **T4** | W11–W16: online and counter registration, NID, payments, police fitness, approvals and appeals; fix | Sonnet (Opus for payment bugs) |
| **T5** | W17–W23 and W05, W27: after-registration services, driving licence, garage, enforcement, plates and chips, assistant, dashboards and reports, notifications, PDFs; fix | Sonnet |
| **T6** | §4.4 security and §4.5 API fuzz; fix | Opus |
| **T7** | §4.6 concurrency, time and jobs; §4.7 integrity; §4.8 accessibility, layout and browsers; fix | Sonnet |
| **T8** | §4.9 performance and §4.10 operations (migrations, backup and restore drill, production settings check); fix | Sonnet |
| **T9** | **Full regression:** wipe and re-seed qa; run everything (all suites, the RBAC matrix, integrity, axe, the three-browser smoke, the security scans); re-test every bug marked fixed; write `REPORT.md` and `HUMAN_CHECKLIST.md`; update the docs | Opus |

**Exit criteria for X18:**
- no open S1 or S2 bug;
- every S3 is fixed or accepted by the human in `BUGS.md`;
- every workflow W01–W28 has (a), (b) and (c) ✅ in `TRACE_MATRIX.md`;
- the RBAC matrix has no mismatch;
- `check_integrity` is clean;
- `make ci` and `make e2e` are green;
- coverage is not lower than at the start;
- `REPORT.md` is written.

## 6. `REPORT.md` (the final report)

1. **Summary:** what was tested, on which commit, in what time; out of scope (mobile app, ride, X10.8, X11, X15).
2. **Numbers:**
   - tests before and after (backend, frontend, E2E, system), coverage before and after;
   - bugs found and fixed by severity;
   - gaps open.
3. **Workflow table:** W01–W28 with API, E2E and exploratory status, and the bug IDs.
4. **RBAC:** matrix size, mismatches found and fixed.
5. **Security:** each scan, its result and what was fixed; what was not run and why.
6. **Performance:** the p95 table and the slowest endpoints, with what was improved.
7. **Operations:** migrations, the restore drill timing and result, the production settings check.
8. **Open items:** S3/S4 bugs accepted, gaps needing DSCC decisions (from `GAPS.md`), and `HUMAN_CHECKLIST.md`.
9. **Go-live readiness:** a short, honest list of what must happen before production: real NID access, real payment gateway, real SMS key rotated, backups on the VM, tile and server sizing, and anything else found.

## 7. Update docs (T9)

- `docs/BUSINESS_RULES.md`, `docs/RBAC.md`, `docs/API.md`, `MANUALS.md`, `docs/SECURITY.md`: correct anything the tests proved wrong. Behaviour changes need an ADR in `docs/DECISIONS.md`.
- `STATUS.md`, `TODO.md`: X18 done, with the open items moved to TODO.
- `docs/test/*`: complete.

## 8. Report at the end of each stage

```
✅ Stage: X18-T<n> — <title>
🧪 Ran: <commands and real counts>
🐞 Bugs: found <n> (S1 <a>, S2 <b>, S3 <c>, S4 <d>) · fixed <m> · open <k> (IDs)
🕳️ Gaps for you: <IDs, one line each>
➡️ Next: X18-T<n+1> (model)
⚠️ Needs you: <questions; items for HUMAN_CHECKLIST>
```
