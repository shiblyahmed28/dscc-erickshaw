# SECURITY.md

> **Revision X (`docs/REVISION_X.md`) wins over this file.** Agreed: no masking for staff; secrets stay hidden; NIDs stay encrypted at rest and out of URLs; invented, realistic sample data (ADR-X01, ADR-X02). Masking was removed from the code in X2.1.

> **Revision W (2026-11-25) wins** where it changes security: see **§11**. §2 (Authentication) describes the passwordless citizen login that W2.1 replaces.

## 1. Data classification

> A person may exist without a NID (`nid_hash`, `nid_encrypted`, `nid_last4` all empty); everything that is stored is still encrypted and hashed, and verify refuses a person who has none.

| Class | Examples | Handling |
| --- | --- | --- |
| Restricted PII | NID number | AES-256-GCM encrypted at rest + HMAC-SHA256 hash for lookup + last 4 for search; **shown in full to staff** (X2.1, ADR-X01: `pii.plain_nid`, no reveal step, no field permission); never in a URL, query string, cache key, log line or error message; stored JSON (audit rows, form data, Blue Book snapshots) keeps it sealed (`nid_sealed`, encrypted) |
| Personal | names, DOB, mobile, email, addresses, photos | shown in full to staff (X2.1); private file storage; citizens see only their own records (rule 19) |
| Financial | payments, gateway payloads | secrets stripped from stored payloads; finance permissions only |
| Operational | registrations, zones, KPIs | role + zone scope |
| Public | verify page fields | plate, zone, status, valid until, owner initials only |

**Implementation notes (P2.1):** the NID is normalised to ASCII digits, hashed with `HMAC-SHA256(PII_HASH_PEPPER)` and encrypted with AES-256-GCM (`core/pii.py`, blob format and key rotation in ADR-007). Lookup is a POST body, never a URL; a search matches a full NID only exactly, by hash, in a POST body; error messages never carry it and audit rows keep it sealed (encrypted); staff see it in full (X2.1); production refuses to start without `PII_ENCRYPTION_KEY` and `PII_HASH_PEPPER`; in the `person` tests a fixture fails any test that leaks a 999-prefixed test NID into logs or audit rows (X2.1 widens it). **Back up the two keys: without them stored NIDs cannot be read or found.**

**National NID hub (X2.6, ADR-X29):** the per-NID counts of other city corporations come from a national hub that receives only `HMAC-SHA256(NATIONAL_NID_PEPPER, NID)`, a kind code, a count and the city code: never a name, a date of birth, an address or the NID. `NATIONAL_NID_PEPPER` is the same in every city (so one NID gives one hash) and must differ from `PII_HASH_PEPPER` (the code refuses otherwise), so the hub's hashes never match a stored `nid_hash`. The hash travels in a JSON body, never a URL; the hub stores city API keys as SHA-256 hashes, refuses any field it does not need and never logs a hash. A hash of a 10–17 digit number can be guessed by anyone who holds the pepper: keep it secret like the local pepper, and never give it to the hub (the dev mock hub has it only to make demo counts).

## 2. Authentication (Keycloak)

- Staff: password (min 12, history 5, expiry 180 days, lockout after 5 failures for 15 min) + **TOTP required**. WebAuthn optional for admins.
- Citizens: email + one-time code (6 digits, valid 5 min, 3 attempts, resend cooldown 60 s), sent by Keycloak through Gmail SMTP.
- Gmail: use a dedicated DSCC project Gmail/Workspace account with 2-Step Verification and an **app password**; never a personal account; store the app password only in `.env`/secret store. Gmail caps daily sending (roughly 500 recipients/day on free Gmail, about 2,000 on Workspace — check current Google limits); move to DSCC's own mail server or a transactional email service before go-live if volume needs it.
- Tokens (as configured in P0.4): access 5 min; SSO session 30 min idle / 10 h max (staff); `citizen-portal` client session 30 min idle / 2 h max; refresh-token rotation on; PKCE S256 for all public clients; no implicit flow and no direct (password) grants. Frontend tokens are kept in `sessionStorage` only.
- Backend validates signature (JWKS, cached and refreshed on `kid` miss), `iss`, `aud`, `exp`, `nbf`, `azp`.
- Session revocation on disable/role removal; "log out all sessions" for users and admins.

## 3. Authorisation

Fail closed: every view declares its permission map; zone scope enforced in querysets; out-of-scope = 404. Object-level checks for citizen endpoints (owner/applicant = requester's person).

## 4. Application security

| Risk | Control |
| --- | --- |
| Injection | ORM only; raw SQL only in migrations/views with parameters |
| XSS | React escaping; no `dangerouslySetInnerHTML`; CSP `default-src 'self'` (+ tile server host) |
| CSRF | Bearer tokens (no cookies for API); CSRF on Django admin only |
| File upload | allow-list MIME (pdf, jpg, png), magic-byte check, max 5 MB, SHA-256, random object keys, presigned GET ≤ 5 min, optional ClamAV in P7.1 |
| Enumeration | UUIDs; QR links use a random 22-char token and need a sign-in (public verify is retired); throttling |
| Payment fraud | gateway signature/IPN validation; amount & invoice match; idempotency; status re-query before marking paid |
| QR links (R2.2, ADR-R-004) | The QR holds `{PUBLIC_BASE_URL}/q/{token}`: 22 random characters (128 bits), **no data and no signature in the link**. Nothing is shown without a sign-in (staff login + TOTP): `/api/v1/qr/{token}/resolve/` needs a bearer token, returns ids and a path only, treats unknown and revoked tokens identically (404) for everyone who may scan; a signed-in citizen or a staff member without `profile.view_via_qr` can tell a live token from a dead one (neutral 200/403) but gets no data, which at 128 bits and 60 requests/min is not exploitable; gives citizens no data, is limited to 60 requests/min/user and logs every attempt in `ops_qr_resolution`. A re-issue revokes the old token, so a copied plate stops resolving. The old public verify page/API and the key endpoint answer 410. The signing key setting was removed in W0.2. The QR image and link are shown only to staff who may print the plate. |
| Replay/duplicates | `Idempotency-Key`, `client_uuid` on scans |
| Documents and photos (R2.3) | Shown inline in the app through 5-minute signed links created after the access check (`files.can_access`); no public file URL exists. Staff with `document.view` (all staff roles) may open person documents, vehicle photos and application documents in any zone (R-D40); citizens only their own uploads; staff photos/signatures stay restricted (R2.1). |
| Report exports (W11.1) | Dataset permission and organisation/scope checks apply when building rows. Exports are stored privately; status and download are requester-only, download links are short-lived and expire according to `FILE_URL_EXPIRES_SECONDS`, and notifications contain a link rather than an attachment. Exported owner data carries the full NID (X2.1, ADR-X01). The generic file route refuses export files to everyone, the requester and auditors included. XLSX and CSV cells that start like a formula are prefixed with an apostrophe |
| Appointments and checklists (X3.3) | Reached through the application's scope (DSCC and Police users) or by being assigned to an appointment that was not cancelled; anything else is a 404. Checklist pictures are their own file purpose (`CHECKLIST_PHOTO`, images only), attached only by their uploader, and readable only by whoever may see or fill a run that carries them (general document rights do not open them). No citizen route |
| Licence committees (X3.4) | A round is read by the sitting members of its committee and by DSCC or Police officers whose application scope holds it; anything else is a 404. A seat needs the right and the membership. A committee role gives rights without any scope, so a seat opens nothing city-wide, whoever holds it; Committee-organisation users reach nothing else of the city (no dashboard, applications, licences or documents); an ended seat closes the access its visit assignments gave, and retiring a committee ends all its seats; the super admin and the DSCC administrator manage the Committee accounts (password reset included), nobody else; they read the documents of their rounds' applications and the minutes papers (`COMMITTEE_FILE`). Minutes leave only through an audited 5-minute link. No citizen route |
| Driving licence (X6.3) | The driving licence's PDF carries the holder's photo and a QR that resolves to the licence's own profile (the X3.1 QR: a 22-char token, a bearer token needed, the token revoked on a re-issue). The **file a case** button on that profile files against `DRIVING_LICENCE`, whose payer is the **driver** (the holder), not the vehicle owner — the X4.1 payer rule. The `dl_issuing_officer`'s decision is made on the shared review page and needs `page.approvals` plus the application's own scope; the **fee must stand** (a reversed or refunded `DL_LIC` payment stops the issue, `DL_FEE_NOT_PAID`), so a licence is never issued against money that came back. The **assignment rule** (`DRIVER_LICENCE_REQUIRED_FOR_ASSIGNMENT`, off by default) refuses a driver with no valid licence only when it is on; the refusal is neutral and audited. The **retired** driver card's old rows and old PDF stay readable for the staff who may read them, but the type can no longer be created (`DRIVER_CARD_RETIRED`, `APPLICATION_TYPE_RETIRED`) — a retired type is a closed door, not a hidden one |
| Manufacturer application (X5.1) | Directors' NIDs are sealed in the application's form and shown in full to the applicant, to staff whose scope holds the application and to its committee. Speedometer certificates (`SPEEDOMETER_CERT`) open only for `page.speedometers` (and the uploader). The citizen's options call lists speedometers and limits, nothing about any person or company |
| Manufacturer issue (X5.2) | Preview and issue need `manufacturer.issue_licence` and reach only applications in that scope (otherwise 404). The company login is made without a password: Keycloak mails a set-password and authenticator link; no secret is returned, logged or audited. The applicant may give any company e-mail: the form never says whether an address has an account (ADR-X120). The account is made last and removed from Keycloak when making the login fails (a failure of the database commit after it would leave it: the issuer then gives another address). The issuer cannot send the login elsewhere while the company address is usable. Committee approval gates are checked by the server and count only the committee's own checklists |
| Company applications (X5.3) | The manufacturer is always the signed-in user's organisation, never a request value; another company's application is 404. `manufacturer.apply` is for the company administrator. A company user attaches only files they uploaded. Quota and model approval are set by the committee, never by the company. Payment returns only to the officer origin |
| Enforcement | Cases and accidents are filtered by the officer's police-division (or zone) scope on read, and the area is checked on write. Evidence and accident photos must be the recorder's own `EVIDENCE` upload; they open for the uploader, auditors and whoever may read the case or accident. The filing and accident screens show the people in full to staff; a search term (a NID) goes only in a POST body. A zone-scoped officer is offered only vehicles of their zones, may name only a vehicle's own driver in a case and opens no driving licence; a filer with a city or division scope opens any driving licence (not the list or PDF). History panels show what the reader may read; the inspector's panel shows the inspected vehicle's records without names. Citizens see only cases they pay, owned the vehicle of or drove in; the invoice goes to the payer alone and a blocked service gets the neutral text. `Idempotency-Key` belongs to one user and one request body for 24 hours. No enforcement endpoint records money |
| Chassis search (R3.2) | Open to the counter wizard and to citizens so they can pick their chassis; needs 4+ characters, returns at most 10 rows with manufacturer, model, year, colour and status only (no battery, photos or remarks), throttled to 60 a minute per user, so the master cannot be listed. The vehicle's numbers and master-filled fields are copied on the server, never trusted from the client; edits are audited. |
| Chassis claim (X11) | The claim token carries a keyed mark of the sale it was given for, never the stored code or NID hash; a replaced sale code or another buyer makes it worthless |
| Somebody else's session (X11) | Sign-up, set-password and forgot-password answer the Keycloak id of the account (`account`). A browser that still holds another person's session is signed out of it first, instead of entering as that person. Token renewals of one browser share one request, so a refresh token is never used twice |
| Acting as a citizen (X9.3, X11) | The "act as" header of a super admin is honoured on the citizen APIs only (`iam.authentication.CITIZEN_APIS`: `/citizen/`, and the citizen endpoints of driving, garage and assistant), and is audited. Adding a mobile number is not offered while acting: it would change the admin's own account |
| Officer changes to a citizen account (X11) | A temporary password and "sign out everywhere" write their audit row in the same transaction, before Keycloak is called: no change without its record. A refused form does not use up one of the officer's daily changes |
| Form-1 PDF (W5.3) | The Schedule I PDF stores the applicant's data in the object store, so it is **private**; the **NID is printed in full** (X2.1, ADR-X01). The link is a five-minute presigned URL and each issue of it is audited (`workflow.form1`, document read). The signature picture is embedded in the PDF and is read only from the applicant's own upload. |
| NID check and the mock NID portal (R3.3) | The mock portal (`nidmock/`) holds **invented data only** (ADR-X02): it accepts any NID of 10, 13 or 17 digits; its seeded records still start with 999; no photo; dev and demo only, not in the production compose stack; own database and user, own admin login, API key in `X-API-Key` (compared in constant time, 120 requests a minute). The main system sends the decrypted NID in the request body only (never in a URL, log line or error message); a failure says only "service unavailable". The check stores the result and the **names** of the differing fields, never the values; the values are shown once to the officer who pressed the button. Advisory: it never blocks an application. |
| 30-day sessions (R2.2) | Keycloak cannot restrict a longer session to one role (ADR-R-004): Remember Me (30 days) is realm-wide and the `officer-long` client follows it, so any staff member who switches a device to it (`/officer/?long=1`) or ticks Remember Me gets a 30-day SSO session. MFA (TOTP) is still required at every login; `make kc-config` refuses to run unless `officer-long` is bound to the MFA login flow. Treat police devices accordingly. |
| Brute force | throttles: OTP send 3/10 min per email address, QR resolve 60/min per user, login via Keycloak lockout |
| Secrets | env/secret store only; `.env` git-ignored; rotate on staff exit |

### Citizen API (P3.1)
Every `/citizen/*` query is filtered by the signed-in citizen (`applicant_person` or own draft); other people's rows are 404, staff tokens 403, citizen tokens on officer endpoints 403. The owner of an online application is forced server-side. Files attached to an online application must have been uploaded by that citizen. NID linking is rate-limited (5/hour) and refuses with one neutral message; an unknown NID is created, so the residual risk is that many trials could reveal which NIDs exist (mitigated by the limit, accepted for the demo). Uploads 30/hour, drafts 5/day per citizen.

### Payments (P4.2, implemented controls)
Mark paid only after the gateway's server-side `query()` confirms status, amount, currency and our merchant reference; callbacks are signature-verified by the gateway, throttled, optionally IP-allow-listed and idempotent (unique `(channel, gateway_txn_id)`, row lock on the invoice); one active online attempt per invoice; an amount mismatch fails the payment and alerts `reconciliation.manage`; merchant credentials only in the environment, never logged; stored provider payloads and API responses are scrubbed of tokens, passwords, keys and signatures (`integrations/payments/scrub.py`, tested); raw provider data is visible only with `reconciliation.manage`; the browser-return redirect never leaves our own host; every payment, verification and reversal is audited; the mock gateway, its checkout page and its HMAC exist only in `PAYMENT_MODE=mock`, and production refuses to start in mock mode unless `PAYMENT_ALLOW_MOCK=true`; a browser return never ends a payment (only the provider's query does) and a late SUCCESS is recorded and alerted; a bank slip cannot be verified by the person who recorded it.

## 5. Audit

`core_audit_log` for every create/update/delete/approve/reject/export/login/sensitive view. Snapshots keep personal data (mobile, email, address) in full and hide **secrets only**: the constant `SECRET_KEYS` / `SECRET_SUFFIXES` in `core/audit.py` (passwords, one-time codes and their hashes, tokens, keys, peppers, signatures, `nid_hash`), which no setting can change (X2.1). A NID is stored sealed (`nid_sealed`, encrypted) and the audit viewer shows it in full. DB role has no UPDATE/DELETE on the table (P7.1); retained ≥ 7 years (DSCC to confirm).

## 5b. Notifications (P3.6)

Messages never contain a NID or a mobile number: each event has a whitelisted context (`apps/notify/catalogue.py`) and templates may use only that event's variables (unknown variables, tags such as `load`/`include`, and syntax errors are refused at save and in preview). A test renders every seeded template with sample data and scans for NID-like digits. The delivery log shows addresses in full (X2.1). Gmail is protected by per-minute and per-day caps (`EMAIL_MAX_PER_MINUTE` 20, `EMAIL_MAX_PER_DAY` 400; the day cap does not apply with `EMAIL_MODE=mailpit`, ADR-X15); at 90% of the day cap holders of `notification.log_view` are told. Citizens read only their own notifications (object-level 404). `.env` with `EMAIL_MODE=gmail` sends **real** mail from every environment that uses it, including dev and e2e runs: run tests with `EMAIL_MODE=mailpit`.

## 5c. Text messages (X8.2)

**The gateway key and secret stay secret.** `SMS_API_KEY` and `SMS_API_SECRET` (CloudXino,
ADR-X121) are read from the environment, sent in the **headers** `X-API-Key` and `X-API-Secret`
(never in a URL, so never in an access log), only over `https://` to an address of
`cloudxino.com`, never along a redirect, and **never logged**:
the adapter logs the event, the outbox id and the status only. A test captures the logs while a
message is sent and asserts neither is in any of them. The start-up **fails** when
`SMS_PROVIDER=cloudxino` and the key or the secret is empty — a half-configured gateway
must not look like a working one.

**A one-time code is never readable.** The code is stored **hashed** (`PII_HASH_PEPPER`, HMAC)
and compared with `hmac.compare_digest`; the plain code is never written to the database. The
outbox row of a code message carries the text (a retry needs it) but is marked `is_otp`, and the
SMS log shows *"OTP (hidden)"* — never the code. The authoritative copy is the hash in `iam_otp`.
The audit log hides one-time codes and their hashes (the `SECRET_KEYS` list, §5).

**The text messages carry no identity number and no link.** Every event has a whitelisted
context, and the short text uses only that event's variables — a NID, a mobile number or an
address can never be baked into a text. A text carries **no link**: a link would be cut at the
character limit and would stop working.

**The rate limits.** A one-time code is limited to `OTP_MAX_PER_HOUR` (5) per contact, to
`OTP_MAX_SMS_PER_PHONE_PER_HOUR` (5) per phone per hour and to `OTP_MAX_PER_IP_PER_HOUR` per
address; a resend inside `OTP_RESEND_SECONDS` (60) is refused; after `OTP_MAX_ATTEMPTS` (5)
wrong tries the code is locked. The answers are the same whether or not the account exists, so
the endpoint cannot be used to find out who has an account.

**The log is a record, not a control.** The SMS log page has **no resend button** and the
endpoint declares **no write permission** — every write is refused. The phone is shown in full
(ADR-X01, the officer's screens show personal data unmasked); the one-time code is not.

**The environment.** `.env.example` and `.env.prod.example` carry the names and the comments but
**no value**; the real key is typed into the deployment's own `.env` by the human and never
pasted into a chat, a commit or a log. `SMS_PROVIDER=mock` is the default, so a development
environment sends nothing to the real gateway.

## 5d. The help assistants (X14, ADR-X103)

Two endpoints, two engines, no shared data tool.

| | Citizen assistant (`/assistant/citizen/message/`) | Officer assistant (`/assistant/officer/message/`) |
| --- | --- | --- |
| Who | visitor (public questions only) and citizen; staff refused | staff with `assistant.use`; citizens refused |
| Data | only the signed-in citizen's own records; no tool takes an identifier from the message to find anything | what the officer's portal pages show: same permission, same zone scope |
| Somebody else's identifier, relative or list | one fixed sentence, the same and after the same database reads whether the record exists or not | not applicable |
| Audit | none (own records) | one `VIEW_SENSITIVE` row per record shown, entity `assistant.lookup`: kind of query, record id, found / none / denied |
| Reply | an allowlist of fields (`text`, `quick_replies`, `links`, `intent`, `confidence`, `lang`) | the same |

The typed message is kept (anonymous `AssistantLog`) only for a visitor's or citizen's question that was not understood and holds no long number, e-mail address or anything that points at one record; an officer's words are never kept (they may be a person's name). Part of a number, or an owner's name, finds a vehicle only within `page.vehicles` and its scope; a role that holds only `page.fitness` or `page.enforcement` must type the whole registration, plate, chassis or motor number. A lookup's typed text, and so a NID, is never written to the audit log, a URL or a log line. Limits: a person's name cannot be recognised reliably, so such a citizen message is answered from the caller's own data or the public bank, which holds nothing about anybody. Any other engine put behind the officer endpoint (X15) gets only the permission-checked tools.

## 6. Infrastructure

HTTPS only (TLS 1.2+), HSTS, security headers (CSP, X-Content-Type-Options, Referrer-Policy, Permissions-Policy); Postgres/Redis/MinIO/Keycloak admin not exposed publicly; Keycloak admin console restricted by IP; containers run as non-root; images pinned and scanned.

## 7. Backups & recovery

Nightly `pg_dump` (encrypted) + WAL archiving; MinIO bucket replication or nightly sync; 30-day retention; quarterly restore drill (RPO 24 h, RTO 4 h for M2 — DSCC to confirm).

## 8. Privacy

Collect only Schedule I data + operational needs; demo/dev use synthetic data only; data-sharing with DNCC/BRTA/police only through approved agreements and logged API calls; citizens can view their own records.

## 9. Hardening checklist (P7.1)

- [ ] All viewsets have permission + scope tests
- [ ] `pip-audit` / `npm audit` clean of high/critical
- [ ] OWASP ZAP baseline scan — no high findings
- [ ] CSP and headers verified with securityheaders-style check
- [ ] Keycloak: brute-force detection on, admin console IP-restricted, realm export without secrets
- [ ] **No user holds the realm role `mfa-exempt-e2e` in production** (dev/test e2e only: `e2e.officer@` and `e2e.police@`; `KEYCLOAK_AUTOPROVISION_STAFF=false`, no `seed_dev_users`)
- [ ] **No staff user holds the realm role `citizen`** (it skips TOTP, ADR-W-033); the realm roles `citizen` and `mfa-exempt-e2e` both exist (a missing one switches TOTP off for everyone)
- [ ] Audit table grants append-only
- [ ] Backup restore drill passed
- [ ] Secrets rotated from demo values
- [ ] Django `check --deploy` clean
- [ ] Error pages leak no stack traces; DEBUG off

---

## 9b. Revision X findings S1–S3 (fixed in X1.1)

| # | Finding (Discovery-2) | Fix |
| --- | --- | --- |
| S1 | A citizen's form step revealed who holds an NID: `PERSON_EXISTS` carried the person's id and name, and `mode: existing` with any person id returned name, NID and age | For an ONLINE application a known NID and any person other than the citizen's own give one neutral refusal `CITIZEN_NEUTRAL_REFUSAL` (text from the DSCC settings `CITIZEN_NEUTRAL_REFUSAL_TEXT_BN/EN`); an unknown id gives the same answer. Staff steps are unchanged |
| S2 | The vehicle step accepted any existing vehicle id from a citizen | Citizens cannot use `mode: existing` for a vehicle (neutral refusal); at submit an existing vehicle must belong to the application's owner, and an online application never uses one |
| S3 | A manufacturer's own model was approved automatically, also with an expired licence | Portal models start `PENDING`, need a valid licence, and only a `model.review` holder (verification officer, CRO, DSCC admin) approves or rejects them (`/fleet/model-review/`, Chassis review → Models). X5.3 replaced this: a model is only made by a committee-approved application, and `model.review` is gone |

**Added after the independent review (X1.1 review):**
- A citizen finds a chassis only through `POST /citizen/chassis/` (X2.2, ADR-X25): the chassis number plus the sale code in the **body**, or the citizen's own NID as the recorded buyer. Every failure (unknown, wrong code, not sold, registered, blocked, not approved) is the same 200 answer with the DSCC neutral text; the same hashing and constant-time comparisons run in every case. Only keyed hashes of the code and the buyer NID are stored (`pii.code_hash`), never audited in plain. Limited to `CHASSIS_LOOKUP_RATE` (10/min) per user and per IP address; every try counts. A success returns a signed claim token tied to the citizen and the chassis, and the online vehicle step accepts a chassis id only with it.
- A citizen picking a chassis that cannot be used, or typing a number, gets the neutral refusal with no record detail; unknown and unavailable ids look alike. Duplicate-number warnings and the other vehicles' ids are removed from every citizen response (officers still see them).
- A portal driver change gives the same neutral refusal for every reason that depends on the person. **Residual:** a successful request still shows that the NID is on record (10 an hour per account).
- Steps that send a driver's NID have their own limit (`CITIZEN_NID_TRY_RATE`, 20/hour), and an online step looks up at most two drivers.
- Open: the citizen garage step still answers `GARAGE_NOT_FOUND` / `GARAGE_NOT_USABLE`.

**Throttles (X1.1, ADR-X16, ADR-X17):** every API call is throttled per user (`API_RATE_USER`, 600/min) and per address (`API_RATE_ANON`, 60/min; the public homepage and its pictures `API_RATE_HOMEPAGE`, 600/min, X10.8); citizen Form-1 steps, submit and wizard lookups also per citizen (`CITIZEN_STEP_RATE`, 60/min). The answer is the neutral `throttled` text. The health checks, the public zone list and the development mock checkout are exempt. The citizen profile and application list calls, which had been left without a limit, use the defaults too. **Residual risk:** a neutral refusal on the NID field still says that the NID is not usable; the step limit bounds how many NIDs a citizen can try.

**Driving licence — the learner permit (X6.1, ADR-X51, ADR-X52).**
- The counter entry is `application.create_counter`, held by `data_entry_operator`; it creates the **same** application type with `channel=COUNTER` and `assisted_by` set, so the audit trail says who took the application.
- The counter finds the person by NID (`person_selectors.lookup_by_nid`) or creates one. The NID travels in the POST body only — never in a URL, a query string or a cache key — and stays encrypted at rest (AES-256-GCM + HMAC + last4, ADR-007).
- The staff screens show the applicant **in full**: the NID, the mobile, the date of birth and the address (ADR-X01). No masking, no reveal endpoint.
- The age comes from `Person.date_of_birth` and `Person.age_on(today)`, never from the NID digits. A citizen refused for the age gets a neutral message (`DL_TOO_YOUNG`); the reason is never disclosed beyond the rule.
- The mock NID portal is called with the NID in the **body**; the result is shown to the officer (result, what matched, what did not) and is never put in a URL.
- The three notifications (`driving.fee_due`, `driving.returned`, `driving.approved`) carry no NID, no mobile and no address — only whitelisted template values (ADR-X02's rule, enforced by the notification completeness test).

**Driving licence — the exam (X6.2, ADR-X53).**
- The examiner's screen and its endpoints are gated on `appointment.schedule` (the time), `checklist.fill` (the marks) and `page.checklists` (the sheets); the queries are scoped like every application, so an examiner reaches only the applications in their scope.
- The applicant's data is shown **in full** on the staff screen (ADR-X01), as on every other staff screen. No masking, no reveal endpoint.
- The refusal of an exam is **neutral to the citizen** (`DL_EXAM_NOT_ELIGIBLE`, `DL_EXAM_PERMIT_EXPIRED`, `DL_EXAM_ATTEMPTS_EXHAUSTED`, `DL_EXAM_WAIT_NOT_OVER`): the message states the rule and never anything about the person's fitness or ability.
- The slot's place is taken under a **row lock** (`appointments._take`), so two examiners booking the last place cannot both get it; a cancelled exam gives the place back.
- The score sheet's marks are frozen at signing, and the pass mark that decides a result is the one the signed sheet carries: a later change of the setting never rewrites a result already given.
- `driving.exam_result` carries no NID, no mobile and no address — only the whitelisted template values (ADR-X02's rule).

**Garage and charging point licence — the application and the verification (X7.1, ADR-X56).**
- The counter entry is `application.create_counter`, held by `data_entry_operator`; it creates the **same** application type with `channel=COUNTER` and `assisted_by` set, so the audit trail says who took the application.
- The counter finds the person by NID (`person_selectors.lookup_by_nid`) or creates one. The NID travels in the POST **body** only — never in a URL, a query string or a cache key — and stays encrypted at rest (AES-256-GCM + HMAC + last4, ADR-007).
- The verification panel shows the applicant **in full** (ADR-X01): the NID, the mobile, the date of birth and the address. No masking, no reveal endpoint.
- The **premises pin** is resolved to a ward on the server; a **manual ward** needs a reason (`GAR_WARD_OVERRIDE_REASON_REQUIRED`), and the reason is stored with the application.
- The **per-NID limit** of the application takes a place of the garage limit and/or the charging limit, by the ticks; the reservation runs under the row lock like every other limit (ADR-X29), and a refusal is neutral.
- The three notifications (`garage.fee_due`, `garage.returned`, `garage.approved`) carry no NID, no mobile and no address — only the whitelisted template values (ADR-X02's rule, enforced by the notification completeness test).

## 10. Revision R changes (design; applies from the sub-phase in brackets)

- **NID display (X2.1, ADR-X01, replaces R2.2/ADR-R005):** storage stays AES-256-GCM + HMAC + last4 (ADR-007). Every staff reader sees the full NID on screens, PDFs, reports and exports and in the audit viewer; the reveal endpoint and the permissions `person.view_full_nid` and `person.view_mobile` are gone. Never log, cache or put a NID in a URL; an error never echoes one (`PERSON_EXISTS` names the person, not the number).
- **QR (R2.2, ADR-R004):** a QR/link never shows personal data to a person who is not logged in; the public verify page and API are retired (neutral "sign in" answer). Citizens only see their own records. The token is random and resolved only on the server after login, so a forged QR finds nothing.
- **Police sessions (R2.2):** staff login + MFA, 30-day sessions for the `police` role; revocation by disabling the user.
- **Mock NID portal (R3.3, ADR-R007):** a separate service with its own admin login, invented data only (ADR-X02; any NID of 10, 13 or 17 digits), never reachable from the public internet, no production data.
- **Documents/photos (R2.3):** visible to all logged-in staff incl. police in any zone (R-D40); presigned links stay short-lived and are created after the access check.
- **Demo data purge (R0.1):** `purge_demo_data --yes` deletes data and MinIO objects; it refuses unless `DEBUG` and `ALLOW_PURGE=true` are set, so it cannot run in production (`DEBUG=False`).
- **VAT / Mushak (R4.x):** BIN and rates are settings changed with a reason and audited; the Mushak serial is gap-free.

## 11. Revision W changes (design; applies from the sub-phase in brackets)

- **Files and manufacturers (audit W4):** a user of a MANUFACTURER organisation cannot read DSCC's or citizens' documents: the roles carry no `document.view` and `can_access` checks the organisation kind first. A statement is imported once per channel (hash of its rows).
- **Manufacturer isolation (W4.1):** every portal query is filtered by the manufacturer found from the user's organisation; another manufacturer's chassis, batch or model is 404 and DSCC staff or citizens get 403 on the portal. Uploaded ZIPs are read in memory only: entries are matched by file name (folders and `__MACOSX` ignored, no extraction to disk), at most 6 pictures per chassis plus 20 entries and 200 MB uncompressed in total, each picture is validated like any upload (type by content, size) and stored through `core.files.upload`. The large-body limit applies to the import endpoint only.

- **Organisation isolation (built in W1.1, ADR-W-001):** an organisation admin can neither list, read nor change another organisation's users or roles (404); roles are bound to an organisation kind in the service layer and by a database trigger; permissions an admin does not hold cannot be handed out; the super admin password comes from `.env` and is never printed, logged or audited. Original text: every organisation-owned query filters by organisation as well as zone or division; a police or manufacturer admin can neither read nor change another organisation's users, roles or settings. A missing filter is a security bug (hard rule 3 extended).
- **Citizen accounts (W2.1):** signup by email or mobile with a one-time code (6 digits, stored hashed, 5 minutes, 5 attempts, resend after 60 seconds, at most 5 per hour per target and per IP), then a password in Keycloak with brute-force protection; one account per NID; a second link attempt gets a neutral refusal; officers may relink with a reason (audited). Disposable-domain emails are refused.
- **Counter-created accounts (W2.1):** no OTP; the owner gets a one-time set-password link valid 24 hours.
- **Handover code (W7.2, ADR-W-006):** a one-time code to the owner's verified email or mobile before documents are handed over; attempts and items are logged.
- **Payee operators (W3.1, built):** counter, bank-deposit and pay-order payments need the payee's own permission (`payment.record_dscc` / `payment.record_police`) on top of `payment.record_counter`; the Police organisation sees only the treasury's invoices and payments; every recording is audited with the channel. A switched-off channel cannot be paid.
- **Counter receipt numbers (X2.3, ADR-X26):** a receipt number on a transfer or duplicate request marks its invoice paid, so it needs `payment.record_counter` and the payee's own permission (the system's own billing at submit is exempt); invoice search by NID is a POST (`/finance/invoices/search/`), refused in a GET.
- **Refunds and counter day (W3.2, built):** a refund needs three steps by different people (asker, administrator, payout recorder) while `REFUND_REQUIRES_TWO_PEOPLE` is on; each step needs the payee's own permission; the treasury's refunds are off by default; a counter day cannot be verified by its own operator and a closed day takes no more cash. Statement lines show provider transaction ids and amounts only (no payer data).
- **Payments (W3.x):** each payee has its own BIN and Mushak serial; counter and pay-order payments are recorded only by an operator of the receiving organisation; refunds need a different person from the requester and an admin decision.
- **SMS (W2.2, built):** sender masked "DSCC" (setting `SMS_SENDER_NAME`); provider credentials only in `.env` (the providers are stubs until phase I); messages contain no NID and no full names beyond what the template needs (the context holds only whitelisted values). The test outbox page exists only with the mock provider and needs `notification.log_view`; it shows every mock SMS including one-time codes, so the mock provider must never run in production (the page answers 404 with a real provider). Push tokens are kept as hashes; a device is registered only by its own signed-in user.
- **Two origins (W1.3, built):** citizen and officer portals have separate origins (dev ports 8080 and 8090); each Keycloak client allows only its own redirect origin (`configure.sh`; the seeded realm JSON agrees), dev CORS/CSRF list both. No Content-Security-Policy header exists yet, so there is nothing per origin to set; adding one is a hardening item (P7.1 checklist). In production the first Nginx server still serves every app (one origin) until `CITIZEN_BASE_URL` / `OFFICER_BASE_URL` are set; before switching a real server to two origins check Keycloak web origins and MinIO CORS for the officer origin.
- **Retired (W0.2):** the signing key setting `QR_SIGNING_PRIVATE_KEY` no longer exists; QR links are opaque and login-only (R2.2).
- **Services asked in the portal (W8.1):** a transfer's buyer and a new driver are named by NID (exact match, never echoed or stored on the request), at most 10 vehicle requests an hour per account. The owner sees only the NID they typed (in full since X2.1, ADR-X12), not the name, of a driver being added until DSCC approves, so the portal cannot turn an NID into a name. Open: a refusal (not found, under age, driving elsewhere) still says something about the person behind an NID.
- **Chassis misuse protection (X2.2 + X5.4, ADR-X44):** the citizen's silent check (above) works on the manufacturer's sale record. The sale code is made with a cryptographic random generator, returned once (`Cache-Control: no-store`, not kept in the browser's query cache), printed on a PDF that is never stored, and kept only as a keyed hash; it is never audited or logged. A buyer NID is stored encrypted + hash + last 4 and comes in a POST body. Every refused check writes one attempt row (`fleet_chassis_claim_attempt`), also for unknown numbers, and the answer is identical before and after a freeze. Repeated wrong checks or a duplicate number freeze the chassis and alert DSCC and the Police. **Residual:** whoever knows an approved chassis number can freeze it by guessing (by design; the check is rate limited per user and address).

**Citizen transfer by NID (Phase W8 audit).** Whatever is wrong with the named buyer (not registered, too young, over the NID limit), the portal gives the same refusal with no data, and a successful request returns no officer flags.

## X9.3 Citizen account management (officer side)

- Citizen accounts only; permissions per action (`citizen_account.*`); the temporary password is super-admin only, shown once (`no-store`), never stored, logged or audited.
- Keycloak is changed first and undone if the database step fails (ADR-X78); every action is audited (old → new, reason, officer). A login change, a lock and an unlock need a reason.
- A NID search is a POST body; the export has no NID filter. A per-officer hourly cap (`CITIZEN_ACCOUNT_CHANGES_PER_HOUR`) applies.
- The realm allows a username change (`editUsernameAllowed=true`) because Keycloak refuses it otherwise; the user-profile `username` attribute is editable by administrators only, so a citizen cannot change it. The CSV export prefixes cells that start with `= + - @` with an apostrophe.
- **Scope of the page (review of X9.3).** `page.citizen_accounts` is a city-wide permission: accounts have no zone, and the licences, cases, messages and history tabs show the person's records whatever the zone. Applications, vehicles, invoices and payments are narrowed to the viewer's scope. Give the permission with scope ALL only to people who may see the whole person.
- A pure 10/13/17 digit text in the free-text search is refused on GET (`NID_IN_QUERY`); the page sends it as a POST NID search. A username must be 3–64 letters, digits, `-` or `_` and must not look like a mobile number or an e-mail (it could shadow another person's sign-in).

## RD1.2 DSCC Ride: tokens and codes (ADR-RD-01)

- **Key:** `RIDE_JWT_SIGNING_KEY` (32 characters or more), never shared with the portals. Production does not start without it. With a new key every open access token stops at once; the app fetches a new one with its refresh token, so nobody has to sign in again.
- **Tokens:** a ride token opens only `/api/v1/ride/…`, and a portal token nothing there. Refresh tokens are kept as SHA-256 hashes, bound to the phone, used once; a second use ends the session and is in the audit log.
- **Codes** use the one-time codes of `iam` with purposes of their own, so a code for one step, licence or e-rickshaw is worth nothing for another.
- **Never logged:** codes, tokens, mobiles, licence numbers. A rider is searched with the mobile in the POST body. Cache keys hold hashes.
- **Text messages to third persons** (owner, emergency contact) are limited per hour or day and per number, and hold no text of the rider but a shortened name of letters only.

## X13.1 Tag keys (smart plates and chassis chips, ADR-X111)

- **The AI never sees a real key.** Keys are made and loaded by the human, at the key ceremony below. Code, tests, fixtures, logs, docs and chat hold only the published NXP test vectors (all-zero or repeated-byte keys), which exist only while `TAG_SIMULATOR_ENABLED` is on.
- **Where keys live.** A JSON file named by `TAG_KEYS_FILE`: `{"keys": {"<key id>": {"meta": hex, "file": hex, "uhf": hex}}, "suppliers": {"<supplier id>": 64 hex}}`. Mode `0400`, owner the backend's user, on an encrypted volume, mounted read-only into the backend containers only (`TAG_KEYS_HOST_FILE` in `.env.prod`, X11). `check --deploy` refuses a file other users can read (`dscc.P009`). It is not in git, not in `.env`, not in a backup that leaves the server unencrypted. The production settings refuse to start with the simulator on unless a demo install also sets `TAG_ALLOW_SIMULATOR=true` (like `SMS_ALLOW_MOCK`); `check-prod-env` only checks that both names reach the containers.
- **Key ceremony.** Two people, on the server. (1) Generate each key from a hardware random source (`openssl rand -hex 16` for AES-128, `-hex 32` for the supplier secret). (2) Write the file, set the mode and owner. (3) Store the master keys sealed in two places (the safe of DSCC and the safe of the police), as paper or an encrypted token, split between the two people. (4) Give each supplier only its own supplier secret, by a different channel from the encoding files. (5) Run `manage.py tag_sim` against a test batch on a staging server first, never on production keys. The key ids and who held what are recorded in the minutes, never the keys.
- **Rotation.** Make a new key id, add it to the file, order the next batch with it. Existing chips keep their old id until retired. Remove an old id only when no live tag uses it. A routine rotation is yearly and on any staff change among the key holders.
- **Incident steps.** A key is lost or suspected: (1) set `TAG_CLONE_ACTION=BLOCK` (it is the default) and tell the police admin; (2) put the key id's chips under review from the Tags page (filter by batch), block what is in doubt with a reason; (3) make a new key id and a new batch; (4) re-bind the vehicles in X13.2's replacement flow; (5) remove the old id from the file once its chips are retired; (6) write the incident in the audit minutes. A clone alarm on one chip is not a key incident: it is a physical copy of one chip.
- **What is logged.** The UID (or the TID), the outcome and a reason code. Never a key, the decrypted block, or a MAC (a failed check may log the first 4 bytes of a MAC for debugging, not more). A citizen is never told why a check failed (rule 19).
- **Known limits.** A copied link replays once at most, because the counter then equals the last one; a chip tapped away from the server advances its own counter, so the next online check sees a jump and only flags. The block-on-clone default lets an insider with an old link block a tag (the trade-off in ADR-X111); the history names the check, and unblocking is one audited action.

## X13.2 Chassis chips (ADR-X112)

- **Who may do what.** DSCC chassis officers (`tags.allocate`) allocate chips and hand them over; a manufacturer's own people (`tags.install`) sign for them, install them and ask for replacements, and see only their own allocations (another maker's chip answers like a chip that does not exist); inspectors and any officer with `tags.verify` tap a chip at an inspection or from a vehicle profile.
- **The check is the server's.** The tap address goes in a POST body, never in a URL. The result of a chip check at an inspection is written by the server into the inspection record and cannot be sent by the client. A recorded failure freezes the chassis and alerts the chassis officers and the Police; it cannot be erased by tapping a second chip in the same inspection.
- **Neutral to citizens.** The owner's defect notice and inspection answer carry one line ("a problem was found at the inspection; contact the office") and never the chip, the reason or the freeze. The alert has no owner audience, and no citizen endpoint returns `reason_text`.
- **Logs.** As in X13.1: the UID and the reason code; never a key, the decrypted block or a MAC beyond four bytes. The install photo is a normal private file of the manufacturer's organisation.
- **The simulator endpoint** (`/tags/simulator/`) is for development and demonstration only: it answers `TAG_SIMULATOR_OFF` when `TAG_SIMULATOR_ENABLED` is off, and production refuses to start with it on unless `TAG_ALLOW_SIMULATOR=true` is also set.

## X13.4 UHF readers and the watch list (ADR-X114)

- **One credential per reader**, generated by the server, stored only encrypted, **shown once** (no-store response) when made or rotated, never in a list, an audit row, a log or an error. A lost or stolen reader is rotated or disabled; the old credential stops at once.
- **Signed requests**: HMAC-SHA256 over reader, timestamp and body hash; 60 s window; a repeated signature is refused; a generic 401 for every authentication failure (the stale-time message is given only to a caller who proved the signature); per-reader and per-IP rate limits.
- **Counts only** go back to the device; reasons and rules stay on the server.
- **An unproven read never clears anything.** Only a tag that answered its challenge counts as proof; an EPC alone can be copied. Only a person closes a watch event.
- **Scope**: the watch list follows the officer's zone or police division; citizens have no access. The reader registry is visible only to the owner's organisation. The simulator command is development-only (rule 18).

## X13.3 Smart plates (ADR-X113)

- **Who may do what.** The collection desk and the CRO (`tags.plate_desk`) order the tags of a plate, bind them when the plate arrives and run the fitting check; any officer with `tags.verify` may check a plate. A registration outside the officer's vehicle scope is answered as an unknown QR.
- **The check is the server's.** The QR, the NFC address and the UHF read go in a POST body, never in a URL. The fitting result is written by the server into the plate order and cannot be sent by the client.
- **A plate cannot be handed over unchecked.** The handover refuses while a new plate is ordered or bound but not fitted. A mismatch alerts (CRO, police admin, in-app) and freezes nothing.
- **Neutral to citizens.** No citizen endpoint, notice or document names a plate tag, a reason or a failed leg. Only staff see `reason_text`.
- **Logs.** As in X13.1: the UID and the reason code; never a key, a decrypted block or a MAC beyond four bytes. The maker's print file lists the tag UIDs and the EPC and the vehicle QR, never a key or a secret; it is a private file of the corporation.
- **The simulator** (`TAG_SIMULATOR_ENABLED`) still never runs in production; simulated plate tags count as stock only while it is on.
