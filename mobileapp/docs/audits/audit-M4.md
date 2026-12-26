# Audit of phase M4 (Citizen applications)

2026-12-26 · Claude Opus 5.6, in the building session (the human's standing instruction: build and audit in one run).

**Result:** everything the AI can check passes. The phase is **not marked done**: the 📱 items below are the human's.

| Sub-phase | Passed | Fixed in the audit | Open |
| --- | --- | --- | --- |
| M4.1 | 2–8 | — | 📱 M4.1-1 (seen on the emulator up to the booking) |
| M4.2 | 3, 4 | only the papers that belong to the licence; the location without Google's service | 📱 M4.2-1 (seen up to the learner fee), 📱 M4.2-2 (seen up to the papers) |
| M4.3 | 1, 4, 6, 7 | the name of a saved paper; space between the cards | 📱 M4.3-2, 📱 M4.3-5 (seen on the emulator), 📱 M4.3-3 |

## Bugs fixed, with their tests

| Bug | Test |
| --- | --- |
| Server, B-158: a driver was offered a trade licence, a fire clearance and a model specification; each licence now offers its own papers and what DSCC requires (also on the web) | `test_x61_driving_licence.py`: "only the papers of a driver are offered" |
| An owner who declined Google's "location accuracy" could not give the position: the phone's own GPS is used then | `location_helper_test.dart` (2 tests) |
| A saved licence was named by an internal number | `mine_test.dart`: "a vehicle and a licence with their papers" |

## Across the phase

- **Texts:** `app_bn.arb` and `app_en.arb` have the same keys.
- **API:** the endpoints of M4.1–M4.3 are REAL and have backend tests (`test_m41_form.py`, `test_m42_licence_form.py`, `test_m43_mine.py`).
- **Logs:** no `print(` in `lib/`; no token, code or NID is written to a log.
- **Not built, as asked:** a manufacturer's application, renewals' forms and the services after registration stay in the portal. The phase has no `integration_test/` folder; the citizen's journey was walked on the emulator instead.

## Seen on the emulator (Android 17 emulator, the local QA server, demo citizens)

- **Registration:** form fee, chassis with its sale code, garage and zone, "I drive it myself", four pictures, declaration, sent as APP-2026-000058; then the fitness fee and the booking.
- **Driving licence:** all four steps, sent as DLA-2026-000018; empty fields are named.
- **Garage and charging:** the application fee, the seven steps that follow the two ticks, the position, up to the list of papers; a form left in the middle opens again where it was. A second garage licence for the same citizen is refused in neutral words.
- **Vehicles and licences:** cards, QR on the whole screen, the garage licence as PDF, "transfer of ownership" in the browser, already signed in; without internet the kept copy with its date.

## Open, low

- Text typed by the citizen keeps the digits they typed (ward "41"), while numbers of the system are shown in Bangla digits.

## Commands

| Command | Result |
| --- | --- |
| `make mobile-check` | green: analysis clean, 275 tests passed (2026-12-26) |
| `make mobile-apk-local` | green: APK built 2026-12-26 18:25, 80.8 MB, debug key |
| `make test-be`, `make lint-be` | green: 5472 passed, 31 skipped, coverage 94 %; ruff and mypy clean. No frontend file changed. |

## 📱 For the human

1. M4.1-1: register an e-rickshaw from the phone and compare it on the web.
2. M4.2-1: a driving licence application with the learner fee; the permit after the verification.
3. M4.2-2: a garage and charging application with the phone's location and photos.
4. M4.3-2, M4.3-3, M4.3-5: open the papers; scan the QR with the officer app on a second phone; open another service.
