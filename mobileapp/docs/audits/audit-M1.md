# Audit of phase M1 (Login and officer scan)

2026-12-09 · Claude Sonnet 5.5, in the building session (one run without stops, so no fresh session and no subagent; the prompt suggests Opus).

**Result:** passes with one fix. The phase is **not marked done**: the 📱 items below are the human's, and the fix has not been through a complete `make ci`.

| Sub-phase | Passed | Fixed in the audit | Open |
| --- | --- | --- | --- |
| M1.1 | 4–8 | — | 📱 M1.1-1, -2, -3 |
| M1.2 | 1, 2, 4–7 | — | 📱 M1.2-3 |
| M1.3 | 1–8 | driver's licence number on the vehicle profile (mockup 14) | the prompt's §10 on a phone |

## Across the phase

- Nothing from a "Not in this sub-phase" list was built.
- Texts: `app_bn.arb` and `app_en.arb` had the same 81 keys.
- Logs: no `print`, `debugPrint` or logging interceptor in `lib/`.
- API: the profile format in `API.md` was out of date (`title`, `value`); corrected.
- Person profiles are not limited by zone, as on the web (a city-wide registry).

## Differences from the prompts, kept

- Android has no place in the manifest for a camera-permission text; the app shows the explanation after a refusal.
- The "loading sheet" after a scan is an overlay on the scan screen.

## Commands

| Command | Result |
| --- | --- |
| `make ci` at `b38798a` (M1.2, M1.3) | backend 3745 passed, 4 skipped, 93.66 %; web 860 |
| `make e2e` at `b38798a` | 76 passed |
| After the fix: `pytest apps/mobile` | 56 passed |
| After the fix: `make lint`, `make mobile-check` | clean; 107 passed |

## Needs you

On a phone: citizen and officer sign-in, the session after reopening the app, a printed QR with the camera, and a profile with its links.
