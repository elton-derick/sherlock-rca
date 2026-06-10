.PHONY: install up down migrate seed api mcp test lint eval demo

install:
	pip install -e ".[dev]"

up:
	docker compose up -d

down:
	docker compose down

migrate:
	python -m sherlock.storage.migrate

seed:
	python -m sherlock.memory.ingest --dir data/postmortems

api:
	uvicorn sherlock.api.main:app --reload --host 0.0.0.0 --port 8090

mcp:
	python -m sherlock.mcp_servers

test:
	pytest -q

lint:
	ruff check src tests
	mypy src

eval:
	python -m sherlock.evals.score_rca --dataset data/incidents

demo:
	python scripts/fire_demo_alert.py
