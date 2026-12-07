# Testing

## Commands (repo root)

| Command | Runs |
| --- | --- |
| `make mobile-check` | `dart format --set-exit-if-changed`, `flutter analyze`, `flutter test` |
| `make test-be` | backend tests, including `backend/apps/mobile/tests/` and citizen API changes |
| `make lint` | backend lint |
| `make mobile-apk-local` / `-live` | release builds |

## What to test

| Kind | How |
| --- | --- |
| Models | `fromJson` with the examples in `API.md` and real server samples |
| Repositories | `mocktail` fake ApiClient: paths, bodies, error mapping |
| Controllers | `ProviderContainer` with fake repositories: every state |
| Screens | widget tests inside `ProviderScope` and `MaterialApp` with l10n; tap and find; 360×640 with text scale 1.3, no exceptions |
| Backend | pytest with the project's auth helpers and factories |
| Integration (M5.1) | `integration_test/` against a fake API: the main citizen and officer journeys |

## Rules

- Tests never call the real server, Keycloak or the SMS gateway.
- Sample data is invented but realistic: 10, 13 or 17-digit NIDs, Bangla names, `01…` mobiles.
- Every bug fix comes with a test that failed before the fix.
- Manual tests follow `LOCAL_TEST_MANUAL.md`; results go into `TODO.md`.
