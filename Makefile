# Shortcuts for the common tasks. Everything here also works as the raw command.
.DEFAULT_GOAL := help
COMPOSE := docker compose

.PHONY: help up down restart logs ps clean pull test lint format fe-dev fe-build ci

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## ' $(MAKEFILE_LIST) | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-10s\033[0m %s\n", $$1, $$2}'

up: ## Build and start all five containers (http://localhost:8080)
	$(COMPOSE) up --build -d --wait
	@echo "\nJob Hunter is up: http://localhost:8080  (API docs: http://localhost:8000/api/docs)"

down: ## Stop the stack (keeps data)
	$(COMPOSE) down

restart: down up ## Rebuild and restart

logs: ## Follow logs from every service
	$(COMPOSE) logs -f --tail=100

ps: ## Show container status and health
	$(COMPOSE) ps

clean: ## Stop the stack and delete volumes (database, uploads, screenshots)
	$(COMPOSE) down -v --remove-orphans

pull: ## Use the images CD published to GHCR instead of building
	$(COMPOSE) pull backend worker frontend
	$(COMPOSE) up -d --no-build --wait

test: ## Backend tests (same as CI)
	cd backend && python -m pytest

lint: ## Lint backend and frontend (same as CI)
	cd backend && ruff check . && ruff format --check .
	cd frontend && npm run lint

format: ## Auto-format the backend
	cd backend && ruff format . && ruff check --fix .

fe-dev: ## Run the frontend dev server against the mock API
	cd frontend && npm run dev

fe-build: ## Production build of the frontend
	cd frontend && npm run build

ci: lint test fe-build ## Run the CI checks locally
