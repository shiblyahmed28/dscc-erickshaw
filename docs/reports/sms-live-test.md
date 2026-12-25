# SMS live test (X10.7)

Planned as a run from the laptop against sendmysms.net, following [`../SMS_TEST_CHECKLIST.md`](../SMS_TEST_CHECKLIST.md). Phone numbers are shortened to the last 3 digits in this report only.

**Status: closed.** This table was made for the former provider (sendmysms.net) and never filled in. CloudXino replaced it on 2026-12-25 (ADR-X121); the human did the live check with CloudXino and confirmed it that day. The single results were not recorded.

Accepted messages used: **0 of 15**.

| # | Check | Date and time | Phone (last 3) | Result |
| --- | --- | --- | --- | --- |
| 1 | `sms-test` arrives, outbox `SENT` | | | pending |
| 2 | Sign-up code by SMS: 30 s, works, expiry, 5 tries, resend wait | | | pending |
| 3 | Sign-up by e-mail: e-mail only | | | pending |
| 4 | Application step: e-mail and short SMS | | | pending |
| 5 | Wrong key: `Gateway refused`, no retry, one alert | | | pending |
| 6 | Wrong number refused before the provider | | | pending |
| 7 | `SMS_ENABLED` off: no SMS, e-mails go | | | pending |
| 8 | Balance read in the provider panel | | | pending |
