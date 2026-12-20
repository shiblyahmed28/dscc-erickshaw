# PROGRESS — X18

| Stage | State | Date | Model | Commit |
| --- | --- | --- | --- | --- |
| T0 | [~] | 2026-12-21 | Sonnet 5.5, Opus 5.5 | `Refs: X18-T0` |
| T1–T9 | [ ] | | | |

## T0 done
QA stack (`make qa-*`), `seed_qa`, `check_integrity` (clean on the seeded QA data), `TEST_PLAN.md`, `TRACE_MATRIX.md` skeleton, `BUGS.md`, `GAPS.md`.

Runs on the QA stack: backend 4455 passed, 1 failed (B-003, fixed and rerun alone), 4 skipped, coverage 93.48 %; frontend all 156 test files passed (rerun on an idle machine); lint, migrations check, docs, theme, homepage and build passed. Lint ran before the last small edits except `apps/core`, which was rerun.

## T0 left
1. `make qa-run T=e2e` (**not run**); log failures in `BUGS.md`.
2. `make qa-run T=ci` as one command (**not run**; the gates ran one by one, `hygiene` not run).
3. QA seed does not yet make: applications RETURNED, REJECTED, APPEALED, a SOLD chassis with a sale code beyond the demo set's (not verified). Check TOTP sign-in with a browser (not tried).
