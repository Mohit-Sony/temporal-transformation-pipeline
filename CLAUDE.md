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

## Database Schema Standards

### PostgreSQL Entity Model Structure

The database uses a **multi-level hierarchical entity model** with progressive specialization:

#### Level 1: RawEntity (`raw_entities` table)
- **Base table for ALL entities**
- Contains: id (PK), qid (Wikidata QID), title, entity_type, raw JSON data
- Single source of truth for entity metadata
- All entities start here regardless of specialization depth

#### Level 2: Primary Type Tables (`persons`, `locations`, `events`, etc.)
- **First level of specialization**
- Extend RawEntity with broad category-specific fields
- Primary key is `entity_id` which is FK to `raw_entities.id`
- Examples:
  - `persons` - biographical data (birth/death, gender, religion, era)
  - `locations` - geographic data (coordinates, type, parent location)
  - `events` - temporal data (start/end dates, type, participants)

#### Level 3+: Sub-specialization Tables (optional, as needed)
- **Further specialization of Level 2 entities**
- Add role/occupation-specific fields
- Primary key is FK to the Level 2 table (not RawEntity)
- Examples:
  - `rulers` extends `persons` → adds reign period, dynasty, territory
  - `writers` extends `persons` → adds literary period, genres, works
  - `warriors` extends `persons` → adds military rank, battles, allegiances
  - `scholars` extends `persons` → adds field of study, institutions, contributions

#### Hierarchy Examples:

```
RawEntity (Q1234) → Person → Ruler
  ├─ raw_entities.id = "entity_123"
  ├─ persons.entity_id = "entity_123" (FK to raw_entities.id)
  └─ rulers.person_id = "entity_123" (FK to persons.entity_id)

RawEntity (Q5678) → Person → Writer
  ├─ raw_entities.id = "entity_456"
  ├─ persons.entity_id = "entity_456" (FK to raw_entities.id)
  └─ writers.person_id = "entity_456" (FK to persons.entity_id)

RawEntity (Q9999) → Person (no further specialization)
  ├─ raw_entities.id = "entity_789"
  └─ persons.entity_id = "entity_789" (FK to raw_entities.id)
```

#### Key Principles:
- **Every entity must have a RawEntity record** (Level 1 is mandatory)
- **Level 2+ are optional** based on available data and entity complexity
- **Each level adds more specific fields** without duplicating parent data
- **Deeper levels are used only when significant additional data exists**
- **Query flexibility**: Join only the levels you need

### Foreign Key Reference Strategy

**IMPORTANT: Always use PostgreSQL primary keys for internal references, not Wikidata QIDs**

#### Rules:
1. **Same-type references at same level** (e.g., Person → Person):
   - Use `entity_id` FK to the specialized table at that level
   - Example: `father_id` → `persons.entity_id` (not `father_qid` → `raw_entities.qid`)
   - Benefit: Type safety, better query performance, proper CASCADE behavior

2. **References to parent level** (e.g., Ruler → Person):
   - Use FK to immediate parent table's primary key
   - Example in `rulers` table: `person_id` → `persons.entity_id`
   - Never skip levels (rulers should NOT directly FK to raw_entities)

3. **Cross-type references** (e.g., Person → Location):
   - Reference the **appropriate level** of the target entity
   - **If target table exists**: Use `entity_id` FK to specialized table
   - **If target table doesn't exist yet**: Store QID temporarily, add TODO comment
   - Example: `born_location_qid` (temporary) → convert to `born_location_id` FK later

4. **Cross-hierarchy references** (e.g., Event → Ruler):
   - Reference the **most specific level** that makes sense
   - Example: Battle event references `warriors.person_id` (not just `persons.entity_id`)
   - Use appropriate level based on semantic meaning of the relationship

5. **External/cross-database references**:
   - Store Wikidata QID when referencing external systems (Neo4j, Qdrant, APIs)
   - Example: `neo4j_node_id`, `qdrant_collection` in RawEntity

#### Naming Conventions:
- PostgreSQL FK fields: `{relation}_id` (e.g., `father_id`, `location_id`)
- Wikidata QID fields: `{relation}_qid` (e.g., `born_location_qid` when temporary)
- Never mix: If field ends with `_id`, it MUST be a PostgreSQL FK

#### Example Pattern:
```python
# CORRECT: Father is a Person, use entity_id FK
father_id = Column(
    String(100),
    ForeignKey("persons.entity_id", ondelete="SET NULL"),
    comment="Entity ID of father (self-reference to persons table)"
)

# CORRECT: Location table doesn't exist yet, use QID temporarily
born_location_qid = Column(
    VARCHAR(20),
    comment="QID of birth location (will be FK when locations table exists)"
)
# TODO: Convert to born_location_id FK when locations table is created

# WRONG: Don't use QID for same-type references
father_qid = Column(VARCHAR(20))  # ❌ Should use father_id FK instead
```

### Multi-Level Insert Pattern

#### Two-Level Insert (most common):
```python
# Level 1: Insert into raw_entities
raw_entity = RawEntity(
    id="generated_id",
    qid="Q12345",
    entity_type="PERSON",
    ...
)
session.add(raw_entity)

# Level 2: Insert into specialized table
person = Person(
    entity_id="generated_id",  # Same as raw_entity.id
    person_type="SCHOLAR",
    father_id="other_person_entity_id",  # FK reference
    ...
)
session.add(person)
session.commit()
```

#### Three-Level Insert (sub-specialization):
```python
# Level 1: Insert into raw_entities
raw_entity = RawEntity(
    id="generated_id",
    qid="Q67890",
    entity_type="PERSON",
    ...
)
session.add(raw_entity)

# Level 2: Insert into persons table
person = Person(
    entity_id="generated_id",  # FK to raw_entities.id
    person_type="RULER",
    gender="MALE",
    ...
)
session.add(person)

# Level 3: Insert into sub-specialized table (rulers)
ruler = Ruler(
    person_id="generated_id",  # FK to persons.entity_id
    dynasty="MUGHAL",
    reign_start=date(1556, 2, 14),
    reign_end=date(1605, 10, 27),
    territory_controlled="NORTHERN_INDIA",
    ...
)
session.add(ruler)
session.commit()
```

#### Query Patterns:
```python
# Query Level 2 only (get all persons)
persons = session.query(Person).all()

# Query Level 3 with Level 2 data (get ruler with person details)
ruler_with_person = (
    session.query(Ruler)
    .join(Person, Ruler.person_id == Person.entity_id)
    .filter(Ruler.dynasty == "MUGHAL")
    .first()
)

# Query all levels (get complete entity data)
full_data = (
    session.query(RawEntity, Person, Ruler)
    .join(Person, RawEntity.id == Person.entity_id)
    .join(Ruler, Person.entity_id == Ruler.person_id)
    .filter(RawEntity.qid == "Q67890")
    .first()
)
```

## Troubleshooting

- **Worker won't start**: Check Temporal server is running (`make start-infra`)
- **Connection refused**: Verify docker services are up (`docker ps`)
- **Import errors**: Run `pip install -r requirements.txt`
- **Activity timeouts**: Increase timeout in workflow or check LLM API limits
- **Workflow stuck**: Check worker is running and connected to correct task queue
