# TESTING.md — strategy and verification

## 1. Layers

| Layer | Tool | What | Minimum |
| --- | --- | --- | --- |
| Unit — services/selectors | pytest-django, factory_boy | every business rule, state transition, calculation | 90% line coverage of `services.py`, `selectors.py`, `engine.py`, `rules.py`, `calendar.py` |
| API | DRF `APIClient` | permission (403), scope (404), happy path, validation errors, error envelope | one test per action per viewset |
| Database | pytest with real PostGIS | exclusion constraints, partial uniques, views, concurrency (threads + `select_for_update`) | every constraint in DATABASE.md |
| Frontend unit | Vitest + Testing Library | formatters, `Can`, forms (Zod), components | 70% of `src/shared` |
| E2E | Playwright | critical journeys (below) | listed journeys green |
| Load | k6 or Locust | dashboard + list endpoints | P7.2 targets |
| Security | ZAP baseline, pip-audit, npm audit | | P7.1 |

Coverage gates (enforced locally by `make ci`): backend **80%** (`pyproject.toml` `fail_under`), frontend **60%** lines/statements for `src/shared` (`vitest.config.ts` thresholds), raised toward the 70% target in P7. Never lower a gate without approval.

## 2. Rules for tests

- Tests never hit real external services. Adapters default to mocks; Keycloak is mocked in unit/API tests (signed test JWTs with a local key), real in e2e.
- No real personal data; factories generate synthetic Bangla/English names and valid-format fake NIDs.
- Time-dependent logic uses `freezegun` / `time_machine` (renewals, SLA, life end).
- Each business rule test must fail if the rule is removed (assert the refusal or flag, not just success).
- Fixtures for regulated values come from the seed commands, not literals in tests.

## 3. Critical E2E journeys

| ID | Journey | From |
| --- | --- | --- |
| E1 | Staff login with TOTP; language + theme switch persist | P0.4 |
| E2 | Admin creates custom role + user; user sees restricted menu (`e2e/rbac.spec.ts`: also disable/enable, last-admin guard, audit) | P1.2 |
| E3 | Operator assisted entry → counter application | P2.3 |
| E4 | Citizen email-OTP login → NEW application → submit | P3.1 |
| E5 | Full approval chain → plate/QR/Blue Book issued | P3.4 |
| E6 | Failed inspection → defect notice → re-inspection → countersign (`e2e/fitness.spec.ts`) | P3.3 |
| E7 | Registration issued after approval: plate, Blue Book, signed QR, public verify, tamper (inside `e2e/approvals.spec.ts`) | P3.4 |
| E8 | Cancellation rejected → rejection letter → counter appeal → rank rule (`e2e/appeals.spec.ts`); NID WARN/BLOCK, senior overturn and concurrency are covered by backend tests | P3.5 |
| E9 | Submit an application with an owner email → Bangla email in Mailpit; the officer's bell shows the in-app notification and "mark all read" clears it (`e2e/notifications.spec.ts`; run with `EMAIL_MODE=mailpit`) | P3.6 |
| E10 | Counter application invoice ৳১০,১০০ paid by the receipt; fitness fee blocks the inspection until paid (test mode); Dues & invoices page (`e2e/billing.spec.ts`; renewal time travel is in the backend tests and `make simulate-days`) | P4.1 |
| E11 | Mock bKash checkout: Fail leaves the invoice unpaid, Success pays it, one receipt, an already paid invoice is refused, the Payments page lists them (`e2e/payments.spec.ts`; written in P4.2, not yet run; the P4.2 prompt's "E7" is the old numbering) | P4.2 |
| E12 | Dashboard: "Legally eligible" and "Revenue" tiles open the rows behind them, "View all" keeps the filters in the URL, filters survive a reload (`e2e/dashboard.spec.ts`); map zone click (badge → popup → zone dashboard, layer choices survive a reload) is `e2e/map.spec.ts` | P5.2, P5.3 |
| E13 | Field scan: eligible / revoked / out of zone | P6.1 |

## 4. Verification commands per sub-phase

```bash
make ci                         # THE local gate: wait-healthy, hygiene, lint, check-migrations, test-be-ci, test-fe-ci, build-fe
make lint                       # ruff, mypy, eslint, tsc, prettier --check
make test-be                    # pytest -q (fast, no coverage gate)
make test-fe                    # vitest run
make test-be-ci                 # pytest with coverage + the 80% gate (writes backend/coverage.xml, htmlcov/)
make test-fe-ci                 # vitest with coverage thresholds for src/shared
make check-migrations           # makemigrations --check --dry-run + manage.py check
make wait-healthy               # waits until every service is healthy (fails if one is down)
make e2e                        # only for sub-phases that add/affect a journey
docker compose exec backend python manage.py makemigrations --check --dry-run   # no missing migrations
docker compose exec backend python manage.py migrate <app> <previous>  && make migrate   # reversibility
docker compose exec backend python manage.py check --deploy --settings=config.settings.prod   # from P7.1
make api-types && git diff --exit-code frontend/src/shared/api/schema.d.ts   # types up to date
```

## 5. Manual verification

Each sub-phase prompt in `docs/prompts/` has a **Done when** section. The agent performs it (or describes exactly how the human performs it) and reports the result.

## 6. Review checklist (reviewer agent / human)

- [ ] Scope matches the sub-phase; no drive-by changes
- [ ] Hard rules (AGENTS.md §5) respected — especially NID, scope, regulated values, transactions
- [ ] Migrations readable, reversible, named
- [ ] Tests meaningful (would fail without the code)
- [ ] bn + en strings present; numbers formatted via helpers
- [ ] Docs updated

### E2E users that need the Keycloak first-login screens
`e2e/rbac.spec.ts` creates a user through the UI, so the new account really goes through Keycloak's required actions. The spec handles the screens in whichever order Keycloak shows them (authenticator enrolment and password change) and generates the TOTP code with `totp()` from the secret shown for manual entry. If those screens become flaky, create the user and clear its required actions with the Keycloak admin API (`helpers.ts`) instead. The test leaves a disabled Django user and a custom role in the dev database and deletes the Keycloak user.

## Time travel (P4.1)
Nightly jobs (`apps/compliance/jobs.py`) and cycle functions take an explicit `today`; tests pass any date (`period_of`, `ensure_cycles(today=…)`, `jobs.run_all(day)`) and countersign certificates under `time_machine.travel`. `make simulate-days DAYS=n` runs the same jobs day by day on the dev database and **writes to it** (dev only; refuses when `DEBUG` is off): to look without keeping, run it inside `transaction.atomic()` in a shell and roll back. Never run two pytest runs at once (shared test database).

## Reports (P5.1)
`apps/reports/tests/conftest.py` builds a small fleet with known answers (documented in its docstring); `test_reports.py` has one test per question Q1-Q13, the SQL-vs-Python eligibility parity test, filters and the FY boundary, scope (officer vs admin = sum of zones), drill-down counts equal to KPI counts, the materialised view after a refresh, trends (history + live today), cache invalidation and endpoint permissions. Scan results are tested in `apps/ops/tests/test_scan.py` (each result, the 20 m buffer, zone edges, idempotency). `manage.py kpi_benchmark --vehicles N --scans M` times the selectors in a scratch database `dscc_bench` (never dev data) and refuses to report if the benchmark user sees no vehicles. Heavy runs write a lot of WAL: watch free disk space.

**Deployment (compose-only):** `make prod-config` validates `docker-compose.prod.yml`; `infra/scripts/smoke-prod.sh <env-file>` checks a running prod stack (health, four apps and deep links, Keycloak issuer under `/auth`, static files, bucket path, only `web` published, all services healthy, one-shots exited 0); `apps/iam/tests/test_bootstrap_admin.py` covers the first-admin command (one user, temporary password, idempotent, password never printed).

## How the suites are run (updated 25 Dec 2026)

- `make ci`, `make test-be`, `make test-fe`, `make e2e`, `make test-be-ci`, `make test-fe-ci` and `make build-fe` run through `infra/scripts/full-speed.sh` (performance mode on mains power). Backend tests run in parallel, one test database per worker (ADR-W-036). One test session at a time.
- **Every run uses the whole machine** (ADR-X47). The backend suite starts one xdist worker per CPU thread (`PYTEST_WORKERS ?= logical`); vitest starts one worker per thread as well (`maxWorkers` in `vitest.config.ts` — its default would leave one of the eight threads idle). The app containers have **no CPU or memory limit** (AGENTS.md §10a), so the worker pools always see the whole machine; only the shared memory is set (`APP_SHM_SIZE`, 2 GB), because Docker's 64 MB default is too small for PostgreSQL and for Chromium in the e2e container.
- The lint checks run side by side: `infra/scripts/parallel-lint.sh` runs `ruff check`, `ruff format --check` and `mypy` together (the same for `eslint`, `prettier --check` and `tsc`) and fails if any one of them fails.
- Browser tests run one spec at a time. They need one development-only setting and have a sign-up limit of 60 requests an hour: `frontend/e2e/README.md`. A failed test is **not** retried (X11): a test that passes only the second time hides a real fault. A page gets 15 s to show something and a test 90 s, more where a spec says so. The browser has a network of its own (`infra/e2e/forward.mjs` passes the localhost ports on): on the computer's own network, any container that started or stopped made Chrome drop its requests (`ERR_NETWORK_CHANGED`). One worker is a correctness limit, not a speed one: every spec shares the officer, the inbox, the Keycloak session and the database.
- The specs expect the classic look: `make e2e-style STYLE=classic FULL=1 [SPECS=…]` sets it and puts the old look back. `make qa-fresh` runs the first-day test on an empty `dscc-qa` stack. Never edit a file under `frontend/` or `backend/` during a run: the development servers reload.
