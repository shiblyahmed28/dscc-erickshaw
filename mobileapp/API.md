# Mobile API contract

Base: `{API_BASE_URL}` = `http://<host>:8090/api/v1`. All mobile endpoints are under `/mobile/`.

**Status column:**
- **PLANNED:** to be built in the named sub-phase.
- **REAL:** built and tested. The sub-phase changes PLANNED to REAL when it builds the endpoint.

## Common rules

- **Auth:** `Authorization: Bearer <access token>` from Keycloak client `officer-mobile`. Only `GET /mobile/health/` needs no token.
- **Headers sent by the app:**
  - `Accept-Language: bn` or `en`
  - `X-App-Version`
  - `Idempotency-Key` on `POST /mobile/cases/`
- **Who may call:** staff officers only. Citizens and manufacturer users get 403 with this body:
  ```json
  {"code": "MOBILE_STAFF_ONLY", "message_bn": "এই অ্যাপ শুধু কর্মকর্তাদের জন্য", "message_en": "This app is for officers only"}
  ```
- **Errors:** `{"code": "...", "message_bn": "...", "message_en": "...", "fields": {"name": ["..."]}}`. The `fields` part is only present on validation errors.
- **Status codes:**

  | Code | Meaning |
  | --- | --- |
  | 400 | validation |
  | 401 | token missing or expired |
  | 403 | not allowed |
  | 404 | not found |
  | 409 | conflict |
  | 410 | revoked QR |
  | 429 | too many requests, with `Retry-After` |
  | 5xx | server error |
- **Data:** no masking (DSCC policy). NIDs and mobile numbers are sent only in POST bodies, never in URLs.
- **Paging:** `?page=1` → `{"count": 42, "next": 2, "results": [...]}`. `next` is null on the last page.

## Endpoints

| # | Method and path | Sub-phase | Status | Permission |
| --- | --- | --- | --- | --- |
| 1 | `GET /mobile/health/` | M0.3 | PLANNED | none |
| 2 | `GET /mobile/me/` | M0.3 | PLANNED | staff |
| 3 | `POST /mobile/scan/` | M1.2 | PLANNED | `profile.view_via_qr` |
| 4 | `GET /mobile/profile/<type>/<id>/` | M1.3 | PLANNED | same as the web profile |
| 5 | `GET /mobile/files/<id>/` | M1.3 | PLANNED | file access rules |
| 6 | `GET /mobile/offences/?subject_type=` | M2.1 | PLANNED | `violation.record` or `case.manage` |
| 7 | `POST /mobile/cases/preview/` | M2.1 | PLANNED | same |
| 8 | `POST /mobile/cases/` | M2.1 | PLANNED | same |
| 9 | `GET /mobile/cases/?mine=1&period=` | M2.2 | PLANNED | case permissions / `case.view` |
| 10 | `GET /mobile/cases/<id>/` | M2.2 | PLANNED | same, scoped |
| 11 | `POST /mobile/search/` | M3.1 | PLANNED | `page.vehicles` or `page.owners` |
| 12 | `GET /mobile/dashboard/` | M3.2 | PLANNED | staff |

### 1. Health
`200 {"status": "ok"}`

### 2. Me
```json
{
  "id": "6f1c…",
  "full_name_bn": "মোঃ রফিকুল ইসলাম", "full_name_en": "Md. Rafiqul Islam",
  "designation_bn": "সার্জেন্ট", "designation_en": "Sergeant",
  "organisation": {"kind": "POLICE", "name_bn": "ঢাকা মেট্রোপলিটন পুলিশ", "name_en": "Dhaka Metropolitan Police", "logo_file_id": null},
  "roles": [{"code": "case_officer", "name_bn": "মামলা কর্মকর্তা", "name_en": "Case officer"}],
  "can_scan": true, "can_file_case": true, "can_search": true
}
```

### 3. Scan
Request: `{"qr": "http://localhost:8090/q/Xk3…"}` or `{"qr": "Xk3…"}`.
Response 200:
```json
{"target_type": "VEHICLE", "target_id": "a1b2…",
 "summary": {"title": "ঢাকা দক্ষিণ-ই ১২-৩৪৫৬", "subtitle": "মালিক: আব্দুল করিম",
             "status": {"code": "ACTIVE", "label_bn": "সক্রিয়", "label_en": "Active", "colour": "green"}}}
```
- `target_type` is `VEHICLE`, `OWNER` or `LICENCE`. The app maps them to the route types `vehicle`, `person` and `licence`.
- Errors: 400 `BAD_QR`, 403 `NO_PERMISSION`, 404 `UNKNOWN_QR`, 410 `REVOKED_QR`.

### 4. Profile (server-driven)
```json
{
  "type": "vehicle", "id": "a1b2…",
  "title": "ঢাকা দক্ষিণ-ই ১২-৩৪৫৬", "subtitle": "অটো রিকশা মডেল এক্স",
  "photo_file_id": "f9…",
  "status": {"code": "ACTIVE", "label_bn": "সক্রিয়", "label_en": "Active", "colour": "green"},
  "alerts": [{"level": "danger", "text_bn": "ফিটনেস মেয়াদোত্তীর্ণ", "text_en": "Fitness expired"}],
  "sections": [
    {"key": "owner", "title_bn": "মালিক", "title_en": "Owner",
     "rows": [
       {"label_bn": "নাম", "label_en": "Name", "value": "আব্দুল করিম", "link": {"type": "person", "id": "p7…"}},
       {"label_bn": "এনআইডি", "label_en": "NID", "value": "1987654321"},
       {"label_bn": "মোবাইল", "label_en": "Mobile", "value": "01712345678"}
     ]}
  ],
  "actions": {"file_case": true}
}
```
- `colour` is one of `green`, `amber`, `red`, `grey`, `blue`.
- `level` is one of `info`, `warning`, `danger`.
- `link.type` is one of `vehicle`, `person`, `licence`, `case`.

### 5. File
Returns the image bytes with the right `Content-Type`. Only photos are served.

### 6. Offences
```json
[{"code": "NO_FITNESS", "name_bn": "ফিটনেস সনদ নেই", "name_en": "No fitness certificate", "rule_ref": "বিধি ১৯(…)", "amount": "500.00"}]
```

### 7. Case preview
Request: `{"subject_type": "VEHICLE", "subject_id": "a1b2…", "offence_codes": ["NO_FITNESS"]}`.
Response:
```json
{"payer": {"name": "আব্দুল করিম", "role_bn": "মালিক", "role_en": "Owner"},
 "lines": [{"code": "NO_FITNESS", "name_bn": "…", "name_en": "…", "amount": "500.00"}], "total": "500.00"}
```

### 8. Create case
- **Request:** multipart, with fields `subject_type`, `subject_id`, `offence_codes` (repeat the field once per code), `place_text`, `notes`, and `photos` (0–3 files).
- **Header:** `Idempotency-Key: <uuid>`. Sending the same key again returns the same case.
- **Response 201:** `{"case_id": "…", "case_number": "CASE-2026-000123", "total": "500.00", "payer": {…}}`

### 9–10. Cases
- **List item:** `{"id", "case_number", "subject_title", "total", "status": {…}, "filed_at"}`.
- **Detail:** `{"id", "case_number", "status", "subject": {"type", "id", "title"}, "lines": [...], "total", "payer": {...}, "paid_amount", "payment_status": "UNPAID|PARTIAL|PAID", "filed_by", "filed_at", "place_text", "notes", "photo_file_ids": [...]}`.

### 11. Search
- **Request:** `{"q": "১২-৩৪৫৬"}`.
- **Response:** `{"kind": "REGISTRATION|NID|MOBILE|LICENCE|TEXT", "results": [{"type": "vehicle", "id", "title", "subtitle", "status": {…}}]}`, with at most 20 results.

### 12. Dashboard
`{"scans_today": 12, "cases_today": 3, "fines_today_total": "1500.00", "recent_cases": [ …list items… ]}`

## Change log of this contract
- 2026-12-01: first version (all PLANNED).
