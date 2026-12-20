# TEST_PLAN — X18 full system test

The brief is [`../prompts/X18-full-system-test.md`](../prompts/X18-full-system-test.md). This file says how it is run here.

## Scope

Everything up to X16 and X17. **Not in scope:** the mobile app (M2.2 on), the DSCC Ride app and server (RD), X11, X15. X10.8 (homepage) is built and committed, so W26 tests the homepage **as it is now**, although the brief (written earlier) lists X10.8 as not built.

## Environment

| | QA | Development (never touched) |
| --- | --- | --- |
| Compose project | `dscc-qa` | `dscc` |
| Env file | `.env.qa` (git-ignored, written by `infra/scripts/qa.sh env` with fresh secrets) | `.env` |
| Network | `dscc-qa_net` (`docker-compose.qa.yml`) | `dscc_net` |
| Citizen / officer | 8280 / 8290 | 8080 / 8090 |
| Keycloak / mail / mock NID | 8281 / 8225 / 8230 | 8081 / 8025 / 8030 |
| MinIO API / console, PostgreSQL | 9202 / 9201, 5633 | 9002 / 9001, 5433 |

SMS goes to the SMS log (`SMS_PROVIDER=mock`), mail to Mailpit, payments to the mock gateway. No real key is in `.env.qa`.

| Command | Does |
| --- | --- |
| `make qa-up` | start, wait until healthy, create the e2e logins |
| `make qa-seed` | the demo set, then the QA seed |
| `make qa-run T="ci e2e"` | any Makefile target against the QA stack |
| `make qa-down` | stop (data stays) |
| `make qa-reset` | delete the **QA** volumes and start again (asks) |

The script refuses to run when Compose resolves to any project but `dscc-qa`.

## Data

`seed_demo` (roles, five licensed manufacturers, chassis, garages, registrations, drivers, cases, applications in progress, citizen accounts) and then `seed_qa` (custom roles, a two-role user, zone officers, TOTP for staff, the states the demo set does not make). What `seed_qa` does and does not make yet is listed in [`PROGRESS.md`](PROGRESS.md).

**Officer sign-in in tests.** QA staff have a TOTP credential made from `QA_TOTP_SECRET` in `.env.qa` (HMAC-SHA1, 6 digits, 30 s; the key is the characters of the value). `e2e.officer@dscc.local` is exempt (realm role `mfa-exempt-e2e`), as in development. Passwords are `DEMO_STAFF_PASSWORD` and `DEV_SEED_PASSWORD` in `.env.qa`. None of these is ever printed or committed.

## Workflows and kinds of test

W01–W28 are in the brief §3, tracked in [`TRACE_MATRIX.md`](TRACE_MATRIX.md). Each at three levels: (a) API test in `backend/tests/system/`, (b) Playwright spec in `frontend/e2e/system/`, (c) exploratory session noted in `EXPLORATORY.md`. Kinds of test: brief §4.

`manage.py check_integrity` (read-only) runs after every stage on the QA database.

## Running rules

One pytest session at a time; heavy runs through `make` or `infra/scripts/full-speed.sh`; browser specs one at a time. Never weaken a test (brief §0 rule 3).

## Entry and exit criteria

Entry: the QA stack is healthy and seeded. Exit: brief §5 "Exit criteria for X18".
