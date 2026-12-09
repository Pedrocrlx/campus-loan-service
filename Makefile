# Run Ruff checks and manage the local Docker Compose environment.
.DEFAULT_GOAL := help
.PHONY: help lint lint-fix format format-check check test up down down-clean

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

test: ## Run the test suite with pytest.
	uv run --locked pytest

up: ## Build and start local services; seed a fresh database volume.
	docker compose up --build

down: ## Stop and remove local containers, preserving database volumes.
	docker compose down

down-clean: ## Stop services and remove volumes and orphans; deletes local database data.
	docker compose down -v --remove-orphans

api-local: ## Run API local to test CosmosDB deployed
	uv run --locked --env-file .env uvicorn src.main:app --reload
