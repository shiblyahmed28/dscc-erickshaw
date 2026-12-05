# Architecture

## 1. Big picture

```
 Phone (Flutter app)                              Laptop (Docker stack)
 ┌────────────────────────┐   1 login (browser)    ┌──────────────────────────┐
 │ DSCC অফিসার            │ ─────────────────────▶ │ Keycloak :8081 realm dscc│
 │                        │ ◀── tokens (PKCE) ──── │ client officer-mobile    │
 │ screens → controllers  │                        └──────────────────────────┘
 │ → repositories         │   2 API with Bearer    ┌──────────────────────────┐
 │ → ApiClient (dio)      │ ─────────────────────▶ │ nginx :8090 → Django     │
 │                        │ ◀──── JSON ─────────── │ /api/v1/mobile/*         │
 └────────────────────────┘                        │   reuses fleet, person,  │
                                                   │   licensing, enforcement,│
                                                   │   search, ops services   │
                                                   └──────────────────────────┘
```

1. **Login:** `flutter_appauth` opens the Keycloak login page in the phone's browser. The client is `officer-mobile`, using the authorization code flow with PKCE. The browser flow `dscc-staff-browser` asks for the username, password and TOTP, exactly like the officer web. The app receives the access, refresh and id tokens.
2. **API:** every call goes to `/api/v1/mobile/…` with `Authorization: Bearer <access token>`. The backend checks the token, using the same `KeycloakJWTAuthentication` as the web, and the officer's permissions.
3. **Server-driven profiles:** the backend sends each profile as ready-made sections with Bangla and English labels. The app draws them with one generic screen, so profile changes do not need an app update.

## 2. App layers

| Layer | Folder | Knows about |
| --- | --- | --- |
| Screens (widgets) | `lib/features/<f>/*_screen.dart`, `widgets/` | controllers, shared widgets, theme, l10n |
| Controllers (Riverpod Notifiers) | `lib/features/<f>/*_controller.dart` | repositories, models |
| Repositories | `lib/features/<f>/*_repository.dart` | ApiClient, models, local storage |
| Core | `lib/core/` | api, config, models, router, theme, widgets, storage |

Rules:
- A screen never calls an API directly.
- A repository never imports Flutter widgets.
- Models are plain Dart classes with a hand-written `fromJson`.

## 3. Main flows

**Start:** Splash checks for a stored refresh token.
- No token → Login.
- Token present → refresh the token → `GET /mobile/me/` → Home.
- 403 `MOBILE_STAFF_ONLY` → the "for officers" screen.
- Network error → an error screen with "আবার চেষ্টা করুন" and Server settings.

**Scan:** Scan screen → the QR text is detected → `POST /mobile/scan/ {qr}` → `/profile/:type/:id` → `GET /mobile/profile/<type>/<id>/`.

**File case:**
1. Profile → "মামলা দিন".
2. `GET /mobile/offences/`.
3. The officer fills the form.
4. `POST /mobile/cases/preview/` → the officer confirms.
5. `POST /mobile/cases/` (multipart, `Idempotency-Key`) → success screen → the profile reloads.

**Refresh:**
- On a 401 the ApiClient refreshes once. Only one refresh runs at a time; other requests wait for it.
- After the refresh the ApiClient repeats the request.
- If the refresh fails, the app signs out with a message.

## 4. Backend part

- **App:** `backend/apps/mobile/`, with no models of its own.
- **Files:**

  | File | Contains |
  | --- | --- |
  | `views.py` | thin views |
  | `profiles.py` | builds the profile sections from existing selectors |
  | `cases.py` | calls the enforcement service |
  | `search.py` | search |
  | `dashboard.py` | Home numbers |
  | `permissions.py` | `IsStaffOfficer` (403 `MOBILE_STAFF_ONLY`) |
- **Logs:** scans write `ops_qr_resolution`, through the existing resolver, and `ops_field_scan` with source `FIELD_APP`.
- **Keycloak:** the existing `officer-mobile` client is enabled in M0.3.
- **Wi-Fi demos:** `KEYCLOAK_EXTRA_ISSUERS` lets the backend accept tokens whose issuer uses the laptop's IP. It must stay empty in production.

## 5. Network setups for the demo

| Setup | Phone uses | Server change |
| --- | --- | --- |
| USB cable / emulator with `adb reverse tcp:8090 tcp:8090` and `tcp:8081` | `http://localhost:8090/api/v1`, `http://localhost:8081/realms/dscc` | none |
| Same Wi-Fi | `http://<laptop-ip>:8090/api/v1`, `http://<laptop-ip>:8081/realms/dscc` | `KEYCLOAK_EXTRA_ISSUERS` in `.env`; Keycloak hostname not forced to localhost (M0.3) |
