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
