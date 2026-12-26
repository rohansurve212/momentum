.PHONY: setup dev dev-backend dev-frontend test lint migrate eval

setup:
	test -f .env || { cp .env.example .env && python3 -c 'import pathlib, secrets; \
		p = pathlib.Path(".env"); \
		p.write_text(p.read_text().replace("SESSION_SECRET=\n", f"SESSION_SECRET={secrets.token_urlsafe(48)}\n"))'; }
	cd backend && uv sync
	cd frontend && npm ci
	cd backend && uv run pre-commit install

dev:
	docker compose up -d --wait db
	$(MAKE) migrate
	$(MAKE) -j2 dev-backend dev-frontend

dev-backend:
	cd backend && uv run uvicorn app.main:app --reload --port 8000

dev-frontend:
	cd frontend && npm run dev -- --port 5173 --strictPort

test:
	cd backend && uv run pytest
	cd frontend && npm run test

lint:
	cd backend && uv run ruff check .
	cd backend && uv run ruff format --check .
	cd backend && uv run mypy
	cd backend && uv run lint-imports
	cd frontend && npm run lint
	cd frontend && npm run typecheck

migrate:
	cd backend && uv run alembic upgrade head

eval:
	@echo "No eval suites yet"
