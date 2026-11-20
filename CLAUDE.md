# CLAUDE.md

@AGENTS.md

The rules above (AGENTS.md) apply in full. This file adds what is specific to Claude Code.

## Session start checklist

1. Read `STATUS.md`, then `TODO.md`; tell the human the last completed sub-phase, anything in progress, and the next sub-phase (AGENTS.md §10b). Work on the sub-phase the human names (or the next one, after confirming).
2. Read that sub-phase in `docs/WORKPLAN.md` and the docs it points to.
3. Run `git status` and `make test-be` (or note why it can't run) so you know the starting state.
4. Use **plan mode** for any sub-phase that creates models, migrations, or more than ~10 files. Show the plan; wait for approval.

## Key commands

```bash
make up                 # start stack
make migrate            # apply migrations
make makemigrations     # create migrations (review the file!)
make test-be            # pytest (backend)
make test-fe            # vitest (frontend)
make e2e                # playwright
make lint               # all linters + type checks
make ci                 # the single local gate: health, hygiene, lint, migrations, tests + coverage gates, build (GitHub Actions: Phase 10)
make fmt                # auto-format
make api-types          # regenerate frontend API types after any API change
make seed               # masters (zones, wards, fees, rules, roles, permissions)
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
- After changing models: run `makemigrations`, open and read the migration, then `migrate`, then test reverse migration for that app.
- After changing serializers/views: `make api-types`, then fix TypeScript errors.
- Use a subagent (fresh context) to **review** your diff against AGENTS.md §4 before you report done, when the sub-phase is large.
- Never run destructive commands on volumes (`docker compose down -v`, `DROP DATABASE`) without asking.

## Report format at the end of a sub-phase

```
✅ Completed: P<n.m> — <name>  (Phase <n>: <done>/<total> · overall <x>/41)
➡️ Next sub-phase: P<n.m+1> — <name> (docs/prompts/<file>)
📋 Next to-do: 1) … 2) … 3) …
⚠️ Needs you: …

## P<n.m> — <name>: done | partially done
Built: …
Files: (grouped by backend / frontend / docs)
Migrations: …
Checks: make ci ✅ | make lint ✅ | make test ✅ (N passed) | manual check: …
Gaps / follow-ups: …
Tracking: TODO.md ✅ STATUS.md ✅ committed in <hash>
```
