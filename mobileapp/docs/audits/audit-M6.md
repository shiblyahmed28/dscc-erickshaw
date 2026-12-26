# Audit of phase M6 (Live server)

2026-12-26 · Claude Opus 5.6, in the building session (the human's standing instruction: build and audit in one run).

**Result:** prepared. The live test itself is **parked by the human** (2026-12-26): nothing on the live server is done now.

| Item | State |
| --- | --- |
| M6.1-1 | passed: the addresses were read from the server |
| M6.1-2 | passed: `live_check.sh` names two failures, each with its step for the human |
| M6.1-3 | 📱 parked: `LIVE_TEST.md` on a phone on mobile data |
| M6.1-4 | passed: a test holds the `live` app to HTTPS; no certificate check is switched off |
| M6.1-5 | passed, see Commands |

Open on the server: six addresses of the app answer 404 (it is older than the app), and its clock is about 30 seconds slow. The script was not run again for this audit, because the live server is parked.

## Commands

| Command | Result |
| --- | --- |
| `make mobile-check` | green: analysis clean, 275 tests passed (2026-12-26) |
| `make mobile-apk-local` | green: APK built 2026-12-26 18:25, 80.8 MB, debug key |
| `make test-be`, `make lint-be` | green: 5472 passed, 31 skipped, coverage 94 %; ruff and mypy clean. No frontend file changed. |

## 📱 For the human, when the live server is taken up again

The four steps under "Manual test" of M6.1 in `TODO.md`: the clock, the upgrade, `live_check.sh`, `LIVE_TEST.md`.
