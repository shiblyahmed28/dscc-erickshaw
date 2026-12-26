SHELL := /bin/bash
.DEFAULT_GOAL := help

# Compose reads .env natively; the Makefile only insists it exists.
ifneq ($(MAKECMDGOALS),help)
ifeq ($(wildcard .env),)
$(error .env is missing. Run: cp .env.example .env)
endif
endif

# pre-commit: the one on PATH, else the private one made by `make setup-dev`
TOOLS := .tools
PRECOMMIT := $(shell command -v pre-commit 2>/dev/null || echo $(TOOLS)/bin/pre-commit)
DC := docker compose
# Same project, all app profiles, so the BE/FE guards work whatever COMPOSE_PROFILES holds.
DCA := docker compose --profile backend --profile frontend
# Strict exec for the CI targets: unlike BE/FE below, these FAIL when the container is not running
# (a gate must never pass because the stack is down).
BEX := $(DCA) exec -T backend
FEX := $(DCA) exec -T frontend
# Backend tests run on every CPU thread, each worker with its own test database (ADR-W-036).
# `logical` = one worker per thread; xdist's `auto` starts one per physical core only (ADR-X13).
PYTEST_WORKERS ?= logical
PYTEST_PARALLEL = -n $(PYTEST_WORKERS) --dist worksteal
# Test runs use the whole machine (ADR-W-036): performance power mode for the length of the run
# when on mains (infra/scripts/full-speed.sh; FULL_SPEED=0 switches it off).
FULL_SPEED_RUN = bash infra/scripts/full-speed.sh
# BE/FE run a command in the backend/frontend container when it is running; otherwise they
# print a notice and succeed (until P0.2/P0.3 add the services). $(1)=phase, $(2)=command.
BE = @if $(DCA) ps --status running --services 2>/dev/null | grep -qx backend; then $(DCA) exec backend $(2); else echo "Not available yet — arrives in $(1)"; fi
FE = @if $(DCA) ps --status running --services 2>/dev/null | grep -qx frontend; then $(DCA) exec frontend $(2); else echo "Not available yet — arrives in $(1)"; fi

.PHONY: ride-sim ride-load osrm-prepare qa-fresh qa-up qa-reset qa-down qa-seed qa-run demo-seed up-demo migrate-run up-rehearsal e2e-prefix down-rehearsal ports e2e-ports seed-starter ci-gates check-theme check-realm check-nginx-headers simulate-application simulate-committee mock-statement nginx-test help up up-prefix down-prefix down restart ps logs config psql kc-psql redis-cli mail-test sms-test smoke backup restore nuke \
	nidmock-up nidmock-seed nidmock-test nidmock-admin migrate makemigrations shell createsuperuser celery-ping kc-config kc-export seed-dev-users seed-admins test test-be test-be-path test-fe e2e e2e-style lint fmt setup-dev seed api-types \
	wait-healthy lint-be lint-fe test-be-ci test-fe-ci build-fe check-migrations compose-check hygiene build-images audit ci package prod-config homepage-check \
	mobile-get mobile-check mobile-run mobile-apk-debug mobile-devices mobile-reverse mobile-logs docs-shots

help: ## List targets
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

# X10.2: the active ports and addresses, read from the resolved Compose configuration
PORTS = $(DC) --profile backend --profile frontend config --format json | python3 scripts/ports.py

up: ## Start the stack (infra; app services too when COMPOSE_PROFILES includes them)
	$(DC) up -d
	@$(MAKE) --no-print-directory ports

up-demo: ## Start the stack and load the demo data set once (X10.4; needs DEMO_STAFF_PASSWORD)
	$(DC) --profile demo up -d
	@$(FULL_SPEED_RUN) $(DC) --profile demo logs -f demo-seed
	@$(DC) --profile demo wait demo-seed >/dev/null
	@$(MAKE) --no-print-directory ports

ports: ## Print the active addresses and ports (warns when a URL in .env disagrees with its port)
	@$(PORTS)

PREFIX_PROXY_PORT ?= 8088
up-prefix: ## Start the stack and the prefix proxy (H1): the site under /erickshaw/ on PREFIX_PROXY_PORT
	$(DC) up -d
	@if [ -n "$$(docker ps -q -f name=dscc-prefix)" ]; then echo "dscc-prefix is already running"; \
	else \
		eval "$$($(PORTS) --shell)" && \
		docker run -d --name dscc-prefix --network host \
			-e PREFIX_PROXY_PORT=$(PREFIX_PROXY_PORT) -e CITIZEN_PORT=$$CITIZEN_PORT -e OFFICER_PORT=$$OFFICER_PORT \
			-v "$(CURDIR)/infra/nginx/prefix-proxy.conf:/etc/nginx/templates/default.conf.template:ro" \
			nginx:1.27-alpine >/dev/null && \
		echo "the prefix proxy is up: http://localhost:$(PREFIX_PROXY_PORT)/erickshaw/"; \
	fi

down-prefix: ## Stop the prefix proxy (H1)
	-docker rm -f dscc-prefix

up-rehearsal: ## X10.6: the VM deployment rehearsed here: production build under /erickshaw/ on https://spectrumbd.test, with demo data
	$(FULL_SPEED_RUN) scripts/vm/rehearse.sh up

e2e-prefix: ## X10.6: browser checks of the rehearsal stack (after up-rehearsal)
	$(FULL_SPEED_RUN) scripts/vm/rehearse.sh test

down-rehearsal: ## X10.6: stop the rehearsal stack (its volumes are kept)
	scripts/vm/rehearse.sh down

down: ## Stop the stack, keep volumes
	$(DC) down

restart: down up ## Stop then start

ps: ## Service status incl. health
	$(DC) ps -a

logs: ## Tail logs: make logs s=<service> (all if omitted)
	$(DC) logs -f --tail=100 $(s)

config: compose-check ## Validate compose files for every profile (alias of compose-check)

psql: ## psql into the app database
	$(DC) exec db sh -c 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'

kc-psql: ## psql into the Keycloak database
	$(DC) exec keycloak-db sh -c 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'

redis-cli: ## redis-cli
	$(DC) exec redis redis-cli

mail-test: ## Send a test email in the current EMAIL_MODE: make mail-test TO=you@example.com
	@bash infra/scripts/mail-test.sh "$(TO)"

sms-preflight: ## Check the SMS setup without sending anything (never prints the key)
	$(DC) exec -T backend python manage.py sms_preflight

sms-test: ## Send a test SMS through the configured gateway: make sms-test PHONE=01712345678
	@test -n "$(PHONE)" || { echo "usage: make sms-test PHONE=01712345678"; exit 1; }
	$(DC) exec -T backend python manage.py sms_test "$(PHONE)"

smoke: ## Run all infra smoke tests
	@for f in infra/scripts/smoke-p0.*.sh; do echo "== $$f"; bash $$f || exit 1; done

backup: ## pg_dump a database to backups/ (default: app DB; DB=<name> for another)
	@mkdir -p backups
	$(DC) exec -T -e DB_NAME="$(DB)" db sh -c 'pg_dump -U "$$POSTGRES_USER" "$${DB_NAME:-$$POSTGRES_DB}"' | gzip > backups/dscc_$$(date +%Y%m%d_%H%M%S).sql.gz
	@ls -1t backups/*.sql.gz | head -1

restore: ## DROPS and recreates the DB, then loads: make restore f=backups/<file>.sql.gz [DB=<name>]
	@test -n "$(f)" || { echo "usage: make restore f=backups/<file>.sql.gz [DB=<name>]"; exit 1; }
	@test -f "$(f)" || { echo "no such file: $(f)"; exit 1; }
	@read -p "This DROPS and recreates database '$(if $(DB),$(DB),the app DB)' and loads $(f). Type 'yes' to continue: " a; [ "$$a" = "yes" ] || { echo "aborted"; exit 1; }
	$(DC) exec -T -e DB_NAME="$(DB)" db sh -c 'D="$${DB_NAME:-$$POSTGRES_DB}"; psql -U "$$POSTGRES_USER" -d postgres -v ON_ERROR_STOP=1 -c "DROP DATABASE IF EXISTS \"$$D\" WITH (FORCE)" -c "CREATE DATABASE \"$$D\""'
	gunzip -c $(f) | $(DC) exec -T -e DB_NAME="$(DB)" db sh -c 'psql -U "$$POSTGRES_USER" -d "$${DB_NAME:-$$POSTGRES_DB}" -v ON_ERROR_STOP=1 -1 -q'
	@echo "restore: done"

nuke: ## DESTRUCTIVE: stop and delete all volumes (asks for 'yes')
	@read -p "This DELETES all data volumes. Type 'yes' to continue: " a; [ "$$a" = "yes" ] || { echo "aborted"; exit 1; }
	$(DC) --profile app down -v

# ---- Guarded targets: run in the container if it is up, else "Not available yet" ----
migrate: ## Apply migrations
	$(FULL_SPEED_RUN) $(MAKE) --no-print-directory migrate-run
migrate-run: # through "make migrate"
	$(call BE,P0.2,python manage.py migrate)
makemigrations: ## Create migrations (review the file!)
	$(call BE,P0.2,python manage.py makemigrations)
shell: ## Django shell_plus
	$(call BE,P0.2,python manage.py shell_plus)
createsuperuser: ## Create a Django admin superuser (email-based)
	@if $(DCA) ps --status running --services 2>/dev/null | grep -qx backend; then $(DCA) exec backend python manage.py createsuperuser; else echo "Not available yet — start the backend: COMPOSE_PROFILES=backend make up"; fi
kc-config: ## Re-apply env-dependent Keycloak settings (SMTP, secrets, redirect URIs)
	$(DC) run --rm keycloak-config
kc-export: ## Export the dscc realm to infra/keycloak/realm-dscc.export.json (for diffing; never overwrites the source)
	$(DC) exec -T keycloak sh -c '/opt/keycloak/bin/kcadm.sh config credentials --server http://localhost:8080 --realm master --user "$$KC_BOOTSTRAP_ADMIN_USERNAME" --password "$$KC_BOOTSTRAP_ADMIN_PASSWORD" >/dev/null && /opt/keycloak/bin/kcadm.sh create partial-export -r dscc -s exportClients=true -s exportGroupsAndRoles=true -o' > infra/keycloak/realm-dscc.export.json # internal port
	@echo "wrote infra/keycloak/realm-dscc.export.json (secrets are masked)"
seed-admins: ## Create the seeded administrators (SEED_ADMIN_EMAILS or the default list), safe to repeat
	$(BEX) python manage.py seed_admins

seed-dev-users: ## Create the dev users in Keycloak and Django (DJANGO_DEBUG=true only)
	$(call BE,P0.4,python manage.py seed_dev_users)
celery-ping: ## Ping the Celery worker
	$(call BE,P0.2,celery -A config inspect ping --timeout 5)
test: test-be test-fe ## Backend + frontend unit tests (fast, no coverage gate)
test-be: ## Backend tests (pytest, in parallel; PYTEST_WORKERS=0 runs them one at a time)
	$(FULL_SPEED_RUN) $(BEX) pytest -q $(PYTEST_PARALLEL) $(ARGS)
# test-be-path below: parallel too (the human, 2026-12-11); PYTEST_WORKERS=0 for one at a time
test-be-path: ## Backend tests for one path only (make test-be-path P=apps/workflow/tests/test_x.py)
	$(FULL_SPEED_RUN) $(BEX) pytest -q $(PYTEST_PARALLEL) $(P)
test-fe: ## Frontend unit tests (vitest)
	$(FULL_SPEED_RUN) $(FEX) npm run test
simulate-application: ## Dev only (W5.1): one synthetic application walked through every status (PAUSE=2 to watch)
	$(BEX) python manage.py simulate_application --pause $(or $(PAUSE),0)
demo-seed: ## Dev/demo only (X10.4): the demo data set on a running stack; safe to run again (SCALE=0.2 for a small one)
	$(FULL_SPEED_RUN) $(DC) --profile demo run --rm demo-seed python manage.py seed_demo --scale $(or $(SCALE),1)
osrm-prepare: ## RD1.1, once: download the map of Bangladesh (about 300 MB) and build the road data (about 4 GB RAM, 2 GB disk)
	$(FULL_SPEED_RUN) infra/scripts/osrm-prepare.sh
seed-starter: ## Dev only (X9.2): the starter data set (vehicles, drivers, makers, committee, cases); safe to run again
	$(FULL_SPEED_RUN) $(BEX) python manage.py seed_starter
simulate-committee: ## Dev only (X3.4): one synthetic model-approval application in a committee document round
	$(BEX) python manage.py simulate_committee
mock-statement: ## A mock channel statement (CSV) from our own payments: make mock-statement CHANNEL=bkash DATE=2026-11-26
	$(BEX) python manage.py mock_statement --channel $(CHANNEL) --date $(DATE)

nginx-test: ## `nginx -t` on the dev and production configuration (two portal origins, W1.3)
	@infra/nginx/test.sh

e2e: ## Playwright e2e in Docker (needs the stack up with the frontend profile)
	@$(DC) exec -T backend printenv SMS_PROVIDER | grep -qx mock \
	  || { echo "e2e: refused: the stack must be up with SMS_PROVIDER=mock (X10.7: no real SMS from automated tests)"; exit 1; }
	@n=$$(sed -n 's/^SIGNUP_MAX_PER_IP_PER_HOUR=//p' .env 2>/dev/null | tail -1); \
	if [ -z "$$n" ] || [ "$$n" -lt 300 ]; then echo "WARNING: SIGNUP_MAX_PER_IP_PER_HOUR is '$${n:-60}' in .env; a second full run within the hour will fail with 429. Set 300 (dev only) and recreate the backend (frontend/e2e/README.md)."; fi
	$(FULL_SPEED_RUN) $(DC) --profile e2e run --rm e2e
e2e-style: ## X12.1/X12.7: the smoke walk in one UI style (STYLE=classic|nothi|poth); FULL=1 runs the whole suite in that style
	@case "$(STYLE)" in classic|nothi|poth) ;; *) echo "usage: make e2e-style STYLE=nothi|poth|classic"; exit 2;; esac
	@$(DC) exec -T backend printenv SMS_PROVIDER | grep -qx mock \
	  || { echo "e2e: refused: the stack must be up with SMS_PROVIDER=mock (X10.7: no real SMS from automated tests)"; exit 1; }
	@if [ "$(FULL)" = "1" ]; then bash infra/scripts/e2e-style-full.sh $(STYLE) $(SPECS); \
	else $(FULL_SPEED_RUN) $(DC) --profile e2e run --rm -e E2E_STYLE=$(STYLE) e2e; fi
docs-shots: ## DOC1: screenshots for the proposal and the manual -> dist/docs-screens.zip (throwaway stack)
	$(FULL_SPEED_RUN) bash frontend/e2e/docs/stack.sh all
e2e-ports: ## Playwright with other ports (default 9080/9090/9030/9081), then put the stack back
	$(FULL_SPEED_RUN) bash infra/scripts/e2e-ports.sh
lint: ## All linters + type checks (backend and frontend side by side)
	@$(FULL_SPEED_RUN) $(MAKE) --no-print-directory -j2 --output-sync=target lint-be lint-fe
fmt: ## Auto-format
	$(call BE,P0.2,sh -c 'ruff check --fix . && ruff format .')
	$(call FE,P0.3,sh -c 'npm run lint:fix && npm run format')

# ---- Quality gates: `make ci` runs exactly these, in the running containers ----
wait-healthy: ## Wait until all services are healthy (WAIT_TIMEOUT seconds, default 300)
	@bash infra/scripts/wait-healthy.sh
lint-be: ## ruff check, ruff format --check, mypy (the three run side by side)
	$(BEX) sh /usr/local/bin/parallel-lint.sh "ruff check ." "ruff format --check ." "mypy apps config"
lint-fe: ## eslint, prettier --check, tsc (the three run side by side)
	$(FEX) sh /usr/local/bin/parallel-lint.sh "npm run lint" "npm run format:check" "npm run typecheck"
check-migrations: ## No missing migrations; Django system check
	$(BEX) python manage.py makemigrations --check --dry-run
	$(BEX) python manage.py check
test-be-ci: ## Backend tests with the coverage gate (pyproject [tool.coverage.report] fail_under); writes backend/coverage.xml + htmlcov/
	$(FULL_SPEED_RUN) $(BEX) pytest -q $(PYTEST_PARALLEL) --cov --cov-report=term-missing:skip-covered --cov-report=xml --cov-report=html
test-fe-ci: ## Frontend tests with the coverage thresholds (vitest.config.ts)
	$(FULL_SPEED_RUN) $(FEX) npm run coverage
build-fe: ## Production build of the four frontend apps
	$(FULL_SPEED_RUN) $(FEX) npm run build
compose-check: ## Validate docker-compose.yml (every profile) and docker-compose.prod.yml; check the ports
	$(DC) config -q
	$(DC) --profile app config -q
	$(DC) --profile e2e config -q
	$(DC) --profile demo config -q
	$(DC) --profile ride config -q
	@$(MAKE) --no-print-directory prod-config
	@python3 scripts/check_ports.py
	@python3 scripts/check_prod_env.py
	@echo "compose config OK"
setup-dev: ## One-time host tool: pre-commit in a private venv (.tools/, git-ignored) + its git hook; `make hygiene` and `make ci` need it
	@test -x $(TOOLS)/bin/pre-commit || { python3 -m venv $(TOOLS) && $(TOOLS)/bin/pip install --quiet pre-commit; }
	$(PRECOMMIT) install
	@echo "setup-dev OK: $$($(PRECOMMIT) --version)"
DOCGEN := $(DC) --profile backend exec -T backend python manage.py gen_docs
# section:document pairs whose generated part comes from the code (apps/iam/docgen.py)
DOCGEN_PAIRS := rbac:docs/RBAC.md role_matrix:docs/RBAC.md rbac_endpoints:docs/RBAC.md api:docs/API.md database:DATABASE.md
docs-gen: ## Rewrite the generated sections of RBAC.md, API.md and DATABASE.md from the code
	@set -e; for pair in $(DOCGEN_PAIRS); do s=$${pair%%:*}; f=$${pair#*:}; \
	  if ! $(DOCGEN) $$s < $$f > $$f.gen; then rm -f $$f.gen; exit 1; fi; \
	  cat $$f.gen > $$f; rm -f $$f.gen; echo "$$f: $$s regenerated"; done
check-docs: ## Fail when a generated section of those documents is out of date
	@set -e; for pair in $(DOCGEN_PAIRS); do s=$${pair%%:*}; f=$${pair#*:}; \
	  $(DOCGEN) $$s --check < $$f; done
check-theme: ## The built-in looks held by the server equal the palettes in tokens.css (X12.2)
	@$(DC) exec -T backend python manage.py shell -c "import json; from apps.core.theme_tokens import DEFAULTS; print(json.dumps(DEFAULTS))" 2>/dev/null | tail -1 | python3 scripts/check_theme_defaults.py
check-realm: ## The Keycloak realm file keeps the password policy (X18 G-005)
	@python3 scripts/check_realm_policy.py
check-nginx-headers: ## The production nginx config keeps its security headers (X18-T6)
	@python3 scripts/check_nginx_headers.py
homepage-check: ## Check the public homepage's links, translation keys and images (H1)
	@python3 scripts/check_homepage_links.py
hygiene: compose-check ## pre-commit on all files (whitespace, JSON/YAML, private keys, gitleaks, ruff, prettier, eslint)
	$(PRECOMMIT) run --all-files
package: ## Zip the deployment archive (dist-release/dscc-erickshaw-<version>.zip); VERSION=1.0.0 optional
	infra/scripts/package.sh $(VERSION)
prod-config: ## Validate docker-compose.prod.yml with the example env (no secrets needed)
	@PUBLIC_BASE_URL=http://localhost DJANGO_SECRET_KEY=x DJANGO_ALLOWED_HOSTS=localhost POSTGRES_PASSWORD=x S3_SECRET_KEY=x KEYCLOAK_ADMIN_CLIENT_SECRET=x PII_ENCRYPTION_KEY=x PII_HASH_PEPPER=x RIDE_JWT_SIGNING_KEY=x KC_DB_PASSWORD=x KC_BOOTSTRAP_ADMIN_PASSWORD=x MINIO_ROOT_PASSWORD=x EMAIL_MODE=gmail BOOTSTRAP_ADMIN_EMAIL=a@b.c VITE_MAP_TILE_URL=x docker compose -f docker-compose.prod.yml config -q && echo 'prod compose config OK'
build-images: ## Build the backend, frontend and Keycloak images (MinIO's ~17 min source build is excluded)
	$(DCA) build backend frontend keycloak
audit: ## Dependency audit, report only (never fails; blocking scanners arrive in P7.1)
	-docker run --rm -v "$(CURDIR)/backend/requirements:/r:ro" python:3.14-slim sh -c 'pip install -q pip-audit >/dev/null 2>&1 && pip-audit -r /r/prod.txt'
	-$(FEX) npm audit --omit=dev --audit-level=high
ci: ## The single local gate: stack healthy, hygiene, lint, migrations, tests with coverage gates, build
	@$(FULL_SPEED_RUN) $(MAKE) --no-print-directory ci-gates
ci-gates: # the gate itself, run through "make ci"
	@$(MAKE) --no-print-directory wait-healthy
	@$(MAKE) --no-print-directory hygiene
	@$(MAKE) --no-print-directory lint
	@$(MAKE) --no-print-directory check-migrations
	@$(MAKE) --no-print-directory check-docs
	@$(MAKE) --no-print-directory check-theme
	@$(MAKE) --no-print-directory check-realm
	@$(MAKE) --no-print-directory check-nginx-headers
	@$(MAKE) --no-print-directory homepage-check
	@$(MAKE) --no-print-directory nidmock-test
	@$(MAKE) --no-print-directory test-be-ci
	@$(MAKE) --no-print-directory test-fe-ci
	@$(MAKE) --no-print-directory build-fe
	@echo "make ci: all gates passed"

nidmock-up: ## Mock NID portal (dev/demo): create its database and start it on NIDMOCK_PORT. Safe to repeat
	$(DC) exec -T db sh /docker-entrypoint-initdb.d/02-nidmock.sh
	$(DC) --profile nidmock up -d --build nidmock
nidmock-seed: ## Load about 300 invented NID records and the mock hub's demo cities and counts (X2.6)
	$(DC) --profile nidmock exec -T nidmock python manage.py seed_records
	$(DC) --profile nidmock exec -T nidmock python manage.py seed_hub
nidmock-test: ## Tests of the mock NID portal
	$(DC) --profile nidmock exec -T nidmock python manage.py test records hub -v 1
nidmock-admin: ## Create the mock portal's own admin login (asks for a password)
	$(DC) --profile nidmock exec nidmock python manage.py createsuperuser
seed: ## Load masters (rules, calendar; safe to run again)
	$(FULL_SPEED_RUN) $(BEX) python manage.py seed_all
ride-sim: ## Dev only (RD1.3): one rider and three drivers of the ride app, from the request to the payment (ARGS="--lose-first" drops the nearest driver)
	$(BEX) python manage.py ride_sim $(ARGS)
ride-load: ## Dev only (RD1.3): 2,000 drivers send their position every 5 s for 2 minutes (DRIVERS=, LOAD_SECONDS=)
	$(FULL_SPEED_RUN) $(BEX) python manage.py ride_load --drivers $(or $(DRIVERS),2000) --seconds $(or $(LOAD_SECONDS),120)
simulate-days: ## Dev only: run the nightly compliance jobs for the next DAYS days (writes to the DB!)
	$(BEX) python manage.py simulate_days --days $(DAYS)
refresh-kpis: ## Refresh the KPI materialised view now
	$(BEX) python manage.py shell -c "from apps.reports import services, cache; services.refresh_kpi_daily(); cache.invalidate(); print('refreshed')"
purge-demo: ## Dev only: delete ALL demo data, keep masters (asks first; needs DEBUG)
	@read -p 'Delete all demo data (persons, vehicles, applications, invoices, files, audit)? [y/N] ' a && [ "$$a" = y ] && $(DCA) exec -T -e ALLOW_PURGE=true backend python manage.py purge_demo_data --yes
# seed-demo returns with W12.1, when the seed_demo command exists.
api-types: ## Regenerate frontend API types (needs backend + frontend running)
	$(call FE,P0.3,npm run api-types)

# ---- X18: the QA stack (project dscc-qa, .env.qa, ports +200; never the dev database) ----
QA = bash infra/scripts/qa.sh

qa-up: ## X18: start the isolated QA stack (writes .env.qa the first time)
	$(FULL_SPEED_RUN) $(QA) up
qa-seed: ## X18: the demo set and the QA seed on the QA stack; safe to run again
	$(FULL_SPEED_RUN) $(QA) seed
qa-run: ## X18: run targets on the QA stack: make qa-run T="ci e2e"
	$(QA) run $(T)
qa-fresh: ## X11: the first day of a new installation in a browser (right after qa-reset, once per database)
	$(FULL_SPEED_RUN) $(QA) fresh
qa-login: ## Show the password and the current code of a login of the local test system: make qa-login LOGIN=demo.officer@demo.example
	@python3 infra/scripts/qa_login.py "$(LOGIN)"

qa-down: ## X18: stop the QA stack (its data stays)
	$(QA) down
qa-reset: ## X18: delete the QA volumes only and start again (asks for 'yes')
	$(QA) reset

# ---- Mobile app (mobileapp/, Flutter; its rules are in mobileapp/AGENTS.md)
FLUTTER ?= flutter
ADB ?= $(shell command -v adb 2>/dev/null || echo $(HOME)/Android/Sdk/platform-tools/adb)
MOBILE_RUN = cd mobileapp && bash ../infra/scripts/full-speed.sh
# `local` (a laptop, HTTP allowed) or `live` (HTTPS only): make mobile-run FLAVOR=live
FLAVOR ?= local

mobile-get: ## Mobile: fetch the Dart packages
	$(MOBILE_RUN) $(FLUTTER) pub get

mobile-check: ## Mobile: format check, analyze (no issues allowed) and tests
	cd mobileapp && dart format --output=none --set-exit-if-changed lib test
	$(MOBILE_RUN) $(FLUTTER) analyze
	$(MOBILE_RUN) $(FLUTTER) test

mobile-run: ## Mobile: build and start the app on the connected phone or emulator
	$(MOBILE_RUN) $(FLUTTER) run --flavor $(FLAVOR)

mobile-apk-debug: ## Mobile: build the debug APK
	$(MOBILE_RUN) $(FLUTTER) build apk --debug --flavor $(FLAVOR)

# Release APKs for a phone, copied to mobileapp/dist/ (git-ignored); see mobileapp/tool/build_apk.sh
MOBILE_APK = eval "$$($(PORTS) --shell 2>/dev/null)"; CITIZEN_PORT=$$CITIZEN_PORT KEYCLOAK_HOST_PORT=$$KEYCLOAK_HOST_PORT FLUTTER=$(FLUTTER) bash mobileapp/tool/build_apk.sh

mobile-apk-local: ## Mobile: release APK for the laptop over USB (then make mobile-reverse)
	@$(MOBILE_APK) local

mobile-apk-wifi: ## Mobile: release APK for the laptop over Wi-Fi: make mobile-apk-wifi IP=192.168.1.20
	@$(MOBILE_APK) wifi "$(IP)"

mobile-apk-live: ## Mobile: release APK for the live server (HTTPS only)
	@FLUTTER=$(FLUTTER) bash mobileapp/tool/build_apk.sh live

mobile-devices: ## Mobile: list the connected phones and emulators
	$(ADB) devices -l

mobile-reverse: ## Mobile: let the phone reach the laptop's citizen, officer and Keycloak ports (adb reverse)
	@eval "$$($(PORTS) --shell 2>/dev/null)"; \
	for port in $${CITIZEN_PORT:-8080} $${OFFICER_PORT:-8090} $${KEYCLOAK_HOST_PORT:-8081}; do \
		$(ADB) reverse tcp:$$port tcp:$$port >/dev/null || exit 1; echo "phone localhost:$$port -> laptop"; \
	done

mobile-logs: ## Mobile: the app's log lines from the device
	$(ADB) logcat -s flutter
