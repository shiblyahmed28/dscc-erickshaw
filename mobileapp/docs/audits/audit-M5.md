# Audit of phase M5 (Release and local test)

2026-12-26 · Claude Opus 5.6, in the building session (the human's standing instruction: build and audit in one run).

**Result:** what the AI can check passes. The phase is **not marked done**: the release key and the 📱 items are the human's.

| Item | State |
| --- | --- |
| M5.1-1 | 📱 icon, splash and name (seen on the emulator) |
| M5.1-2 | all three APKs build into `mobileapp/dist/`; they carry the **debug** key until the human makes the release key (ADR-M57) |
| M5.1-3 | passed: no keystore and no password in git |
| M5.1-4 | `DEMO.md` exists; 📱 the human runs it once |
| M5.1-5 | passed: every item of M0.1–M4.3 is ticked or waits for a 📱 check |
| M5.1-6 | passed, see Commands |

No bug was found in this phase; the APKs were built again after the fixes of the audits of M3 and M4.

## Commands

| Command | Result |
| --- | --- |
| `make mobile-check` | green: analysis clean, 275 tests passed (2026-12-26) |
| `make mobile-apk-local` | green: APK built 2026-12-26 18:25, 80.8 MB, debug key |
| `make test-be`, `make lint-be` | green: 5472 passed, 31 skipped, coverage 94 %; ruff and mypy clean. No frontend file changed. |

## 📱 For the human

1. Make the release key and type its passwords yourself (`README.md`), then build again.
2. M5.1-1: install an APK; look at the icon, the splash and the name.
3. M5.1-4: run `DEMO.md` once.
