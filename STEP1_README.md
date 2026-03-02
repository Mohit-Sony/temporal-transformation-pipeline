# Step 1 Implementation: Entity Ingestion (JSON Parsing & PostgreSQL)

## Overview

Step 1 of the entity ingestion pipeline has been implemented. This step:
1. Parses Wikipedia entity JSON files
2. Validates the data structure using Pydantic models
3. Saves the raw entity to PostgreSQL database

## What Was Created

### 1. Domain Models (`src/domain/models.py`)
- `WikipediaLink` - Internal link structure
- `WikipediaContent` - Content section (extract, summary, description)
- `ParsedEntity` - Complete parsed Wikipedia entity

### 2. Database Layer (`src/database/postgres/`)
- `models.py` - SQLAlchemy ORM model for `raw_entities` table
- `alembic/` - Migration configuration (ready for use)
- `alembic.ini` - Alembic config file

### 3. PostgreSQL Service (`src/services/postgres.py`)
- Connection management
- CRUD operations for raw entities
- Idempotent save operations (UPSERT)
- Cross-database reference tracking (for future steps)

### 4. Activity (`src/activities/entity_ingestion.py`)
- `parse_wikipedia_entity()` - Main Step 1 activity
- JSON file reading
- Validation against `ParsedEntity` schema
- PostgreSQL persistence
- Error handling with status updates

### 5. Workflow (`src/workflows/entity_ingestion_workflow.py`)
- `EntityIngestionWorkflow` - Orchestrates Step 1
- Temporal retry policies
- Status tracking
- Structured result output

### 6. CLI Command (`cli/trigger.py`)
- `ingest-entity` command
- Rich progress display
- Workflow status monitoring

### 7. Configuration (`src/config/settings.py`)
- PostgreSQL connection settings
- Qdrant connection settings (for future)
- `postgres_url` property for SQLAlchemy

### 8. Setup Script (`scripts/setup_postgres.py`)
- Database initialization
- Table creation
- Schema verification

## Database Schema

### `raw_entities` Table

| Column | Type | Description |
|--------|------|-------------|
| `id` | VARCHAR(100) PK | Generated entity ID (hash of QID) |
| `qid` | VARCHAR(20) UNIQUE | Wikidata QID (e.g., Q42666530) |
| `title` | VARCHAR(500) | Wikipedia article title |
| `entity_type` | VARCHAR(50) | Entity type (e.g., 'human') |
| `full_extract` | TEXT | Full article text |
| `summary` | TEXT | Short summary |
| `description` | VARCHAR(1000) | Brief description |
| `page_id` | INTEGER | Wikipedia page ID |
| `namespace` | INTEGER | Wikipedia namespace |
| `rev_id` | INTEGER | Revision ID |
| `raw_json` | JSONB | Complete raw JSON |
| `links_data` | JSONB | Internal/external links |
| `infobox_data` | JSONB | Infobox structured data |
| `structured_key_data` | JSONB | Wikidata properties |
| `metadata` | JSONB | Additional metadata |
| `categories` | JSONB | Wikipedia categories |
| `source_file_path` | VARCHAR(1000) | Original JSON file path |
| `ingestion_status` | VARCHAR(50) | Processing status |
| `neo4j_node_id` | VARCHAR(100) | Neo4j reference (Step 5+) |
| `qdrant_collection` | VARCHAR(100) | Qdrant reference (Step 4+) |
| `created_at` | TIMESTAMP | Creation timestamp |
| `updated_at` | TIMESTAMP | Last update timestamp |

**Indexes:**
- Primary key on `id`
- Unique index on `qid`
- Index on `title`
- Index on `entity_type`
- Index on `page_id`

## Setup Instructions

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

New dependencies added:
- `sqlalchemy==2.0.25`
- `alembic==1.13.1`
- `psycopg2-binary==2.9.9`
- `asyncpg==0.29.0`
- `qdrant-client==1.7.3` (for future steps)

### 2. Configure Environment

Create/update `.env` file:

```env
# PostgreSQL
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
POSTGRES_DATABASE=entity_ingestion

# Temporal (existing)
TEMPORAL_HOST=localhost
TEMPORAL_PORT=7233
TEMPORAL_NAMESPACE=default
TEMPORAL_TASK_QUEUE=ingestion-queue

# Other existing settings...
```

### 3. Start PostgreSQL

Using Docker (recommended):

```bash
# In docker/docker-compose.yml, add PostgreSQL service:
docker-compose up -d postgres
```

Or manually:
```bash
# Create database
createdb entity_ingestion

# Or using psql
psql -U postgres -c "CREATE DATABASE entity_ingestion;"
```

### 4. Initialize Database

```bash
python scripts/setup_postgres.py
```

This will:
- Connect to PostgreSQL
- Create the `raw_entities` table
- Verify schema

### 5. Start Temporal (if not running)

```bash
make start-infra
# or
docker-compose -f docker/docker-compose.yml up -d
```

### 6. Start Temporal Worker

```bash
python workers/main_worker.py
```

The worker now includes:
- `EntityIngestionWorkflow`
- `parse_wikipedia_entity` activity

## Usage

### Ingest a Wikipedia Entity

```bash
python cli/trigger.py ingest-entity -f wikipedia_data/human/Q42666530.json
```

Example output:
```
📄 Loading Wikipedia entity from: wikipedia_data/human/Q42666530.json
🆔 Entity: Q42666530
✅ Connected to Temporal
🚀 Starting entity ingestion workflow: entity_ingestion_Q42666530_a1b2c3d4

╭─────────────────────── ✅ Workflow Started ───────────────────────╮
│ Workflow started!                                                 │
│                                                                   │
│ Workflow ID: entity_ingestion_Q42666530_a1b2c3d4                │
│ Temporal UI: http://localhost:8233/namespaces/default/...       │
╰───────────────────────────────────────────────────────────────────╯

Processing entity (Step 1: Parse & Store)... ━━━━━━━━━━━━━━━━━━━━━━

╭──────────── 📊 Entity Ingestion Results (Step 1) ────────────╮
│ Status: ✅ STEP_1_COMPLETED                                   │
│ Entity ID: entity_7a8f3c2e1d4b9f0a                           │
│ Wikidata QID: Q42666530                                      │
│ Title: Pushkar Sohoni                                        │
│ Type: human                                                  │
│ Steps Completed: parse_and_store                            │
╰──────────────────────────────────────────────────────────────╯
```

### Verify Data in PostgreSQL

```bash
psql -U postgres -d entity_ingestion -c "SELECT id, qid, title, entity_type, ingestion_status FROM raw_entities;"
```

### Check Workflow Status

```bash
# Via Temporal UI
http://localhost:8233

# Via CLI
python cli/trigger.py status -w entity_ingestion_Q42666530_a1b2c3d4
```

## Data Flow

```
JSON File → parse_wikipedia_entity() Activity
    ↓
ParsedEntity (Pydantic validation)
    ↓
PostgreSQL Service (UPSERT)
    ↓
raw_entities table
    ↓
Return Result (entity_id, qid, title, status)
```

## Error Handling

### File Not Found
```python
# Activity raises ValueError with clear message
raise ValueError(f"Wikipedia entity file not found: {file_path}")
```

### Invalid JSON
```python
# JSON decode errors are caught and reported
raise ValueError(f"Invalid JSON format in file: {file_path}")
```

### Validation Errors
```python
# Pydantic validation errors are propagated
ParsedEntity(**raw_data)  # Raises ValidationError if invalid
```

### Database Errors
```python
# SQLAlchemy errors trigger rollback and status update
postgres_service.update_entity_status(entity_id, "PARSE_FAILED")
```

## Key Features

### 1. Idempotent Operations
- Re-running the same entity updates existing record
- Uses `MERGE` pattern (check QID, update if exists)

### 2. Flexible Schema
- JSONB columns for extensibility
- Can add new fields without breaking existing data

### 3. Cross-Database Preparation
- Columns for `neo4j_node_id` and `qdrant_collection`
- Ready for Steps 5-7 (graph + vector storage)

### 4. Rich Metadata
- Preserves all Wikipedia data
- Tracks source file path
- Timestamps for audit trail

### 5. Type Safety
- Pydantic models validate all input
- SQLAlchemy ORM prevents SQL injection
- Strong typing throughout

## Next Steps (Future Implementation)

**Step 2: Extract Entity Metadata**
- Parse infobox, structured_key_data
- Create `entities` table with typed columns
- Extract Wikidata properties (P31, P69, P108, etc.)

**Step 3: Text Chunking**
- Split `full_extract` into chunks
- Store in `text_chunks` table
- Prepare for embedding generation

**Step 4: Generate Embeddings → Qdrant**
- Generate vector embeddings for chunks
- Store in Qdrant vector database
- Link back to PostgreSQL

**Step 5-6: Entity Graph → Neo4j**
- Extract entities from links
- Create nodes and relationships
- Store in Neo4j graph database

**Step 7: Cross-Database Linking**
- Update PostgreSQL with all references
- Unified entity record across 3 DBs

**Step 8: Validation & Audit**
- Verify data integrity
- Create audit log
- Generate validation report

## Troubleshooting

### Connection Refused (PostgreSQL)
```bash
# Check if PostgreSQL is running
pg_isready -h localhost -p 5432

# Check connection settings in .env
cat .env | grep POSTGRES
```

### Table Does Not Exist
```bash
# Run setup script again
python scripts/setup_postgres.py
```

### Worker Not Picking Up Workflow
```bash
# Verify worker is running
# Check logs for registration messages
# Ensure task queue matches in .env: TEMPORAL_TASK_QUEUE=ingestion-queue
```

### Import Errors
```bash
# Reinstall dependencies
pip install -r requirements.txt

# Check Python path includes project root
export PYTHONPATH="/Users/mohitsoni/Downloads/temporal based pipeline:$PYTHONPATH"
```

## File Structure

```
src/
├── database/
│   ├── postgres/
│   │   ├── __init__.py
│   │   ├── models.py              # SQLAlchemy models
│   │   ├── alembic.ini
│   │   └── alembic/
│   │       ├── env.py
│   │       ├── script.py.mako
│   │       └── versions/          # (empty, ready for migrations)
│   ├── qdrant/                    # (created, for future)
│   └── neo4j/                     # (created, for future)
├── domain/
│   └── models.py                  # + ParsedEntity, WikipediaLink, WikipediaContent
├── services/
│   └── postgres.py                # NEW: PostgreSQL service
├── activities/
│   └── entity_ingestion.py        # NEW: Step 1 activity
├── workflows/
│   └── entity_ingestion_workflow.py  # NEW: Entity workflow
└── config/
    └── settings.py                # + Postgres & Qdrant settings

cli/
└── trigger.py                     # + ingest-entity command

workers/
└── main_worker.py                 # + EntityIngestionWorkflow registration

scripts/
└── setup_postgres.py              # NEW: Database setup script

ENTITY_INGESTION_DESIGN.md         # Design conversation archive
STEP1_README.md                    # This file
```

## Design Decisions

1. **Separate workflow for entities**: Keeps entity ingestion independent from document ingestion
2. **JSONB for flexibility**: Allows schema evolution without migrations
3. **ID generation from QID**: Ensures consistent IDs across re-runs
4. **Status tracking**: Enables monitoring and debugging
5. **Rich CLI output**: Better UX with progress bars and formatted results

## Testing

### Manual Test
```bash
# 1. Start infrastructure
make start-infra

# 2. Setup database
python scripts/setup_postgres.py

# 3. Start worker
python workers/main_worker.py

# 4. Ingest test entity
python cli/trigger.py ingest-entity -f wikipedia_data/human/Q42666530.json

# 5. Verify in database
psql -U postgres -d entity_ingestion -c "SELECT * FROM raw_entities;"
```

### Future: Automated Tests
```python
# tests/test_entity_ingestion.py (to be created)
def test_parse_wikipedia_entity():
    result = await parse_wikipedia_entity("test_data/Q42666530.json")
    assert result["status"] == "PARSED"
    assert result["qid"] == "Q42666530"
```

## Summary

✅ Step 1 is **complete and ready to use**!

This implementation provides:
- Robust JSON parsing and validation
- Persistent storage in PostgreSQL
- Temporal workflow orchestration
- CLI interface for easy use
- Comprehensive error handling
- Foundation for Steps 2-8

You can now ingest Wikipedia entities and store them in PostgreSQL. The data is ready for the next steps: metadata extraction, text chunking, embedding generation, and graph creation.
