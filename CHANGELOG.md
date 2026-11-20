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

## [Unreleased]

### Changed
- Citizen login now uses an emailed one-time code; email is sent through Gmail SMTP (ADR-013 supersedes ADR-005). Updated README, DATABASE (citizen email required, phone optional), ARCHITECTURE, SECURITY, WORKPLAN, TODO, TESTING, API, RBAC, PROJECT_STRUCTURE.

### Added
- docs/prompts/P0.1-repo-docker.md and docs/prompts/HOW_TO_USE.md.
- Project documentation pack: README, AGENTS, CLAUDE, DATABASE, TODO, docs/* (work plan, structure, architecture, business rules, RBAC, API, UI guide, security, testing, decisions, glossary).
