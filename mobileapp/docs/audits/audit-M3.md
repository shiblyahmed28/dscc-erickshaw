# Audit of phase M3 (Citizen basics)

2026-12-26 · Claude Opus 5.6, in the building session (the human's standing instruction: build and audit in one run).

**Result:** everything the AI can check passes. The phase is **not marked done**: the 📱 items below are the human's.

| Sub-phase | Passed | Fixed in the audit | Open |
| --- | --- | --- | --- |
| M3.1 | 2–7 | status bar signs on the first page; the e-mail address in the code step; names of single text fields for a screen reader; one duty instead of two for an unpaid form | 📱 M3.1-1 (seen on the emulator, by SMS and by e-mail) |
| M3.2 | 1, 2, 5–7 | names of papers and of the first event; space between the cards; a failed refresh says why | 📱 M3.2-3 (tests only), 📱 M3.2-4 (seen on the emulator) |
| M3.3 | 1, 5, 6 | the tab names on the green bar | 📱 M3.3-2, 📱 M3.3-3, 📱 M3.3-4 (all seen on the emulator) |

## Bugs fixed, with their tests

| Bug | Test |
| --- | --- |
| The chosen tab on the Payments screen was dark green on green, the others grey: not readable | `app_theme_test.dart`: "the tabs on the green bar are readable" |
| In Bangla the code step showed an e-mail address with Bangla digits (another address) | `signup_test.dart`: "an email code…" |
| A text field that stands alone took the headings around it as its name for a screen reader, and the step count as its value ("১ / ৩" for the mobile number) | the same test |
| A pull to refresh that failed left the old list without a word | `applications_test.dart`: "a failed refresh keeps the list and says why" |
| White clock and signs of the phone on the light first page | seen on the emulator |
| The cards of applications, tasks and cases touched each other | the same test (applications) |
| Server, B-159: a medical certificate was called "Other", a free licence form "bought", a message ended in "·" | `test_m42_licence_form.py`, `test_notify.py` |
| Server, B-160: "fill in the form" and "pay the form fee" stood side by side for one application | `test_m31_home.py` |

## Across the phase

- **Texts:** `app_bn.arb` and `app_en.arb` have the same keys.
- **API:** the endpoints of M3.1–M3.3 are REAL and have backend tests (`backend/apps/citizen/tests/test_m31_home.py`, `test_m32_my_applications.py`, `test_m33_my_payments.py`).
- **Logs:** no `print(` in `lib/`; no token, code or NID is written to a log.
- **Not built, as asked:** no amounts worked out and no status logic in the app; appeals and the bank slip open the portal.

## Seen on the emulator (Android 17 emulator, the local QA server, demo citizens)

Sign-up by SMS code and by e-mail code, a wrong code refused with the names kept, sign-in with the new accounts; home with the duties and the applications under way; notifications; the profile with "add your mobile number"; the list and the page of an application; booking an inspection time until "waiting for the police"; paying a fine (the case is settled on the server), a fitness fee and a form fee on the test page of bKash; "I did not pay, go back"; the receipt in the phone's viewer; a server that does not answer and "try again".

## Open, low

- Answering a returned application with a new photo was not tried on the emulator; app and server tests cover it.
- After sign-up the login page does not fill in the mobile number.
- "Open the form" of a licence application on the home screen opens the application's page first; the form is one tap further.
- The wrong code of a sign-up is refused at the last step, not in the code step: the server checks both together.

## Commands

| Command | Result |
| --- | --- |
| `make mobile-check` | green: analysis clean, 275 tests passed (2026-12-26) |
| `make mobile-apk-local` | green: APK built 2026-12-26 18:25, 80.8 MB, debug key |
| `make test-be`, `make lint-be` | green: 5472 passed, 31 skipped, coverage 94 %; ruff and mypy clean. No frontend file changed. |

## 📱 For the human

1. M3.1-1: open an account by SMS code and by e-mail code, then sign in.
2. M3.2-3: answer a returned application with a new photo; the next step changes.
3. M3.2-4: book an inspection time; it shows on the page.
4. M3.3-2, M3.3-3, M3.3-4: pay a fee, pay a fine and see the case settled in the officer app, open a receipt.
