# XR — Independent review of the work built by other models (X5.5 → X8.2, H1, X9.1 so far)

> Revision X · review pass · Run it **once per block** (XR-1 … XR-6 below), each in a **new session** (`/clear`), on **Sonnet 5.5** (Opus only where a block says so). Next after XR-6: X9.1.

## 1. Goal

X5.5 to X8.2, H1 and the first part of X9.1 were built and self-audited by other models (GLM-5.2, Opus-4.8, a puku.sh model). Their reports and ticks in `TODO.md`, `STATUS.md`, `CHANGELOG.md` and `docs/reports/audit-phase-X*.md` are **claims, not evidence**. Prove, against the prompts and the code, that each sub-phase does what its prompt asks; fix what is missing or wrong; leave the test suite trustworthy.

## 2. Read first

1. `CONTEXT_CLAUDE.md`, `AGENTS.md`, `CLAUDE.md`, `STATUS.md`, the "⚑ HANDOVER" section of `TODO.md`
2. `docs/REVISION_X.md` (§3 rules win over anything the other models decided)
3. The prompt of every sub-phase in the block, `docs/prompts/<ID>-*.md`
4. `docs/DECISIONS.md`: only the ADRs the block's sub-phases added (ADR-X46 onward). An ADR **may not** overrule `REVISION_X.md` or a prompt's Decisions table; if one does, it is a finding.

## 3. Blocks (one session each)

| Block | Sub-phases | Model | Notes |
| --- | --- | --- | --- |
| **XR-0** | Test suite leaks (X9.1 part 1) | Sonnet | Do this first: `docs/prompts/X9.1-PLAN.md` §6. Leaks #2 and #3. A suite that fails by order cannot judge anything else. Commit `Refs: X9.1` |
| **XR-1** | X5.5 | Sonnet | Small; also re-check the X5 audit's four fixes |
| **XR-2** | X6.1, X6.2, X6.3 | **Opus** for X6.1 (★, its independent review is still owed), Sonnet for the rest | Licence lifecycle, retired driver card |
| **XR-3** | X7.1, X7.2, X7.3 | Sonnet | Two licences from one application; places created by licence only |
| **XR-4** | X8.1, X8.2 | Sonnet; X8.2 is ★ | Run the X8 audit here (it was deferred). SMS key and OTP rules are the risk |
| **XR-5** | H1 | Sonnet | Static homepage, the `/erickshaw/` prefix, `docs/DEPLOY_SPECTRUMBD.md` |
| **XR-6** | Close | Sonnet | Full `make ci` + `make e2e`, docs, tags (§6.5) |

## 4. Rules for this work

- Work on **`master`** (the human fast-forwards `puku` into `master` before XR-0; see `README_REVIEW.md`). No branches, no force-push, no history rewrite.
- **Do not trust ticks, reports or green claims.** For every checklist item, find the code (`file:line`) and a test that really checks the behaviour. A test that only checks that code runs is not evidence.
- Use the `subphase-auditor` agent per sub-phase (tell it **not to run tests**); you run the tests yourself, **one pytest process at a time** (`pgrep -af pytest` must be empty first; the test database is shared).
- Fix in this order: **security and money** (secrets in logs, OTP rules, neutral citizen refusals, scoping, fees, invoices, locks, quotas) → **missing behaviour** the prompt requires → **docs that lie**. Low-value style findings go to TODO Follow-ups, not into the code.
- Every bug fix comes with a regression test that fails without the fix. Never weaken, skip or delete a test.
- Everything in `REVISION_X.md` §3 holds: no masking for staff, secrets hidden, NID never in a URL, values from settings or fees, full registration of permissions, settings, fees and events.
- Keep each fix inside the sub-phase it belongs to. Something a later sub-phase builds → TODO Follow-ups.
- Save tokens: read the prompt and the diff of the sub-phase (`git log --grep "Refs: <ID>" --stat`), not the whole repository; run the tests of the touched apps (`make test-be ARGS="apps/<app>"` or the project's equivalent), and the full `make ci` only in XR-6.
- Stop and ask only for: a decision the prompt and `REVISION_X.md` do not settle, a secret, anything destructive, checks red after 3 honest attempts.

## 5. Steps for each block

1. `git pull --ff-only`; `git status` clean; stack up (`make up`); `pgrep -af 'pytest|make ci'` empty.
2. Create or continue `docs/reports/review-<block>.md` (table: Sub-phase | Items | Done | Partial | Missing | Broken | Fixed | Deferred | Result). It is the resume point if the session runs out.
3. For each sub-phase:
   1. Run `subphase-auditor` with the prompt path; it returns each Done-when item, each Tests-to-write item and each In-scope bullet with a status and evidence.
   2. Check the 5 things free models most often get wrong, yourself:
      - the **tests exist and assert outcomes** (not just status 200);
      - **permissions and scoping** on every new endpoint (try one forbidden role and one citizen in a test);
      - **values from settings/fees** (grep the new code for literal amounts, day counts, limits);
      - **registration** of every new permission, setting, fee code and event (seeds and count tests updated);
      - **docs match code** (API, RBAC, DATABASE generated sections; `make check-docs`).
   3. Fix, test the touched apps, commit `fix(<area>): review <ID> — <summary>` with footer `Refs: <ID> review`.
   4. Update the report row and the sub-phase's TODO entry ("Reviewed by Sonnet 5.5 on <date>: …").
4. At the end of the block: update `STATUS.md`, run `/handoff`.

## 6. Block-specific checks

### 6.1 XR-1 (X5.5)
Production against quota and chassis ↔ registration numbers equal database counts; a manufacturer sees only its own data; the four X5-audit fixes have regression tests.

### 6.2 XR-2 (X6)
The fee order (form → submit → learner fee → verification) as agreed; minimum age and per-NID limit at create **and** submit; exam pass mark per part, retake wait, max attempts, missed counts, all from settings; licence PDF says it is not a BRTA licence; QR → licence profile → file case; old `DRIVER_CARD` cannot be created but old data opens; `DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT` works both ways. **X6.1 is ★: run the `phase-reviewer` agent on its commits as the independent review.**

### 6.3 XR-3 (X7)
Fee-first `GAR_APP`; charging fields required only when charging is ticked; the per-NID limit per kind; one invoice with `GAR_LIC` and/or `CHG_LIC`; issue is atomic and creates the place(s) only through the licence; expiry hides the garage and flags its vehicles; pickers use the licence, not a mirror column; capacity block on; no manual garage creation path left (grep the API and UI).

### 6.4 XR-4 (X8)
- **X8.1:** 13 reports exist, scoped by role, exports in Bangla, the revenue consistency test is real (totals compared across reports).
- **X8.2 (★, `phase-reviewer`):** the key is only in the POST body and never in a log, an exception text, the outbox page or a test fixture (grep the repo for the key variable's value patterns and for `SMS_API_KEY` uses); OTP stored hashed, 10-minute TTL, attempt lock, resend wait, per-phone and per-IP limits, neutral responses; outcome contract (no retry on wrong key or no credit; one admin alert per hour); every email event has an SMS text ≤ `SMS_MAX_CHARS` (a test renders all); `SMS_ENABLED=false` stops all SMS; the citizen login OTP outcome recorded as an ADR and a Gap.
- Then run the phase audit for X8: `/audit-phase X8` **or**, to save tokens, finish this block's report as the audit report `docs/reports/audit-phase-X8.md`, tag `phase-X8` and `phase-X8-audited`.

### 6.5 XR-5 (H1)
Every link relative or from `config.js`; no third-party request; Bangla default; the four cards carry the right `kind`; officer link from `HOME_OFFICER_URL`; `make up-prefix` works for the homepage; `docs/DEPLOY_SPECTRUMBD.md` lists every prefix setting and its **Blockers** honestly (try one login under the prefix; if it fails, it must be a listed Blocker).

### 6.6 XR-6 (close)
Full `make ci` (after `make migrate` and seeds) and `make e2e` with `OTP_MAX_PER_IP_PER_HOUR=200`. Everything green, or each red item explained with an owner sub-phase. Update `STATUS.md` (Phases table: X5–X8 "reviewed by Sonnet"), `TODO.md` (remove the "Deferred by the human" items that are now done), `CHANGELOG.md` `[XR]`, `CONTEXT_CLAUDE.md`. Tag `xr-reviewed`. `/handoff`.

## 7. Report (each block)

```
🔎 Review <block>: PASS | PASS WITH FIXES | FAIL
Sub-phases: … · Items checked N · Missing built N · Bugs fixed N (high/medium/low) · Deferred N
🧪 Tests of the touched apps: before → after (real output)
⚠️ Needs you: manual tests to repeat; decisions
➡️ Next: /clear, then the next block
```
