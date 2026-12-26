# Audit of phase M7 (Secure tags)

2026-12-26 · Claude Opus 5.6, in the building session (the human's standing instruction: build and audit in one run).

**Result:** everything passes with the simulator. The phase is **not marked done**: no real chip exists yet.

| Item | State |
| --- | --- |
| Needs X13.1–X13.3 | all `[x]` in the root `TODO.md` |
| M7.1-1 | passed with the simulator; 📱 a real chip |
| M7.1-2 | passed: a tap sent again fails with its reason |
| M7.1-3 | passed: another chassis' chip is a mismatch and freezes the chassis at an open inspection; at the roadside it alerts (ADR-M61) |
| M7.1-4 | passed: a message and a settings button without NFC |
| M7.1-5 | passed: the simulator only in the `local` flavor, and the server refuses it in production |
| M7.1-6 | passed, see Commands |

No bug was found in the audit.

## Across the phase

- **Texts:** `app_bn.arb` and `app_en.arb` have the same keys.
- **API:** `/mobile/vehicles/<id>/tags/` and `…/simulate/` are REAL and have backend tests (`test_m71.py`, `test_m71_inspection.py`).
- **Logs:** no `print(` in `lib/`; no token, code or NID is written to a log.
- **Not built, as asked:** no writing of a chip from the phone.

## Seen on the emulator (a CRO, a vehicle with a fitted smart plate)

"Only QR: plate and chip not checked"; a genuine tap: "the plate is genuine; this vehicle has no chassis chip"; the same tap again: "tap again", with the reason; the entry "another vehicle's tag" answers "not found", because the test data has one fitted plate only (server tests cover it).

## Commands

| Command | Result |
| --- | --- |
| `make mobile-check` | green: analysis clean, 275 tests passed (2026-12-26) |
| `make mobile-apk-local` | green: APK built 2026-12-26 18:25, 80.8 MB, debug key |
| `make test-be`, `make lint-be` | green: 5472 passed, 31 skipped, coverage 94 %; ruff and mypy clean. No frontend file changed. |

## 📱 For the human

On a phone with NFC and a vehicle with real chips: tap plate and chassis chip; switch NFC off and read the message.
