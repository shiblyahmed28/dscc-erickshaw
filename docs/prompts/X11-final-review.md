# X11 — Final review of every phase: all tests, every workflow in the browser, everything in TODO fixed (optional)

> Revision X · X11 (optional) · **Run it last**, after every other phase you build (X10.7, X12, X13, X14, and optionally X10.8 and X15) and after the mobile app is merged or finished. It covers all of them. Run it in **blocks**, one session each. The report file is the resume point. The mobile app (phase M) may run before or after X11. If it ran before, block F6 includes it.

## 1. Goal

A last, complete pass before the system is handed over:

1. Every test passes: backend, frontend, types, lint, migrations both ways, docs checks, coverage threshold, e2e twice in a row, nidmock tests, homepage checks, and the mobile app tests if the app exists.
2. Every workflow works end to end in a real browser.
3. Every bug, gap, follow-up, deferred item and unticked manual-test line in `TODO.md` is either fixed or written up with the human's explicit decision.

## 2. Read first

`CONTEXT_CLAUDE.md`, `AGENTS.md`, `CLAUDE.md`, `STATUS.md`, **all of `TODO.md`**, `docs/REVISION_X.md`, `docs/prompts/X_PLAYBOOK.md` Part D, every `docs/reports/audit-*.md` and `review-*.md` (as leads, not as proof), `CHANGELOG.md` "Gaps" lines.

## 3. Blocks

| Block | What | Model |
| --- | --- | --- |
| F0 | **Inventory:** turn every open item in TODO.md, CHANGELOG Gaps and the audit reports into one numbered table in `docs/reports/final-review.md` (id, source, item, area, severity, decision needed?). Ask the human in one message about the items that need a decision. | Sonnet |
| F1 | **Test health:** run every suite. Fix order-dependent, flaky and slow tests at the root (no retries to hide them). Migrations forward and backward. Coverage at or above the threshold. | Sonnet |
| F2 | **Security and money:** permissions on every endpoint (endpoint-walk test), zone scoping, citizen isolation and neutral refusals, secrets never logged, NID never in a URL, OTP rules, SMS key handling, fee and invoice arithmetic, locks on limits, quotas and numbers, audit on every write. | **Opus** |
| F3 | **Workflows in the browser:** one Playwright spec per workflow, each ending with an assertion on the outcome. Reuse or extend the X9.1/X10.3 specs. List below. | Sonnet |
| F4 | **TODO items, part 1:** fix the inventory items for X0–X5. | Sonnet |
| F5 | **TODO items, part 2:** fix the inventory items for X6–X10, H1 and the homepage. | Sonnet |
| F6 | **Close:** documents true (API, RBAC, DATABASE, BUSINESS_RULES, MANUALS, DEPLOY, inventory), the mobile app check if present (`make mobile-check`, the M audit reports), the final full `make ci` and `make e2e` twice, tag `final-reviewed`. | Sonnet |

**Workflows for F3:**

1. Citizen sign-up (SMS or email OTP) → e-rickshaw registration online, no driver → fees → verification → police booking, inspection, countersign → decision → issuance → handover → card and Blue Book.
2. Counter application with all payments.
3. Services after registration and renewal.
4. Traffic case by QR (vehicle and licence) → citizen pays → settled; reversal reopens.
5. Accident.
6. Manufacturer → committee → visit → licence → manufacturer login → chassis → sale code → citizen registration; wrong codes freeze.
7. Model approval and quota increase.
8. Driving licence: learner → exam fail → retake → pass → licence → QR case.
9. Garage + charging → visit → CRO → licences → picker; expiry hides.
10. Reports and exports; SMS log.
11. Citizen account management; next-step tracker.
12. RBAC custom role with zones (if X10.1 was built).
13. Homepage → service page → login → application; Homepage management publish (if X10.8 was built).
14. Chatbot next-step answer (if X10.5 was built).
15. All three UI styles (X12): workflows 1, 4 and 8 in classic, nothi and poth; the Appearance editor publish with the contrast gate.
16. Assistant limits (X14): a citizen gets only their own data, and an officer's lookups follow their role and zone.
17. Smart plates and chassis chips (X13), with the simulator: chip install, inspection pass, a swapped chip fails, plate three-way check, a reader watch event.
18. Officer AI (X15, if built): the evaluation set passes its gate; the fallback works when the model is stopped.

## 4. Rules

- Master only. One pytest process at a time.
- Every bug fix gets a regression test that fails without it. Never weaken, skip, retry-wrap or delete a test to make it pass.
- Severity order: security, then money, then data loss, then broken workflow, then wrong text, then cosmetic.
- An item that would need a new feature or a large rewrite is not built here: write it up with options and get the human's decision; record it as deferred with the reason.
- Values from settings and fees; no masking for staff; secrets hidden; neutral refusals to citizens.
- Commits: `fix(<area>): final review F<n> — <item ids>`, footer `Refs: X11 F<n>`.
- Stop and ask only for decisions the docs do not settle, secrets, destructive steps, or red after 3 honest attempts.

## 5. Done when

1. `docs/reports/final-review.md` shows every inventory item as FIXED (commit) or DEFERRED (the human's decision, date).
2. All F3 workflow specs pass; `make e2e` green twice in a row; `make ci` green; `make nidmock-test` and `make homepage-check` green; `make mobile-check` green if the app exists.
3. `TODO.md` has no open item without a decision; `STATUS.md` says "final review done"; tag `final-reviewed` pushed.

## 6. Verify (F6)

```bash
make migrate && make seed
make ci
make e2e && make e2e
make nidmock-test
make homepage-check
make mobile-check   # if mobileapp/ exists
```

## 7. Manual test

Walk workflows 1, 6, 8 and 9 yourself in the browser following `MANUALS.md`; open the homepage on a phone; write the results in TODO.

## 8. Docs, commit, report

TODO, STATUS, CHANGELOG `[X11]`, CONTEXT_CLAUDE, `docs/reports/final-review.md`. Report in CLAUDE.md format with test counts before → after and the deferred list. `/handoff`.
