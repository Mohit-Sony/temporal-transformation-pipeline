# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

This is a production-ready AI data ingestion pipeline built with Temporal workflow orchestration. The system processes documents through a multi-stage pipeline: normalization → chunking → entity extraction (via LLM) → validation → persistence to Neo4j graph database.

## Common Commands

### Infrastructure
```bash
# Start all services (Temporal, Neo4j, PostgreSQL, MinIO)
make start-infra
# or: docker compose -f docker/docker-compose.yml up -d

# Stop all services
make stop-infra
# or: docker compose -f docker/docker-compose.yml down

# Access UIs:
# - Temporal UI: http://localhost:8080
# - Neo4j Browser: http://localhost:7475 (neo4j/password123)
# - MinIO Console: http://localhost:9001 (minioadmin/minioadmin)
```

### Development
```bash
# Install dependencies
pip install -r requirements.txt

# Start Temporal worker (must be running to process workflows)
python workers/main_worker.py

# Trigger ingestion from file
python cli/trigger.py ingest -d /path/to/document.txt

# Trigger ingestion from Google Drive
python cli/trigger.py ingest -g <FILE_ID> -i <DOC_ID>

# Trigger sample ingestion (demo)
python cli/trigger.py sample
# or: make ingest-sample

# Check workflow status
python cli/trigger.py status -w <WORKFLOW_ID>
```

### Testing
```bash
# Run tests
pytest tests/ -v
# or: make test

# Verify setup
python verify_setup.py

# Format code
make format  # Uses black

# Type check
make type-check  # Uses mypy
```

## Architecture

### Layer Structure

The codebase follows strict separation of concerns with downward-only dependencies:

```
CLI/Entry Points
    ↓
Orchestration (Workflows) - Define WHEN things happen
    ↓
Execution (Activities) - Define WHAT happens
    ↓
Services - Define HOW to interact with external systems
    ↓
Domain Models - Define the TRUTH (pure business logic, no I/O)
```

### Key Design Principles

1. **Workflows are pure orchestration**: No business logic, no I/O, just order and retry policies. They must be deterministic.
2. **Activities are stateless and idempotent**: Can be safely retried. Each activity reads input, performs work, and returns output.
3. **Domain models are immutable**: Validated on creation using Pydantic, then never modified.
4. **All I/O happens in Activities or Services**: Never in workflows or domain layer.

### Directory Structure

```
src/domain/          # Core business models (Entity, Relation, Document)
src/workflows/       # Temporal workflows (orchestration only)
src/activities/      # Temporal activities (execution with I/O)
  ingestion.py       # Text processing: normalize, chunk, load
  extraction.py      # LLM extraction and validation
  persistence.py     # Neo4j and embeddings
src/services/        # External service clients
  llm.py             # LLM provider abstraction (OpenAI, Anthropic, mock)
  graph_db.py        # Neo4j client wrapper
  storage.py         # Storage abstraction (local, S3, Google Drive)
  google_drive.py    # Google Drive integration
src/config/          # Pydantic settings from .env
workers/             # Worker registration and startup
cli/                 # Command-line interface
```

## Data Flow

1. **Document Input** → CLI or API
2. **Normalize Text** → `normalize_text()` activity → saves to storage/normalized/
3. **Chunk Document** → `chunk_document()` activity → saves to storage/chunks/
4. **For Each Chunk** (parallel child workflows):
   - `load_chunk()` → Load chunk from storage
   - `extract_entities()` → Call LLM → saves to storage/extraction/
   - `validate_extraction()` → Validate schema → saves to storage/validation/
   - `persist_to_graph()` → Write to Neo4j
   - `generate_embeddings()` → Write to Neo4j vector index
5. **Return IngestionResult** with statistics

## Adding New Features

### Add a New Entity Type
1. Add to `EntityType` enum in `src/domain/models.py`
2. Update validation rules in `src/domain/validation.py` if needed
3. No changes to workflows/activities required

### Add a New Activity
1. Define function in appropriate file under `src/activities/`
2. Register in `workers/main_worker.py` activities list
3. Call from workflow using `workflow.execute_activity()`

### Add a New Workflow
1. Define class in `src/workflows/` with `@workflow.defn` decorator
2. Register in `workers/main_worker.py` workflows list
3. Trigger via CLI or API using `client.start_workflow()`

### Add a New LLM Provider
1. Implement provider class in `src/services/llm.py`
2. Add configuration in `src/config/settings.py`
3. Update LLM service factory to return new provider

### Add a New Storage Backend
1. Implement backend in `src/services/storage.py`
2. Add configuration in `src/config/settings.py`
3. Activities will automatically use new backend

## Configuration

All settings are in `src/config/settings.py` and loaded from `.env` file:

- **Temporal**: host, port, namespace, task_queue
- **Neo4j**: uri, user, password, database (default: bolt://localhost:7687)
- **Storage**: type (local/s3/google_drive), paths, credentials
- **Google Drive**: credentials_path, token_path, folder IDs
- **LLM**: provider (mock/openai/anthropic), model, api_key
- **Processing**: chunk_size (default: 1000), chunk_overlap (default: 200)
- **Worker**: max_concurrent_activities (default: 10), max_concurrent_workflows (default: 100)
- **Retry**: activity_retry_max_attempts (default: 3)

## Workflow Execution Model

- **Workflows are durable**: They survive crashes and restarts by replaying from history
- **Activities auto-retry**: Configured with exponential backoff (1s → 30s max, 3 attempts)
- **Child workflows**: Used for parallel chunk processing
- **Workflow IDs**: Format `ingestion_{doc_id}_{random}` for idempotency

## Important Constraints

1. **Workflows must be deterministic**: No random numbers, no direct I/O, no system calls
2. **Activities must be idempotent**: Use MERGE in Neo4j, check-before-write in storage
3. **All I/O must use `workflow.execute_activity()`**: Never do I/O directly in workflow code
4. **Import domain models carefully**: Use `with workflow.unsafe.imports_passed_through():` for non-Temporal imports in workflow files

## Testing Strategy

- **Unit tests**: Domain models and validation logic (pure functions)
- **Integration tests**: Activities with mock services
- **Workflow tests**: Use Temporal's workflow test framework
- Test files in `tests/` mirror `src/` structure

## Monitoring

- **Temporal UI**: View workflow execution, retry history, stack traces
- **Worker logs**: Activity execution details and errors
- **Neo4j Browser**: Query graph structure and verify data persistence
- **Workflow metrics**: Success rate, duration, retry count (available in Temporal UI)

## Google Drive Integration

When `STORAGE_TYPE=google_drive` in `.env`:
- Activities read/write artifacts to Google Drive folders
- Requires `credentials.json` (OAuth client credentials)
- First run generates `token.json` (requires browser authentication)
- Configure folder IDs: `GDRIVE_INPUT_FOLDER_ID` and `GDRIVE_OUTPUT_FOLDER_ID`

## Troubleshooting

- **Worker won't start**: Check Temporal server is running (`make start-infra`)
- **Connection refused**: Verify docker services are up (`docker ps`)
- **Import errors**: Run `pip install -r requirements.txt`
- **Activity timeouts**: Increase timeout in workflow or check LLM API limits
- **Workflow stuck**: Check worker is running and connected to correct task queue
