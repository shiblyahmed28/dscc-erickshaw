# AGENTS.md — rules for every AI coding agent

This file is the single source of truth for how any AI agent (Claude Code, Codex, Gemini, Cursor, Copilot, local models) works in this repository. `CLAUDE.md` imports it. **`docs/REVISION_X.md` wins** over this file's older text, `docs/REVISION_W.md`, older documents and older prompts. If a prompt conflicts with this file or `REVISION_X.md` in a way they do not settle, stop and ask the human.

## 1. Project in one paragraph

A bilingual (Bangla/English) web system for Dhaka South City Corporation to register e-rickshaws, link each registration to its owner (by NID), drivers, operating zone, ward and garage, collect fees, and monitor the fleet zone by zone. Three kinds of staff organisation (DSCC, the police, vehicle manufacturers) work in the Officer portal by role and scope; owners use the Citizen portal (the two portals can run on two origins); there is also a field PWA and a login-only QR page. All of it runs on one Django REST API with PostgreSQL/PostGIS and Keycloak. The application lifecycle (buy form → Form-1 → fitness → registration fee → DSCC verification → CRO → issuance → handover) is defined in `docs/REVISION_W.md`, as changed by `docs/REVISION_X.md`, which also adds the licensing modules (§5, rule 22). "Dhaka South" means DSCC; the city's name, code, logo and address become settings (X2.5). Legal basis: S.R.O. 384-Law/2026 as amended by S.R.O. 392-Law/2026.

## 2. Read before you write

| Before you… | Read |
| --- | --- |
| Start any task | `CONTEXT_CLAUDE.md`, `TODO.md`, `docs/REVISION_X.md`, the sub-phase's prompt (its scope and "done when") |
| Touch a model or migration | `DATABASE.md` |
| Implement a rule, status, fee, limit or deadline | `docs/BUSINESS_RULES.md` |
| Add an endpoint | `docs/API.md` |
| Add a page, string, colour or chart | `docs/UI_GUIDE.md`, `docs/GLOSSARY.md` |
| Add a permission or approval step | `docs/RBAC.md` |
| Handle NID, files, auth, payments | `docs/SECURITY.md` |
| Decide anything architectural | `docs/DECISIONS.md` — add an ADR if you change one |
| Touch the lifecycle, a status, a stage or a gate | `docs/REVISION_X.md`, `docs/REVISION_W.md`, `backend/apps/workflow/engine.py`, `transitions.py`, `seed_policies.py` |
| Add a setting (DSCC, Police or System) | `backend/apps/core/settings_registry.py` (ADR-W-008): one `SettingDef` line, read with `settings_store.get_value` |
| Add a notification event | `backend/apps/notify/` (`catalogue.py`, `event_names.py`, `defaults.py`: all three, bn and en; a completeness test fails otherwise) |
| Deploy or upgrade a server | `DEPLOY.md` (§12 for the Revision W upgrade) |

## 3. Workflow for every sub-phase

Work on **one sub-phase at a time** (e.g. `P2.1`). Never start the next one in the same session unless the human says so.

1. **Orient** — read the sub-phase row in `TODO.md` and its prompt in `docs/prompts/`. List the files you will create or change. If scope is unclear, ask.
2. **Plan** — write a short plan (models → services → API → UI → tests). For anything touching more than ~10 files, show the plan and wait for approval.
3. **Develop** — follow the conventions below. Small, reviewable commits.
4. **Verify** — run the checks §10a "Which checks to run" requires, and the sub-phase prompt's Verify and manual checks; fix everything red.
5. **Test** — add/extend tests as `docs/TESTING.md` requires (services ≥ 90% line coverage, every business rule has a test that fails if the rule is removed).
6. **Document** — update `TODO.md` (tick items, add follow-ups), `CHANGELOG.md`, and any doc whose facts changed (`DATABASE.md`, `docs/API.md`, …).
7. **Report** — finish with: what was built, files changed, commands run and their results, known gaps, suggested next sub-phase.

## 4. Definition of done (all must be true)

- [ ] Scope of the sub-phase complete; nothing outside it changed without saying so.
- [ ] For a code change, `make ci` green (for documents only, see §10a "Which checks to run"; the single local gate: stack healthy, hygiene, lint, migrations, tests with coverage gates, build). `make lint` alone must be clean as well (ruff, mypy, eslint, tsc, prettier). This is the only gate: Revision X has no GitHub Actions (`REVISION_X.md` §2).
- [ ] Tests green (inside `make ci`); new code has tests; no skipped tests without a `TODO(Pn.m)` reason.
- [ ] Migrations created, applied, and reversible (`migrate <app> <prev>` works).
- [ ] Every new UI string exists in both `bn` and `en` locale files.
- [ ] Every new endpoint has permission checks, zone scoping, OpenAPI schema, and `make api-types` was run.
- [ ] Every write path writes an audit record.
- [ ] A new permission is in `iam/registry.py` with a role grant, `seed_permissions` + `seed_roles --add-missing` were run, and the permission-count test (`iam/tests/test_admin_api.py`) is updated; a new notification event is in the notify catalogue, names and defaults; a new setting is in the registry.
- [ ] Existing tests that encode a rule you changed are moved to the new rule **with the reason in the ADR or CHANGELOG** (hard rule 14 stays: never loosen a test to hide a failure).
- [ ] Docs and `TODO.md` updated; `CHANGELOG.md` entry added.

## 5. Hard rules (never break)

Rules 2, 17 and 19–23 are Revision X (`docs/REVISION_X.md` §3). **X2.1 removed masking from the code** (ADR-X01, ADR-X24): do not add any back. Show a NID with `pii.plain_nid`; stored JSON keeps it sealed (`pii.seal`).

1. **No regulated values in code.** Fees, the 5-per-NID limit, 12-year validity, working-day deadlines, speed limits, time windows → read from `core_regulatory_rule` / `finance_fee_type` via `apps.core.rules`. Tests may set them via fixtures.
2. **No masking for staff; the NID stays protected.** Staff screens, PDFs, reports, exports and the audit log show NID, mobile, email and address in full. Store the NID only as `nid_encrypted` + `nid_hash` + `nid_last4` (encrypted at rest). Never put a NID in a URL, query string, cache key, log line or error message; a NID search uses a POST body or a header. Zone and permission checks (rule 3) still decide **who** sees a record.
3. **Zone scope on every query.** Officer endpoints must use `ScopedQuerySetMixin` (or `scope_queryset()` in selectors). A missing scope is a security bug.
4. **Business logic lives in `services.py`** (writes) and `selectors.py` (reads). Views, serializers, signals and model `save()` stay thin. No business logic in signals.
5. **Transactions and locks** for anything that checks a limit or quota (per-NID limit, zone quota, plate serial, number sequences): `transaction.atomic()` + `select_for_update()`.
6. **History is never deleted.** Registrations, ownerships, assignments, payments, inspections, cases and audit rows are append/close-period only. Masters use `is_active`.
7. **Money is `Decimal`**, `NUMERIC(12,2)`, BDT. Never float.
8. **Time zone Asia/Dhaka**, `USE_TZ=True`; deadlines use `apps.core.calendar.add_working_days()`.
9. **Bilingual data** uses paired fields `*_bn` / `*_en`; the API returns both.
10. **External systems only through adapters** in `backend/integrations/` (`PaymentGateway`, `SmsSender`, `NidVerifier`, `InterCcRegistry`). Mock adapter is the default in dev and tests.
11. **No secrets in git.** New settings → `.env.example` with a safe placeholder + README config table.
12. **Do not edit generated files** by hand (`schema.d.ts`, migrations after they are committed, lockfiles except via the package manager).
13. **Don't add a dependency** without stating why in the report; prefer what's already in the stack.
14. **Never weaken a test to make it pass.** Fix the code or ask.
15. **Every status change goes through `workflow.transitions.set_state`** and every stage opens through the engine; no `Application.objects.update(state=…)` outside tests and data migrations. Gates (`workflow/gates.py`) guard steps that must not be clicked through (for example `HANDED_OVER`).
16. **Lock order** when several rows are locked: person → zone → vehicle (issuance), and invoice → application (payments, the fee-deadline job). A new code path that takes them in another order can deadlock.
17. **Secrets stay hidden.** Passwords, one-time codes, login and API tokens and encryption keys (the NID pepper included) are never shown and never written to a log, an audit row, an error or a response.
18. **Dev tools never run in production:** simulators, `purge_demo_data`, mock outboxes and `PAYMENT_MODE=mock` are refused or guarded; do not add a path that makes them reachable.
19. **Citizens see only their own records, and every refusal to a citizen is neutral:** it never reveals whether a person, chassis or record exists, or its status.
20. **Sample and test data are invented but realistic:** NIDs of 10, 13 or 17 digits (no 999 prefix required), Bangla names, `01XXXXXXXXX` mobiles, real-looking addresses. Never real people.
21. **Every value comes from configuration** (extends rule 1): every fee, limit, quota, validity, pass mark, deadline and time window is read from master settings, the fee table or the rules tables. **Only administrators** open or change master settings (super admin; DSCC admin for DSCC settings; police admin for Police settings).
22. **Modules** (`REVISION_X.md` §4): Registration, Police fitness, Traffic enforcement, Manufacturer, Driving licence, Garage and charging, Finance, Reports, Administration, plus the shared licensing engine (`licensing`). New modules get their own Django apps (`manufacturing`, `driving`, `garages`, `licensing`); existing working code is not moved.
23. **Every page and action is a permission** in `iam/registry.py`, so administrators can build custom roles. Register each new permission, setting, fee code, document type, notification event, role grant and menu item completely: registry, seed, migration where needed, the count tests that guard them, Bangla and English, and from X3.5 a `module` attribute.

## 6. Backend conventions (Django)

- Python 3.14 (ADR-018), Django 5.2, DRF. Format with `ruff format`; lint with `ruff`; type-check with `mypy` + `django-stubs`.
- Each app: `models.py`, `services.py`, `selectors.py`, `serializers.py`, `views.py`, `urls.py`, `permissions.py`, `admin.py`, `tasks.py`, `enums.py`, `tests/`.
- Models inherit `apps.core.models.BaseModel` (UUID `id`, `created_at/by`, `updated_at/by`). Masters add `is_active`.
- Enums: `models.TextChoices` in `enums.py`, values UPPER_SNAKE, labels via `gettext_lazy` with Bangla in locale.
- Services: plain functions with keyword-only args, typed, take `actor: User`, return model instances, raise `apps.core.exceptions.BusinessRuleError(code, message_bn, message_en, *, status=None, data=None)` (or `BusinessRuleError.from_code(code, **fmt)` for catalogue messages in `apps/core/messages.py`; `ConflictError` for 409).
- Models: call `obj.stamp(actor)` before saving to set `created_by`/`updated_by`. Every write path calls `apps.core.audit.record(actor=…, action=…, entity=…, entity_id=…, before=…, after=…)` (secrets are redacted and a NID is sealed for you). Numbers come from `apps.core.numbering`, regulated values from `apps.core.rules`, deadlines from `apps.core.calendar`, files from `apps.core.files.upload`. (The audit log hides secrets only, `audit.SECRET_KEYS`; X2.1.)
- API: `/api/v1/…`, JSON snake_case, page-number pagination (`page`, `page_size` ≤ 100), filters via `django-filter`, errors in the shape in `docs/API.md`.
- Celery tasks: idempotent, take IDs not objects, retry with backoff for network calls. A nightly job takes an explicit `today`, isolates one record's failure from the rest, and claims what it sends with a conditional update so a repeat sends nothing twice.
- Settings: DSCC, Police and System values live in the settings registry (`core/settings_registry.py`, `settings_store`); regulated values (fees, limits, deadlines) stay in `core_regulatory_rule` / `finance_fee_type`.
- Events: `events.emit(code, payload=…)`; subscribers are asynchronous and must not assume they run inside the caller's transaction.
- Migrations: one per logical change, named (`0004_registration_plate_unique`). Data migrations separate from schema migrations. Raw SQL (views, exclusion constraints) via `RunSQL` with reverse SQL.

## 7. Frontend conventions (React)

- TypeScript strict. Function components + hooks. No `any` without a comment.
- Feature folders: `src/features/<module>/{pages,components,api,hooks,types.ts}`. Shared code in `src/shared/`.
- Server state with TanStack Query (one `api/*.ts` per feature using the typed client from `schema.d.ts`). No server data in global stores.
- Forms: React Hook Form + Zod; error messages from i18n keys.
- Every visible string via `t('ns:key')`; numbers/dates/money via `src/shared/i18n/format.ts` (Bangla digits when `bn`).
- Styling: Tailwind utilities + theme CSS variables from `src/shared/theme/`; never hard-code a colour; zone colours come from the API.
- Permission-gate pages and actions with `<Can perm="…">` / `usePermission()`; hiding is UX only — the API enforces.
- Accessibility: labelled inputs, keyboard reachable, focus visible, 44px targets.

## 8. Git

- **Single branch: all work happens directly on `master`.** (The human's decision of 2026-12-07: `puku` was fast-forwarded into `master` and deleted, tag `pre-review`; this reverses ADR-X45, under which `puku` had replaced `master` from 2026-12-03.) Do not create branches, worktrees or pull requests, and do not merge. If a prompt mentions a branch, merging or a PR, ignore that part; "dependency merged" means "the earlier sub-phase is committed on `master` and its Verify section passed". Older prompts, handoff entries and reports that say `puku` mean `master` now.
- **Commit at the end of every sub-phase**, only after its Verify section is green: one commit (or a few if the change is large) with a conventional message, e.g. `feat(person): person registry with protected NID`, and footer `Refs: P2.1`. Never leave a finished sub-phase uncommitted, and never commit red tests.
- **End of each phase:** after the phase exit check, commit any remaining docs and tag it: `git tag -a phase-<n> -m "Phase <n> complete"` (e.g. `phase-0`, `phase-W7`). Push `master` and tags if a remote exists. A phase audit adds `phase-<n>-audited` (fixes: `fix(<area>): audit Phase <n> — <ID> gaps and bugs`, footer `Refs: <ID>, audit`; report in `docs/reports/audit-phase-<n>.md`).
- Before starting a sub-phase, `git status` must be clean; if not, stop and tell the human.
- Never force-push, never rewrite history (`rebase -i`, `reset --hard` on pushed commits); never commit `.env`, dumps, or real personal data.

## 9. When you are unsure

Stop and ask when: a Gazette rule is ambiguous, a change would alter a table in `DATABASE.md` beyond the sub-phase, a test needs real credentials, or a requirement conflicts with a hard rule. Write the question with the options you see and your recommendation.

## 10a. Running the tests (read this before starting a long run)

- **Every session runs the tests with the whole machine** (the human's standing instruction, 2026-11-30; reaffirmed 2026-12-04). Run them **through `make`** (`make ci`, `make test-be`, `make test-fe`, `make e2e`): these targets hold the CPU's performance mode for the length of the run (`infra/scripts/full-speed.sh`; on battery it says so and changes nothing, so plug in first). Wrap a long direct command the same way: `infra/scripts/full-speed.sh docker compose …`. No container has a CPU or memory limit, so do not add one; backend tests use every thread and `make lint` runs both halves side by side. The e2e specs still run **one at a time** (they share an officer, a mailbox and the dev database): speed never justifies skipping, retrying away or weakening a test.
- **Standing rule for every session, old and new (the human, 2026-12-07):** every heavy task uses the whole machine: all CPU threads and all the RAM. That covers `make ci`, `make test-be`, `make test-fe`, `make e2e`, a direct `pytest` or `vitest` or `playwright` run, a re-run of a failed test, `make migrate` and the migration checks, lint, build, seeds and simulators. Always start them **through `make`** or wrap them: `infra/scripts/full-speed.sh sg docker -c 'docker compose …'`. Never lower the workers (`PYTEST_WORKERS` stays `logical`), never add a CPU or memory limit to a container, never run a heavy command bare. Only the one-session-at-a-time rule for the shared test database and the one-at-a-time e2e specs limit parallelism. **Repeated by the human on 2026-12-11:** it holds in every session, new ones included, for `make`, tests, re-runs, migrations, one-off executions and browser tests alike. `make test-be-path` runs in parallel since that day (it did not, and a targeted run of 573 tests went one at a time).
- **The `sg docker -c` wrapper.** On this machine the `docker` binary is behind a sandbox, so every docker command runs as `sg docker -c 'docker compose …'`. `sg` is `setgid`: it enters the user's group, runs the command with the sandbox's rules and drops back. It changes nothing about the command — the same `make` targets, the same containers, the same database.
- **Every long process is watched, not waited for.** A run that takes more than a couple of minutes is started in the background and polled at an interval (the `/loop` skill, 30 s): check the progress meter has moved, look for a new `E` or `F` marker, and check the process is not stuck. A frozen meter for several intervals means a deadlock (usually two pytest sessions on the shared database) — stop the run and fix the cause rather than waiting it out.
- **One pytest session at a time** on the shared test database. Two sessions (yours and a subagent's, or two terminals) deadlock each other and give false failures. Subagents that only read and report (reviewers, auditors) must be told **not to run tests**. **Do not edit a source file while a suite is running**: the workers import the modules at start-up and a mid-run edit produces phantom `FieldError`s and setup errors that look like real failures.
- A targeted run: `docker compose exec backend python -m pytest <paths> -q -p no:cacheprovider`; add `-n logical --dist worksteal` for more than a few dozen tests (`auto` would use physical cores only, ADR-X13). `make test-be` and `make ci` run the backend suite **in parallel** (pytest-xdist, one test database per worker; ADR-W-036). "One session at a time" still applies: the workers belong to one session. `PYTEST_WORKERS=0` runs the tests one at a time, for example to tell a real failure from one that only happens in parallel (a test that fails only in parallel depends on shared state: fix the test, do not switch parallel off).
- The full backend suite with coverage took **16 minutes** in parallel and 64 minutes one at a time (2026-11-30, dev laptop with 4 cores / 8 threads, plugged in; the parallel run was in `performance` power mode). That run used 4 workers; since ADR-X13 there are 8 (pytest time 781 s against 885–919 s with 4, same laptop). `make ci` (the gate) runs it once, then the frontend suite and the build. Run `make ci` once, at the end, after the targeted runs are green; if it fails, fix and run it again. Run the frontend tests and the build on their own first (`make test-fe-ci build-fe`, about 2 minutes) when the change touches them.
- Time-dependent code is tested with `time_machine`; jobs take an explicit `today`.
- `make simulate-days` and `make simulate-application` **write to the dev database**; for a check that must not leave data, run the job inside a rolled-back transaction in `manage.py shell`.

### Which checks to run (ADR-X15; this wins over a "run everything" line anywhere else)

1. **Documents-only change** (every changed path is a `*.md` file or under `.claude/`): run `make hygiene` and check that no relative link in the changed `*.md` files is broken. No `make ci`, no `make e2e`. Any other path (code, tests, configuration, `Makefile`, Compose, `infra/`, dependencies) makes it a code change.
2. **Reuse a green result** (a baseline, a Verify step, a phase exit check) when `git diff --name-only <tested commit>` and the untracked files show only documents-only paths. Name the tested commit and say "reused"; never present it as a new run. `STATUS.md` records the tested commit.
3. **Never run twice:** when a prompt's Verify lists `make test-be`, `make test-fe`, `make lint` and `make ci`, run `make ci` only (it contains them). While working, run targeted tests.
4. **Browser tests (`make e2e`)** only when the change touches the app or the test setup (`backend/`, `frontend/`, `nidmock/`, `infra/`, Compose, the `Makefile` test targets), or when the prompt's Verify, the phase exit check or the human asks.
5. If the human says to run no tests, run none, say what is unverified, and **do not commit untested code**.

## 10b. Progress tracking (TODO.md + STATUS.md)

Sessions are cleared often; these two files and `CONTEXT_CLAUDE.md` are the project's memory.
- **One repository as the memory** (Revision X, ADR-X20): the human has two Claude accounts, both their own, and uses **either one for everything** (building, ★ reviews, audits, handoffs). Never ask them to switch accounts; where a prompt, the playbook or an older document says "account A" or "account B", read "a session on either account". ★ reviews and phase audits stay required, in a fresh session with the read-only agents, **at the end of each phase** (ADR-X38). Only one session works at a time. An account does not see the other's private memory, so anything both need goes into the repository. If you find changes you cannot explain, ask before touching them.
- **Handoff rule:** every session starts with `/catchup` (or reads `CONTEXT_CLAUDE.md` → `STATUS.md` → the current part of `TODO.md` → `docs/REVISION_X.md`) and ends with `/handoff` (handoff entry, STATUS, TODO, commit, push). Update the system map in `CONTEXT_CLAUDE.md` when its facts change.
- **Session start:** after `CONTEXT_CLAUDE.md`, read `STATUS.md`, then `TODO.md`. Tell the human in 3 lines: last completed sub-phase, what is in progress, the next sub-phase.
- **End of every sub-phase** (before the commit, included in it): tick the items in `TODO.md`, set its "Current sub-phase" line to the next sub-phase; update `STATUS.md` (Now table, Next to-do top 3, Completed row with date/commit/review, Phases table, blockers, decisions, gaps, one session-log line). The two files must agree.
- **Stopping with unfinished work** (context long, human ends the day, blocked): fill the "In progress" section of `STATUS.md` (done so far, remaining, whether tests are red) and mark the sub-phase `[~]` in `TODO.md`. Commit this only if tests are green; otherwise leave it uncommitted and say so.
- **End of a phase:** set the phase row to done with its tag.
- **Gaps, bugs and manual tests are always recorded.** At the end of every sub-phase and phase, `TODO.md` (under the sub-phase) and `CHANGELOG.md` (in its entry) list: **Gaps** (what is missing or deferred, and why), **Bugs** (found and fixed, or open), **Manual tests** (what the human must check and, once done, the result). Update any other `.md` file whose facts changed.
- **Revision X (current):** `docs/REVISION_X.md` is the source of truth; prompts are `docs/prompts/X*.md`, run as `docs/prompts/X_PLAYBOOK.md` says. Revision W stays valid for everything Revision X does not change. W9.1, W9.2, W10.1, W10.2, W12.1 and W12.2 are superseded (X4, X6, X7, X9.2). `STATUS.md` has the live position.
- **Earlier revisions (history):** P and R prompts were built or superseded and were removed in X0.3 (git tag `pre-X` has them). W0.1–W8.2 and W11.1 prompts stay in `docs/prompts/` as the record of what was built.
- **Every final report starts with:**
  ```
  ✅ Completed: <ID> — <name>  (Phase <n>: <done>/<total> sub-phases · `Revision X: <done>/38`)
  ➡️ Next sub-phase: <ID> — <name> (docs/prompts/<file>)
  📋 Next to-do: 1) … 2) … 3) …
  ⚠️ Needs you: … (human checks, inputs from DSCC)
  ```
  The report must say plainly **which sub-phase was just finished, what the next work is and which sub-phase comes next** (the first three lines above), so the human never has to ask.

## 10. Multi-agent use

Work is sequential: one sub-phase at a time on `master`, in the order of `TODO.md`. Sub-phases marked ★ in `docs/prompts/X_PLAYBOOK.md` need an independent review (a fresh session and the `phase-reviewer` agent, ADR-X20); a **phase audit** (`/audit-phase`) checks a closed phase against its prompts with the `subphase-auditor` agent. **Both are done at the end of the phase (ADR-X38, the human, 2026-12-03):** build every sub-phase of the phase, then audit it and review its ★ sub-phases in a fresh session, before the next phase starts. Never ask for a review between two sub-phases of one phase. Each ★ sub-phase keeps its in-session `phase-reviewer` and `make ci`. This wins over the playbook, the prompts and `.claude/commands` where they ask for a review first. A **reviewer session** (fresh session or different model) may check the latest sub-phase's commit(s) (`git show` / `git diff phase-<n>..HEAD`) against §4 and `docs/TESTING.md`; fixes become a new commit `fix(...): review findings, Refs: <ID>`.
