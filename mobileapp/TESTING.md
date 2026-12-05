# Testing

## Commands (repo root)

| Command | Runs |
| --- | --- |
| `make mobile-check` | `dart format --output=none --set-exit-if-changed lib test` + `flutter analyze` + `flutter test` |
| `make test-be` | backend pytest (includes `backend/apps/mobile/tests/`) |
| `make lint` | backend lint |

## What to test

| Kind | Where | How |
| --- | --- | --- |
| Models | `test/core/models/` | `fromJson` with the examples in `API.md` |
| Repositories | `test/features/<f>/` | mock `ApiClient` (or a dio adapter fake) with `mocktail`; check paths, bodies, error mapping |
| Controllers | `test/features/<f>/` | `ProviderContainer` with overridden repositories; check state changes |
| Screens | `test/features/<f>/` | `pumpWidget` inside `ProviderScope(overrides: …)` and `MaterialApp` with localizations; find texts and tap buttons |
| Small screen | screen tests | `tester.view.physicalSize = const Size(720, 1280); tester.view.devicePixelRatio = 2;` and expect no exceptions |
| Backend | `backend/apps/mobile/tests/` | DRF `APIClient` with the project's auth test helpers; demo factories |

## Rules

- Tests never call the real server or Keycloak.
- Test data must be invented but realistic: 10/13/17-digit NIDs, Bangla names and `01…` mobiles.
- A bug fix comes with a test that failed before the fix.
- Never skip, delete or loosen a test to get green.

## Manual tests

Every prompt has a Manual test section for the human. The result is written under the sub-phase in `TODO.md` (`Manual test: passed 01-12-2026` or what failed).
