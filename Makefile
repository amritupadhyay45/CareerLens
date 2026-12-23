# CareerLens developer shortcuts. Run `make help` to list them.
# macOS note: Docker Desktop's CLI may not be on PATH in a non-login shell:
#   export PATH="/Applications/Docker.app/Contents/Resources/bin:$$PATH"

BACKEND_PY := backend/venv/bin

.DEFAULT_GOAL := help
.PHONY: help db-up db-down migrate backend frontend lint test-backend test-frontend test check e2e \
        docker-build app-up app-down audit

help: ## Show this help
	@grep -E '^[a-zA-Z0-9_-]+:.*## ' $(MAKEFILE_LIST) | awk -F':.*## ' '{printf "  %-16s %s\n", $$1, $$2}'

db-up: ## Start only the PostgreSQL + pgvector container
	docker compose up -d db

db-down: ## Stop the containers (data volume is kept)
	docker compose down

migrate: ## Apply database migrations
	cd backend && ./venv/bin/alembic upgrade head

backend: ## Run the API on http://localhost:8000
	cd backend && ./venv/bin/uvicorn app.main:app --port 8000

frontend: ## Run the web app on http://localhost:5173
	cd frontend && npm run dev

lint: ## ruff + eslint
	cd backend && ./venv/bin/ruff check .
	cd frontend && npm run lint

test-backend: ## Backend tests (needs the db container)
	cd backend && ./venv/bin/python -m pytest -q

test-frontend: ## Frontend unit tests
	cd frontend && npm test

test: test-backend test-frontend ## All unit tests

check: lint test ## Everything CI runs except e2e, audits and Docker

e2e: ## Playwright end-to-end + accessibility tests (starts its own servers)
	cd e2e && npx playwright test

audit: ## Dependency vulnerability audits (see docs/SECURITY.md for the pillow exception)
	cd backend && ./venv/bin/pip-audit --ignore-vuln CVE-2026-137940
	cd frontend && npm audit --omit=dev

docker-build: ## Build both images
	docker compose --profile app build

app-up: ## Start db + backend + frontend in containers (http://localhost:3000)
	docker compose --profile app up -d --build

app-down: ## Stop the backend and frontend containers (database and its data keep running)
	docker compose --profile app rm -sf backend frontend
