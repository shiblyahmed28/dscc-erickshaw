# STATUS.md — where the project stands

> Updated by the agent at the end of **every** sub-phase, at the end of every phase, and before any session stops with unfinished work. A new session reads this file first. Keep it short: replace old content, don't pile it up (the session log keeps only the last 10 entries).

## Now

| | |
| --- | --- |
| Current phase | Phase 0 — Foundation |
| Last completed sub-phase | P0.4 — Keycloak & authentication (2026-11-20) |
| In progress | — |
| **Next sub-phase** | P0.5 — CI & quality gates (`docs/prompts/P0.5-ci-quality-gates.md`) |
| Progress | 4 / 40 sub-phases · Phase 0: 4 / 5 · Milestone M1 (demo) needs 28 |
| Git | branch `master` (only branch) · P0.4 commits `c23c997` (keycloak) + `1b30598` (backend) + `bf9dd75` (frontend) + `30380cb` (docs), pushed · last tag — |
| `make ci` on last commit | n/a: target arrives in P0.5. P0.4 gate: `make lint` ✅, `make test` ✅ (82 backend + 58 frontend), `make e2e` ✅ (17), `make smoke` ✅ (P0.1–P0.4, Keycloak on Mailpit), `pre-commit` ✅ |

## Next to-do (top 3, from TODO.md)

1. P0.5 — CI (GitHub Actions) + quality gates: backend (ruff, mypy, pytest on a PostGIS service), frontend (eslint, prettier, tsc, vitest, build), image builds, coverage thresholds, `make ci`; cache the MinIO source build, the Keycloak image and the Playwright image; the e2e job needs host networking, Keycloak on Mailpit and `make seed-dev-users` (see TODO follow-ups)
2. P1.1 — core framework (`BaseModel`, rules, calendar, numbering, files, audit); plan mode first
3. Human: Gmail check of Keycloak's code mails (`EMAIL_MODE=gmail`, `make kc-config`), then switch back; set GitHub default branch to `master`

## In progress (only when a sub-phase is half done)

- Sub-phase: —
- Done so far: —
- Remaining: —
- Uncommitted changes: — (tests red? yes/no)

## Completed sub-phases

| ID | Name | Date | Commit | Review | Notes |
| --- | --- | --- | --- | --- | --- |
| P0.4 | Keycloak & authentication | 2026-11-20 | `c23c997` `1b30598` `bf9dd75` `30380cb` | self-checked (lint, 82+58 tests, 17 e2e incl. TOTP and lockout, smoke); reviewer session pending | Provider 26.7.2-KC26.8.2 matches KC 26.8.2; passwordless citizen flow works; Gmail leg for the human |
| P0.3 | Frontend shell | 2026-11-20 | `48d9712` + `7cb444f` | self-checked (lint, 45+29 tests, 6 e2e, smoke, visual check 3 themes × 2 languages, HMR); reviewer session pending | Vite 8 / React 19 / Tailwind 4; TypeScript 5.9 + ESLint 9 pinned for plugin compatibility |
| P0.2 | Backend skeleton | 2026-11-20 | `4c54fc5` + `5679afc` | self-checked (lint, 29 tests, smoke); reviewer session pending | Python 3.14.10 verified; health + error envelope + `iam.User`; no JWT yet |
| P0.1 | Repository & Docker stack | 2026-11-20 | `dbcfc52` + review-2 fixes (see `git log`, Refs: P0.1) | done twice (2nd review fixed: smoke wait, guarded Makefile targets, profile comment) | 8-service stack healthy; smoke test 34 checks; MinIO built from source |

## Phases

| Phase | Status | Tag |
| --- | --- | --- |
| 0 Foundation | in progress (4/5) | — |
| 1 Core & masters | not started | — |
| 2 Registry | not started | — |
| 3 Applications & approval | not started | — |
| 4 Revenue | not started | — |
| 5 Insight (M1 demo) | not started | — |
| 6 Field & enforcement | not started | — |
| 7 Production readiness (M2) | not started | — |
| 8 AI assistant (M3) | not started | — |
| 9 Integrations (M4) | not started | — |

## Blockers / waiting on DSCC or the human

- Human: set GitHub default branch to `master`.
- Human checks done 2026-11-20: Gmail delivery from Django (`make mail-test`, `EMAIL_MODE=gmail`) and Keycloak admin login both OK. **Still open (human):** Keycloak's login-code mails through Gmail (set `EMAIL_MODE=gmail` in `.env`, `make kc-config`, register a citizen, check the inbox); Keycloak is currently configured for Mailpit.
- Human: your local `.env` is not tracked. For P0.4 I appended these keys to it: `PUBLIC_BASE_URL`, `KEYCLOAK_API_AUDIENCE`, `KEYCLOAK_AUTOPROVISION_STAFF=true` (dev only), a generated `DEV_SEED_PASSWORD`, `KEYCLOAK_VERSION`, `EMAIL_OTP_PROVIDER_VERSION`, and set `COMPOSE_PROFILES=backend,frontend`. Add `VITE_KEYCLOAK_REALM=dscc` and `VITE_APP_VERSION=dev` if you want them explicit (defaults apply).

## Decisions taken during build (link the ADR)

- ADR-018: Python 3.14 as the runtime: verified in P0.2 (all pins install and tests pass on 3.14.10).
- P0.4: provider `26.7.2-KC26.8.2` for Keycloak 26.8.2 (no re-pin); citizen flow = Username Form + `email-authenticator-no-enrollment`; `mfa-exempt-e2e` role (dev/test only); user-profile names optional; e2e uses host networking; backend tests force `--ds=config.settings.test`. See ADR-013 (amended).
- P0.3: TypeScript 5.9.3 (typescript-eslint and openapi-typescript cap it) and ESLint 9.39.5 (jsx-a11y supports ≤9) instead of the latest majors; Tailwind v4 CSS-first (no tailwind.config.ts); e2e runs in Docker (Playwright image); Vite HMR uses its own path `/__hmr` through Nginx; Nginx `/` redirects to `/officer/`.
- P0.2: `COMPOSE_PROFILES=backend` is the dev default; `backend` does not wait for Keycloak; `gis.W001` (GDAL 3.6.2) silenced.
- ADR-001 exception: MinIO built from source (upstream no longer publishes images); pinned by commit SHA.
- Single branch `master`; published ports bind to `BIND_HOST` (default 127.0.0.1); realm import dir is `infra/keycloak/realm/`.

## Known gaps / follow-ups

- Not verified by the agent: Keycloak code mails through Gmail (human); a full `make nuke` fresh start (deletes volumes: ask first). The realm import was verified on a fresh throwaway Keycloak; `kc-config` and `seed-dev-users` on the live stack.
- Auth: the code-mail subject cannot contain the code (provider limitation); the Username Form's "invalid user" message reveals whether an address is registered; auth events are not in the audit log yet (P1.1).
- Cold start: MinIO source build ~17 min exceeds the prompt's ~3 min target (accepted exception).
- Frontend: `@tanstack/react-table` is the new v9 major (installed only); ESLint 9 is flagged unsupported by npm (revisit when jsx-a11y supports 10); the Playwright image is ~2 GB (CI cache in P0.5).
- Dev machine: disk I/O saturates during big image pulls/exports and Docker then leaves half-created containers: wait for I/O to settle, then re-run `make up`.
- GDAL 3.6.2 (`gis.W001`) and unexercised prod image: see TODO follow-ups (P7.1).
- Dev machine note: a big image export saturated disk I/O (iowait 70%) and left half-created containers; wait for I/O to settle before re-running `make up`.
- MinIO upstream is archived (no security fixes): decide before P7.1. Cold MinIO build ~17 min: CI must cache it (P0.5).
- Per-phase follow-ups (P0.2–P0.5) are listed in `TODO.md` → Follow-ups.

## Session log (last 10)

| Date | Sub-phase | What happened |
| --- | --- | --- |
| 2026-11-20 | P0.4 | Planned (plan mode), built Keycloak image/realm/theme, backend JWT auth + endpoints + login-event sync, frontend OIDC; fixed issues found by real-browser e2e (kc-admin-api scope, user-profile names, token-getter race, preference-sync race, i18n key clash); verified, docs/tracking updated, committed |
| 2026-11-20 | P0.3 | Planned (plan mode), built frontend shell, fixed issues found by e2e/visual check (Vite allowedHosts, HMR path, mobile menu, redirect port), verified, docs/tracking updated, committed |
| 2026-11-20 | P0.2 | Planned (plan mode), built backend skeleton, verified on Python 3.14, docs/tracking updated, committed |
| 2026-11-20 | P0.1 | Second (fresh-session) review: fixed smoke wait, Makefile guards, `.env.example` profile comment; re-ran Verify green; committed with tracking |
| 2026-11-20 | P0.1 | Built, verified, reviewed and fixed; switched to single-branch `master` workflow (v2 docs copied in, uncommitted at this point); pushed `master` |
