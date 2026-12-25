# SMS live-test checklist (CloudXino)

The same eight checks run on the laptop and on the VM. The results in [`reports/sms-live-test.md`](reports/sms-live-test.md) are of the former provider (sendmysms.net): **the live check with CloudXino was done by the human (confirmed 2026-12-25)**; its single results were not written down.

**Cost:** at most **15** accepted messages for the whole run. Count each one.

## Before you start

1. **You** type the API key and the API secret into the env file (`.env` on the laptop; `scripts/vm/set-keys.sh` on the VM). They are never put in a chat, a command line, a document or a screenshot.
2. Set `SMS_PROVIDER=cloudxino`, and **`SMS_ONLY_TO=<your mobile>`** so no other number in the database is texted during the test. On the laptop also set `SMS_LOW_CREDIT_ALERT_EMAIL` (any address: it lands in Mailpit).
3. If the IP whitelist is on in the CloudXino portal, add the machine's public address (laptop: `curl ifconfig.me`; VM: `36.255.69.12`).
4. Recreate the containers so they read the new values, wait about a minute, then run the preflight until it says **ready for the live checks**:

| Where | Recreate | Preflight |
| --- | --- | --- |
| Laptop | `docker compose up -d` | `make sms-preflight` |
| VM | `$D up -d` | `$D exec backend python manage.py sms_preflight` |

(`$D` is the production compose command of `DEPLOY.md`.)

5. Use a mobile number that has **no citizen account yet** for check 2 (an existing account gets the same screen and no code).
6. Run the checks in the daytime: the daily reminder jobs run in the early morning.

## The checks

| # | Do | Expected | SMS used |
| --- | --- | --- | --- |
| 1 | Laptop: `make sms-test PHONE=01XXXXXXXXX`. VM: `$D exec backend python manage.py sms_test 01XXXXXXXXX` | The text arrives; the SMS log says `SENT` | 1 |
| 2 | Citizen portal `/citizen/register`: enter the mobile, choose **SMS**. Ask for a code again at once; enter a wrong code 5 times; ask for a new code after 60 s and finish the sign-up. Leave one other code unused for `OTP_TTL_MINUTES` (10) and then try it | Code in 30 s or less; the early resend is refused; after 5 wrong tries the code is dead; the new one works; the old one is refused after 10 minutes. At most 5 codes an hour | 2 to 3 |
| 3 | Sign up again with an **e-mail address** | The code comes by e-mail only (Mailpit on the laptop); no SMS | 0 |
| 4 | With the account of check 2, take one application step (for example file and submit a licence application, or let an officer return it) | An e-mail **and** a short English SMS of at most `SMS_MAX_CHARS` (60) | 1 to 2 |
| 5 | Put a wrong key in the env file, recreate, `sms-test` | SMS log: `Gateway refused`, 1 try, no retry; one alert (in the app, and to `SMS_LOW_CREDIT_ALERT_EMAIL`); the portals keep working. **Put the right key back**, recreate, `sms-test` once | 1 (after the fix) |
| 6 | `sms-test` with `PHONE=12345` and with a foreign number | Refused with "not a Bangla mobile number"; nothing in the SMS log | 0 |
| 7 | Settings → System → **Text messages on** = off. Repeat the step of check 4; try a sign-up by SMS. Then switch it on again | No SMS; the e-mail still comes; the SMS sign-up says codes by text are switched off | 0 |
| 8 | Read the balance in the CloudXino portal (do not drain it) | Note the balance and the price of one message. With no credit the gateway answers `insufficient_balance`, which behaves as check 5 | 0 |

**Also look at** (not part of the pass): two texts are still written in Bangla for a Bangla-language account, the set-password link of a counter account and the "your login mobile was changed" notice. If you can trigger one, note whether it arrives readable and whole.

## After the test

- Keep or empty `SMS_ONLY_TO`. **Empty it before real citizens use the system**; the preflight warns while it is set.
- **Rotate the key** if it was ever pasted into a chat or a file outside the env file.
