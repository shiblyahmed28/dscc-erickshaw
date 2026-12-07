# Architecture

```
 Phone: DSCC ই-রিকশা (Flutter)                    Server (laptop in development, VM in production)
 ┌───────────────────────────────┐  login in browser tab  ┌───────────────────────────────────┐
 │ role chooser                  │ ─────────────────────▶ │ Keycloak realm dscc               │
 │  ├ citizen shell (5 tabs)     │ ◀── tokens (PKCE) ──── │  citizen-mobile · officer-mobile  │
 │  └ officer shell (scan+4 tabs)│                        └───────────────────────────────────┘
 │ screens → controllers         │  HTTPS/HTTP + Bearer   ┌───────────────────────────────────┐
 │  → repositories → ApiClient   │ ─────────────────────▶ │ nginx → Django /api/v1/           │
 │ in-app browser tab (portals)  │ ◀────── JSON/PDF ───── │  citizen/… (existing citizen API) │
 └───────────────────────────────┘                        │  mobile/…  (officer endpoints)    │
                                                          └───────────────────────────────────┘
```

## 1. Login

- **Role choice** decides the Keycloak client:
  - `citizen-mobile` uses the citizen flow.
  - `officer-mobile` uses the staff flow: password plus authenticator code.
- **Login page:** `flutter_appauth` opens the Keycloak page in a browser tab, using the authorization code flow with PKCE.
- **Tokens and identity:** the app keeps the tokens and calls `GET /api/v1/mobile/me/`. `user_type` decides which shell opens.
- **Role mismatch:** if the account does not match the chosen client, the server answers 403 `WRONG_APP_ROLE`, and the app explains it and offers to switch.
- **Shared session:** the browser tab keeps the Keycloak session, so the web portal opened later from the app usually signs in without asking again.

## 2. Layers

| Layer | Folder | Rule |
| --- | --- | --- |
| Screens | `lib/features/<citizen\|officer>/<area>/*_screen.dart` | draw state; never call the API |
| Controllers | `*_controller.dart` (Riverpod) | state and user actions |
| Repositories | `*_repository.dart` | API calls and local storage; no widgets |
| Core | `lib/core/` | ApiClient, config, models, router, theme, widgets, files, location |

## 3. Server-driven screens

The app does not decide what a citizen must do. It reads it from the server:

- **"আপনার করণীয়" and "এরপর কী?"** come from X9.4 `next_action`.
- **Application steps** come from the X9.4 tracker.
- **Allowed actions** (answer, resubmit, withdraw, book, pay) come from flags in the application response.
- **Officer profiles** arrive as ready-made sections with Bangla and English labels.
- **Fees, payers and offence amounts** come from the server.

## 4. Backend part

- **Officers:** `backend/apps/mobile/` has no models. It holds:
  - `me`, `health`, `scan`, `profile`, `files`
  - `offences`, `cases` (preview, create, list, detail), `search`, `dashboard`, `tasks`
- **Citizens:** the app uses the existing `/api/v1/citizen/…` endpoints, the same ones the citizen portal uses. A missing endpoint is added there, the smallest possible.
- **Logging:**
  - scans write `ops_qr_resolution` and `ops_field_scan` (source `FIELD_APP`);
  - all writes go through the existing services, so audit, notifications and SMS work unchanged.

## 5. Flavors and servers

| Flavor | Network | Typical server |
| --- | --- | --- |
| `local` | HTTP allowed | `http://localhost:<CITIZEN_PORT>/api/v1` over USB with `adb reverse`, or `http://<laptop-ip>:…` over Wi-Fi |
| `live` | HTTPS only, normal certificate checks | `https://spectrumbd.net/erickshaw/api/v1` (VM 36.255.69.12) |

The Server settings screen can switch between presets. The build sets the default.

## 6. QR codes

- **Plates, cards and licences** carry `…/q/<token>` URLs. The app takes the text after the last `/q/`, so localhost, `/officer/q/` and `https://spectrumbd.net/erickshaw/officer/q/…` URLs all work.
- **Citizen app:** shows a QR of the citizen's own licence or vehicle, from the server's QR URL.
