# Temporal AI Data Ingestion Pipeline - Demo

A production-ready foundation for building an AI-based data ingestion pipeline using Temporal workflow orchestration.

## Architecture

This demo implements the architecture described in the design document:
- **Orchestration Layer**: Temporal workflows
- **Execution Layer**: Activities (stateless, idempotent)
- **Domain Layer**: Pydantic models
- **Persistence Layer**: Neo4j + Object Storage (simulated)
- **Intelligence Layer**: LLM integration points

## Project Structure

```
temporal-ingestion-demo/
├── src/
│   ├── domain/              # Domain models (Pydantic)
│   │   ├── models.py
│   │   └── validation.py
│   ├── activities/          # Temporal activities (execution)
│   │   ├── ingestion.py
│   │   ├── extraction.py
│   │   └── persistence.py
│   ├── workflows/           # Temporal workflows (orchestration)
│   │   ├── ingestion_workflow.py
│   │   └── extraction_workflow.py
│   ├── services/            # External service clients
│   │   ├── storage.py
│   │   ├── graph_db.py
│   │   └── llm.py
│   └── config/
│       └── settings.py
├── workers/                 # Temporal workers
│   └── main_worker.py
├── cli/                     # Entry points
│   └── trigger.py
├── docker/
│   └── docker-compose.yml   # Local dev environment
├── tests/
├── requirements.txt
└── README.md
```

## Prerequisites

- Python 3.10+
- Docker & Docker Compose
- 8GB RAM minimum

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Start Infrastructure

```bash
docker compose -f docker/docker-compose.yml up -d
```

This starts:
- Temporal server (localhost:7233)
- Temporal UI (http://localhost:8233)
- Neo4j (localhost:7687)
- Neo4j Browser (http://localhost:7474)

### 3. Start Worker

```bash
python workers/main_worker.py
```

### 4. Trigger Ingestion

```bash
python cli/trigger.py --document "sample_document.txt"
```

### 5. View Progress

Open http://localhost:8233 to see workflows in Temporal UI

## Configuration

Edit `src/config/settings.py` to configure:
- Temporal connection
- Neo4j credentials
- Storage paths
- LLM endpoints

## Key Concepts

### Activities (Stateless, Idempotent)
- `normalize_text()`: Clean input text
- `chunk_document()`: Split into processable chunks
- `extract_entities()`: LLM-based entity extraction
- `validate_extraction()`: Validate against schema
- `persist_to_graph()`: Write to Neo4j

### Workflows (Durable, Resumable)
- `FullIngestionWorkflow`: Complete document processing
- `ExtractionWorkflow`: Entity extraction sub-process

## Development

### Running Tests
```bash
pytest tests/
```

### Adding New Activities
1. Define in `src/activities/`
2. Register in `workers/main_worker.py`
3. Use in workflow

### Adding New Workflows
1. Define in `src/workflows/`
2. Register in `workers/main_worker.py`
3. Trigger via CLI or API

## Architecture Principles

✅ **Process-first**: Ingestion modeled as business process
✅ **Deterministic orchestration**: Workflows define order, not logic
✅ **Stateless execution**: Activities are idempotent
✅ **Explicit ownership**: Single source of truth per artifact
✅ **Failure is normal**: Designed for crashes and retries

## Next Steps

1. Implement actual LLM integration
2. Connect to production Neo4j
3. Add S3/MinIO for artifact storage
4. Implement embeddings generation
5. Add monitoring with Prometheus
6. Deploy to Kubernetes

## Troubleshooting

**Worker won't start**: Check Temporal server is running
**Connection refused**: Verify docker-compose services are up
**Import errors**: Install requirements with `pip install -r requirements.txt`

## License

MIT
