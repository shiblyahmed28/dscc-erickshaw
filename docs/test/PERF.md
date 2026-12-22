# PERF — X18 T8 (performance smoke and operations)

All on the isolated QA stack (`dscc-qa`). Numbers are from one laptop (8 threads, 31 GB), with the
application, the database and the load tool on the same machine. They show relative cost, not the
production latency.

## Data set

`manage.py seed_qa_load` (QA only; every row is marked `LOAD`; `--remove` takes exactly those
rows out again): 40,000 owners, 50,000 vehicles, 40,000 registrations, 80,000 applications and
200,000 invoices, in batches of 5,000 (4 m 44 s). It was removed after the drill.

## Endpoints (`manage.py perf_smoke endpoints --runs 20`)

Each call goes through the real router and middleware as the super admin or a citizen; one warm-up,
then 20 timed calls. The target is p95 under 800 ms. The slowest is now the settings list (183 ms).

| endpoint | before: p95 ms / queries | after: p95 ms / queries |
| --- | ---: | ---: |
| applications list | 814 / 2 | 63 / 2 |
| applications, by state | 454 / 2 | 45 / 2 |
| vehicles list | 422 / 27 | 115 / 3 |
| registrations list | 1,061 / 228 | 133 / 8 |
| invoices list | 937 / 3 | 44 / 3 |
| settings list | 1,515 / 374 | 183 / 1 |
| enforcement cases | 367 / 87 | 115 / 20 |
| citizen applications | 87 / 29 | 14 / 1 |

Full table after the fixes (the last run):

| endpoint | as | p50 ms | p95 ms | queries | status |
| --- | --- | ---: | ---: | ---: | --- |
| `/api/v1/workflow/applications/?page_size=25` | officer | 48 | 63 | 2 | 200 |
| `/api/v1/workflow/applications/?state=UNDER_DSCC_VERIFICATION&page_size=25` | officer | 37 | 45 | 2 | 200 |
| `/api/v1/workflow/applications/?search=LOAD-A-00001` | officer | 55 | 72 | 2 | 200 |
| `/api/v1/fleet/vehicles/?page_size=25` | officer | 91 | 115 | 3 | 200 |
| `/api/v1/fleet/vehicles/?search=LOADCH0000` | officer | 98 | 115 | 3 | 200 |
| `/api/v1/fleet/registrations/?page_size=25` | officer | 103 | 133 | 8 | 200 |
| `/api/v1/person/persons/?page_size=25` | officer | 74 | 107 | 2 | 200 |
| `/api/v1/person/persons/?search=LOAD` | officer | 68 | 78 | 2 | 200 |
| `/api/v1/finance/invoices/?page_size=25` | officer | 38 | 44 | 3 | 200 |
| `/api/v1/finance/invoices/?status=UNPAID&page_size=25` | officer | 32 | 40 | 3 | 200 |
| `/api/v1/finance/payments/` | officer | 26 | 34 | 2 | 200 |
| `/api/v1/enforcement/cases/` | officer | 90 | 115 | 20 | 200 |
| `/api/v1/core/audit-logs/` | officer | 11 | 15 | 2 | 200 |
| `/api/v1/iam/users/` | officer | 20 | 25 | 7 | 200 |
| `/api/v1/geo/op-zones/` | officer | 10 | 11 | 1 | 200 |
| `/api/v1/core/settings/` | officer | 153 | 183 | 1 | 200 |
| `/api/v1/notify/messages/` | officer | 15 | 20 | 2 | 200 |
| `/api/v1/reports/kpis/` | officer | 13 | 14 | 0 | 200 |
| `/api/v1/reports/pipeline/` | officer | 13 | 14 | 0 | 200 |
| `/api/v1/reports/map-summary/` | officer | 10 | 12 | 0 | 200 |
| `/api/v1/reports/activity/` | officer | 33 | 52 | 5 | 200 |
| `/api/v1/reports/fixed/reports/` | officer | 13 | 13 | 0 | 200 |
| `/api/v1/citizen/applications/` | citizen | 10 | 14 | 1 | 200 |
| `/api/v1/citizen/actions/` | citizen | 10 | 15 | 1 | 200 |
| `/api/v1/citizen/vehicles/` | citizen | 5 | 7 | 1 | 200 |
| `/api/v1/citizen/invoices/` | citizen | 16 | 19 | 2 | 200 |
| `/api/v1/citizen/dues/` | citizen | 16 | 19 | 6 | 200 |
| `/api/v1/citizen/notifications/` | citizen | 4 | 6 | 2 | 200 |

The dashboard KPIs, the pipeline and the map summary answer from the report cache (0 queries).

## What was slow and why (B-016)

- One query per row in the registrations list (eligibility, documents, QR token: 9 per row), the
  vehicle list (the owner), the case list (the fine invoice and its lines and payee), and the
  settings list (two per setting). Each now reads the page in a few queries and has a test that the
  number of queries is the same for 2 rows and for 6.
- The city's name was read from 14 settings every time a status word was filled in (28 queries for
  one citizen list). `core/city.get_city` is cached; any saved setting and a new day refresh it.
- `DISTINCT` over the whole application row sorted 80,000 rows on disk. The query joins only
  single-row relations, so it is gone.
- No index for "newest first": three indexes (`workflow.0021`, `finance.0020`, `fleet.0029`;
  migrated forward, back and forward on the QA database).

## Concurrent users (`perf_smoke load`, 50 users, 300 seconds, three processes)

Citizen home, citizen actions, application detail and the officer queue in turn, with no think time,
as 3 processes of 17 threads each (the production image runs 3 gunicorn workers), throttling off for
the run. 26,000 requests per call kind in total, **0 errors**.

| call | before the indexes: p50 / p95 ms | after: p50 / p95 ms |
| --- | ---: | ---: |
| citizen home | 360 / 740 | 260 / 740 |
| citizen actions | 320 / 610 | 225 / 600 |
| application detail | 870 / 1,360 | 620 / 1,380 |
| officer queue | 1,780 / 3,680 | 830 / 1,920 |

The throughput rose by a half. These are saturation figures (the machine's 8 threads are all busy
and the load tool takes some); one application detail alone takes 21 ms and 5 queries. See G-013.
With the default throttle (600 requests a minute for a user) a single user is refused with 429 above
that rate, as designed: a first run with two shared users showed it.

## Operations

- `makemigrations --check`: no change pending.
- Migrate a fresh database from zero (a scratch database `t8_zero` on the QA server): 2 m 38 s,
  `migrate --check` clean.
- `manage.py check --deploy` with `ENV=production` also runs the production settings check
  (`core/checks.py`): `dscc.P001` DEBUG on, `P002` default or short secret key, `P003` allowed hosts
  not set, `P004` the demo inspection date allowed, `P005` the inspector may countersign,
  `P006` the mock payment, `P007` the mock NID. A demonstration may keep the mocks only by saying so
  (`PAYMENT_ALLOW_MOCK`, `NID_ALLOW_MOCK`). Twelve tests.
- **Backup and restore drill** (`infra/scripts/qa-drill.sh`, QA stack only): backup of both
  databases and the stored files (31 s, 489 MB, with the load set) and the facts (row counts and
  the hash of three stored files); `make qa-reset` deleted the QA volumes (applications 0, invoices
  0); restore (2 m 10 s); facts identical (80,211 applications, 200,483 invoices, 40,195 persons,
  50,127 vehicles, 40,059 registrations, 202 users, 2,782 files; the three files match their
  recorded hash); `check_integrity`. The findings were only my load rows ("finished but no
  registration", an artefact of the generator) and the six tag objects of B-015.
  Restoring a stack other than the QA one uses `scripts/vm/backup.sh` and `restore.sh` (not run
  here).
