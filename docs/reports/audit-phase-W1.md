# Audit of Phase W1 (Organisations & access) — 2026-11-26

**Result: PASS WITH DEFERRED ITEMS.** Sub-phases W1.1, W1.2 and W1.3 were checked item by item by independent `subphase-auditor` runs against the code on `master`; every build item exists and is tested. What remains is waiting on later sub-phases or on you (manual tests, `make e2e`).

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred | Result |
| --- | --- | --- | --- | --- | --- | --- |
| W1.1 Organisations, scoped roles, admins ★ | 28 | 2 partial (org filter not yet used by a real queryset; migrations reversible by inspection only) | 0 | reverse migrations of iam 0008–0011 now tested (`core/tests/test_migrations_reverse.py`) | manufacturer organisation per manufacturer (W4.1); `POLICE_DIVISION` (W6.1); uploaded logo (W4.1); manual tests | PASS |
| W1.2 Master settings split | 29 | 4 partial (no reverse-migration test, no per-group permission matrix, no snapshot test, `make e2e`/`ci` not run by the auditor) | 0 | reverse test for core 0011; matrix test "every setting key is held by exactly the roles of its owner"; ADR-W-015 clarified (reason optional) | manual test; `FITNESS_VALIDITY_MONTHS` has two sources (W6.x) | PASS |
| W1.3 Branding, header box, two ports | 29 | 5 partial/deferred (logo is built-in until W4.1; no division in the header (W6.1); no CSP header exists; seeded realm JSON still showed 8080; no QR full-flow e2e) | 0 | realm JSON seeded with the officer origin (8090); SECURITY.md records what is built and the CSP situation | production two-origin untried on a server; manual tests | PASS |

## Verification (working tree = committed W1 + W2.1)
- `make ci`: green — backend **1554 passed**, 4 skipped, coverage **94.84 %**; frontend **545 passed**; lint, migrations, build green. Before the audit: 1501 / 533 (W1.3 commit `dfda86c`).
- `make nginx-test`: dev and prod configurations valid.
- `make e2e`: **not run in this audit** (you declined the run). Last full run: 39 passed at W1.3. The citizen specs were rewritten in W2.1 and have not run.
- Reverse migrations: core 0011 ↔ 0010, iam 0011 ↔ 0010, iam 0007 ↔ latest: pass (tests).

## Found and fixed during the audit
- `a8c7db4` — reverse-migration tests, settings permission matrix, seeded realm origins, SECURITY.md/ADR notes.
- A regression I caused and caught: the first version of the reverse-migration test used `transaction=True`, which flushes migration-seeded data and broke ~590 later tests; it now runs in the test's own transaction (verified, then the full gate).

## Deferred (waiting on a later sub-phase, DSCC or you)
- W4.1: manufacturer organisation per manufacturer, uploaded organisation logos. W6.1: police divisions (scopes, header). W3.1/W2.2: fees and the notification matrix in the generic settings registry.
- Production with two origins: check Keycloak web origins and MinIO CORS on a real server (default stays one origin).
- Manual tests of W1.1, W1.2 and W1.3 (TODO.md / CHANGELOG.md).

## Follow-ups recorded in TODO.md
`FITNESS_VALIDITY_MONTHS` single source (W6.x); `ensure_base` concurrency test; public receipt link `/receipt/<token>` has no route; QR full-flow e2e; optional CSP header.

## Remaining risks
- `make e2e` was not re-run after W1.3 and W2.1 (the citizen sign-in changed completely in W2.1).
- Findings of the auditors on `/receipt/` links and the unused organisation queryset helper are real but belong to later sub-phases.
