# Audit of Phase X6 — Driving licence

2026-12-04. Audited tree: `7ce7cfa` (the X6.3 hand-off) with the audit's own commits on top —
the audit commit is `b9b0682`, tagged `phase-X6-audited`.

How it was run: this session ran the `/audit-phase X6` command. Every sub-phase prompt
(`docs/prompts/X6.1-driving-application-learner.md`, `X6.2-driving-exam.md`,
`X6.3-driving-licence-lifecycle.md`) was read and checked against the code, the tests and the
documents; three `subphase-auditor` subagents worked without running tests (one pytest session at
a time) and this session ran the suites itself. The sub-phase findings are in the row table below;
the details of every fix are in the "Fixed" list.

Baseline (reused, tree `9e43c8d` — X6.1 — and the X6.2 / X6.3 commits): the X6.1, X6.2 and X6.3
sessions each ran their own regression in Docker; the last **whole** backend suite was at the
X6.3 commit — 3078 passed, 4 skipped, 1 failed (the `iam` case of the migration reversibility, the
**pre-existing parallel collision** between two xdist workers on the same `--reuse-db` database).

The audit's own **whole** backend suite (the tree this report commits) ran in Docker with the
whole machine — `pytest -n logical --dist worksteal` — and came back **3103 passed, 4 skipped, 1
failed, 4 errors**. The five were the audit's **own** two defects, both found by that run and both
fixed here (bugs 17 and 18 below): four tests in the new notification file could not find the
`examiner` fixture, and one person test still expected the role set from before the audit gave
`person.nid_verify` to the licence verification officer. The suite was then re-run — **3108
passed, 4 skipped, 0 failed**.

## Summary

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred (waiting on DSCC/human) | Result |
| --- | --- | --- | --- | --- | --- | --- |
| X6.1 — Driving licence: application, verification, learner permit ★ | 24 | 3 | 5 | 8 | manual test; the independent X6.1 review (★) still owed | PASS |
| X6.2 — Driving exam: slots, scores, retakes | 18 | 1 | 4 | 5 | manual test | PASS |
| X6.3 — Driving licence issue and lifecycle; retire the driver card | 22 | 2 | 6 | 8 | manual test; ADR-X54's two judgement calls already taken | PASS |
| Phase-level (the X6 exit check and the cross-cutting rules) | 9 | 1 | 1 | 2 | the human's `make ci` and `make e2e` | PASS |
| Phase-level (the audit's own whole-suite run) | 2 | 0 | 2 | 2 | — | PASS |

Totals: 75 items checked, 7 gaps built, 18 bugs fixed, every sub-phase PASS.

## Fixed

Every bug below has a regression test. No test was weakened or deleted to make a run green (hard
rule 14).

### The bugs

1. **The learner permit and the driving licence carried no photo (HIGH).** The photo arrives as an
   *application* document, but the licence PDF prints the *person's* photo document — and nothing
   copied it across. Every driving licence went out without a face. Fixed: `person.services.copy_photo_from_application()`
   copies the newest photo document onto the person at issue time (a person who already has a
   photo keeps their own), and both the learner permit and the driving licence call it.
   *Test:* `apps/driving/tests/test_x6_audit_regressions.py` —
   `test_the_driving_licence_carries_the_photo_the_applicant_sent`,
   `test_the_learner_permit_carries_the_photo_too`.
2. **The mock NID check never ran for a driving application (HIGH).** The verification officer's
   screen always said "not checked yet": the driving application was never registered with the
   workflow's NID-check step, so the check never ran on the submit. Fixed: the driving
   application registers the check, and the submit runs it — the officer's screen now shows the
   portal's result. *Test:* `test_the_nid_check_runs_on_the_submit`.
3. **`raise_flag` wrote the application with no audit record (MEDIUM).** A system that flags an
   applicant as under-age is a write the city may be asked about, and the flag was invisible in
   the audit log. Fixed: the flag write is audited like any other write.
   *Test:* `test_the_flag_is_written_with_an_audit_record`.
4. **A passed applicant could sit the exam again, and a later failure un-passed them (HIGH).**
   Nothing stopped a second attempt after a PASS, and the attempt cap counted only the failures.
   Fixed: a passed application is refused another attempt (`DL_EXAM_ALREADY_PASSED`).
   *Test:* `test_a_passed_applicant_cannot_sit_the_exam_again`.
5. **`record_absence` bypassed every retake rule (HIGH).** An absence was written without the
   wait, the cap or the permit's validity — so an applicant could burn the attempts and the
   retake wait in one go. Fixed: the absence now goes through the same gates as an attempt.
   *Test:* `test_an_absence_cannot_bypass_the_retake_rules`,
   `test_an_absence_respects_the_retake_wait`.
6. **`next_attempt_no` could collide with an existing attempt (MEDIUM).** With
   `DL_MISSED_COUNTS_AS_ATTEMPT` off, the ABSENT rows are left out of the count, so the next
   number could be one that is already taken — a 500 instead of a clean refusal. Fixed: the
   number is free. *Test:* `test_the_attempt_number_never_collides_with_an_existing_one`.
7. **The assignment refusal was not audited (MEDIUM).** `DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT`
   refuses a driver without a valid licence, and the docs say the refusal is audited — it was not.
   Fixed. *Test:* `test_the_assignment_refusal_is_audited`.
8. **The old `DriverLicence` rows were never mapped to DRIVING licences (MEDIUM).** The legacy
   W9.2 cards stayed in their own table, so a migrated driver had a card but no licence in the
   new system. Fixed: a data migration (`licensing/0008`) maps each old card to a DRIVING licence
   carrying `legacy_reference = "DRIVER_CARD:<uuid>"`, and it reverses.
   *Test:* `test_the_old_driver_cards_are_mapped_to_driving_licences`,
   `test_the_legacy_mapping_is_reversible`.
9. **The closed learner permit was readable on the licence but not on the API (MEDIUM).**
   ADR-X54 says the closed permit stays readable "on the driving licence's page" — the API had no
   such field, so the page could not show it. Fixed: `LicenceDetailSerializer` gained
   `learner_permit` (`{id, licence_no, status, status_reason, valid_from, valid_until}`, or
   `null`), and the licence profile page shows it. *Test:* four backend regressions and two
   frontend tests.
10. **The driving licence's issue was not atomic (MEDIUM).** The licence was created and the
    permit closed in two steps; if the close failed, the driving licence stayed behind as a
    second live document with the permit still open. Fixed: the issue, the close and the link to
    the driver profile are **one** transaction.
    *Test:* `test_a_failed_permit_close_leaves_no_driving_licence`.
11. **`DL_EXAM_SLOT_FULL` did not exist (LOW, a doc bug).** The X3.3 engine raises `SLOT_FULL`;
    the docs named a driving code that no code ever raised, so an API client coding against the
    documentation would not have matched a single error. Fixed in `docs/API.md` and
    `docs/BUSINESS_RULES.md`.
12. **`DL_EXAM_PASS_PERCENT` sat in the wrong settings group (LOW).** It was the only `DL_`
    setting outside the `driving` group — an administrator looking for the driving rules found
    the exam's pass mark with the committee's quorum. Fixed: the registry moves it, and a data
    migration (`core/0017`) moves the stored row. The group is a UI grouping; the checklist engine
    reads the setting by its **key**, so nothing else changed.
13. **The exam result's SMS did not name the application (LOW).** The applicant got "Exam result:
    FAIL, attempts left: 2" with no application number, so a second driving application left them
    unable to tell which one the message was about. Fixed: the SMS, the in-app card and the push
    carry the application number and the attempt number.
14. **The driving events had no PUSH channel (LOW).** The five other driving events were carried
    by SMS, EMAIL and IN_APP only, so a citizen who had asked for push was never told about the
    driving licence. Fixed: all six driving events now declare PUSH, with a template for it.
15. **The exam result had no delivery test at all (LOW).** The event was registered and emitted,
    but nothing proved a message was ever written. Fixed: `apps/driving/tests/test_x62_notifications.py`
    (seven tests) proves that each of the six driving events reaches the applicant by SMS, in the
    inbox and on the phone, that the exam result says when the next attempt may be taken, and that
    no context carries a NID, a mobile number or an address.
16. **The counter asked for the blood group twice (LOW).** The applicant block had a blood-group
    field and the form's personal section had one; the server threw the applicant's copy away,
    because the blood group belongs to the **driver's profile**, not to the person's identity.
    Fixed: the counter asks once (in the form, as a select from the server's list), and
    `CounterApplicantInput` no longer carries it.
17. **The new notification tests could not find the `examiner` fixture (MEDIUM, the audit's own).**
    The file imported the learner permit's fixtures and the exam's helpers, but not the exam's
    `examiner` fixture — so four of the seven tests never ran their body: pytest reported
    `fixture 'examiner' not found` at setup. The delivery was therefore **unproven**, which is the
    exact thing bug 15 was about. Fixed: the fixture is imported. *Test:* the file's own seven
    tests, now green.
18. **A person test still expected the old role set (MEDIUM, the audit's own).** The audit gave
    `person.nid_verify` to the `licence_verification_officer` (bug 2 — the officer must be able to
    run the check on the driving application), and `test_the_default_roles_that_may_press_verify_nid`
    still listed the six roles from before. The test was **updated, not weakened**: it now names
    the seventh role and says why in a comment. *Test:*
    `apps/person/tests/test_nid_check.py::test_the_default_roles_that_may_press_verify_nid`.

### The gaps

1. **The closed permit had nowhere to be shown (X6.3, ADR-X54).** See bug 9 — the API field, the
   serializer and the page section were built.
2. **`DL_EXAM_PASS_PERCENT` had no home of its own (X6.2).** See bug 12 — the registry and the
   data migration.
3. **The exam result's delivery was untested (X6.2).** See bug 15 — the seven tests.

### The doc contradictions (fixed)

The audit found ten claims in the documents that the code did not bear out. All are fixed:

| Document | The claim | The truth |
| --- | --- | --- |
| `docs/API.md` | the submit raises `MIN_AGE` | `MIN_AGE` is the gazetted **owner's** age; the driving refusal is `DL_TOO_YOUNG` (ADR-X55) |
| `docs/API.md` | the counter create raises `DL_TOO_YOUNG` | the counter only **flags** (`Flag.AGE_CHECK`); the refusal comes at the submit |
| `docs/API.md` | the submit raises `DL_FORM_INVALID` | `DL_FORM_INVALID` is the **save**'s refusal; the submit raises `DL_FORM_INCOMPLETE` |
| `docs/API.md` | 409 `DL_EXAM_SLOT_FULL` | the X3.3 engine raises `SLOT_FULL` |
| `docs/BUSINESS_RULES.md` | `DL_EXAM_PASS_PERCENT` is in `settings.dscc.driving` | it was in `settings.dscc.licence`; it has been moved |
| `docs/BUSINESS_RULES.md` | the driving notifications go by "SMS among the channels" | SMS, EMAIL, IN_APP **and PUSH** |
| `docs/UI_GUIDE.md` | the counter asks for the blood group in the identity block | the blood group is asked **once**, in the form's personal section |
| `docs/reports/SYSTEM_INVENTORY.md` | the counter is "the first `channel=COUNTER` caller" | `COUNTER` is the **model default** of the channel, not the first caller |
| `docs/reports/SYSTEM_INVENTORY.md` | the driving events reach the applicant by SMS+EMAIL+IN_APP | they reach them by SMS+EMAIL+IN_APP+PUSH |
| `docs/reports/SYSTEM_INVENTORY.md` | 104 templates, 64 rules, 79 events | 177 templates, 113 rules, 87 events |

## The findings that were checked and are not defects

The auditors' lists also held points that turned out to be correct as they stand. They are recorded
here so that the next session does not re-open them.

- **The `DL_MIN_AGE` and the gazetted `MIN_AGE` are two different ages.** `MIN_AGE`
  (`core_regulatory_rule`, Rule 4(1)) governs the age of an e-rickshaw **owner**; `DL_MIN_AGE`
  (the `settings.dscc.driving` group) governs the age of a **driver**. The two were never
  reconciled automatically, and the audit did not reconcile them: **ADR-X55** records the
  divergence and says the driver's age comes from `DL_MIN_AGE`, always from `Person.date_of_birth`
  and never from the NID's digits.
- **A `DL_EXAM` template published without a section pass mark passed everybody.** This is the
  **L4** follow-up of X3.3 and it is settled: the shared checklist engine falls back to the kind's
  own setting (`SECTION_PASS_FALLBACK`), so a section with no mark of its own is judged by
  `DL_EXAM_PASS_PERCENT`. No defect.
- **The `ISSUED` state is terminal for every licence chain except the driving one.** The driving
  chain issues **twice** (the learner permit, then the driving licence) and the chain validator
  and the transitions both know it. No defect.
- **The `DL_LIC` fee is not billed at the creation.** The learner fee is invoiced by the chain's
  payment stage after the submit, and so is `DL_LIC` — the one exception to fee-first (ADR-X51).
  No defect.
- **The old `DriverProfile` model is kept.** Only the `DriverLicence` model and the `DRIVER_CARD`
  application type are retired (ADR-X54): the profile is what the new licence links to. No
  defect.
- **The `licence_one_live_per_subject` constraint does not block the driving licence.** The
  learner permit has no subject, so closing it does not stand in the way. No defect.

## Deferred

Nothing was invented for any of these; each one waits for the DSCC or for the human.

1. **The manual tests of every sub-phase** — X6.3 (pay the `DL_LIC` fee, approve with a reason,
   open the DRIVING licence's PDF, scan the QR as the police and file a case, renew the licence
   and watch the expiry move five years on), X6.2 (as the examiner: book an exam at a slot, sign
   the three parts, record the result; fail once and sit the retake; run the attempts out and see
   the rejection), X6.1 (apply online and at the counter).
2. **The independent X6.1 review (★)** — a fresh session, ADR-X20/ADR-X38. It is still owed and is
   not replaced by this audit.
3. **ADR-X54's judgement calls** — the permit is closed (not deleted) when the driving licence is
   issued, and a disapproval rejects the application while the permit stays valid. They were taken
   with the human on 2026-12-04 and are recorded in the ADR.
4. **The `make ci` and `make e2e` gate** — the human's. This session ran the lint, the driving,
   notify, licensing and core suites, the migration reversibility and the whole frontend suite.

## Phase-level checks

- **The X6 exit check** (`docs/prompts/X_PLAYBOOK.md` Part D, X6): "A driver goes from application
  to licence with exam rules; renewal; QR to file a case; driver card retired." Every clause is
  covered by a test: X6.1 (the application — online and at the counter), X6.2 (the exam rules —
  the pass mark, the wait, the cap, the absence, the permit's validity), X6.3 (the licence, the
  renewal with its medical gate, the QR → licence profile → "file a case" path, the retired card).
- **Regression:** the X6.3 legacy-card mapping (`licensing/0008` in the reversibility list) and
  the X6.2 settings-group move (`core/0017`) now run backwards and forwards again — the
  reversibility file has **22 cases**, all passing.
- **Cross-cutting rules over the phase's code:** the permission map on every endpoint (no new
  permission; the count stays 150), the zone scoping (unchanged — the driving applications are
  scoped like every application), audit on writes (fixed by bug 3 and bug 7), no secret in a log
  or a response, no NID in a URL, a query string or a cache key, the neutral refusals to citizens
  (`DL_TOO_YOUNG`, `DL_EXAM_NOT_ELIGIBLE` and the rest say the rule, never anything about the
  person's fitness), no regulated value in the code (the pass mark, the wait, the cap and the
  validity all come from the settings), Bangla and English strings complete (the new document
  labels and the permit block in both locales), and reversible migrations.
- **Masking:** staff see the NID, the mobile, the e-mail and the address **in full** (AGENTS.md
  rules 2 and 17, ADR-X01). Nothing in this audit added masking, and the audit's own fix for the
  counter (the blood group asked once) made the officer's screen show the applicant as it always
  should.
- **Docs match reality:** `docs/API.md` (the error codes, the channels, the `learner_permit`
  field), `docs/BUSINESS_RULES.md` §6d-6 to §6d-8 (the channels, the group, the slot code), `docs/UI_GUIDE.md`
  (the counter's blood group), `docs/DECISIONS.md` (ADR-X55 added), `docs/reports/SYSTEM_INVENTORY.md`
  (the counts, the channels, the counter), `ABOUT.md` (the settings group).

## Test counts

| | Before | After |
| --- | --- | --- |
| Backend, `apps/driving` | 113 | 140 (+27: 20 audit regressions in `test_x6_audit_regressions.py`, 7 notification tests in `test_x62_notifications.py`) |
| Backend, the migration reversibility (`apps/core/tests/test_migrations_reverse.py`) | 20 | 22 (+2 X6 cases) |
| Backend, the **whole** suite | 3078 passed, 4 skipped, 1 failed | **3108 passed, 4 skipped, 0 failed** (the two X6 cases now run the new migrations; the `iam` parallel collision did not recur) |
| Frontend | 775 | 779 (+4: the counter's blood group, the closed permit) |
| `mypy apps config` | 0 | 0 (791 source files) |
| `ruff check .` / `ruff format --check .` | clean | clean (816 files) |

`make e2e` and the human's `make ci` are still the human's gate; this session ran the whole
backend suite, the migration reversibility, the frontend suite (123 files / 779 tests), the type
check, the lints and the generated-doc check.
