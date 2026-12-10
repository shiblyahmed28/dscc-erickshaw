---
description: Build one DSCC sub-phase end to end on the master branch (plan, build, verify, review, track, commit)
argument-hint: <sub-phase, e.g. X10.7 | X12.1 | X14 | XR-2 | next (older: W1.1 | P7.1 | R1.1)>
---

# Run sub-phase: $ARGUMENTS

You are running one whole sub-phase of the DSCC E-Rickshaw project **without step-by-step approval from the human**. Do every step below yourself, in order. The human only wants to be asked about real decisions.

**Revision X is the current revision.** Start with `git pull --ff-only` (if it fails, stop and tell the human). The P, R and W handling below is kept for history.

## 0. Work out which sub-phase

- X IDs: an ID written with a dot is literal: `X10.1` is X10.1 (never X1.0), `X12.1` is **X12.1** (never X1, X1.2 or X1.21), `X15.2` is X15.2. Without a dot: `x01`–`x09` → X0.1–X0.9; `X11` is the final review **X11** and `X14` the assistant sub-phase **X14** (neither is X1.1 or X1.4); `X10`, `X12`, `X13`, `X15` name a whole phase, so ask which sub-phase; `x121` and the like → ask. `next` or empty → the "Next sub-phase" in `STATUS.md`, following the order in `docs/REVISION_X.md` §11 and `docs/prompts/X_PLAYBOOK.md` Part C.
- **Order** (playbook Part C, `docs/prompts/NEXT_ORDER.md`): … → X10.6 → X10.7 → (close X10) → **X14 → X12.1…X12.7 → X13.1…X13.5** → optional X10.8 → optional X15.1…X15.3 → optional X11. Revision X proper (to tag `revision-X`) has **38** sub-phases; later phases are counted per phase; the XR blocks are review work and are not counted.
- **Prompts that hold several sub-phases** (there is no `X12.1-*.md`): `X12.n` → section `## X12.n` plus the shared part §0 of `docs/prompts/X12-ui-three-styles.md`; `X13.n` → the same in `X13-secure-plates-and-chassis-chips.md`; `X15.n` → the same in `X15-local-ai-officer-assistant.md`. `X14` → `docs/prompts/X14-assistant-scope.md`. Pass the file path **and** the section to `phase-reviewer`. For X12–X15 the independent ★ review is at the end of the phase (ADR-X38), after the in-session `phase-reviewer`.
- **X9.3** → `docs/prompts/X9.3-citizen-account-management.md` (★: in-session `phase-reviewer`, then an independent review in a fresh session on `Refs: X9.3`). **X9.4** → `docs/prompts/X9.4-citizen-status-next-steps.md` (self-review). Both are ordinary X sub-phases: everything below applies.
- **XR blocks:** `XR-0` … `XR-6` (also `xr2`, `XR2`, `xr-2`) → block n of `docs/prompts/XR-review-puku-work.md` (its §3 table and §6.n checks). For an XR block, the prompt's §4 and §5 **replace** steps 3–7 below: resume or create `docs/reports/review-XR-<n>.md`, run `subphase-auditor` per sub-phase of the block (tell it not to run tests), fix with regression tests, commit `fix(<area>): review <ID> — <summary>` with footer `Refs: <ID> review` (XR-0: `Refs: X9.1`), tick the block in `TODO.md`, report in the prompt's §7 format, then `/handoff`. Pre-flight for an XR block: the previous block is ticked in `TODO.md` (XR-0 needs X8.2 and H1); suggested model from the §3 table (XR-2: Opus for X6.1). A full `make ci` and `make e2e` run only in XR-6.
- For X IDs: the source of truth is `docs/REVISION_X.md` (it wins over `REVISION_W.md` and older docs), the prompt is `docs/prompts/<ID>-*.md`, and the playbook is `docs/prompts/X_PLAYBOOK.md` Part C (not `CLAUDE_CODE_PLAYBOOK.md`).
- Older IDs. Turn the argument into an ID: `P0.2`, `0.2`, `02` → **P0.2**; `13` → **P1.3**; `R1.1`, `r11` → **R1.1** (Revision R); `W1.1`, `w11`, `W10.1` → **W…** (Revision W; its order is in `docs/REVISION_W.md` §9).
- Prompt file: `docs/prompts/<ID>-*.md`. For original prompts, apply their section 0 "Amendments from Revision R" first; for R prompts, `docs/REVISION_R.md`; for W prompts, `docs/REVISION_W.md` (wins over everything older). Never build a prompt marked "Superseded by Revision W".
- If the result (other than an XR block) does not exist in its playbook's Part C (`X_PLAYBOOK.md` for X IDs, `docs/archive/CLAUDE_CODE_PLAYBOOK.md` for older ones), or the argument is ambiguous, ask the human (one question) and stop.

## 1. Load context (no output to the human yet)

Read in this order: `CONTEXT_CLAUDE.md` (system map, newest 3 handoff entries), `STATUS.md`, the current part of `TODO.md`, `docs/REVISION_X.md` (X IDs); then in full `CLAUDE.md`, `AGENTS.md`, the sub-phase's section in its playbook's Part C (prompt file, needs-done, extra instruction, say-no-to, you-check, review flag), the prompt file itself, and every file in its "Read first" section.

## 2. Pre-flight checks — stop and ask only if one fails

- On branch `master` (`git branch --show-current`). Never create or switch branches.
- `git status` clean. If not: show the changes and ask whether they belong to an unfinished sub-phase (`STATUS.md` "In progress") — continue it — or should be discarded.
- Every "Needs done" sub-phase is ticked in `TODO.md` and listed as completed in `STATUS.md`. If not, say which is missing and stop.
- If this sub-phase is already marked done, say so and stop.
- Revision order: X dependencies follow `docs/REVISION_X.md` §11 and the playbook's "Needs done"; a ★ sub-phase before this one needs its independent review first (ADR-X20). Older R IDs follow `docs/REVISION_R.md` (e.g. P4.2 needs R4.2; R5.1 needs P4.3).
- If the playbook suggests Opus and you are not Opus, say so in one line and continue (do not stop).

## 3. Plan (internal — do not wait for approval)

Write a short plan: files to create/change in order, migrations, tests. Check it yourself against the prompt's **scope / out of scope**, `AGENTS.md` §4–5 hard rules, and the playbook's **Extra instruction** and **Say no to**. Remove anything out of scope. Show the plan to the human in ≤15 lines as information, then **continue immediately**.

Before starting, mark the sub-phase `[~]` in `TODO.md` and fill the "In progress" section of `STATUS.md`.

## 4. Build

Implement the plan step by step. Run the relevant tests after each step. Follow the prompt exactly; never weaken or delete a test or check to make it pass (hard rule 14); never hard-code regulated values; never touch another sub-phase's scope (note unrelated issues under "Follow-ups" in `TODO.md`).

## 5. Verify

Run the commands in the prompt's **Verify** section and the automatable **Done when** checks, following `AGENTS.md` §10a "Which checks to run" (it decides what to skip, reuse or run only once). Fix failures and re-run until green. Keep the real outputs for the report. If something stays red after 3 honest attempts, stop and ask (explain root cause and two options).

## 6. Review (always; independent for ★ sub-phases)

- If the playbook marks the sub-phase **★ review required**: launch the `phase-reviewer` subagent with the sub-phase ID and let it review the uncommitted diff (`git diff`, `git status`).
- Otherwise: review your own diff against the prompt, `AGENTS.md` §4–5 and `docs/TESTING.md` §6.
- Fix every finding of severity high/medium inside scope; list low findings as follow-ups. Re-run step 5 after fixes.

## 7. Track and commit

- Docs listed in the prompt's docs section (CHANGELOG.md, DATABASE.md, API.md, RBAC.md, BUSINESS_RULES.md, DECISIONS.md… only where facts changed).
- `TODO.md`: tick items, sub-phase `[x]`, "Current sub-phase" → next one.
- `STATUS.md` per `AGENTS.md` §10b: Now table, Next to-do (top 3), Completed row (date, commit, review: self / reviewer), Phases table, blockers, decisions, gaps, clear "In progress", one session-log line.
- For a code change `make ci` must be green: run it once, at the end, after targeted tests are green. For documents only, follow `AGENTS.md` §10a "Which checks to run".
- One commit on `master` (a few if very large), conventional message, footer `Refs: <ID>`. Push if a remote exists. Never force-push, never tag here (tags happen in `/phase-done`).
- Finish by doing the `/handoff` steps (`.claude/commands/handoff.md`).

## 8. Report

Start with:
```
✅ Completed: <ID> — <name>  (Phase <n>: <done>/<total> · `Revision X: <done>/38`; older revisions: overall <x>/41)
(For X10 and later, report the phase count only, for example `Phase X12: 1/7`.)
➡️ Next sub-phase: <ID> — <name> (docs/prompts/<file>) · suggested model: <model>
📋 Next to-do: 1) … 2) … 3) …
⚠️ Needs you: the "You check" items from the playbook + anything pending from DSCC
```
If the sub-phase is ★, say that it must be reviewed in a fresh session (`/clear`, ADR-X20) before the next one starts. Then the CLAUDE.md report (built, files, migrations, commands run with real results, review findings and what was fixed, deviations, gaps). If this was the last sub-phase of its phase, add: "Run `/phase-done <n>`" (`/phase-done X1`; older: `/phase-done R1` …).

In `TODO.md` and the `CHANGELOG.md` entry always list **Gaps**, **Bugs** (found/fixed/open) and **Manual tests** (from the prompt's Manual test section, with result once the human reports it).

## When to stop and ask the human (only these)

1. A decision the docs don't settle, or a conflict between the prompt and other docs — ask one question with options and your recommendation; record the answer as an ADR in `docs/DECISIONS.md`.
2. A secret, password, API key, or real account is needed (the human types secrets into `.env` themselves).
3. Something destructive: deleting volumes or databases, removing data, rewriting git history, changing files outside the repo.
4. A pre-flight check fails, or checks stay red after 3 attempts.
5. A dependency/package or service not mentioned in the docs would be added.

For anything else, decide yourself following the docs and continue.

## If the context gets long

Before the conversation is compacted or if you must stop: update the "In progress" section of `STATUS.md` (done so far, remaining, tests red?) so `/subphase <ID>` can resume in a fresh session. Do not commit red work.
