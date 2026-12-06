# Review XR-2 — X6.1 ★, X6.2, X6.3 (driving licence)

Reviewed 2026-12-07 (Opus 5.5): three `subphase-auditor` agents and the owed ★ independent
`phase-reviewer` for X6.1 (read-only, no tests), then every finding checked in the code before it
was acted on. Decisions: ADR-X77. Regression tests: `backend/apps/driving/tests/test_xr2_review.py`
(17) and the moved/tightened tests named below.

| Sub-phase | Items | Done | Partial | Missing | Broken | Fixed | Deferred | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| X6.1 ★ | 18 | 13 | 4 | 0 | 1 | 6 | 6 | PASS WITH FIXES (★ independent review done) |
| X6.2 | 18 | 13 | 3 | 0 | 2 | 7 | 1 | PASS WITH FIXES |
| X6.3 | 23 | 16 | 5 | 0 | 2 | 5 | 6 | PASS WITH FIXES |

## Found and fixed (each with a test that fails without the fix — checked by setting the fixes aside)

### X6.1
1. **High — the counter entry was not atomic** (`driving/views.py` `CounterApplicationView`). A refused
   form (422) left the person and a FORM_OPEN application behind; it held the per-NID DRIVING place, so
   the operator's corrected retry was refused by the limit. Now one transaction.
   *Test:* `test_a_refused_counter_form_leaves_nothing_behind`.
2. **Medium — the age was checked at the submit only**, so an under-age application held the place
   (§6.2 asks for create **and** submit). Now also at the creation (`register_form(eligible=…)`).
   *Tests:* `test_x61_driving_licence::test_the_age_check_refuses_at_the_creation`,
   `test_x61_api::test_the_counter_entry_refuses_an_applicant_below_the_minimum_age` (moved: it expected
   201 for a child — ADR-X77).
3. **Untested rules now tested:** wrong role on verification (`TASK_NOT_ELIGIBLE` for approve, reject,
   return); return → resubmit keeps one `DL_LEARNER` invoice and re-checks the age; the citizen's
   DRIVING-limit refusal is neutral.
4. Low: `DL_MIN_AGE` no longer has a code default (`default=18` removed); the age-refusal test asserts the
   message names the minimum age (it passed when `data` was `None`).

### X6.2
5. **Medium-high — a recorded sitting left its booking SCHEDULED**, so the retake booking failed with
   `APPOINTMENT_EXISTS`. The sitting's booking is now `DONE`. *Test:* `test_a_retake_can_be_booked_after_a_failed_sitting`.
6. **Medium — a retake booking stayed `EXAM_FAILED`**; a cancelled retake stayed `EXAM_SCHEDULED`
   with no booking. `sync_state` fixed. *Tests:* the same, and `test_a_cancelled_retake_puts_the_application_back_to_exam_failed`.
7. **Medium — no API tests for the exam**: 403 for a role without the exam permissions and for a citizen,
   404 outside the examiner's zone, 404 for another application's score sheet.
8. **Medium-low — `record_attempt` / `record_absence` locked nothing shared**: two sheets at once both
   passed the cap and one hit an IntegrityError. The application row is locked first.
   *Test:* `test_two_score_sheets_posted_at_once_cannot_pass_the_cap` (real transactions, two threads).
9. **Low-medium — the exam date was taken on trust**: now today or earlier, not before the permit
   (`DL_EXAM_DATE_INVALID`). *Test:* `test_the_exam_date_cannot_be_in_the_future_or_before_the_permit`.
10. **Low — scoped by `page.checklists` alone**: a role with only `appointment.schedule` got 404. Now
    the union of the exam permissions. *Test:* `test_an_examiner_with_only_the_schedule_permission_reaches_the_exam`.
11. **Low — the outcome showed as `PASS`/`FAIL`/`ABSENT`**: translated (bn, en); vitest added.

### X6.3
12. **High — a mapped old driver card gained the five years of a new licence and stayed ACTIVE**
    (`licensing/0008`). New data migration `0009_xr2_legacy_card_validity` (0008 is committed and not
    edited). *Test:* `test_a_mapped_old_card_keeps_its_own_last_day_and_an_expired_one_is_expired`.
13. **Untested rules now tested:** `LICENCE_VALIDITY_DRIVING` changed → the licence follows; the
    assignment rule refuses an **expired** and a **suspended** licence.
14. **Tests that could not fail:** the retired-type test accepted `APPLICATION_TYPE_INVALID` (passes with
    the retirement removed) → `APPLICATION_TYPE_RETIRED` only; "old rows readable" asserted `count() >= 0`
    → it now writes and reads an old row; the migration-reverse case `licensing → 0008` reversed nothing
    (0008 was the latest) → `0007`.

### Found while running the suite
15. `test_a_person_who_already_has_a_photo_keeps_it` failed alone: `2a1cbe7` (ADR-X76) made the shared
    `photo_file` helper an `APPLICATION_DOC`, but the person's own register photo must be a `PERSON_DOC`.
    Setup fixed (`purpose=` argument); the assertion is unchanged.
16. `mypy apps config` error in `person/services.py` (`copy_photo_from_application`, `2a1cbe7`): a
    `None` guard the query already implies.

## Deferred (TODO Follow-ups)

- X6.1: a NID-check **date-of-birth mismatch** only advises (no flag before approval); a missing date of
  birth is refused as "too young" (ADR-X52 accepted it; a distinct message would be clearer); the counter
  reuses a registered person by NID without comparing the typed details; `LearnerPermitView.get` writes
  the PDF in a GET; untyped OpenAPI responses (`dict`) on the counter and permit views; the driving panel
  scopes by `page.applications` only while the review page also takes `page.approvals`; possible double SMS
  on return / fee due (generic + driving event, X8.2) — check in XR-4.
- X6.2: no SMS assertion for the DL_EXAM booking (only the `appointment.scheduled` event row).
- X6.3: mapped old cards have **no QR token, no ISSUED event and no audit row** and serve the old PDF
  (no BRTA note); `0008` imports live code and mixes schema and data; the Blue Book does not show the
  driving licence; the driver profile chip does not mark CANCELLED/CLOSED/EXPIRED-status licences; no
  database backstop for one DRIVING licence per application (the engine's row lock is the guard); Bangla
  typo "নিযোগ" in two setting labels; old DRIVER_CARD applications cannot be filtered in the inbox.

## Tests (real runs, 2026-12-07, Docker, one pytest session at a time)

- Baseline before the fixes: `apps/driving` **114 passed, 1 failed** (the photo test, finding 15; it failed alone too).
- New file alone: **17 passed**; with the source fixes set aside (`git stash`, `0009` moved out): **6 failed** (the counter, the retake booking, the cancelled retake, the exam date, the schedule-only examiner, the legacy validity); the concurrency test failed without the lock once tightened to require the clean refusal.
- After: `apps/driving apps/workflow apps/licensing apps/person apps/fleet apps/core` — **1710 passed, 0 failed** (15m52s, `-n logical`).
- Frontend `src/features/driving`: **11 passed**; eslint, `tsc --noEmit`, prettier clean.
- `ruff check .`, `ruff format --check .`, `mypy apps config` (835 files) clean; `makemigrations --check` no changes; `make check-docs` green (RBAC regenerated — it had drifted before XR-2); pre-commit `--all-files` green.
- Not run here: the full `make ci` and `make e2e` (XR-6, per the XR prompt §4).
