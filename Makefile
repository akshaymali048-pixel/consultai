# CONSULTAI — Developer automation
# Purpose: Standardize common dev workflows (migrate, test, up/down).
# Why: Reduces onboarding friction and documents operational commands.
# Dependencies: make, Docker Compose, Python 3.12+, Node 20+.
# Future: CI targets (lint, security scan, image publish).

.PHONY: up down logs migrate revision test api worker web install-backend install-frontend

up:
	docker compose up -d postgres redis
	@echo "Postgres and Redis started. Run 'make migrate' then 'make api'."

down:
	docker compose down

logs:
	docker compose logs -f api worker

migrate:
	cd backend && alembic upgrade head

revision:
	cd backend && alembic revision --autogenerate -m "$(msg)"

test:
	cd backend && pytest tests -v

api:
	cd backend && uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

worker:
	cd backend && python -m app.worker.main

web:
	cd frontend && npm run dev

install-backend:
	cd backend && pip install -e ".[dev]"

install-frontend:
	cd frontend && npm install

stack:
	docker compose up -d
