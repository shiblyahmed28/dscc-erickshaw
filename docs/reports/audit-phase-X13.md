# Audit — Phase X13 (Smart plates and chassis chips)

Date: 2026-12-13. Tag audited: `phase-X13` (close `99a8fc0`); code audited: `master` at `c2175e1`. **Result: PASS WITH DEFERRED ITEMS** (see "Result").

Method: five read-only `subphase-auditor` agents, one per sub-phase (told not to run tests and not to write); I run every test. Their reports are model output: each fix is checked in the code first. This audit also stands as the independent ★ review of X13.1 and X13.2.

## Baseline

`make ci` (X12 audit, 2026-12-13) was green except 2 flaky backend tests that pass alone (one is the X13.2 `foreign_key` chip test); only `*.md` files changed since the last code commit (`8b70577`). Result reused, not a new run.

## Sub-phases

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred (human / DSCC / later) | Result |
| --- | --- | --- | --- | --- | --- | --- |
| X13.1 Tag security core ★ | 33 | `TAG_ALERT_ROLES` inert; no log-capture test of a verification | 1 medium (a 49 to 60 character EPC overflowed `TagEvent.uid`: a 500); tamper alarm without `reason` | all of these, 4 tests | key file mode only warns; UHF TAM1 is the test scheme until hardware; a wrong MAC blocks by default (recorded, `FLAG` available); no throttle on `verify/*`; the tamper alarm repeats on every tap of an open tag | PASS, deferred items |
| X13.2 Chassis chips ★ | 28 | checklist item is a panel, not a `ChecklistItem` row (recorded here) | 1 medium (CRO, collection desk and police administrator could not open the Tags page); chip of one model on another model's chassis; two locks without `of=("self",)` | all of these, 2 tests | the install tap runs before the line is matched to the maker; install accepts a pass under `TAG_TAMPER_POLICY=WARN` (inspection is fail-closed); a `q` search joins lines twice; two unused items (`CHIP_CHECK_UNREADABLE`, `AllocationStatus.CLOSED`) | PASS, deferred items |
| X13.3 Smart plates | 25 | no plate-desk browser spec (recorded) | 1 medium (a duplicate plate before the handover opened the handover gate); blocked plate raised no alert; cancelled order not audited; a plate on order listed as old | all of these, 4 tests | silent skip when stock is short; the old-plates endpoint caps at 500 rows; no alert on a failed bind | PASS, deferred items |
| X13.4 UHF reader gateway | 36 | per-IP throttle hard-coded and untested; no organisation or ward picker in the Readers tab; no confirm before rotate | 1 medium (a foreign organisation id created the reader, then a 500 and a lost credential) | the medium bug, 1 test | moved-plate judged for handheld readers within one request; a body-tag read of a cancelled vehicle gives no hit; `open_case` marks the event before a case exists; one tag event per read; a DSCC-owned reader has no administrator with `tags.manage_readers` | PASS, deferred items |
| X13.5 Reports, alerts, manuals | 30 | e-mail and SMS only for `chassis.chip_mismatch` and `watch.hit` (now recorded, ADR-X116); no plate or handover e2e and no run under nothi and poth; `docs/BUSINESS_RULES.md` had no X13 section; `DEPLOY.md` and `README.md` lacked the `TAG_*` variables; `API.md` lacked the four reports; stale counts in `CONTEXT_CLAUDE.md` | 1 medium (clone and tamper alarms and blocked chassis chips counted in a blank zone: a scoped officer never saw them); `TAG_ALERT_ROLES` inert; `chips_verified` nearly equals `chips_installed` | the zone bug, `TAG_ALERT_ROLES`, all the doc gaps; 3 tests | the e2e under both styles; alarm e-mail and SMS; the `chips_verified` column (counts any genuine tap, not inspection checks only); hardware acceptance test (no chips yet) | PASS, deferred items |

## Baseline and results

- Baseline: the X12 audit gate (2026-12-13, same code except this audit): backend 4243 of 4245 passed (the 2 failures pass alone, one is the X13.2 `foreign_key` chip test), frontend 998, `make e2e` 92 passed, 1 skipped.
- X13 backend tests before the fixes (`apps/tags` and `apps/compliance/tests/test_x132_chip.py`): 275 passed.
- Targeted run after the fixes (`apps/tags`, the chip test, `apps/notify`, `apps/iam`, `apps/core/tests`): 1312 passed (the two new tests that failed first time were test mistakes: roles not seeded, a missing import).
- Final gate (after the fixes, 2026-12-13): see "Final gate" below.

## What was found sound (checked by the auditors, the crypto recomputed by one of them)

- The AN10922 and AN12196 vectors reproduce (diversification, SUN decryption, session MAC, the truncation to the odd bytes, RFC 4493); the tamper letters are inside the MAC and read only after it is proven; the counter is updated under `select_for_update(of=("self",))` (a threaded test proves one pass and one replay); comparisons are constant time.
- No key in the repository, a fixture, a log, an audit row, an error or a response (the only key-like constants are the published NXP and RFC test vectors, marked); `KeySet` and `KeyStore` print no key; the simulator is refused in production unless a second switch is set; the supplier file is encrypted and signed and holds no key; the manifest import is idempotent.
- Every `/tags/` endpoint needs a staff permission; a citizen gets 403 and, at an inspection, one neutral line and never why. Reader requests are HMAC-signed with a 60-second window, the replay of a signature is refused, the credential is shown once with `no-store`, encrypted at rest and never logged. No NID, no masking, no regulated value in code; bn and en key sets of `tags.json` are identical; the migrations are plain `CreateModel` and reverse.

## Fixed in this audit

See CHANGELOG `[Audit X13]` and ADR-X116. In short: `TAG_ALERT_ROLES` now decides who is told (new audience `TAG_ALERT`); a replacement plate gates the handover; a blocked plate alerts; the cancelled order is audited; a plate on order is not "old"; a foreign organisation is refused when registering a reader; a long EPC no longer overflows; the tamper alarm has a reason; the CRO, the collection desk and the police administrator can open the Tags page; a chip is not installed on another model's chassis; two locks are narrowed; the alarms report finds the zone of clone and tamper alarms; documents (BUSINESS_RULES §6g, API, DEPLOY, README, CONTEXT).

## Deferred / not fixed (recorded in TODO.md "Follow-ups")

- **Hardware and people (the human):** real chips, a key ceremony, UHF readers with TAM1, the hardware acceptance test (`docs/HARDWARE.md` §10, result to `docs/reports/hardware-acceptance.md`), the plate maker, the legal decision. The UHF challenge answer is the test scheme until then.
- **Alarm channels:** e-mail for `plate.mismatch`, `tag.clone_suspected` and `tag.tamper_open`, and the duty-officer SMS for them (only `chassis.chip_mismatch` has e-mail, only `watch.hit` has SMS).
- **Install order:** the install tap is checked before the line is matched to the manufacturer (a genuine foreign chip's counter advances); needs the chip's UID before verification.
- **e2e:** a plate-desk and handover spec; a run of the tag specs under nothi and poth (`make e2e-style FULL=1`).
- **Low items of the auditors:** per-IP reader throttle from a setting; a ward and organisation picker, a confirm before rotate and the location column in the Readers tab; the old-plates endpoint is not paged (500 rows); no alert on a failed bind; a body-tag read of a cancelled vehicle; `open_case` before a case exists; `watch.manage` narrower than `page.watch` scope; the tamper alarm repeats on every tap; no throttle on `verify/*`; a distinct reason for a key id that is not the batch's; `UNKNOWN_KEY` for a bad key file; the key file mode only warns; the `chips_verified` column; `CHIP_CHECK_UNREADABLE` and `AllocationStatus.CLOSED` unused; `HARDWARE.md` §4 does not point at `reads/`.
- **Manual tests (the human):** CHANGELOG `[X13.1]` to `[X13.5]` and `[Audit X13]`.
- **Test hygiene:** `test_x132_chip.py::…foreign_key` failed once in a full parallel run and passes alone; 21 other tests hold fixed `999…` NIDs that can collide with the factory counter.


## Final gate (2026-12-13, after the fixes)

- `make ci` green as one command: hygiene, lint (ruff, mypy, eslint, tsc, prettier), migrations, docs, theme and homepage checks, **backend 4256 passed, 4 skipped, coverage 93.94 %** (4245 before: 11 tests added), **frontend 998 passed** (unchanged: no frontend file changed), build. It stopped twice on the way, both my own doing and fixed: the format hook reformatted two of the new files, and `docs/RBAC.md` (generated) needed `make docs-gen` after the role grants changed.
- `make e2e`: **92 passed, 1 skipped**, as in the X12 audit.
- The two "failing alone passes" tests of the X12 baseline did not fail in this run.

## Result

**PASS WITH DEFERRED ITEMS.** The cryptography and the key handling are sound (one auditor recomputed the NXP vectors); no secret, NID or masking breach; citizens are told one neutral line. The audit found one inert setting, one way round the handover gate, one access gap (three roles could not open the Tags page), one 500 on a long EPC, one foreign-organisation 500 on reader registration and a blank-zone alarm report. All are fixed with tests. The rest is recorded above and in `TODO.md`, and the hardware work (chips, readers with TAM1, the key ceremony, the acceptance test) is the human's.
