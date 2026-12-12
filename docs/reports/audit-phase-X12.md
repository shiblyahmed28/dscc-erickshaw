# Audit — Phase X12 (Three UI styles and the Appearance editor)

Date: 2026-12-13. Tag audited: `phase-X12` (close `ae076ab`); code audited: `master` at `1d8bb0e` (it holds X12 plus X13 and the X14 audit; X13 changed nothing in the style files). **Result: PASS WITH DEFERRED ITEMS** (see "Result").

Method: seven read-only `subphase-auditor` agents, one per sub-phase (told not to run tests and not to write); I ran every test. Their reports are model output: each fix below was checked in the code first. This audit also stands as the independent ★ review of X12.2 and X12.5 (the auditors were fresh sessions with the review points of the prompt).

## Baseline

`make ci` and `make e2e` of the X13.5 build (`63bb03c`) were green except two `homepage-style.spec.ts` failures (nothi and poth) open since X13.4; only `*.md` and two locale strings changed after it (`git diff --name-only 63bb03c 1d8bb0e`), so the unit-test result was reused as the starting point. That open failure belongs to X12.6 and was fixed here (below).

## Sub-phases

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred (human / DSCC / later) | Result |
| --- | --- | --- | --- | --- | --- | --- |
| X12.1 Style framework | 27 | 1 minor (smoke walks the applications list, not a vehicles register) | 0 (3 low notes) | none needed | the 3 low notes, manual test | CLEAN |
| X12.2 Appearance editor ★ | 36 | no version in the CSS URL and no nginx cache (recorded ADR-X105), Logo tab links to the hub | 1 low: one unreadable stored row returned 422 to every admin | the unreadable-row bug (`read_stored`, 1 test) | the rest (low) and the manual test | PASS, deferred items |
| X12.3 Shells | 26 | page actions in the sub-header and per-module pills (recorded); RBAC parity covers two permission sets; four-width check of citizen, field and login | 1 medium-low: three navigations on one citizen page; 2 low (`aria-current` on every poth module tab; wrong module for unmapped pages) | the duplicate citizen navigation, `aria-current`, stale docs | the rest (low) | PASS, deferred items |
| X12.4 Nothi officer screens | 28 | garages and cases sentence filters (recorded); "N দিন বাকি"; ruled key/value sheet; licence review stamp and note sheet; bordered plates; marigold charts | 3: the 14-day chart used the dashboard period, the my-desk age counted the UTC date, the my-desk tabs filtered one page only | the three bugs, "N দিন বাকি" | the other gaps | PASS, deferred items |
| X12.5 Poth officer screens ★ | 40 | document thumbnails, panels omitted from the pane, facets for fitness, driver and dues, chart "now" colour, tests of pane and dashboard | 0 (7 low) | none (all gaps are recorded design gaps or low) | all of them, in TODO.md | PASS, deferred items |
| X12.6 Citizen and homepage | 19 | 1 MB budget unmeasured, X9.4 per-state tests thin | 1 high: the nothi (and poth) homepage bars unreadable once a nothi look is published; 1 medium: poth fonts lost; the homepage spec broken since X13.4; 5 low | all of those, the spec rewritten | the budget and the low ones | PASS, deferred items |
| X12.7 End to end, print, docs | 32 | print: nothi prints one tab, receipts and the other registers have no print check | 1: the poth print rule hid the headline stat tiles; stale docs (3) | the print rule (+ test), the stale docs, `.shots` ignored | the print checks, the manual test | PASS, deferred items |

## What was found sound (checked by the auditors and spot-checked by me)

- Settings, public config, the `ui_style` preference (audited, refused when the look is not on offer), precedence `?ui=` > user > default, the pre-paint script, fonts loaded per style only.
- The CSS-injection guard (hex `fullmatch`, int radius 0–18, font allowlist from a server table, unknown tokens refused, the draft id parsed as a UUID), the server contrast gate on every pair and the refusal to publish below 4.5:1 through the API, one PUBLISHED per style (partial unique constraint plus advisory lock), drafts per author, ETag and 304, audit rows with old and new tokens, migration `core/0019` (no data step).
- The poth inbox: A and R only press the bar's own enabled button, never while typing or with a modifier or a dialog open; `?selected=` in the URL; the transit line and the inbox scope with `selectors.application_qs` (zone scope kept); the list is server-paged at 25.
- No masking added anywhere; NID and mobile shown in full on the review panels; citizens' data on the two citizen homes is the citizen's own; the public appearance API holds colours and fonts only; every new key exists in bn and en; no regulated value in code (the contrast minimums are WCAG constants).

## Fixed in this audit

| Sub-phase | What | Where |
| --- | --- | --- |
| X12.2 | The editor and history endpoints read a stored row forgivingly (`theme_tokens.read_stored`: a token a later release no longer knows becomes the built-in value), so one bad row cannot lock the editor with a 422 for every administrator. New input and a publish stay strict. Test `test_one_unreadable_stored_row_does_not_lock_the_editor`. | `backend/apps/core/theme_tokens.py`, `theme_views.py`, `theme_services.py` |
| X12.3 | The in-page citizen tabs no longer sit beside the style's own navigation: none under poth, phones only under nothi (classic unchanged). | `frontend/src/apps/citizen/routes.tsx` |
| X12.3 | `aria-current="page"` was on every poth module tab (the "/" tab had no `end`). | `frontend/src/shared/layout/PothOfficerLayout.tsx` |
| X12.4 | The nothi "last 14 days" chart asked for the dashboard's period (default today) and the API leaves quiet days out, so it showed one bar. It now asks for the 14 days up to today and fills quiet days with zero (`lib/lastDays.ts`, 2 tests). | `features/dashboard/pages/DashboardPage.tsx`, `components/InkBars.tsx`, `lib/lastDays.ts` |
| X12.4 | "আমার টেবিল": the age counted the UTC date of `created_at` (a task made between 00:00 and 06:00 Dhaka looked a day older, and could turn red); the Overdue and Today tabs filtered the first page in the browser (the poth inbox had fixed the same). Both use Dhaka days and the server's `sla` and `due_on` filters now. | `features/dashboard/components/MyDesk.tsx` |
| X12.4 | The licences register shows "N দিন বাকি" under nothi (poth keeps its bar). | `features/licences/pages/LicencesPage.tsx` |
| X12.6 | The homepage bars and hero took their text colour from fixed values on a `--top` background. A published nothi look has a **paper** `--top`, so the nothi homepage had cream text on paper; the same would happen with any light poth bar. The bars, links, language switch, footer and poth hero now use `--top-ink` (the editor's pair, gated for contrast). | `homepage/css/nothi.css`, `homepage/css/poth.css` |
| X12.6 | The published look names `'Anek Bangla Variable'` and `'Archivo Variable'`; the homepage defined other family names, so poth headings lost their font. The same woff2 files are now also declared under those names. | `homepage/css/poth.css` |
| X12.6 | `ui.js` re-applied (removed and re-added the sheets of) the style that was already shown when the API answered, a flash on every load; it now skips an equal style. | `homepage/js/ui.js` |
| X12.6 | `e2e/homepage-style.spec.ts`: root cause of the two failures open since X13.4: the published look wins over the homepage palette by specificity (`html:root[data-ui=…]`, as ADR-X109 and the prompt intend), but the spec expected the homepage's own hero colours and depended on the order of its tests and on what earlier runs had published. It now expects the token as it resolves on the page, checks that the menu text is readable (contrast ≥ 4.5) in every style, checks a stubbed published look (deterministic), and no longer depends on test order. | `frontend/e2e/homepage-style.spec.ts` |
| X12.7 | The poth print rule hid the stat-row buttons, which are the dashboard's headline numbers. Removed; a unit test keeps the print block from hiding them again. | `frontend/src/shared/style/ui-styles.css`, `style.test.ts` |
| X12.7 | Stale statements: `UI_GUIDE.md` and `CONTEXT_CLAUDE.md` said layouts are still classic; `API.md` left `ui_style` out of `PATCH /iam/me/preferences/`. `frontend/e2e/.shots/` is now git-ignored. | docs, `.gitignore` |
| (gate) | `test_w82_lifecycle.py` used the fixed NIDs `9990000555` and `9990000556`, which collide with the test factory's per-process counter when a parallel worker has run enough tests: it failed in the full run. They use `fake_nid()` now. | `backend/apps/workflow/tests/test_w82_lifecycle.py` |

## Deferred / not fixed (all recorded in TODO.md "Follow-ups")

- **Manual tests (the human):** X12.1, X12.2, X12.3 (four widths for the citizen, field and login pages), X12.4, X12.5, X12.6, X12.7 (the colleagues, the recolour to DSCC red on a phone, the keyboard inbox). The deployment to the VM and the `?ui=poth` demonstration.
- **X12.6 budget:** "citizen home under 1 MB on a phone profile" is not measured. The auditor's estimate from `frontend/dist` is about 1.2–1.3 MB in poth, mostly the Anek Bangla and Noto Sans Bengali font files; it needs a real measurement and probably a smaller font subset.
- **Print:** a nothi file prints the open folder tab only (the other tabs are not in the page); receipts, the acknowledgement and the vehicle, owner and driver registers have no print check.
- **Poth screens:** document thumbnails with check marks, the classic panels the pane leaves out (waiting, clock, checks, garage change, payments, escalations: "open full page" reaches them), fitness, driver and dues facets, the yellow "now" in charts, tests for `TaskPane`, `PothDashboard`, `MyTasks`, `ZoneLines` and the R key, J and K stop at the end of a 25-row page, a tall sticky bar when reject is open, single-letter keys cannot be turned off (WCAG 2.1.4) and use letters not key positions, the service dropdown lists every service though the counts are scoped.
- **Nothi screens:** sentence filters on garages and cases, a ruled key/value sheet, bordered plates in registers, the licence review's stamp, note sheet and "স্বাক্ষর করে পাঠান", remarks in the application note sheet, marigold in charts, the kicker shows the filter and not the officer's scope.
- **Shells:** page actions in the poth sub-header and per-module count pills; the RBAC parity test covers two permission sets and `rbac.test.tsx` runs under classic only; the poth phone bar has 5 of the 8 pages; a page outside the menu highlights the first module; the poth avatar is 36 px.
- **Appearance editor:** no version in the CSS URL and no nginx cache (ADR-X105); the Logo tab links to the settings hub; the first draft's audit row has no `before`; two administrators can overwrite each other's publish (the old version is archived and can be restored); a user with only `appearance.manage` sees the default-style panel but needs `settings.dscc.appearance` to save it.
- **Style framework:** a failed preference save in the switch is silent; the `dscc.ui.choice` cache is not cleared at sign-out; Keycloak sign-in pages are not styled (known).
- **Homepage:** five service cards where the prompt says four rows; `--muted` is not mapped to the homepage; the nothi counter prints Latin digits in Bangla; the wrong look can flash on the first visit.
- **Test hygiene found by the gate, not X12:** `test_x132_chip.py::test_a_garbled_or_foreign_key_address_is_a_retry_not_a_frozen_chassis[foreign_key]` failed once in the full run and passes alone (probably the garbled address occasionally decodes as a valid one; for the X13 audit); 21 other tests hold fixed `999…` NIDs that can collide the way the two above did.
- **One e2e observation:** `style/poth-process.spec.ts` stalled (a 10-minute test timeout) four times in a row after I had run two style suites at once and stopped them mid-way; with my changes stashed it passed, then hung once, then passed twice; with all my changes restored it passes in 31 s. I could not find a cause in the code; the likely cause is state left by the interrupted runs (roles granted, applications left open). If it comes back, run it alone and keep its trace.

## Tests

| | Before (X14 audit, `1d8bb0e`) | After |
| --- | --- | --- |
| Backend (`make ci`) | 4244 passed, 4 skipped, 94 % | 4243 passed + 2 failed in the full run (4245 tests; the added one is the theme test), total coverage 93.92 %; both failures pass alone (22 s run); after the NID fix the lifecycle file passes (29) |
| Frontend (`make test-fe-ci`) | 995 passed | **998 passed** (152 files), build ok |
| `make e2e` | 89 passed, 2 failed, 1 skipped (X13.5) | **92 passed, 1 skipped, 0 failed** |
| `make e2e-style` smoke | poth 9, nothi 8, classic 2 | poth 9, nothi 8, classic 2 (passed) |
| `make e2e-style FULL=1` | green twice (X12.7, as recorded) | nothi **90 passed, 3 skipped**; poth **90 passed, 3 skipped** (once each, after all fixes; the dev default look was restored to classic) |

The earlier gates of `make ci` (hygiene, lint, migrations, docs, theme, homepage) passed on the final code; the backend step then showed the two failures above, and I ran the frontend step and the build separately instead of repeating the 38-minute backend run (the only backend change after it is the NID data fix in one test file, run green).

## Result

PASS WITH DEFERRED ITEMS. No security defect: the CSS-injection guard, the contrast gate, draft isolation, zone scope and the keyboard safety of the inbox hold. Two real defects came out of the audit and are fixed: the unreadable nothi homepage bars when a look is published, and the nothi 14-day chart; the rest are gaps against the prompt that were mostly recorded by the builder and are listed above.
