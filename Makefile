# Run Ruff checks and manage the local Docker Compose environment.
.DEFAULT_GOAL := help
.PHONY: help lint lint-fix format format-check check test test-integration up down down-clean seed-local-students

## Compose Variables
COMPOSE_BUILD := docker compose build
COMPOSE_EXEC := docker compose exec
COMPOSE_RUN := docker compose run --rm
COMPOSE_UP := docker compose up
COMPOSE_DOWN := docker compose down

help: ## Show available commands and their descriptions.
	@awk 'BEGIN { print "Usage: make <command>\n" } /^[a-zA-Z0-9_-]+:.*## / { split($$0, parts, "## "); split(parts[1], target, ":"); printf "  %-16s %s\n", target[1], parts[2] }' $(MAKEFILE_LIST)

lint: ## Check code for lint errors with Ruff.
	uv run --locked ruff check .

lint-fix: ## Apply automatic Ruff lint fixes.
	uv run --locked ruff check --fix .

format: ## Format Python files with Ruff.
	uv run --locked ruff format .

format-check: ## Check formatting without changing files.
	uv run --locked ruff format --check .

check: lint format-check ## Run lint and formatting checks.

test: ## Run isolated unit and HTTP tests.
	uv run --locked pytest tests --ignore=tests/test_postgresql_reservations.py --cov=src --cov-report=term-missing

test-integration: ## Run migrations and integration tests in disposable PostgreSQL 17.
	sh scripts/test_integration.sh

up: ## Build and start the API and its dependencies.
	$(COMPOSE_UP) --build --detach --wait api

down: ## Stop and remove local containers, preserving database volumes.
	$(COMPOSE_DOWN)

down-clean: ## Stop services and remove volumes and orphans; deletes local database data.
	$(COMPOSE_DOWN) -v --remove-orphans

## --- Database ---

alembic-upgrade: ## Apply Alembic migrations up to head (needs the db container)
	$(COMPOSE_EXEC) -T api alembic -c /app/alembic.ini upgrade head

seed-local-students: ## Seed local students.
	$(COMPOSE_EXEC) -T postgres sh -c 'exec psql -v ON_ERROR_STOP=1 -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"' < scripts/seed_local_students.sql

alembic-revision: ## Create a new Alembic revision (usage: make alembic-revision msg="your message")
	uv run --locked alembic revision --autogenerate -m "$(msg)"

enter-db: ## Straight access to database service.
	$(COMPOSE_EXEC) postgres sh -c 'exec psql -U "$$POSTGRES_USER" -d "$$POSTGRES_DB"'

## --- Terraform ---

## Terraform Variables
ENVIRONMENT ?= qa
ifneq ($(filter init validate plan apply,$(MAKECMDGOALS)),)
ifneq ($(words $(ENVIRONMENT)):$(filter qa staging prod,$(ENVIRONMENT)),1:$(ENVIRONMENT))
$(error ENVIRONMENT must be qa, staging or prod)
endif
endif
TERRAFORM_CHANGE_DIR := TF_DATA_DIR="$(CURDIR)/terraform/.terraform/$(ENVIRONMENT)" terraform -chdir=terraform

init: ## Initialize a new or existing Terraform working directory.
	@test -n "$(TF_STATE_ACCOUNT)" || (echo "Set TF_STATE_ACCOUNT" >&2; exit 1)
	$(TERRAFORM_CHANGE_DIR) init -backend-config="storage_account_name=$(TF_STATE_ACCOUNT)" -backend-config="key=loan-$(ENVIRONMENT).tfstate"

validate: ## Validate the configuration files in a directory.
	$(TERRAFORM_CHANGE_DIR) validate

plan: validate ## Validate and generate an execution plan.
	$(TERRAFORM_CHANGE_DIR) plan -var-file=$(ENVIRONMENT).tfvars.example -var="environment=$(ENVIRONMENT)" -out $(ENVIRONMENT).tfplan

apply: ## Creates or updates infrastructure according to Terraform configuration files.
	$(TERRAFORM_CHANGE_DIR) apply $(ENVIRONMENT).tfplan
