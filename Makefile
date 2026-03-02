.PHONY: help install dev start-infra stop-infra worker ingest-sample clean test

help:
	@echo "Temporal Ingestion Pipeline - Available Commands:"
	@echo ""
	@echo "  make install       - Install dependencies"
	@echo "  make dev           - Install dev dependencies"
	@echo "  make start-infra   - Start Docker infrastructure"
	@echo "  make stop-infra    - Stop Docker infrastructure"
	@echo "  make worker        - Start Temporal worker"
	@echo "  make ingest-sample - Run sample ingestion"
	@echo "  make test          - Run tests"
	@echo "  make clean         - Clean artifacts"
	@echo ""

install:
	pip install -r requirements.txt

dev:
	pip install -r requirements.txt
	pip install pytest pytest-asyncio black mypy

start-infra:
	docker compose -f docker/docker-compose.yml up -d
	@echo ""
	@echo "✅ Infrastructure started!"
	@echo ""
	@echo "📊 Temporal UI:  http://localhost:8233"
	@echo "🔍 Neo4j Browser: http://localhost:7474 (neo4j/password123)"
	@echo "📦 MinIO Console: http://localhost:9001 (minioadmin/minioadmin)"
	@echo ""

stop-infra:
	docker compose -f docker/docker-compose.yml down

worker:
	python workers/main_worker.py

ingest-sample:
	python cli/trigger.py sample

test:
	pytest tests/ -v

clean:
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete
	rm -rf .pytest_cache .mypy_cache
	rm -rf /tmp/ingestion-storage
	@echo "✅ Cleaned!"

format:
	black src/ workers/ cli/ tests/

type-check:
	mypy src/ workers/ cli/
