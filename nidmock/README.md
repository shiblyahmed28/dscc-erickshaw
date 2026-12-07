# Mock NID portal (R3.3)

A small stand-in for the Election Commission's NID service, used while DSCC has no real access.
**Development and demo only. Synthetic data only. Never part of the production stack.**

* Own Django project, own database `nidmock` (user `nidmock`) on the dev Postgres server.
* Own admin login (Django admin, `make nidmock-admin`), not Keycloak; the sign-in page is `/login/`.
* Its own port (X10.2): `NIDMOCK_PORT`, `http://localhost:8030/` by default, served at `/`: sign-in,
  dashboard, search and record view (Bangla or English), and the admin at `/admin/`. The old
  `/nidmock/…` path of the two portals answers 302 to it for one release.
* The main system calls `POST /api/v1/verify/` inside the Docker network (`NIDMOCK_URL`) with the
  header `X-API-Key`.

## Start

```bash
make nidmock-up       # creates the database and user, builds and starts the service, reloads nginx
make nidmock-seed     # ~300 invented records and the mock hub's demo cities and counts (X2.6)
make nidmock-admin    # asks for the admin login you will use at /login/
make nidmock-test     # the portal's own tests
```

Settings (all optional in development): `NIDMOCK_API_KEY` (default `dev-key`; the backend sends the
same value), `NIDMOCK_DB_PASSWORD` (default `nidmock-dev`). The portal accepts any NID of 10, 13 or 17 digits. Change
the key and the password for anything shared; put them in your own `.env`, never in git.

## The synthetic-data rule

A record's NID must have 10, 13 or 17 digits. Any NID value can be entered.
**Never load real people's data.** There is no photo (decision R-D8).

## Records

`make nidmock-seed` keeps the 200 demo NIDs `9990000000001` … `9990000000200` (every 50th
BLOCKED; names, parents and dates of birth as before) and adds 100 invented records with 10, 13 and
17-digit NIDs. Every record has Bangla and English names, parents and an address in a Dhaka South
ward. The seed is deterministic and safe to repeat. In the portal a NID is searched with a form
(POST), never in the address bar; part of a NID (4 digits or more) or a name in either language
also finds records.

Admin → NID records → add, edit, or **Import Excel / CSV** (template download on the import page):
`nid, name_bn, name_en, father_name_bn, father_name_en, mother_name_bn, mother_name_en,
date_of_birth (YYYY-MM-DD), gender (MALE/FEMALE/OTHER), present_address, permanent_address,
status (ACTIVE/BLOCKED)`. The import is all or nothing: one bad row and nothing is saved. Bangla
digits are accepted in the NID.

## API

```bash
curl -s -X POST localhost:8030/api/v1/verify/ \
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

The record page also shows the hub's latest report per city and kind for that NID (it hashes the
NID with `NATIONAL_NID_PEPPER`; without it, nothing is shown). The hub keeps no log of single checks.

## National NID hub (mock, X2.6)

The `hub` app stands in for a national service where every city corporation reports, per NID
**hash** and kind (`ERICKSHAW`, `DRIVING`, `GARAGE`, `CHARGING`, `MANUFACTURER`), how many it holds,
and asks the totals of one hash. It never receives a NID or a name: the hash is
`HMAC-SHA256(NATIONAL_NID_PEPPER, NID)`, computed by each city's server.

* `POST /api/v1/hub/report/` `{city, nid_hash, kind, count}` and
  `POST /api/v1/hub/totals/` `{nid_hash}`, each with the city's `X-API-Key`. Any other field
  is refused (400); a key reports only for its own city (403).
* City keys: `NIDMOCK_HUB_CITY_KEYS` (`DSCC:dev-hub-dscc,DNCC:dev-hub-dncc,CCC:dev-hub-ccc` in dev);
  only their SHA-256 is stored. `seed_hub` creates the cities DSCC, DNCC and CCC and, with
  `NATIONAL_NID_PEPPER` set, a few counts the other cities "hold" for demo NIDs: for example
  `9990000000001` has 2 e-rickshaws in DNCC and 1 in CCC, `9990000000002` has 5 in DNCC.
* Admin → **Counts** shows the totals per city and kind above the list; Admin → **Cities** sets a
  new key.
