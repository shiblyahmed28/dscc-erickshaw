# STATUS.md — where the project stands

> Updated by the agent at the end of **every** sub-phase, at the end of every phase, and before any session stops with unfinished work. A new session reads this file first. Keep it short: replace old content, don't pile it up (the session log keeps only the last 10 entries).

## Now

| | |
| --- | --- |
| Current phase | Phase 0 — Foundation |
| Last completed sub-phase | P0.1 — Repository & Docker stack (2026-11-20, commit `dbcfc52`) |
| In progress | — |
| **Next sub-phase** | P0.2 — Backend skeleton (`docs/prompts/P0.2-backend-skeleton.md`) |
| Progress | 1 / 40 sub-phases · Phase 0: 1 / 5 · Milestone M1 (demo) needs 28 |
| Git | branch `master` (only branch) · P0.1 commit `dbcfc52`; review fixes + tracking committed after `c5ac739` · last tag — |
| `make ci` on last commit | n/a: target arrives in P0.5. P0.1 gate (`make config`, `make smoke`, `pre-commit`) green |

## Next to-do (top 3, from TODO.md)

1. P0.2 — plan first (Django, 12 apps, `iam.User`, health, Celery); verify every pinned package on Python 3.14 (ADR-018) before pinning
2. P0.3 — frontend shell (after P0.2; they share Makefile/compose, so run one at a time)
3. Human: on GitHub set the default branch to `master` if it is not already

## In progress (only when a sub-phase is half done)

- Sub-phase: —
- Done so far: —
- Remaining: —
- Uncommitted changes: — (tests red? yes/no)

## Completed sub-phases

| ID | Name | Date | Commit | Review | Notes |
| --- | --- | --- | --- | --- | --- |
| P0.1 | Repository & Docker stack | 2026-11-20 | `dbcfc52` + review-2 fixes (see `git log`, Refs: P0.1) | done twice (2nd review fixed: smoke wait, guarded Makefile targets, profile comment) | 8-service stack healthy; smoke test 34 checks; MinIO built from source |

## Phases

| Phase | Status | Tag |
| --- | --- | --- |
| 0 Foundation | in progress (1/5) | — |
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
- Human: Gmail address/app password are already in `.env` (verified); Gmail is needed again for P0.4.

## Decisions taken during build (link the ADR)

- ADR-018: Python 3.14 as the runtime (to be verified against packages in P0.2).
- ADR-001 exception: MinIO built from source (upstream no longer publishes images); pinned by commit SHA.
- Single branch `master`; published ports bind to `BIND_HOST` (default 127.0.0.1); realm import dir is `infra/keycloak/realm/`.

## Known gaps / follow-ups

- Not verified by the agent (human): Gmail delivery with the app password; Keycloak admin console login at http://localhost:8081.
- Cold start: MinIO source build ~17 min exceeds the prompt's ~3 min target (accepted exception).
- P0.2 to-dos from review 2: profile scheme (`app` vs `backend`/`frontend`), `backend` depends on Keycloak healthy (slow), Makefile `BE`/`FE` guards call commands P0.2/P0.3 must provide.
- MinIO upstream is archived (no security fixes): decide before P7.1. Cold MinIO build ~17 min: CI must cache it (P0.5).
- AGENTS.md §6 and README still say Python 3.12: update in P0.2 once 3.14 is confirmed.
- Per-phase follow-ups (P0.2–P0.5) are listed in `TODO.md` → Follow-ups.

## Session log (last 10)

| Date | Sub-phase | What happened |
| --- | --- | --- |
| 2026-11-20 | P0.1 | Second (fresh-session) review: fixed smoke wait, Makefile guards, `.env.example` profile comment; re-ran Verify green; committed with tracking |
| 2026-11-20 | P0.1 | Built, verified, reviewed and fixed; switched to single-branch `master` workflow (v2 docs copied in, uncommitted at this point); pushed `master` |
