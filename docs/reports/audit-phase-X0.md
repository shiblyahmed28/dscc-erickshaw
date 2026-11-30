# Audit — Phase X0 (Housekeeping and shared memory)

Date: 2026-11-30 to 2026-12-01. Baseline commit: `9caa737`. **Result: PASS WITH DEFERRED ITEMS.**

`/audit-phase X1` was asked for first; X1 is not built (0 of 5), and the human chose to audit X0 instead. X0 has not been closed with `/phase-done` (tag `phase-X0` does not exist).

Method: one read-only `subphase-auditor` per sub-phase (no tests); the main findings were checked in the files before fixing. Lower findings were taken from the auditor reports where the edit itself showed the text.

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred (waiting on DSCC/human) | Result |
| --- | --- | --- | --- | --- | --- | --- |
| X0.1 | 21 | 2 | 3 | stash record, DEPLOY.md, container note | manual test | pass after fixes |
| X0.2 | 26 | 7 (partial items) | 12 | all but the items under "Not changed" | manual test (both accounts) | pass after fixes |
| X0.3 | 24 | 4 (partial items) | 13 | all but the items under "Not changed" | manual test | pass after fixes |

## Verify commands
- X0.1: `git branch -a` shows only `master`; `origin/master` equals local; tag `pre-X` on GitHub (checked by the auditor with `git ls-remote`). `git stash list`: one stash, kept by decision.
- X0.2: archive copies identical to the originals (`diff`); `TODO.md` under 400 lines. `make lint` is part of `make ci`.
- X0.3: old prompts gone, no broken relative link in living documents, ADR-X01…X10 present; `make migrate`, `make ci`.

## Baseline (before fixes)
- `make ci`: passed in 1096 s; backend 2195 passed, 4 skipped, coverage 94 %; frontend 647 passed; build green.
- `make e2e`: **43 passed, 1 failed** (`notifications.spec.ts`, both attempts), 527 s.
- **Cause:** the daily e-mail cap. `EMAIL_MAX_PER_DAY` is 400 and also counts Mailpit mail; 400 had been sent that day and 42 more were queued until 00:01 (`notify/guard.py`). Not caused by X0 (no application code). The counter was not reset and the cap was not raised.

## Fixed
- **Instructions (approved by the human):** `/audit-phase` and both agents no longer treat unmasked data as a fault; agents may not run tests; `phase-reviewer` also reviews commits; `/phase-done` and `/audit-phase` use capital phase IDs; `/handoff` follows AGENTS §10b for red work and marks reviews with `Refs: <ID> review`; `/subphase` mentions the ★ review; `CLAUDE.md` report format.
- **Permission rule (approved):** only `git push origin master` and `git push origin --tags` are auto-allowed; the old prefix rule also allowed forms such as `--tags --force`. Not tried with a forced push.
- **No masking (the human):** ADR-X12: no exceptions, the public receipt page and the new-driver NID included; added to X2.1 and `REVISION_X.md` §3.
- **False statements:** reveal reason (optional), full-NID search, retired public verify page, mock NID settings and result names, `DEPLOY.md` §13 branch, GitHub Actions plans, pointers to removed prompts, audit redaction wording, system map (core layering, jobs, e-mail cap trap), DECISIONS index.
- **Records:** the stash inventory was missing a third change (the counter form's `BANGLA_ONLY` error); open gaps, older follow-ups and five manual tests dropped when `TODO.md` was shortened are back; the W11.1 test is no longer dismissed.

## Not changed (follow-ups in TODO.md)
- Code: the e-mail cap in Mailpit mode; the 999 text in the nidmock import template; the 999-only leak guard in `person` tests (added to X2.1).
- ADR-X07 wording about X5.4 (accepted ADRs are not edited).
- `docs/WORKPLAN.md` body stays as history (its note says so).

## Deferred
- Human manual tests of X0.1–X0.3.
- Masking is still in the application code: removal is X2.1.

## After the fixes
- `make ci` on the fixes (`5b4f5c4`): passed in 1064 s; backend 2195 passed, 4 skipped, coverage 94 %; frontend 647 passed; build green.
- `make e2e` (full, from 00:04 on 2026-12-01, on `87adea9`): **44 of 44 passed**, no retry, 338 s. The baseline failure passes after the e-mail cap reset; nothing new failed. 43 e-mails had been counted for the new day before the run, 97 after it.
- After `5b4f5c4`: tracking files, rule and command wording about accounts, and one tooling change at the human's request (`87adea9`, 8 pytest workers). Its backend stage was run in full before the commit (2195 passed, 4 skipped, coverage 94 %, 781 s). The whole of `make ci` was not run again after it.
- `make migrate` had nothing to apply. The seed commands were not run again.
- The browser tests write synthetic data to the dev database; they need `COUNTERSIGN_SAME_OFFICER_ALLOWED` on there (it is; never on a server).

## Also decided during the audit
ADR-X12 (no masking, no exception), ADR-X13 (one pytest worker per thread), ADR-X14 (all phases on account A). The audit itself ran on account A.

## Remaining risks
- The 8-worker setting rests on one full backend run.
- Reviews on one account are less independent than on two.
- `stash@{0}` exists only on this laptop and holds three changes no prompt covers.
