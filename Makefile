SHELL := /bin/bash
.DEFAULT_GOAL := help

# Compose reads .env natively; the Makefile only insists it exists.
ifeq ($(wildcard .env),)
$(error .env is missing. Run: cp .env.example .env)
endif

DC := docker compose
NOT_YET = @echo "Not available yet — arrives in $(1)"

.PHONY: help up down restart ps logs config psql kc-psql redis-cli mail-test smoke backup restore nuke \
	migrate makemigrations shell test test-be test-fe e2e lint fmt seed seed-demo api-types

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

# ---- Guarded targets: real implementations arrive with P0.2 / P0.3 ----
migrate: ## Apply migrations (P0.2)
	$(call NOT_YET,P0.2)
makemigrations: ## Create migrations (P0.2)
	$(call NOT_YET,P0.2)
shell: ## Django shell_plus (P0.2)
	$(call NOT_YET,P0.2)
test: ## Backend + frontend unit tests (P0.2/P0.3)
	$(call NOT_YET,P0.2/P0.3)
test-be: ## Backend tests (P0.2)
	$(call NOT_YET,P0.2)
test-fe: ## Frontend tests (P0.3)
	$(call NOT_YET,P0.3)
e2e: ## Playwright e2e (P0.3)
	$(call NOT_YET,P0.3)
lint: ## All linters (P0.2/P0.3)
	$(call NOT_YET,P0.2/P0.3)
fmt: ## Auto-format (P0.2/P0.3)
	$(call NOT_YET,P0.2/P0.3)
seed: ## Load masters (P1.1+)
	$(call NOT_YET,P1.1)
seed-demo: ## Load demo data (P5.5)
	$(call NOT_YET,P5.5)
api-types: ## Regenerate frontend API types (P0.3)
	$(call NOT_YET,P0.3)
