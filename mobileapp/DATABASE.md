# Data used by the app

## 1. On the phone

| Where | Key | What | Cleared at logout |
| --- | --- | --- | --- |
| `flutter_secure_storage` | `refresh_token`, `id_token` | Keycloak tokens | yes |
| memory only | access token, current officer | session | yes |
| `shared_preferences` | `api_base_url`, `kc_issuer` | server addresses | no |
| `shared_preferences` | `language` (`bn`/`en`), `theme` (`light`/`dark`/`system`) | preferences | no |
| `shared_preferences` | `recent_scans` (JSON list, max 10: type, id, title, time) | Home list | yes |
| `shared_preferences` | `recent_searches` (max 10 strings) | Search list | yes |

There is no database on the phone. Photos for a case are kept only until the case is sent.

## 2. On the server (existing tables; the mobile API adds no tables)

| Table | Used for |
| --- | --- |
| `iam_user`, organisations, role assignments, permissions | `/mobile/me/` and permission checks |
| `fleet_qrtoken`, `ops_qr_resolution` | scan resolve and its log |
| `ops_field_scan` | one row per app scan (source `FIELD_APP`, scanned_by) — dashboard counts |
| `fleet_vehicle`, `fleet_registration`, ownership, garage, driver assignment, Blue Book | vehicle profile |
| `person_*` | person profile |
| `licensing_licence` (Revision X) | licence profile |
| enforcement cases, offence master, finance invoices and payments | cases, fines, payment status |
| `core_file` (MinIO) | photos |

If a sub-phase needs a new column or table, stop and ask. The plan is to need none.
