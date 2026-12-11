# CLAUDE.md

@AGENTS.md

The rules above (AGENTS.md) apply in full. This file adds what is specific to Claude Code.

## Session start checklist

1. Run `/catchup`, or read in this order: `CONTEXT_CLAUDE.md` (system map, newest handoff entries) → `STATUS.md` → the current part of `TODO.md` → `docs/REVISION_X.md` → the sub-phase prompt; tell the human the last completed sub-phase, anything in progress, and the next sub-phase (AGENTS.md §10b). Work on the sub-phase the human names (or the next one, after confirming).
2. For X sub-phases read the prompt, its "Read first" files and its row in `docs/prompts/X_PLAYBOOK.md` Part C (older sub-phases: `docs/WORKPLAN.md`).
3. Run `git status` (it must be clean). Follow `AGENTS.md` §10a "Which checks to run": documents only → `make hygiene` and a link check; code → targeted tests while working, then `make ci` once at the end; never start with a full test run.
4. Use **plan mode** for any sub-phase that creates models, migrations, or more than ~10 files. Show the plan; wait for approval.

## Skills and agents (this repository)

| Command | What it does |
| --- | --- |
| `/catchup` | Start of a session: `git pull --ff-only`, read the shared memory, name the next command (not `/resume`, which is built into Claude Code) |
| `/handoff` | End of a session: handoff entry, STATUS and TODO, commit and push |
| `/where` | Where the build stands (last done, in progress, next) |
| `/subphase <ID>` | Build one sub-phase end to end on `master` (plan, build, verify, review, track, commit); ★ sub-phases get the `phase-reviewer` agent |
| `/phase-done <phase>` | Exit check, `STATUS.md`, CHANGELOG, commit and tag `phase-<phase>` |
| `/audit-phase <phase>` | Audit a closed phase against its prompts with `subphase-auditor` agents; fixes, `docs/reports/audit-phase-<phase>.md`, tag `phase-<phase>-audited` |
| `/m-where` | Mobile app: where it stands and the exact next command (read-only) |
| `/m-subphase <ID>` | Mobile app: build one sub-phase (M0.1 … M7.1) on `master`, then record and commit |
| `/m-check <ID>` | Mobile app: independent check of a built sub-phase, in a fresh session |
| `/m-audit M<n>` | Mobile app: audit a whole phase, fix until green, mark it done |

The mobile app (`mobileapp/`, Flutter, its own `AGENTS.md`, `STATUS.md` and `TODO.md`) is built with the `/m-*` commands on `master`, one session at a time, taking turns with X10 (root `TODO.md` "Order of X10 and the mobile app"). Phase `X10` is the phase of X10.1–X10.7 (never read it as X1); X12–X15 likewise (`X12.1` is never X1 or X1.2).

Subagents are **read-only for tests**: tell a reviewer or auditor not to run pytest or vitest (one test session at a time, AGENTS.md §10a). Their reports are model output: verify a claim in the code before acting on it.

## Full machine, every session (standing instruction, 2026-12-07)

Every heavy task (`make ci`, `make test-be`, `make test-fe`, `make e2e`, direct pytest/vitest/playwright, re-runs, migrations, lint, build) must use all CPU threads and all RAM: run it through `make`, or wrap it with `infra/scripts/full-speed.sh`. No CPU or memory limit on containers, `PYTEST_WORKERS` stays `logical`. Details: AGENTS.md §10a. **Repeated by the human on 2026-12-09** (it was missed): this includes every long one-off command you type yourself (a targeted `pytest` through `docker compose exec`, a seed, a throwaway compose project): prefix it with `bash infra/scripts/full-speed.sh`. `make migrate`, `seed`, `seed-starter`, `demo-seed`, `up-demo` and `lint` now do it themselves. **Repeated again on 2026-12-11, for all sessions and new ones:** `make ci`, `make e2e`, re-runs, migrations, tests, one-off executions and browser tests all use every CPU thread and all the RAM. Targeted backend tests: `make test-be-path P=…` (parallel). The browser specs stay one at a time (shared officer, mailbox, database).

## Key commands

```bash
make up                 # start stack
make migrate            # apply migrations
make makemigrations     # create migrations (review the file!)
make test-be            # pytest (backend)
make test-fe            # vitest (frontend)
make e2e                # playwright
make lint               # all linters + type checks
make ci                 # the single local gate: health, hygiene, lint, migrations, tests + coverage gates, build (no GitHub Actions in Revision X)
                        # ci, test-be, test-fe and e2e run at full CPU speed on mains power (AGENTS.md §10a)
make fmt                # auto-format
make api-types          # regenerate frontend API types after any API change
make seed                # masters (zones, wards, fees, rules, roles, permissions, policies, settings, police divisions)
make setup-dev           # one-time: pre-commit into .tools/ (make hygiene and make ci need it)
make simulate-application  # DEV ONLY: one synthetic application through every status to COLLECTED (writes to the dev DB)
```

Inside containers: `docker compose exec backend python manage.py <cmd>`, `docker compose exec frontend npm run <script>`.

## Where things go (short)

- Backend app code: `backend/apps/<app>/` — see `docs/PROJECT_STRUCTURE.md`.
- Adapters to outside systems: `backend/integrations/<kind>/`.
- Frontend feature: `frontend/src/features/<module>/`; shared UI: `frontend/src/shared/`.
- Locale strings: `frontend/src/locales/{bn,en}/<namespace>.json` (both, always).
- Seed data: `backend/apps/<app>/fixtures/` and `backend/apps/core/management/commands/seed_*.py`.

## Working style

- Prefer editing existing files over creating parallel versions.
- Keep diffs focused on the sub-phase. If you spot an unrelated bug, note it in `TODO.md` under "Follow-ups" instead of fixing it silently.
- After changing models: run `makemigrations`, open and read the migration, then `migrate`, then test reverse migration for that app. After adding a permission, a role grant, a policy step or a setting: run `seed_permissions`, `seed_roles --add-missing`, `seed_policies`, `seed_settings` on the dev database (the one-shot `seed` does it on a server).
- After changing serializers/views: `make api-types`, then fix TypeScript errors.
- Use a subagent (fresh context) to **review** your diff against AGENTS.md §4 before you report done, when the sub-phase is large (required for ★ sub-phases). Fix every high and medium finding, record the low ones in `TODO.md`.
- Do not repeat secrets: `admin_credentials.md` (git-ignored) and `.env*` hold live passwords and keys. Read them only when a task needs it, and never quote a value in a reply, a commit or a doc.
- Never run destructive commands on volumes (`docker compose down -v`, `DROP DATABASE`) without asking.

## Report format at the end of a sub-phase

```
✅ Completed: <ID> — <name>  (Phase <n>: <done>/<total> · `Revision X: <done>/38`)
➡️ Next sub-phase: <ID> — <name> (docs/prompts/<file>)
📋 Next to-do: 1) … 2) … 3) …
⚠️ Needs you: …

## <ID> — <name>: done | partially done
Built: …
Files: (grouped by backend / frontend / docs)
Migrations: …
Checks: make ci ✅ (backend N passed, coverage x %, frontend M passed) | review: self | reviewer ★ | e2e: not run | manual check: …
Gaps / follow-ups: …
Tracking: TODO.md ✅ STATUS.md ✅ committed in <hash>
```
