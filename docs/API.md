# API.md — conventions and endpoint catalogue

> **[Every endpoint (generated)](#every-endpoint-generated)** at the end lists every route and its permission, straight from the code; it wins over any hand-written list here (X1.5). The hand-written parts explain bodies, rules and errors.

> **Revision X (`docs/REVISION_X.md`) wins over this file.** Agreed: no masking for staff; secrets stay hidden; NIDs stay encrypted at rest and out of URLs; invented, realistic sample data (ADR-X01, ADR-X02). Masking was removed from the code in X2.1.

> **Revision W (2026-11-25) wins.** Endpoints below describe what is built plus Revision R. Revision W adds or changes endpoints in the sub-phases of **§14**; the citizen account endpoints (`/public/citizen-signup/`, OTP, password login), the application states and the Revision R "registration fee" notes are replaced there. `GET /api/v1/iam/me/` also returns organisation, rank/designation and zone or division from W1.1.

Base path `/api/v1/`. OpenAPI at `/api/docs/` (Swagger) and `/api/schema/` (YAML). Frontend types generated with `make api-types`.

## 1. Conventions

| Topic | Rule |
| --- | --- |
| Auth | `Authorization: Bearer <Keycloak access token>`; public endpoints only under `/api/v1/public/` |
| Format | JSON, `snake_case`, UTF-8; dates `YYYY-MM-DD`, timestamps ISO 8601 with `+06:00` |
| IDs | UUID strings; business numbers are separate fields |
| Pagination | `?page=1&page_size=25` (max 100) → `{count, next, previous, results}` |
| Filtering | `django-filter` query params; `?search=` for free text; `?ordering=-created_at` |
| Bilingual | objects return `name_bn` and `name_en`; client picks |
| Money | strings with 2 decimals (`"8000.00"`) to avoid float loss |
| Geometry | GeoJSON, SRID 4326, lon/lat (`/geo/…/geojson/` endpoints return FeatureCollections); geo lists are not paginated |
| Files | upload `POST /core/files/` (multipart) → `{id}`; download via `GET /core/files/{id}/url/` → short-lived presigned URL |
| Idempotency | `Idempotency-Key` header accepted on POSTs that create payments, scans and applications |
| Versioning | breaking change → `/api/v2/`; additive changes in place |
| Rate limits | login-adjacent and public endpoints throttled (see SECURITY.md) |

### Error envelope
```json
{
  "type": "business_rule",            // validation | business_rule | permission | not_found | conflict | server
  "code": "NID_LIMIT_EXCEEDED",
  "message_bn": "এই এনআইডির বিপরীতে সর্বোচ্চ ৫টি ই-রিকশা নিবন্ধন করা যায়।",
  "message_en": "A maximum of 5 e-rickshaws can be registered against this NID.",
  "errors": {"field_name": ["…"]},    // validation only
  "request_id": "…"
}
```
`business_rule` (422) comes from `BusinessRuleError` and may carry a `data` object; `conflict` (409) from `ConflictError`. Both have `code`, `message_bn`, `message_en`.

HTTP: 400 validation, 401 unauthenticated, 403 no permission, 404 not found or out of scope, 409 conflict/state, 422 business rule, 429 throttled.

## 2. Endpoint catalogue

`R` = list/retrieve, `C` = create, `U` = update, `A` = custom action. Permissions per RBAC.md. Phase tag shows when it appears.

### notify (P3.6)
| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/notify/templates/` | R C U | `notification.templates_manage`; validated on save (both languages, only the event's variables, only text/variable/`if`, subject ≤ 120); no delete (switch `is_active` off); audited | P3.6 |
| `/notify/templates/preview/` | POST | `{event_code, channel, lang, subject, body}` → `{ok, subject, body, length, sms_too_long}` or `{ok:false, problems[]}` using sample values | P3.6 |
| `/notify/event-rules/` | R C U | same permission; audience and channels validated; audited | P3.6 |
| `/notify/meta/` | GET | events with their variables, audiences, channels (either notification permission) | P3.6 |
| `/notify/messages/` | R, `{id}/resend/` | `notification.log_view`; filters `event_code`, `channel`, `status`, `recipient`; addresses in full (X2.1); resend refused (422) for IN_APP | P3.6 |
| `/notify/matrix/` | GET | `notification.manage` (super admin, DSCC admin): `{channels, events[{code, module, name_bn/en, has_context}], columns[{audience, label}], cells{"event\|audience": {channels, rule_id}}, templates[], add_options{roles, organisations}}` | W2.2 |
| `/notify/matrix/cell/` | PUT | `{event_code, audience, channels[]}` (empty = off); audience `APPLICANT\|OWNER\|NEW_OWNER\|DRIVERS\|…\|ROLE:<code>\|ORGANISATION:<code>`; a channel switched on gets a text copied from the event's in-app text; `422 NOTIFY_EVENT_UNKNOWN \| NOTIFY_AUDIENCE_UNKNOWN` (internal events have no text); audited | W2.2 |
| `/notify/dev/sms-outbox/` | GET | `notification.log_view`; the last 100 SMS of the mock provider; **404 unless `SMS_PROVIDER=mock`** | W2.2 |
| `/notify/me/devices/` | POST | any signed-in user: `{platform: ANDROID\|IOS\|WEB, token, name?}` → `201 {id}`; the token is kept only as a SHA-256 hash; nothing is sent yet | W2.2 |
| `/notify/me/devices/remove/` | POST | `{platform, token}` → `{removed}` | W2.2 |
| `/notify/me/` | GET, `unread-count/`, `{id}/read/`, `read-all/` | own in-app notifications for any signed-in user; someone else's id is 404 | P3.6 |
| `/notify/sms-messages/` | R | `notification.sms_log_view`; the SMS log: filters `event_code`, `status`, `purpose`, `recipient`, `otp`; the phone **in full** (ADR-X01); a one-time code is shown as `OTP (hidden)`, never as the code; **no write, no resend** (the log is a record, not a control) | X8.2 |
| `/citizen/notifications/` | GET, `{id}/read/` (`all` marks all) | the citizen's own only | P3.6 |

### core / iam
| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/core/csp-headers/` | GET | 204 with `X-CSP-Enforce` / `X-CSP-Report` for nginx `auth_request` (mode: setting `SECURITY_CSP_MODE`), no data | X18 |
| `/core/csp-report/` | POST | a browser's policy violation, logged (origins only), 204 | X18 |
| `/health/live/` | GET | process liveness, no dependency checks (`{"status":"ok"}`) | P0.2 |
| `/health/` | GET | db, redis, s3, keycloak, celery; `ok`/`degraded` → 200, `down` → 503 | P0.2 |
| `/core/files/` | C | multipart `file` + `purpose` → file metadata (staff only); type by magic bytes, size ≤ `FILE_MAX_MB`; writes an audit row | P1.1 |
| `/core/files/{id}/url/` | GET | `{url, expires_at, mime_type, name}` presigned link (5 min, never a public URL); `?inline=1` makes the browser show the file instead of downloading (document viewer, R2.3). Person documents, vehicle photos and application documents: any staff member with `document.view` (every staff role, **any zone**, R-D40) or the uploader (a citizen sees only what they uploaded); 404 otherwise, the same answer as a missing file | P1.1, R2.3 |
| profiles: `documents`, `photo_file` | GET | vehicle/owner/driver profiles now carry `documents[{id, file, name, kind, origin APPLICATION\|PERSON, application_no, status, created_at}]` (not zone-scoped, drafts left out) and every person block `photo_file` + `photo_source` (the PHOTO of the latest issued application, else the person's own photo) | R2.3 |
| `/core/rules/` | GET | one row per rule code: `current` and `next` version, description, JSON `schema`, `version_count` (`page.settings`) | P1.4 |
| `/core/rules/schemas/` | GET | JSON Schema of every rule value (drives the editor) | P1.4 |
| `/core/rules/{code}/history/` | GET | all versions with `status` (PAST / CURRENT / FUTURE) and `editable` | P1.4 |
| `/core/rules/{code}/versions/` | POST | `{value, effective_from, gazette_ref, reason}` (`settings.rules_manage`); `?dry_run=true` returns `{plan}` only; response `{plan, rule}`; 422 `RULE_INVALID`, `REFERENCE_REQUIRED`, `REASON_REQUIRED`, `VERSION_START_EXISTS` (a version already starts that day), `VERSION_PAST_LOCKED` (back-dating needs a super admin) | P1.4 |
| `/core/rules/versions/{id}/` | PATCH DELETE | versions that have not started yet (409-style 422 `VERSION_IN_EFFECT` otherwise); body `{reason, …}`; `?dry_run=true` | P1.4 |
| `/core/calendar/` | GET | `?year=` → `{year, today, weekend_days, exceptions[]}` | P1.4 |
| `/core/calendar/{date}/` | PUT DELETE | set a holiday / special working day (`is_working_day`, `note_bn/en`, `reason`) or go back to the normal week; past dates 422 `CALENDAR_PAST_LOCKED` unless super admin | P1.4 |
| `/core/calendar/import/` | POST | `{file_id, commit, reason}` for a file uploaded with purpose `IMPORT`; `commit=false` returns the per-line report; commit is all-or-nothing (422 `CSV_INVALID` with the report) | P1.4 |
| `/core/calendar/working-days/` | GET | `?from=&n=` → the date `n` working days later | P1.4 |
| `/core/audit-logs/` | R | staff only; filters `entity`, `entity_id`, `action`, `actor` (email contains or UUID), `date_from`, `date_to`; newest first | P1.1 |
| `/core/audit-logs/{id}/` | R | detail with `before`/`after` (personal data in full, a stored `nid_sealed` opened to `nid`; only secrets shown as `<redacted>`), `ip`, `user_agent` | P1.1, X2.1 |
| `/iam/me/` | GET | `{id, email, full_name_bn, full_name_en, user_type, preferred_language, preferred_theme, is_super_admin, permissions: [codes], scopes: {code: [{type, ids}]}, all_scope_codes: [codes]}`. `scopes` lists only narrowed grants (one entry per scope type, ids sorted); codes held for all of DSCC are in `all_scope_codes`. Example: `{"permissions": ["page.dashboard","page.vehicles"], "scopes": {"page.vehicles": [{"type": "OP_ZONE", "ids": ["…"]}]}, "all_scope_codes": ["page.dashboard"]}` | P0.4 / P1.2 |
| `/iam/me/preferences/` | PATCH | `preferred_language` (BN/EN), `preferred_theme` (DSCC/LIGHT/DARK), `ui_style` (`classic`/`nothi`/`poth`, or `""` for the default; refused with 422 `UI_STYLE_NOT_AVAILABLE` when the look is not on offer or switching is off; audited); case-insensitive input; the answer carries the same three | P0.4, X12.1 |
| `/iam/users/` | GET POST | list (staff only; `search`, `role`, `office`, `is_active`; needs `page.users`); create (`user.manage`) with `roles[]` and `password_mode` `temporary` (response carries `temporary_password` once, `Cache-Control: no-store`) or `email_link` | P1.2 |
| `/iam/users/{id}/` | GET PATCH | profile fields and `posting_office_id` (`user.manage`) | P1.2 |
| `/iam/users/{id}/enable/` `/disable/` | POST | `disable` needs a `reason`; disabling revokes Keycloak sessions; 409 `SELF_DISABLE`, `LAST_ADMIN` | P1.2 |
| `/iam/users/{id}/reset-password/` | POST | `{mode: temporary|email_link}` → `{temporary_password}` (once) (`user.reset_password`) | P1.2 |
| `/iam/users/{id}/resend-setup/` | POST | emails the set-password / authenticator setup link → 204 (`user.reset_password`) | P1.2 |
| `/iam/users/{id}/roles/` | GET POST | assignments `{role_id, scope_type, scope_ids, valid_from, valid_to}`; 422 `SCOPE_INVALID`, `VALIDITY_INVALID`; 409 `SUPER_ADMIN_ONLY` | P1.2 |
| `/iam/users/{id}/roles/{assignment_id}/` | PATCH DELETE | `DELETE` ends the assignment (closes its period; history is kept); 409 `LAST_ADMIN`, `SELF_LOCKOUT` | P1.2 |
| `/iam/roles/` | GET POST | list with `user_count` / `permission_count` (`page.roles`); create with optional `copy_from` and `permissions` (`role.manage`) | P1.2 |
| `/iam/roles/{id}/` | GET PATCH DELETE | names, description, rank, `is_active`; delete only custom, never assigned roles (409 `ROLE_IN_USE`, `SYSTEM_ROLE_LOCKED`) | P1.2 |
| `/iam/roles/{id}/permissions/` | GET PUT | PUT replaces the full list `{codes}` and returns `{codes, added, removed}`; `super_admin` is fixed (409) | P1.2 |
| `/iam/permissions/` | GET | the active catalogue (`page.roles`) | P1.2 |
| `/iam/offices/` | GET POST PATCH | `op_zone` / `admin_zone` links (`op_zone_id` / `admin_zone_id` on PATCH); list/retrieve `page.settings` or `page.users` (the user form picks a posting office); write `settings.geo_manage`; zone links come in P1.3 | P1.2 |
| `/iam/login-events/` | GET | filters `user`, `email`, `result`, `date_from`, `date_to` (`audit.view`) | P1.2 |

### geo
| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/geo/op-zones/` | GET PATCH | list (with `ward_count`) / update (`settings.geo_manage`): names, colour (white text ≥ 4.5:1, not a status colour: 422 `COLOUR_LOW_CONTRAST` shows the ratio), quota (needs `quota_approval_ref`), area codes (immutable once used), `zone_number` (1–99, unique; 422 `ZONE_NUMBER_INVALID`). Boundary is derived, never edited. Read adds `zone_number` | P1.3, R1.1 |
| `/geo/op-zones/geojson/` | GET | FeatureCollection; properties `code`, `area_code_bn/en`, `name_bn/en`, `colour_hex`, `is_sample` | P1.3 |
| `/geo/admin-zones/` | GET POST PATCH | list / create / update number, names, `is_active` (`settings.geo_manage`; 409 `CODE_EXISTS` on a duplicate number; audited as `geo.admin_zone`); no boundaries and no GeoJSON yet; sample until DSCC supplies the official list | P1.3 |
| `/geo/wards/` | GET PATCH | filter `zone` (code), `admin_zone`; read adds `assignment_source` (`MAP_JUDGEMENT`, `CONFIRMED`, `MANUAL`) and `boundary_source` may be `DSCC_MAP_TRACED`; PATCH names, `admin_zone_id`, `is_active`, `boundary` (GeoJSON). The operating zone moves only through `assign` | P1.3 |
| `/geo/wards/geojson/` | GET | FeatureCollection; properties `code`, `number`, `name_bn/en`, `colour_hex` (zone colour), `op_zone`, `boundary_source` | P1.3 |
| `/geo/wards/assign/` | POST | `{zone, wards: [ids]}` moves wards in one transaction, recomputes both zone boundaries, audits each ward; needs `settings.geo_manage` for all of DSCC | P1.3 |
| `/geo/routes/`, `/geo/restricted-roads/`, `/geo/slow-areas/` | GET POST PATCH (+ `/geojson/`) | write body takes a GeoJSON geometry or Feature (`geometry`) and optional `make_valid`; errors 422 `GEOMETRY_TYPE`, `GEOMETRY_INVALID`, `GEOMETRY_OUTSIDE_BBOX` (bbox in `data`); slow-area `speed_limit_kmh` defaults to rule `SLOW_AREA_SPEED_KMH`; routes are zone-scoped | P1.3 |
| `/public/zones/` | GET | no login; `code`, `area_code_bn/en`, `name_bn/en`, `colour_name_bn/en`, `colour_hex`; no geometry; cached 5 min | P1.3 |
| `/geo/garages/` | GET | list (scoped by the ward's zone/ward; `?ward=&status=&active=`). **X7.3: no POST** — a garage comes only from a licence (403 `GARAGE_CREATION_RETIRED`). Read `page.garages` or `page.map` | P2.2, X7.3 |
| `/geo/garages/{id}/` | GET PATCH | detail (with `ward_overridden`, `licence_status`); update. Only a pin that really moved re-detects the ward, so a ward chosen by hand stays; the edit form sends `lon`/`lat` only when moved. `photo_file_id` must be the caller's own image upload with purpose `GARAGE_PHOTO` (422 `GARAGE_PHOTO_INVALID`). **X7.3: the licence columns are not writable** (they are the mirror of the licence) | P2.2, X1.2, X7.3 |
| `/geo/garages/{id}/status/` | POST | `{status: PENDING\|APPROVED\|SUSPENDED\|CLOSED, reason}`; suspending or closing needs a reason (`garage.manage`) | P2.2 |
| Garage pickers (`/workflow/wizard/garages/`, `/citizen/garages/approved/`, `/workflow/applications/{id}/garage-options/`) | GET | only APPROVED, active garages with a free place (capacity 0 = no limit) **that hold a live licence** (X7.3: the licence decides — no licence, suspended, cancelled or expired keeps the garage out, even when its mirror column still shows a free day). Each row carries `licence_no` and `licence_valid_to`. The zone/garage step refuses the others (`GARAGE_NOT_USABLE`, `GARAGE_AT_CAPACITY`, `GARAGE_LICENCE_INACTIVE` — neutral for the citizen) and unknown new-garage keys (`GARAGE_FIELD_UNKNOWN`). Staff application detail has `garage {id, garage_no, name_bn, name_en, status}`. Final approval gate `GARAGE_APPROVED`; issuance `ISSUANCE_GARAGE_NOT_APPROVED` | X1.2, X7.3 |
| `/geo/garages/geojson/` | GET | FeatureCollection of Points (`kind`, `garage_no`, `colour_hex`, `has_charging`, `is_sample`, `licence_no`, `licence_valid_to`, `licence_status`, `occupied_count`, `over_capacity`, `free_places`) | P2.2, X7.3 |
| `/geo/charging-points/`, `/geo/parking-areas/` (+ `{id}/`, `{id}/status/`, `geojson/`) | GET POST PATCH | same pattern as garages, with `licence_no`, `licence_valid_to`, `operator_name` — the manual creation and the typed licence columns stay (X7.3's rule names the **garage**) | P2.2 |

### person
| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/person/persons/` | GET POST | list/search (`?q=` name, owner_no, driver_no, mobile or last 4 NID digits; `is_owner`, `is_driver`, `verify_status`, `ward`; **never a full NID**); create `{nid?, name_bn, date_of_birth, gender, …, as_owner, as_driver}` (`nid` is **optional**: without it the person is added with `has_nid: false` and `nid: ""`; a NID that is given is still validated) → 201, 409 `PERSON_EXISTS` with `data{person_id,name_bn}` (the NID is never echoed in an error), 422 `NID_INVALID_FORMAT`, `PERSON_TOO_YOUNG_OWNER/DRIVER`. View `page.owners`/`page.drivers`, create `person.create`. NID (`nid`), mobile, email and address in full (X2.1, ADR-X01) | P2.1 |
| `/person/persons/similar/` | POST | `{name_bn?, date_of_birth?, mobile?}` → up to 5 people with the same name and birth date or the same mobile (NID and mobile in full): a hint for entries without a NID, never a block | P3.x |
| `/person/persons/{id}/` | GET PATCH | detail; update (`person.edit`); adding the first `nid` to a person who has none needs no reason; changing an existing one needs `reason` (422 `NID_CHANGE_REASON_REQUIRED`) and resets verification | P2.1 |
| `/person/persons/lookup/` | POST | `{nid}` → 200 person or 404 `PERSON_NOT_FOUND`; POST so the NID is never in a URL | P2.1 |
| `/person/persons/{id}/verify-nid/` | POST | `person.verify_nid`; mode from `NID_VERIFY_MODE`: `off` → 422 `NID_VERIFY_DISABLED`; `manual` needs a VERIFIED NID_COPY document (422 `NID_COPY_REQUIRED`); `api` uses the adapter (mock) | P2.1 |
| `/person/persons/{id}/profiles/` | POST | `{owner?, driver?}` creates the profile(s) with their numbers (`person.edit`) | P2.1 |
| `/person/persons/{id}/documents/` | GET POST | list (`page.owners`/`page.drivers`); add `{doc_type, file_id}` for a PERSON_DOC file (`person.edit`/`person.create`) | P2.1 |
| `/person/persons/{id}/documents/{doc_id}/verify/` | POST | `{status: VERIFIED\|REJECTED, remarks}` (`person.verify_nid`) | P2.1 |
| `/person/persons/{id}/training/` | GET POST | training records (`person.edit` to add; completing one marks the driver's training COMPLETED) | P2.1 |
| `/person/owners/` | GET | persons with an owner profile (`page.owners`) | P2.1 |
| `/person/owners/{id}/summary/` | GET | `page.owners`. `{person, over_limit_flag, nid_meter{count,limit,mode,level OK\|AT_LIMIT\|OVER}, vehicles[] (in scope), hidden_vehicle_count, garages[], drivers[], is_driver, applications[], totals:null (P4)}`; since W8.2 also `renewals[]{request_no, registration_no, vehicle_id, status, period_start, period_end}` (the `REN-…` years billed to this owner, for vehicles in the caller's scope, no money, newest first, at most 50); vehicles in other zones are only counted. Mounted under `/person/` but implemented in `fleet` (needs vehicles) | P2.4 |
| `/person/drivers/` | GET | persons with a driver profile, incl. blood group, training, card status (`page.drivers`) | P2.1 |
| `/person/drivers/{person_id}/` | PATCH | driver profile fields `blood_group, training_status` (`person.edit`) | P2.1 |
| `/person/drivers/{id}/summary/` | GET | `page.drivers`. `{person, driver_no, blood_group, licence{…,expired}, training_status, trainings[], card{card_no,status,issued_on,history[],can_reissue}, vehicles[] (in scope, with shift and driver_is_owner), hidden_vehicle_count, is_owner, applications[]}` | P2.4 |
| `/person/drivers/{id}/issue-card/` | POST | `{reason?, previous_status?: LOST\|REVOKED}` (`driver.issue_card`) → 201 `{id, card_no, version, issued_on, status, status_reason}`; a re-issue needs `reason` (422 `REASON_REQUIRED`) and keeps the old card as history; 422 `DRIVER_PROFILE_REQUIRED`, `PERSON_TOO_YOUNG_DRIVER`. Audited `ISSUE` | P2.4 |
| `/person/drivers/{id}/card-pdf/` | GET | `page.drivers`; `?version=` for an older card. `{url, expires_at, card_no, version, status}` (5-minute link); 404 `CARD_NOT_FOUND` | P2.4 |
| `/person/persons/{id}/timeline/` | GET | `?before=<iso>&limit=1-50`. `{items[{at, kind, title_bn, title_en, actor{id,name_bn,name_en}\|null, link}], next_before}`, newest first; vehicle-related items only for vehicles in the caller's scope; 422 `TIMELINE_CURSOR_INVALID` | P2.4 |
| `/search/` | GET POST | `GET ?q=` (min 3 characters, 422 `SEARCH_TOO_SHORT`) and `POST {q}` for a full NID (10/13/17 digits, exact hash lookup; GET refuses it with `SEARCH_NID_USE_POST`; since X10.3 **every** `/api/` route refuses a NID in `q` or `search`, and any `nid` query parameter; citizen accounts keep their own `NID_IN_QUERY`). `{persons[], vehicles[], applications[]}`, max 5 each, each group scoped and gated by its page permission, NID in full | P2.4 |

### fleet
| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/fleet/manufacturers/` | GET POST PATCH | list (`page.settings`); create/update (`settings.fleet_masters_manage`), audited `CONFIG_CHANGE` | P2.2 |
| `/fleet/manufacturers/` (R3.1) | | manufacturers carry `code`, `phone`, `email`, `contact_person` (licence fields stay in the payload, hidden in the UI); 422 `MANUFACTURER_CODE_TAKEN` | R3.1 |
| `/fleet/portal/me/` | GET | **Manufacturer portal (W4.1)**: the signed-in manufacturer, its licence (`licence_valid`) and `seats` (`page.manufacturer`; 403 for anyone whose organisation is not a manufacturer's) | W4.1 |
| `/fleet/portal/models/` | GET | own models (`page.manufacturer`). A new model is applied for under `/manufacturing/portal/applications/` (X5.3 removed the POST) | W4.1, X5.3 |
| `/fleet/portal/chassis/` | GET POST | own chassis, paginated, `?approval_status=&batch=&q=`; each row has `missing[]` (what blocks a submit). POST adds a DRAFT `{chassis_no, motor_no, model, manufacture_year, colour, body_type, length_mm, width_mm, height_mm, controller_no, speed_limiter_kmh, horn_db, speedometer_fitted, battery{…}}`; the seats come from the model; 422 `MANUFACTURER_LICENCE_INVALID`, `CHASSIS_MODEL_UNKNOWN`, `CHASSIS_SEATS_MISMATCH`, `CHASSIS_RATING_TOO_HIGH`; 409 `CHASSIS_DUPLICATE` | W4.1 |
| `/fleet/portal/chassis/{id}/` | GET PATCH DELETE | another manufacturer's record is 404; PATCH while DRAFT or RETURNED (422 `CHASSIS_NOT_EDITABLE`), DELETE only a DRAFT | W4.1 |
| `/fleet/portal/chassis/{id}/photos/` | POST | `{view, file}` (FRONT, BACK, LEFT, RIGHT, CHASSIS_PLATE) | W4.1 |
| `/fleet/portal/chassis/submit/` | POST | `{chassis:[ids]}` or `{batch}`: all or nothing; 422 `CHASSIS_INCOMPLETE` / `CHASSIS_PHOTOS_REQUIRED` (`data.problems` by chassis number), `SUBMIT_NOTHING`, `MANUFACTURER_LICENCE_INVALID`; answers `{submitted}` | W4.1 |
| `/fleet/portal/batches/`, `/{id}/` | GET | own batches with `counts` by approval status | W4.1 |
| `/fleet/portal/batches/import/` | POST | multipart `{file (.xlsx/.csv ≤ 5 MB, ≤ 5000 rows), images (.zip ≤ 200 MB, names `<chassis_no>_<view>.jpg`), dry_run=true (default)}`. Returns `{rows, create, images, errors[{row, problems[]}], unmatched_images[], batch_id}`; applying with errors answers 422 `CHASSIS_IMPORT_ERRORS` (`data.report`) and saves nothing | W4.1 |
| `/fleet/chassis-review/?stage=verify\|approve&batch=` | GET | rows waiting at the step (`chassis.verify` for verify, `chassis.approve` for approve; page `page.chassis_review`), up to 300, with photos | W4.2 |
| `/fleet/portal/chassis/` (X5.4 additions) | POST PATCH | POST needs `model`, `motor_no`, `controller_no`, `speedometer_no`, `battery.serial_no` and `plate_photo` (own `VEHICLE_PHOTO` file); 422 `CHASSIS_MODEL_REQUIRED`, `CHASSIS_COMPONENTS_REQUIRED` (`data.missing`), `CHASSIS_NO_MODEL_LICENCE`, `CHASSIS_QUOTA_FULL`. PATCH cannot blank a part number. Rows carry `speedometer_no`, `frozen`, `sales[]`. The import needs the `speedometer_serial` column and `<chassis_no>_plate.jpg` | X5.4 |
| `/fleet/chassis-policy/` | GET | X16: `{protections:{KEY:bool}, allow_unknown, off:[{key,bn,en}]}`; needs `chassis.view`, `chassis.manage` or `settings.dscc.chassis` (not the manufacturer portal; `GET /fleet/portal/me/` carries one boolean, `components_required`) | X16 |
| `/fleet/chassis-policy/turn-all-off/` | POST | X16: `{reason}` (required); every protection off in one transaction (a version and an audit row per switch, one summary row); answers the state plus `changed[]`; `settings.dscc.chassis` | X16 |
| `/citizen/chassis-policy/` | GET | X16: `{sale_code_required, manual_allowed}` only; nothing else of the policy reaches a citizen | X16 |
| `/core/settings/{key}/versions/` (chassis keys) | POST | X16: the nine `CHASSIS_PROTECT_*` / `CHASSIS_ALLOW_UNKNOWN` booleans; each version row also carries `changed_by_name_bn/en`; registry entries carry `protection` and `depends_on` | X16 |
| `/workflow/drafts/{id}/steps/vehicle/` (X16) | PUT | `{mode:'new', manual:{chassis_no, motor_no, manufacturer_name_text, model_name_text, body_colour, manufacture_year, passenger_capacity}}` only while `CHASSIS_ALLOW_UNKNOWN`; warning flag `CHASSIS_NOT_IN_MASTER`; 422 `CHASSIS_MASTER_REQUIRED` while off, `CHASSIS_EXISTS_PICK` (staff) or `CITIZEN_NEUTRAL_REFUSAL` (citizen) for an existing number. `GET /workflow/wizard/chassis/` answers `manual_allowed` | X16 |
| `/reports/chassis-not-in-system/` (report 18) | GET | X16: applications flagged `CHASSIS_NOT_IN_MASTER`: chassis, motor, typed maker and model, decision; `report.operations` or `page.applications` | X16 |
| `/fleet/portal/chassis/{id}/sale/` | POST | `manufacturer.sales`. `{method: CODE\|NID, dealer_name, sold_on, invoice_no, buyer_nid?}` → `{chassis, sale_code, file_name, invoice_pdf (base64)}`, `Cache-Control: no-store`; the code is never returned again. 422 `CHASSIS_SALE_NOT_ALLOWED`, `CHASSIS_SALE_FIELDS`, `CHASSIS_FROZEN` | X5.4 |
| `/fleet/portal/chassis/{id}/sale-code/` | POST | `manufacturer.sales`: a new code and invoice for the current sale; the old code stops. 422 `CHASSIS_NO_SALE`, `CHASSIS_SALE_NO_CODE` (a sale by NID) | X5.4 |
| `/fleet/portal/chassis/{id}/sale-invoice/` | GET | the current sale invoice PDF without the code | X5.4 |
| `/fleet/chassis/{id}/unfreeze/` | POST | `chassis.unfreeze`, `{reason}` (422 `CHASSIS_UNFREEZE_REASON_REQUIRED`, `CHASSIS_NOT_FROZEN`). Chassis rows carry `speedometer_no`, `frozen`, `frozen_at`, `freeze_reason`, `sales[]` (never a code); `?status=FROZEN` filters | X5.4 |
| `/compliance/inspections/{id}/verification/` (X5.4) | PUT | also `{serial_matches: {motor\|controller\|battery\|speedometer: bool}}`; the inspection shows `serial_checks[]`; completing a would-be pass with one unanswered is 422 `INSPECTION_SERIALS_REQUIRED` | X5.4 |
| `/fleet/portal/me/` | GET | the manufacturer, licence, `licence_valid`, `licence_days_left` (the portal warns at 30 days), allowed `seats` | W4.1 |
| `/fleet/chassis-review/batches/?stage=` | GET | batches with rows waiting: `batch_no`, manufacturer, `waiting` | W4.2 |
| `/fleet/chassis-review/verify/` | POST | `chassis.verify`. `{decision: VERIFIED\|RETURNED\|REJECTED, chassis[] or batch, note}`; a return or rejection needs `note` (400 `REVIEW_NOTE_REQUIRED`); named rows must all be SUBMITTED (`REVIEW_WRONG_STATE`), a batch takes its SUBMITTED rows (`REVIEW_NOTHING` if none) | W4.2 |
| `/fleet/chassis-review/decide/` | POST | `chassis.approve`. `{approve: bool, chassis[] or batch, note}` on VERIFIED rows; disapproving needs `note` and rejects for good | W4.2 |
| `/fleet/portal/template/` | GET | Excel template with this manufacturer's limits | W4.1 |
| `/fleet/manufacturers/` | GET POST PATCH | X18: `create_admin: true` on create (needs `email`; `contact_person` names the account) also creates the company's first administrator, who sets a password and the authenticator from a link sent to that e-mail (no password is returned; 422 `MANUFACTURER_ADMIN_EMAIL_REQUIRED`, 409 `USER_EMAIL_EXISTS`, and nothing is made then). W4.1: create needs `licence_no` and `licence_valid_to` and takes `seats` (default 2 and 4); PATCH takes `seats`; `status: ACTIVE` needs a valid licence date (422 `MANUFACTURER_LICENCE_INVALID`) | W4.1 |
| `/fleet/chassis/` | GET POST | **Chassis master** (R3.1). List (`chassis.view`, paginated): `?q=` matches chassis or motor number (normalised, so `ab 12` finds `AB12`), model, manufacturer name or code; `?manufacturer=&status=&year=`. Create (`chassis.manage`) `{manufacturer, chassis_no, motor_no, model, manufacture_year, colour, seat_capacity (2 or 4, required), body_type, length_mm, width_mm, height_mm, remarks, battery{type, capacity_ah, voltage_v, brand, serial_no, purchase_date, weight_kg, count}}`; 409 `CHASSIS_DUPLICATE` (`data.field` chassis/motor), 422 `CHASSIS_VEHICLE_EXISTS` (the number is already a vehicle) | R3.1 |
| `/fleet/chassis/{id}/` | GET PATCH DELETE | detail with battery and current photos, `locked` flag. PATCH (`chassis.manage`): a RESERVED or USED record accepts `remarks` only (422 `CHASSIS_LOCKED`). DELETE only while AVAILABLE (422 `CHASSIS_DELETE_BLOCKED`); anything else is blocked instead | R3.1 |
| `/fleet/chassis/{id}/block/`, `/unblock/` | POST | `{reason}` required (422 `CHASSIS_BLOCK_REASON_REQUIRED`); AVAILABLE ⇄ BLOCKED only (422 `CHASSIS_BAD_TRANSITION`) | R3.1 |
| `/fleet/chassis/{id}/photos/` | POST | `{view, file}` for a `VEHICLE_PHOTO` file; the previous photo of the view stays as history; locked records refuse | R3.1 |
| `/fleet/chassis/template/` | GET | Excel template (`chassis.view`) | R3.1 |
| `/fleet/chassis/import/` | POST | multipart `{file (.xlsx/.csv, ≤ 5 MB, ≤ 5000 rows), dry_run=true (default), create_missing=false}` (`chassis.import`). Returns `{rows, create, errors[{row, problems[]}], new_manufacturers[], batch_id}`; applying with errors answers 422 `CHASSIS_IMPORT_ERRORS` and saves nothing | R3.1 |
| `/fleet/chassis/batches/`, `/fleet/chassis/batches/{id}/rollback/` | GET, POST | last 50 batches; rollback (`chassis.import`) deletes the batch while every row is still AVAILABLE (422 `CHASSIS_ROLLBACK_BLOCKED`, `CHASSIS_BATCH_DONE`) | R3.1 |
| `/fleet/vehicles/{id}/batteries/` | GET | battery history, newest first, `is_current` marks the open row (`page.vehicles`, zone scoped) | R3.1 |
| `/fleet/vehicles/{id}/replace-battery/` | POST | `{reason, installed_on?, type, capacity_ah, voltage_v, brand, serial_no, purchase_date, weight_kg, count}` (`vehicle.manage`, zone scoped); closes the current set, fits the new one, updates the vehicle's battery summary, audited; 422 `BATTERY_REASON_REQUIRED`, `BATTERY_DATE_INVALID` | R3.1 |
| `/fleet/models/` | GET POST | `?manufacturer=&status=`; create `{manufacturer, model_name, passenger_capacity: 2\|4, buet_ref, approved_on}` (422 `MODEL_EXISTS`, `CAPACITY_INVALID`) | P2.2 |
| `/fleet/models/{id}/withdraw/` | POST | `{reason}`; vehicles already using the model keep it | P2.2 |
| `/fleet/vehicles/` | GET POST | list (`?q=` chassis/motor/owner name, `status`, `capacity`, `zone`; scoped, see RBAC.md); create `{owner_person, chassis_no, motor_no, model?, passenger_capacity?, op_zone?, …}` → DRAFT vehicle + open ownership period + owner profile; 409 `VEHICLE_DUPLICATE` (`data{field, vehicle_id, status}`), 422 `SERIAL_REQUIRED`, `CAPACITY_INVALID`, `MODEL_WITHDRAWN`. Read `page.vehicles`, write `vehicle.manage` | P2.2 |
| `/fleet/vehicles/{id}/` | GET PATCH | detail (owner with `nid` in full, current garage with `owner_is_vehicle_owner`, current drivers per shift, current photos); update (chassis/motor only while DRAFT and with `reason`: 422 `VEHICLE_EDIT_LOCKED`, `REASON_REQUIRED`) | P2.2 |
| `/fleet/vehicles/check-duplicates/` | GET | `?chassis_no=&motor_no=&exclude=` → `{duplicates:[{field, vehicle_id, status, owner_name_bn/en, owner_nid}]}` (any status; the NID in full, X2.1) | P2.2 |
| `/fleet/vehicles/{id}/photos/` | GET POST | all photos incl. history; set the current photo `{view: FRONT\|BACK\|LEFT\|RIGHT\|CHASSIS_NO\|MOTOR_NO, file_id}` for a `VEHICLE_PHOTO` file (the old one stays, `is_current=false`) | P2.2 |
| `/fleet/vehicles/{id}/profile/` | GET | 360° payload (frozen keys): `{vehicle, registration:null (P3.4), fitness:null (P3.3), dues:null (P4), owner, garage{…, owner_is_vehicle_owner, location{lon,lat}}, drivers[per shift, driver_is_owner], photos[], applications[], eligibility{status:"NOT_REGISTERED", reasons:[]}}`; 404 outside the caller's scope; NID, mobile and address in full (X2.1) | P2.4 |
| `/fleet/vehicles/{id}/timeline/` | GET | as the person timeline; ownership, garage, driver, photo, application events | P2.4 |
| `/fleet/vehicles/{id}/assign-driver/`, `/end-assignment/` | POST | `{driver_person, shift: DAY\|NIGHT\|FULL, start?}` → 422 `ASSIGNMENT_VEHICLE_SHIFT_TAKEN`, `ASSIGNMENT_DRIVER_SHIFT_TAKEN`, `ASSIGNMENT_FULL_CONFLICT_VEHICLE`, `ASSIGNMENT_FULL_CONFLICT_DRIVER`, `DRIVER_PROFILE_REQUIRED`, `PERSON_TOO_YOUNG_DRIVER`; end `{assignment, reason}` (404 `ASSIGNMENT_NOT_FOUND`, 422 `ASSIGNMENT_NOT_ACTIVE`) | P2.2 |
| `/fleet/vehicles/{id}/assign-garage/` | POST | `{garage, primary=true, start?}`; a new primary closes the old one; 422 `GARAGE_NOT_USABLE` (closed/suspended), `GARAGE_NOT_FOUND`, `VEHICLE_CLOSED`, **`GARAGE_LICENCE_INACTIVE`** (X7.3: a vehicle may only be linked to a garage that holds a live licence; the licence is read on **today**, so a backdated link still needs a garage licensed now) | P2.2, X7.3 |
| `/fleet/registrations/` | R | `page.vehicles`, scoped by the vehicle's zone (404 outside). Filters `zone` (code), `status`, `eligible=true\|false`, `vehicle`, `application`, `search` (plate bn/en, registration no., chassis). Row: numbers, dates, `zone`, `owner_name`, `eligible`, `status_word`, `reasons[]`, `documents{plate,plate_sheet,blue_book}`; `qr_svg` and `qr_url` only for `registration.print_plate` | P3.4 |
| `/fleet/registrations/{id}/plate-pdf/` | GET | `registration.print_plate`: 5-minute link to the latest printed plate (404 until one is printed), audited `EXPORT` | P3.4, R5.2 |
| `/fleet/registrations/{id}/print-status/` | GET | `registration.print_plate`: `can_print`, `reasons` (`PLATE_NOT_ACTIVE`, `PLATE_UNPAID_INVOICES`, `PLATE_FEE_REQUIRED`), unpaid invoices, open fee invoice, `can_create_fee_invoice`, last print | R5.2 |
| `/fleet/registrations/{id}/print-fee-invoice/` | POST | `registration.print_plate`: invoice for the next print (`PLATE_PRINT` fee + VAT); 422 `PLATE_FEE_INVOICE_OPEN` | R5.2 |
| `/fleet/registrations/{id}/print-plate/` | POST | `registration.print_plate`: makes the plate after the checks, uses one paid invoice, writes `fleet_document_print`, returns the link (201); 422 with the reason code otherwise | R5.2 |
| `/fleet/plate-settings/` (+ `preview/`) | GET PUT POST | plate colour, size, label, dates (GET `page.settings`; PUT `settings.plate_manage`, audited; `preview/` returns a sample PDF as base64, saves nothing); 422 `PLATE_SETTING_INVALID` | R5.2 |
| `/fleet/registrations/{id}/card-pdf/` | GET | `registration.print_card`: link to the latest printed card (404 before the first), audited `EXPORT` | R5.3 |
| `/fleet/registrations/{id}/card-status/` `card-fee-invoice/` `print-card/` | GET POST POST | same gate as the plate with `CARD_PRINT`; reasons `CARD_NOT_ACTIVE`, `CARD_UNPAID_INVOICES`, `CARD_FEE_REQUIRED`; print also fails with `CARD_NO_PHOTO`, `CARD_PHOTO_UNREADABLE`, `CARD_NO_OWNER`, `CARD_NO_SIGNATORY` (422) | R5.3 |
| `/fleet/registrations/{id}/card-owner-photo/` | POST | `registration.print_card`: `{file_id}` (a `PERSON_DOC` upload) becomes the owner's verified PHOTO document; audited; 422 `CARD_NO_OWNER`, `DOCUMENT_NOT_FOUND`, `DOCUMENT_NOT_IMAGE` (`card-status/` also returns `has_photo`) | X17 |
| `/fleet/registrations/{id}/card-reprint-defect/` | POST | `card.reprint_defect` (super admin): `{reason}`; re-prints the current cycle's card with no invoice, `fleet_document_print.reprint_of` links the old print; returns the link (201); 422 `CARD_REPRINT_REASON`, `CARD_REPRINT_NOTHING`, `CARD_NO_PHOTO`, `CARD_PHOTO_UNREADABLE` | X17 |
| `/fleet/card-settings/` (+ `preview/`) | GET PUT POST | card colour, size (A6 / CR80), dates, crop marks and the rules text `CARD_RULES_BN` (sanitised; `rules_is_draft`, `rules_fit`); GET `page.settings`, PUT `settings.card_manage`, audited; `preview/` returns a sample two-page PDF as base64 | R5.3 |
| `/citizen/vehicles/{id}/card/` | GET | the owner's latest printed card (404 before one exists) | R5.3 |
| `/fleet/registrations/{id}/blue-book-pdf/` | GET | `registration.issue_documents`: 5-minute link, audited | P3.4 |
| `/fleet/registrations/{id}/regenerate/` | POST | `registration.issue_documents`: re-make plate, sheet, Blue Book and the certificate PDF from stored data | P3.4 |
| `/fleet/registrations/{id}/reissue-qr/` | POST | `{reason}`: revokes the live token, issues a new one, regenerates documents | P3.4 |
| `/workflow/applications/{id}/retry-issuance/` | POST | `registration.issue_documents`: issue an APPROVED application again (idempotent) | P3.4 |
| `/citizen/vehicles/` | GET | now includes `registration` (plate, status word, valid until, QR image, `has_blue_book`, `has_plate`); `/citizen/vehicles/{id}/blue-book/` and `/plate/` return a 5-minute link for the citizen's own vehicle (404 otherwise), audited | P3.4 |
| `/fleet/registrations/{id}/suspend/` `/reinstate/` | POST | `{reason}`; both need `registration.suspend`, scoped by it. A suspension sent with `case_id` (X1.3) needs `registration.suspend_for_case` instead, and the case must be an open one about this vehicle. Suspend: ACTIVE only (422 `REGISTRATION_NOT_ACTIVE`). Reinstate: SUSPENDED only (`REGISTRATION_NOT_SUSPENDED`), not past the economic life (`REGISTRATION_LIFE_ENDED`). The owner and the zone's CROs and verification officers are notified. Cancelling is the `CANCEL` request on `/requests/` | W8.2 |
| `/fleet/registrations/{id}/history/` | GET | every status change, oldest first: `from_status`, `to_status`, `reason`, `at`, `actor_name` (blank for the system); `page.vehicles` | W8.2 |

### finance and dues (P4.1)
| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/finance/invoices/` | R C | `page.revenue`, scoped to vehicles in the user's scope (scope ALL also sees manual invoices); filters `status` (`OPEN` = UNPAID and PARTIAL, X2.3), `kind`, `registration`, `application=<id>` (every stage of one application, X2.3), `payer`, `overdue=1`, `search` (X2.3: invoice no., application no., payer name in Bangla or English, or payer mobile in any written form or 7+ digits of it; a term with the length of a NID (10, 13 or 17 digits, so a bare `8801…` too) is refused with 422 `SEARCH_NID_USE_POST`); POST needs `invoice.create` (`{payer_person_id, registration_id?, lines:[{code,quantity}], due_date?, note}`, fees must be active) | P4.1 |
| `/core/city/` | GET | X2.5, public (no sign-in): `{code, name_bn, name_en, short_bn, short_en, address_bn, address_en, website, hotline, logo_url, map:{lat,lng,zoom}}` from the `city` settings; `logo_url` is `null` for the bundled logo; cacheable (60 s) | X2.5 |
| `/core/city/logo/` | GET | X2.5, public: the uploaded logo or the bundled one (`image/png`, `image/jpeg` or `image/webp`), cacheable (1 h; the link carries the file id) | X2.5 |
| `/finance/invoices/search/` | POST | X2.3: `page.revenue`, `{nid, status?: "OPEN"}` → up to 25 invoices (a plain array, newest first), scoped like the list. The number is in the body, matched by its keyed hash against the payer's and the applicant's NID; a 13-digit `8801…` is tried as a mobile number too, and a mobile (`01…`, `+8801…`) matches the payer's mobile. 422 `NID_INVALID_FORMAT` for anything that is neither | X2.3 |
| `/finance/invoices/{id}/cancel/` | POST | `invoice.cancel`, `{reason}`, only UNPAID | P4.1 |
| `/finance/invoices/{id}/pdf/` | GET | `{url, expires_at}`, audited export | P4.1 |
| `/finance/invoices/{id}/pay/` | POST | `payment.record_counter`: staff start an online payment `{channel}` for an invoice in scope; `Idempotency-Key` honoured; 422 `INVOICE_ALREADY_PAID`, `PAYMENT_CHANNEL_UNAVAILABLE` | P4.2 |
| `/finance/payments/` `{id}/` | R | `page.revenue` (scoped like invoices); filters `channel`, `status`, `invoice`, `zone`, `from`, `to`, `search`, `awaiting_verification=1`; `raw` (provider payloads, secrets stripped) only with `reconciliation.manage` | P4.2 |
| `/finance/payments/counter/` | POST | `payment.record_counter`: `{invoice_id, amount, reference?}` exact balance, SUCCESS + receipt | P4.2 |
| `/finance/payments/bank-deposit/` | POST | `payment.record_counter` and the payee's recording permission (below): slip details, PENDING | P4.2 |
| `/finance/payments/pay-order/` | POST | `payment.record_counter` + `payment.record_dscc` (DSCC fees) or `payment.record_police` (treasury fees); `{invoice_id, order_no, bank_name, bank_branch, order_date, amount, scan_file_id?}` → SUCCESS at once with a receipt; `403 PAYEE_OPERATOR_REQUIRED`, `422 PAY_ORDER_INCOMPLETE \| PAY_ORDER_DUPLICATE \| PAYMENT_AMOUNT_MISMATCH`, `404` for an invoice the user may not see | W3.1 |
| `/finance/refunds/` | GET | `page.revenue`: `?status=`; the refunds of the invoices the user may see (the Police organisation: the treasury's only) | W3.2 |
| `/finance/refunds/request/` | POST | `payment.record_counter` + the payee's permission: `{payment_id, amount?, reason}` (whole remainder when `amount` is absent); VAT and Tax in proportion; `422 REFUND_AMOUNT_INVALID \| REFUND_NOT_ALLOWED \| REFUND_DISABLED_TREASURY` | W3.2 |
| `/finance/refunds/{id}/decide/` | POST | `finance.refund_decide`: `{approve, note?}`; not the person who asked (`REFUND_SAME_PERSON`); a denial needs a note | W3.2 |
| `/finance/refunds/{id}/payout/` | POST | `reconciliation.manage`: `{method, reference}`; not the decider or the requester while `REFUND_REQUIRES_TWO_PEOPLE` is on; a refund of the whole paid amount makes the invoice REFUNDED | W3.2 |
| `/finance/reconciliations/` | GET, POST | `reconciliation.manage`: batches; POST `{channel, statement_date, csv}` imports a statement (columns txn_id, amount, date, reference) and matches it → `201` with counts per status (`OTHER_PAYEE`: a payment of a payee the officer does not work for, nothing to resolve); paged; `422 STATEMENT_INVALID` | W3.2 |
| `/finance/reconciliations/{id}/` | GET | batch with its lines | W3.2 |
| `/finance/reconciliations/lines/{id}/resolve/` | POST | `reconciliation.manage`: `{action: link\|explain, payment_id?, note}`; the batch becomes RECONCILED when nothing is left | W3.2 |
| `/finance/counter-days/` | GET | `payment.record_counter`: `?scope=mine` today's own day with totals by payee and channel; otherwise (`reconciliation.manage`) `?status=CLOSED` the days to verify | W3.2 |
| `/finance/counter-days/close/` | POST | `{cash_counted, note?}`; a difference needs a note; afterwards no cash or pay order is taken from that operator that day (`COUNTER_DAY_CLOSED`) | W3.2 |
| `/finance/counter-days/{id}/verify/` | POST | `reconciliation.manage`, never the operator | W3.2 |
| `/finance/channels/` | GET | `page.revenue`: `{channels[{code, name_bn/en, kind, logo, mode: CHECKOUT\|COUNTER\|PAY_ORDER, sort_order}]}` — the payment-page buttons in order (online ones only when a gateway is available) | W3.1 |
| `/finance/payees/` | GET | `page.revenue`: `{payees[{code, name_bn/en, bin, may_record}]}` — which payees the user may record payments for | W3.1 |
| (all invoice endpoints) | | every invoice carries `payee {code, name_bn, name_en}`; the counter-cash endpoint also needs the payee's recording permission; users of the Police organisation see only the treasury's invoices and payments | W3.1 |
| `/finance/payments/{id}/verify/` | POST | needs `payment.record_counter` **and** `reconciliation.manage`: `{approve, reason?}` | P4.2 |
| `/finance/payments/{id}/requery/` | POST | ask the provider again | P4.2 |
| `/finance/payments/{id}/reverse/` | POST | `payment.reverse`: `{reason}` | P4.2 |
| `/finance/receipts/{id}/pdf/` | GET | `page.revenue`: 5-minute link, audited; the body carries `url` (the PDF) **and** `verify_url` (the public page the receipt's QR opens — ADR-X73, ADR-X75) | P4.2 |
| `/finance/callbacks/{channel}/` | POST | public, no CSRF, throttled (`payment_callback` 120/min), optional IP allow-list; verified by the gateway then confirmed by `query()` | P4.2 |
| `/finance/return/{channel}/` | GET | public: the browser's return; confirms, then redirects to the page the payer started from (own host only) | P4.2 |
| `/finance/mock-gateway/checkout/{payment_no}/` | GET POST | mock hosted checkout (`PAYMENT_MODE=mock` only) | P4.2 |
| `/enforcement/cases/options/` | GET | X4.1 (`violation.record`): active offences with today's fines, the divisions the officer may file for, wards with their division | X4.1 |
| `/enforcement/cases/search/` | POST | X4.1: `{q, by_nid}` in the body (a NID is never in a URL; GET is 405): vehicles, driving licences, drivers inside the officer's area | X4.1 |
| `/enforcement/cases/preview/` | POST | X4.1: `{subject_type, subject_id, driver_profile_id?, offence_codes?}` → payer (in full), informed owner, assigned drivers, fines and the total; 403 outside the officer's area; writes nothing | X4.1 |
| `/enforcement/cases/file/` | POST | X4.1: one case per `offence_codes` entry, all or none; `driver_profile_id`, `occurred_at`, `place`, `ward_id`, `notes`, `evidence_file_ids`, `confirm_duplicate`; `Idempotency-Key`. X11: a case of the same offence and offender within `ENF_DUPLICATE_WINDOW_MINUTES` answers 409 `CASE_POSSIBLE_DUPLICATE` with `data.case_nos`; send it again with `confirm_duplicate: true` to file it anyway. `POST /enforcement/cases/` still files one and takes the same fields (`notes`; the old name `resolution_note` is still read) | X4.1 |
| `/enforcement/accidents/` `{id}/` | GET POST | X4.2: read with `accident.record`, `accident.manage` or `case.view` (scoped); record with `accident.record`: `vehicles[{vehicle_id\|description, driver_profile_id}]`, `people[{person_id\|driver_profile_id\|name, role, injury}]`, `file_ids`; `Idempotency-Key`. Also `options/`, `search/` (POST), `vehicle-info/` (POST) | X4.2 |
| `/enforcement/accidents/{id}/status/` `attach-files/` | POST | X4.2: `{status, note}` (`accident.manage`; only the next status of the chain, else 409); `{file_ids}` while open | X4.2 |
| `/enforcement/history/?vehicle=\|person=\|licence=` | GET | X4.2: exactly one of them: cases, accidents, counts and unpaid total, as far as the reader may read them | X4.2 |
| `/citizen/cases/` | GET | X4.1: the citizen's own cases (payer, vehicle owner or identified driver); invoice and receipts only for the payer | X4.1 |
| `/citizen/pay/channels/` | GET | enabled online channels, bank deposit, mock flag | P4.2 |
| `/citizen/invoices/{id}/pay/` | POST | own invoice, `{channel}` → payment + `redirect_url`; `Idempotency-Key` | P4.2 |
| `/citizen/invoices/{id}/bank-deposit/` | POST | own invoice, slip details | P4.2 |
| `/citizen/payments/` `{payment_no}/` `{payment_no}/receipt/` | GET | own payments; the status call confirms an open payment with the provider | P4.2 |
| `/public/receipts/{token}/` | GET | summary (number, date, amount, channel, state, `payer_name_bn`/`payer_name_en` in full, ADR-X12); never a NID, mobile or address | P4.2, X2.1 |
| `/finance/invoices/{id}/mock-pay/` | POST | `payment.record_counter`, or `inspection.record` for a fitness fee; 404 unless `PAYMENT_MODE=mock`; 422 `INVOICE_ALREADY_PAID` | P4.1 |
| `/compliance/dues/` | GET | `page.revenue`; `tab=overdue|due_soon|all`, `zone`, `ward`, `capacity`, `search`, `due_in`; `export=csv` (audited); `dues/summary/` has the tiles. Lives under compliance (cycles are its data) rather than `/finance/dues/` | P4.1 |
| `/compliance/annual-cycles/` | R, `{id}/waive/` | list needs `page.vehicles`; waive needs `cycle.waive` and `{reason}` | P4.1 |
| `/citizen/invoices/`, `{id}/pdf/`, `{id}/mock-pay/`, `/citizen/dues/` | GET/POST | the citizen's own (payer) only, 404 otherwise; paying an application invoice also submits the application | P4.1 |

The inspection representation now has `fee` (invoice id/no, status, total, `blocks_completion`); the citizen application `form_fee` shows the application invoice total and `invoice_id`.

### reports (P5.1)
All need `page.dashboard` and are scoped to the caller (zone officer: their zone; ALL scope: totals = sum of zones). Common filters: `op_zone` and `ward` (repeat or comma-separated), `capacity` (2/4), `period` (`today`, `7d`, `30d`, `month`, `fy` (1 Jul to 30 Jun), `custom` with `from`/`to`). **Revenue gate (P5.2):** without `page.revenue` or `report.revenue` the answers carry `revenue: null`, Q11 is `{value: null, detail: {hidden: true}}` and `trends?metric=revenue` is 403. `kpis` also returns `windows` (observed hours, active days). Answers are cached 60 s per scope and cleared by registration, application, `invoice.paid` and `scan.recorded` events.
| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/reports/kpis/` | GET | stock numbers (registered, eligible, not_eligible, overdue, fitness_expired, suspended, owners_over_limit, arrears), observed/active/`tracked: null`, out_of_zone, applications (submitted/approved/rejected in the period, in_review, sla_breached), interim revenue | P5.1 |
| `/reports/questions/` | GET | `{asof, filters, answers: {Q1…Q13: {value, unit, detail, definition_bn, definition_en, source}}}`; Q13 returns observed / active / tracked separately, each labelled; Q10 `penalised`: registrations with a case in the period; Q11 `interim: true` | P5.1 |
| `/reports/map-summary/` | GET | per zone `{registered, eligible, observed, active, quota, colour_hex}` and per ward counts | P5.1 |
| `/reports/trends/` | GET | `metric=revenue|registrations|applications|scans`, `group=day|month`; history from `rpt_kpi_daily`, today live | P5.1 |
| `/reports/activity/` | GET | recent alerts and events in the caller's scope, newest first: out-of-zone / revoked / restricted-road scans, NID-limit flags, SLA breaches, issuance failures, renewals overdue, issued registrations, and payments (only with revenue access); `before` = last id seen, `limit` ≤ 50; each row `{id, at, code, severity, title_bn, title_en, link}`; events about things that no longer exist are skipped; events with no resolvable zone are visible only to scope ALL | P5.2 |
| `/reports/pipeline/` | GET | applications submitted in the period and how far they got: submitted, documents_verified (reviewer step approved), inspected (inspector), countersigned (traffic), issued; follows the default approval policy | P5.2 |
| `/reports/zone/{code}/` | GET | `page.zone_dashboard`, scoped (404 outside scope): zone info, its KPIs, ward table (registered, eligible, observed, garages) and top garages by vehicles | P5.2 |
| `/reports/drilldown/{kpi}/` | GET | kpi: registered, eligible, not_eligible (`reason=registration|fitness|dues|status`), observed, overdue, fitness_expired, suspended, owners_over_limit, out_of_zone, in_review, sla_breached, revenue; paginated; needs the page permission of the list it opens (`page.vehicles`, `page.owners`, `page.applications`, `page.revenue`); same filters and counts as `kpis` | P5.1 |

### Reports builder and fixed reports (W11.1)
Dataset access is permission-specific and every result is additionally limited by the caller's organisation and effective zone, ward, or police-division scope. Available datasets are `APPLICATIONS`, `PAYMENTS`, `INVOICES_DUES`, `FITNESS`, `BOOKINGS`, `VEHICLES`, `OWNERS`, `DRIVERS`, `CHASSIS`, `MODEL_LICENCES`, `CASES`, and `ACCIDENTS`. `GET /reports/datasets/` returns only datasets the caller may use, with their whitelisted bilingual columns. Saved definitions are visible to their creator or shared users in the same organisation; only the creator may edit, delete, or change sharing.

**The X5.5 reports and the NID columns (X5.5, ADR-X46).** `/reports/fixed/manufacturer-production/` and `/reports/fixed/chassis-registrations/` need `report.operations` or `page.manufacturer`, but the permission alone is not enough: their rows carry the owner's and the buyer's NID in full, so they are readable by the **DSCC** (every manufacturer) and by the **manufacturer** (its own rows) only. A caller outside those two organisations — a Police user holding `report.operations`, for instance — gets 200 and no rows. The `MODEL_LICENCES` dataset follows the same rule, and the `CHASSIS` dataset's X5.5 columns (`owner_nid`, `buyer_nid`) are empty for everyone else, while its four earlier columns stay readable for whoever could read them before.

**The two statuses of a production row (X5.5, ADR-X46).** A production row carries two statuses that are not the same thing: `licence_status` (the MODEL licence's own status) and `model_status` (the approved model's status: `PENDING`, `APPROVED`, `REJECTED`, `WITHDRAWN`). A model may be withdrawn while its licence is still active, so each has its own filter — `status` and `model_status` — on the `MODEL_LICENCES` dataset.

| Endpoint | Methods | Notes |
| --- | --- | --- |
| `/reports/datasets/` | GET | Dataset catalogue filtered by the caller's dataset permissions |
| `/reports/saved/` | GET, POST | List definitions or create `{name_bn, name_en, dataset, columns?, filters?, period?}`; column/filter/period values are validated |
| `/reports/saved/{id}/` | GET, PATCH, DELETE | Read accessible definition; only its creator may update or delete |
| `/reports/saved/{id}/run/` | POST | Returns `{dataset, columns, rows, totals, truncated}` using the current caller's permissions and scope; at most 1,000 rows are returned, the totals count every row. No period means all dates (`all`). A filter the dataset cannot apply (`status` on `PAYMENTS` and `OWNERS`) is refused: 400 on save, 422 `REPORT_FILTER_UNSUPPORTED` on run; a bad id or date is 422 `REPORT_FILTER_INVALID` |
| `/reports/saved/{id}/share/` | POST | Creator toggles sharing with users of the same organisation |
| `/reports/exports/` | POST | `{definition_id, format: XLSX\|CSV\|PDF}` queues an asynchronous export; requires `report.export` |
| `/reports/exports/{id}/` | GET | Requester's export: `status` `PENDING\|READY\|FAILED\|EXPIRED`, `error` (a message code) with `error_bn`/`error_en`, `expires_at` (`EXPORT_KEPT_HOURS` after it is ready, 24 by default). An export holds at most 20,000 rows (`REPORT_TOO_LARGE`) |
| `/reports/exports/{id}/download/` | GET | Requester-only 5-minute download URL once READY and before expiry (422 `REPORT_EXPORT_EXPIRED` after it); audited as `EXPORT`. A daily job removes the files of expired exports; the rows stay |
| `/reports/fixed/revenue-by-payee/` | GET | `page.revenue` or `report.revenue`; returns gross, refunded, and net revenue by payee/channel with totals |
| `/reports/fixed/manufacturer-production/` | GET | `report.operations` or `page.manufacturer`, and the caller must be of the DSCC or of a manufacturer organisation; one row per (manufacturer, model) with the model's own status, the MODEL licence's quota (total, used, remaining) and the chassis counts (created, approved, sold, registered, frozen); a model without a licence appears with an empty quota (X5.5, ADR-X46) |
| `/reports/fixed/chassis-registrations/` | GET | the same audience as the production report; one row per chassis with the model, the manufacturer, the current sale (date, buyer NID in full), the registration number, the owner (name and NID in full), the zone and the ward (X5.5, ADR-X46) |
| `/reports/fixed/reports/` | GET | The **catalogue of the seventeen pre-built reports** (the last four are the smart-plate reports of X13.5: `tag-chips`, `tag-plates`, `tag-alarms`, `tag-readers`) — only the ones the caller may run: `{reports: [{key, number, title_bn, title_en, description_bn, description_en, permissions, filters, columns, export_formats}]}` (X8.1, ADR-X62) |
| `/reports/fixed/reports/tag-chips/`, `tag-plates/`, `tag-alarms/`, `tag-readers/` | GET | X13.5 (ADR-X115): chips against the model quota per manufacturer and model (`report.operations`, `tags.view` or `page.manufacturer`; a manufacturer sees its own), plates bound and old plates per zone, mismatches, alarms and blocked tags per day and zone (a clone or tamper alarm is placed through the tag's plate or chassis), and reader activity with watch events (`tags.manage_readers` or `page.watch`). Rows carry UIDs, registration numbers and counts only, never a key, a MAC, a NID or a reader credential |
| `/reports/fixed/reports/{key}/` | GET | Runs one pre-built report. The **seven common filters** are accepted in the query string: `period` (`today`, `7d`, `30d`, `month`, `fy`, `custom`) with `from` and `to`, `op_zone` and `ward` (the zone's and the ward's **id**, not the code), `module` (one of the ten module codes) and `status`. A bad period, a bad id or an unknown module is 400. Returns `{key, title_bn, title_en, columns, rows, totals, filters}` — the **echo** of the filters used, so the screen shows what the numbers are for (X8.1, ADR-X62) |
| `/reports/fixed/reports/{key}/export/` | POST | `{format: XLSX\|CSV\|PDF, filters?}` queues an export of the pre-built report; needs `report.export` **and** the report's own permission (a report with money in it needs the revenue permission too). The file is built from the same rows the screen showed. An export with no rows is refused (`EMPTY_EXPORT`); past 20,000 rows is `REPORT_TOO_LARGE` (X8.1, ADR-X62) |

### compliance
| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/compliance/checklists/` | R C | list/retrieve (`page.fitness` or `inspection.record`); POST a new version (`settings.rules_manage`): closes the old one, applies to new inspections only. `/checklists/centres/` lists active centres | P3.3 |
| `/compliance/inspections/` | R C | zone-scoped by the vehicle; filters `vehicle`, `application`, `kind`, `result`, `open=1`. POST `{vehicle, kind, application_id?, centre?}` (`inspection.record`; 404 outside scope; 409 `INSPECTION_ALREADY_OPEN`). Detail has `items[]` (checklist merged with recorded results, `limit` in force) | P3.3 |
| `/compliance/inspections/{id}/context/` | GET | W6.2: application, booking, `comparison.rows[]` (manufacturer vs applicant, `match` true/false/null), documents, `nid{has_nid, nid (in full), verify_status, check}`, `violations{available,items}`, ticks and notes (`page.fitness`, zone/division scoped) | W6.2 |
| `/compliance/inspections/{id}/verification/` | PUT | W6.2: `{verification:{documents,nid,chassis}, notes}` while open (`inspection.record`); audited; unknown keys 422 | W6.2 |
| `/compliance/checklists/` | POST | W6.2: new version `{version, effective_from, approved_ref, items[]}` (`settings.police.fitness`) | W6.2 |
| `/citizen/applications/{id}/form4/` | GET | W6.2: 5-minute link to the valid Form-4 when `CITIZEN_CAN_SEE_FORM4`; else 404; audited | W6.2 |
| `/compliance/inspections/{id}/results/` | PUT | `{results:[{item, passed, measured_value, remarks, photo_file}]}` while open | P3.3 |
| `/compliance/inspections/{id}/complete/` | POST | computes PASS/FAIL (422 `INSPECTION_INCOMPLETE` lists missing items; 422 `INSPECTION_VERIFICATION_REQUIRED` for an application's inspection without the three ticks); PASS → certificate, FAIL → defect notice | P3.3 |
| `/compliance/inspections/{id}/reinspect/` | POST | needs an earlier FAIL or refusal (422 `REINSPECTION_NOT_NEEDED`) . With re-inspection off (the default) the answer is 422 `REINSPECTION_NOT_ALLOWED`; the inspection read says the same ahead of time in `reinspection_block{code, message_bn, message_en}` (null when a re-inspection may start or is not needed) | P3.3 |
| `/compliance/inspections/{id}/defect-notice/` | GET | 5-minute PDF link | P3.3 |
| `/compliance/certificates/` | R | filters `status`, `vehicle`, `application` | P3.3 |
| `/compliance/certificates/{id}/countersign/` `/refuse/` `/revoke/` | POST | `fitness.countersign`; refuse and revoke need `{reason}`; 422 `CERT_NOT_PENDING` / `CERT_NOT_REVOCABLE` | P3.3 |
| `/compliance/certificates/{id}/pdf/` | GET | 5-minute PDF link | P3.3 |
| `/workflow/approval-tasks/{id}/countersign/` | POST | `fitness.countersign`: countersigns the application's pending certificate and approves the task in one transaction (422 `FITNESS_NOT_PENDING`); the task detail also carries `fitness{inspection, certificate, can_record, can_countersign}` | P3.3 |
| `/citizen/applications/{id}/inspection/` | GET | the owner's outcome: result, failed items with measured value and limit, certificate state; `/inspection/defect-notice/` returns a PDF link (404 for another citizen's application) | P3.3 |
| `/compliance/annual-cycles/` | R | `?status=OVERDUE` | P4.1 |
| `/compliance/annual-cycles/{id}/waive/` | A | | P4.1 |

### workflow
| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/workflow/drafts/` | GET POST | counter drafts (P2.3, W5.2): `?mine=true` lists the caller's drafts and bought forms; create `{type: NEW\|REGULARISE, basic: {name_bn, name_en, mobile, email}}` → DRAFT with the form-fee invoice and **no number yet** (`application.create_counter`; others' drafts need `application.edit_draft` in scope; 422 `FORM_BASIC_*`). The response carries `steps` (`saved`, `valid`, `errors`, `warnings` per step) and `valid`; encrypted NIDs are never returned | P2.3 |
| `/iam/act-as/citizens/?q=`, `/iam/act-as/manufacturers/` | GET | ADR-W-025: who the super admin can act as (super admin only, 403 otherwise; at most 20 citizens). Send the chosen id as header `X-Act-As-Citizen` on `/citizen/…` or `X-Act-As-Manufacturer` on `/fleet/portal/…`; a manufacturer portal call without it answers 422 `ACT_AS_MANUFACTURER_REQUIRED`; the header does nothing for anyone else | W-025 |
| `/workflow/applications/{id}/form1/`, `/citizen/applications/{id}/form1/` | GET | W5.3: a 5-minute link to the Form-1 PDF (Schedule I, Bangla) of a submitted application; made on request when missing; audited as a document read; 404 before submit; officers need the application detail permissions, citizens their own application. Step errors `BANGLA_ONLY` (a Bangla field holds Latin letters), `DOCUMENT_TOO_SMALL`, `DOCUMENT_NOT_IMAGE`; warning flag `DOCUMENT_BLURRY` | W5.3 |
| `/workflow/drafts/{id}/sell/` | POST | W5.2: the counter takes the form fee: `{method: COUNTER, receipt_no}` or `{method: PAY_ORDER, pay_order: {order_no, bank_name, bank_branch, order_date, scan_file_id?}}`; needs `payment.record_counter` and an operator of the payee (`payment.record_dscc`); issues the number, state FORM_BOUGHT. 422 `RECEIPT_REQUIRED`, `PAY_ORDER_DUPLICATE`, `FORM_FEE_NOT_DUE`; 403 `PAYEE_OPERATOR_REQUIRED` | W5.2 |
| `/workflow/drafts/{id}/basic/` | PUT | change the basic details of a draft or a bought form | W5.2 |
| `/workflow/drafts/legacy/` | POST | W5.2: `{type, basic, remark}` marks a paper form sold before the system: number issued, flag `FORM_FEE_OUTSIDE_SYSTEM`, no invoice or payment; `form.mark_legacy_paid`; 422 `LEGACY_REMARK_REQUIRED` | W5.2 |
| `/reports/forms-outside-system/` | GET | W5.2: paginated paper forms marked paid (application number, buyer, mobile, remark, who and when); `report.operations` or `form.mark_legacy_paid`, scoped; DSCC users only | W5.2 |
| `/workflow/drafts/{id}/` | GET | one draft (404 once submitted or withdrawn) | P2.3 |
| `/workflow/drafts/{id}/steps/{step}/` | PUT | `step` ∈ `owner, vehicle, zone_garage, drivers, documents, declaration`; body is the step's data; **always stores** the normalised data and answers `{step, data, valid, errors[], warnings[], flags[], draft}` (errors: `{code, field, message_bn, message_en}`; warnings: `{flag, message_bn, message_en}`). A new person's NID may be sent in plain once; it is stored encrypted only. 422 `STEP_UNKNOWN`, `APPLICATION_NOT_DRAFT` | P2.3 |
| `/workflow/drafts/{id}/submit/` | POST | one transaction creating/reusing owner, vehicle, garage, drivers, assignments and documents, setting `sla_due_on` (30 working days) and state SUBMITTED; 422 `STEP_INVALID` with `data.steps{step: [errors]}`; a failing sub-step adds `data.step`; full rollback on any failure | P2.3 |
| `/workflow/drafts/{id}/withdraw/` | POST | `{reason}` → WITHDRAWN (draft kept as history) | P2.3 |
| `/workflow/applications/` | GET | submitted applications, scoped (zone scope; the creator always sees their own): `?q=` (number, owner name, chassis/motor), `state`, `type`, `zone`, `flags=A,B`, `date_from`, `date_to`; read `page.applications` / `application.view` | P2.3 |
| `/workflow/applications/{id}/` | GET | read-only detail (Schedule I data in full: a sealed NID is opened to `nid`, the hash and blob are never sent; documents, flags) | P2.3 |
| `/workflow/wizard/zones/` `/garages/` `/models/` `/wards/` `/vehicles/?chassis_no=` | GET | lookups for the counter wizard, gated by `application.create_counter` only (zone colour/quota/usage, usable garages, approved models, ward outlines, vehicles by chassis with the owner's name and NID) | P2.3 |
| `/workflow/applications/{id}/ (online)` | C U | superseded by `/citizen/applications/` (same services, channel ONLINE) | P3.1 |
| `/workflow/applications/{id}/timeline/` | GET | events (`CREATED`, `SUBMITTED`, …) | P2.3 |
| `/workflow/approval-tasks/` | GET | `page.approvals`. `?view=mine\|unclaimed\|all` (`all` needs `approval.view_all`), `state`, `sla=GREEN\|AMBER\|RED`, `zone` (code), `type`, `q`. Paginated; zone-scoped (a task outside the zone is a 404). Row: `{id, application{…}, step{step_no,name,role_code,gates,is_final,allow_reject}, status, assignee_user, claimed_by, claimed_until, claimed_by_me, due_on, sla_state, paused, can_act}` | P3.2 |
| `/workflow/approval-tasks/counts/` | GET | `{mine, unclaimed, overdue}` for the sidebar badge | P3.2 |
| `/workflow/approval-tasks/{id}/` | GET | the row plus `gate_failures[{gate,message_bn,message_en}]` (shown before the click), `open_clarification`, `escalations[]`, `can_escalate`, `can_reassign` | P3.2 |
| `/workflow/approval-tasks/{id}/claim/` `/release/` | POST | `approval.act`; claim locks for 2 h (409 `TASK_CLAIMED_BY_OTHER`) | P3.2 |
| `/workflow/approval-tasks/{id}/approve/` | POST | `{comment?}` (`approval.act`); 422 `GATE_FAILED` with `data.gates`, 422 `STEP_ALREADY_APPROVED_BY_YOU` (MIN_N) | P3.2 |
| `/workflow/approval-tasks/{id}/reject/` | POST | `{reason_bn, reason_en}` (each at least `REJECT_REASON_MIN_CHARS` characters, 20 by default; the task answers `reject_min_chars`), else 422 `REJECT_REASON_REQUIRED`; final step or a step with `allow_reject`, else 422 `REJECT_NOT_ALLOWED` | P3.2 |
| `/workflow/approval-tasks/{id}/return/` | POST | `{reason}` → application RETURNED; work restarts at this step after resubmission | P3.2 |
| `/workflow/approval-tasks/{id}/clarify/` | POST | `{question}`; pauses the task's SLA (422 `CLARIFICATION_OPEN` if one is waiting) | P3.2 |
| `/workflow/approval-tasks/{id}/escalation-targets/` `/escalate/` | GET POST | `approval.escalate`; targets hold a strictly higher-ranked role covering the zone and `approval.act`; escalate `{to_user_id, reason}` closes the task (ESCALATED) and opens one for the target | P3.2 |
| `/workflow/approval-tasks/{id}/reassign-targets/` `/reassign/` | GET POST | `approval.reassign`; `{to_user_id}` must hold the step's role in the zone | P3.2 |
| `/workflow/applications/{id}/workflow/` | GET | steps with their tasks, clarifications, restart step (also for `page.approvals` holders; detail, timeline and documents open to them zone-scoped) | P3.2 |
| `/workflow/applications/{id}/documents/{doc}/verify/` | POST | `{status: VERIFIED\|REJECTED, remarks?}`; needs an open task you may act on | P3.2 |
| `/workflow/applications/{id}/verify-nid/` `/verify-link/` | POST | `person.verify_nid` / `approval.act` with an open task; `verify-link` sets `iam_user.person_link_verified` | P3.2 |
| `/workflow/applications/{id}/clarifications/{cid}/answer/` `/resubmit/` `/documents/` | POST | counter side (`application.create_counter`): answer `{answer, file_ids}`, resubmit `{note}`, add a document to a RETURNED application | P3.2 |
| `/citizen/applications/{id}/clarifications/{cid}/answer/` `/resubmit/` `/documents/` | POST | citizen side; files must be the citizen's own; the detail shows `open_clarifications`, `return_reason`, `can_resubmit`, `form4_available` (the Form-4 download may be offered) | P3.2 |
| `/workflow/policies/` | GET POST | `page.settings` / `settings.policies_manage`; POST `{application_type, op_zone?, name_bn/en, is_active, steps[{step_no,name_bn/en,role,mode,min_approvals,sla_working_days,gates,allow_reject}]}`; creating an active policy deactivates the old one (version +1); 422 `POLICY_INVALID` with `data.issues` | P3.2 |
| `/workflow/policies/{id}/` `/activate/` `/deactivate/` | GET PUT POST | edit in place (running applications keep their snapshot); policies are never deleted | P3.2 |
| `/workflow/policies/validate/` `/roles/` | POST GET | problems in a proposed chain without saving; roles and gate names for the editor | P3.2 |
| `/workflow/appeals/` | R | `appeal.decide`, scoped by the application's zone; `?status=pending\|decided`. Row: appeal, application, both rejection reasons, grounds, deadline, who rejected, `decision`, `can_decide` (permission **and** rank), `has_letter` | P3.5 |
| `/workflow/appeals/{id}/decide/` | POST | `{decision: UPHELD\|OVERTURNED, note}`; 422 `APPEAL_RANK_TOO_LOW` / `APPEAL_NOT_ALLOWED`, 409 `APPEAL_DECIDED` | P3.5 |
| `/workflow/appeals/{id}/letter/` | GET | 5-minute link to the decision letter PDF | P3.5 |
| `/workflow/applications/{id}/appeal/` | POST | counter files an appeal for the applicant (`application.create_counter`): `{grounds, file_ids[]}`; 409 `APPEAL_EXISTS`, 422 `APPEAL_WINDOW_CLOSED` / `APPEAL_NOT_REJECTED` | P3.5 |
| `/workflow/applications/{id}/rejection-letter/` | GET | 5-minute PDF link (404 until the letter is made); `/regenerate-rejection-letter/` POST (`registration.reject`); the detail also returns `rejection_notice_due_on`, `rejection_letter_issued_at`, `appeal_deadline` | P3.5 |
| `/fleet/registrations/{id}/requests/` | POST | `{type: TRANSFER\|DUPLICATE_PLATE\|DUPLICATE_BLUE_BOOK\|CANCEL, reason, gd_number?, new_owner_id\|new_owner_nid, consent_file_id, nid_copy_file_id?, fee_receipt_no?}`; permission by type (`registration.transfer`, `registration.cancel`, `registration.issue_documents`); 422 `REQUEST_OPEN_EXISTS`, `NID_LIMIT_EXCEEDED`, `TRANSFER_CONSENT_REQUIRED` … Scoped by the permission of the type (404 outside it). | P3.5 |
| `/fleet/registrations/{id}/service-requests/` | POST | W8.1: `{type: OWNER_CHANGE\|VEHICLE_CHANGE\|DRIVER_CHANGE, payload:{type-specific fields}, files:{document_key: file_id}}` (each file the caller's own `APPLICATION_DOC` upload); `application.create_counter`; raises the service-fee invoice (`OWNER_CHANGE`/`VEHICLE_CHANGE`/`DRIVER_CHANGE`, default 500 + VAT) and starts the payment → DSCC `officer` task flow (the reviewer until X10.1); paying opens the task, approving applies the change (owner name/address — never NID — battery history, driver assignment) and ends at `COLLECTED`; 422 `REQUEST_TYPE_INVALID`, `REGISTRATION_NOT_LIVE`, `REQUEST_OPEN_EXISTS`, `OWNERSHIP_NOT_FOUND`, `FILE_NOT_FOUND`, `REQUEST_DOCUMENT_UNKNOWN`, `OWNER_CHANGE_INVALID_VALUE`, `OWNER_CHANGE_BANGLA_ONLY`, `VEHICLE_CHANGE_INVALID_BATTERY`, `DRIVER_CHANGE_NOT_ASSIGNED`, `PERSON_TOO_YOUNG_DRIVER`, `ASSIGNMENT_*` (checked before the fee is charged). New request numbers start `OWC-` (owner data), `VEH-`, `DRC-` (driver change); fitness renewal `FTR-`. An unpaid request is listed under applications (not drafts) and is withdrawn through `/workflow/drafts/{id}/withdraw/`. Owner-data payload: `name_bn`, `name_en`, `permanent_address`, `present_area`, `present_area_other_text`, `present_ward`, `present_address_line`. Ownership transfer is the `TRANSFER` type on `/requests/`: since W8.1 it is charged the `TRANSFER` fee (default 500 + VAT) and needs only DSCC verification (signed consent verified first) A change of `name_bn`/`name_en` needs `files.name_proof` (422 `OWNER_CHANGE_NAME_PROOF_REQUIRED`). A `TRANSFER` is started on `/requests/`, not here. | W8.1 |
| `/workflow/applications/{id}/` (service fields) | GET | W8.1: `service_request.rows[] {key, before, after}` for `OWNER_CHANGE`, `VEHICLE_CHANGE`, `DRIVER_CHANGE` and `TRANSFER` (else null); the old values are those at the time of the request. For a citizen a driver being added is shown by the full NID they typed, not the name, until the change is approved (X2.1, ADR-X12) | W8.1 |
| `/citizen/vehicles/{id}/service-requests/` | POST | W8.1: the owner's own request (404 for anyone else's vehicle): `{type: OWNER_CHANGE\|VEHICLE_CHANGE\|DRIVER_CHANGE, payload, files}`. A new driver is `payload.driver_nid` (a `driver_person_id` is ignored for `ADD`; every refusal about the driver is the same neutral 422 `CITIZEN_NEUTRAL_REFUSAL`, X1.1); the NID is not stored on the request. 10 vehicle requests an hour per account (also `/requests/`) The same name proof rule applies (upload through `/citizen/files/`). On `/citizen/vehicles/{id}/requests/` a transfer that names a buyer who is unknown, too young or over the NID limit gets one neutral 422 `TRANSFER_NEW_OWNER_REFUSED` without data, and the 201 answer always has `flags: []`. | W8.1 |
| `/citizen/vehicles/{id}/drivers/` | GET | W8.1: the current drivers of one's own vehicle: `person_id`, names, `shift` | W8.1 |
| `/fleet/registrations/{id}/` `previous_numbers` | GET | W8.1: plate numbers carried before a ward change: `plate_no_bn`, `plate_no_en`, `until` | W8.1 |
| `/workflow/wizard/chassis/?q=&application=` | GET | the officer's vehicle step chassis search (R3.2; `application.create_counter`; throttled 60 a minute per user). Needs 4+ characters of a chassis or motor number (normalised); returns `{results[{id, chassis_no, motor_no, manufacturer_name_bn/en, model, manufacture_year, colour, passenger_capacity (seats − 1), status, selectable, reason, sold, buyer…}], fields_editable}` where `reason` is `CHASSIS_RESERVED`, `CHASSIS_USED`, `CHASSIS_BLOCKED` or `CHASSIS_SEATS_UNSUPPORTED` (X2.2: the officer also sees whether it is sold and to whom); at most 10 rows | R3.2, X2.2 |
| `/citizen/chassis/` | POST | X2.2 (ADR-X25): `{chassis_no, sale_code}` in the body (never in a URL; GET is 405). A right number with its sale code, or a chassis whose recorded buyer is the signed-in citizen's NID, answers `{found: true, manufacturer, model, claim_token}`; every other case (unknown, wrong code, not sold, registered, blocked, not approved) is the same 200 `{found: false, message_bn, message_en}` (rule 19). 10 tries a minute per user and per address (`CHASSIS_LOOKUP_RATE`), every try counts. The vehicle step accepts only a picked chassis with a valid `claim_token` | X2.2 |
| `/fleet/chassis/settings/` | GET PATCH | `{fields_editable}`: master setting `CHASSIS_FIELDS_EDITABLE` (read: `chassis.view`; change: `chassis.manage`, audited as CONFIG_CHANGE) | R3.2 |
| vehicle step data | | `vehicle` step `{mode: "new", chassis_master_id, vehicle{controller_no, insurance_policy_no; plus body_colour, manufacture_year, passenger_capacity (2/4), battery_*, model only while the setting is on}, photos}`: the numbers and every master-filled field are copied server-side, anything typed for them is ignored; errors `CHASSIS_NOT_FOUND`, `CHASSIS_NOT_AVAILABLE`, `CHASSIS_SEATS_UNSUPPORTED`; since X2.2 a vehicle block without a picked `chassis_master_id` is refused (`CHASSIS_MASTER_REQUIRED` at the counter, the neutral refusal online); the manual entry is gone. Submit reserves the chassis under a row lock (422 `CHASSIS_NOT_AVAILABLE` rolls the whole submission back) | R3.2 |
| `/workflow/approval-tasks/{id}/approve/` | POST | R3.2: also `{chassis_decision{add_to_master, manufacturer?, reason?}}`, required at the final step when the vehicle's chassis was typed by hand (422 `CHASSIS_DECISION_REQUIRED`, `CHASSIS_DECISION_REASON_REQUIRED`); Yes creates a USED chassis record for the vehicle, No records the reason on the application. Task and application details carry `chassis_review{source, in_master, not_in_master, edits[], decision, decision_reason, needs_decision, manufacturers[]}` (staff only; the citizen detail has none) | R3.2 |
| `/person/persons/{id}/nid-check/` | POST | **Verify NID** (R3.3, `person.nid_verify`): compares the person's NID, names and date of birth with the NID service and records the check; answers `{result: VERIFIED\|PARTIAL\|NOT_FOUND\|BLOCKED, matched[], mismatched[{field, submitted, on_record}], checked_at, provider, id, person_id}` (the differing values are returned once, never stored); 422 `NID_SERVICE_UNAVAILABLE` (nothing stored), `NID_CHECK_DISABLED`, `NID_NOT_SET`. VERIFIED also fills the "NID checked" mark (`nid_verify_status = API_VERIFIED`) unless a manual one exists. Advisory: it blocks nothing | R3.3 |
| `/person/persons/{id}/nid-checks/` | GET | the last 5 checks, newest first: result, matched and differing **field names**, who and when | R3.3 |
| `/workflow/applications/{id}/nid-check/` | POST | the same check for the applicant of an application (`person.nid_verify`); the application detail carries the latest as `nid_check` (staff only) | R3.3 |
| `/workflow/wizard/nid-check/` | POST | the counter's person step, before the person exists: `{nid, name_bn?, name_en?, father_name?, mother_name?, date_of_birth?}`, stores nothing (`person.nid_verify`; 30 a minute per user) | R3.3 |
| `/workflow/approval-tasks/{id}/approve/` | POST | now also `{limit_acknowledged}`: required (with a comment) at the final step when the owner is over the limit under WARN (422 `NID_LIMIT_ACK_REQUIRED`); the task detail has `limits{nid{count,limit,mode,exceeds,breakdown,ack_required}, quota{used,quota,full}, acknowledged}` | P3.5 |
| `/person/owners/?over_limit=true` | GET | owners flagged by the nightly scan | P3.5 |

### finance
| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/finance/fee-types/` | GET | one row per fee code: `current`, `next`, `pending`, amounts as strings with 2 decimals (`page.settings`) | P1.4 |
| `/finance/fee-types/{code}/versions/` | GET POST | history; change `{amount, effective_from, gazette_ref, reason, is_active?}` (`settings.fees_manage`), `?dry_run=true`; 422 `FEE_AMOUNT_INVALID` | P1.4 |
| `/finance/fee-types/versions/{id}/` | PATCH DELETE | versions that have not started yet | P1.4 |
| `/finance/fees/quote/` | GET | `?code=&capacity=&on=` → `{code, amount, fee_type_id, gazette_ref, on, vat, tax, total, vat_rate, show_tax}` (R4.1: amount is the fee before VAT, `total` is what an invoice would say); 422 `FEE_NOT_CONFIGURED` (unknown, inactive or not in effect), `FEE_CAPACITY_INVALID` | P1.4 |
| `/finance/fee-types/{code}/versions/` (R4.1) | POST | also `vat_applicable?`, `tax_applicable?` (kept from the current version when omitted); the fee version payload carries both flags; new codes `PLATE_PRINT`, `CARD_PRINT`, `OWNER_INFO_CHANGE` | R4.1 |
| `/finance/quote/` | POST | `{lines: [{code, quantity}], on?}` → `{on, base, vat, tax, total, show_tax, vat_rate, tax_mode, tax_value, labels…, lines[{code, quantity, unit_amount, base, vat, tax, total}]}`: priced exactly like an invoice (`page.settings`, `page.revenue` or `invoice.create`); 422 `FEE_NOT_CONFIGURED`, `TAX_NOT_CONFIGURED` | R4.1 |
| `/finance/tax/` | GET POST | VAT and Tax versions: `{current, versions[]}` (`page.settings`); change `{vat_rate, tax_mode PERCENT\|FIXED, tax_value, vat_label_bn/en, tax_label_bn/en, show_tax_when_zero, effective_from, gazette_ref, reason}` (`finance.tax_manage`), `?dry_run=true`; 422 `TAX_VALUE_INVALID`; back-dating only for super admins | R4.1 |
| `/finance/tax/versions/{id}/` | DELETE | a version that has not started yet `{reason}` (`finance.tax_manage`) | R4.1 |
| `/finance/tax/preview/` | POST | the settings calculator `{amount, quantity, vat_rate, tax_mode, tax_value, vat_applicable, tax_applicable}` → `{base, vat, tax, total}`, nothing saved (`page.settings`) | R4.1 |
| `/fleet/number-format/` | GET PUT | the registration number format and card label (GET `page.settings`; PUT `settings.number_format_manage`, audited); 400 `NUMBER_FORMAT_INVALID` | R5.1 |
| `/fleet/number-format/preview/` | POST | `{…format, zone_letter_bn/en, zone_number, ward, serial}` → `{bn, en, serial_limit, today_bn, today_gregorian_bn}`; saves nothing | R5.1 |
| application vehicle step | | a picked chassis adds `chassis_info` (manufacturer, model, numbers, year, colour, seats, passengers, body type, size, battery) to the vehicle block | R5.1 |
| `/finance/mushak/` | GET | the Mushak-6.3 register, zone-scoped (`finance.mushak_view`); filters `date_from`, `date_to`, `fee`, `zone`, `status`, `search`; the invoice payload gains `mushak_serial` | R4.2 |
| `/finance/mushak/export/` | GET | `?as=csv` (default) or `xlsx`, same filters, audited (`finance.mushak_view`) | R4.2 |
| `/finance/mushak/{id}/pdf/` | GET | short-lived link to the PDF, remade first when the BIN changed (`finance.mushak_view`) | R4.2 |
| `/finance/mushak/{id}/regenerate/` | POST | remake the PDF, same serial and amounts (`finance.mushak_cancel`, scoped by that permission's zones) | R4.2 |
| `/finance/mushak/{id}/cancel/` | POST | `{reason}` (`finance.mushak_cancel`); 422 `MUSHAK_ALREADY_CANCELLED`, `REASON_REQUIRED` | R4.2 |
| `/finance/vat-summary/` | GET | `?date_from&date_to&group=month\|fy` → documents, base, vat, tax, total, refund_vat (VAT of refunds paid out in the period, X1.4), net_vat, cancelled, periods[], by_fee[] (`finance.mushak_view`) | R4.2 |
| `/finance/mushak-settings/` | GET PUT | BIN and supplier name/address (GET `finance.mushak_view` or `finance.tax_manage`; PUT `finance.tax_manage`); 422 `BIN_INVALID` | R4.2 |
| `/citizen/invoices/{id}/mushak/` | GET | link to the Mushak-6.3 of the citizen's own paid invoice (404 when none or cancelled) | R4.2 |
| invoices (R4.1) | | the invoice payload gains `vat_total`, `tax_total`, `show_tax`, and each line `vat_rate`, `vat_amount`, `tax_mode`, `tax_rate`, `tax_amount`, labels; `subtotal` is the fees before VAT and Tax; citizen `form_fee` gains `breakdown{base, vat, tax, total, show_tax, vat_rate, labels}` | R4.1 |
| `/finance/invoices/` | R C | | P4.1 |
| `/finance/invoices/{id}/pay/` | A | `{channel}` → redirect URL or counter form | P4.2 |
| `/finance/payments/` | R | | P4.2 |
| `/finance/payments/counter/` | C | slip upload | P4.2 |
| `/finance/callbacks/{channel}/` | POST | public, signature-verified, idempotent | P4.2 |
| `/finance/receipts/{id}/pdf/` | GET | | P4.2 |
| `/finance/reconciliations/` | R C | CSV upload | P4.3 |

### ops
The planned `/ops/` endpoints (scans, violations, complaints) were never built; enforcement has `/enforcement/…` (see the generated list).

### reports / notify / assistant
| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/reports/kpis/` | GET | `?op_zone=&ward=&period=` | P5.1 |
| `/reports/questions/` | GET | Q1–Q13 answers | P5.1 |
| `/reports/drilldown/{kpi}/` | GET | filtered list | P5.2 |
| `/reports/map-summary/` | GET | per-zone badges (`label_point`), per-ward counts, `windows` (observed hours, active days) | P5.1/P5.3 |
| `/reports/map/heat/` | GET | `?window=observed\|24h\|active&bbox=&zoom=` → `{cells: [[lat, lon, weight 0..1]]}` grid cells | P5.3 |
| `/reports/map/scans/` | GET | `?window=&bbox=` newest 500 scan points (plate, result, out_of_zone, age); no person data | P5.3 |
| `/reports/map/locate/` | GET | `?plate=` (bn or en) → zone + primary garage point; 404 outside scope | P5.3 |
| `/geo/garages/{id}/vehicles/` | GET | vehicles of a garage within the caller's scope (`page.garages` or `page.map`) | P5.3 |
| `/geo/{op-zones,wards,routes,restricted-roads,slow-areas,garages,…}/geojson/` | GET | optional `?bbox=minLon,minLat,maxLon,maxLat&zoom=` limits and simplifies (cached per scope) | P5.3 |
| `/reports/saved/…`, `/reports/exports/…` | | the report builder (W11.1) — the caller's own saved definitions; there is no schedule endpoint | W11.1 |
| `/reports/fixed/reports/…` | GET, POST | the **catalogue of the thirteen pre-built reports**, their run and their export (X8.1) — see the reports table above | X8.1 |
| `/notify/templates/`, `/notify/event-rules/`, `/notify/messages/` | R C U | | P3.6 |
| `/assistant/citizen/message/` | POST | body `{message ≤ 300 chars, lang?: bn\|en}` → `{text, quick_replies[], links[{label, path}], intent, confidence, lang}` and nothing else; a link path is a route of the citizen app, or `/pages/…` for a page of the public homepage (the fallback's contact link is `/pages/contact.html`). A visitor: public answers only (a question about their own records gets a sign-in hint). A citizen: also their own next steps, status, dues, cases, vehicles, licences, expiry and appointments. A staff token: 403. Anything that points at a record which is not the caller's own is answered with `intent: "refused"` and one fixed sentence. | X10.5, X14 |
| `/assistant/officer/message/` | POST | same body and reply. Staff with `assistant.use` only (401 without a token, 403 for a citizen or without the permission). Looks up a person (NID, mobile, owner or driver number, name), a vehicle (registration, plate, chassis), an application or a licence, plus open tasks and today's counts, each with the matching page's permission and scope; every lookup is audited (`assistant.lookup`). | X14 |
| `/public/homepage/` | GET | **public, no token.** `?lang=bn\|en&preview=<token>` → `{version, lang, preview, site{name, short, hotline, address, hours, logo, hero}, menu{top[], footer[]}, pages[{slug, kind, title, summary, colour, icon, apply_path, blocks[]}], notices[]}`. The latest published version in one language (`x_bn`/`x_en` pairs become `x`); fee amounts are read from the fee table at request time (cached 60 s, dropped on publish); 404 `{empty:true}` before the first publish. With a valid preview token it serves the draft, uncached. | X10.8 |
| `/public/homepage/media/{id}/` | GET | **public.** A picture or PDF, only if it is in the published version (or with `?preview=`); anything else 404. | X10.8 |
| `/public/application-status/` | POST | **public**, throttled per IP (`HOMEPAGE_STATUS_RATE`). Body `{application_no, mobile, lang?}`. Matches only when both agree; answers `{found, timeline[{title, date}], next{title, text, party}}`. Every failure is `{found:false}` with 200 (nothing reveals whether a number exists). | X10.8 |
| `/homepage/overview/` | GET | `homepage.manage`: the draft (pages with blocks, media, notices, site), `live_version`, `has_changes` and the `options` the editor offers (block types, colours, icons, actors, screens, menus, fee codes with the current amount). | X10.8 |
| `/homepage/pages/`, `/homepage/pages/{id}/`, `/homepage/pages/reorder/` | C R U D, POST | `homepage.manage`: pages. The home page cannot be deleted, hidden or re-slugged; a slug is `a-z0-9-` and not `api citizen officer field assets media`. Reorder takes `{ids:[…]}` (all pages). | X10.8 |
| `/homepage/pages/{id}/blocks/`, `/homepage/blocks/{id}/`, `…/blocks/reorder/` | C R U D, POST | `homepage.manage`: blocks (TEXT, STEPS, CHECKLIST, FEE_TABLE, PICTURE_GUIDE, FAQ, NOTICES, CONTACT, CTA, HERO, SERVICE_CARDS, STATUS_CHECK, HELP_BAND). Data is validated per type; `amount`/`price` keys, unknown fee codes and unsafe links are 422. | X10.8 |
| `/homepage/media/`, `/homepage/media/{id}/` | GET, POST (multipart), PATCH, DELETE | `homepage.manage`: the library. A picture needs `alt_bn` and `alt_en`, a PDF a `title`; images are re-encoded; delete switches it off and is refused while a block, notice or the site uses it. | X10.8 |
| `/homepage/site/` | PUT | `homepage.manage`: `{logo_id, hero_id}`. | X10.8 |
| `/homepage/notices/`, `/homepage/notices/{id}/` | C R U D | `homepage.manage`: notices with a date, a publish window, an optional PDF and a "new" mark. | X10.8 |
| `/homepage/versions/` | GET, POST | GET (`homepage.manage`): the history. POST (`homepage.publish`): `{note}` freezes the draft as the next version; 409 when nothing changed. | X10.8 |
| `/homepage/restore/` | POST | `homepage.publish`: `{version}` copies that version back into the draft (publishes nothing). | X10.8 |
| `/homepage/preview/` | POST | `homepage.manage`: `{token, url}`, a signed link to the draft, valid 15 minutes. | X10.8 |
| `/assistant/unanswered/` | GET | `assistant.view_log`: totals, share answered, by intent, the questions that were not answered (with a count; a message holding a long number, a plate, chassis or application number or an e-mail address is never kept) | X10.5, X14 |

Both message endpoints are throttled per user, per address for a visitor, by the setting `ASSISTANT_RATE` (default `30/min`, then 429). No AI model: two rule engines (ADR-X102, ADR-X103).

### citizen (`/api/v1/citizen/…`, citizen tokens only, always scoped to own person)
Staff tokens get 403; another citizen's application, step, file or timeline is a **404** (never a confirmation that it exists). Built in P3.1.

| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/citizen/me/` | GET | `{id, email, full_name_*, profile_complete, link_verified, identity_locked, profile\|null}` | P3.1 |
| `/citizen/me/profile/` | PUT PATCH | PUT = first setup `{nid, name_bn, date_of_birth, gender, …}`: new NID → person created and linked (201); known, unlinked, same date of birth → linked with `person_link_verified=false`; anything else → 422 `PROFILE_LINK_FAILED` (identical neutral text for "linked to someone else" and "birth date differs"; 422 `PROFILE_ALREADY_LINKED` when already set up). Throttled 5/hour. PATCH = contact fields always; names, parents, date of birth, gender until the first submission (then 422 `PROFILE_IDENTITY_LOCKED`); the NID never changes here | P3.1 |
| `/citizen/applications/` | GET POST | own applications and drafts; POST `{type, basic?}` (W5.2) → a draft with the form-fee invoice (`form_fee.invoice_id`, pay on the payment page; no number until paid; 422 `PROFILE_INCOMPLETE` without a profile); 5 drafts/day. `PUT …/{id}/basic/` changes the basic details; Form-1 steps and `…/submit/` need the form bought (422 `FORM_NOT_BOUGHT`); `form_purchase` carries the source, validity and the receipt | P3.1, W5.2 |
| `/citizen/applications/{id}/` | GET | `{…, form_data (own data, unmasked), steps, valid, form_fee{status DUE\|PAID, amount, ref}\|null, can_withdraw}`; no flags, no officer fields | P3.1 |
| `/citizen/applications/{id}/steps/{step}/` | PUT | steps `vehicle, zone_garage, drivers, documents, declaration` (an `owner` body is ignored: the owner is always the citizen); → `{step, valid, errors, warnings, application}` | P3.1 |
| `/citizen/applications/{id}/submit/` | POST | "confirm": submits Form-1 (the form fee was paid first, W5.2; later fees are their own stages); 422 `STEP_INVALID` names failing steps | P3.1, W5.2 |
| `/citizen/applications/{id}/mock-pay-form-fee/` | POST | only while `PAYMENT_MODE=mock` (404 otherwise); pays the form-fee invoice of a DRAFT, and the paid hook issues the application number (422 `FORM_FEE_NOT_DUE`) | P3.1, W5.2 |
| `/citizen/applications/{id}/withdraw/` | POST | `{reason}` while DRAFT, FORM_BOUGHT, FITNESS_FEE_DUE or FITNESS_FAILED, or a fitness renewal whose countersign was refused (422 `WITHDRAW_NOT_ALLOWED` otherwise) | P3.1, W5.1 |
| `/citizen/applications/{id}/timeline/` | GET | `[{at, event, title_bn, title_en, by: you\|office\|system, sla_due_on?}]` (`sla_due_on` on SUBMITTED only, and never for a registration: its clock starts with the registration fee), only CREATED, SUBMITTED, RETURNED, CLARIFICATION_REQUESTED, APPROVED, REJECTED, ISSUED, APPEALED, WITHDRAWN; no comments, no officer names | P3.1 |
| `/citizen/vehicles/` | GET | own vehicles (`registration: null` until P3.4) | P3.1 |
| `/citizen/garages/approved/`, `/zones/`, `/models/`, `/wards/` | GET | wizard lookups (approved garages only) | P3.1 |
| `/citizen/files/` | POST | multipart `file` + `purpose` (APPLICATION_DOC, VEHICLE_PHOTO, PERSON_DOC); 30/hour; only the uploader can attach or read the file | P3.1 |
| `/citizen/invoices/` (+ `/pay/`) | R A | | P4.2 |
| `/citizen/applications/{id}/appeal/` | GET POST | `{can_appeal, deadline, has_rejection_letter, appeal{…}}`; POST `{grounds, file_ids}` (object-level 404; 409 `APPEAL_EXISTS`); `/citizen/applications/{id}/letters/rejection\|appeal/` return 5-minute PDF links; `/citizen/vehicles/{id}/requests/` POST starts a duplicate, cancellation or transfer (buyer by `new_owner_nid` only) for the citizen's own vehicle | P3.5 |

### licensing (X3.1; `/api/v1/licensing/…` for staff, `/api/v1/citizen/licences/…` for citizens)
The shared licence record (ADR-X31). Staff lists are scoped by `page.licences` (WARD / OP_ZONE through the licence's ward; a licence without premises needs an ALL scope) and by organisation (DSCC and Police see all, a manufacturer only its own); an out-of-scope licence is a 404. Every write is audited and adds a licence event.

| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/licensing/licences/` | GET | `page.licences`; filters `kind`, `status`, `ward` (uuid; another value is 400), `expiring` (days: ACTIVE licences ending within them), `q` (number or holder name); paginated; rows `{id, kind, kind_label{bn,en}, licence_no, status, valid_from, valid_until, holder{bn,en}, subject{bn,en}, ward_name, valid_now, has_pdf, quota_total, quota_used, …}` | X3.1 |
| `/licensing/licences/{id}/` | GET | `page.licences`, or for a `DRIVING` licence `violation.record` with a city-wide or police-division scope (X4.1); adds `person{name_*, mobile, email, nid}` (in full for staff, ADR-X01), `parent_no`, `issued_by_name`, `source_application_no`, `events[]`, `qr` (SVG data URI), `learner_permit` (for a `DRIVING` licence: the closed learner permit that led to it — `{id, licence_no, status, status_reason, valid_from, valid_until}` — or `null`; X6.3, ADR-X54) | X3.1 |
| `/licensing/licences/{id}/pdf/` | GET | `page.licences`; `{url, expires_at}` (5-minute link; the PDF is made now if missing); audited EXPORT | X3.1 |
| `/licensing/licences/{id}/suspend/` · `/reinstate/` · `/cancel/` | POST | `licence.suspend` / `licence.reinstate` / `licence.cancel`; `{reason}` (422 `LICENCE_REASON_REQUIRED`); ACTIVE → SUSPENDED, SUSPENDED → ACTIVE (422 `LICENCE_NOT_VALID` after the last day), ACTIVE/SUSPENDED/EXPIRED → CANCELLED; another state 422 `LICENCE_STATUS_INVALID`; returns the detail; the PDF is remade after commit | X3.1 |
| `/citizen/licences/` | GET | citizen: the licences they hold (`id, kind, licence_no, status, dates, holder, subject, valid_now, has_pdf, quota`); no person data or history | X3.1 |
| `/citizen/licences/{id}/pdf/` | GET | citizen: `{url, expires_at}` for their own licence; anything else the same neutral 404 | X3.1 |
| `/qr/{token}/resolve/` | GET | target type `LICENCE` → path `/licences/{id}` for staff with `profile.view_via_qr`; citizens `{result: CITIZEN}`. A plate scanned by a `violation.record` holder who cannot open the vehicle goes to `/enforcement/new?subject=VEHICLE&id=…` (X4.1) | X3.1 |

### licence applications (X3.2, ADR-X32)
Fee first: an application is created in `APP_FEE_DUE` with only its fee invoice (pay it with the normal invoice endpoints); paying opens the form (`FORM_OPEN`). Citizens see only their own (any other id is the same neutral 404).

| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/citizen/licence-applications/` | GET POST | own licence applications; POST `{type: MANUFACTURER_LICENCE\|DRIVING_LICENCE\|GARAGE_LICENCE\|LICENCE_RENEWAL, renews?}` → 201 in APP_FEE_DUE (422 `LICENCE_TYPE_NOT_OPEN` for a type nothing can issue yet, `PROFILE_INCOMPLETE`, the per-NID limit refusal, `LICENCE_RENEWAL_INVALID`) | X3.2 |
| `/citizen/licence-applications/{id}/` | GET | `{id, type, application_no, state, state_label, next_action, form_open, can_withdraw, sections, invoices[], required_documents[], documents[], history[], licence}` | X3.2 |
| `/citizen/licence-applications/{id}/form/` | PUT | `{sections: {name: {…}}}` (data only, ≤ 64 KB); 422 `LICENCE_FORM_CLOSED` unless FORM_OPEN or RETURNED. A module may check its sections: manufacturer below | X3.2 |
| `/citizen/licence-applications/{id}/documents/` | POST | `{documents: {key: [file_id…]}}`; keys from `LICENCE_DOCUMENTS`; only the citizen's own uploads (422 `FILE_NOT_FOUND`, `DOCUMENT_KEY_INVALID`) | X3.2 |
| `/citizen/licence-applications/{id}/submit/` | POST | per-NID limit again, required documents (422 `DOCUMENTS_MISSING`), then the policy; a RETURNED one is resubmitted | X3.2 |
| `/citizen/licence-applications/{id}/withdraw/` | POST | `{reason}`; while APP_FEE_DUE, FORM_OPEN, RETURNED, SUBMITTED, UNDER_VERIFICATION or LICENCE_FEE_DUE; an unpaid fee is cancelled | X3.2 |
| `/workflow/licence-applications/{id}/` | GET | `company_login` (X5.2) once issued; `page.applications` or `page.approvals`, scoped like every application; adds `applicant{name_*, nid, mobile, email, address}` (in full) and `task{id, step_*, allow_reject}`; moves go through `/workflow/approval-tasks/{id}/approve\|return\|reject/` and `/workflow/applications/{id}/documents/{doc}/verify/` | X3.2 |

### driving licence (X6.1, ADR-X51, ADR-X52; `/api/v1/driving/…`)
The learner permit. The form opens **at the creation** (no fee-first gate) and the `DL_LEARNER` fee is invoiced **after the submit** — the one licence whose fee comes after the submit (ADR-X51). The counter is a **channel** of the same application type (`channel=COUNTER`, `assisted_by` set), not a second type. The citizen's own application is the ordinary `/citizen/licence-applications/…` one; this group is the module's own staff surface plus the options the citizen's form needs.

| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/driving/options/` | GET | `page.applications`; `{blood_groups[], required_documents[], optional_documents[], minimum_age, sections[]}` — the blood groups, the papers the settings ask for, the minimum age (`DL_MIN_AGE`) and the section names. Nothing about any person | X6.1 |
| `/driving/citizen/options/` | GET | the same options, for the citizen who fills the form (a citizen holds no staff permission, so the staff one is a 403 for them) | X6.1 |
| `/driving/counter/applications/` | GET | `application.create_counter`; the caller's own counter applications not yet submitted (fee due or form open), newest 20, for taking one up again (G-017) | X18 |
| `/driving/counter/applications/` | POST | `application.create_counter` (the counter role is `data_entry_operator`; `counter_operator` does not exist, ADR-X21 item 4); `{applicant{…}, sections{…}}` → 201 in FORM_OPEN with `channel=COUNTER`; the person is found by NID or created; 422 `DL_FORM_INVALID` (`data.fields`). An under-age applicant is **flagged** here (`Flag.AGE_CHECK`), not refused — the refusal comes at the submit | X6.1 |
| `/driving/counter/applications/{id}/documents/` | POST | `application.create_counter`; `{documents: {key: [file_id…]}}` — the papers the module's catalogue asks for, on the counter application | X6.1 |
| `/driving/counter/applications/{id}/submit/` | POST | `application.create_counter`; the same checks as the citizen's submit (the per-NID limit, the age, the papers) → the `DL_LEARNER` invoice; 422 `DL_TOO_YOUNG` (the age from `DL_MIN_AGE`), `DL_FORM_INCOMPLETE` (a section is missing), `DOCUMENTS_MISSING` | X6.1 |
| `/driving/verification/{id}/` | GET | `page.applications`; the applicant's data **in full** on the staff screen (ADR-X01), the form, the documents, the mock NID portal's result (`nid_check{result, matched[], mismatched[], checked_at}`), the papers still missing and the flags | X6.1 |
| `/driving/applications/{id}/permit/` | GET | `page.applications`; the learner permit of an issued application: `{id, kind: LEARNER, status, licence_no, valid_until, expires_at, pdf_url}` | X6.1 |

### driving exam (X6.2, ADR-X53; `/api/v1/driving/exam/…`)
The exam comes **after** the learner permit (ADR-X53): the permit is held while the applicant sits it, and a retake costs nothing. The mechanics are the X3.3 engine's — the exam centre is an `AppointmentPlace` with the purpose `DL_EXAM`, the time is an `AppointmentSlot` taken under a row lock, and the marks are a `ChecklistRun` of the seeded `DL_EXAM` template (three parts: written, oral, practical). The rules the engine has no word for are the module's own: the permit must still be valid, the wait after a failure must be over, the attempt cap must not be passed, and an absence counts when `DL_MISSED_COUNTS_AS_ATTEMPT` says so.

| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/driving/exam/applications/` | GET | `page.checklists`, `checklist.fill` or `appointment.schedule`; the driving applications the examiner may reach — `{rows: [{id, application_no, state, applicant_name}]}`, scoped like every application | X6.2 |
| `/driving/exam/applications/{id}/` | GET | the same three permissions; the exam summary: `{state, permit_valid, attempts_made, max_attempts, attempts_left, retake_wait_days, retake_available_on, can_attempt, pass_percent, missed_counts_as_attempt, appointment{…}, attempts[{id, attempt_no, outcome, exam_date, signed_at, details}], last_outcome}`. The applicant is shown **in full** on a staff screen (ADR-X01) | X6.2 |
| `/driving/exam/applications/{id}/book/` | POST | `appointment.schedule`; `{slot}` → the exam at that slot (the slot's place is taken under a row lock, so two examiners cannot both take the last one). The applicant is notified on every channel by the X3.3 engine's own `appointment.scheduled` event. 409 `SLOT_FULL`, 422 `DL_EXAM_NOT_ELIGIBLE`, `DL_EXAM_PERMIT_EXPIRED`, `DL_EXAM_ATTEMPTS_EXHAUSTED`, `DL_EXAM_WAIT_NOT_OVER` | X6.2 |
| `/driving/exam/applications/{id}/cancel/` | POST | `appointment.schedule`; `{reason}` — the booked exam is cancelled and the slot's place is given back. 409 `DL_EXAM_NOT_BOOKED` | X6.2 |
| `/driving/exam/applications/{id}/attempt/` | POST | `checklist.fill`; `{run}` — the **signed** `DL_EXAM` score sheet becomes the application's attempt (PASS or FAIL, by the parts' marks against the pass mark the sheet was signed against). 409 `DL_EXAM_ALREADY_RECORDED` (a sheet is recorded once), 422 `DL_EXAM_NOT_ELIGIBLE`, `DL_EXAM_PERMIT_EXPIRED`, `DL_EXAM_ATTEMPTS_EXHAUSTED`, `DL_EXAM_WAIT_NOT_OVER`, `CHECKLIST_INCOMPLETE`, `CHECKLIST_KIND_INVALID`, `DL_EXAM_DATE_INVALID` (an `exam_date` in the future or before the permit, XR-2). The sitting's booking is marked `DONE` | X6.2 |
| `/driving/exam/applications/{id}/absence/` | POST | `checklist.fill`; `{appointment}` — the applicant did not come. The appointment is marked MISSED; with `DL_MISSED_COUNTS_AS_ATTEMPT` on the absence is the next attempt, with it off nothing is written and the applicant may book again at once | X6.2 |

### driving licence — the issue and the lifecycle (X6.3, ADR-X54)
The driving licence itself: the `DL_LIC` fee after the exam, the `dl_issuing_officer`'s decision and the second issue. **No new endpoint** — the chain's own machinery (the payment stage, the approval task, the issue step) carries it, and the licence's PDF is the X3.1 one. The API-visible changes of X6.3 are these:

| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/workflow/licence-applications/{id}/` | GET | the `documents[]` and `required[]` lists now follow the **kind** the application carries — a `LICENCE_RENEWAL` of a driving licence shows `medical_certificate` as required when `DL_RENEWAL_REQUIRES_MEDICAL` is on, and optional when it is off. The other licence types are unchanged | X6.3 |
| `/workflow/approval-tasks/{id}/approve\|reject/` | POST | the `dl_issuing_officer`'s decision on the driving chain's `DECISION` step; a rejection **rejects the application** and the learner permit stays valid (ADR-X54) | X6.3 |
| `/fleet/drivers/{id}/` | GET | the driver summary gains `driving_licence` — `{id, licence_no, status, valid_from, valid_until, expired, active}` or `null` when the driver holds none | X6.3 |
| `/licences/{id}/` | GET | the DRIVING licence's own profile: the same shape as every licence (the X3.1 one) with the QR that resolves to it and the "file a case" button (the X4.1 one). It also carries `learner_permit` — the closed permit that led to it (ADR-X54) | X6.3 |
| `/person/drivers/{id}/apply-licence/` | POST | **refused** — the type is retired: 422 `DRIVER_CARD_RETIRED`. The old rows and the old PDF (`…/licence-pdf/`) stay **readable** | X6.3 |
| `/citizen/licence-applications/` | POST | a `DRIVER_CARD` application can no longer be created: 422 `APPLICATION_TYPE_RETIRED` | X6.3 |

### garage and charging point licence (X7.1, ADR-X56; `/api/v1/garage/…`)
One application (`GARAGE_LICENCE`) covers a garage and/or a charging point. The fee (`GAR_APP`) is
first; the form opens after it is paid; the form is the module's own (five sections, the ticks
decide which are asked for); the papers are the setting's list plus the garage's own; the chain
is `SUBMIT → VERIFICATION → SITE_VISIT` (the visit, the CRO's decision and the licences are
**X7.2**).

| Section | Fields |
| --- | --- |
| `request` | `wants_garage`, `wants_charging` (at least one), `ownership` (`OWN`/`RENT`), `ownership_document_no` |
| `premises` | `name_bn`, `name_en`, `lat`, `lon`, `address`, `area`, `address_line`, `ward_override_reason` (only when the ward is overridden) |
| `garage` | `capacity`, `trade_licence_no` |
| `charging` | `charger_count`, `charger_power_kw`, `charger_type` (`AC`/`DC`/`AC_DC`), `has_electricity_connection`, `electricity_meter_no`, `electricity_provider`, `uses_solar`, `has_net_metering`, `government_approval_no` |
| `safety` | `has_fire_extinguishers`, `fire_extinguisher_count`, `has_emergency_exit`, `battery_storage_arrangement`, `battery_disposal_arrangement` |

Refusals: 422 `GAR_FORM_INVALID` (`data.fields`), `GAR_FORM_INCOMPLETE` (`data.sections`),
`GAR_NO_LICENCE_KIND_REQUESTED` (neither tick), `GAR_WARD_OVERRIDE_REASON_REQUIRED` (the ward is
overridden without a reason).

| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/garage/options/` | GET | staff: the form choices — `{charger_types, ownership_bases, required_documents, optional_documents, documents_of_wants, sections, sections_of_wants, limits}` | X7.1 |
| `/garage/citizen/options/` | GET | citizen: the same choices, without the staff's limits | X7.1 |
| `/garage/counter/applications/` | GET | `application.create_counter`; the caller's own counter applications not yet submitted (fee due or form open), newest 20, for taking one up again (G-017) | X18 |
| `/garage/counter/applications/` | POST | the counter entry: `application.create_counter`; registers the applicant by NID, creates the application and its `GAR_APP` invoice, and answers the application with the form open or the fee due | X7.1 |
| `/garage/counter/applications/{id}/form/` | POST | the counter fills the same form the citizen fills (the module's own sections) | X7.1 |
| `/garage/counter/applications/{id}/documents/` | POST | the papers the counter took | X7.1 |
| `/garage/counter/applications/{id}/submit/` | POST | the submit; the chain's verification step opens | X7.1 |
| `/garage/verification/{id}/` | GET | the officer's panel: `{applicant, wants, form, documents, nid_check{result, matched, mismatched, checked_at}, missing_documents, flags}` — the mock NID portal's result, the ticks, the missing papers. **Nothing is masked** | X7.1 |
| `/workflow/licence-applications/{id}/` | GET | the `required[]` list of a garage application follows the **tick**: the charging station's papers (`electricity_meter`, `government_approval`) are required only when the charging tick is on | X7.1 |
| `/workflow/approval-tasks/{id}/approve\|return\|reject/` | POST | the verification officer's decision; the gate is `DOCS_VERIFIED` (every required paper attached) and a return or a reject needs a reason | X7.1 |

### garage and charging point licence — the visit, the decision and the licences (X7.2, ADR-X58)
The tail of the garage chain: `SITE_VISIT (garage_inspector) → DECISION (TASK, cro) → LICENCE_FEE
(PAYMENT) → ISSUE (SYSTEM)`. One application may ask for **both** kinds, so it may issue **two
licences** (`GARAGE`, `CHARGING`) and create **two places** (the geo `Garage` and the geo
`ChargingPoint`).

| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/garage/site-visit/applications/` | GET | the **garage inspector's list**: `{rows[{id, application_no, state, applicant_name, wants_garage, wants_charging, checklist_kinds[]}]}` — the applicant is shown **in full** (ADR-X01). The scope is `page.applications`; a citizen gets 403 | X7.2 |
| `/workflow/licence-applications/{id}/` | GET | the review payload of a garage application now carries the **gate failures** (`gate_failures[]`) — the visit must be done and the checklist must have passed before the decision can be made | X7.2 |
| `/workflow/approval-tasks/{id}/approve\|return\|reject/` | POST | the **CRO's decision** on the garage application. The gates are `VISIT_DONE` and `CHECKLISTS_PASSED`; a return or a reject needs a reason | X7.2 |
| the chain's payment stage | — | the **licence fee** is invoiced after the decision: one invoice carries the lines `GAR_LIC` and/or `CHG_LIC` by the application's ticks. The fee must stand — a payment reversed or refunded after it moved the application on stops the issue (`GAR_FEE_NOT_PAID`) | X7.2 |
| the chain's issue stage | — | the issue is **idempotent**: a repeat returns the same licences and places. The licences carry the number and the 12-month validity from the settings (`LICENCE_VALIDITY_GARAGE`, `LICENCE_VALIDITY_CHARGING`); each place is created `APPROVED` with its licence's number and last day | X7.2 |
| `/geo/garages/`, `/citizen/garages/approved/`, `/workflow/wizard/garages/` | GET | only garages whose licence has **not** ended are offered (the place's own `licence_valid_to` is the mirror of the licence's last day) | X7.2 |
| `/fleet/vehicles/` | GET | the list carries `garage_licence_expired` (bool) and `garage_licence_valid_to` — the vehicles at a garage whose licence has ended are flagged | X7.2 |
| `/licences/` (a `GARAGE` / `CHARGING` licence) | GET | the generic X3.1 licence profile and PDF — the module has no title or note of its own yet | X7.2 |

Refusals: 422 `GAR_FEE_NOT_PAID` (the licence fee was reversed or refunded before the issue).

### manufacturer application (X5.1, ADR-X41)
A `MANUFACTURER_LICENCE` application takes three sections. Each may be saved alone and half filled (leave an empty field out); `owners` rows are always whole. Submit and every resubmit (also `/workflow/applications/{id}/resubmit/`) check all three and the required papers again.

| Section | Fields |
| --- | --- |
| `company` | `name_bn, name_en, trade_licence_no, tin_no, bin_no, rjsc_no, address, factory_address, factory_lat, factory_lon, contact_name, contact_mobile, contact_email, website?` |
| `owners` | `{people: [{name, nid, mobile}]}` (1–20, no NID twice; stored sealed, read back in full by the applicant and by staff) |
| `model` | `model_name, length_mm, width_mm, height_mm, wheelbase_mm, weight_kg, seats (2\|4), motor_make, motor_model, motor_power_w, controller, battery_type, battery_voltage_v, battery_capacity_ah, charger, brakes, lights, horn_db, speed_limiter_kmh, speedometer_id` |

Refusals: 422 `MFR_FORM_INVALID` (`data.fields`, for example `owners.0.nid`), `MFR_FORM_INCOMPLETE` (`data.sections`), `MFR_SPEED_LIMITER_HIGH` / `MFR_HORN_HIGH` (`data.limit`, from the settings), `SPEEDOMETER_NOT_LISTED`.

| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/citizen/manufacturer-options/` | GET | citizen: `{speedometers[{id, maker, model_name, buet_approval_no}], max_speed_limiter_kmh, max_horn_db, seats, battery_types, max_owners}`; only active speedometers still in date | X5.1 |
| `/manufacturing/speedometers/` | GET POST | `page.speedometers` (`?q=`, `?active=1`, paginated) / `speedometer.manage` held for all zones; `{maker, model_name, buet_approval_no, buet_approved_on, valid_until, certificate}` (a file uploaded with purpose `SPEEDOMETER_CERT`); 409 `SPEEDOMETER_APPROVAL_TAKEN`, 422 `SPEEDOMETER_DATES_INVALID` | X5.1 |
| `/manufacturing/speedometers/{id}/` | GET PATCH | as above; `is_active` switches a row off; no DELETE | X5.1 |
| `/manufacturing/applications/{id}/issue/` | GET POST | `manufacturer.issue_licence`, the application in scope (else 404). GET: `{waiting, issued, company_bn, company_en, model_name, seats, quota, login_email, email_usable}`. POST `{login_email?, quota?}` makes the company, licences, model and login once; 409 `MFR_ISSUE_NOT_WAITING` / `MFR_FEE_NOT_PAID` / `MFR_LOGIN_EMAIL_TAKEN` / `USER_EMAIL_EXISTS`, 422 `MFR_QUOTA_REQUIRED` / `MFR_QUOTA_FIXED` / `MFR_LOGIN_EMAIL_FIXED` (another address while the company one is usable) | X5.2 |

### manufacturer portal applications (X5.3, ADR-X43; `/api/v1/manufacturing/portal/applications/…`)
For users of a manufacturer organisation only; another company's application is a 404. Reads need `page.manufacturer`, the rest `manufacturer.apply`.

| Endpoint | Methods | Notes |
| --- | --- | --- |
| `overview/` | GET | `{licence{id, licence_no, status, valid_until, days_left, valid}, open_renewal, models[{id, model_name, seats, licence{id, licence_no, status, quota_total, quota_used, remaining, can_increase}, open_application}], applications[]}` |
| `options/` · `pay-channels/` | GET | form choices (the company's allowed seats, speedometers, limits) · the online checkout channels |
| (list root) | POST | `{kind: RENEWAL\|NEW_MODEL\|QUOTA_INCREASE, model_licence?}`; 422 `MFR_COMPANY_LICENCE_INVALID` (not for a renewal), `MFR_NO_COMPANY_LICENCE`, `MFR_MODEL_LICENCE_INVALID`, 409 `MFR_APPLICATION_OPEN` |
| `{id}/` | GET | the application, with `model_change` and `company{name_*, licence_no, target}` |
| `{id}/form/` · `documents/` | PUT · POST | `{sections}`: `model` (as the licence application) or `quota {requested, reason}`; 422 `MFR_MODEL_NAME_TAKEN`, `SEATS_NOT_ALLOWED`, `MFR_FORM_INVALID` · `{documents}` (own uploads only) |
| `{id}/submit/` · `withdraw/` | POST | as for any licence application |
| `{id}/pay/` | POST | `{channel}` (`Idempotency-Key`); answers `{payment_no, redirect_url, instructions}`; the browser returns to the portal application |

### appointments and checklists (X3.3, ADR-X33; `/api/v1/licensing/…`, staff only)
Appointments and runs are reached through their application (all-zones holders; DSCC and Police) or by being assigned; anything else is a 404. Places, slots and templates are city-wide (changes need the permission with ALL scope).

| Endpoint | Methods | Notes |
| --- | --- | --- |
| `appointment-places/` (+ `{id}/`) | GET POST PATCH | read: any appointment permission; write: `appointment.manage_places` |
| `appointment-slots/` | GET | `?place=&from=&to=&purpose=&open=1` |
| `appointment-slots/bulk/` · `{id}/close/` · `{id}/reopen/` | POST | bulk `{place, date_from, date_to, weekdays[0-6], times[{start,end}], capacity, skip_holidays}` → `{created}` (an existing time, closed ones too, is left as it is); close takes no more bookings, reopen takes them again (`appointment.manage_places`); 422 `SLOT_RANGE_INVALID`, `SLOT_HAS_BOOKINGS` |
| `appointments/` (+ `{id}/`) | GET POST | `page.appointments`; `?mine=1&application=&from=&to=&status=`; POST `{application, purpose, slot \| date+start_time+end_time, place?, location?, officers[], note}` (`appointment.schedule`) |
| `appointments/{id}/reschedule/` · `cancel/` · `outcome/` | POST | reschedule: a new slot or date, officers, reason; cancel: `{reason}`; outcome `{status: DONE\|MISSED}` from the day. Codes: `SLOT_FULL`, `SLOT_CLOSED`, `SLOT_PAST`, `APPOINTMENT_EXISTS`, `APPOINTMENT_SLOT_REQUIRED`, `APPOINTMENT_TOO_EARLY` |
| `appointment-officers/` | GET | holders of `page.appointments` |
| `applications/{id}/options/` | GET | `{purposes, checklist_kinds, open}` |
| `checklist-templates/` (+ `{id}/`) | GET POST | `?kind=&current=1`; POST publishes the next version (`checklist.manage_templates`, ALL) |
| `checklist-runs/` (+ `{id}/`) | GET POST | `?application=`; POST `{application, kind, appointment?}` (`checklist.fill`) |
| `checklist-runs/{id}/answers/` | PUT | `{answers: [{item: "section.item", yes \| number \| text, remarks, photo}]}` |
| `checklist-runs/{id}/sign/` · `pdf/` | POST · GET | sign: 422 `CHECKLIST_INCOMPLETE`; pdf: 5-minute link, audited |
| `committees/` (+ `{id}/`) | GET POST PATCH | `committee.manage` (writes: all of the city); a second active committee of a purpose is 409 `COMMITTEE_PURPOSE_TAKEN` |
| `committees/{id}/members/` · `members/{seat}/end/` · `committee-candidates/` | POST · POST · GET | `{user, role: CHAIR\|SECRETARY\|MEMBER}`; seats are ended, never deleted |
| `committee-rounds/` (+ `{id}/`) | GET | members of the round's committee (`page.committee`) or officers whose application scope holds it; `?status=&application=`. The detail carries the application read-only, members and votes, quorum and what the caller may do |
| `committee-rounds/{id}/vote/` · `decide/` | POST | `{choice, remarks}` / `{decision, remarks, quota?}` (X5.2: the final approval of a manufacturer application needs `quota` 1–1,000,000, 422 `COMMITTEE_QUOTA_REQUIRED`, and passes the gates `VISIT_DONE`, `CHECKLISTS_PASSED`; the detail has `needs_quota`, `quota`, `blockers[]`); 403 `ROUND_NOT_MEMBER`, 409 `ROUND_NOT_OPEN`, 422 `QUORUM_NOT_MET`, `VOTE_REMARKS_REQUIRED`, `DECISION_REMARKS_REQUIRED` |
| `committee-rounds/{id}/visit/` · `attachments/` · `close/` · `minutes/` | POST · POST · POST · GET | member-secretary: `{date, start_time?, location?, reason?}` sets or moves the factory visit; `{file}` (purpose `COMMITTEE_FILE`); close after the decision; the visit only from the latest round (409 `ROUND_NOT_CURRENT`). Minutes: 5-minute link, audited |
| `committee-rounds/{id}/visit-outcome/` | POST | X5.2, member-secretary: `{status: DONE\|MISSED}` for the scheduled factory visit, from its day (`APPOINTMENT_TOO_EARLY`, 409 `APPOINTMENT_NOT_OPEN`, `ROUND_NOT_CURRENT`) |

### public (`/api/v1/public/…`, no auth, throttled)
| Endpoint | Methods | Notes | Phase |
| --- | --- | --- | --- |
| `/public/citizen-signup/` | POST | **REMOVED in W2.1** (see the four endpoints below) | P0.4 |
| `/public/citizen/code/` | POST | `{contact, purpose: SIGNUP\|RESET, lang?, channel?: SMS\|EMAIL}` → always `202 {contact_hint}`; a mobile (01XXXXXXXXX, +880…, Bangla digits) or an email; a code is sent only when it makes sense; `422 CONTACT_INVALID \| EMAIL_DISPOSABLE \| OTP_TOO_SOON \| OTP_RATE_LIMIT \| OTP_SMS_OFF` (X10.7: a code by SMS while the setting `SMS_ENABLED` is off; the same answer for every number); 60 / h per IP (setting `SignupIPThrottle`); the code limits per contact and per address are in `OTP_*`; **X8.2**: `channel` says where the code should go — without it the channel is taken from the contact itself; a new code **kills the older open one** | W2.1, X8.2 |
| `/public/citizen/signup/` | POST | `{contact, code, password, full_name_bn, full_name_en?, channel?: SMS\|EMAIL}` → `201 {login}`; `422 OTP_INVALID \| PASSWORD_POLICY`, `409 ACCOUNT_EXISTS`, `503` when Keycloak is down (nothing is kept). **X8.2**: `channel` says where the code was sent — without it the contact decides | W2.1, X8.2 |
| `/public/citizen/password-reset/` | POST | `{contact, code, password, channel?: SMS\|EMAIL}` → `200`; ends every session | W2.1, X8.2 |
| `/public/citizen/set-password/` | POST | `{token, password}` (the one-time link of a counter-made account, 24 h) → `200`; `422 SET_PASSWORD_LINK_INVALID` | W2.1 |
| `/iam/me/contact/code/` | POST | citizen only: `{contact, lang?}` → `202 {contact_hint}` (the missing kind: email or mobile); `422 CONTACT_ALREADY_SET`; a contact of another account gets no code and the same answer | W2.1 |
| `/iam/me/contact/confirm/` | POST | citizen only: `{contact, code}` → the new `/iam/me/` (adds `contacts: {email, mobile}`) | W2.1 |
| `/person/persons/{id}/relink-account/` | POST | `person.verify_nid`: `{user_id, reason}` moves a citizen account to this person; `422 RELINK_REASON_REQUIRED \| RELINK_TARGET_TAKEN`; audited with the old link | W2.1 |
| `/public/verify/{token}/?s=` | GET | **RETIRED in R2.2: now 410 (see below).** Was: **P3.4 (API; the page is P6.1).** `{status: VALID\|NOT_ELIGIBLE\|SUSPENDED\|CANCELLED\|REVOKED\|UNKNOWN, signature_valid, plate_no_bn/en, zone{code,name,colour_hex}, valid_until, owner_initials, checked_at}`; a bad signature or unknown token returns only `{status: UNKNOWN, signature_valid: false}`; throttle 60/min per IP | P3.4 |
| `/public/qr-public-key/` | GET | `{algorithm: Ed25519, public_key}` (base64url, for the offline field app) | P3.4 |

---

### mobile (M0.3; `/api/v1/mobile/…`, the mobile app's own officer API)

Citizens use `/citizen/…`; officers use this thin API (`mobileapp/API.md`). The app signs in with the Keycloak clients `officer-mobile` and `citizen-mobile`. A staff account on `citizen-mobile`, or a citizen on `officer-mobile`, gets **403 `WRONG_APP_ROLE`** from every endpoint (no super-admin exception).

| Method and path | Permission | Answer |
| --- | --- | --- |
| `GET /mobile/health/` | none (public) | `{"status":"ok","service":"dscc-mobile"}` |
| `GET /mobile/me/` | signed in | `user_type`, `id`, `name_bn/en`, `designation_bn/en`, `organisation {kind,name_bn,name_en}`, `roles[]`, `flags {can_scan, can_file_case, can_search, can_view_tasks}` (all false for citizens) |
| `POST /mobile/scan/` `{qr}` | `profile.view_via_qr` | M1.2. Any `…/q/<token>` address or the token. `target_type` VEHICLE, OWNER or LICENCE, `target_id`, `summary {title_bn/en, subtitle_bn/en, status{code,label_bn,label_en,colour}|null}` (never more than the officer may open on the web). 400 `BAD_QR`, 404 `UNKNOWN_QR`, 410 `REVOKED_QR`; 60 a minute; logs `ops_qr_resolution`, and `ops_field_scan` (`FIELD_APP`) for plates |
| `GET /mobile/profile/<vehicle\|person\|licence>/<id>/` | the web's page permission and scope per type | M1.3. `type, id, title_bn/en, subtitle_bn/en, photo_file_id, status, alerts[{level,text_bn,text_en}], sections[{key,title_bn,title_en,rows[{label_bn,label_en,value_bn,value_en,link?{type,id}}]}], actions{file_case}`. Whoever may file a case but cannot open the vehicle gets plate and button only |
| `GET /mobile/files/<id>/` | a profile page permission or `document.view`, then `core.files.can_access` | M1.3. A picture's bytes (`Cache-Control: private, no-store`); anything else 404 |
| `GET /mobile/offences/` | `violation.record` | M2.1. Offences with today's fine and the police divisions the officer may file for |
| `POST /mobile/cases/preview/` | `violation.record` | M2.1. `{profile_type, profile_id, offence_codes}` → `{payer, payer_role, informed_owner, lines, total}`; saves nothing |
| `POST /mobile/cases/` | `violation.record` (`file.upload` for photos) | M2.1. Multipart: the preview fields plus `police_division_id`, `place`, `note`, `photos` (≤ 3), header `Idempotency-Key`. One case per offence, all or none; 201, or 200 for a repeat |

## National NID hub (X2.6; outside this API)

The per-NID counts of other city corporations come from a national hub, not from this API (ADR-X29). The mock hub runs in `nidmock/` (dev/demo only); both calls are `POST` with the city's key in `X-API-Key` and accept no other field:

| Path | Body | Answer |
| --- | --- | --- |
| `/api/v1/hub/report/` | `{city, nid_hash, kind, count}`: `city` must be the key's city (403 otherwise); `nid_hash` 64 lower-case hex; `kind` one of `ERICKSHAW, DRIVING, GARAGE, CHARGING, MANUFACTURER`; `count` 0–1000 (replaces the city's earlier count) | `{ok: true}` |
| `/api/v1/hub/totals/` | `{nid_hash}` | `{city: <caller>, totals: {kind: {city: count}}}` (counts above 0 of active cities) |

401 without a valid key of an active city, 400 for any other field or a bad value, 429 above the rate limit. The backend calls them through `integrations/intercc` (`HUB_*` settings). Officer screens get the result in the approval task's `limits.nid` (`cities`, `hub_ok`, `hub_warning`, X2.6).

## Structured addresses (R1.3)

Person (`present_*`, `permanent_*`), garage and application carry: `*_area` (id), `*_area_other_text`, `*_ward`, `*_ward_overridden`, `*_op_zone` (derived), `*_address_line`; the permanent address also `permanent_is_outside_dscc` + `permanent_outside_text`. The old `present_address` / `permanent_address` text columns stay as the **computed display string**. Writes send the structured keys; legacy free-text keys still work for imports. Rules (`geo.address.resolve_address`): area → ward = the area's ward, zone = the area's effective zone; another ward sets `*_ward_overridden` and keeps the area's zone (R-D3); "Other" text needs a ward and is queued in the unlisted-areas list; outside DSCC is allowed for the permanent address only; the owner's present address must be inside DSCC. Errors: `ADDRESS_AREA_UNKNOWN`, `ADDRESS_WARD_REQUIRED`, `ADDRESS_AREA_REQUIRED`, `ADDRESS_MUST_BE_INSIDE`, `ADDRESS_OUTSIDE_NOT_ALLOWED`, `ADDRESS_OUTSIDE_TEXT_REQUIRED`. Applications expose `registration_area`, `registration_ward`, `registration_ward_overridden` (+ names).

## 14. Revision W endpoints (design; built by the sub-phase in brackets)

Same conventions as §1 (snake_case JSON, pagination, error envelope, permission and organisation/zone scope on every call, audit on every write). Paths are indicative; the sub-phase prompt fixes them.

| Area | Endpoints |
| --- | --- |
| Organisations (**built in W1.1**) | `GET /iam/organisations/` (`page.users` or `page.roles`; your own organisation, the super admin all), `POST` / `PATCH /iam/organisations/{id}/` (`org.manage`, super admin only; one organisation per kind except manufacturers). `/iam/users/` and `/iam/roles/` list and change only your own organisation's users and roles (others are 404); users take `organisation_id`, `rank_bn`, `rank_en`; roles show `organisation_kind` and `is_org_admin`; role create takes `organisation_kind` (super admin only). `GET /iam/me/` returns `organisation` (id, code, kind, names, header text, `logo_url`), `designation_*`, `rank_*`, `roles` (in force today) and `unit` (posting zone or office). Errors: `ORG_FORBIDDEN` (403), `ROLE_KIND_MISMATCH`, `PERMISSION_CEILING`, `ORGANISATION_NOT_FOUND`, `ORG_KIND_FIXED` (409) |
| Settings (**built in W1.2**) | `GET /core/settings/` (the settings the caller may change: each entry has key, owner, group, type, choices, labels, `value`, `current`, `next`), `GET /core/settings/{key}/history/`, `POST /core/settings/{key}/versions/` (`value`, `effective_from` today or later, `reason`; `?dry_run=true` returns the plan only). Each key is checked against its own permission (`settings.dscc.<group>`, `settings.police.<group>`, `settings.system`, or the page permission of a structured setting); a setting the caller may not use is absent from the list and a 404 on its URL. Structured settings (number format, plate, card, signatory, BIN, chassis fields) are listed with `managed: true` and `editor` (their own page) and answer 422 `SETTING_MANAGED` |
| Citizen accounts (W2.1) | signup by email or mobile → OTP → password; link NID (neutral refusal when already linked); counter-created accounts with a 24-hour set-password link |
| Notifications (W2.2) | `/notify/events/`, `/notify/matrix/` (admin only), dev SMS outbox |
| Payments (W3.1–W3.2) | `/finance/payees/`, `/finance/channels/`, pay-order recording, `/finance/refunds/`, `/finance/reconciliation/`, `/finance/day-close/` |
| Manufacturers (W4.1–W4.2) | `/fleet/manufacturers/` (licence, capacities), `/fleet/chassis-batches/` (submit, verify, return, reject, approve, disapprove, ZIP images) |
| Police divisions, slots and booking (**built in W6.1**) | Staff, under `/police/`: `divisions/` (list `page.police_bookings` or `division.manage`; create/patch `division.manage`), `divisions/ward-map/` (every ward with its division and `needs_review`), `PUT divisions/ward-map/{ward_id}/` (`division`, `reviewed`; `division.manage`), `POST divisions/route/{application_id}/` (route by hand), `places/` (`division.manage` to write), `slots/` (list; `POST slots/publish/` `place`, `dates[]`, `start_time`, `end_time`, `capacity`, `slot.manage`; `POST slots/{id}/close/`), `bookings/` (`page.police_bookings`, scoped by police division; filters `status`, `mine`, `unassigned`) with `POST bookings/{id}/confirm/`, `reschedule/`, `cancel/`, `no-show/`, `claim/` (`booking.manage`; a booking outside the caller's divisions is a 404). Citizen: `GET /citizen/applications/{id}/booking/` (mode, routed division, free slots, current booking, `can_book`, `reinspection_left` after a failed inspection; a read, it saves nothing), `POST` the same (`slot` or `dates` up to 3, `note`), `POST …/booking/cancel/`. Dashboard and map (W6.3, `page.police_dashboard`, cut by division scope): `GET /police/dashboard/` (bookings, inspections, countersign queue, fitness counts, open renewals, per-division rows, `cases.available=false`), `GET /police/map/?state=EXPIRED,EXPIRING` (divisions as GeoJSON, places with `lat/lon`, garages with `counts` by fitness state and `worst`); `places/` carries `latitude` and `longitude`. W7.2 (staff, `/fleet/registrations/{id}/`, `registration.handover`): `GET handover/` (ready, can_start, contacts in full, items available, current handover, log), `POST handover/start/` (`channel` EMAIL or SMS), `POST handover/resend/`, `POST handover/verify/` (`code`, `items[]` of PLATE/CARD/BLUE_BOOK, `other_items`), `POST handover/cancel/` (`reason`); errors `HANDOVER_NOT_READY`, `HANDOVER_DONE`, `HANDOVER_STARTED`, `HANDOVER_NO_CONTACT`, `HANDOVER_NOT_OPEN`, `HANDOVER_ITEMS_INVALID`, `OTP_INVALID`, `OTP_TOO_SOON`, `GATE_HANDED_OVER`; citizen `GET /citizen/vehicles/{id}/card|blue-book/` answers `CITIZEN_DOWNLOAD_OFF` unless the DSCC settings allow it. W7.1 (staff, `/workflow/applications/{id}/`): `POST garage/` (`garage`, `reason`; `application.change_garage` and an open task on the application; `GARAGE_CHANGE_STATE`, `GARAGE_CHANGE_SAME`, `GARAGE_NOT_USABLE`), `GET garage-options/` (approved garages with ward number and zone), `POST recheck/` (run the automatic checks again; `approval.act`), `GET tracker/` (staff: clock, checks, status history with actor and note). Errors: `REG_FEE_CAPACITY_UNKNOWN`. Fitness renewal (W6.3): `GET` and `POST /citizen/vehicles/{id}/fitness-renewal/` (own vehicle only; GET = `state`, `valid_until`, `days_left`, `legal_to_operate` (the whole eligibility of the registration), `can_start`, `blocked_by`, `opens_on`, `open_application`; POST starts it, 201 `{id, application_no}`), `GET` and `POST /fleet/registrations/{id}/fitness-renewal/` (counter: `page.vehicles` and `application.create_counter`); the citizen vehicle list has `registration.fitness`. Errors: `FITNESS_RENEWAL_TOO_EARLY`, `FITNESS_RENEWAL_NO_POLICY`, `REQUEST_OPEN_EXISTS` (422); `BOOKING_NOT_OPEN`, `BOOKING_EXISTS`, `BOOKING_MODE_OFF`, `BOOKING_DATES_INVALID`, `BOOKING_STATE`, `BOOKING_PLACE_REQUIRED`, `BOOKING_DATE_NOT_PROPOSED`, `DIVISION_UNROUTED`, `SLOT_FULL`, `SLOT_CLOSED`, `SLOT_PAST`, `SLOT_OTHER_DIVISION`, `SLOT_HAS_BOOKINGS` (422) |
| Applications — tracker (**built in W5.1**) | `GET /citizen/applications/{id}/tracker/` (the owner only, otherwise 404): `application_no`, `kind`, `root_application_no`, `state`, `label` {bn, en}, `next_action` {bn, en}, `steps` (step_no, code, names, `stage_kind`, `organisation_kind`, status, dates; `invoice_id` on an open payment step), `history` (citizen-visible statuses with label and time; no officer names, no notes), `clock` (`formally_received_on`, `legal_due_on`, `days_left`, `sla_days` from the rule). Schema: `Tracker` (typed in `schema.d.ts`). `GET /workflow/applications/{id}/tracker/` (the application view permissions + zone scope) adds `role_code` per step, `previous_state`/`actor`/`note` per history row and `checks` (code, status, detail, run_at). Staff application payloads add `kind`, `root_application_no`, `formally_received_on`, `legal_due_on` and `checks` (empty for citizens); the state list is ADR-W-023's |
| Applications (W5.2–W5.3) | buy form, Form-1 steps and PDF |
| Police (W6.x) | `/police/divisions/`, `/police/places/`, `/police/slots/`, `/police/bookings/`, inspection comparison, countersign, Form-4 PDF |
| Registration (W7.x) | fee invoices, DSCC verification, CRO decision, handover OTP (`start`, `verify`, items) |
| Services (W8.x) | one request type per service, renewals, suspend/cancel with reason |
| Garages, licences (W9.x) | garage admin and approval, `/person/driver-licences/` |
| Enforcement (W10.x) | `/enforcement/offence-types/`, `/enforcement/cases/`, evidence, accidents; web now, the same API serves the mobile app (phase M) |
| Reports (W11.1) | dataset registry, report builder, exports as links |

**Phase W8 audit.** `POST /finance/invoices/{id}/cancel/` answers 422 `INVOICE_OF_RENEWAL_YEAR` for the invoice of a renewal year that is not waived, and any cancellation answers 422 `INVOICE_PAYMENT_PENDING` while a payment on the invoice is on its way (a cycle waiver too). `POST /fleet/registrations/{id}/reissue-qr/` answers 422 `REGISTRATION_QR_NOT_LIVE` unless the registration is active or suspended. On `/compliance/annual-cycles/` the invoice fields are null for a user whose organisation may not see that payee's money.

## Manufacturers, garages and charging stations, driver licences, enforcement — endpoint list (from the OpenAPI export, 30 Nov 2026)

All under `/api/v1`. "Screen" says whether a page uses it.

| Endpoints | Methods | Who | Screen |
| --- | --- | --- | --- |
| `/fleet/manufacturers/`, `/{id}/` | GET POST; PUT PATCH | staff (masters) | yes |
| `/fleet/portal/me/`, `/models/`, `/chassis/`, `/chassis/{id}/`, `/chassis/{id}/photos/`, `/chassis/submit/`, `/batches/`, `/batches/{id}/`, `/batches/import/`, `/template/` | as exported | a manufacturer's own records (`manufacturer.chassis_manage` to write) | yes |
| `/fleet/chassis-review/`, `/batches/`, `/verify/`, `/decide/` | GET; POST | `chassis.verify` / `chassis.approve` | yes |
| `/iam/act-as/manufacturers/` | GET | super admin | yes |
| `/geo/garages/`, `/{id}/`, `/{id}/status/`, `/{id}/vehicles/`, `/geojson/` | GET POST PATCH; POST | read `page.garages` (or `page.map`), write `garage.manage` | yes (list, form, map) |
| `/geo/charging-points/…`, `/geo/parking-areas/…` (list, one, `status/`, `geojson/`) | GET POST PATCH; POST | same | yes |
| `/citizen/garages/approved/` | GET | signed-in citizen | in the application wizard |
| `/person/drivers/{id}/apply-licence/` | POST | `driver.apply_licence` | **no** |
| `/person/drivers/{id}/licence-pdf/` | GET | `page.drivers` | **no** |
| `/person/drivers/{id}/issue-card/`, `/card-pdf/` (identity card, not a licence) | POST; GET | `driver.issue_card`; `page.drivers` | yes |
| `/enforcement/offence-types/` (GET active offences with today's fine; `?all=1` and POST for `settings.police.enforcement`), `/offence-types/{id}/` (GET, PATCH names/rule/active), `/offence-types/{id}/versions/`, `/change-fine/` (POST, `dry_run`), `/delete-fine/` (POST, a future version) | GET POST PATCH | `page.enforcement` to read; `settings.police.enforcement` to change (X1.3) | Police settings "Offences and fines" |
| `/enforcement/cases/`, `/cases/{id}/` + `settle/`, `forward-to-court/`, `withdraw/`, `attach-evidence/`, `/evidence/` | GET POST | read: `case.manage` or `case.view` (X1.3); moves: `case.manage`; police-division or zone scope | list, case page and filing form (X4.1) |
| `/fleet/registrations/{id}/suspend/` body `{reason, case_id?}` | POST | `registration.suspend`; with `case_id` `registration.suspend_for_case` and the case must be about this vehicle (X1.3) | case page "Suspend registration for this case" |
| `/enforcement/accidents/`, `/{id}/` | GET POST | accident permissions (X4.2) | list, record and detail pages |

## Ride web socket (RD1.3, ADR-RD-02)

`wss://<host>/erickshaw/ride/ws/` (locally `ws://localhost:<citizen port>/ride/ws/`). Sign in with the header `Authorization: Bearer <ride token>` or a first message `{"type":"auth","token":"…"}` within 10 s; send `auth` again with a new token before the old one ends. Every message has a `type`.

| From the app | Body |
| --- | --- |
| `pong` | the answer to `ping` (every 25 s; silent for 80 s = closed) |
| `resume` | `after`: the last `event_id` seen → `state` with the missed `events` |
| `location` | `lat`, `lng`, `accuracy`, optional number `id` → `location.ok` with it |
| `offer.accept`, `offer.decline` | `offer_id` |

| From the server | Body |
| --- | --- |
| `state` | as `GET /ride/now/`; sent after the sign-in and for `resume` |
| `offer` / `offer.taken` | `offer` / `offer_id` |
| `trip.update`, `booking.reminder` | `role` (`RIDER`, `DRIVER`), `trip` |
| `trip.left` | `trip_id`: the trip looks for another driver |
| `driver.location` | `trip_id`, `lat`, `lng`, `eta_s` |
| `error` | `code`, `about`, `id`, `message_bn`, `message_en` |

Closed with 4401 (sign in again), 4408 (silent), 4429 (too many messages). Without a socket the same is available over HTTP: `GET /ride/now/?after=` every few seconds, `POST /ride/driver/location/`, `/ride/driver/offers/…`.

## Every endpoint (generated)

From the URL patterns and each view's permission map (`make docs-gen`; `make ci` fails when it is out of date). Request and response bodies: the OpenAPI schema at `/api/schema/`. This list wins over any older list above.

<!-- BEGIN GENERATED: api -->

889 operations. **Access** is the permission a staff user needs (any one when several are named; the data is also scoped to the user's zone, division or organisation), or the permission class. Extra checks a view makes are named after a semicolon; every view may also check the record's state, the payee or ownership.

### assistant

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/assistant/citizen/message/` | POST | public |
| `/api/v1/assistant/officer/message/` | POST | `assistant.use` |
| `/api/v1/assistant/unanswered/` | GET | `assistant.view_log` |

### citizen

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/citizen/actions/` | GET | IsCitizenUser |
| `/api/v1/citizen/applications/` | GET | IsCitizenUser |
| `/api/v1/citizen/applications/` | POST | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/` | GET | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/appeal/` | GET | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/appeal/` | POST | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/basic/` | PUT | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/booking/` | GET | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/booking/` | POST | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/booking/cancel/` | POST | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/clarifications/{cid}/answer/` | POST | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/documents/` | POST | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/form1/` | GET | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/form4/` | GET | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/inspection/` | GET | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/inspection/defect-notice/` | GET | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/letters/{kind}/` | GET | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/mock-pay-form-fee/` | POST | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/resubmit/` | POST | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/steps/{step}/` | PUT | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/submit/` | POST | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/timeline/` | GET | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/tracker/` | GET | IsCitizenUser |
| `/api/v1/citizen/applications/{pk}/withdraw/` | POST | IsCitizenUser |
| `/api/v1/citizen/cases/` | GET | IsCitizenUser |
| `/api/v1/citizen/chassis-policy/` | GET | IsCitizenUser |
| `/api/v1/citizen/chassis/` | POST | IsCitizenUser |
| `/api/v1/citizen/dues/` | GET | IsCitizenUser |
| `/api/v1/citizen/files/` | POST | IsCitizenUser |
| `/api/v1/citizen/garages/approved/` | GET | IsCitizenUser |
| `/api/v1/citizen/home/` | GET | IsCitizenUser |
| `/api/v1/citizen/invoices/` | GET | IsCitizenUser |
| `/api/v1/citizen/invoices/{pk}/bank-deposit/` | POST | IsCitizenUser |
| `/api/v1/citizen/invoices/{pk}/mock-pay/` | POST | IsCitizenUser |
| `/api/v1/citizen/invoices/{pk}/mushak/` | GET | IsCitizenUser |
| `/api/v1/citizen/invoices/{pk}/pay/` | POST | IsCitizenUser |
| `/api/v1/citizen/invoices/{pk}/pdf/` | GET | IsCitizenUser |
| `/api/v1/citizen/licence-applications/` | GET | IsCitizenUser |
| `/api/v1/citizen/licence-applications/` | POST | IsCitizenUser |
| `/api/v1/citizen/licence-applications/{pk}/` | GET | IsCitizenUser |
| `/api/v1/citizen/licence-applications/{pk}/documents/` | POST | IsCitizenUser |
| `/api/v1/citizen/licence-applications/{pk}/form/` | PUT | IsCitizenUser |
| `/api/v1/citizen/licence-applications/{pk}/submit/` | POST | IsCitizenUser |
| `/api/v1/citizen/licence-applications/{pk}/withdraw/` | POST | IsCitizenUser |
| `/api/v1/citizen/licences/` | GET | IsCitizenUser |
| `/api/v1/citizen/licences/{pk}/pdf/` | GET | IsCitizenUser |
| `/api/v1/citizen/manufacturer-options/` | GET | IsCitizenUser |
| `/api/v1/citizen/me/` | GET | IsCitizenUser |
| `/api/v1/citizen/me/profile/` | PUT | IsCitizenUser |
| `/api/v1/citizen/me/profile/` | PATCH | IsCitizenUser |
| `/api/v1/citizen/mine/` | GET | IsCitizenUser |
| `/api/v1/citizen/mine/licences/{pk}/pdf/` | GET | IsCitizenUser |
| `/api/v1/citizen/mine/vehicles/{pk}/{kind}/` | GET | IsCitizenUser |
| `/api/v1/citizen/models/` | GET | IsCitizenUser |
| `/api/v1/citizen/my-applications/` | GET | IsCitizenUser |
| `/api/v1/citizen/my-applications/{pk}/` | GET | IsCitizenUser |
| `/api/v1/citizen/my-applications/{pk}/booking/` | GET | IsCitizenUser |
| `/api/v1/citizen/my-applications/{pk}/form/` | GET | IsCitizenUser |
| `/api/v1/citizen/my-files/{pk}/` | GET | IsCitizenUser |
| `/api/v1/citizen/my-licence-forms/{pk}/` | GET | IsCitizenUser |
| `/api/v1/citizen/my-payments/` | GET | IsCitizenUser |
| `/api/v1/citizen/my-payments/bills/{pk}/` | GET | IsCitizenUser |
| `/api/v1/citizen/my-payments/bills/{pk}/pdf/` | GET | IsCitizenUser |
| `/api/v1/citizen/my-payments/{payment_no}/` | GET | IsCitizenUser |
| `/api/v1/citizen/my-payments/{payment_no}/receipt/` | GET | IsCitizenUser |
| `/api/v1/citizen/notifications/` | GET | IsCitizenUser |
| `/api/v1/citizen/notifications/{pk}/read/` | POST | IsCitizenUser |
| `/api/v1/citizen/pay/channels/` | GET | IsCitizenUser |
| `/api/v1/citizen/payments/` | GET | IsCitizenUser |
| `/api/v1/citizen/payments/{payment_no}/` | GET | IsCitizenUser |
| `/api/v1/citizen/payments/{payment_no}/receipt/` | GET | IsCitizenUser |
| `/api/v1/citizen/vehicles/` | GET | IsCitizenUser |
| `/api/v1/citizen/vehicles/{pk}/drivers/` | GET | IsCitizenUser |
| `/api/v1/citizen/vehicles/{pk}/fitness-renewal/` | GET | IsCitizenUser |
| `/api/v1/citizen/vehicles/{pk}/fitness-renewal/` | POST | IsCitizenUser |
| `/api/v1/citizen/vehicles/{pk}/requests/` | POST | IsCitizenUser |
| `/api/v1/citizen/vehicles/{pk}/ride-drivers/` | GET | IsCitizenUser |
| `/api/v1/citizen/vehicles/{pk}/ride-drivers/{link_id}/` | DELETE | IsCitizenUser |
| `/api/v1/citizen/vehicles/{pk}/service-requests/` | POST | IsCitizenUser |
| `/api/v1/citizen/vehicles/{pk}/{kind}/` | GET | IsCitizenUser |
| `/api/v1/citizen/wards/` | GET | IsCitizenUser |
| `/api/v1/citizen/zones/` | GET | IsCitizenUser |

### compliance

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/compliance/annual-cycles/` | GET | `page.vehicles` |
| `/api/v1/compliance/annual-cycles/{pk}/` | GET | `page.vehicles` |
| `/api/v1/compliance/annual-cycles/{pk}/waive/` | POST | `cycle.waive` |
| `/api/v1/compliance/certificates/` | GET | `page.fitness` |
| `/api/v1/compliance/certificates/{pk}/` | GET | `page.fitness` |
| `/api/v1/compliance/certificates/{pk}/countersign/` | POST | `fitness.countersign` |
| `/api/v1/compliance/certificates/{pk}/pdf/` | GET | `page.fitness` |
| `/api/v1/compliance/certificates/{pk}/refuse/` | POST | `fitness.countersign` |
| `/api/v1/compliance/certificates/{pk}/revoke/` | POST | `fitness.countersign` |
| `/api/v1/compliance/checklists/` | GET | `page.fitness` or `inspection.record` |
| `/api/v1/compliance/checklists/` | POST | `settings.police.fitness` |
| `/api/v1/compliance/checklists/centres/` | GET | `page.fitness` or `inspection.record` |
| `/api/v1/compliance/checklists/{pk}/` | GET | `page.fitness` or `inspection.record` |
| `/api/v1/compliance/dues/` | GET | `page.revenue` |
| `/api/v1/compliance/dues/summary/` | GET | `page.revenue` |
| `/api/v1/compliance/inspections/` | GET | `page.fitness` |
| `/api/v1/compliance/inspections/` | POST | `inspection.record` |
| `/api/v1/compliance/inspections/{pk}/` | GET | `page.fitness` |
| `/api/v1/compliance/inspections/{pk}/chip-check/` | POST | `inspection.record` |
| `/api/v1/compliance/inspections/{pk}/complete/` | POST | `inspection.record` |
| `/api/v1/compliance/inspections/{pk}/context/` | GET | `page.fitness` |
| `/api/v1/compliance/inspections/{pk}/defect-notice/` | GET | `page.fitness` |
| `/api/v1/compliance/inspections/{pk}/reinspect/` | POST | `inspection.record` |
| `/api/v1/compliance/inspections/{pk}/results/` | PUT | `inspection.record` |
| `/api/v1/compliance/inspections/{pk}/verification/` | PUT | `inspection.record` |

### core

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/core/appearance/` | GET | public |
| `/api/v1/core/appearance/themes/` | GET | `appearance.manage` |
| `/api/v1/core/appearance/themes/{style}/draft/` | PUT | `appearance.manage` |
| `/api/v1/core/appearance/themes/{style}/history/` | GET | `appearance.manage` |
| `/api/v1/core/appearance/themes/{style}/publish/` | POST | `appearance.publish` |
| `/api/v1/core/appearance/themes/{style}/restore/` | POST | `appearance.manage` |
| `/api/v1/core/audit-logs/` | GET | `audit.view` |
| `/api/v1/core/audit-logs/{pk}/` | GET | `audit.view` |
| `/api/v1/core/calendar/` | GET | `page.settings` |
| `/api/v1/core/calendar/import/` | POST | `settings.rules_manage` |
| `/api/v1/core/calendar/working-days/` | GET | `page.settings` |
| `/api/v1/core/calendar/{day}/` | PUT | `settings.rules_manage` |
| `/api/v1/core/calendar/{day}/` | DELETE | `settings.rules_manage` |
| `/api/v1/core/city/` | GET | public |
| `/api/v1/core/city/logo/` | GET | public |
| `/api/v1/core/csp-headers/` | GET | public |
| `/api/v1/core/csp-report/` | POST | public |
| `/api/v1/core/files/` | POST | `file.upload` |
| `/api/v1/core/files/{pk}/url/` | GET | IsAuthenticated |
| `/api/v1/core/rules/` | GET | `page.settings` |
| `/api/v1/core/rules/schemas/` | GET | `page.settings` |
| `/api/v1/core/rules/versions/{pk}/` | PATCH | `settings.rules_manage` |
| `/api/v1/core/rules/versions/{pk}/` | DELETE | `settings.rules_manage` |
| `/api/v1/core/rules/{code}/history/` | GET | `page.settings` |
| `/api/v1/core/rules/{code}/versions/` | POST | `settings.rules_manage` |
| `/api/v1/core/settings/` | GET | IsAuthenticated; only the settings whose own permission the user holds |
| `/api/v1/core/settings/{key}/history/` | GET | IsAuthenticated; also the setting's own permission |
| `/api/v1/core/settings/{key}/versions/` | POST | IsAuthenticated; also the setting's own permission |

### docs

| Path | Method | Access |
| --- | --- | --- |
| `/api/docs/` | GET | public |

### driving

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/driving/applications/{pk}/permit/` | GET | `page.applications` |
| `/api/v1/driving/citizen/options/` | GET | IsCitizenUser |
| `/api/v1/driving/counter/applications/` | GET | `application.create_counter` |
| `/api/v1/driving/counter/applications/` | POST | `application.create_counter` |
| `/api/v1/driving/counter/applications/{pk}/documents/` | POST | `application.create_counter` |
| `/api/v1/driving/counter/applications/{pk}/submit/` | POST | `application.create_counter` |
| `/api/v1/driving/exam/applications/` | GET | `page.checklists` or `checklist.fill` or `appointment.schedule` |
| `/api/v1/driving/exam/applications/{pk}/` | GET | `page.checklists` or `checklist.fill` or `appointment.schedule` |
| `/api/v1/driving/exam/applications/{pk}/absence/` | POST | `checklist.fill` |
| `/api/v1/driving/exam/applications/{pk}/attempt/` | POST | `checklist.fill` |
| `/api/v1/driving/exam/applications/{pk}/book/` | POST | `appointment.schedule` |
| `/api/v1/driving/exam/applications/{pk}/cancel/` | POST | `appointment.schedule` |
| `/api/v1/driving/options/` | GET | `page.applications` |
| `/api/v1/driving/verification/{pk}/` | GET | `page.applications` |

### enforcement

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/enforcement/accidents/` | GET | `accident.manage` or `accident.record` or `case.view` |
| `/api/v1/enforcement/accidents/` | POST | `accident.record` |
| `/api/v1/enforcement/accidents/options/` | GET | `accident.record` |
| `/api/v1/enforcement/accidents/search/` | POST | `accident.record` |
| `/api/v1/enforcement/accidents/vehicle-info/` | POST | `accident.record` |
| `/api/v1/enforcement/accidents/{pk}/` | GET | `accident.manage` or `accident.record` or `case.view` |
| `/api/v1/enforcement/accidents/{pk}/attach-files/` | POST | `accident.record` |
| `/api/v1/enforcement/accidents/{pk}/status/` | POST | `accident.manage` |
| `/api/v1/enforcement/cases/` | GET | `case.manage` or `case.view` |
| `/api/v1/enforcement/cases/` | POST | `violation.record` |
| `/api/v1/enforcement/cases/file/` | POST | `violation.record` |
| `/api/v1/enforcement/cases/options/` | GET | `violation.record` |
| `/api/v1/enforcement/cases/preview/` | POST | `violation.record` |
| `/api/v1/enforcement/cases/search/` | POST | `violation.record` |
| `/api/v1/enforcement/cases/{pk}/` | GET | `case.manage` or `case.view` |
| `/api/v1/enforcement/cases/{pk}/attach-evidence/` | POST | `violation.record` |
| `/api/v1/enforcement/cases/{pk}/forward-to-court/` | POST | `case.manage` |
| `/api/v1/enforcement/cases/{pk}/settle/` | POST | `case.manage` |
| `/api/v1/enforcement/cases/{pk}/withdraw/` | POST | `case.manage` |
| `/api/v1/enforcement/evidence/` | GET | `case.manage` or `case.view` |
| `/api/v1/enforcement/evidence/{pk}/` | GET | `case.manage` or `case.view` |
| `/api/v1/enforcement/history/` | GET | `case.manage` or `case.view` or `accident.manage` or `accident.record` |
| `/api/v1/enforcement/offence-types/` | GET | `page.enforcement` or `settings.police.enforcement` |
| `/api/v1/enforcement/offence-types/` | POST | `settings.police.enforcement` |
| `/api/v1/enforcement/offence-types/{pk}/` | GET | `page.enforcement` or `settings.police.enforcement` |
| `/api/v1/enforcement/offence-types/{pk}/` | PATCH | `settings.police.enforcement` |
| `/api/v1/enforcement/offence-types/{pk}/change-fine/` | POST | `settings.police.enforcement` |
| `/api/v1/enforcement/offence-types/{pk}/delete-fine/` | POST | `settings.police.enforcement` |
| `/api/v1/enforcement/offence-types/{pk}/versions/` | GET | `settings.police.enforcement` |

### finance

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/finance/callbacks/{channel}/` | POST | public |
| `/api/v1/finance/channels/` | GET | `page.revenue` |
| `/api/v1/finance/counter-days/` | GET | `payment.record_counter` |
| `/api/v1/finance/counter-days/close/` | POST | `payment.record_counter` |
| `/api/v1/finance/counter-days/{pk}/verify/` | POST | `reconciliation.manage` |
| `/api/v1/finance/fee-types/` | GET | `page.settings` |
| `/api/v1/finance/fee-types/versions/{pk}/` | PATCH | `settings.fees_manage` |
| `/api/v1/finance/fee-types/versions/{pk}/` | DELETE | `settings.fees_manage` |
| `/api/v1/finance/fee-types/{code}/versions/` | GET | `page.settings` |
| `/api/v1/finance/fee-types/{code}/versions/` | POST | `settings.fees_manage` |
| `/api/v1/finance/fees/quote/` | GET | `page.settings` or `page.revenue` |
| `/api/v1/finance/invoices/` | GET | `page.revenue` |
| `/api/v1/finance/invoices/` | POST | `invoice.create` |
| `/api/v1/finance/invoices/search/` | POST | `page.revenue` |
| `/api/v1/finance/invoices/{pk}/` | GET | `page.revenue` |
| `/api/v1/finance/invoices/{pk}/cancel/` | POST | `invoice.cancel` |
| `/api/v1/finance/invoices/{pk}/mock-pay/` | POST | `payment.record_counter` or `inspection.record` |
| `/api/v1/finance/invoices/{pk}/pay/` | POST | `payment.record_counter` |
| `/api/v1/finance/invoices/{pk}/pdf/` | GET | `page.revenue` |
| `/api/v1/finance/mock-gateway/checkout/{payment_no}/` | GET | public |
| `/api/v1/finance/mock-gateway/checkout/{payment_no}/` | POST | public |
| `/api/v1/finance/mushak-settings/` | GET | `page.settings` or `finance.mushak_view` |
| `/api/v1/finance/mushak-settings/` | PUT | `finance.tax_manage` |
| `/api/v1/finance/mushak/` | GET | `finance.mushak_view` |
| `/api/v1/finance/mushak/export/` | GET | `finance.mushak_view` |
| `/api/v1/finance/mushak/{pk}/` | GET | `finance.mushak_view` |
| `/api/v1/finance/mushak/{pk}/cancel/` | POST | `finance.mushak_cancel` |
| `/api/v1/finance/mushak/{pk}/pdf/` | GET | `finance.mushak_view` |
| `/api/v1/finance/mushak/{pk}/regenerate/` | POST | `finance.mushak_cancel` |
| `/api/v1/finance/payees/` | GET | `page.revenue` |
| `/api/v1/finance/payments/` | GET | `page.revenue` |
| `/api/v1/finance/payments/bank-deposit/` | POST | `payment.record_counter` |
| `/api/v1/finance/payments/counter/` | POST | `payment.record_counter` |
| `/api/v1/finance/payments/pay-order/` | POST | `payment.record_counter` |
| `/api/v1/finance/payments/{pk}/` | GET | `page.revenue` |
| `/api/v1/finance/payments/{pk}/requery/` | POST | `payment.record_counter` or `reconciliation.manage` |
| `/api/v1/finance/payments/{pk}/reverse/` | POST | `payment.reverse` |
| `/api/v1/finance/payments/{pk}/verify/` | POST | `payment.record_counter` or `reconciliation.manage`; both are needed: `payment.record_counter` and `reconciliation.manage` |
| `/api/v1/finance/quote/` | POST | `page.settings` or `page.revenue` or `invoice.create` |
| `/api/v1/finance/receipts/{pk}/pdf/` | GET | `page.revenue` |
| `/api/v1/finance/reconciliations/` | GET | `reconciliation.manage` |
| `/api/v1/finance/reconciliations/` | POST | `reconciliation.manage` |
| `/api/v1/finance/reconciliations/lines/{pk}/resolve/` | POST | `reconciliation.manage` |
| `/api/v1/finance/reconciliations/{pk}/` | GET | `reconciliation.manage` |
| `/api/v1/finance/refunds/` | GET | `page.revenue` |
| `/api/v1/finance/refunds/request/` | POST | `payment.record_counter` |
| `/api/v1/finance/refunds/{pk}/decide/` | POST | `finance.refund_decide` |
| `/api/v1/finance/refunds/{pk}/payout/` | POST | `reconciliation.manage` |
| `/api/v1/finance/return/{channel}/` | GET | public |
| `/api/v1/finance/tax/` | GET | `page.settings` |
| `/api/v1/finance/tax/` | POST | `finance.tax_manage` |
| `/api/v1/finance/tax/preview/` | POST | `page.settings` |
| `/api/v1/finance/tax/versions/{pk}/` | DELETE | `finance.tax_manage` |
| `/api/v1/finance/vat-summary/` | GET | `finance.mushak_view` |

### fleet

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/fleet/card-settings/` | GET | `page.settings` or `settings.card_manage` |
| `/api/v1/fleet/card-settings/` | PUT | `settings.card_manage` |
| `/api/v1/fleet/card-settings/preview/` | POST | `page.settings` or `settings.card_manage` |
| `/api/v1/fleet/chassis-policy/` | GET | `chassis.view` or `chassis.manage` or `settings.dscc.chassis` |
| `/api/v1/fleet/chassis-policy/turn-all-off/` | POST | `settings.dscc.chassis` |
| `/api/v1/fleet/chassis-review/` | GET | `page.chassis_review` |
| `/api/v1/fleet/chassis-review/batches/` | GET | `page.chassis_review` |
| `/api/v1/fleet/chassis-review/decide/` | POST | `chassis.approve` |
| `/api/v1/fleet/chassis-review/verify/` | POST | `chassis.verify` |
| `/api/v1/fleet/chassis/` | GET | `chassis.view` |
| `/api/v1/fleet/chassis/` | POST | `chassis.manage` |
| `/api/v1/fleet/chassis/batches/` | GET | `chassis.import` |
| `/api/v1/fleet/chassis/batches/{batch_id}/rollback/` | POST | `chassis.import` |
| `/api/v1/fleet/chassis/import/` | POST | `chassis.import` |
| `/api/v1/fleet/chassis/settings/` | GET | `chassis.view` |
| `/api/v1/fleet/chassis/settings/` | PATCH | `chassis.view`; also `chassis.manage` |
| `/api/v1/fleet/chassis/template/` | GET | `chassis.view` |
| `/api/v1/fleet/chassis/{pk}/` | GET | `chassis.view` |
| `/api/v1/fleet/chassis/{pk}/` | PATCH | `chassis.manage` |
| `/api/v1/fleet/chassis/{pk}/` | DELETE | `chassis.manage` |
| `/api/v1/fleet/chassis/{pk}/block/` | POST | `chassis.manage` |
| `/api/v1/fleet/chassis/{pk}/photos/` | POST | `chassis.manage` |
| `/api/v1/fleet/chassis/{pk}/unblock/` | POST | `chassis.manage` |
| `/api/v1/fleet/chassis/{pk}/unfreeze/` | POST | `chassis.unfreeze` |
| `/api/v1/fleet/manufacturers/` | GET | `page.settings` or `chassis.manage` or `tags.allocate` |
| `/api/v1/fleet/manufacturers/` | POST | `settings.fleet_masters_manage` |
| `/api/v1/fleet/manufacturers/{pk}/` | PATCH | `settings.fleet_masters_manage` |
| `/api/v1/fleet/models/` | GET | `page.settings` or `chassis.manage` or `tags.allocate` or `page.vehicles` |
| `/api/v1/fleet/models/` | POST | `settings.fleet_masters_manage` |
| `/api/v1/fleet/models/{pk}/withdraw/` | POST | `settings.fleet_masters_manage` |
| `/api/v1/fleet/number-format/` | GET | `page.settings` or `settings.number_format_manage` |
| `/api/v1/fleet/number-format/` | PUT | `settings.number_format_manage` |
| `/api/v1/fleet/number-format/preview/` | POST | `page.settings` or `settings.number_format_manage` |
| `/api/v1/fleet/plate-settings/` | GET | `page.settings` or `settings.plate_manage` |
| `/api/v1/fleet/plate-settings/` | PUT | `settings.plate_manage` |
| `/api/v1/fleet/plate-settings/preview/` | POST | `page.settings` or `settings.plate_manage` |
| `/api/v1/fleet/portal/batches/` | GET | `page.manufacturer` |
| `/api/v1/fleet/portal/batches/import/` | POST | `manufacturer.chassis_manage` |
| `/api/v1/fleet/portal/batches/{pk}/` | GET | `page.manufacturer` |
| `/api/v1/fleet/portal/chassis/` | GET | `page.manufacturer` |
| `/api/v1/fleet/portal/chassis/` | POST | `manufacturer.chassis_manage` |
| `/api/v1/fleet/portal/chassis/submit/` | POST | `manufacturer.chassis_manage` |
| `/api/v1/fleet/portal/chassis/{pk}/` | GET | `page.manufacturer` |
| `/api/v1/fleet/portal/chassis/{pk}/` | PATCH | `manufacturer.chassis_manage` |
| `/api/v1/fleet/portal/chassis/{pk}/` | DELETE | `manufacturer.chassis_manage` |
| `/api/v1/fleet/portal/chassis/{pk}/photos/` | POST | `manufacturer.chassis_manage` |
| `/api/v1/fleet/portal/chassis/{pk}/sale-code/` | POST | `manufacturer.sales` |
| `/api/v1/fleet/portal/chassis/{pk}/sale-invoice/` | GET | `manufacturer.sales` |
| `/api/v1/fleet/portal/chassis/{pk}/sale/` | POST | `manufacturer.sales` |
| `/api/v1/fleet/portal/me/` | GET | `page.manufacturer` |
| `/api/v1/fleet/portal/models/` | GET | `page.manufacturer` |
| `/api/v1/fleet/portal/template/` | GET | `page.manufacturer` |
| `/api/v1/fleet/registrations/` | GET | `page.vehicles` |
| `/api/v1/fleet/registrations/{pk}/` | GET | `page.vehicles` |
| `/api/v1/fleet/registrations/{pk}/blue-book-pdf/` | GET | `registration.issue_documents` |
| `/api/v1/fleet/registrations/{pk}/card-fee-invoice/` | POST | `registration.print_card` |
| `/api/v1/fleet/registrations/{pk}/card-owner-photo/` | POST | `registration.print_card` |
| `/api/v1/fleet/registrations/{pk}/card-pdf/` | GET | `registration.print_card` |
| `/api/v1/fleet/registrations/{pk}/card-reprint-defect/` | POST | `card.reprint_defect` |
| `/api/v1/fleet/registrations/{pk}/card-status/` | GET | `registration.print_card` |
| `/api/v1/fleet/registrations/{pk}/fitness-renewal/` | GET | `page.vehicles` |
| `/api/v1/fleet/registrations/{pk}/fitness-renewal/` | POST | `page.vehicles`; also `application.create_counter` |
| `/api/v1/fleet/registrations/{pk}/handover/` | GET | `registration.handover` |
| `/api/v1/fleet/registrations/{pk}/handover/cancel/` | POST | `registration.handover` |
| `/api/v1/fleet/registrations/{pk}/handover/resend/` | POST | `registration.handover` |
| `/api/v1/fleet/registrations/{pk}/handover/start/` | POST | `registration.handover` |
| `/api/v1/fleet/registrations/{pk}/handover/verify/` | POST | `registration.handover` |
| `/api/v1/fleet/registrations/{pk}/history/` | GET | `page.vehicles` |
| `/api/v1/fleet/registrations/{pk}/plate-pdf/` | GET | `registration.print_plate` |
| `/api/v1/fleet/registrations/{pk}/print-card/` | POST | `registration.print_card` |
| `/api/v1/fleet/registrations/{pk}/print-fee-invoice/` | POST | `registration.print_plate` |
| `/api/v1/fleet/registrations/{pk}/print-plate/` | POST | `registration.print_plate` |
| `/api/v1/fleet/registrations/{pk}/print-status/` | GET | `registration.print_plate` |
| `/api/v1/fleet/registrations/{pk}/regenerate/` | POST | `registration.issue_documents` |
| `/api/v1/fleet/registrations/{pk}/reinstate/` | POST | `registration.suspend` |
| `/api/v1/fleet/registrations/{pk}/reissue-qr/` | POST | `registration.issue_documents` |
| `/api/v1/fleet/registrations/{pk}/requests/` | POST | `page.vehicles`; also the permission of the request type (`registration.transfer`, …) |
| `/api/v1/fleet/registrations/{pk}/service-requests/` | POST | `application.create_counter` |
| `/api/v1/fleet/registrations/{pk}/suspend/` | POST | `registration.suspend` or `registration.suspend_for_case` |
| `/api/v1/fleet/vehicles/` | GET | `page.vehicles` |
| `/api/v1/fleet/vehicles/` | POST | `vehicle.manage` |
| `/api/v1/fleet/vehicles/check-duplicates/` | GET | `page.vehicles` or `vehicle.manage` |
| `/api/v1/fleet/vehicles/{pk}/` | GET | `page.vehicles` |
| `/api/v1/fleet/vehicles/{pk}/` | PATCH | `vehicle.manage` |
| `/api/v1/fleet/vehicles/{pk}/assign-driver/` | POST | `vehicle.manage` |
| `/api/v1/fleet/vehicles/{pk}/assign-garage/` | POST | `vehicle.manage` |
| `/api/v1/fleet/vehicles/{pk}/batteries/` | GET | `page.vehicles` |
| `/api/v1/fleet/vehicles/{pk}/end-assignment/` | POST | `vehicle.manage` |
| `/api/v1/fleet/vehicles/{pk}/photos/` | GET | `page.vehicles` |
| `/api/v1/fleet/vehicles/{pk}/photos/` | POST | `vehicle.manage` |
| `/api/v1/fleet/vehicles/{pk}/profile/` | GET | `page.vehicles` or `page.fitness` or `page.enforcement` |
| `/api/v1/fleet/vehicles/{pk}/replace-battery/` | POST | `vehicle.manage` |
| `/api/v1/fleet/vehicles/{pk}/timeline/` | GET | `page.vehicles` or `page.fitness` or `page.enforcement` |

### garage

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/garage/citizen/options/` | GET | IsCitizenUser |
| `/api/v1/garage/counter/applications/` | GET | `application.create_counter` |
| `/api/v1/garage/counter/applications/` | POST | `application.create_counter` |
| `/api/v1/garage/counter/applications/{pk}/documents/` | POST | `application.create_counter` |
| `/api/v1/garage/counter/applications/{pk}/form/` | POST | `application.create_counter` |
| `/api/v1/garage/counter/applications/{pk}/submit/` | POST | `application.create_counter` |
| `/api/v1/garage/options/` | GET | `page.applications` |
| `/api/v1/garage/site-visit/applications/` | GET | `page.applications` |
| `/api/v1/garage/verification/{pk}/` | GET | `page.applications` |

### geo

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/geo/admin-zones/` | GET | `page.map` or `page.settings` |
| `/api/v1/geo/admin-zones/` | POST | `settings.geo_manage` |
| `/api/v1/geo/admin-zones/geojson/` | GET | `page.map` or `page.settings` |
| `/api/v1/geo/admin-zones/{pk}/` | GET | `page.map` or `page.settings` |
| `/api/v1/geo/admin-zones/{pk}/` | PUT | `settings.geo_manage` |
| `/api/v1/geo/admin-zones/{pk}/` | PATCH | `settings.geo_manage` |
| `/api/v1/geo/areas/` | GET | `page.map` or `page.settings` |
| `/api/v1/geo/areas/` | POST | `geo.area_manage` |
| `/api/v1/geo/areas/batches/` | GET | `geo.area_manage` |
| `/api/v1/geo/areas/batches/{batch_id}/rollback/` | POST | `geo.area_manage` |
| `/api/v1/geo/areas/geojson/` | GET | `page.map` or `page.settings` |
| `/api/v1/geo/areas/import/` | POST | `geo.area_manage` |
| `/api/v1/geo/areas/template/` | GET | `page.map` or `page.settings` |
| `/api/v1/geo/areas/unlisted/` | GET | `geo.area_add_unlisted` or `geo.area_manage` |
| `/api/v1/geo/areas/unlisted/{pk}/add/` | POST | `geo.area_add_unlisted` or `geo.area_manage` |
| `/api/v1/geo/areas/unlisted/{pk}/dismiss/` | POST | `geo.area_add_unlisted` or `geo.area_manage` |
| `/api/v1/geo/areas/{pk}/` | GET | `page.map` or `page.settings` |
| `/api/v1/geo/areas/{pk}/` | PUT | `geo.area_manage` |
| `/api/v1/geo/areas/{pk}/` | PATCH | `geo.area_manage` |
| `/api/v1/geo/charging-points/` | GET | `page.garages` or `page.map` |
| `/api/v1/geo/charging-points/` | POST | `garage.manage` |
| `/api/v1/geo/charging-points/geojson/` | GET | `page.garages` or `page.map` |
| `/api/v1/geo/charging-points/{pk}/` | GET | `page.garages` or `page.map` |
| `/api/v1/geo/charging-points/{pk}/` | PATCH | `garage.manage` |
| `/api/v1/geo/charging-points/{pk}/status/` | POST | `garage.manage` |
| `/api/v1/geo/garages/` | GET | `page.garages` or `page.map` |
| `/api/v1/geo/garages/` | POST | `garage.manage` |
| `/api/v1/geo/garages/geojson/` | GET | `page.garages` or `page.map` |
| `/api/v1/geo/garages/{pk}/` | GET | `page.garages` or `page.map` |
| `/api/v1/geo/garages/{pk}/` | PATCH | `garage.manage` |
| `/api/v1/geo/garages/{pk}/status/` | POST | `garage.manage` |
| `/api/v1/geo/garages/{pk}/vehicles/` | GET | `page.garages` or `page.map` |
| `/api/v1/geo/lookup/areas/` | GET | IsAuthenticated |
| `/api/v1/geo/lookup/wards/` | GET | IsAuthenticated |
| `/api/v1/geo/op-zones/` | GET | `page.map` or `page.settings` or `page.dashboard` or `page.zone_dashboard` |
| `/api/v1/geo/op-zones/geojson/` | GET | `page.map` or `page.settings` or `page.dashboard` or `page.zone_dashboard` |
| `/api/v1/geo/op-zones/{pk}/` | GET | `page.map` or `page.settings` |
| `/api/v1/geo/op-zones/{pk}/` | PUT | `settings.geo_manage` |
| `/api/v1/geo/op-zones/{pk}/` | PATCH | `settings.geo_manage` |
| `/api/v1/geo/parking-areas/` | GET | `page.garages` or `page.map` |
| `/api/v1/geo/parking-areas/` | POST | `garage.manage` |
| `/api/v1/geo/parking-areas/geojson/` | GET | `page.garages` or `page.map` |
| `/api/v1/geo/parking-areas/{pk}/` | GET | `page.garages` or `page.map` |
| `/api/v1/geo/parking-areas/{pk}/` | PATCH | `garage.manage` |
| `/api/v1/geo/parking-areas/{pk}/status/` | POST | `garage.manage` |
| `/api/v1/geo/restricted-roads/` | GET | `page.map` or `page.settings` |
| `/api/v1/geo/restricted-roads/` | POST | `settings.geo_manage` |
| `/api/v1/geo/restricted-roads/geojson/` | GET | `page.map` or `page.settings` |
| `/api/v1/geo/restricted-roads/{pk}/` | GET | `page.map` or `page.settings` |
| `/api/v1/geo/restricted-roads/{pk}/` | PUT | `settings.geo_manage` |
| `/api/v1/geo/restricted-roads/{pk}/` | PATCH | `settings.geo_manage` |
| `/api/v1/geo/routes/` | GET | `page.map` or `page.settings` |
| `/api/v1/geo/routes/` | POST | `settings.geo_manage` |
| `/api/v1/geo/routes/geojson/` | GET | `page.map` or `page.settings` |
| `/api/v1/geo/routes/{pk}/` | GET | `page.map` or `page.settings` |
| `/api/v1/geo/routes/{pk}/` | PUT | `settings.geo_manage` |
| `/api/v1/geo/routes/{pk}/` | PATCH | `settings.geo_manage` |
| `/api/v1/geo/slow-areas/` | GET | `page.map` or `page.settings` |
| `/api/v1/geo/slow-areas/` | POST | `settings.geo_manage` |
| `/api/v1/geo/slow-areas/geojson/` | GET | `page.map` or `page.settings` |
| `/api/v1/geo/slow-areas/{pk}/` | GET | `page.map` or `page.settings` |
| `/api/v1/geo/slow-areas/{pk}/` | PUT | `settings.geo_manage` |
| `/api/v1/geo/slow-areas/{pk}/` | PATCH | `settings.geo_manage` |
| `/api/v1/geo/wards/` | GET | `page.map` or `page.settings` or `page.dashboard` or `page.zone_dashboard` or `page.licences` |
| `/api/v1/geo/wards/assign/` | POST | `settings.geo_manage` |
| `/api/v1/geo/wards/geojson/` | GET | `page.map` or `page.settings` |
| `/api/v1/geo/wards/{pk}/` | GET | `page.map` or `page.settings` |
| `/api/v1/geo/wards/{pk}/` | PUT | `settings.geo_manage` |
| `/api/v1/geo/wards/{pk}/` | PATCH | `settings.geo_manage` |
| `/api/v1/geo/wards/{pk}/areas/bulk-text/` | POST | `geo.area_manage` |
| `/api/v1/geo/wards/{pk}/areas/text/` | GET | `geo.area_manage` |

### health

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/health/` | GET | public |
| `/api/v1/health/live/` | GET | public |

### homepage

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/homepage/blocks/{block_id}/` | PATCH | `homepage.manage` |
| `/api/v1/homepage/blocks/{block_id}/` | DELETE | `homepage.manage` |
| `/api/v1/homepage/media/` | POST | `homepage.manage` |
| `/api/v1/homepage/media/{media_id}/` | PATCH | `homepage.manage` |
| `/api/v1/homepage/media/{media_id}/` | DELETE | `homepage.manage` |
| `/api/v1/homepage/notices/` | POST | `homepage.manage` |
| `/api/v1/homepage/notices/{notice_id}/` | PATCH | `homepage.manage` |
| `/api/v1/homepage/notices/{notice_id}/` | DELETE | `homepage.manage` |
| `/api/v1/homepage/overview/` | GET | `homepage.manage` |
| `/api/v1/homepage/pages/` | POST | `homepage.manage` |
| `/api/v1/homepage/pages/reorder/` | POST | `homepage.manage` |
| `/api/v1/homepage/pages/{page_id}/` | PATCH | `homepage.manage` |
| `/api/v1/homepage/pages/{page_id}/` | DELETE | `homepage.manage` |
| `/api/v1/homepage/pages/{page_id}/blocks/` | POST | `homepage.manage` |
| `/api/v1/homepage/pages/{page_id}/blocks/reorder/` | POST | `homepage.manage` |
| `/api/v1/homepage/preview/` | POST | `homepage.manage` |
| `/api/v1/homepage/restore/` | POST | `homepage.publish` |
| `/api/v1/homepage/site/` | PUT | `homepage.manage` |
| `/api/v1/homepage/versions/` | GET | `homepage.manage` |
| `/api/v1/homepage/versions/` | POST | `homepage.publish` |

### iam

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/iam/act-as/citizens/` | GET | IsAuthenticated |
| `/api/v1/iam/act-as/manufacturers/` | GET | IsAuthenticated |
| `/api/v1/iam/citizen-accounts/` | GET | `page.citizen_accounts` |
| `/api/v1/iam/citizen-accounts/export/` | GET | `page.citizen_accounts` |
| `/api/v1/iam/citizen-accounts/search/` | POST | `page.citizen_accounts` |
| `/api/v1/iam/citizen-accounts/{pk}/` | GET | `page.citizen_accounts` |
| `/api/v1/iam/citizen-accounts/{pk}/applications/` | GET | `page.citizen_accounts` |
| `/api/v1/iam/citizen-accounts/{pk}/cases/` | GET | `page.citizen_accounts` |
| `/api/v1/iam/citizen-accounts/{pk}/edit-login/` | POST | `citizen_account.edit_login` |
| `/api/v1/iam/citizen-accounts/{pk}/edit-profile/` | POST | `citizen_account.edit_profile` |
| `/api/v1/iam/citizen-accounts/{pk}/history/` | GET | `page.citizen_accounts` |
| `/api/v1/iam/citizen-accounts/{pk}/invoices/` | GET | `page.citizen_accounts` |
| `/api/v1/iam/citizen-accounts/{pk}/licences/` | GET | `page.citizen_accounts` |
| `/api/v1/iam/citizen-accounts/{pk}/lock/` | POST | `citizen_account.lock` |
| `/api/v1/iam/citizen-accounts/{pk}/logout/` | POST | `citizen_account.logout` |
| `/api/v1/iam/citizen-accounts/{pk}/messages/` | GET | `page.citizen_accounts` |
| `/api/v1/iam/citizen-accounts/{pk}/payments/` | GET | `page.citizen_accounts` |
| `/api/v1/iam/citizen-accounts/{pk}/relink/` | POST | `citizen_account.relink` |
| `/api/v1/iam/citizen-accounts/{pk}/reset-link/` | POST | `citizen_account.reset_password` |
| `/api/v1/iam/citizen-accounts/{pk}/sms/` | GET | `page.citizen_accounts` |
| `/api/v1/iam/citizen-accounts/{pk}/temporary-password/` | POST | `citizen_account.set_password` |
| `/api/v1/iam/citizen-accounts/{pk}/unlock/` | POST | `citizen_account.lock` |
| `/api/v1/iam/citizen-accounts/{pk}/vehicles/` | GET | `page.citizen_accounts` |
| `/api/v1/iam/login-events/` | GET | `audit.view` |
| `/api/v1/iam/me/` | GET | IsAuthenticated |
| `/api/v1/iam/me/contact/code/` | POST | IsAuthenticated |
| `/api/v1/iam/me/contact/confirm/` | POST | IsAuthenticated |
| `/api/v1/iam/me/preferences/` | GET | IsAuthenticated |
| `/api/v1/iam/me/preferences/` | PATCH | IsAuthenticated |
| `/api/v1/iam/me/profile/` | GET | IsAuthenticated |
| `/api/v1/iam/me/profile/` | PATCH | IsAuthenticated |
| `/api/v1/iam/me/profile/photo/` | PUT | IsAuthenticated |
| `/api/v1/iam/offices/` | GET | `page.settings` or `page.users` |
| `/api/v1/iam/offices/` | POST | `settings.geo_manage` |
| `/api/v1/iam/offices/{pk}/` | GET | `page.settings` or `page.users` |
| `/api/v1/iam/offices/{pk}/` | PUT | `settings.geo_manage` |
| `/api/v1/iam/offices/{pk}/` | PATCH | `settings.geo_manage` |
| `/api/v1/iam/organisations/` | GET | `page.users` or `page.roles` |
| `/api/v1/iam/organisations/` | POST | `org.manage` |
| `/api/v1/iam/organisations/{pk}/` | GET | `page.users` or `page.roles` |
| `/api/v1/iam/organisations/{pk}/` | PUT | `org.manage` |
| `/api/v1/iam/organisations/{pk}/` | PATCH | `org.manage` |
| `/api/v1/iam/permissions/` | GET | `page.roles` |
| `/api/v1/iam/roles/` | GET | `page.roles` |
| `/api/v1/iam/roles/` | POST | `role.manage` |
| `/api/v1/iam/roles/{pk}/` | GET | `page.roles` |
| `/api/v1/iam/roles/{pk}/` | PUT | `role.manage` |
| `/api/v1/iam/roles/{pk}/` | PATCH | `role.manage` |
| `/api/v1/iam/roles/{pk}/` | DELETE | `role.manage` |
| `/api/v1/iam/roles/{pk}/permissions/` | GET | `page.roles` |
| `/api/v1/iam/roles/{pk}/permissions/` | PUT | `role.manage` |
| `/api/v1/iam/signatory/` | GET | `settings.signatory_manage` or `page.settings` |
| `/api/v1/iam/signatory/` | PUT | `settings.signatory_manage` |
| `/api/v1/iam/users/` | GET | `page.users` |
| `/api/v1/iam/users/` | POST | `user.manage` |
| `/api/v1/iam/users/{pk}/` | GET | `page.users` |
| `/api/v1/iam/users/{pk}/` | PUT | `user.manage` |
| `/api/v1/iam/users/{pk}/` | PATCH | `user.manage` |
| `/api/v1/iam/users/{pk}/disable/` | POST | `user.manage` |
| `/api/v1/iam/users/{pk}/enable/` | POST | `user.manage` |
| `/api/v1/iam/users/{pk}/postings/` | GET | `page.users` or `staff.manage_profiles` |
| `/api/v1/iam/users/{pk}/postings/` | POST | `staff.manage_profiles` |
| `/api/v1/iam/users/{pk}/profile/` | GET | `page.users` or `staff.manage_profiles` |
| `/api/v1/iam/users/{pk}/profile/` | PATCH | `staff.manage_profiles` |
| `/api/v1/iam/users/{pk}/profile/photo/` | PUT | `staff.manage_profiles` |
| `/api/v1/iam/users/{pk}/profile/signature/` | PUT | `staff.manage_profiles` |
| `/api/v1/iam/users/{pk}/profile/signature/` | DELETE | `staff.manage_profiles` |
| `/api/v1/iam/users/{pk}/resend-setup/` | POST | `user.reset_password` |
| `/api/v1/iam/users/{pk}/reset-password/` | POST | `user.reset_password` |
| `/api/v1/iam/users/{pk}/roles/` | GET | `page.users` |
| `/api/v1/iam/users/{pk}/roles/` | POST | `user.manage` |
| `/api/v1/iam/users/{pk}/roles/{assignment_id}/` | PATCH | `user.manage` |
| `/api/v1/iam/users/{pk}/roles/{assignment_id}/` | DELETE | `user.manage` |

### licensing

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/licensing/applications/{pk}/options/` | GET | `page.appointments` or `appointment.schedule` or `page.checklists` or `checklist.fill` |
| `/api/v1/licensing/appointment-officers/` | GET | `appointment.schedule` |
| `/api/v1/licensing/appointment-places/` | GET | `page.appointments` or `appointment.schedule` or `appointment.manage_places` |
| `/api/v1/licensing/appointment-places/` | POST | `appointment.manage_places` |
| `/api/v1/licensing/appointment-places/{pk}/` | PATCH | `appointment.manage_places` |
| `/api/v1/licensing/appointment-slots/` | GET | `page.appointments` or `appointment.schedule` or `appointment.manage_places` |
| `/api/v1/licensing/appointment-slots/bulk/` | POST | `appointment.manage_places` |
| `/api/v1/licensing/appointment-slots/{pk}/close/` | POST | `appointment.manage_places` |
| `/api/v1/licensing/appointment-slots/{pk}/reopen/` | POST | `appointment.manage_places` |
| `/api/v1/licensing/appointments/` | GET | `page.appointments` or `appointment.schedule` |
| `/api/v1/licensing/appointments/` | POST | `appointment.schedule` |
| `/api/v1/licensing/appointments/{pk}/` | GET | `page.appointments` or `appointment.schedule` |
| `/api/v1/licensing/appointments/{pk}/cancel/` | POST | `appointment.schedule` |
| `/api/v1/licensing/appointments/{pk}/outcome/` | POST | `appointment.schedule` |
| `/api/v1/licensing/appointments/{pk}/reschedule/` | POST | `appointment.schedule` |
| `/api/v1/licensing/checklist-runs/` | GET | `page.checklists` or `checklist.fill` |
| `/api/v1/licensing/checklist-runs/` | POST | `checklist.fill` |
| `/api/v1/licensing/checklist-runs/{pk}/` | GET | `page.checklists` or `checklist.fill` |
| `/api/v1/licensing/checklist-runs/{pk}/answers/` | PUT | `checklist.fill` |
| `/api/v1/licensing/checklist-runs/{pk}/pdf/` | GET | `page.checklists` or `checklist.fill` |
| `/api/v1/licensing/checklist-runs/{pk}/sign/` | POST | `checklist.fill` |
| `/api/v1/licensing/checklist-templates/` | GET | `page.checklists` or `checklist.fill` or `checklist.manage_templates` |
| `/api/v1/licensing/checklist-templates/` | POST | `checklist.manage_templates` |
| `/api/v1/licensing/checklist-templates/{pk}/` | GET | `page.checklists` or `checklist.fill` or `checklist.manage_templates` |
| `/api/v1/licensing/committee-candidates/` | GET | `committee.manage` |
| `/api/v1/licensing/committee-rounds/` | GET | `page.committee` or `page.applications` |
| `/api/v1/licensing/committee-rounds/{pk}/` | GET | `page.committee` or `page.applications` |
| `/api/v1/licensing/committee-rounds/{pk}/attachments/` | POST | `committee.secretary` |
| `/api/v1/licensing/committee-rounds/{pk}/close/` | POST | `committee.secretary` |
| `/api/v1/licensing/committee-rounds/{pk}/decide/` | POST | `committee.decide` |
| `/api/v1/licensing/committee-rounds/{pk}/minutes/` | GET | `page.committee` or `page.applications` |
| `/api/v1/licensing/committee-rounds/{pk}/visit-outcome/` | POST | `committee.secretary` |
| `/api/v1/licensing/committee-rounds/{pk}/visit/` | POST | `committee.secretary` |
| `/api/v1/licensing/committee-rounds/{pk}/vote/` | POST | `committee.vote` |
| `/api/v1/licensing/committees/` | GET | `committee.manage` |
| `/api/v1/licensing/committees/` | POST | `committee.manage` |
| `/api/v1/licensing/committees/{pk}/` | PATCH | `committee.manage` |
| `/api/v1/licensing/committees/{pk}/members/` | POST | `committee.manage` |
| `/api/v1/licensing/committees/{pk}/members/{seat}/end/` | POST | `committee.manage` |
| `/api/v1/licensing/licences/` | GET | `page.licences` |
| `/api/v1/licensing/licences/{pk}/` | GET | `page.licences` or `violation.record` |
| `/api/v1/licensing/licences/{pk}/cancel/` | POST | `licence.cancel` |
| `/api/v1/licensing/licences/{pk}/pdf/` | GET | `page.licences` |
| `/api/v1/licensing/licences/{pk}/reinstate/` | POST | `licence.reinstate` |
| `/api/v1/licensing/licences/{pk}/suspend/` | POST | `licence.suspend` |

### manufacturing

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/manufacturing/applications/{pk}/issue/` | GET | `manufacturer.issue_licence` |
| `/api/v1/manufacturing/applications/{pk}/issue/` | POST | `manufacturer.issue_licence` |
| `/api/v1/manufacturing/portal/applications/` | POST | `manufacturer.apply` |
| `/api/v1/manufacturing/portal/applications/options/` | GET | `page.manufacturer` |
| `/api/v1/manufacturing/portal/applications/overview/` | GET | `page.manufacturer` |
| `/api/v1/manufacturing/portal/applications/pay-channels/` | GET | `page.manufacturer` |
| `/api/v1/manufacturing/portal/applications/{pk}/` | GET | `page.manufacturer` |
| `/api/v1/manufacturing/portal/applications/{pk}/documents/` | POST | `manufacturer.apply` |
| `/api/v1/manufacturing/portal/applications/{pk}/form/` | PUT | `manufacturer.apply` |
| `/api/v1/manufacturing/portal/applications/{pk}/pay/` | POST | `manufacturer.apply` |
| `/api/v1/manufacturing/portal/applications/{pk}/submit/` | POST | `manufacturer.apply` |
| `/api/v1/manufacturing/portal/applications/{pk}/withdraw/` | POST | `manufacturer.apply` |
| `/api/v1/manufacturing/speedometers/` | GET | `page.speedometers` |
| `/api/v1/manufacturing/speedometers/` | POST | `speedometer.manage` |
| `/api/v1/manufacturing/speedometers/{pk}/` | GET | `page.speedometers` |
| `/api/v1/manufacturing/speedometers/{pk}/` | PATCH | `speedometer.manage` |

### mobile

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/mobile/cases/` | GET | `case.manage` or `case.view` or `violation.record` |
| `/api/v1/mobile/cases/` | POST | `violation.record` |
| `/api/v1/mobile/cases/preview/` | POST | `violation.record` |
| `/api/v1/mobile/cases/{pk}/` | GET | `case.manage` or `case.view` or `violation.record` |
| `/api/v1/mobile/dashboard/` | GET | `profile.view_via_qr` or `case.manage` or `case.view` or `violation.record` |
| `/api/v1/mobile/files/{pk}/` | GET | `page.vehicles` or `page.fitness` or `page.enforcement` or `page.owners` or `page.drivers` or `page.licences` or `violation.record` or `document.view` or `case.manage` or `case.view` or `violation.record` |
| `/api/v1/mobile/health/` | GET | public |
| `/api/v1/mobile/me/` | GET | IsAuthenticated |
| `/api/v1/mobile/offences/` | GET | `violation.record` |
| `/api/v1/mobile/profile/{kind}/{pk}/` | GET | `page.vehicles` or `page.fitness` or `page.enforcement` or `page.owners` or `page.drivers` or `page.licences` or `violation.record` |
| `/api/v1/mobile/scan/` | POST | `profile.view_via_qr` |
| `/api/v1/mobile/search/` | POST | `page.owners` or `page.drivers` or `page.vehicles` or `page.licences` or `violation.record` |
| `/api/v1/mobile/tasks/` | GET | `page.approvals` |
| `/api/v1/mobile/vehicles/{pk}/tags/` | GET | `tags.verify` |
| `/api/v1/mobile/vehicles/{pk}/tags/` | POST | `tags.verify` |
| `/api/v1/mobile/vehicles/{pk}/tags/simulate/` | POST | `tags.verify` |

### notify

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/notify/dev/sms-outbox/` | GET | `notification.log_view` |
| `/api/v1/notify/event-rules/` | GET | `notification.templates_manage` |
| `/api/v1/notify/event-rules/` | POST | `notification.templates_manage` |
| `/api/v1/notify/event-rules/{pk}/` | GET | `notification.templates_manage` |
| `/api/v1/notify/event-rules/{pk}/` | PUT | `notification.templates_manage` |
| `/api/v1/notify/event-rules/{pk}/` | PATCH | `notification.templates_manage` |
| `/api/v1/notify/matrix/` | GET | `notification.manage` |
| `/api/v1/notify/matrix/cell/` | PUT | `notification.manage` |
| `/api/v1/notify/me/` | GET | IsAuthenticated |
| `/api/v1/notify/me/devices/` | POST | IsAuthenticated |
| `/api/v1/notify/me/devices/remove/` | POST | IsAuthenticated |
| `/api/v1/notify/me/read-all/` | POST | IsAuthenticated |
| `/api/v1/notify/me/unread-count/` | GET | IsAuthenticated |
| `/api/v1/notify/me/{pk}/read/` | POST | IsAuthenticated |
| `/api/v1/notify/messages/` | GET | `notification.log_view` |
| `/api/v1/notify/messages/{pk}/` | GET | `notification.log_view` |
| `/api/v1/notify/messages/{pk}/resend/` | POST | `notification.log_view` |
| `/api/v1/notify/meta/` | GET | `notification.templates_manage` or `notification.log_view` |
| `/api/v1/notify/sms-messages/` | GET | `notification.sms_log_view` |
| `/api/v1/notify/sms-messages/{pk}/` | GET | `notification.sms_log_view` |
| `/api/v1/notify/templates/` | GET | `notification.templates_manage` |
| `/api/v1/notify/templates/` | POST | `notification.templates_manage` |
| `/api/v1/notify/templates/preview/` | POST | `notification.templates_manage` |
| `/api/v1/notify/templates/{pk}/` | GET | `notification.templates_manage` |
| `/api/v1/notify/templates/{pk}/` | PUT | `notification.templates_manage` |
| `/api/v1/notify/templates/{pk}/` | PATCH | `notification.templates_manage` |

### person

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/person/drivers/` | GET | `page.drivers` |
| `/api/v1/person/drivers/{pk}/` | PATCH | `person.edit` |
| `/api/v1/person/drivers/{pk}/apply-licence/` | POST | `driver.apply_licence` |
| `/api/v1/person/drivers/{pk}/card-pdf/` | GET | `page.drivers` |
| `/api/v1/person/drivers/{pk}/issue-card/` | POST | `driver.issue_card` |
| `/api/v1/person/drivers/{pk}/licence-pdf/` | GET | `page.drivers` |
| `/api/v1/person/drivers/{pk}/summary/` | GET | `page.drivers` |
| `/api/v1/person/owners/` | GET | `page.owners` |
| `/api/v1/person/owners/{pk}/summary/` | GET | `page.owners` |
| `/api/v1/person/persons/` | GET | `page.owners` or `page.drivers` |
| `/api/v1/person/persons/` | POST | `person.create` |
| `/api/v1/person/persons/lookup/` | POST | `page.owners` or `page.drivers` or `person.create` |
| `/api/v1/person/persons/similar/` | POST | `page.owners` or `page.drivers` or `person.create` |
| `/api/v1/person/persons/{pk}/` | GET | `page.owners` or `page.drivers` |
| `/api/v1/person/persons/{pk}/` | PATCH | `person.edit` |
| `/api/v1/person/persons/{pk}/documents/` | GET | `page.owners` or `page.drivers` |
| `/api/v1/person/persons/{pk}/documents/` | POST | `person.edit` or `person.create` |
| `/api/v1/person/persons/{pk}/documents/{doc_id}/verify/` | POST | `person.verify_nid` |
| `/api/v1/person/persons/{pk}/nid-check/` | POST | `person.nid_verify` |
| `/api/v1/person/persons/{pk}/nid-checks/` | GET | `page.owners` or `page.drivers` |
| `/api/v1/person/persons/{pk}/profiles/` | POST | `person.edit` |
| `/api/v1/person/persons/{pk}/relink-account/` | POST | `person.verify_nid` |
| `/api/v1/person/persons/{pk}/timeline/` | GET | `page.owners` or `page.drivers` |
| `/api/v1/person/persons/{pk}/training/` | GET | `page.owners` or `page.drivers` |
| `/api/v1/person/persons/{pk}/training/` | POST | `person.edit` |
| `/api/v1/person/persons/{pk}/verify-nid/` | POST | `person.verify_nid` |

### police

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/police/bookings/` | GET | `page.police_bookings` |
| `/api/v1/police/bookings/{pk}/` | GET | `page.police_bookings` |
| `/api/v1/police/bookings/{pk}/cancel/` | POST | `booking.manage` |
| `/api/v1/police/bookings/{pk}/claim/` | POST | `booking.manage` |
| `/api/v1/police/bookings/{pk}/confirm/` | POST | `booking.manage` |
| `/api/v1/police/bookings/{pk}/no-show/` | POST | `booking.manage` |
| `/api/v1/police/bookings/{pk}/reschedule/` | POST | `booking.manage` |
| `/api/v1/police/dashboard/` | GET | `page.police_dashboard` |
| `/api/v1/police/divisions/` | GET | `page.police_bookings` or `division.manage` |
| `/api/v1/police/divisions/` | POST | `division.manage` |
| `/api/v1/police/divisions/route/{application_id}/` | POST | `division.manage` |
| `/api/v1/police/divisions/ward-map/` | GET | `page.police_bookings` or `division.manage` |
| `/api/v1/police/divisions/ward-map/{ward_id}/` | PUT | `division.manage` |
| `/api/v1/police/divisions/{pk}/` | GET | `page.police_bookings` or `division.manage` |
| `/api/v1/police/divisions/{pk}/` | PUT | `division.manage` |
| `/api/v1/police/divisions/{pk}/` | PATCH | `division.manage` |
| `/api/v1/police/map/` | GET | `page.police_dashboard` |
| `/api/v1/police/places/` | GET | `page.police_bookings` or `division.manage` or `slot.manage` |
| `/api/v1/police/places/` | POST | `division.manage` |
| `/api/v1/police/places/{pk}/` | PUT | `division.manage` |
| `/api/v1/police/places/{pk}/` | PATCH | `division.manage` |
| `/api/v1/police/slots/` | GET | `page.police_bookings` or `slot.manage` |
| `/api/v1/police/slots/publish/` | POST | `slot.manage` |
| `/api/v1/police/slots/{pk}/close/` | POST | `slot.manage` |

### public

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/public/app/paid/` | GET | public |
| `/api/v1/public/appearance.css` | GET | public |
| `/api/v1/public/application-status/` | POST | public |
| `/api/v1/public/citizen/code/` | GET | public |
| `/api/v1/public/citizen/code/` | POST | public |
| `/api/v1/public/citizen/password-reset/` | POST | public |
| `/api/v1/public/citizen/set-password/` | POST | public |
| `/api/v1/public/citizen/signup/` | POST | public |
| `/api/v1/public/homepage/` | GET | public |
| `/api/v1/public/homepage/media/{media_id}/` | GET | public |
| `/api/v1/public/qr-public-key/` | GET | public |
| `/api/v1/public/receipts/{token}/` | GET | public |
| `/api/v1/public/ride/fare/` | GET | public |
| `/api/v1/public/ride/places/` | GET | public |
| `/api/v1/public/verify/{token}/` | GET | public |
| `/api/v1/public/zones/` | GET | public |

### qr

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/qr/{token}/resolve/` | GET | IsAuthenticated |

### reports

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/reports/activity/` | GET | `page.dashboard` |
| `/api/v1/reports/datasets/` | GET | `page.reports` or `page.dashboard` |
| `/api/v1/reports/drilldown/{kpi}/` | GET | `page.dashboard` |
| `/api/v1/reports/exports/` | POST | `report.export` |
| `/api/v1/reports/exports/{pk}/` | GET | `report.export` |
| `/api/v1/reports/exports/{pk}/download/` | GET | `report.export` |
| `/api/v1/reports/fixed/chassis-registrations/` | GET | `report.operations` or `page.manufacturer` |
| `/api/v1/reports/fixed/manufacturer-production/` | GET | `report.operations` or `page.manufacturer` |
| `/api/v1/reports/fixed/reports/` | GET | `page.reports` |
| `/api/v1/reports/fixed/reports/{key}/` | GET | `page.reports` |
| `/api/v1/reports/fixed/reports/{key}/export/` | POST | `report.export` |
| `/api/v1/reports/fixed/revenue-by-payee/` | GET | `page.dashboard` |
| `/api/v1/reports/forms-outside-system/` | GET | `report.operations` or `form.mark_legacy_paid` |
| `/api/v1/reports/kpis/` | GET | `page.dashboard` |
| `/api/v1/reports/map-summary/` | GET | `page.dashboard` |
| `/api/v1/reports/map/heat/` | GET | `page.map` |
| `/api/v1/reports/map/locate/` | GET | `page.map` |
| `/api/v1/reports/map/scans/` | GET | `page.map` |
| `/api/v1/reports/modules/{module}/` | GET | IsStaffUser |
| `/api/v1/reports/pipeline/` | GET | `page.dashboard` |
| `/api/v1/reports/questions/` | GET | `page.dashboard` |
| `/api/v1/reports/saved/` | GET | `page.reports` or `page.dashboard` |
| `/api/v1/reports/saved/` | POST | `page.reports` or `page.dashboard` |
| `/api/v1/reports/saved/{pk}/` | GET | `page.reports` or `page.dashboard` |
| `/api/v1/reports/saved/{pk}/` | PATCH | `page.reports` or `page.dashboard` |
| `/api/v1/reports/saved/{pk}/` | DELETE | `page.reports` or `page.dashboard` |
| `/api/v1/reports/saved/{pk}/run/` | POST | `page.reports` or `page.dashboard` |
| `/api/v1/reports/saved/{pk}/share/` | POST | `page.reports` or `page.dashboard` |
| `/api/v1/reports/trends/` | GET | `page.dashboard` |
| `/api/v1/reports/zone/{code}/` | GET | `page.zone_dashboard` |

### ride

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/ride/admin/areas/` | GET | `ride.view` or `settings.dscc.ride` |
| `/api/v1/ride/admin/areas/` | POST | `settings.dscc.ride` |
| `/api/v1/ride/admin/areas/{pk}/` | PATCH | `settings.dscc.ride` |
| `/api/v1/ride/admin/drivers/` | GET | `ride.view` or `ride.manage_drivers` |
| `/api/v1/ride/admin/drivers/{pk}/` | GET | `ride.view` or `ride.manage_drivers` |
| `/api/v1/ride/admin/drivers/{pk}/approve/` | POST | `ride.manage_drivers` |
| `/api/v1/ride/admin/drivers/{pk}/refuse/` | POST | `ride.manage_drivers` |
| `/api/v1/ride/admin/drivers/{pk}/reinstate/` | POST | `ride.manage_drivers` |
| `/api/v1/ride/admin/drivers/{pk}/suspend/` | POST | `ride.manage_drivers` |
| `/api/v1/ride/admin/drivers/{pk}/unlink/` | POST | `ride.manage_drivers` |
| `/api/v1/ride/admin/places/` | GET | `ride.view` or `settings.dscc.ride` or `ride.tariff.edit` or `ride.tariff.approve` |
| `/api/v1/ride/admin/places/` | POST | `settings.dscc.ride` |
| `/api/v1/ride/admin/places/{pk}/` | GET | `ride.view` or `settings.dscc.ride` |
| `/api/v1/ride/admin/places/{pk}/` | PATCH | `settings.dscc.ride` |
| `/api/v1/ride/admin/riders/search/` | POST | `ride.view` or `ride.manage_riders` |
| `/api/v1/ride/admin/riders/{pk}/block/` | POST | `ride.manage_riders` |
| `/api/v1/ride/admin/riders/{pk}/end-sessions/` | POST | `ride.manage_riders` |
| `/api/v1/ride/admin/riders/{pk}/unblock/` | POST | `ride.manage_riders` |
| `/api/v1/ride/admin/tariffs/` | GET | `ride.view` or `ride.tariff.edit` or `ride.tariff.approve` |
| `/api/v1/ride/admin/tariffs/` | POST | `ride.tariff.edit` |
| `/api/v1/ride/admin/tariffs/calculate/` | POST | `ride.view` or `ride.tariff.edit` or `ride.tariff.approve` |
| `/api/v1/ride/admin/tariffs/{pk}/` | GET | `ride.view` or `ride.tariff.edit` or `ride.tariff.approve` |
| `/api/v1/ride/admin/tariffs/{pk}/` | PATCH | `ride.tariff.edit` |
| `/api/v1/ride/admin/tariffs/{pk}/approve/` | POST | `ride.tariff.approve` |
| `/api/v1/ride/admin/tariffs/{pk}/retire/` | POST | `ride.tariff.edit` or `ride.tariff.approve` |
| `/api/v1/ride/admin/trips/{pk}/cancel/` | POST | `ride.monitor` |
| `/api/v1/ride/admin/vehicles/{pk}/drivers/` | GET | `ride.view` or `ride.manage_drivers` or `application.create_counter` |
| `/api/v1/ride/admin/vehicles/{pk}/drivers/` | POST | `ride.manage_drivers` or `application.create_counter` |
| `/api/v1/ride/auth/logout/` | POST | public |
| `/api/v1/ride/auth/otp/start/` | POST | public |
| `/api/v1/ride/auth/otp/verify/` | POST | public |
| `/api/v1/ride/auth/refresh/` | POST | public |
| `/api/v1/ride/driver/location/` | POST | HasRideAccount |
| `/api/v1/ride/driver/offers/` | GET | HasRideAccount |
| `/api/v1/ride/driver/offers/{pk}/accept/` | POST | HasRideAccount |
| `/api/v1/ride/driver/offers/{pk}/decline/` | POST | HasRideAccount |
| `/api/v1/ride/driver/offline/` | POST | HasRideAccount |
| `/api/v1/ride/driver/onboard/licence/` | POST | HasRideAccount |
| `/api/v1/ride/driver/onboard/licence/verify/` | POST | HasRideAccount |
| `/api/v1/ride/driver/onboard/vehicle/` | POST | HasRideAccount |
| `/api/v1/ride/driver/onboard/vehicle/verify/` | POST | HasRideAccount |
| `/api/v1/ride/driver/online/` | POST | HasRideAccount |
| `/api/v1/ride/driver/prebookings/` | GET | HasRideAccount |
| `/api/v1/ride/driver/prebookings/{pk}/claim/` | POST | HasRideAccount |
| `/api/v1/ride/driver/prebookings/{pk}/release/` | POST | HasRideAccount |
| `/api/v1/ride/driver/status/` | GET | HasRideAccount |
| `/api/v1/ride/driver/trips/` | GET | HasRideAccount |
| `/api/v1/ride/driver/trips/{pk}/` | GET | HasRideAccount |
| `/api/v1/ride/driver/trips/{pk}/arrived/` | POST | HasRideAccount |
| `/api/v1/ride/driver/trips/{pk}/cancel/` | POST | HasRideAccount |
| `/api/v1/ride/driver/trips/{pk}/collected/` | POST | HasRideAccount |
| `/api/v1/ride/driver/trips/{pk}/coming/` | POST | HasRideAccount |
| `/api/v1/ride/driver/trips/{pk}/end/` | POST | HasRideAccount |
| `/api/v1/ride/driver/trips/{pk}/start/` | POST | HasRideAccount |
| `/api/v1/ride/me/` | GET | HasRideAccount |
| `/api/v1/ride/me/` | PATCH | HasRideAccount |
| `/api/v1/ride/me/` | DELETE | HasRideAccount |
| `/api/v1/ride/me/emergency-contacts/` | POST | HasRideAccount |
| `/api/v1/ride/me/emergency-contacts/{pk}/` | DELETE | HasRideAccount |
| `/api/v1/ride/now/` | GET | HasRideAccount |
| `/api/v1/ride/places/` | GET | HasRideAccount |
| `/api/v1/ride/quotes/` | POST | HasRideAccount |
| `/api/v1/ride/reverse/` | GET | HasRideAccount |
| `/api/v1/ride/trips/` | GET | HasRideAccount |
| `/api/v1/ride/trips/` | POST | HasRideAccount |
| `/api/v1/ride/trips/{pk}/` | GET | HasRideAccount |
| `/api/v1/ride/trips/{pk}/cancel/` | POST | HasRideAccount |

### schema

| Path | Method | Access |
| --- | --- | --- |
| `/api/schema/` | GET | public |

### search

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/search/` | GET | `page.owners` or `page.drivers` or `page.vehicles` or `page.applications` |
| `/api/v1/search/` | POST | `page.owners` or `page.drivers` |

### tags

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/tags/allocations/` | GET | `tags.allocate` |
| `/api/v1/tags/allocations/` | POST | `tags.allocate` |
| `/api/v1/tags/allocations/{pk}/` | GET | `tags.allocate` |
| `/api/v1/tags/allocations/{pk}/hand-over/` | POST | `tags.allocate` |
| `/api/v1/tags/allocations/{pk}/pdf/` | GET | `tags.allocate` |
| `/api/v1/tags/batches/` | GET | `tags.view` |
| `/api/v1/tags/batches/` | POST | `tags.manage_batches` |
| `/api/v1/tags/batches/{pk}/` | GET | `tags.view` |
| `/api/v1/tags/batches/{pk}/close/` | POST | `tags.manage_batches` |
| `/api/v1/tags/batches/{pk}/export/` | POST | `tags.manage_batches` |
| `/api/v1/tags/batches/{pk}/import-manifest/` | POST | `tags.manage_batches` |
| `/api/v1/tags/events/` | GET | `tags.view` |
| `/api/v1/tags/options/` | GET | `tags.view` |
| `/api/v1/tags/plate-orders/` | GET | `tags.plate_desk` |
| `/api/v1/tags/plate-orders/` | POST | `tags.plate_desk` |
| `/api/v1/tags/plate-orders/{pk}/` | GET | `tags.plate_desk` |
| `/api/v1/tags/plate-orders/{pk}/bind/` | POST | `tags.plate_desk` |
| `/api/v1/tags/plate-orders/{pk}/fit/` | POST | `tags.plate_desk` |
| `/api/v1/tags/plate-orders/{pk}/pdf/` | GET | `tags.plate_desk` |
| `/api/v1/tags/plates/check/` | POST | `tags.verify` |
| `/api/v1/tags/plates/old/` | GET | `tags.plate_desk` |
| `/api/v1/tags/portal/allocations/` | GET | `tags.install` |
| `/api/v1/tags/portal/allocations/install/` | POST | `tags.install` |
| `/api/v1/tags/portal/allocations/replacements/` | GET | `tags.install` |
| `/api/v1/tags/portal/allocations/replacements/request/` | POST | `tags.install` |
| `/api/v1/tags/portal/allocations/{pk}/` | GET | `tags.install` |
| `/api/v1/tags/portal/allocations/{pk}/pdf/` | GET | `tags.install` |
| `/api/v1/tags/portal/allocations/{pk}/receive/` | POST | `tags.install` |
| `/api/v1/tags/readers/` | GET | `tags.manage_readers` |
| `/api/v1/tags/readers/` | POST | `tags.manage_readers` |
| `/api/v1/tags/readers/{pk}/` | GET | `tags.manage_readers` |
| `/api/v1/tags/readers/{pk}/disable/` | POST | `tags.manage_readers` |
| `/api/v1/tags/readers/{pk}/enable/` | POST | `tags.manage_readers` |
| `/api/v1/tags/readers/{pk}/rotate/` | POST | `tags.manage_readers` |
| `/api/v1/tags/reads/` | POST | public |
| `/api/v1/tags/replacements/` | GET | `tags.allocate` |
| `/api/v1/tags/replacements/{pk}/` | GET | `tags.allocate` |
| `/api/v1/tags/replacements/{pk}/decide/` | POST | `tags.allocate` |
| `/api/v1/tags/simulator/` | POST | `tags.manage_batches` |
| `/api/v1/tags/tags/` | GET | `tags.view` |
| `/api/v1/tags/tags/{pk}/` | GET | `tags.view` |
| `/api/v1/tags/tags/{pk}/block/` | POST | `tags.block` |
| `/api/v1/tags/tags/{pk}/unblock/` | POST | `tags.block` |
| `/api/v1/tags/vehicles/{pk}/chip-check/` | POST | `tags.verify` |
| `/api/v1/tags/verify/nfc/` | POST | `tags.verify` |
| `/api/v1/tags/verify/uhf/` | POST | `tags.verify` |
| `/api/v1/tags/watch/` | GET | `page.watch` |
| `/api/v1/tags/watch/{pk}/` | GET | `page.watch` |
| `/api/v1/tags/watch/{pk}/acknowledge/` | POST | `watch.manage` |
| `/api/v1/tags/watch/{pk}/dismiss/` | POST | `watch.manage` |
| `/api/v1/tags/watch/{pk}/open-case/` | POST | `watch.manage` |

### workflow

| Path | Method | Access |
| --- | --- | --- |
| `/api/v1/workflow/appeals/` | GET | `appeal.decide` |
| `/api/v1/workflow/appeals/{pk}/` | GET | `appeal.decide` |
| `/api/v1/workflow/appeals/{pk}/decide/` | POST | `appeal.decide` |
| `/api/v1/workflow/appeals/{pk}/letter/` | GET | `appeal.decide` |
| `/api/v1/workflow/applications/` | GET | `page.applications` or `application.view` |
| `/api/v1/workflow/applications/{pk}/` | GET | `page.applications` or `application.view` or `page.approvals` |
| `/api/v1/workflow/applications/{pk}/appeal/` | POST | `application.create_counter` |
| `/api/v1/workflow/applications/{pk}/clarifications/{cid}/answer/` | POST | `application.create_counter` |
| `/api/v1/workflow/applications/{pk}/documents/` | POST | `application.create_counter` |
| `/api/v1/workflow/applications/{pk}/documents/{doc_id}/verify/` | POST | `approval.act` |
| `/api/v1/workflow/applications/{pk}/form1/` | GET | `page.applications` or `application.view` or `page.approvals` |
| `/api/v1/workflow/applications/{pk}/garage-options/` | GET | `application.change_garage` |
| `/api/v1/workflow/applications/{pk}/garage/` | POST | `application.change_garage` |
| `/api/v1/workflow/applications/{pk}/nid-check/` | POST | `person.nid_verify` |
| `/api/v1/workflow/applications/{pk}/recheck/` | POST | `approval.act` |
| `/api/v1/workflow/applications/{pk}/regenerate-rejection-letter/` | POST | `registration.reject` |
| `/api/v1/workflow/applications/{pk}/registration-area/` | POST | `approval.act` |
| `/api/v1/workflow/applications/{pk}/rejection-letter/` | GET | `page.applications` or `application.view` or `page.approvals` |
| `/api/v1/workflow/applications/{pk}/resubmit/` | POST | `application.create_counter` |
| `/api/v1/workflow/applications/{pk}/retry-issuance/` | POST | `registration.issue_documents` |
| `/api/v1/workflow/applications/{pk}/timeline/` | GET | `page.applications` or `application.view` or `page.approvals` |
| `/api/v1/workflow/applications/{pk}/tracker/` | GET | `page.applications` or `application.view` or `page.approvals` |
| `/api/v1/workflow/applications/{pk}/verify-link/` | POST | `approval.act` |
| `/api/v1/workflow/applications/{pk}/verify-nid/` | POST | `person.verify_nid` |
| `/api/v1/workflow/applications/{pk}/workflow/` | GET | `page.applications` or `application.view` or `page.approvals` |
| `/api/v1/workflow/approval-tasks/` | GET | `page.approvals` |
| `/api/v1/workflow/approval-tasks/counts/` | GET | `page.approvals` |
| `/api/v1/workflow/approval-tasks/{pk}/` | GET | `page.approvals` |
| `/api/v1/workflow/approval-tasks/{pk}/approve/` | POST | `approval.act` |
| `/api/v1/workflow/approval-tasks/{pk}/claim/` | POST | `approval.act` |
| `/api/v1/workflow/approval-tasks/{pk}/clarify/` | POST | `approval.act` |
| `/api/v1/workflow/approval-tasks/{pk}/countersign/` | POST | `fitness.countersign` |
| `/api/v1/workflow/approval-tasks/{pk}/escalate/` | POST | `approval.escalate` |
| `/api/v1/workflow/approval-tasks/{pk}/escalation-targets/` | GET | `approval.escalate` |
| `/api/v1/workflow/approval-tasks/{pk}/reassign-targets/` | GET | `approval.reassign` |
| `/api/v1/workflow/approval-tasks/{pk}/reassign/` | POST | `approval.reassign` |
| `/api/v1/workflow/approval-tasks/{pk}/reject/` | POST | `approval.act` |
| `/api/v1/workflow/approval-tasks/{pk}/release/` | POST | `approval.act` |
| `/api/v1/workflow/approval-tasks/{pk}/return/` | POST | `approval.act` |
| `/api/v1/workflow/drafts/` | GET | `application.create_counter` or `application.edit_draft` |
| `/api/v1/workflow/drafts/` | POST | `application.create_counter` |
| `/api/v1/workflow/drafts/legacy/` | POST | `form.mark_legacy_paid` |
| `/api/v1/workflow/drafts/{pk}/` | GET | `application.create_counter` or `application.edit_draft` |
| `/api/v1/workflow/drafts/{pk}/basic/` | PUT | `application.create_counter` or `application.edit_draft` |
| `/api/v1/workflow/drafts/{pk}/sell/` | POST | `payment.record_counter` |
| `/api/v1/workflow/drafts/{pk}/steps/{step}/` | PUT | `application.create_counter` or `application.edit_draft` |
| `/api/v1/workflow/drafts/{pk}/submit/` | POST | `application.create_counter` or `application.edit_draft` |
| `/api/v1/workflow/drafts/{pk}/withdraw/` | POST | `application.create_counter` or `application.edit_draft` |
| `/api/v1/workflow/licence-applications/{pk}/` | GET | `page.applications` or `page.approvals` |
| `/api/v1/workflow/policies/` | GET | `page.settings` |
| `/api/v1/workflow/policies/` | POST | `settings.policies_manage` |
| `/api/v1/workflow/policies/roles/` | GET | `page.settings` |
| `/api/v1/workflow/policies/validate/` | POST | `page.settings` |
| `/api/v1/workflow/policies/{pk}/` | GET | `page.settings` |
| `/api/v1/workflow/policies/{pk}/` | PUT | `settings.policies_manage` |
| `/api/v1/workflow/policies/{pk}/activate/` | POST | `settings.policies_manage` |
| `/api/v1/workflow/policies/{pk}/deactivate/` | POST | `settings.policies_manage` |
| `/api/v1/workflow/wizard/chassis/` | GET | `application.create_counter` |
| `/api/v1/workflow/wizard/garages/` | GET | `application.create_counter` |
| `/api/v1/workflow/wizard/models/` | GET | `application.create_counter` |
| `/api/v1/workflow/wizard/nid-check/` | POST | `person.nid_verify` |
| `/api/v1/workflow/wizard/vehicles/` | GET | `application.create_counter` |
| `/api/v1/workflow/wizard/wards/` | GET | `application.create_counter` |
| `/api/v1/workflow/wizard/zones/` | GET | `application.create_counter` |

<!-- END GENERATED: api -->
