# Audit — Phase X2 (Agreed changes and foundations)

Date: 2026-12-02. Baseline commit: `c81e777` (reused, see below). **Result: PASS WITH DEFERRED ITEMS** (see "Result" at the end for the test run after the fixes).

Method: one read-only `subphase-auditor` per sub-phase (told not to run tests; six ran side by side); every finding was checked in the code before fixing. The X rules of `REVISION_X.md` §3 were checked too (no masking, neutral citizen refusals, every value from settings, complete registration of permissions, settings, fees and events). Each auditor's main claims were confirmed by reading the code; the fixes below each have a test, or a reason why not.

## Baseline (reused, not re-run: AGENTS.md §10a rule 2)

Tested commit `c81e777` (X2.6 review fixes). Since then only `CHANGELOG.md`, `CONTEXT_CLAUDE.md`, `STATUS.md`, `TODO.md` changed (`b69e9a9`, documents only).
- `make ci`: green; backend 2492 passed / 4 skipped, coverage 93.83 %; frontend 677 passed; build green.
- `make e2e`: 45 of 45. `make nidmock-test`: 29 OK.

## Sub-phases

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred (human / DSCC / later phase) | Result |
| --- | --- | --- | --- | --- | --- | --- |
| X2.1 No masking ★ | 40 | person-list `GET ?q=` takes a full NID (URL, access log, query key) | stale e2e comment | comment | the `?q=` item (the human deferred it on 2026-12-01; `TODO.md` follow-ups); the manual tests | pass, deferred item |
| X2.2 Registration | 22 | no demo chassis with a sale code; staff `POST /fleet/vehicles/` still takes a typed chassis (**decision**) | non-atomic chassis + sale write; stale `API.md` rows | atomic write (+ test), `API.md` | the vehicle-create decision, token age, sale-code length setting, X5.4 (freeze, failure audit) | pass after fixes, 1 decision open |
| X2.3 Counter payments | 27 | no multi-stage e2e; two test gaps | malformed id filter gave a 500; bank-slip button not disabled without the payee permission | both (+ test) | zone scope of vehicle-less applications, part payment (decision already recorded), manual test | pass after fixes |
| X2.4 Blue Book Bangla | 31 | `DATABASE.md` lacks `records`; fixed cover fee line | **forwarded / withdrawn case did not refresh the book** (medium); one failed refresh stopped the rest; two stale docstrings | all three (+ tests) | lock held while rendering, duplicate render, text constants, accident rows (X4.2) | pass after fixes |
| X2.5 City identity | 28 | Keycloak theme, nginx placeholder, static titles still name DSCC | **public logo could name any image file (a person's document)**; map fallback in `PlaceForm`; city query not refetched after a save | all three (+ test) | the infra texts, `DEFAULT_CITY` first paint, perf cache, scan allow-list width | pass after fixes |
| X2.6 Per-NID limits, hub | 30 | hub on needs URL and key; production with the hub off was silent | mistyped `HUB_FAIL_MODE` failed open | three system checks (+ tests) | cache window, hub call under the person lock, WARN-mode signal | pass after fixes |

No high finding. Two mediums with a real effect: the Blue Book kept showing a forwarded or withdrawn case's fine as open, and the public city logo could name a person's uploaded document.

## Fixed (one commit: `fix: audit Phase X2 — gaps and bugs`, footer `Refs: X2.2, X2.3, X2.4, X2.5, X2.6, audit`)

- X2.4 `fleet/bluebook_events.py`: `enforcement.case_forwarded` and `case_withdrawn` refresh the Blue Book; each registration is refreshed on its own (a failure is logged and the next one still runs). Tests: the 15-event test is now a 17-event test (the payload table must name every code); `test_one_failing_book_does_not_stop_the_refresh_of_the_others`.
- X2.5 `core/city.py` `check_logo`: the file's purpose must be `OTHER`. Test `test_a_persons_document_cannot_be_named_as_the_public_logo`. `settingsApi.ts`: a saved setting refetches the city query. `PlaceForm.tsx`: the one-coordinate fallback is the city's map centre.
- X2.6 `person/checks.py`: `person.E003` (HUB_FAIL_MODE not ALLOW or BLOCK), `person.E004` (hub on without URL or key), `person.W001` (production, hub off: limits count this city only). Three tests.
- X2.2 `fleet/chassis_views.py`: chassis create and update with a sale code in one `transaction.atomic()`. Test `test_a_refused_sale_code_leaves_no_chassis_behind`. `docs/API.md`: the chassis lookup rows describe `POST /citizen/chassis/` and the picked-chassis rule.
- X2.3 `finance/views.py`: a malformed `application`, `registration` or `payer` filter is a 400. Test `test_a_malformed_id_filter_is_a_client_error_not_a_server_error`. `RecordPaymentForm.tsx`: the bank-slip button follows `may_record` like the others.
- Docs: `TODO.md` ("New from the X2 audit"), `CHANGELOG.md` ("[Phase X2 audit]"), stale docstrings and an e2e comment.

The new tests were run after the fixes (83 passed together with their neighbours). I did not first watch each fail without its fix, except where the failure is the described bug itself; the 17-event test and the atomic test are the ones that would fail on the old code.

## Decision needed (not taken here)

**X2.2: the staff vehicle-create API.** `POST /fleet/vehicles/` (`vehicle.manage`) and a PATCH of a DRAFT vehicle still accept a typed chassis and motor number outside the chassis master. It is the staff and `MIGRATION` path. The prompt's "no API accepts a typed chassis" was met for both application forms. Options: (a) keep it for `acquired_by=MIGRATION` only and require a picked master chassis for `NEW`; (b) require a master chassis everywhere and give migrated vehicles a USED master row first; (c) accept it as is and record an ADR. Recommendation: (a). Recorded in `TODO.md`.

## Deferred (waiting on the human, DSCC or a later phase)

- X2.1: person-list `GET ?q=` with a full NID (deferred by the human 2026-12-01).
- Manual tests of X2.1–X2.6 (browser and phone): all still pending. Not looked at in a browser: the City settings page, the logo upload, the map re-centring, the NID portal.
- X5.4 (freeze after failed claims), X4.2 (accident screens), X3.2 onward (licence applications call `reserve`), real hub contract, payment gateway: not buildable now.
- Everything under "New from the X2 audit" in `TODO.md` (lows).

## Cross-cutting checks (phase level)

- Masking: no display masking left anywhere the X2.1 auditor looked (backend, frontend, PDFs, exports, audit viewer); secrets stay redacted; the reveal endpoint and both permissions are gone (migration `iam/0015`, count test 130).
- NID never in a URL, cache key or log line: the only exception is the deferred `?q=` item. The hub cache key hashes the digest; every NID search is a POST.
- Citizens see only their own records with neutral refusals: chassis claim (7 cases, one answer), hub-down, limit errors, transfer buyer. Rule 19 holds; the one faint signal (WARN-mode line) is recorded in ADR-X29.
- Permissions: no new permission in X2.3 and X2.4; `settings.dscc.city` and `settings.dscc.nid_limits` are registered with bn and en, role grants and count tests.
- Money: Decimal, locks in the order invoice → application, receipts from `numbering`; the X1 citizen self-paid hole is still closed at three layers.
- Dev tools: `nidmock` (hub and NID portal) is in no production Compose profile; mock payment is refused in production.
- Migrations: none were needed in X2.2–X2.6 beyond those already committed; none added by this audit.

## Result

After the fixes (documents and code), under AGENTS.md §10a:
- `make ci` green (one earlier run stopped at hygiene on two over-long lines of this audit's own edits; fixed, then the whole gate ran): backend **2499 passed / 4 skipped** (baseline 2492: +7 tests), coverage **93.84 %** (gate 80), frontend **677 passed** (109 files), build and `check-docs` green.
- `make e2e`: **45 of 45** (6.7 min).
- Before → after: backend 2492 → 2499, frontend 677 → 677, e2e 45 → 45; all green.
- Remaining risks: the open vehicle-create decision; the person-list `?q=` NID; the manual tests of X2.1–X2.6 (browser and phone) have not been done by anyone.
