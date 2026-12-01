# Revision X pack — install and first steps

This pack adds:

- `docs/REVISION_X.md`: the source of truth.
- `docs/prompts/X0.1-…` to `X9.2-…`: 36 prompts, in the same format as the W prompts.
- `docs/prompts/X_PLAYBOOK.md`: how to run them with two accounts. Part C holds the rows that `/subphase` reads.
- `docs/prompts/X_README.md`: the index.

The pack does **not** contain `.claude/` files. Your commands and agents stay as they are, and X0.2 edits them in place so they understand X IDs.

## 1. Install (in a terminal, account A not running)

```bash
cd ~/path/to/dscc-erickshaw
git checkout kilocode           # X0.1 merges it into master
git status                      # must be clean
unzip -o ~/Downloads/dscc-revision-X-pack.zip -d .
git status                      # only new files under docs/ and README_X.md
```

Add `DSCC_AGENT_ACCOUNT=A` to the `claude` alias and `DSCC_AGENT_ACCOUNT=B` to the `claude2` alias in `~/.bashrc` (see `X_PLAYBOOK.md` Part A), then run `source ~/.bashrc`. In your local `.env`, set `OTP_MAX_PER_IP_PER_HOUR=200` for e2e runs.

## 2. Kickoff X0.1 (account A, Opus)

Start `claude`, then paste:

```
We are starting Revision X. Read docs/REVISION_X.md, docs/prompts/X_PLAYBOOK.md
(Parts A–C) and docs/prompts/X0.1-merge-and-clean.md in full, plus AGENTS.md,
CLAUDE.md, STATUS.md and TODO.md.
The /subphase command does not know X IDs yet (X0.2 teaches it), so run X0.1
yourself following the same steps as .claude/commands/subphase.md: pre-flight,
short plan (show it, do not wait), build, Verify, self-review, TODO and STATUS,
commit, push. You start on branch kilocode; X0.1 is the one sub-phase that
ends on master. Stop and ask before dropping a stash you cannot prove was redone.
```

Do the X0.1 manual test.

## 3. Kickoff X0.2 (account A, same or new session)

```
/clear
Run sub-phase X0.2 from docs/prompts/X0.2-shared-memory-two-accounts.md the same
way (follow the steps of .claude/commands/subphase.md by hand). At the end,
/handoff exists: run it.
```

Then check the other account: close Claude, start `claude2` and run `/catchup`. It must name X0.3 as next.

## 4. From X0.3 on

Follow `docs/prompts/X_PLAYBOOK.md` Part B:

- **Account A** builds: `/catchup` → `/subphase next` → manual test → `/handoff`.
- **Account B** reviews each ★ sub-phase and runs the phase audits.

Never run both accounts at the same time.

**Since 2026-12-01 (ADR-X20):** either account does everything; "A" and "B" above are session roles only.

## 5. Checks before you start

- `make ci` was green on `kilocode` (Discovery-1).
- No other Claude session is open.
- You know your GitHub login works for `git push` (same account for both aliases).
