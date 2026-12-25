# API used by the app

**Base:** `{API_BASE_URL}`.
- Local: `http://localhost:<CITIZEN_PORT>/api/v1`
- Live: `https://spectrumbd.net/erickshaw/api/v1` (confirmed in M6.1)

**Status:**
- **EXISTS:** the citizen portal already uses it.
- **PLANNED:** a sub-phase adds it.
- **REAL:** built and tested.

## Common

- **Auth:** `Authorization: Bearer <access token>`.
  - Citizens get it from Keycloak client `citizen-mobile`; officers from `officer-mobile`.
  - Crossed use returns 403 `WRONG_APP_ROLE`.
- **Headers:** `Accept-Language: bn|en`, `X-App-Version`. Case creation also sends `Idempotency-Key`.
- **Errors:** `{type, code, message_bn, message_en, errors?, data?, request_id}` (root `docs/API.md`). Show the message as sent; never replace a neutral refusal with something more specific.
- **Privacy:** NIDs and mobile numbers only in POST bodies.
- **Data:** citizens get only their own; officers get full data, no masking.

## Live values (filled in M6.1)

| Item | Value |
| --- | --- |
| API base | `https://spectrumbd.net/erickshaw/api/v1` (answered 2026-12-09; app sign-in not tested yet) |
| Keycloak issuer | `https://spectrumbd.net/erickshaw/auth/realms/dscc` (read from `.well-known` 2026-12-09; app sign-in not tested yet) |
| QR URL form | `https://spectrumbd.net/erickshaw/officer/q/<token>` (to confirm) |

## Shared

| Method and path | Sub-phase | Status | Notes |
| --- | --- | --- | --- |
| `GET /mobile/health/` | M0.3 | REAL | no auth; `{"status":"ok","service":"dscc-mobile"}` |
| `GET /mobile/me/` | M0.3 | REAL | `user_type`, `id`, names, designation, organisation, `roles[{code,name_bn,name_en}]`, flags |

## Officer (`/mobile/`)

| Method and path | Sub-phase | Status |
| --- | --- | --- |
| `POST /mobile/scan/` `{qr}` | M1.2 | REAL |
| `GET /mobile/profile/<vehicle\|person\|licence>/<id>/` | M1.3 | REAL |
| `GET /mobile/files/<id>/` | M1.3 | REAL |
| `GET /mobile/offences/` | M2.1 | REAL |
| `POST /mobile/cases/preview/` | M2.1 | REAL |
| `POST /mobile/cases/` (multipart, `Idempotency-Key`) | M2.1 | REAL |
| `GET /mobile/dashboard/` | M2.2 | REAL |
| `POST /mobile/search/` `{q}` | M2.2 | REAL |
| `GET /mobile/cases/?mine=1&period=…`, `GET /mobile/cases/<id>/` | M2.2 | REAL |
| `GET /mobile/tasks/` (with `web_url`) | M2.2 | REAL |

| Endpoint | Answer |
| --- | --- |
| dashboard | `scans_today`, `cases_today`, `fines_today` (decimal text), `recent_cases[]` (at most 3 case rows) |
| search | `kind` (`nid`, `mobile`, `registration`, `licence`, `text`), `results[{type,id,title_bn,title_en,subtitle}]` (at most 20) |
| cases | a page (`count`, `next`, `previous`, `results[]`); `period` = `today`, `7d`, `30d` or nothing |
| case row | `id`, `case_number`, `subject_bn/en`, `offence_bn/en`, `amount`, `payment {code,label_bn,label_en,colour}`, `filed_at` |
| one case | the row and `status_bn/en`, `place`, `note`, `is_repeat`, `division_bn/en`, `payer_bn/en`, `due_date`, `photo_ids[]` |
| tasks | `results[{id,title_bn,title_en,application_no,step_no,due_on,overdue,mine,web_url}]` |

### Profile format (M1.3)

```json
{"type":"vehicle","id":"…","title_bn":"ঢাকা দক্ষিণ-ই ১২-৩৪৫৬","title_en":"…","subtitle_bn":"…","subtitle_en":"…",
 "photo_file_id":"…","status":{"code":"ACTIVE","label_bn":"সচল","label_en":"Active","colour":"green"},
 "alerts":[{"level":"red","text_bn":"বৈধ ফিটনেস সনদ নেই","text_en":"No valid fitness certificate"}],
 "sections":[{"key":"owner","title_bn":"মালিক","title_en":"Owner",
   "rows":[{"label_bn":"নাম","label_en":"Name","value_bn":"আব্দুল করিম","value_en":"Abdul Karim","link":{"type":"person","id":"…"}}]}],
 "actions":{"file_case":true}}
```

`level` is `red` or `amber`; `status` may be null; values arrive formatted (ADR-M26).

| Type | Sections (`key`), each only when it has rows |
| --- | --- |
| vehicle | `registration`, `vehicle`, `owner`, `driver` (with the driving licence number), `garage`, `fitness`, `dues`, `cases` |
| person | `person`, `owner` (needs `page.owners`), `driver` (needs `page.drivers`), `cases` |
| licence | `licence`, `cases` |

## Citizen (existing `/citizen/` API — map exact paths from root `docs/API.md` in each sub-phase)

| Area | Endpoints (names as in `backend/apps/citizen/urls.py`) | Sub-phase |
| --- | --- | --- |
| Sign-up and codes | the public sign-up / request-code / complete endpoints (iam public urls) | M3.1 |
| Me and profile | `me/`, `me/profile/`, add-contact | M3.1 |
| Dashboard and next actions | the X9.4 dashboard and next-action fields | M3.1 |
| Notifications | `notifications/` (+ mark read) | M3.1 |
| Applications | `applications/`, `applications/<id>/`, `…/tracker/`, `…/timeline/` | M3.2 |
| Actions | `…/resubmit/`, clarification answer, `…/withdraw/`, `…/booking/`, `…/appeal/` | M3.2 |
| Payments | `invoices/`, `dues/`, `pay/channels/`, payment start/confirm, `payments/`, `invoices/<id>/pdf/` | M3.3 |
| Fines | citizen cases and fines endpoints (X4.1) | M3.3 |
| New registration | create, `…/basic/`, `…/form1/`, chassis lookup, garage list, documents, `…/submit/` | M4.1 |
| Driving and garage | `apps/driving` and `apps/garage` citizen endpoints | M4.2 |
| Vehicles, licences, documents, renewals | the citizen vehicle, licence, PDF and renewal endpoints | M4.3 |

If an endpoint the app needs is missing, add it in `apps/citizen` (or the module's app) with tests and list it here as REAL.

## Change log

- 2026-12-07: first version for citizens and officers.
