# ==============================================================================
# ReplyPilot - DevOps & Automation Makefile
# ==============================================================================

.DEFAULT_GOAL := help
SHELL := /bin/bash

.PHONY: help dev dev-build build stop down clean logs ps test test-unit lint format migrate seed install

help: ## Show this help message
	@echo "ReplyPilot - Development & Infrastructure Commands"
	@echo "=================================================="
	@awk 'BEGIN {FS = ":.*?## "} /^[a-zA-Z_-]+:.*?## / {printf "  \033[36m%-16s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)

dev: ## Start all local services in Docker Compose (Postgres, Redis, API, Worker, Beat, Web)
	docker compose up -d

dev-build: ## Build images and start all services in Docker Compose
	docker compose up -d --build

build: ## Build all Docker container images
	docker compose build

stop: ## Stop all running Docker containers
	docker compose stop

down: ## Stop and remove all Docker containers and networks
	docker compose down

clean: ## Stop and remove containers, networks, and persistent data volumes
	docker compose down -v

logs: ## Tail real-time logs from all running containers
	docker compose logs -f

ps: ## View status of all running containers
	docker compose ps

test: ## Execute the full Pytest test suite
	pytest -v --tb=short

test-unit: ## Execute unit tests only (fast)
	pytest -v -m unit

lint: ## Run code linters (Ruff) and static type checker (Mypy)
	ruff check .
	mypy --config-file pyproject.toml packages apps

format: ## Automatically format codebase with Ruff
	ruff format .

migrate: ## Run Alembic database migrations to latest head
	docker compose exec api alembic -c apps/api/alembic.ini upgrade head || python -m alembic upgrade head

seed: ## Seed database with initial agencies, tenants, locations, and mock reviews
	docker compose exec api python scripts/seed.py || python scripts/seed.py

install: ## Install editable packages and local developer dependencies
	pip install --upgrade pip
	pip install -e ./packages/google
	pip install -e ./packages/ai
	pip install -e ./apps/api[test]
	pip install -e ./apps/worker
	pip install -r requirements-dev.txt
