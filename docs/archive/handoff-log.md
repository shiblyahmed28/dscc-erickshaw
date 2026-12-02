# Older handoff entries (moved unchanged from CONTEXT_CLAUDE.md)

### 2026-11-30 21:50 — account unknown — X0.2
- State: X0.1 and X0.2 done, committed and pushed. Nothing half built. Both manual tests are pending (`TODO.md`).
- Last commit: `11e5a7f` docs: shared memory for two accounts; X-aware commands
- Changed: one branch `master` (tag `pre-X`). X0.2: this file, `/handoff`, `/catchup`, X-aware commands and agents, short `TODO.md` and `STATUS.md` (originals in `docs/archive/`), force-push forms denied in `.claude/settings.json`, ADR-X-001. `make lint` green; `make ci` last ran in X0.1 (green); no application code has changed since.
- Next: `/catchup`, then `/subphase X0.3`
- Open questions: the two `stash@{0}` items with no X prompt (payment revenue cards, missing-photo guard on the card): decide before X2.4. Open FX lines are not yet assigned to X sub-phases.
- Traps: the containers were last seen started from the old folder `dscc-erickshaw-kilocode` (run `make up` here before a reboot or Docker restart). `DSCC_AGENT_ACCOUNT` was not set in this session (`~/.claude-acc2`). `stash@{0}` exists only on this laptop. During X0.1 a commit made outside the session picked up temporary test files: do not commit while tests run.
