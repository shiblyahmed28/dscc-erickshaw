# Audit — Phase X8 (reports and notifications)

> The X8 phase audit was finished as the XR-4 review (XR-review prompt §6.4); this file is the same report. See `docs/reports/review-XR-4.md`.

Reviewed 2026-12-07 (Sonnet 5.5). Two read-only `subphase-auditor` agents, one `phase-reviewer` (X8.2 ★ independent review);
every finding was checked in the code before acting. Tests: `apps/notify apps/iam apps/reports
apps/workflow/tests/test_security_money.py` — 729 passed (before the fixes: 66 of the three SMS files passed, 1 test moved to the new rule).
ruff and mypy clean on the touched files.

| Sub-phase | Items | Done | Partial | Missing | Broken | Fixed | Deferred | Result |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| X8.1 | 20 | 14 | 4 | 1 | 1 | 2 | 5 | PASS WITH FIXES |
| X8.2 ★ | 30 | 25 | 3 | 0 | 2 | 7 | 6 | PASS WITH FIXES |

## Found and fixed
1. **Medium (X8.2, rule 17) — the one-time code (and the set-password link's token) sat in clear text in `notify_smsmessage.text`.** The model comment and the module docstring said the opposite. `sms._scrub` now erases the text of an `is_otp` row when it reaches a final status (sent, failed for good); while a retry is pending it is kept. *Tests:* `test_a_sent_otp_row_keeps_no_code_but_an_event_row_keeps_its_text`, `test_an_otp_row_keeps_its_text_while_a_retry_is_pending_and_loses_it_after`; one older test (it asserted the code was kept after sending) moved to the new rule.
2. **Medium (X8.2) — the "one alert an hour" clock** ran from the failing row's age, not from now (an old row retried after an outage was silenced or double-reported), and two workers could both alert. Now `now`, and an advisory lock claims it. *Test:* `test_the_fault_alert_hour_is_counted_from_now_not_from_the_row`.
3. **Medium (X8.2, rule 5) — OTP limits were check-then-insert with no lock** (parallel requests for one phone could all pass the 60 s wait and the caps and each send a paid SMS). `otp.issue` now counts and writes under one transaction with a per-contact advisory lock. The existing limit tests pass (a true concurrency test needs threads and a non-test DB: not added, see Deferred).
4. **Medium (X8.2) — SMS off made a message say SENT.** With `SMS_ENABLED=false` (or the per-event switch) an event still created an SMS `Message`, which `send` marked SENT with no text sent. No message is created now. *Test:* `test_a_switched_off_sms_creates_no_message_that_says_sent`.
5. **Medium (X8.2, rule 18) — production could run `SMS_PROVIDER=mock`** (default of `.env.prod.example`): no text, codes in a table. Now refused at start-up unless `SMS_ALLOW_MOCK=true` (like `PAYMENT_ALLOW_MOCK`); an unknown provider name and a non-`https://` `SMS_API_URL` are refused too. `.env.prod.example`, `DEPLOY.md` updated. *Tests:* `test_the_startup_check_refuses_…`, `test_the_gateway_url_must_be_https`.
6. **Medium (X8.1) — XLSX and CSV exports had the English column ids as headings** ("exports in Bangla" was true only for PDF). `_header_row` uses the Bangla heading (English when none). *Test:* `test_an_xlsx_and_a_csv_export_have_bangla_headings_not_column_ids` (opens the files).

## Checked and found sound
Key only in the POST body and in no log, exception, audit, outbox page, API response, doc or fixture (the only values in the repo are the empty `.env*.example` lines and a fake test key); outcome contract (wrong key / no credit → `FAILED_PROVIDER`, no retry; bad number → permanent; network/5xx/non-JSON → retry with back-off); a locked row (`skip_locked`) so one send per row; OTP hashed with a pepper, constant-time compare, 10 min TTL, attempts counted by one conditional update, resend wait, per-phone and per-IP caps, new code kills the old, neutral answers; 84 email events all have a text, one test renders all with real values and the prefix; edited templates are not overwritten; SMS log permission, "OTP (hidden)", no resend, full phone; `sms_test` and `make sms-test`; login OTP recorded as ADR-X66 and a Gap. X8.1: 13 reports, scoped and failing closed, the revenue consistency tests compare real totals, fixture rows are real (fixed by the earlier X8.1 review).

## Deferred (TODO Follow-ups)
- `SMS_ENABLED_<EVENT>` is read by the code but **not registered** in the settings registry (an administrator cannot set it in the UI; rule 23). 84 settings or one generic list setting: a decision for the human.
- X8.1: reports 5, 6, 10, 11 advertise filters (period, zone) they ignore; report 13 "paid" is `invoice.paid_total` (a refunded fine reads as paid) and has no by-offence / by-payer grouping; `ReportSpec.export_formats` is not enforced; empty export is refused; `docs/RBAC.md` has no report-to-permission table.
- X8.2: the HTTP call runs inside the row lock (a worker dying after OK but before commit can resend: at-least-once); `SMS_ENABLED`-style alert/back-off constants are code (`BACKOFF_MINUTES`); `GET` method puts the key in the query string and urllib3 logs it at DEBUG (documented; keep `POST`); `/notify/dev/sms-outbox/` is gated by the log permission only; `services.resend` of an SMS message resends nothing; the set-password SMS carries a link (Gap 4 of X8.2); no threaded test of the OTP lock; manual tests of §10 are the human's.
