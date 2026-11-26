# Audit of Phase W5 (Application lifecycle) — 2026-11-27

**Result: PASS WITH DEFERRED ITEMS.** W5.1, W5.2 and W5.3 were checked item by item by three independent read-only `subphase-auditor` runs (no tests run by the auditors: two pytest sessions on one test database collide). Every build item exists and is tested. The audit found 16 real defects and several gaps; all defects were fixed with regression tests, the gaps that belong to a later sub-phase are listed in `TODO.md`.

| Sub-phase | Items checked | Gaps | Bugs | Fixed | Deferred | Result |
| --- | --- | --- | --- | --- | --- | --- |
| W5.1 Workflow engine | 50 | partial: staff screens for checks, status history and the clock; profile list capped at 20; the citizen tracker showed no status or history; no operator retry for a failed paid hook | 6: a staged policy could not be re-activated by the API (B1) nor saved by the policy editor (B2); "30 working days" hard-coded in the warning notice (B3); officer timeline lacked 3 event labels (B4); checks not re-run on resubmit (B5); a staged chain without a deciding step could fail the paid hook (B6) | B1–B6, tracker status and history, resume job (G1), the approve audit "before" state | staff check/history/clock screens, W6.x/W7.x items, `capacity_of` default, SKIPPED counted as green, reverse-migration test | PASS WITH DEFERRED |
| W5.2 Buy Form | 30 | partial: `form.expired` had no default notification; zone-scoped report untested; a reversed form payment does not cancel the number | 5 real + 3 minor: unsubmitted bought forms counted in zone quota use and "in review" (B1); withdraw vs payment lock order (B2); zone-less bought forms visible/editable to all-zone staff (B3); bank deposit recorded as ONLINE (B5); receipt PDF could lack the application number (B6); one paper receipt number could take two forms (B7); stale comment (B8) | B1, B2, B3, B5, B6, B7, B8, `form.expired` default, report scope, missing tests | reversal hook, e2e not run | PASS WITH DEFERRED |
| W5.3 Form-1 | 23 | partial: `NID_AUTO_CHECK` never read; citizen profile edit had no education | 6 real + 3 minor: Form-1 blank vehicle items for a duplicate chassis (B1); the Bangla rule bypassable through free-text addresses, education text, garage masters and basic details (B2); picture checks skipped for a document added after a return (B3); WebP skipped the checks (B4); large pictures and cache failures (B5, B6); caption without "and seal" (B7); PDF pop-up blocked on phones (B8) | B1–B8, `NID_AUTO_CHECK`, citizen education | OCR engine (setting only), PDF regenerated with the certificate (W6.2), side-by-side layout check (manual), English area names print when an area has no Bangla name (B9: data) | PASS WITH DEFERRED |

## Verification
- Baseline at the start of the audit: `make ci` at `f2189e9` — backend **1783 passed**, 4 skipped, coverage **94.36 %**; frontend **591**. `makemigrations --check` clean; `make simulate-application` reached COLLECTED.
- Final `make ci` after the fixes: backend **1807 passed**, 4 skipped, coverage **94.33 %**; frontend **594 passed**; lint (ruff, mypy, eslint, tsc, prettier), migrations check and the build all green.
- Tests before → after: backend 1783 → 1807 (+24 in `workflow/tests/test_w5_audit.py`, two old tests moved to the audited behaviour); frontend 591 → 594 (policy roles, event labels, tracker status and history).
- `make e2e`: **not run** (not since W2.1). Specs for W5.2 and W5.3 are written or updated.

## Fixed in the audit (commit `fix(workflow): audit Phase W5`)
- **W5.1:** `set_active` validates stage columns, so the seeded chain re-activates; the policy editor needs a role only for officer tasks; a staged chain must contain a deciding step; the warning notice reads `DECISION_SLA_WD`; timeline labels for STEP_SKIPPED, APPEAL_DECIDED, FORM_BOUGHT; `resubmit` re-runs the checks; `resume_stalled_payments` (task every 15 minutes, command); the approve audit records the real previous state; the citizen tracker shows the status and history.
- **W5.2:** `IN_REVIEW_STATES` / `SUBMITTED_OPEN_STATES` for quota and KPI; withdraw locks invoices before the application; zone-less unsubmitted forms are creator-only; the report scope; bank deposit → counter; receipt PDF dropped and made again after the number or the buyer changes; `RECEIPT_DUPLICATE`; default notification for `form.expired`.
- **W5.3:** Form-1 falls back to the entered vehicle data; the Bangla rule on free-text addresses, education text, garage serializers and the basic details (API and service); `add_document` shares the picture rules, flags blur, audits, and regenerates the PDF for a new signature; WebP; pixel cap and storage/cache failures are "not judged"; the signature is re-encoded to PNG and a cut file is skipped; caption "ও সিল"; popup-safe `openPdf`; `NID_AUTO_CHECK` after the submit commits (result shown, nobody marked verified, no values stored); citizen profile edit has education.
- Docs: ADR-W-027, CHANGELOG `[Phase W5 audit]`, TODO follow-ups, RBAC wording for zone-less forms.

## Deferred (needs you, DSCC or a later sub-phase)
- Booking, inspection, Form-4, re-inspection (W6.x); OTP handover (W7.2); straight-through checks, appeals reopening and the staff screens for checks, history and the clock (W7.1); report SLA from `legal_due_on` (W11.1).
- DSCC: a form-validity period (`FORM_EXPIRY_DAYS`, today 0), which statuses a citizen must not see, an OCR engine for the NID copy, Bangla names for areas.
- You: manual tests W5.1-1…4, W5.2-1…9, W5.3-1…7 and S1–S9 (TODO.md section C), including the side-by-side check of the Form-1 PDF with the Gazette; `make e2e`.

## Remaining risks
- The blur score is a heuristic (a few false warnings; tune `DOC_BLUR_MIN_SCORE`, 0 = off).
- A counter operator's sold form is invisible to other staff until Form-1 chooses a zone (by design, ADR-W-027).
- A reversed or refunded form-fee payment keeps the application number (no hook yet).
- The dev database needed its treasury Mushak sequence raised once (rows older than the per-payee sequences); a fresh database is not affected.
