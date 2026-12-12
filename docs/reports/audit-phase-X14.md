# Audit — Phase X14 (Assistant limits: citizens see only their own data, officers get their portal access)

Date: 2026-12-13. Tag audited: `phase-X14` (build `afe0a43`, close `548d689`). **Result: PASS WITH DEFERRED ITEMS** (see "Result").

Method: one read-only `subphase-auditor` (told not to run tests and not to write); I ran the tests. The audit ran in a fresh session, so it also stands for the independent ★ review of X14 (the agent's report is model output; every claim below was checked in the code before acting).

## Baseline

`make ci` and `make e2e` green on `63bb03c` (X13.5); since then only `*.md` files changed (`git diff --name-only 63bb03c HEAD`), so the result is **reused**, not re-run. Assistant backend tests run fresh: 131 passed.

## Sub-phase

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred (human / DSCC / later phase) | Result |
| --- | --- | --- | --- | --- | --- | --- |
| X14 Assistant limits ★ | 43 (prompt §1, §3.1–3.6, §4, §7) | 1: the officer widget's clickable starters held no lookup example (§3.4) | 0 high, 0 medium; 3 low (below) | the gap (chips, 2 backend tests, 1 frontend assertion) | the 3 manual tests (the human); the live-phone/browser walk | pass, deferred items |

Verdicts of the auditor: 41 DONE, 1 PARTIAL (item 19, fixed), 2 DEFERRED (Verify run by me; manual tests), 0 MISSING, 0 BROKEN.

## What was checked and found sound

- Two endpoints, no shared intent list; the old `POST /assistant/message/` is gone (404 tested); each endpoint refuses the other kind of user (tested).
- Citizen guard: no lookup of a foreign value (the engine reads only the caller's own records), the same body and the same number of database queries for a real and an invented identifier (the test asserts both; no wall-clock timing test, accepted: both paths do the same reads). Red-team test: 118 asks (8 identifier kinds × 6 templates × real/invented, 17 phrases, 5 harmless injection strings), `asked >= 60` asserted; Bangla digits and mixed language included.
- Reply serializer is an allowlist; messages with a 10+ digit run, an e-mail or any identifier are never stored; officer text is never stored.
- Officer lookups: per-page permission, the portal's selectors and zone scope, one `assistant.lookup` audit row each (kind and object id, never the typed text); data shown in full (no masking added); super admin sees all.
- Widget: officer and citizen portals call their own endpoint; the homepage calls the citizen endpoint with no token. `Engine.answer(message, user, lang, context, tools)` exists. No new permission, setting or event was needed (`assistant.use` existed). bn/en locale keys match. `docs/API.md`, `schema.d.ts`, SECURITY §5d, MANUALS §22, ADR-X103, CHANGELOG `[X14]` agree with the code.

## Fixed

| What | Where |
| --- | --- |
| The officer widget now offers a **lookup** as a clickable suggestion: "গ-০১-১২৩৪ কার?" / "Whose vehicle is GA-01-1234?" (`starters.officer`, both languages) | `frontend/src/locales/{bn,en}/assistant.json` |
| Test that both suggested lookups run as an audited lookup (not "fallback") | `backend/apps/assistant/tests/test_x14_officer.py` |
| Frontend test that the chip is shown; the welcome-text test now matches its own text | `frontend/src/features/assistant/assistant.test.tsx` |

Two mistakes of mine, caught by the gates and fixed in the same change: the first chip text used the prompt's "Dhaka South-E 12-3456", which `noCityName.test.ts` (X2.5: no city name in a locale file) refuses, so the chips use a plate without the city name; and one test docstring was over 100 characters (ruff).

## Deferred / low findings (not fixed; recorded in TODO.md Follow-ups)

- **Manual tests (the human)**: the three in prompt §6 (citizen asks own status then another NID; zone-3 officer asks a number for a zone-3 and a zone-1 person; super admin asks the same).
- Low: `guard.all_own` compares by substring (`item.key in key`): reads only the caller's own records, no leak.
- Low: for a NID-sized number, an officer who holds the vehicle pages but not the person pages gets "no permission" instead of "not found" when no vehicle matches; it only tells them what their own role lacks.
- Low: a citizen's unanswered question that holds a person's name and no number is kept for the unanswered report (SECURITY §5d says so for officers only).
- Low: the `tasks` and `today` intents use their own denial wording; the `tools` argument of the Engine is never passed by `respond` (defaults used; X15 will pass it).
- Known gaps already in TODO (not new): a name or a Latin-script Bangla relative in a citizen message is not recognised (the reply still comes from own data or the public bank).

## Tests

| | Before | After |
| --- | --- | --- |
| Assistant backend tests | 131 | 133 (two chips, bn and en) |
| `make ci` backend (full, this session) | 4242 passed, 4 skipped, 93.92 % | **4244 passed**, 4 skipped, total coverage 94 % |
| Frontend | 995 | 995 passed (151 files) |

Gates this session: `make ci` ran hygiene, lint, migrations, docs, theme, homepage and the backend suite green; its frontend step then failed once on my chip text (city name, above). After the fix I ran the two gates it had not reached, `make test-fe-ci` (995 passed) and `make build-fe` (built), plus `make lint` (green) and the browser spec `assistant.spec.ts` (3 passed). The last backend run (4244) was before the final chip wording; the only backend change since is the wording of the two chips in a test, re-run green (17 passed in `test_x14_officer.py`). No full `make e2e` (the change is two locale strings; the assistant spec is the one that touches them).

## Result

PASS WITH DEFERRED ITEMS: no security defect found. The independent ★ review of X14 is done by this audit; the human's three manual tests remain.
