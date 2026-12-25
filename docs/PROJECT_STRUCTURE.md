# PROJECT_STRUCTURE.md — folders and files

> **Revision X (`docs/REVISION_X.md`) wins over this file.** Agreed: no masking for staff; secrets stay hidden; NIDs stay encrypted at rest and out of URLs; invented, realistic sample data (ADR-X01, ADR-X02). Masking was removed from the code in X2.1.

Created in P0.1–P0.3 and filled phase by phase. The phase tag after an item says when it first appears. If a file doesn't fit any folder here, ask before inventing a new top-level folder.

```
dscc-erickshaw/
├── README.md                       # overview, quick start, commands, config, doc map
├── AGENTS.md                       # rules for all AI agents (source of truth)
├── CLAUDE.md                       # Claude Code specifics; imports AGENTS.md
├── DATABASE.md                     # schema contract
├── TODO.md · STATUS.md             # what is left · where the project stands
├── CONTEXT_CLAUDE.md               # shared memory of the sessions, handoff log
├── CHANGELOG.md
├── .env.example                    # every env var with safe placeholder            [P0.1]
├── .editorconfig  .gitignore  .gitattributes  .pre-commit-config.yaml            [P0.1]
├── Makefile                        # up, down, migrate, test, lint, fmt, seed…      [P0.1]
├── docker-compose.yml              # dev stack                                     [P0.1]
├── docker-compose.prod.yml         # production-style stack, compose only (DEPLOY.md)  [pulled forward from P7.3]
├── .env.prod.example               # production settings template
├── DEPLOY.md · MANUALS.md          # deployment guide (zip, scp, SSH tunnel) · feature manuals
├── .github/
│   └── workflows/ci.yml            # lint, type-check, tests, build — calls the Makefile targets of `make ci`   [P10.1, later; P0.5 delivers the local gate]
│
├── docs/
│   ├── WORKPLAN.md  PROJECT_STRUCTURE.md  ARCHITECTURE.md  BUSINESS_RULES.md
│   ├── RBAC.md  API.md  UI_GUIDE.md  SECURITY.md  TESTING.md  DECISIONS.md  GLOSSARY.md
│   ├── geo/                        # wards, zones and DSCC's area list, with their sources
│   ├── legal/                      # Gazette PDFs (S.R.O. 384, 392) + English translation
│   ├── ai/                         # assistant docs (TOOLS, LEXICON, RUNTIME, EVALUATION) + eval/ (200 bn/en questions) [P8]
│   ├── design/                     # approved mockups (dashboard HTML), ERD exports
│   ├── prompts/                    # X*.md prompts and playbook; W0.1–W8.2 and W11.1 kept as history
│   ├── runbooks/                   # deploy, backup/restore, incident               [P7.3]
│   └── uat/                        # UAT scripts, training material (bn)            [P7.4]
│
├── infra/
│   ├── e2e/forward.mjs             # the browser tests' network: localhost ports passed on to the services [X11]
│   ├── nginx/
│   │   ├── nginx.prod.conf.template # production entry point: built apps, /api, /auth (Keycloak), /<bucket>/ (files)
│   │   ├── nginx.conf              # routes /officer /citizen /field /verify /api /auth (P0.1: /healthz + placeholder only)
│   │   ├── placeholder/index.html  # bilingual "setting up" page until the apps exist [P0.1]
│   │   └── security-headers.conf   # CSP, HSTS…                                    [P7.1]
│   ├── keycloak/
│   │   ├── Dockerfile              # Keycloak + pinned email-OTP provider JAR (SHA-checked) [P0.4]
│   │   ├── configure.sh            # env-driven kcadm step: SMTP (Mailpit/Gmail), secrets, URLs [P0.4; run by the `keycloak-config` service / make kc-config]
│   │   ├── realm/realm-dscc.json   # realm import dir mounted at /opt/keycloak/data/import — put ONLY realm files here [P0.4]
│   │   ├── themes/dscc/            # login page theme (bn/en)                       [P0.4]
│   │   └── providers/              # (empty; provider JAR is fetched in the Dockerfile)   [P0.4]
│   │       # make kc-export writes realm-dscc.export.json here (git-ignored, for diffing)
│   ├── postgres/
│   │   └── init/01-extensions.sql  # postgis, btree_gist, pg_trgm, unaccent
│   ├── minio/
│   │   ├── Dockerfile              # MinIO server + mc built from source (no official images; ADR-001) [P0.1]
│   │   └── init-buckets.sh
│   ├── scripts/                    # gen-secrets.sh, mail-test.sh, lib-env.sh, smoke-p0.*.sh (P0.1); backup/restore via Makefile; wait-for.sh later
│   │                               # full-speed.sh: tests run in performance mode (ADR-W-036)
│   └── monitoring/                 # prometheus/grafana configs                    [P7.3]
│
├── backend/
│   ├── Dockerfile
│   ├── manage.py
│   ├── pyproject.toml              # ruff, mypy, pytest config
│   ├── requirements/
│   │   ├── base.txt  dev.txt  prod.txt
│   ├── config/
│   │   ├── __init__.py  celery.py  urls.py  wsgi.py  asgi.py
│   │   ├── api_router.py           # mounts /api/v1/<app>/
│   │   └── settings/
│   │       ├── base.py  dev.py  test.py  prod.py
│   ├── apps/
│   │   ├── core/                   # framework: base models, rules, calendar, numbering, files, audit, errors
│   │   │   ├── models.py  rules.py  calendar.py  numbering.py  storage.py  audit.py
│   │   │   ├── exceptions.py  pagination.py  permissions.py  scoping.py  pii.py  i18n.py
│   │   │   ├── middleware.py  pdf.py  views.py  urls.py
│   │   │   ├── management/commands/  # seed_rules, seed_calendar, seed_all, seed_demo [P5.5]
│   │   │   └── tests/
│   │   ├── iam/                    # users, offices, roles, permissions, scopes, Keycloak sync
│   │   │   ├── authentication.py   # KeycloakJWTAuthentication
│   │   │   ├── keycloak_admin.py   # Admin API wrapper
│   │   │   ├── registry.py         # permission catalogue (code → seeds iam_permission)
│   │   │   └── …standard files
│   │   ├── geo/                    # op zones, admin zones, wards, routes, restricted roads, garages, charging, parking
│   │   │   └── fixtures/           # dscc_wards.geojson, op_zones_sample.geojson
│   │   ├── person/                 # persons, owner/driver profiles, documents, training
│   │   ├── fleet/                  # manufacturers, models, vehicles, ownership, registrations, QR, Blue Book, assignments
│   │   │   └── qr.py  plates.py  bluebook.py
│   │   ├── compliance/             # checklists, inspections, fitness certificates, annual cycles
│   │   ├── workflow/               # applications, approval engine, clarifications, appeals,
│   │   │                           # services after registration, open_requests.py (W8)
│   │   │   └── engine.py  state.py  sla.py
│   │   ├── finance/                # fee types, invoices, payments, receipts, reconciliation, refunds
│   │   ├── enforcement/            # offence types, cases, evidence, fines, accidents (W10; partly built)
│   │   ├── police/                 # divisions, ward routing, inspection places, slots, bookings, police dashboard (W6)
│   │   ├── ops/                    # QR scans (complaints are not built)
│   │   ├── notify/                 # templates, event rules, messages, emit()
│   │   ├── reports/                # status view, KPI matview, selectors, exports
│   │   ├── citizen/                # citizen-facing API views (thin; reuse services)
│   │   ├── assistant/              # AI tools + chat                                         [P8]
│   │   └── telematics/             # GPS devices, points, geofences                          [P9]
│   │
│   │   # every app follows this layout:
│   │   # <app>/
│   │   #   __init__.py apps.py enums.py models.py
│   │   #   services.py      (writes, business rules)
│   │   #   selectors.py     (reads, scoped queries)
│   │   #   serializers.py views.py urls.py filters.py permissions.py admin.py tasks.py
│   │   #   migrations/  fixtures/  tests/{factories.py,test_services.py,test_api.py,…}
│   │
│   ├── integrations/
│   │   ├── payments/  base.py mock.py bkash.py nagad.py rocket.py sslcommerz.py manual.py
│   │   ├── sms/       base.py mock.py <vendor>.py
│   │   ├── nid/       base.py off.py manual.py ec_api.py
│   │   ├── llm/       base.py openai_compatible.py mock.py            [P8.2]
│   │   └── intercc/   base.py mock.py
│   ├── templates/
│   │   ├── pdf/       plate.html  blue_book.html  fitness_certificate.html  receipt.html  rejection_letter.html
│   │   └── email/     base.html
│   ├── static/fonts/  NotoSansBengali-*.ttf  HindSiliguri-*.ttf   # embedded in PDFs
│   └── conftest.py
│
└── frontend/
    ├── Dockerfile
    ├── package.json  package-lock.json  tsconfig.json  vite.config.ts
    ├── vitest.config.ts  playwright.config.ts  components.json (shadcn)  eslint.config.js  .prettierrc
    │   # Tailwind v4 is CSS-first: no tailwind.config.ts / postcss.config.js; tokens live in src/shared/theme/tokens.css
    ├── officer/index.html  citizen/index.html  field/index.html  # Vite multi-page entries
    ├── public/        logo placeholders, manifest.webmanifest (field PWA)
    ├── e2e/           playwright specs (run in Docker: make e2e)
    └── src/
        ├── apps/
        │   ├── officer/   main.tsx  App.tsx  routes.tsx  menu.ts
        │   ├── citizen/   main.tsx  App.tsx  routes.tsx
        │   ├── field/     main.tsx  App.tsx  sw.ts (offline queue)              [P6.1]
        ├── features/                      # one folder per module
        │   ├── dashboard/  map/  applications/  approvals/  vehicles/  owners/  drivers/
        │   ├── garages/  fitness/  payments/  revenue/  enforcement/  reports/
        │   ├── manufacturer/  chassis/  police/  registration/   # manufacturer portal, chassis review (W4)
        │   #   no feature folder yet for driver licences or accidents
        │   ├── users/  roles/  settings/  notifications/  audit/  assistant/
        │   │   # each: pages/  components/  api/  hooks/  types.ts  index.ts
        ├── shared/
        │   ├── api/        client.ts  schema.d.ts (generated)  errors.ts
        │   ├── auth/       oidc.ts  AuthProvider.tsx  useMe.ts  Can.tsx  RequirePermission.tsx
        │   ├── i18n/       index.ts  format.ts (bn digits, money, dates)
        │   ├── theme/      tokens.css  ThemeProvider.tsx  ThemeSwitch.tsx
        │   ├── layout/     OfficerLayout.tsx  CitizenLayout.tsx  Sidebar.tsx  TopBar.tsx  Footer.tsx
        │   ├── components/ ui/ (shadcn)  DataTable  KpiTile  StatusChip  PlateBadge  ZoneSwatch
        │   │               Timeline  FileUpload  NidInput  NidValue  EmptyState  ConfirmDialog
        │   ├── charts/     EChart wrapper + presets
        │   ├── map/        BaseMap.tsx  layers/*
        │   └── utils/
        ├── locales/
        │   ├── bn/  common.json  nav.json  dashboard.json  application.json  vehicle.json  person.json
        │   │        finance.json  rbac.json  validation.json  …
        │   └── en/  (same files, same keys)
        └── test/   setup.ts  utils.tsx
```

## Naming rules

| Thing | Convention | Example |
| --- | --- | --- |
| Django app | short singular noun | `fleet`, `finance` |
| Model | singular PascalCase | `Registration`, `ApprovalTask` |
| Service function | verb_noun | `issue_registration()`, `record_payment()` |
| Selector | noun or get_/list_ | `vehicle_status_list()`, `get_owner_summary()` |
| API path | plural kebab | `/api/v1/fleet/registrations/`, `/api/v1/workflow/approval-tasks/` |
| Permission code | `<module>.<action>` | `registration.approve`, `person.verify_nid` |
| React component | PascalCase file | `OwnerProfilePage.tsx` |
| Hook | `use` + noun | `useRegistrations()` |
| i18n key | `namespace:section.key` | `vehicle:profile.chassisNo` |
| Branch | `master` only (no feature branches) | `master` |
| Phase tag | `phase-<n>` | `phase-3` |
