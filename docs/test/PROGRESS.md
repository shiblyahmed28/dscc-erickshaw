# PROGRESS — X18

| Stage | State | Date | Model | Commit |
| --- | --- | --- | --- | --- |
| T0 | [x] | 2026-12-21 | Sonnet 5.5, Opus 5.5 | `Refs: X18-T0` |
| T1 | [x] | 2026-12-21 | Sonnet 5.5 | `Refs: X18-T1` |
| T2 | [x] | 2026-12-21 | Sonnet 5.5 (listed Opus) | `Refs: X18-T2` |
| T3 | [x] | 2026-12-21 | Sonnet 5.5 (listed Opus) | `Refs: X18-T3` |
| T4 | [x] | 2026-12-21 | Sonnet 5.5 | `Refs: X18-T4` |
| T5 | [x] | 2026-12-21 | Sonnet 5.5 | `Refs: X18-T5` |
| T6 | [x] | 2026-12-22 | Sonnet 5.5 (Opus listed) | `Refs: X18-T6` |
| T7 | [x] | 2026-12-22 | Sonnet 5.5 | `Refs: X18-T7` |
| T8 | [x] | 2026-12-22 | Sonnet 5.5 | `Refs: X18-T8` |
| T9 | [x] | 2026-12-23 | Sonnet 5.5, Sonnet 5.6 | `Refs: X18-T9` |

## T0 done
QA stack (`make qa-*`), `seed_qa`, `check_integrity` (clean on the seeded QA data), `TEST_PLAN.md`, `TRACE_MATRIX.md` skeleton, `BUGS.md`, `GAPS.md`.

Runs on the QA stack: backend 4455 passed, 1 failed (B-003, fixed and rerun alone), 4 skipped, coverage 93.48 %; frontend all 156 test files passed (rerun on an idle machine); lint, migrations check, docs, theme, homepage and build passed. Lint ran before the last small edits except `apps/core`, which was rerun.

## T0 browser suite
`make e2e` on the QA stack: first run 90 passed, 12 failed, 1 flaky, 2 skipped (8 failed for a missing setup step, B-005); rerun of those 13 specs after the fix: 16 passed, 1 failed (`licensing.spec.ts`, B-006). Not run: `make ci` as one command (every gate except `hygiene` ran separately, all green), a TOTP sign-in with the QA authenticator, applications in RETURNED, REJECTED and APPEALED states (T4 makes them as it needs them).

Open bugs at the end of T0: B-004 (S4), B-006 (S4). No S1 or S2 open.

## T1 done
New tests: `core/tests/test_x18_settings_sweep.py` (331 cases: 304 passed, 27 skipped for settings with no second valid value), `iam/tests/test_x18_w01_w24.py` (3), `frontend/src/locales/localeParity.test.ts` (68). Browser: auth-staff, auth-totp, auth-citizen, citizen-accounts, files-audit, settings, appearance-editor, ui-style, homepage, homepage-editor, shell: 40 passed. No new bug found. Not run: exploratory sessions (need a person at a browser), SMS log check, public QR and receipt check, the full audit-row sweep of W03–W23.

## T2 done
`RBAC_MATRIX.md` and `rbac_matrix.csv` (9,646 rows): 371 GET routes, 302 behind a permission, 24 built-in roles, a citizen and nobody: 0 leaks, 0 server errors, 0 unexplained refusals. B-007 (S3) found and fixed. New tests: custom roles (4), refund two-person rules (2), matrix (1). Suites rerun: citizen, iam, finance, w63: 922 passed, 4 skipped. Not run: the UI menu per role, writes (POST/PUT/DELETE) per role, the object-level checks, the two seeded custom roles in the generator (only the built-in ones; the custom-role behaviour is in `test_x18_custom_roles.py`).

## Gap fixes after T2
B-004 fixed (tests use `S3_TEST_BUCKET`; 347 file-writing tests passed and the stack's bucket stayed clean). G-005 closed (`make check-realm`). B-006 stays open with its cause written down, for T3. Still for you: G-003 (zones), G-004 (collection without plate/card), G-006 (fee second approver). G-002 (Keycloak refuses brackets in names) needs a real Keycloak call: T6.

## T3 done
New: 256-combination chassis protection sweep (262 tests, all passed), Bangla-digit import test. Fixed: B-006, B-008 (spec hygiene), B-009 (S4, Bangla date in the import). Browser: licensing, chassis-chip, chassis-protection, chassis-switches passed; manufacturer.spec skipped by its own guard (G-008). Suites rerun: fleet, licensing, unknown chassis: 738 passed; integrity clean. Not run: quota increase request, manufacturer licence expiry blocking selection, citizen message timing.

## T4 done
Browser: 15 passed (appeals, approvals, billing, citizen-apply, counter-payments, fitness-renewal, fitness, forms, payments, receipt-page, accident, enforcement-qr, workflows/*). Backend (finance, person, compliance, workflow, police): 1,348 passed, 4 skipped. NID evidence on the QA stack: columns encrypted, nothing in the audit log or in the backend, worker and nginx logs (details in `TRACE_MATRIX.md` W13). **No new bug found and no new test written**: the registration, payment, fitness and approval rules already have dedicated tests; T4 added the browser evidence, the NID and log check, and the matrix rows. Not done: exploratory sessions, the tamper/duplicate/late-callback cases re-derived by me, a look at the printed documents, payment-gateway failure modes beyond the mock.

## T5 done
Browser: 43 passed (assistant, card-photo, channels, dashboard, driving-exam, garage, geo, map, notifications, person, applications, fleet, profiles, rbac, rbac-custom-role, reports, tag-readers, print-style, auth-guard, auth-lockout, homepage-style, ports, prefix, two-ports). Backend (assistant, driving, enforcement, garage, tags, notify, reports, ops, mobile, geo, manufacturing, homepage): 1,561 passed. New: 3 PDF font tests. **No bug found.** Not done: look at every generated PDF by eye (QR, photo, page size), the dashboard figures against the seed by hand, Excel/PDF export of every report, the SMS log and e-mail wording, exploratory sessions.

## T6 done
Dependencies: `pip-audit` 7 Django CVEs (B-010, fixed: 5.2.20), `npm audit --omit=dev` 0, `bandit` no real finding (4 medium: table names from models, one-block AES in the tag handshake as the chip spec says, every outbound call has a timeout). Fuzz loop over every `/api/v1/` route and method as super admin and citizen with hostile query strings and bodies: first run 29 server errors (B-011, fixed), now 0 and every error answer has the standard shape (the QR resolve page keeps its documented `{result}` answer). OpenAPI: every route and method is in the schema. Uploads: SVG with script, HTML as a picture, traversal names refused or neutralised. Headers: API and homepage checked on the live stack; CORS gives no `Access-Control-Allow-Origin` to a foreign origin; `make check-nginx-headers` added. Built frontend: no key-like string, no source maps. Keycloak names: probed on the real server (B-012, fixed). Full backend suite: 5,071 passed, 31 skipped.
Not run: ZAP, semgrep, trivy, schemathesis (not installed, G-010); OTP brute force and session fixation beyond the existing auth-lockout and auth-totp specs; the QA nginx is the dev config, so its headers are thinner than production (the production template is checked by file).

## T7 done
Concurrency: 3 new race tests (double submit, two officers on one task, double day-close); the lock-order concern (mock pay against the gateway callback) was already fixed in the code (comment in `citizen/services.mock_pay_form_fee`). Time: 4 midnight tests (`workflow/tests/test_x18_midnight.py`: payment at 23:55, 00:05 and 00:00 Dhaka over a year end; weekend skip). All 22 beat jobs run once on QA: 22 OK. Accessibility: axe over every officer menu page and the public pages in 3 UI styles and the layout at 360, 768, 1280, 1920 px (`e2e/a11y.spec.ts`): B-013 fixed, all passed. Cross-browser (`e2e/browsers.spec.ts`, `E2E_BROWSER=firefox|webkit`): Firefox 3 passed, WebKit 1 passed and 2 skipped (G-011). Keyboard: Tab reaches a control (Firefox first stops on the scrolling side menu). Decisions built: G-004 partial collection, 30-day clock restart (reset after a reversed registration fee, restart after an overturned appeal), reports use `legal_due_on`, G-009 CSP setting and endpoints, Bangla SMS setting (`SMS_SEND_BANGLA`). G-008 and G-010 run. B-014 found and fixed. **Not run:** ZAP, schemathesis, a screen reader, a full keyboard-only walk of every form (only the Tab check), touch devices.

## T8 done
Performance and operations; details in `PERF.md`. Large data set on the QA stack only (`seed_qa_load`: 40,000 owners, 50,000 vehicles, 40,000 registrations, 80,000 applications, 200,000 invoices, removed again with `--remove`). 28 endpoints measured, now all under 200 ms at p95 (they were up to 1.5 s); 50 users for 5 minutes, no error. B-015 and B-016 fixed. Operations: migrate from zero (2 m 38 s, no change pending), `check --deploy` plus a production settings check (`dscc.P001` to `P007`), and a backup and restore drill on the QA stack (backup 31 s, the QA volumes deleted, restore 2 m 10 s, identical row counts, the stored files checked by hash, `check_integrity` clean). Also built from the decisions of 2026-12-22: the first manufacturer administrator (set-password link by e-mail), the citizen status filter (`CITIZEN_HIDDEN_STATES`) and delete-on-rollback for tag files. Not run: a load run with a real client tool against nginx (G-013), the drill on the VM or the HTTPS rehearsal stack, a drill with the prod compose scripts (`scripts/vm/backup.sh`, `restore.sh`: their service names differ from the QA stack's).

## T9 done, with exceptions

Final regression, fixes B-017 to B-045, `REPORT.md` and `HUMAN_CHECKLIST.md`. Not done: a QA wipe and re-seed. See `REPORT.md` §9.
