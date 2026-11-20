# AGENTS.md — rules for every AI coding agent

This file is the single source of truth for how any AI agent (Claude Code, Codex, Gemini, Cursor, Copilot, local models) works in this repository. `CLAUDE.md` imports it. If a prompt conflicts with this file, stop and ask the human.

## 1. Project in one paragraph

A bilingual (Bangla/English) web system for Dhaka South City Corporation to register e-rickshaws, link each registration to its owner (by NID), drivers, operating zone, ward and garage, collect fees, and monitor the fleet zone by zone. Two portals (Officer, Citizen) plus a field PWA and a public QR verify page, all on one Django REST API with PostgreSQL/PostGIS and Keycloak. Legal basis: S.R.O. 384-Law/2026 as amended by S.R.O. 392-Law/2026.

## 2. Read before you write

| Before you… | Read |
| --- | --- |
| Start any task | `TODO.md` (find your sub-phase), `docs/WORKPLAN.md` (its scope and "done when") |
| Touch a model or migration | `DATABASE.md` |
| Implement a rule, status, fee, limit or deadline | `docs/BUSINESS_RULES.md` |
| Add an endpoint | `docs/API.md` |
| Add a page, string, colour or chart | `docs/UI_GUIDE.md`, `docs/GLOSSARY.md` |
| Add a permission or approval step | `docs/RBAC.md` |
| Handle NID, files, auth, payments | `docs/SECURITY.md` |
| Decide anything architectural | `docs/DECISIONS.md` — add an ADR if you change one |

## 3. Workflow for every sub-phase

Work on **one sub-phase at a time** (e.g. `P2.1`). Never start the next one in the same session unless the human says so.

1. **Orient** — read the sub-phase row in `TODO.md` and `docs/WORKPLAN.md`. List the files you will create or change. If scope is unclear, ask.
2. **Plan** — write a short plan (models → services → API → UI → tests). For anything touching more than ~10 files, show the plan and wait for approval.
3. **Develop** — follow the conventions below. Small, reviewable commits.
4. **Verify** — run `make lint` and `make test`; run the sub-phase's manual check from `docs/WORKPLAN.md`; fix everything red.
5. **Test** — add/extend tests as `docs/TESTING.md` requires (services ≥ 90% line coverage, every business rule has a test that fails if the rule is removed).
6. **Document** — update `TODO.md` (tick items, add follow-ups), `CHANGELOG.md`, and any doc whose facts changed (`DATABASE.md`, `docs/API.md`, …).
7. **Report** — finish with: what was built, files changed, commands run and their results, known gaps, suggested next sub-phase.

## 4. Definition of done (all must be true)

- [ ] Scope of the sub-phase complete; nothing outside it changed without saying so.
- [ ] `make lint` clean (ruff, mypy, eslint, tsc, prettier).
- [ ] `make test` green; new code has tests; no skipped tests without a `TODO(Pn.m)` reason.
- [ ] Migrations created, applied, and reversible (`migrate <app> <prev>` works).
- [ ] Every new UI string exists in both `bn` and `en` locale files.
- [ ] Every new endpoint has permission checks, zone scoping, OpenAPI schema, and `make api-types` was run.
- [ ] Every write path writes an audit record.
- [ ] Docs and `TODO.md` updated; `CHANGELOG.md` entry added.

## 5. Hard rules (never break)

1. **No regulated values in code.** Fees, the 5-per-NID limit, 12-year validity, working-day deadlines, speed limits, time windows → read from `core_regulatory_rule` / `finance_fee_type` via `apps.core.rules`. Tests may set them via fixtures.
2. **NID is PII.** Store only `nid_encrypted` + `nid_hash` + `nid_last4`. Never log, print, put in URLs, cache keys, error messages, or test snapshots. Show masked (`••••4417`) unless the user holds `person.view_full_nid` — and that read is audited.
3. **Zone scope on every query.** Officer endpoints must use `ScopedQuerySetMixin` (or `scope_queryset()` in selectors). A missing scope is a security bug.
4. **Business logic lives in `services.py`** (writes) and `selectors.py` (reads). Views, serializers, signals and model `save()` stay thin. No business logic in signals.
5. **Transactions and locks** for anything that checks a limit or quota (per-NID limit, zone quota, plate serial, number sequences): `transaction.atomic()` + `select_for_update()`.
6. **History is never deleted.** Registrations, ownerships, assignments, payments, inspections, cases and audit rows are append/close-period only. Masters use `is_active`.
7. **Money is `Decimal`**, `NUMERIC(12,2)`, BDT. Never float.
8. **Time zone Asia/Dhaka**, `USE_TZ=True`; deadlines use `apps.core.calendar.add_working_days()`.
9. **Bilingual data** uses paired fields `*_bn` / `*_en`; the API returns both.
10. **External systems only through adapters** in `backend/integrations/` (`PaymentGateway`, `SmsSender`, `NidVerifier`, `InterCcRegistry`). Mock adapter is the default in dev and tests.
11. **No secrets in git.** New settings → `.env.example` with a safe placeholder + README config table.
12. **Do not edit generated files** by hand (`schema.d.ts`, migrations after merge, lockfiles except via the package manager).
13. **Don't add a dependency** without stating why in the report; prefer what's already in the stack.
14. **Never weaken a test to make it pass.** Fix the code or ask.

## 6. Backend conventions (Django)

- Python 3.12, Django 5.2, DRF. Format with `ruff format`; lint with `ruff`; type-check with `mypy` + `django-stubs`.
- Each app: `models.py`, `services.py`, `selectors.py`, `serializers.py`, `views.py`, `urls.py`, `permissions.py`, `admin.py`, `tasks.py`, `enums.py`, `tests/`.
- Models inherit `apps.core.models.BaseModel` (UUID `id`, `created_at/by`, `updated_at/by`). Masters add `is_active`.
- Enums: `models.TextChoices` in `enums.py`, values UPPER_SNAKE, labels via `gettext_lazy` with Bangla in locale.
- Services: plain functions with keyword-only args, typed, take `actor: User`, return model instances, raise `apps.core.exceptions.BusinessRuleError(code, message_bn, message_en)`.
- API: `/api/v1/…`, JSON snake_case, page-number pagination (`page`, `page_size` ≤ 100), filters via `django-filter`, errors in the shape in `docs/API.md`.
- Celery tasks: idempotent, take IDs not objects, retry with backoff for network calls.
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

- Branch per sub-phase: `p2.1-person-registry`. Conventional commits: `feat(person): …`, `fix(finance): …`, `test(workflow): …`, `docs: …`.
- Commit message footer: `Refs: P2.1`.
- Never push to `main` directly; never force-push shared branches; never commit `.env`, dumps, or real personal data.

## 9. When you are unsure

Stop and ask when: a Gazette rule is ambiguous, a change would alter a table in `DATABASE.md` beyond the sub-phase, a test needs real credentials, or a requirement conflicts with a hard rule. Write the question with the options you see and your recommendation.

## 10. Multi-agent use

If several agents work in parallel: one sub-phase per agent, separate branches, and a **reviewer agent** (different model or fresh session) checks each branch against §4 and `docs/TESTING.md` before merge. Agents never edit the same migration folder concurrently — schema changes merge in order of `TODO.md`.
