# Mock NID portal (R3.3)

A small stand-in for the Election Commission's NID service, used while DSCC has no real access.
**Development and demo only. Synthetic data only. Never part of the production stack.**

* Own Django project, own database `nidmock` (user `nidmock`) on the dev Postgres server.
* Own admin login (Django admin, `make nidmock-admin`), not Keycloak.
* Served at `http://localhost:8080/nidmock/` (Nginx passes the prefix through; the portal's own URLs carry it).
* The main system calls `POST /nidmock/api/v1/verify/` with the header `X-API-Key`.

## Start

```bash
make nidmock-up       # creates the database and user, builds and starts the service, reloads nginx
make nidmock-seed     # 200 synthetic records, NIDs 9990000000001 … 9990000000200 (every 50th is BLOCKED)
make nidmock-admin    # asks for the admin login you will use at /nidmock/
make nidmock-test     # the portal's own tests
```

Settings (all optional in development): `NIDMOCK_API_KEY` (default `dev-key`; the backend sends the
same value), `NIDMOCK_DB_PASSWORD` (default `nidmock-dev`), `NIDMOCK_ALLOW_ANY` (see below). Change
the key and the password for anything shared; put them in your own `.env`, never in git.

## The synthetic-data rule

A record's NID must have 10, 13 or 17 digits and **start with 999**. The model refuses anything else
(admin form, import, seeds, shell) unless `NIDMOCK_ALLOW_ANY=true`, which must never be set in a demo.
**Never load real people's data.** There is no photo (decision R-D8).

## Records

Admin → NID records → add, edit, or **Import Excel / CSV** (template download on the import page):
`nid, name_bn, name_en, father_name_bn, father_name_en, mother_name_bn, mother_name_en,
date_of_birth (YYYY-MM-DD), gender (MALE/FEMALE/OTHER), present_address, permanent_address,
status (ACTIVE/BLOCKED)`. The import is all or nothing: one bad row and nothing is saved. Bangla
digits are accepted in the NID.

## API

```bash
curl -s -X POST localhost:8080/nidmock/api/v1/verify/ \
  -H 'X-API-Key: dev-key' -H 'Content-Type: application/json' \
  -d '{"nid":"9990000000001","name_en":"Karim Mia","date_of_birth":"1960-04-07"}'
```

Body: `nid` (required) and any of `name_bn, name_en, father_name, mother_name, date_of_birth`.
Answer: `{result: VERIFIED | PARTIAL | NOT_FOUND | BLOCKED, matched: [field…],
mismatched: [{field, submitted, on_record}], checked_at}`.

* **VERIFIED**: the NID exists and every field sent matches. **PARTIAL**: it exists and at least one
  field differs (the details are listed). **NOT_FOUND**: no such NID. **BLOCKED**: the record is blocked.
* The NID is compared after Bangla digits are converted. Names are compared after Unicode
  normalising, case folding, removing punctuation, honorifics (Md., Mst., Mohammad variants, মোঃ,
  মোছাঃ …) and extra spaces. A father's or mother's name may match the Bangla or the English
  spelling. The date of birth must be exactly equal.
* 401 without a valid key; 429 above 120 requests a minute (`NIDMOCK_RATE_LIMIT_PER_MINUTE`).

The NID is never written to a log by this service.
