COMPOSE = docker compose -f infra/docker-compose.yml

.PHONY: up down logs ps seed migrate test lint

up:
	$(COMPOSE) up -d --build

down:
	$(COMPOSE) down

logs:
	$(COMPOSE) logs -f api worker

ps:
	$(COMPOSE) ps

seed:
	$(COMPOSE) exec api python -m scripts.seed_data

migrate:
	$(COMPOSE) exec api alembic upgrade head

test:
	pytest -q

lint:
	ruff check .
