# Audit of phase M0 (Setup)

2026-12-09 · Claude Sonnet 5.5, in the building session (the owner asked for one run without stops, so no fresh session and no subagent).

**Result:** the code and automatic checks pass. The phase is **not marked done**: the 📱 items below are the human's.

| Sub-phase | Passed | Fixed in the audit | Open |
| --- | --- | --- | --- |
| M0.1 | 1–5, 7 | — | 📱 M0.1-6 |
| M0.2 | 1–6, 8 | — | 📱 M0.2-7 |
| M0.3 | 1–6 | — | manual steps of the prompt's §10 |

## Across the phase

- Nothing from a "Not in this sub-phase" list was built (`apps/mobile/urls.py` holds `health` and `me` only).
- Texts: `app_bn.arb` and `app_en.arb` have the same keys.
- Logs: no `print`, `debugPrint` or `log` call in `lib/`; no logging interceptor.
- API: `health` and `me` are marked REAL in `API.md` and tested in `backend/apps/mobile/tests/test_m03.py`.
- Routes: the M0 routes of `STRUCTURE.md` open; `/login` is dropped by M1.1 (the role screen opens the sign-in page itself).
- Package: no Google Fonts; five font files and their licence are bundled.

## Bugs

Fixed after M0.3, found while preparing the server upgrade: the deployment zip would have taken in `mobileapp/` (6.9 GB with build output, and the future home of the signing key). `infra/scripts/package.sh` now leaves it out (commit `62a68c7`).

## Commands

| Command | Result |
| --- | --- |
| `make mobile-check` | `All tests passed!` (87; the working tree already held the M1.1 work) |
| `make mobile-apk-debug FLAVOR=local` / `FLAVOR=live` | both APKs built |
| `make ci` (tests and lint of the server) | reused from the M0.3 commit `78eb10b`: 3710 passed, 4 skipped, 93.69 %; 860 web tests |
| `make e2e` | reused from the same commit: 76 passed |

`make mobile-apk-local`, which the audit steps name, is added by M5.1; the debug builds stand in for it.

## Needs you

1. Open the app on a phone and see it start (M0.1-6) and look right with a large font (M0.2-7): `LOCAL_TEST_MANUAL.md` §5.
2. M0.3: both mobile clients in the Keycloak admin; the account page from the phone's browser over Wi-Fi (§6).
