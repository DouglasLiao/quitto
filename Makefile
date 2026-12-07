.PHONY: up down build logs lint local-install local-backend local-frontend \
	test test-backend test-frontend test-frontend-unit test-frontend-component \
	test-landing test-e2e

# Docker Commands (Default)
up:
	docker compose up --build

run:
	docker compose up

down:
	docker compose down

build:
	docker compose build
	docker compose up -d
	docker compose exec backend python manage.py migrate
	docker compose logs -f

migrate:
	docker compose exec backend python manage.py migrate

logs:
	docker compose logs -f

docker-lint:
	docker compose exec payroll-backend ruff check .
	docker compose exec payroll-frontend npm run lint

# Test Pipeline (Docker) ───────────────────────────────────────────────────
TEST_COMPOSE = docker compose -f docker-compose.test.yml

# Everything except e2e (which needs the dev stack up + seeded).
test: test-backend test-frontend test-landing

# Backend: pytest against an ephemeral tmpfs Postgres (created + dropped per run).
test-backend:
	$(TEST_COMPOSE) run --rm backend-test
	$(TEST_COMPOSE) down -v

# Frontend: unit (Vitest + build) and component (Cypress, real Chrome).
test-frontend: test-frontend-unit test-frontend-component

test-frontend-unit:
	$(TEST_COMPOSE) run --rm frontend-unit

test-frontend-component:
	$(TEST_COMPOSE) run --rm frontend-component

# Landing page: lint + build.
test-landing:
	$(TEST_COMPOSE) run --rm landing-build

# E2E (Playwright) against the running dev stack via the api-gateway.
# Brings the stack up, migrates + seeds the e2e user, then runs the specs.
test-e2e:
	docker compose up -d
	docker compose exec backend python manage.py migrate
	docker compose exec backend python manage.py populate_db
	docker compose -f docker-compose.yml -f docker-compose.test.yml run --rm frontend-e2e

# Local Commands (Legacy)
local-install:
	cd payroll-backend && python3 -m venv venv && ./venv/bin/pip install -r requirements.txt
	cd payroll-frontend && npm install

local-backend:
	cd payroll-backend && ./venv/bin/python3 manage.py runserver 0.0.0.0:8000

local-frontend:
	cd payroll-frontend && npm run dev

lint:
	cd payroll-backend && ./venv/bin/ruff check .
	cd payroll-frontend && npm run lint
