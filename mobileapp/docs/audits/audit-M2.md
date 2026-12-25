# Audit of phase M2 (Officer work)

2026-12-25 · Claude Opus 5.6, in the building session (the human's standing instruction: build and audit in one run).

**Result:** everything the AI can check passes. The phase is **not marked done**: the 📱 items below are the human's.

| Sub-phase | Passed | Fixed in the audit | Open |
| --- | --- | --- | --- |
| M2.1 | 1–5, 7 | after filing, the profile shows the new warning at once; Bangla digits in the character counters | 📱 M2.1-6 (seen on the emulator) |
| M2.2 | 1–3, 5, 6 | space between the three numbers on the home screen | 📱 M2.2-4 (seen on the emulator) |

## Bugs fixed, with their tests

| Bug | Test |
| --- | --- |
| Back on the profile after filing, the list kept its old position and the new "unpaid fine" warning was out of view | `file_case_test.dart`: "back on the profile the new warning is in view" (fails without the fix) |
| The counters of place and note showed 0–9 in Bangla | `file_case_test.dart`: "at most three photos; the counters use Bangla digits" |
| The three number cards touched each other | seen on the emulator |

Two tests that the check of M2.1 had asked for were added: the limit of three photos, and a second send while the first is on its way.

## Across the phase

- **Routes:** home, search, cases, one case, file a case, success, tasks and More were opened on the emulator.
- **Texts:** `app_bn.arb` and `app_en.arb` have the same keys.
- **API:** the M2.1 and M2.2 endpoints are REAL and have backend tests (`backend/apps/mobile/tests/test_cases.py`, `test_m22.py`).
- **Logs:** no `print(` in `lib/`.
- **Not built, as asked:** no accidents, no approving in the app.

## Seen on the emulator (Android 17, local server, a temporary officer)

Sign-in; home with the day's numbers; search by plate number; the profile; a case with a photo from the camera; the confirmation sheet with the payer and the total; the case number; the numbers and lists after it; the warning "অপরিশোধিত জরিমানা ১টি"; the tasks; a task opened on its own page of the officer portal. The test case is withdrawn and the officer's sign-in removed.

## Open, low

- The first task opened asked for a second sign-in in the browser; the next one did not. The cause was not established (perhaps the local address without https). To watch on a phone and on the live server.
- After a send that timed out but was saved, filing again from a newly opened form makes a second case.
- Amounts stand under each offence and there is one add-photo button (mockup 15 differs).
- Not tried: a printed QR with the camera; Bangla typing on the emulator (server tests cover Bangla digits).
- One offence title in the seed data reads "অনুমোদিত ছাড়া ব্যাটারি ব্যবহার"; "অনুমোদন ছাড়া" is right (root `TODO.md` §3).

## Commands

| Command | Result |
| --- | --- |
| `make mobile-check` | no issues; 129 tests passed |
| `make mobile-apk-debug FLAVOR=local` | built |
| `make test-be`, `make lint` | reused: `make ci` green on the code of `50ed12d` (backend 5337 passed, 31 skipped, 94 %); nothing under `backend/` changed since |

## 📱 For the human

1. M2.1-6: file a case with a photo; the profile shows the open case and the unpaid fine.
2. M2.2-4: More → আমার কাজ → tap a task; its page of the officer portal opens.
3. The prompt of M2.2, §10: search in Bangla digits, by NID and by mobile; open My cases.
