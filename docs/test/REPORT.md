# REPORT — X18 full system test

## 1. Summary

X18 ran in stages T0–T9 from 2026-12-20 to 2026-12-23 on the isolated QA stack (`dscc-qa`). The dev stack was not touched. It found and fixed 61 bugs (sixteen of them in two by-hand follow-ups after T9). **It does not meet every exit criterion** (§9): not every workflow has a by-hand session, so `TRACE_MATRIX.md` is not complete.

Out of scope, not built: the mobile app, the ride app, X11, X15.

T9 did **not** wipe and re-seed the QA stack first: deleting its volumes needs the human's permission. The human later allowed a wipe once the final full run passed; it has not been done yet.

## 2. Numbers

| | T0 (start) | T9 (end) |
| --- | --- | --- |
| Backend tests | 4,455 passed, 1 failed, 4 skipped | 5,224 passed, 31 skipped |
| Backend coverage | 93.48 % | 93.93 % |
| Frontend tests | 156 files passed | 166 files, 1,155 tests passed |
| Browser tests (Chromium) | 90 passed, 12 failed, 1 flaky | 111 passed, 2 failed in the last full run; both fixed (B-061, and a spec that still expected fee codes) and their two spec files rerun, 5 passed. The other specs were not rerun after those fixes |
| Firefox and WebKit smoke | — | Firefox 3 passed; WebKit 1 passed, 2 skipped (G-011) |

Bugs (`BUGS.md`): S1 0, S2 3, S3 24, S4 34; total 61. B-021 is on watch (it did not reproduce).

## 3. Workflows

Detail and test names: `TRACE_MATRIX.md`. ✅ tested; ◐ part only; — not done. Object-level checks, documents by eye and several finer points are noted there.

| ID | Workflow | API | Browser test | By hand | Bugs |
| --- | --- | --- | --- | --- | --- |
| W01 | Staff accounts, TOTP | ✅ | ✅ | — |  |
| W02 | Citizen accounts | ✅ | ✅ | ✅ sign-up, sign-in, profile | B-027 |
| W03 | Built-in roles | ✅ | ◐ rbac.spec | ◐ menus of 9 roles | B-007 |
| W04 | Custom roles | ✅ | ✅ | ◐ new role and new user |  |
| W05 | Notifications | ✅ | ✅ | — |  |
| W06 | Committees | ✅ | ✅ | ◐ chair pages | B-006, B-008 |
| W07 | Manufacturer licence | ✅ | ✅ | ◐ applicant's half of a new licence; renewal up to verification | B-018 |
| W08 | Model licence and quota | ✅ | ✅ | ✅ application to issued licence | B-058 |
| W09 | Chassis and chips | ✅ | ✅ | ◐ staff chassis entry; one sale | B-009, B-050 |
| W10 | Chassis protection | ✅ | ✅ | ◐ a chassis frozen by wrong codes |  |
| W11 | Online registration | ✅ | ✅ | ✅ citizen sign-up to collection | B-029, B-032, B-033, B-051, B-052 |
| W12 | Counter registration | ✅ | ✅ | ◐ driving and garage counters | B-046, B-047, B-048 |
| W13 | NID | ✅ | ✅ | — |  |
| W14 | Payments | ✅ | ✅ | ◐ one counter cash payment and receipt | B-031, B-034 |
| W15 | Police fitness | ✅ | ✅ | ◐ one inspection | B-032, B-035 |
| W16 | Approvals and appeals | ✅ | ✅ | ◐ verification and final approvals | B-035 |
| W17 | After registration | ✅ | ✅ | — |  |
| W18 | Driving licence | ✅ | ✅ | ◐ counter application, payment, learner permit, one exam | B-037, B-044, B-045, B-055 |
| W19 | Garage licence | ✅ | ✅ | ✅ counter to licence | B-046, B-049, B-053, B-060 |
| W20 | Enforcement | ✅ | ✅ | ◐ two cases, one paid and settled |  |
| W21 | Smart plates and chips | ✅ | ✅ | — |  |
| W22 | Assistant | ✅ | ✅ | ◐ two questions | B-026, B-057 |
| W23 | Reports, dashboard, map | ✅ | ✅ | ◐ all report pages opened | B-020, B-034, B-054 |
| W24 | Audit and logs | ◐ | ✅ | — |  |
| W25 | Settings | ✅ | ✅ | — | B-022 |
| W26 | Public site | ✅ | ✅ | ◐ homepage | B-025, B-026 |
| W27 | Printed documents | ✅ fonts | ◐ card photo | ◐ 14 documents looked at | B-028 |
| W28 | Bilingual and layout | ✅ | ✅ | ◐ officer menu in both | B-036 |

The by-hand sessions are described in `EXPLORATORY.md`. The counter, committee, CRO, examiner and garage-inspector roles had their menu pages opened and checked; no record was created or decided in them.

## 4. Permissions

371 GET routes, 302 behind a permission, called as 24 built-in roles, a citizen and nobody: 0 leaks, 0 server errors (`RBAC_MATRIX.md`; rerun in T9, passed). Writes (POST, PUT, DELETE) per role and the menu per role were not swept.

## 5. Security

| Check | Result |
| --- | --- |
| Django and dependency CVEs | fixed in T6 (B-010) |
| semgrep, trivy | run in T7: nothing real; one dependency bumped in `nidmock` |
| OWASP ZAP baseline, both portals | 0 failures, 8 warnings each, on the development nginx. The scan missed that the officer and citizen apps were served with **no** security headers at all (B-041, fixed in T9, with `Permissions-Policy` added, G-015). Not rescanned after the fix |
| schemathesis, signed in as a citizen | 3,986 requests, no server error; one connection failure not examined |
| Fuzz as officers | the in-suite loop (`test_x18_api_fuzz.py`), every route and method as seven officer roles: no server error, every error in the standard format. schemathesis itself was not run as an officer |
| `check_integrity` on QA | clean |

## 6. Performance

From T8 (`PERF.md`): 28 endpoints under 200 ms at p95 with 80,000 applications and 200,000 invoices; 50 users for 5 minutes with 0 errors. Measured on one laptop with no nginx, so these are not production latencies (G-013). Not repeated in T9.

The slowest endpoints, before and after the T8 fixes:

| endpoint | before: p95 ms / queries | after: p95 ms / queries |
| --- | ---: | ---: |
| applications list | 814 / 2 | 63 / 2 |
| applications, by state | 454 / 2 | 45 / 2 |
| vehicles list | 422 / 27 | 115 / 3 |
| registrations list | 1,061 / 228 | 133 / 8 |
| invoices list | 937 / 3 | 44 / 3 |
| settings list | 1,515 / 374 | 183 / 1 |
| enforcement cases | 367 / 87 | 115 / 20 |
| citizen applications | 87 / 29 | 14 / 1 |

## 7. Operations

From T8: migration from zero 2 min 38 s; backup and restore drill on QA with identical row counts and file hashes; `check --deploy` refuses unsafe production settings. Not repeated in T9. No clean redeploy was done in T9 (see §1).

## 8. Open items

- Decisions for DSCC and checks only a person can make: `HUMAN_CHECKLIST.md`.
- **Confirm:** a manufacturer's login sees the names and NIDs of the people who registered its chassis (granted by role).
- The sample data has no area names, so ward lists can repeat the ward.
- Signed-in WebKit needs HTTPS (G-011). Screen reader and a keyboard-only walk of every form: not done.
- Smaller follow-ups: `TODO.md`.

## 9. Exit criteria

| Criterion | Met? |
| --- | --- |
| No open S1 or S2 | yes |
| Every S3 fixed or accepted | yes (B-021 on watch) |
| Every workflow has API, E2E and by-hand ✅ | **no**: by hand is done in full for few workflows |
| Permission matrix without mismatch | yes (GET routes) |
| `check_integrity` clean | yes |
| `make ci` and `make e2e` green | `make ci` yes, as one command (2026-12-23, after B-061); the full browser suite 115 passed, 1 skipped, 0 failed on 2026-12-24 (`dae8271`); the last two runs in a row belong to X11 |
| Coverage not lower than at the start | yes |

## 10. Before production

Not ready until: real NID access; a real payment gateway and its merchant accounts; a real SMS sender with a fresh key and a Bangla delivery check; backups running on the server; tiles and server sizing; the demo setting `DEMO_ANY_INSPECTION_DATE` off; a run of the HTTPS rehearsal with the signed-in WebKit smoke; and the checks in `HUMAN_CHECKLIST.md`.
