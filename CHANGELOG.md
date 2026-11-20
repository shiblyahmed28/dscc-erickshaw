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

## [Unreleased]

### Changed
- Citizen login now uses an emailed one-time code; email is sent through Gmail SMTP (ADR-013 supersedes ADR-005). Updated README, DATABASE (citizen email required, phone optional), ARCHITECTURE, SECURITY, WORKPLAN, TODO, TESTING, API, RBAC, PROJECT_STRUCTURE.

### Added
- docs/prompts/P0.1-repo-docker.md and docs/prompts/HOW_TO_USE.md.
- Project documentation pack: README, AGENTS, CLAUDE, DATABASE, TODO, docs/* (work plan, structure, architecture, business rules, RBAC, API, UI guide, security, testing, decisions, glossary).
