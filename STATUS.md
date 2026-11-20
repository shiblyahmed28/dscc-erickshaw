# STATUS.md — where the project stands

> Updated by the agent at the end of **every** sub-phase, at the end of every phase, and before any session stops with unfinished work. A new session reads this file first. Keep it short: replace old content, don't pile it up (the session log keeps only the last 10 entries).

## Now

| | |
| --- | --- |
| Current phase | Phase 0 — Foundation |
| Last completed sub-phase | P0.3 — Frontend shell (2026-11-20) |
| In progress | — |
| **Next sub-phase** | P0.4 — Keycloak & authentication (`docs/prompts/P0.4-keycloak-auth.md`) |
| Progress | 3 / 40 sub-phases · Phase 0: 3 / 5 · Milestone M1 (demo) needs 28 |
| Git | branch `master` (only branch) · P0.3 commits `48d9712` (code) + `7cb444f` (docs), pushed · last tag — |
| `make ci` on last commit | n/a: target arrives in P0.5. P0.3 gate: `make lint` ✅ (ruff, mypy, eslint, prettier, tsc), `make test` ✅ (29 backend + 45 frontend), `make e2e` ✅ (6), `npm run build` ✅, `make smoke` ✅, `pre-commit` ✅ |

## Next to-do (top 3, from TODO.md)

1. P0.4 — Keycloak realm (`infra/keycloak/realm/`), staff TOTP, citizen email one-time code (ADR-013), backend `KeycloakJWTAuthentication` (replaces `SessionAuthentication`), frontend OIDC (PKCE) via `setAuthTokenGetter()`; plan mode first; Keycloak re-pin to the email-OTP provider's version may need `make nuke` (see TODO follow-ups)
2. P0.5 — CI (GitHub Actions) + quality gates: cache the MinIO source build and the Playwright image
3. Human: on GitHub set the default branch to `master` if it is not already

## In progress (only when a sub-phase is half done)

- Sub-phase: —
- Done so far: —
- Remaining: —
- Uncommitted changes: — (tests red? yes/no)

## Completed sub-phases

| ID | Name | Date | Commit | Review | Notes |
| --- | --- | --- | --- | --- | --- |
| P0.3 | Frontend shell | 2026-11-20 | `48d9712` + `7cb444f` | self-checked (lint, 45+29 tests, 6 e2e, smoke, visual check 3 themes × 2 languages, HMR); reviewer session pending | Vite 8 / React 19 / Tailwind 4; TypeScript 5.9 + ESLint 9 pinned for plugin compatibility |
| P0.2 | Backend skeleton | 2026-11-20 | `4c54fc5` + `5679afc` | self-checked (lint, 29 tests, smoke); reviewer session pending | Python 3.14.10 verified; health + error envelope + `iam.User`; no JWT yet |
| P0.1 | Repository & Docker stack | 2026-11-20 | `dbcfc52` + review-2 fixes (see `git log`, Refs: P0.1) | done twice (2nd review fixed: smoke wait, guarded Makefile targets, profile comment) | 8-service stack healthy; smoke test 34 checks; MinIO built from source |

## Phases

| Phase | Status | Tag |
| --- | --- | --- |
| 0 Foundation | in progress (3/5) | — |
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
- Human checks done 2026-11-20: Gmail delivery (`EMAIL_MODE=gmail`, mail received) and Keycloak admin login at http://localhost:8081 both OK. Gmail is needed again for P0.4.
- Human: your local `.env` is not tracked. Sync it with `.env.example`: `COMPOSE_PROFILES=backend,frontend`, `DJANGO_ALLOWED_HOSTS=…,nginx` (already added), `VITE_APP_VERSION=dev`.

## Decisions taken during build (link the ADR)

- ADR-018: Python 3.14 as the runtime: verified in P0.2 (all pins install and tests pass on 3.14.10).
- P0.3: TypeScript 5.9.3 (typescript-eslint and openapi-typescript cap it) and ESLint 9.39.5 (jsx-a11y supports ≤9) instead of the latest majors; Tailwind v4 CSS-first (no tailwind.config.ts); e2e runs in Docker (Playwright image); Vite HMR uses its own path `/__hmr` through Nginx; Nginx `/` redirects to `/officer/`.
- P0.2: `COMPOSE_PROFILES=backend` is the dev default; `backend` does not wait for Keycloak; `gis.W001` (GDAL 3.6.2) silenced.
- ADR-001 exception: MinIO built from source (upstream no longer publishes images); pinned by commit SHA.
- Single branch `master`; published ports bind to `BIND_HOST` (default 127.0.0.1); realm import dir is `infra/keycloak/realm/`.

## Known gaps / follow-ups

- Not verified by the agent (human): Gmail delivery with the app password; Keycloak admin console login at http://localhost:8081.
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
| 2026-11-20 | P0.3 | Planned (plan mode), built frontend shell, fixed issues found by e2e/visual check (Vite allowedHosts, HMR path, mobile menu, redirect port), verified, docs/tracking updated, committed |
| 2026-11-20 | P0.2 | Planned (plan mode), built backend skeleton, verified on Python 3.14, docs/tracking updated, committed |
| 2026-11-20 | P0.1 | Second (fresh-session) review: fixed smoke wait, Makefile guards, `.env.example` profile comment; re-ran Verify green; committed with tracking |
| 2026-11-20 | P0.1 | Built, verified, reviewed and fixed; switched to single-branch `master` workflow (v2 docs copied in, uncommitted at this point); pushed `master` |
