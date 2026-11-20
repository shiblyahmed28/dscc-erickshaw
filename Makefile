SHELL := /bin/bash
.DEFAULT_GOAL := help

# Compose reads .env natively; the Makefile only insists it exists.
ifneq ($(MAKECMDGOALS),help)
ifeq ($(wildcard .env),)
$(error .env is missing. Run: cp .env.example .env)
endif
endif

DC := docker compose
# BE/FE run a command in the backend/frontend container when it is running; otherwise they
# print a notice and succeed (until P0.2/P0.3 add the services). $(1)=phase, $(2)=command.
BE = @if $(DC) ps --status running --services 2>/dev/null | grep -qx backend; then $(DC) exec backend $(2); else echo "Not available yet — arrives in $(1)"; fi
FE = @if $(DC) ps --status running --services 2>/dev/null | grep -qx frontend; then $(DC) exec frontend $(2); else echo "Not available yet — arrives in $(1)"; fi

.PHONY: help up down restart ps logs config psql kc-psql redis-cli mail-test smoke backup restore nuke \
	migrate makemigrations shell createsuperuser celery-ping test test-be test-fe e2e lint fmt seed seed-demo api-types

help: ## List targets
	@grep -E '^[a-zA-Z_-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}'

up: ## Start the stack (infra; app services too when COMPOSE_PROFILES includes them)
	$(DC) up -d

down: ## Stop the stack, keep volumes
	$(DC) down

restart: down up ## Stop then start

ps: ## Service status incl. health
	$(DC) ps -a

logs: ## Tail logs: make logs s=<service> (all if omitted)
	$(DC) logs -f --tail=100 $(s)

config: ## Validate compose files (default and app profile)
	$(DC) config -q
	$(DC) --profile app config -q
	@echo "compose config OK"

psql: ## psql into the app database
	$(DC) exec db sh -c 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'

kc-psql: ## psql into the Keycloak database
	$(DC) exec keycloak-db sh -c 'psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'

redis-cli: ## redis-cli
	$(DC) exec redis redis-cli

mail-test: ## Send a test email in the current EMAIL_MODE: make mail-test TO=you@example.com
	@bash infra/scripts/mail-test.sh "$(TO)"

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
	$(call BE,P0.2,python manage.py migrate)
makemigrations: ## Create migrations (review the file!)
	$(call BE,P0.2,python manage.py makemigrations)
shell: ## Django shell_plus
	$(call BE,P0.2,python manage.py shell_plus)
createsuperuser: ## Create a Django admin superuser (email-based)
	@if $(DC) ps --status running --services 2>/dev/null | grep -qx backend; then $(DC) exec backend python manage.py createsuperuser; else echo "Not available yet — start the backend: COMPOSE_PROFILES=backend make up"; fi
celery-ping: ## Ping the Celery worker
	$(call BE,P0.2,celery -A config inspect ping --timeout 5)
test: test-be test-fe ## Backend + frontend unit tests
test-be: ## Backend tests (pytest)
	$(call BE,P0.2,pytest -q)
test-fe: ## Frontend tests (P0.3)
	$(call FE,P0.3,npm run test)
e2e: ## Playwright e2e (P0.3)
	$(call FE,P0.3,npm run e2e)
lint: ## All linters + type checks
	$(call BE,P0.2,sh -c 'ruff check . && ruff format --check . && mypy apps config')
	$(call FE,P0.3,npm run lint)
fmt: ## Auto-format
	$(call BE,P0.2,sh -c 'ruff check --fix . && ruff format .')
	$(call FE,P0.3,npm run fmt)
seed: ## Load masters (P1.1+)
	$(call BE,P1.1,python manage.py seed)
seed-demo: ## Load demo data (P5.5)
	$(call BE,P5.5,python manage.py seed_demo)
api-types: ## Regenerate frontend API types (P0.3)
	$(call FE,P0.3,npm run api-types)
