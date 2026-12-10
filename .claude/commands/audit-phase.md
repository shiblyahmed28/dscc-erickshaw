---
description: Audit a finished DSCC phase against its prompts, sub-phase by sub-phase; build missing parts and fix bugs on the master branch
argument-hint: <phase: X0-X10, X12-X15 (older: W0-W12, R0-R6 or 0-9)>
---

# Audit Phase $ARGUMENTS

Goal: prove that everything the Phase $ARGUMENTS prompts asked for exists and works. Where something is missing, build it; where something is broken, fix it. Work only on `master`; never create branches. Stop and ask the human only for the cases in "When to ask" at the end.

## Revision X phases (`X0`…`X10`, `X12`…`X15`; `X10` and `X12` are their own phases, never X1; `X11` is the final review, not a phase)

Start with `git pull --ff-only` (if it fails, stop). Write the phase in capitals (`x1` → `X1`) everywhere below, including file names and tags. For an X phase, wherever the steps below name older documents, use: `CONTEXT_CLAUDE.md` first; `docs/REVISION_X.md` (source of truth) instead of `REVISION_W.md`, `REVISION_R.md` and `docs/WORKPLAN.md`; `docs/prompts/X_PLAYBOOK.md` Part D for the exit check instead of `HOW_TO_USE.md`; prompts `ls docs/prompts/$ARGUMENTS.*.md` (for X9 this lists X9.1, X9.2, X9.3 and X9.4 — audit them in execution order X9.1 → X9.3 → X9.4 → X9.2; `X9.1-PLAN.md` is X9.1's working plan, not a sub-phase). **X12, X13 and X15 hold all their sub-phases in one file** (`X12-ui-three-styles.md`, `X13-secure-plates-and-chassis-chips.md`, `X15-local-ai-officer-assistant.md`): audit each `## X<n>.m` section with the shared part §0, and give the auditor the file path and the section. **X14** has one sub-phase, `X14-assistant-scope.md`. For X10, skip the optional X10.8 if it is not built; report `docs/reports/audit-phase-$ARGUMENTS.md`; tag `phase-X<n>-audited`. Tell every `subphase-auditor` **not to run tests** (one pytest session at a time); you run them. Also check the X rules in `docs/REVISION_X.md` §3: no masking (from X2.1 on), neutral refusals to citizens, every value from settings, fees or rules, and complete registration of permissions, settings, fees and notification events. Finish by doing the `/handoff` steps.

**XR review blocks.** `XR` is not a phase: `/audit-phase XR` or `/audit-phase XR-<n>` → stop and say to run `/subphase XR-<n>` (block n of `docs/prompts/XR-review-puku-work.md`). The XR blocks re-check X5–X8 and H1, so `/audit-phase X5`, `X6` and `X7` are not needed again; **XR-4 produces the X8 audit** (`docs/reports/audit-phase-X8.md`, tags `phase-X8`, `phase-X8-audited`) — if `/audit-phase X8` is asked after XR-4 is ticked, say so and stop. When auditing a phase that XR covered, read its `docs/reports/review-XR-<n>.md` and treat its fixes as part of the phase.

## 0. Setup

1. Read `STATUS.md`, `TODO.md`, `CLAUDE.md`, `AGENTS.md`, `docs/WORKPLAN.md` (Phase $ARGUMENTS), and the Phase $ARGUMENTS exit check and "Extra review points" in `docs/archive/HOW_TO_USE.md`.
2. List the sub-phase prompts: for a number `n` → `ls docs/prompts/P$ARGUMENTS.*.md`; for a revision phase like `R1` or `W1` → `ls docs/prompts/$ARGUMENTS.*.md`; in numeric order. Read `docs/REVISION_W.md` (and `docs/REVISION_R.md` for R phases) and apply each original prompt's section 0 "Amendments from Revision R" when judging it (the amended behaviour is the requirement). Skip a sub-phase only if `TODO.md`/`STATUS.md` mark it "skipped" with a reason (e.g. P9.1/P9.2 when GPS is not adopted) — list it as skipped in the report.
3. Pre-flight: on `master`, `git status` clean (if not, show the changes and ask). Start the stack (`make up`, `make migrate`, seeds as the prompts require) and get a **baseline** under `AGENTS.md` §10a "Which checks to run": reuse the last green `make ci` / `make e2e` when only documents changed since the tested commit, otherwise run what it requires. Note every failing test.
4. Create `docs/reports/audit-phase-$ARGUMENTS.md` with a table: Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred (waiting on DSCC/human) | Result. Update it as you go — it is also your resume point if the session runs out of context.

## 1. Audit each sub-phase, in order

For every sub-phase prompt file, launch the `subphase-auditor` subagent with the sub-phase ID and file path. It returns a numbered checklist with a status per item (DONE / PARTIAL / MISSING / BROKEN / DEFERRED / DEVIATION-RECORDED) and evidence (file:line, command output).

Then, yourself, for that sub-phase:
1. Re-run its **Verify** commands and paste the real outputs into the audit report (short form).
2. **MISSING / PARTIAL** items → build them exactly as the prompt says (scope, decisions table, hard rules). Add the tests the prompt requires.
3. **BROKEN** items and failing tests → find the root cause and fix the code. Add a regression test for every bug. Never weaken or delete a test to make it pass (hard rule 14).
4. **DEFERRED** items (things the docs say wait for DSCC: `TODO(PAYMENT-DOCS)`, SAMPLE geography, pending fees/fines, official holidays, server details) → do not invent them; list them under "Deferred" and in `STATUS.md` blockers.
5. **DEVIATION-RECORDED** (an ADR or CHANGELOG note explains the difference) → accept; note it.
6. Re-run that sub-phase's Verify until green. Update the audit report row.
7. Commit on `master` once the sub-phase is clean: `fix(<area>): audit Phase $ARGUMENTS — <ID> gaps and bugs` with footer `Refs: <ID>, audit`. If nothing changed, no commit.

Keep each fix inside the sub-phase it belongs to. If a fix needs something a **later** phase builds, do not build it — record it as a follow-up in `TODO.md`.

## 2. Phase-level checks (after all sub-phases)

1. Integration across the sub-phases: run the Phase $ARGUMENTS exit check from `HOW_TO_USE.md` end to end.
2. Regression: after fixes, run what `AGENTS.md` §10a "Which checks to run" requires for the paths changed (code: full `make ci` after `make migrate` and seeds, and `make e2e` when it applies; documents only: `make hygiene` and the link check). Everything that failed in the baseline must now pass, and nothing new may fail.
3. Cross-cutting rules over the whole phase's code: permission map on every endpoint, zone scoping, audit on writes, no secrets (passwords, codes, tokens, keys) in logs or responses, a NID never in a URL, query string, cache key or log line, citizens see only their own records and get neutral refusals, no regulated values in code, bn+en strings complete, migrations reversible. **Masking:** staff are meant to see NID, mobile, email and address in full (`AGENTS.md` rules 2 and 17). Never treat that as a fault and never add masking; until X2.1 is built, leave the existing masking alone. Fix what you find (with tests).
4. Docs match reality: `TODO.md` ticks, `DATABASE.md`, `docs/API.md`, `docs/RBAC.md`, `docs/BUSINESS_RULES.md`, `docs/DECISIONS.md` updated where facts changed.

## 3. Close

1. Finish `docs/reports/audit-phase-$ARGUMENTS.md`: summary, table, fixed list (with commits), deferred list, remaining risks, test counts before/after, coverage.
2. Update `STATUS.md` (Phases table: "done, audited"; blockers; gaps; session-log line) and `TODO.md` follow-ups.
3. Commit on `master`: `docs: Phase $ARGUMENTS audit report` with footer `Refs: Phase $ARGUMENTS, audit`. Then `git tag -a phase-$ARGUMENTS-audited -m "Phase $ARGUMENTS audited"`. Push master and tags if a remote exists.
4. Report to the human:
```
🔎 Audit Phase $ARGUMENTS: PASS | PASS WITH DEFERRED ITEMS | FAIL
Sub-phases checked: <list> · Gaps built: N · Bugs fixed: N · Tests before → after: a → b (all green?)
⏳ Deferred (needs DSCC/you): …
⚠️ Needs you: manual checks to repeat (browser/phone), decisions taken (ADRs)
➡️ Next: /handoff, then /subphase <first ID of the next phase>   (or /audit-phase <n> if a phase was skipped)
```

## When to ask the human (only these)

1. A gap could be filled in more than one reasonable way and the docs don't decide — ask one question with options and your recommendation; record the answer as an ADR.
2. A secret, password, API key or real account is needed.
3. A fix would be destructive (delete data/volumes, rewrite history) or would change a migration that is already committed in a way that loses data.
4. A fix belongs to a different phase's scope and is large.
5. Something stays red after 3 honest attempts — explain the root cause and two options.

## If the context gets long

The audit report file is the resume point. Before stopping, update it (current sub-phase, items left) and `STATUS.md` "In progress". The human can then `/clear` and run `/audit-phase $ARGUMENTS` again; continue from the first sub-phase not marked done in the report.
