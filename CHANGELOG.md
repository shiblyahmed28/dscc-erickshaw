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
- `.gitignore`, `.gitattributes`, `.editorconfig`, `.pre-commit-config.yaml` (hygiene hooks + gitleaks), folder skeleton, `STATUS.md`.
### Docs
- README quick start and "Using Gmail for email"; ADR-001 infrastructure image pins and the MinIO exception.
### Known gaps
- Gmail delivery not tested by the agent (needs the human's app password).
- MinIO upstream is archived: no security fixes; decide before production (P7.1/P7.3).
- First `make up` builds MinIO (~17 min); Keycloak cold start ~2.5 min.

## [Unreleased]

### Changed
- Citizen login now uses an emailed one-time code; email is sent through Gmail SMTP (ADR-013 supersedes ADR-005). Updated README, DATABASE (citizen email required, phone optional), ARCHITECTURE, SECURITY, WORKPLAN, TODO, TESTING, API, RBAC, PROJECT_STRUCTURE.

### Added
- docs/prompts/P0.1-repo-docker.md and docs/prompts/HOW_TO_USE.md.
- Project documentation pack: README, AGENTS, CLAUDE, DATABASE, TODO, docs/* (work plan, structure, architecture, business rules, RBAC, API, UI guide, security, testing, decisions, glossary).
