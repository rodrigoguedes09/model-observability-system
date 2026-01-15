# Makefile for ML Observability System

.PHONY: help install setup test lint format docker-up docker-down migrate clean

help: ## Show this help message
	@echo "ML Observability System - Available Commands:"
	@echo ""
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-20s\033[0m %s\n", $$1, $$2}'

install: ## Install dependencies
	pip install -r requirements.txt

setup: install ## Setup development environment
	cp .env.example .env
	@echo "✓ Environment file created. Please update .env with your settings."

migrate: ## Run database migrations
	alembic upgrade head

migrate-create: ## Create a new migration
	@read -p "Enter migration message: " message; \
	alembic revision --autogenerate -m "$$message"

test: ## Run unit tests
	pytest tests/ -v --cov=app --cov-report=html --cov-report=term

test-unit: ## Run only unit tests
	pytest tests/unit/ -v

test-integration: ## Run only integration tests
	pytest tests/integration/ -v

lint: ## Run linting checks
	ruff check app/
	mypy app/

format: ## Format code
	black app/ tests/
	ruff check --fix app/

docker-up: ## Start all services with Docker Compose
	docker-compose up -d
	@echo "✓ Services started"
	@echo "  API: http://localhost:8000"
	@echo "  Docs: http://localhost:8000/docs"
	@echo "  PostgreSQL: localhost:5432"
	@echo "  Redis: localhost:6379"

docker-down: ## Stop all Docker services
	docker-compose down

docker-logs: ## View Docker logs
	docker-compose logs -f

docker-rebuild: ## Rebuild and restart Docker services
	docker-compose down
	docker-compose up -d --build

run: ## Run the API server locally
	uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

run-worker: ## Run Celery worker
	celery -A app.tasks worker --loglevel=info

demo: ## Run the demo script
	python examples/demo.py

clean: ## Clean up generated files
	find . -type d -name "__pycache__" -exec rm -rf {} +
	find . -type d -name "*.egg-info" -exec rm -rf {} +
	find . -type d -name ".pytest_cache" -exec rm -rf {} +
	find . -type d -name ".mypy_cache" -exec rm -rf {} +
	find . -type f -name "*.pyc" -delete
	rm -rf htmlcov/
	rm -f .coverage

db-shell: ## Open PostgreSQL shell
	docker exec -it ml_obs_postgres psql -U ml_obs_user -d ml_observability

redis-shell: ## Open Redis CLI
	docker exec -it ml_obs_redis redis-cli

health: ## Check API health
	@curl -s http://localhost:8000/health | python -m json.tool

logs-api: ## View API logs
	docker-compose logs -f api

logs-worker: ## View worker logs
	docker-compose logs -f worker

check: lint test ## Run all checks (lint + test)
