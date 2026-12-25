# Data on the phone and on the server

## On the phone

| Where | Key | What | Wiped at logout |
| --- | --- | --- | --- |
| secure storage | `refresh_token`, `id_token`, `client_id` | session | yes |
| memory | access token, `me` | session | yes |
| shared_preferences | `role_choice`, `language`, `api_base_url`, `kc_issuer` | preferences | no |
| shared_preferences | `recent_scans`, `recent_searches` (per officer: 10 scans, 5 searches, never an NID) | lists | yes |
| shared_preferences | `cache_mine` (citizen vehicles and licences, read-only cache) | offline view | yes |
| app documents folder | downloaded PDFs | files the user opened | yes |

There is no local database, and no form data stays on the phone. Drafts are saved on the server step by step.

## On the server

The app uses the same tables as the web. The mobile API adds **no tables**. If a sub-phase thinks it needs one, stop and ask.
