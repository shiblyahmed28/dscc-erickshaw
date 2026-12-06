# Back on Claude: review the puku work, finish X9 — what to type

Copy `docs/prompts/XR-review-puku-work.md`, `X9.3-…`, `X9.4-…` and `X_PLAYBOOK_ADDITIONS.md` into the repo (unzip at the root).

## Step 0 — one branch again (terminal, no Claude running)

```bash
git checkout puku && git pull --ff-only && git status            # clean
git fetch origin
git merge-base --is-ancestor origin/master puku && echo OK-ff    # must print OK-ff
git checkout master && git merge --ff-only puku
git tag pre-review && git push origin master --tags
git branch -d puku && git push origin --delete puku              # only after the push succeeded
```

If `OK-ff` does not print, master has commits puku lacks: stop and ask Claude (Sonnet) to merge them, do not force anything.

## Step 1 — first session (Sonnet), housekeeping

```
/resume
The puku branch was fast-forwarded into master and deleted (tag pre-review).
1) Replace every "puku" branch rule with "master" in .claude/commands/*.md,
   .claude/agents/*.md, AGENTS.md, CLAUDE.md, CONTEXT_CLAUDE.md, STATUS.md and TODO.md
   (keep history lines; fix the rules).
2) Add the rows and order from docs/prompts/X_PLAYBOOK_ADDITIONS.md into
   docs/prompts/X_PLAYBOOK.md Part C and Part D, then delete X_PLAYBOOK_ADDITIONS.md.
3) Add XR-0…XR-6, X9.3 and X9.4 to TODO.md in that order (before X9.2).
4) Teach /subphase, /where and /audit-phase the IDs X9.3, X9.4 and the XR blocks
   (XR-n runs docs/prompts/XR-review-puku-work.md for block n).
No code changes. Commit "docs: back to master; XR review, X9.3, X9.4 planned", Refs: XR. Then /handoff.
```

## Step 2 — the review blocks, one new session each

For each block, in this order:

```
/clear
/resume
Run block XR-0 of docs/prompts/XR-review-puku-work.md.
```

Then the same with `XR-1`, `XR-2` (switch to `/model opus` for this one; X6.1 needs its ★ review), `XR-3`, `XR-4`, `XR-5`, `XR-6`. Each block ends with `/handoff`. If a session runs out of context, `/clear` + `/resume` + "Continue block XR-n from docs/reports/review-XR-n.md".

`/audit-phase X6` (or X5, X7) is **not** needed: those phases have audits by the other models, and XR re-checks them more cheaply. Only X8 has no audit; XR-4 produces it.

## Step 3 — finish Revision X

```
/clear → /resume → /subphase X9.1      (continues from docs/prompts/X9.1-PLAN.md)
/clear → /resume → /subphase X9.3      then a fresh session: "Review X9.3 independently (phase-reviewer on Refs: X9.3)"
/clear → /resume → /subphase X9.4
/clear → /resume → /subphase X9.2      (tags revision-X)
/clear → /phase-done X9 → /clear → /audit-phase X9
```

## If tokens run short

The cheapest order that still protects you: XR-0 → XR-4 (SMS and OTP) → XR-2 → XR-6 → X9.1 → X9.3 → X9.4 → X9.2. Leave XR-1, XR-3 and XR-5 for a free model with the same prompt, then a Sonnet `/clear` + "Check the review-XR-n report and its commits against the prompt" (short).
