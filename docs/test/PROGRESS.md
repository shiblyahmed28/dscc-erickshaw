# PROGRESS — X18

| Stage | State | Date | Model | Commit |
| --- | --- | --- | --- | --- |
| T0 | [x] | 2026-12-21 | Sonnet 5.5, Opus 5.5 | `Refs: X18-T0` |
| T1–T9 | [ ] | | | |

## T0 done
QA stack (`make qa-*`), `seed_qa`, `check_integrity` (clean on the seeded QA data), `TEST_PLAN.md`, `TRACE_MATRIX.md` skeleton, `BUGS.md`, `GAPS.md`.

Runs on the QA stack: backend 4455 passed, 1 failed (B-003, fixed and rerun alone), 4 skipped, coverage 93.48 %; frontend all 156 test files passed (rerun on an idle machine); lint, migrations check, docs, theme, homepage and build passed. Lint ran before the last small edits except `apps/core`, which was rerun.

## T0 browser suite
`make e2e` on the QA stack: first run 90 passed, 12 failed, 1 flaky, 2 skipped (8 failed for a missing setup step, B-005); rerun of those 13 specs after the fix: 16 passed, 1 failed (`licensing.spec.ts`, B-006). Not run: `make ci` as one command (every gate except `hygiene` ran separately, all green), a TOTP sign-in with the QA authenticator, applications in RETURNED, REJECTED and APPEALED states (T4 makes them as it needs them).

Open bugs at the end of T0: B-004 (S4), B-006 (S4). No S1 or S2 open.
