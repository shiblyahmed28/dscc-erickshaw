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
| API base | `https://spectrumbd.net/erickshaw/api/v1` (answered 2026-12-26; the endpoints of M2.2 to M4.3 answer 404 until the server is upgraded) |
| Keycloak issuer | `https://spectrumbd.net/erickshaw/auth/realms/dscc` (read from `.well-known` 2026-12-26; the sign-in page opens for both mobile clients) |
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
| `GET /mobile/vehicles/<id>/tags/`, `POST` `{step: plate\|chassis, url}` | M7.1 | REAL |
| `POST /mobile/vehicles/<id>/tags/simulate/` `{step, tap: good\|replay\|other}` (only with `TAG_SIMULATOR_ENABLED`) | M7.1 | REAL |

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
| Sign-up, home, notifications, profile | the table below | M3.1 (REAL) |
| Applications and the actions on them | the second table below | M3.2 (REAL) |
| Payments and fines | the third table below | M3.3 (REAL) |
| New registration | the fourth table below | M4.1 (REAL) |
| Driving and garage | the fifth table below | M4.2 (REAL) |
| Vehicles, licences, documents, renewals | the sixth table below | M4.3 (REAL) |

### Sign-up, home, notifications and profile (M3.1, REAL)

| Method and path | Sends | Answer |
| --- | --- | --- |
| `GET /public/citizen/code/` | — | `code_length`, `resend_seconds`, `valid_minutes`, `password_rule_bn/en` (new in M3.1) |
| `POST /public/citizen/code/` | `contact`, `purpose` = `SIGNUP`, `channel` = `SMS` or `EMAIL`, `lang` | 202 `contact_hint` |
| `POST /public/citizen/signup/` | `contact`, `channel`, `code`, `password`, `full_name_bn/en` | 201; the code is checked here, not before |
| `GET /citizen/home/` | — | `profile_complete`, `unread`, `hotline`, `todo[]`, `current[]` (new in M3.1) |
| `GET /citizen/notifications/` | — | `unread`, `results[{id,event_code,subject,body,link,created_at,read_at}]` |
| `POST /citizen/notifications/<id>/read/` | `<id>` may be `all` | `unread` |
| `GET /citizen/me/` | — | `profile_complete`, `link_verified`, `identity_locked`, `profile` |
| `GET /iam/me/` | — | `contacts {email, mobile}`: which are proven |
| `POST /iam/me/contact/code/` | `contact`, `lang` | 202 `contact_hint` |
| `POST /iam/me/contact/confirm/` | `contact`, `code` | 200 |

A `todo` item: `code`, `title_bn/en`, `text_bn/en`, `reference`, `service_bn/en`, `amount`, `due_at`, `appointment {date,start_time,place_bn/en}`, `button {label_bn,label_en,target}`. A `current` item: `id`, `application_no`, `service_bn/en`, `title_bn/en`, `step`, `steps`, `target`.

**Next-action codes:** those of `workflow/next_actions.py` (`PAY_FEE`, `FILL_FORM`, `UPLOAD_DOCUMENT`, `ANSWER_RETURN`, `ANSWER_QUESTION`, `BOOK_APPOINTMENT`, `ATTEND_APPOINTMENT`, `ATTEND_EXAM`, `RETAKE_EXAM`, `COLLECT`, `DOWNLOAD_LICENCE`, `RENEW`, `WAIT_DSCC`, `WAIT_POLICE`, `WAIT_COMMITTEE`, `DONE`, `REJECTED_APPEAL`, `WITHDRAWN`) and `PAY_BILL`, a bill without an application step (a fine carries its case number). The app shows an unknown code like any other.

`target` is a page of the citizen portal. `lib/core/router/citizen_links.dart` says which ones have a screen in the app; the rest open in the browser tab.

### Applications (M3.2, REAL)

| Method and path | Sends | Answer |
| --- | --- | --- |
| `GET /citizen/my-applications/` | — | every own application, licences included, the last changed first: `id`, `application_no`, `service_bn/en`, `status_bn/en`, `colour`, `finished`, `subject` (chassis), `next_step` (as the web's `next_step`), `target` |
| `GET /citizen/my-applications/<id>/` | — | the same and `waiting_for_bn/en`, `waiting_since`, `steps[{name_bn/en,progress,date}]`, `events[{at,title_bn/en,by_bn/en}]`, `documents[{file_id,name_bn/en,status_bn/en,colour}]`, `questions[{id,question}]`, `return_reason`, `can_resubmit`, `can_withdraw`, `has_booking`, `document_types[{code,label_bn/en}]`, `upload {max_mb,extensions}` |
| `GET /citizen/my-applications/<id>/booking/` | — | `division_name_bn/en`, `can_pick`, `can_propose`, `can_cancel`, `max_dates`, `slots[{id,date,start_time,end_time,place_name_bn/en}]`, `notice_bn/en`, `booking {status_bn/en,text_bn/en,place_name_bn/en,scheduled_on,start_time,proposed_dates}` or null |
| `POST /citizen/files/` | multipart `file`, `purpose` = `APPLICATION_DOC` | 201 `id` (30 an hour) |
| `GET /citizen/my-files/<id>/` | — | the bytes of an own file (M3.3) |
| `POST /citizen/applications/<id>/clarifications/<question>/answer/` | `answer`, `file_ids[]` | 200 |
| `POST /citizen/applications/<id>/documents/` | `doc_type`, `file_id` | 201 |
| `POST /citizen/applications/<id>/resubmit/` | `note` | 200 |
| `POST /citizen/applications/<id>/withdraw/` | `reason` | 200 |
| `POST /citizen/applications/<id>/booking/` | `slot`, or `dates[]` and `note` | the booking |
| `POST /citizen/applications/<id>/booking/cancel/` | — | the booking |

`progress` is `DONE`, `CURRENT`, `FAILED` or `PENDING`; steps that were skipped are not sent. Another citizen's application is a neutral 404.

### Payments and fines (M3.3, REAL)

| Method and path | Sends | Answer |
| --- | --- | --- |
| `GET /citizen/my-payments/` | — | `total_due`, `due[bill]`, `paid[payment]`, `fines[{case_no,offence_bn/en,about_bn/en,place,at,amount,status_bn/en,colour,note_bn/en,bill,payment_no}]` |
| `GET /citizen/my-payments/bills/<id>/` | — | a bill and `payee_bn/en`, `lines[{label_bn/en,amount}]`, `channels[{code,name_bn/en,online,how_bn/en}]`, `bank_slip` (portal page or empty) |
| `POST /citizen/invoices/<id>/pay/` | `channel`, `from_app: true`; header `Idempotency-Key` | 201 `payment_no`, `redirect_url` |
| `GET /citizen/my-payments/<payment_no>/` | — | a payment; an open one is checked with the provider first |
| `GET /citizen/my-payments/<payment_no>/receipt/`, `…/bills/<id>/pdf/` | — | the PDF itself |
| `GET /public/app/paid/` | — | the page the provider returns to; it only says "go back to the app" |

A bill: `id`, `invoice_no`, `title_bn/en`, `reference`, `amount`, `due_date`, `is_overdue`, `can_pay`, `note_bn/en`. A payment: `payment_no`, `invoice_no`, `title_bn/en`, `amount`, `at`, `channel_bn/en`, `status_bn/en`, `colour`, `is_open`, `is_paid`, `outcome_bn/en`, `text_bn/en`, `has_receipt`.

### New registration (M4.1, REAL)

`GET /citizen/my-applications/<id>/form/` answers what the draft holds, which steps are complete, the choices, the papers and the upload rules. 404 once it is submitted. Saving uses the calls of the web form (root `docs/API.md`).

### Driving, garage and charging licences (M4.2, REAL)

| Method and path | Sends | Answer |
| --- | --- | --- |
| `POST /citizen/licence-applications/` | `type` = `DRIVING_LICENCE` or `GARAGE_LICENCE` | 201 `id` |
| `GET /citizen/my-licence-forms/<id>/` | — | `service_bn/en`, `bill_id` (a fee to pay first), `problem`, `sections[{code,name,help,done,inputs[]}]`, `documents[{key,name,count,required,file_ids,missing,remarks}]`, `upload`, `can_submit`; 404 when there is no form to fill |
| `PUT /citizen/licence-applications/<id>/form/` | `sections {code: {field: value}}` | 200; a refusal names the fields in `data.fields` |
| `POST /citizen/licence-applications/<id>/documents/` | `documents {key: [file id]}` | 200 |
| `POST /citizen/licence-applications/<id>/submit/`, `…/withdraw/` | —, `reason` | 200 |

An input: `code`, `label_bn/en`, `kind` (`text`, `long`, `tel`, `email`, `number`, `decimal`, `choice`, `tick`, `location`), `optional`, `required_with` (the tick that makes it wanted), `options`, `value`. A location is read as `{lat,lon,ward_bn,ward_en}` and saved as `lat` and `lon`. `GET /citizen/my-applications/<id>/` also says `licence` (use the licence calls) and `form` (`APP`, `PORTAL` or empty).

### Vehicles and licences (M4.3, REAL)

| Method and path | Sends | Answer |
| --- | --- | --- |
| `GET /citizen/mine/` | — | `cards[]`, `services[{name_bn/en,target}]` (pages of the portal) |
| `GET /citizen/mine/vehicles/<id>/<kind>/` | `kind` = `card`, `blue-book` or `plate` | the paper itself |
| `GET /citizen/mine/licences/<id>/pdf/` | — | the PDF itself |
| `POST /citizen/vehicles/<id>/fitness-renewal/` | — | 201 `id` of the application |
| `POST /citizen/licence-applications/` | `type: LICENCE_RENEWAL`, `renews` = licence id | 201 `id` |

A card: `id`, `kind` (`VEHICLE`, `LICENCE`), `title`, `number`, `subtitle`, `status`, `note`, `warning` (each `_bn/_en`), `colour`, `lines[{label,text}]`, `documents[{code,name}]`, `renewal {label,target}` or null (`target` empty: a tap starts one), `qr` (PNG, base64, or empty).

If an endpoint the app needs is missing, add it in `apps/citizen` (or the module's app) with tests and list it here as REAL.

## Change log

- 2026-12-26: M4.1, M4.2 and M4.3 endpoints REAL.
- 2026-12-26: M3.2 and M3.3 endpoints REAL.
- 2026-12-25: M3.1 endpoints REAL.
- 2026-12-07: first version for citizens and officers.
