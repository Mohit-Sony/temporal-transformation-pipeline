# Entity Ingestion Pipeline Design - Conversation Archive

## Initial Request
**User:** Now i want to brainstorm on the idea that how my entities would be ingested.

Data: `/Users/mohitsoni/Downloads/temporal based pipeline/wikipedia_data/human/Q42666530.json`

Main task is to load data into 3 DBs - Postgres, Qdrant(Vector), Neo4j(Graph)

Requirements:
- Ingestion as multiple steps connected one by one and modifiable
- Mostly step's output would be used as input for next step

---

## Data Analysis Results

Wikipedia entity data contains:
- **Top-level keys**: categories, chunks, content, extraction_metadata, images, infobox, links, metadata, qid, references, revId, structured_key_data, structured_key_data_extracted, tables, title, type, wikitext
- **Content**: Full Wikipedia article text (~2885 lines)
- **Links**: 70 internal links to other Wikipedia entities
- **Structured data**: Wikidata properties (P31, P69, P108, P13311, P13591, P21, P2671, P27, P569)
- **Rich metadata**: Infobox, categories, images, tables, references

---

## Proposed Pipeline Architecture

### Multi-Step Entity Ingestion Pipeline for 3 Databases

#### **Step 1: JSON Parsing & Validation**
- **Input**: Raw JSON file from `wikipedia_data/human/Q42666530.json`
- **Output**: `ParsedEntity` domain model
- **Storage**: Save to Postgres (raw_entities table)
- **Activity**: `parse_wikipedia_entity(file_path: str) -> ParsedEntity`

#### **Step 2: Entity Metadata Extraction**
- **Input**: `ParsedEntity` from Step 1
- **Output**: Structured metadata (title, QID, type, properties from infobox/structured_key_data)
- **Storage**: Save to Postgres (entities table with metadata columns)
- **Activity**: `extract_entity_metadata(parsed_entity: ParsedEntity) -> EntityMetadata`

#### **Step 3: Text Chunking & Processing**
- **Input**: Content text from `ParsedEntity`
- **Output**: List of text chunks (for embedding generation)
- **Storage**: Save chunks to Postgres (text_chunks table)
- **Activity**: `chunk_entity_text(entity_id: str, text: str) -> List[TextChunk]`

#### **Step 4: Embedding Generation**
- **Input**: Text chunks from Step 3
- **Output**: Vector embeddings for each chunk
- **Storage**: Save to Qdrant vector database
- **Activity**: `generate_and_store_embeddings(chunks: List[TextChunk]) -> List[str]` (returns Qdrant IDs)

#### **Step 5: Entity Graph Extraction**
- **Input**: Links, infobox, structured_key_data from `ParsedEntity`
- **Output**: Entity nodes + Relations (internal_links, categories, Wikidata properties)
- **Storage**: Create nodes in Neo4j
- **Activity**: `extract_graph_entities(parsed_entity: ParsedEntity) -> GraphExtractionResult`

#### **Step 6: Relationship Mapping**
- **Input**: Internal links and structured properties
- **Output**: Typed relationships between entities
- **Storage**: Create edges in Neo4j
- **Activity**: `create_entity_relationships(entity_id: str, links: List[Link], properties: Dict) -> int`

#### **Step 7: Cross-Database Linking**
- **Input**: IDs from all 3 databases
- **Output**: Unified entity record with cross-references
- **Storage**: Update Postgres with Qdrant collection name + Neo4j node ID
- **Activity**: `link_entity_across_dbs(entity_id: str, qdrant_ids: List[str], neo4j_id: str) -> bool`

#### **Step 8: Validation & Audit**
- **Input**: Complete entity from all DBs
- **Output**: Validation report + audit log
- **Storage**: Save audit to Postgres (ingestion_audit table)
- **Activity**: `validate_entity_ingestion(entity_id: str) -> ValidationReport`

---

## New Components to Create

### 1. Domain Models (add to `src/domain/models.py`):
- `ParsedEntity` - Raw Wikipedia data structure
- `EntityMetadata` - Structured entity info
- `TextChunk` - Chunk with position/metadata
- `GraphExtractionResult` - Entities + relations for Neo4j
- `ValidationReport` - Cross-DB validation results

### 2. Activities (new file: `src/activities/entity_ingestion.py`):
- All 8 steps above as separate activities

### 3. Services:
- `PostgresService` (new: `src/services/postgres.py`)
- `QdrantService` (new: `src/services/qdrant.py`)
- Update `graph_db.py` for entity-specific operations

### 4. Workflow (new: `src/workflows/entity_ingestion_workflow.py`):
- `EntityIngestionWorkflow` - orchestrates all 8 steps sequentially
- Each step passes output to next step
- Rollback capability if any step fails

### 5. Configuration (update `src/config/settings.py`):
- Add Postgres connection settings
- Add Qdrant connection settings
- Add entity-specific processing configs

### 6. CLI (update `cli/trigger.py`):
- Add command: `python cli/trigger.py ingest-entity -f /path/to/Q42666530.json`

---

## Key Design Decisions

- **Sequential Steps**: Each step's output feeds the next (no parallel chunks)
- **Modular Activities**: Each step is independent, reusable, and testable
- **Triple Storage**:
  - Postgres = metadata, text, cross-refs, audit
  - Qdrant = vector embeddings for semantic search
  - Neo4j = entity graph for relationship queries
- **Idempotency**: All activities use MERGE/UPSERT patterns
- **Error Handling**: Failed steps return partial results, workflow continues or rolls back based on config

---

## Schema Management Discussion

### Question: How would schemas for Postgres/Qdrant/Neo4j be defined and would there be scope of easier alteration?

---

## Schema Management Strategy

### **1. PostgreSQL - Alembic Migrations**

Structure:
```
src/database/postgres/
├── models.py          # SQLAlchemy ORM models
├── alembic/
│   ├── versions/      # Migration files (auto-generated)
│   └── env.py
└── schema.py          # Base table definitions
```

**Key Features:**
- Declarative models using SQLAlchemy ORM
- Auto-migration generation: `alembic revision --autogenerate -m "add new column"`
- Rollback support: `alembic downgrade -1`
- Version history: Track all schema changes in git

**Example Model:**
```python
class Entity(Base):
    __tablename__ = 'entities'
    id = Column(String, primary_key=True)
    qid = Column(String, unique=True)
    title = Column(String)
    entity_type = Column(String)
    metadata = Column(JSONB)  # Flexible for new fields
    neo4j_node_id = Column(String)
    qdrant_collection = Column(String)
```

**Easy Alteration:** Just modify model → run `alembic revision --autogenerate` → `alembic upgrade head`

---

### **2. Qdrant - Collection Configuration as Code**

Structure:
```
src/database/qdrant/
├── collections.py     # Collection definitions
└── schema.py          # Vector config & payload schema
```

**Key Features:**
- Dynamic schema: Qdrant is schemaless for payloads
- Collection config: Define once, update with versioning
- Payload indexing: Add indexes on-the-fly for filtering

**Example:**
```python
ENTITY_COLLECTION_CONFIG = {
    "name": "wikipedia_entities",
    "vectors": {
        "content": {
            "size": 1536,  # OpenAI embedding size
            "distance": "Cosine"
        }
    },
    "payload_schema": {
        "entity_id": "keyword",
        "qid": "keyword",
        "chunk_index": "integer",
        "entity_type": "keyword"
    }
}
```

**Easy Alteration:**
- Add new payload fields anytime (schemaless)
- Create new indexes: `qdrant.create_payload_index(collection, field)`
- Version collections: `wikipedia_entities_v2` if breaking changes

---

### **3. Neo4j - Cypher Schema Migrations**

Structure:
```
src/database/neo4j/
├── schema.py          # Constraints & indexes as Cypher
├── migrations/        # Versioned Cypher scripts
│   ├── 001_initial.cypher
│   └── 002_add_wikidata_properties.cypher
└── migrator.py        # Migration runner
```

**Key Features:**
- Constraints as code: Define uniqueness, existence constraints
- Indexes for performance: Create indexes on frequently queried properties
- Label-based versioning: Add new labels without breaking existing

**Example Schema:**
```cypher
// Constraints
CREATE CONSTRAINT entity_id IF NOT EXISTS
FOR (e:Entity) REQUIRE e.id IS UNIQUE;

CREATE CONSTRAINT entity_qid IF NOT EXISTS
FOR (e:Entity) REQUIRE e.qid IS UNIQUE;

// Indexes
CREATE INDEX entity_type IF NOT EXISTS
FOR (e:Entity) ON (e.type);

CREATE INDEX entity_name IF NOT EXISTS
FOR (e:Entity) ON (e.name);

// Flexible properties - add anytime
// Neo4j is schemaless for properties
```

**Easy Alteration:**
- Add properties: Just SET them, no migration needed (schemaless)
- Add labels: `MATCH (e:Entity) WHERE e.type = 'PERSON' SET e:Person`
- Add constraints/indexes: Run new Cypher script
- Version with migration runner: Track applied migrations in DB

---

## Unified Schema Management Approach

### Configuration-Driven Schema (`src/database/schema_config.py`):
```python
ENTITY_SCHEMA = {
    "postgres": {
        "tables": ["entities", "text_chunks", "ingestion_audit"],
        "version": "1.0.0"
    },
    "qdrant": {
        "collections": ["wikipedia_entities"],
        "vector_size": 1536,
        "version": "1.0.0"
    },
    "neo4j": {
        "labels": ["Entity", "Person", "Organization"],
        "relationship_types": ["LINKS_TO", "PART_OF", "INSTANCE_OF"],
        "version": "1.0.0"
    }
}
```

### Migration Management (`src/database/migrator.py`):
```python
class DatabaseMigrator:
    """Unified migration runner for all 3 databases"""

    def migrate_all(self):
        self.migrate_postgres()
        self.migrate_qdrant()
        self.migrate_neo4j()

    def rollback_all(self, version: str):
        # Coordinated rollback
```

### Schema Validation (Activity):
```python
@activity.defn
async def validate_schemas() -> dict:
    """Check all DB schemas match expected config"""
    return {
        "postgres": check_postgres_schema(),
        "qdrant": check_qdrant_collections(),
        "neo4j": check_neo4j_constraints()
    }
```

---

## Alteration Workflow

### Adding a new field to entity:

**1. Postgres:**
```bash
# Add column to model
alembic revision --autogenerate -m "add wikipedia_url"
alembic upgrade head
```

**2. Qdrant:**
```python
# Just include in payload - no migration needed
# Optionally add index:
qdrant.create_payload_index("wikipedia_entities", "wikipedia_url")
```

**3. Neo4j:**
```cypher
// Just SET property - no migration needed
MATCH (e:Entity {id: $id})
SET e.wikipedia_url = $url
```

---

## Benefits of This Approach

✅ **Version Control**: All schema changes in git
✅ **Rollback**: Revert to previous schema versions
✅ **Testing**: Separate schemas for dev/staging/prod
✅ **Flexibility**: Mix structured (Postgres) with schemaless (Qdrant/Neo4j)
✅ **Documentation**: Schema definitions serve as docs
✅ **CI/CD**: Auto-run migrations in deployment pipeline

---

## Decision
**User:** Proceed with implementation. Save this conversation as a guideline for future reference.
