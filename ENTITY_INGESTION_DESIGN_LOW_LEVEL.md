# Entity Ingestion Pipeline Design Document

## Overview

This document outlines the architecture for ingesting Wikipedia entity data into a triple-database system: PostgreSQL (metadata/relational), Qdrant (vector embeddings), and Neo4j (knowledge graph).

---

## Data Source Analysis

### Wikipedia Entity Structure (Q42666530.json example)

**Key Fields:**
- `title`: Entity name ("Pushkar Sohoni")
- `qid`: Wikidata identifier ("Q42666530")
- `type`: Entity category ("human")
- `content`: Full article text, extract, summary
- `links.internal_links`: 70+ linked entities with QIDs and types
- `structured_key_data`: Wikidata properties (P31=instance of, P69=educated at, P108=employer)
- `infobox`: Structured data from Wikipedia infobox
- `metadata`: Page info, timestamps
- `categories`, `images`, `tables`, `references`: Additional content

**File Size:** ~2885 lines, rich structured + unstructured data

---

## Pipeline Architecture

### 8-Step Sequential Pipeline

```
┌─────────────────────────────────────────────────────────────────┐
│                    Entity Ingestion Workflow                     │
│                      (Temporal Orchestration)                     │
└─────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌──────────────────────────────────────────────────────────────────┐
│ Step 1: JSON Parsing & Validation                                │
│ Input:  Raw JSON file path                                       │
│ Output: ParsedEntity (validated domain model)                    │
│ Store:  Postgres (raw_entities table) - audit trail             │
├──────────────────────────────────────────────────────────────────┤
│ Step 2: Entity Metadata Extraction                               │
│ Input:  ParsedEntity                                             │
│ Output: EntityMetadata (title, QID, type, properties)           │
│ Store:  Postgres (entities table) - structured metadata         │
├──────────────────────────────────────────────────────────────────┤
│ Step 3: Text Chunking & Processing                               │
│ Input:  Content text from ParsedEntity                          │
│ Output: List[TextChunk] with positions                          │
│ Store:  Postgres (text_chunks table) - for audit/retrieval      │
├──────────────────────────────────────────────────────────────────┤
│ Step 4: Embedding Generation                                     │
│ Input:  TextChunk list                                           │
│ Output: Vector embeddings (1536-dim for OpenAI)                 │
│ Store:  Qdrant collection - semantic search capability          │
├──────────────────────────────────────────────────────────────────┤
│ Step 5: Entity Graph Extraction                                  │
│ Input:  Links, infobox, structured_key_data                     │
│ Output: GraphExtractionResult (nodes to create)                 │
│ Store:  Neo4j nodes - main entity + linked entities             │
├──────────────────────────────────────────────────────────────────┤
│ Step 6: Relationship Mapping                                     │
│ Input:  Internal links, Wikidata properties                     │
│ Output: Typed relationships (LINKS_TO, INSTANCE_OF, etc.)       │
│ Store:  Neo4j edges - entity relationships                      │
├──────────────────────────────────────────────────────────────────┤
│ Step 7: Cross-Database Linking                                   │
│ Input:  Entity IDs from all 3 databases                         │
│ Output: Unified entity record with cross-references             │
│ Store:  Postgres (update entities with neo4j_id, qdrant_ids)   │
├──────────────────────────────────────────────────────────────────┤
│ Step 8: Validation & Audit                                       │
│ Input:  Complete entity across all DBs                          │
│ Output: ValidationReport (success/failure, stats)               │
│ Store:  Postgres (ingestion_audit table) - compliance trail     │
└──────────────────────────────────────────────────────────────────┘
```

---

## Domain Models

### New Models (add to `src/domain/models.py`)

```python
from datetime import datetime
from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field

class WikipediaLink(BaseModel):
    """Internal link from Wikipedia entity"""
    title: str
    qid: Optional[str]
    link: str
    type: Optional[str]
    short_desc: Optional[str]

class ParsedEntity(BaseModel):
    """Raw Wikipedia entity data structure"""
    qid: str
    title: str
    entity_type: str  # "human", "organization", etc.
    content: Dict[str, Any]  # extract, summary, description
    links: Dict[str, List[WikipediaLink]]
    structured_key_data: Dict[str, Any]  # Wikidata properties
    infobox: Dict[str, Any]
    metadata: Dict[str, Any]
    categories: List[str] = Field(default_factory=list)
    images: List[Dict[str, Any]] = Field(default_factory=list)
    raw_json: Dict[str, Any]  # Full original JSON

class EntityMetadata(BaseModel):
    """Structured entity metadata for Postgres"""
    entity_id: str  # Generated UUID
    qid: str
    title: str
    entity_type: str
    description: Optional[str]
    wikipedia_url: Optional[str]
    properties: Dict[str, Any]  # Flattened key properties
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)

class TextChunk(BaseModel):
    """Text chunk for embedding generation"""
    chunk_id: str  # Generated UUID
    entity_id: str
    qid: str
    content: str
    chunk_index: int
    start_pos: int
    end_pos: int
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)

class VectorRecord(BaseModel):
    """Vector embedding record"""
    vector_id: str  # Qdrant point ID
    entity_id: str
    chunk_id: str
    embedding: List[float]
    payload: Dict[str, Any]

class GraphNode(BaseModel):
    """Entity node for Neo4j"""
    node_id: str  # Neo4j internal ID (after creation)
    entity_id: str
    qid: str
    labels: List[str]  # ["Entity", "Person", etc.]
    properties: Dict[str, Any]

class GraphRelationship(BaseModel):
    """Relationship for Neo4j"""
    source_qid: str
    target_qid: str
    relationship_type: str  # "LINKS_TO", "INSTANCE_OF", etc.
    properties: Dict[str, Any] = Field(default_factory=dict)

class GraphExtractionResult(BaseModel):
    """Result of graph extraction step"""
    main_entity: GraphNode
    linked_entities: List[GraphNode] = Field(default_factory=list)
    relationships: List[GraphRelationship] = Field(default_factory=list)
    stats: Dict[str, int] = Field(default_factory=dict)

class CrossDatabaseLinks(BaseModel):
    """Links between databases"""
    entity_id: str
    qid: str
    postgres_id: str
    neo4j_node_id: str
    qdrant_collection: str
    qdrant_point_ids: List[str]  # Multiple chunks

class ValidationReport(BaseModel):
    """Cross-database validation result"""
    entity_id: str
    qid: str
    is_valid: bool
    checks: Dict[str, bool]  # "postgres_exists", "neo4j_exists", etc.
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    stats: Dict[str, Any] = Field(default_factory=dict)
    validated_at: datetime = Field(default_factory=datetime.utcnow)

class EntityIngestionResult(BaseModel):
    """Final result of entity ingestion workflow"""
    entity_id: str
    qid: str
    status: str  # "COMPLETED", "FAILED", "PARTIAL"
    steps_completed: List[str]
    cross_db_links: Optional[CrossDatabaseLinks]
    validation_report: Optional[ValidationReport]
    errors: List[str] = Field(default_factory=list)
    started_at: datetime
    completed_at: datetime
    workflow_id: str
```

---

## Database Schemas

### 1. PostgreSQL Schema

#### Table: `entities`
```sql
CREATE TABLE entities (
    entity_id VARCHAR(36) PRIMARY KEY,
    qid VARCHAR(20) UNIQUE NOT NULL,
    title VARCHAR(500) NOT NULL,
    entity_type VARCHAR(50) NOT NULL,
    description TEXT,
    wikipedia_url TEXT,
    properties JSONB,
    neo4j_node_id VARCHAR(36),
    qdrant_collection VARCHAR(100),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_entities_qid ON entities(qid);
CREATE INDEX idx_entities_type ON entities(entity_type);
CREATE INDEX idx_entities_properties ON entities USING GIN(properties);
```

#### Table: `raw_entities`
```sql
CREATE TABLE raw_entities (
    id SERIAL PRIMARY KEY,
    entity_id VARCHAR(36) REFERENCES entities(entity_id),
    qid VARCHAR(20),
    raw_json JSONB NOT NULL,
    file_path TEXT,
    ingested_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_raw_entities_qid ON raw_entities(qid);
CREATE INDEX idx_raw_entities_entity_id ON raw_entities(entity_id);
```

#### Table: `text_chunks`
```sql
CREATE TABLE text_chunks (
    chunk_id VARCHAR(36) PRIMARY KEY,
    entity_id VARCHAR(36) REFERENCES entities(entity_id),
    qid VARCHAR(20),
    content TEXT NOT NULL,
    chunk_index INTEGER NOT NULL,
    start_pos INTEGER,
    end_pos INTEGER,
    metadata JSONB,
    qdrant_point_id VARCHAR(36),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_text_chunks_entity_id ON text_chunks(entity_id);
CREATE INDEX idx_text_chunks_qid ON text_chunks(qid);
```

#### Table: `ingestion_audit`
```sql
CREATE TABLE ingestion_audit (
    audit_id SERIAL PRIMARY KEY,
    entity_id VARCHAR(36),
    qid VARCHAR(20),
    workflow_id VARCHAR(100),
    step_name VARCHAR(100),
    status VARCHAR(20),
    input_data JSONB,
    output_data JSONB,
    error_message TEXT,
    duration_ms INTEGER,
    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX idx_ingestion_audit_entity_id ON ingestion_audit(entity_id);
CREATE INDEX idx_ingestion_audit_workflow_id ON ingestion_audit(workflow_id);
CREATE INDEX idx_ingestion_audit_status ON ingestion_audit(status);
```

### 2. Qdrant Schema

#### Collection: `wikipedia_entities`
```python
{
    "name": "wikipedia_entities",
    "vectors": {
        "content": {
            "size": 1536,  # OpenAI ada-002 embedding size
            "distance": "Cosine"
        }
    },
    "payload_schema": {
        "entity_id": "keyword",
        "qid": "keyword",
        "chunk_id": "keyword",
        "chunk_index": "integer",
        "entity_type": "keyword",
        "title": "text",
        "content_preview": "text"
    }
}
```

**Indexes:**
```python
# For filtering during search
qdrant.create_payload_index("wikipedia_entities", "qid")
qdrant.create_payload_index("wikipedia_entities", "entity_type")
qdrant.create_payload_index("wikipedia_entities", "entity_id")
```

### 3. Neo4j Schema

#### Constraints
```cypher
// Unique constraints
CREATE CONSTRAINT entity_id_unique IF NOT EXISTS
FOR (e:Entity) REQUIRE e.entity_id IS UNIQUE;

CREATE CONSTRAINT qid_unique IF NOT EXISTS
FOR (e:Entity) REQUIRE e.qid IS UNIQUE;

// Existence constraints (Neo4j Enterprise)
CREATE CONSTRAINT entity_qid_exists IF NOT EXISTS
FOR (e:Entity) REQUIRE e.qid IS NOT NULL;
```

#### Indexes
```cypher
CREATE INDEX entity_type_idx IF NOT EXISTS
FOR (e:Entity) ON (e.type);

CREATE INDEX entity_title_idx IF NOT EXISTS
FOR (e:Entity) ON (e.title);

CREATE FULLTEXT INDEX entity_search_idx IF NOT EXISTS
FOR (e:Entity) ON EACH [e.title, e.description];
```

#### Node Labels
- `Entity` (base label for all)
- `Person`, `Organization`, `Location`, `Event`, `Concept` (specific types)

#### Relationship Types
- `LINKS_TO` - Wikipedia internal links
- `INSTANCE_OF` - Wikidata P31 (type/class)
- `EDUCATED_AT` - Wikidata P69
- `EMPLOYER` - Wikidata P108
- `LOCATED_IN` - Geographic relationships
- `PART_OF` - Organizational hierarchy
- `RELATED_TO` - Generic relation

---

## Schema Management

### Directory Structure
```
src/database/
├── __init__.py
├── schema_config.py          # Unified schema configuration
├── migrator.py               # Multi-DB migration runner
│
├── postgres/
│   ├── __init__.py
│   ├── models.py             # SQLAlchemy ORM models
│   ├── service.py            # PostgresService class
│   ├── alembic.ini
│   └── alembic/
│       ├── env.py
│       └── versions/
│           └── 001_initial_schema.py
│
├── qdrant/
│   ├── __init__.py
│   ├── collections.py        # Collection definitions
│   ├── service.py            # QdrantService class
│   └── schema.py
│
└── neo4j/
    ├── __init__.py
    ├── schema.cypher         # Constraints & indexes
    ├── service.py            # Neo4jService (extended)
    └── migrations/
        ├── 001_initial.cypher
        └── migrator.py
```

### 1. PostgreSQL Migration (Alembic)

**Setup:**
```bash
pip install alembic psycopg2-binary sqlalchemy
cd src/database/postgres
alembic init alembic
```

**Model Definition (`models.py`):**
```python
from sqlalchemy import Column, String, Integer, Text, TIMESTAMP, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.dialects.postgresql import JSONB
from datetime import datetime

Base = declarative_base()

class Entity(Base):
    __tablename__ = 'entities'

    entity_id = Column(String(36), primary_key=True)
    qid = Column(String(20), unique=True, nullable=False, index=True)
    title = Column(String(500), nullable=False)
    entity_type = Column(String(50), nullable=False, index=True)
    description = Column(Text)
    wikipedia_url = Column(Text)
    properties = Column(JSONB)
    neo4j_node_id = Column(String(36))
    qdrant_collection = Column(String(100))
    created_at = Column(TIMESTAMP, default=datetime.utcnow)
    updated_at = Column(TIMESTAMP, default=datetime.utcnow, onupdate=datetime.utcnow)

class RawEntity(Base):
    __tablename__ = 'raw_entities'

    id = Column(Integer, primary_key=True, autoincrement=True)
    entity_id = Column(String(36), nullable=False, index=True)
    qid = Column(String(20), index=True)
    raw_json = Column(JSONB, nullable=False)
    file_path = Column(Text)
    ingested_at = Column(TIMESTAMP, default=datetime.utcnow)

class TextChunk(Base):
    __tablename__ = 'text_chunks'

    chunk_id = Column(String(36), primary_key=True)
    entity_id = Column(String(36), nullable=False, index=True)
    qid = Column(String(20), index=True)
    content = Column(Text, nullable=False)
    chunk_index = Column(Integer, nullable=False)
    start_pos = Column(Integer)
    end_pos = Column(Integer)
    metadata = Column(JSONB)
    qdrant_point_id = Column(String(36))
    created_at = Column(TIMESTAMP, default=datetime.utcnow)

class IngestionAudit(Base):
    __tablename__ = 'ingestion_audit'

    audit_id = Column(Integer, primary_key=True, autoincrement=True)
    entity_id = Column(String(36), index=True)
    qid = Column(String(20))
    workflow_id = Column(String(100), index=True)
    step_name = Column(String(100))
    status = Column(String(20), index=True)
    input_data = Column(JSONB)
    output_data = Column(JSONB)
    error_message = Column(Text)
    duration_ms = Column(Integer)
    timestamp = Column(TIMESTAMP, default=datetime.utcnow)
```

**Migration Commands:**
```bash
# Create migration
alembic revision --autogenerate -m "initial entity schema"

# Apply migration
alembic upgrade head

# Rollback
alembic downgrade -1

# Check current version
alembic current
```

### 2. Qdrant Collection Management

**Collection Config (`collections.py`):**
```python
from qdrant_client.models import Distance, VectorParams, PayloadSchemaType

WIKIPEDIA_ENTITIES_CONFIG = {
    "collection_name": "wikipedia_entities",
    "vectors_config": VectorParams(
        size=1536,
        distance=Distance.COSINE
    ),
    "payload_schema": {
        "entity_id": PayloadSchemaType.KEYWORD,
        "qid": PayloadSchemaType.KEYWORD,
        "chunk_id": PayloadSchemaType.KEYWORD,
        "chunk_index": PayloadSchemaType.INTEGER,
        "entity_type": PayloadSchemaType.KEYWORD,
        "title": PayloadSchemaType.TEXT,
        "content_preview": PayloadSchemaType.TEXT
    }
}

def create_collection(client):
    """Create collection with schema"""
    client.create_collection(
        collection_name=WIKIPEDIA_ENTITIES_CONFIG["collection_name"],
        vectors_config=WIKIPEDIA_ENTITIES_CONFIG["vectors_config"]
    )

    # Create payload indexes
    for field, schema_type in WIKIPEDIA_ENTITIES_CONFIG["payload_schema"].items():
        client.create_payload_index(
            collection_name=WIKIPEDIA_ENTITIES_CONFIG["collection_name"],
            field_name=field,
            field_schema=schema_type
        )
```

**Easy Alteration:**
```python
# Add new field to existing collection - NO MIGRATION NEEDED
# Just include in payload when inserting points

# Add new index
client.create_payload_index(
    collection_name="wikipedia_entities",
    field_name="new_field",
    field_schema=PayloadSchemaType.KEYWORD
)

# Version collections for breaking changes
create_collection_v2(client)  # "wikipedia_entities_v2"
```

### 3. Neo4j Schema Management

**Schema Definition (`schema.cypher`):**
```cypher
// Constraints
CREATE CONSTRAINT entity_id_unique IF NOT EXISTS
FOR (e:Entity) REQUIRE e.entity_id IS UNIQUE;

CREATE CONSTRAINT qid_unique IF NOT EXISTS
FOR (e:Entity) REQUIRE e.qid IS UNIQUE;

// Indexes
CREATE INDEX entity_type_idx IF NOT EXISTS
FOR (e:Entity) ON (e.type);

CREATE INDEX entity_title_idx IF NOT EXISTS
FOR (e:Entity) ON (e.title);

CREATE FULLTEXT INDEX entity_search_idx IF NOT EXISTS
FOR (e:Entity) ON EACH [e.title, e.description];

// Relationship indexes
CREATE INDEX links_to_type_idx IF NOT EXISTS
FOR ()-[r:LINKS_TO]-() ON (r.link_type);
```

**Migration Runner (`migrations/migrator.py`):**
```python
import os
from neo4j import GraphDatabase

class Neo4jMigrator:
    def __init__(self, uri, user, password):
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def apply_migration(self, migration_file):
        with open(migration_file) as f:
            cypher = f.read()

        with self.driver.session() as session:
            for statement in cypher.split(';'):
                if statement.strip():
                    session.run(statement)

    def track_migration(self, version):
        """Track applied migrations in Neo4j"""
        query = """
        MERGE (m:Migration {version: $version})
        SET m.applied_at = timestamp()
        """
        with self.driver.session() as session:
            session.run(query, version=version)

    def migrate_all(self):
        migrations_dir = "migrations"
        for file in sorted(os.listdir(migrations_dir)):
            if file.endswith('.cypher'):
                print(f"Applying {file}")
                self.apply_migration(os.path.join(migrations_dir, file))
                self.track_migration(file)
```

**Easy Alteration:**
```cypher
// Add new property - NO MIGRATION NEEDED (schemaless)
MATCH (e:Entity {qid: $qid})
SET e.new_property = $value

// Add new label
MATCH (e:Entity)
WHERE e.type = 'PERSON'
SET e:Person

// Add new constraint
CREATE CONSTRAINT person_name IF NOT EXISTS
FOR (p:Person) REQUIRE p.name IS NOT NULL;
```

### Unified Schema Versioning

**Schema Config (`schema_config.py`):**
```python
SCHEMA_VERSION = "1.0.0"

SCHEMA_CONFIG = {
    "version": SCHEMA_VERSION,
    "postgres": {
        "alembic_version": "001_initial_schema",
        "tables": ["entities", "raw_entities", "text_chunks", "ingestion_audit"]
    },
    "qdrant": {
        "collections": {
            "wikipedia_entities": {
                "version": "v1",
                "vector_size": 1536
            }
        }
    },
    "neo4j": {
        "migration_version": "001",
        "labels": ["Entity", "Person", "Organization", "Location"],
        "relationship_types": [
            "LINKS_TO", "INSTANCE_OF", "EDUCATED_AT",
            "EMPLOYER", "LOCATED_IN", "PART_OF"
        ]
    }
}

def get_schema_version(db_name: str) -> str:
    return SCHEMA_CONFIG[db_name].get("version", SCHEMA_VERSION)
```

---

## Activities Implementation

### File: `src/activities/entity_ingestion.py`

```python
"""
Entity Ingestion Activities
Sequential steps for loading Wikipedia entities into triple-database system
"""

import json
import logging
import uuid
from typing import List, Dict, Any
from datetime import datetime
from temporalio import activity

from src.domain.models import (
    ParsedEntity, EntityMetadata, TextChunk, GraphExtractionResult,
    GraphNode, GraphRelationship, CrossDatabaseLinks, ValidationReport,
    WikipediaLink
)
from src.services.postgres import postgres_service
from src.services.qdrant import qdrant_service
from src.services.graph_db import graph_db
from src.services.llm import llm_service
from src.config.settings import settings

logger = logging.getLogger(__name__)


@activity.defn
async def parse_wikipedia_entity(file_path: str) -> dict:
    """
    Step 1: Parse and validate Wikipedia JSON file

    Returns:
        ParsedEntity as dict
    """
    logger.info(f"Parsing Wikipedia entity from {file_path}")

    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            raw_data = json.load(f)

        # Parse internal links
        links = {}
        if 'links' in raw_data and 'internal_links' in raw_data['links']:
            links['internal'] = [
                WikipediaLink(
                    title=link.get('title', ''),
                    qid=link.get('qid'),
                    link=link.get('link', ''),
                    type=link.get('type'),
                    short_desc=link.get('shortDesc')
                ).dict()
                for link in raw_data['links']['internal_links']
            ]

        parsed = ParsedEntity(
            qid=raw_data.get('qid', ''),
            title=raw_data.get('title', ''),
            entity_type=raw_data.get('type', 'unknown'),
            content=raw_data.get('content', {}),
            links=links,
            structured_key_data=raw_data.get('structured_key_data', {}),
            infobox=raw_data.get('infobox', {}),
            metadata=raw_data.get('metadata', {}),
            categories=raw_data.get('categories', []),
            images=raw_data.get('images', []),
            raw_json=raw_data
        )

        # Store raw entity in Postgres
        entity_id = str(uuid.uuid4())
        postgres_service.store_raw_entity(
            entity_id=entity_id,
            qid=parsed.qid,
            raw_json=raw_data,
            file_path=file_path
        )

        result = parsed.dict()
        result['entity_id'] = entity_id

        logger.info(f"Successfully parsed entity {parsed.qid}")
        return result

    except Exception as e:
        logger.error(f"Failed to parse entity from {file_path}: {e}")
        raise


@activity.defn
async def extract_entity_metadata(parsed_entity_dict: dict) -> dict:
    """
    Step 2: Extract structured metadata from parsed entity

    Returns:
        EntityMetadata as dict
    """
    logger.info(f"Extracting metadata for {parsed_entity_dict['qid']}")

    entity_id = parsed_entity_dict.get('entity_id') or str(uuid.uuid4())

    # Extract description
    content = parsed_entity_dict.get('content', {})
    description = (
        content.get('summary') or
        content.get('description') or
        content.get('extract', '')[:500]
    )

    # Build properties from structured data
    properties = {}

    # Add infobox data
    if parsed_entity_dict.get('infobox'):
        properties['infobox'] = parsed_entity_dict['infobox']

    # Add Wikidata properties
    if parsed_entity_dict.get('structured_key_data'):
        properties['wikidata'] = parsed_entity_dict['structured_key_data']

    # Add categories
    if parsed_entity_dict.get('categories'):
        properties['categories'] = parsed_entity_dict['categories']

    metadata = EntityMetadata(
        entity_id=entity_id,
        qid=parsed_entity_dict['qid'],
        title=parsed_entity_dict['title'],
        entity_type=parsed_entity_dict['entity_type'],
        description=description,
        wikipedia_url=f"https://en.wikipedia.org/wiki/{parsed_entity_dict['title'].replace(' ', '_')}",
        properties=properties
    )

    # Store in Postgres
    postgres_service.store_entity_metadata(metadata)

    logger.info(f"Extracted metadata for entity {metadata.entity_id}")
    return metadata.dict()


@activity.defn
async def chunk_entity_text(metadata_dict: dict) -> List[dict]:
    """
    Step 3: Chunk entity text for embedding generation

    Returns:
        List of TextChunk as dicts
    """
    entity_id = metadata_dict['entity_id']
    qid = metadata_dict['qid']

    logger.info(f"Chunking text for entity {qid}")

    # Get full text content
    raw_entity = postgres_service.get_raw_entity(entity_id)
    content = raw_entity['raw_json'].get('content', {})
    full_text = content.get('extract', '')

    if not full_text:
        logger.warning(f"No content to chunk for entity {qid}")
        return []

    # Chunk text (simple implementation - can be enhanced)
    chunk_size = settings.chunk_size
    overlap = settings.chunk_overlap
    chunks = []

    start = 0
    chunk_index = 0

    while start < len(full_text):
        end = start + chunk_size
        chunk_content = full_text[start:end]

        chunk = TextChunk(
            chunk_id=str(uuid.uuid4()),
            entity_id=entity_id,
            qid=qid,
            content=chunk_content,
            chunk_index=chunk_index,
            start_pos=start,
            end_pos=end,
            metadata={
                'title': metadata_dict['title'],
                'entity_type': metadata_dict['entity_type']
            }
        )

        chunks.append(chunk)

        # Store in Postgres
        postgres_service.store_text_chunk(chunk)

        start = end - overlap
        chunk_index += 1

    logger.info(f"Created {len(chunks)} chunks for entity {qid}")
    return [c.dict() for c in chunks]


@activity.defn
async def generate_and_store_embeddings(chunks_dict: List[dict]) -> List[str]:
    """
    Step 4: Generate embeddings and store in Qdrant

    Returns:
        List of Qdrant point IDs
    """
    if not chunks_dict:
        logger.warning("No chunks to embed")
        return []

    entity_id = chunks_dict[0]['entity_id']
    qid = chunks_dict[0]['qid']

    logger.info(f"Generating embeddings for {len(chunks_dict)} chunks of entity {qid}")

    point_ids = []

    for chunk_dict in chunks_dict:
        # Generate embedding
        embedding = await llm_service.generate_embedding(chunk_dict['content'])

        # Prepare payload
        payload = {
            'entity_id': chunk_dict['entity_id'],
            'qid': chunk_dict['qid'],
            'chunk_id': chunk_dict['chunk_id'],
            'chunk_index': chunk_dict['chunk_index'],
            'entity_type': chunk_dict['metadata']['entity_type'],
            'title': chunk_dict['metadata']['title'],
            'content_preview': chunk_dict['content'][:200]
        }

        # Store in Qdrant
        point_id = qdrant_service.upsert_point(
            collection_name="wikipedia_entities",
            point_id=chunk_dict['chunk_id'],
            vector=embedding,
            payload=payload
        )

        point_ids.append(point_id)

        # Update Postgres with Qdrant reference
        postgres_service.update_chunk_qdrant_id(
            chunk_id=chunk_dict['chunk_id'],
            qdrant_point_id=point_id
        )

    logger.info(f"Stored {len(point_ids)} embeddings in Qdrant for entity {qid}")
    return point_ids


@activity.defn
async def extract_graph_entities(
    metadata_dict: dict,
    parsed_entity_dict: dict
) -> dict:
    """
    Step 5: Extract entities and prepare for Neo4j graph

    Returns:
        GraphExtractionResult as dict
    """
    entity_id = metadata_dict['entity_id']
    qid = metadata_dict['qid']

    logger.info(f"Extracting graph entities for {qid}")

    # Create main entity node
    main_entity = GraphNode(
        node_id="",  # Will be set after Neo4j creation
        entity_id=entity_id,
        qid=qid,
        labels=["Entity", _map_entity_type_to_label(metadata_dict['entity_type'])],
        properties={
            'title': metadata_dict['title'],
            'type': metadata_dict['entity_type'],
            'description': metadata_dict.get('description', ''),
            'wikipedia_url': metadata_dict.get('wikipedia_url', '')
        }
    )

    # Extract linked entities
    linked_entities = []
    links = parsed_entity_dict.get('links', {}).get('internal', [])

    for link in links[:50]:  # Limit to first 50 links
        if link.get('qid'):
            linked_entity = GraphNode(
                node_id="",
                entity_id=str(uuid.uuid4()),
                qid=link['qid'],
                labels=["Entity"],
                properties={
                    'title': link['title'],
                    'type': link.get('type', 'unknown'),
                    'wikipedia_url': link['link']
                }
            )
            linked_entities.append(linked_entity)

    result = GraphExtractionResult(
        main_entity=main_entity,
        linked_entities=linked_entities,
        relationships=[],  # Created in next step
        stats={
            'linked_entities_count': len(linked_entities)
        }
    )

    logger.info(f"Extracted {len(linked_entities)} linked entities for {qid}")
    return result.dict()


@activity.defn
async def create_entity_relationships(
    graph_result_dict: dict,
    parsed_entity_dict: dict
) -> dict:
    """
    Step 6: Create relationships in Neo4j

    Returns:
        Statistics dict
    """
    main_qid = graph_result_dict['main_entity']['qid']
    logger.info(f"Creating relationships for entity {main_qid}")

    # Create main entity node
    main_node = GraphNode(**graph_result_dict['main_entity'])
    neo4j_node_id = graph_db.create_entity_node(main_node)

    # Create linked entity nodes
    linked_nodes_created = 0
    relationships_created = 0

    # Process internal links
    for linked_entity_dict in graph_result_dict['linked_entities']:
        linked_node = GraphNode(**linked_entity_dict)
        linked_neo4j_id = graph_db.create_entity_node(linked_node)
        linked_nodes_created += 1

        # Create LINKS_TO relationship
        graph_db.create_relationship(
            source_qid=main_qid,
            target_qid=linked_node.qid,
            relationship_type="LINKS_TO",
            properties={'link_type': 'internal_wikipedia'}
        )
        relationships_created += 1

    # Process Wikidata properties as relationships
    structured_data = parsed_entity_dict.get('structured_key_data', {})

    for prop_id, prop_value in structured_data.items():
        rel_type = _map_wikidata_property_to_relationship(prop_id)
        if rel_type and isinstance(prop_value, str):
            # For now, store as property; could create nodes for complex values
            graph_db.add_entity_property(main_qid, prop_id, prop_value)

    logger.info(
        f"Created {linked_nodes_created} nodes and {relationships_created} "
        f"relationships for entity {main_qid}"
    )

    return {
        'neo4j_node_id': neo4j_node_id,
        'linked_nodes_created': linked_nodes_created,
        'relationships_created': relationships_created
    }


@activity.defn
async def link_entity_across_databases(
    entity_id: str,
    qid: str,
    neo4j_node_id: str,
    qdrant_point_ids: List[str]
) -> dict:
    """
    Step 7: Create cross-database links

    Returns:
        CrossDatabaseLinks as dict
    """
    logger.info(f"Linking entity {qid} across databases")

    # Update Postgres with references
    postgres_service.update_entity_cross_refs(
        entity_id=entity_id,
        neo4j_node_id=neo4j_node_id,
        qdrant_collection="wikipedia_entities"
    )

    links = CrossDatabaseLinks(
        entity_id=entity_id,
        qid=qid,
        postgres_id=entity_id,
        neo4j_node_id=neo4j_node_id,
        qdrant_collection="wikipedia_entities",
        qdrant_point_ids=qdrant_point_ids
    )

    logger.info(f"Successfully linked entity {qid} across all databases")
    return links.dict()


@activity.defn
async def validate_entity_ingestion(
    entity_id: str,
    qid: str,
    cross_db_links_dict: dict
) -> dict:
    """
    Step 8: Validate entity exists in all databases

    Returns:
        ValidationReport as dict
    """
    logger.info(f"Validating entity ingestion for {qid}")

    checks = {}
    errors = []
    warnings = []

    # Check Postgres
    try:
        pg_entity = postgres_service.get_entity_metadata(entity_id)
        checks['postgres_exists'] = pg_entity is not None
        if not pg_entity:
            errors.append("Entity not found in Postgres")
    except Exception as e:
        checks['postgres_exists'] = False
        errors.append(f"Postgres check failed: {str(e)}")

    # Check Qdrant
    try:
        qdrant_points = qdrant_service.get_points(
            collection_name="wikipedia_entities",
            point_ids=cross_db_links_dict['qdrant_point_ids']
        )
        checks['qdrant_exists'] = len(qdrant_points) > 0
        checks['qdrant_all_chunks'] = (
            len(qdrant_points) == len(cross_db_links_dict['qdrant_point_ids'])
        )
        if not checks['qdrant_exists']:
            errors.append("No embeddings found in Qdrant")
        elif not checks['qdrant_all_chunks']:
            warnings.append("Some chunks missing in Qdrant")
    except Exception as e:
        checks['qdrant_exists'] = False
        errors.append(f"Qdrant check failed: {str(e)}")

    # Check Neo4j
    try:
        neo4j_entity = graph_db.get_entity_by_qid(qid)
        checks['neo4j_exists'] = neo4j_entity is not None
        if not neo4j_entity:
            errors.append("Entity not found in Neo4j")
    except Exception as e:
        checks['neo4j_exists'] = False
        errors.append(f"Neo4j check failed: {str(e)}")

    # Overall validation
    is_valid = all(checks.values()) and len(errors) == 0

    report = ValidationReport(
        entity_id=entity_id,
        qid=qid,
        is_valid=is_valid,
        checks=checks,
        errors=errors,
        warnings=warnings,
        stats={
            'total_checks': len(checks),
            'passed_checks': sum(checks.values())
        }
    )

    # Store audit record
    postgres_service.store_validation_report(report)

    logger.info(f"Validation {'passed' if is_valid else 'failed'} for entity {qid}")
    return report.dict()


# Helper functions
def _map_entity_type_to_label(entity_type: str) -> str:
    """Map entity type to Neo4j label"""
    mapping = {
        'human': 'Person',
        'organization': 'Organization',
        'location': 'Location',
        'event': 'Event',
        'concept': 'Concept'
    }
    return mapping.get(entity_type.lower(), 'Entity')


def _map_wikidata_property_to_relationship(prop_id: str) -> str:
    """Map Wikidata property ID to relationship type"""
    mapping = {
        'P31': 'INSTANCE_OF',
        'P69': 'EDUCATED_AT',
        'P108': 'EMPLOYER',
        'P27': 'COUNTRY',
        'P19': 'PLACE_OF_BIRTH'
    }
    return mapping.get(prop_id, '')
```

---

## Workflow Implementation

### File: `src/workflows/entity_ingestion_workflow.py`

```python
"""
Entity Ingestion Workflow
Orchestrates 8-step pipeline for loading Wikipedia entities into triple-database
"""

import logging
from datetime import timedelta, datetime
from typing import List

from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from src.domain.models import EntityIngestionResult
    from src.activities.entity_ingestion import (
        parse_wikipedia_entity,
        extract_entity_metadata,
        chunk_entity_text,
        generate_and_store_embeddings,
        extract_graph_entities,
        create_entity_relationships,
        link_entity_across_databases,
        validate_entity_ingestion
    )

logger = logging.getLogger(__name__)


@workflow.defn
class EntityIngestionWorkflow:
    """
    Complete entity ingestion workflow

    Sequential 8-step pipeline:
    1. Parse JSON → 2. Extract metadata → 3. Chunk text →
    4. Generate embeddings → 5. Extract graph entities →
    6. Create relationships → 7. Cross-DB linking → 8. Validate
    """

    @workflow.run
    async def run(self, file_path: str) -> dict:
        """
        Execute entity ingestion pipeline

        Args:
            file_path: Path to Wikipedia entity JSON file

        Returns:
            EntityIngestionResult dict
        """
        workflow_id = workflow.info().workflow_id
        started_at = workflow.now()

        logger.info(f"Starting entity ingestion workflow from {file_path}")

        # Retry policy
        retry_policy = RetryPolicy(
            initial_interval=timedelta(seconds=1),
            maximum_interval=timedelta(seconds=30),
            maximum_attempts=3,
            backoff_coefficient=2.0,
        )

        steps_completed = []
        errors = []

        try:
            # Step 1: Parse JSON
            parsed_entity = await workflow.execute_activity(
                parse_wikipedia_entity,
                args=[file_path],
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=retry_policy,
            )
            steps_completed.append("parse_json")
            entity_id = parsed_entity['entity_id']
            qid = parsed_entity['qid']

            # Step 2: Extract metadata
            metadata = await workflow.execute_activity(
                extract_entity_metadata,
                args=[parsed_entity],
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=retry_policy,
            )
            steps_completed.append("extract_metadata")

            # Step 3: Chunk text
            chunks = await workflow.execute_activity(
                chunk_entity_text,
                args=[metadata],
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=retry_policy,
            )
            steps_completed.append("chunk_text")

            # Step 4: Generate embeddings
            qdrant_point_ids = await workflow.execute_activity(
                generate_and_store_embeddings,
                args=[chunks],
                start_to_close_timeout=timedelta(minutes=10),
                retry_policy=retry_policy,
            )
            steps_completed.append("generate_embeddings")

            # Step 5: Extract graph entities
            graph_result = await workflow.execute_activity(
                extract_graph_entities,
                args=[metadata, parsed_entity],
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=retry_policy,
            )
            steps_completed.append("extract_graph_entities")

            # Step 6: Create relationships
            relationship_stats = await workflow.execute_activity(
                create_entity_relationships,
                args=[graph_result, parsed_entity],
                start_to_close_timeout=timedelta(minutes=10),
                retry_policy=retry_policy,
            )
            steps_completed.append("create_relationships")
            neo4j_node_id = relationship_stats['neo4j_node_id']

            # Step 7: Cross-database linking
            cross_db_links = await workflow.execute_activity(
                link_entity_across_databases,
                args=[entity_id, qid, neo4j_node_id, qdrant_point_ids],
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=retry_policy,
            )
            steps_completed.append("cross_db_linking")

            # Step 8: Validation
            validation_report = await workflow.execute_activity(
                validate_entity_ingestion,
                args=[entity_id, qid, cross_db_links],
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=retry_policy,
            )
            steps_completed.append("validation")

            # Determine final status
            status = "COMPLETED" if validation_report['is_valid'] else "PARTIAL"
            if validation_report['errors']:
                errors.extend(validation_report['errors'])

            result = EntityIngestionResult(
                entity_id=entity_id,
                qid=qid,
                status=status,
                steps_completed=steps_completed,
                cross_db_links=cross_db_links,
                validation_report=validation_report,
                errors=errors,
                started_at=started_at,
                completed_at=workflow.now(),
                workflow_id=workflow_id
            )

            logger.info(
                f"Entity ingestion workflow completed for {qid}: "
                f"{len(steps_completed)}/8 steps"
            )

            return result.dict()

        except Exception as e:
            logger.error(f"Entity ingestion workflow failed: {e}")
            errors.append(str(e))

            return {
                'entity_id': entity_id if 'entity_id' in locals() else 'unknown',
                'qid': qid if 'qid' in locals() else 'unknown',
                'status': 'FAILED',
                'steps_completed': steps_completed,
                'cross_db_links': None,
                'validation_report': None,
                'errors': errors,
                'started_at': started_at,
                'completed_at': workflow.now(),
                'workflow_id': workflow_id
            }
```

---

## Service Layer Updates

### PostgreSQL Service (`src/services/postgres.py`)

```python
"""
PostgreSQL Service
Handles all Postgres database operations
"""

from typing import Optional, Dict, Any, List
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from contextlib import contextmanager

from src.config.settings import settings
from src.database.postgres.models import Entity, RawEntity, TextChunk, IngestionAudit
from src.domain.models import (
    EntityMetadata, TextChunk as DomainTextChunk, ValidationReport
)

class PostgresService:
    def __init__(self):
        self.engine = None
        self.SessionLocal = None

    def connect(self):
        """Establish database connection"""
        connection_string = (
            f"postgresql://{settings.postgres_user}:{settings.postgres_password}"
            f"@{settings.postgres_host}:{settings.postgres_port}/{settings.postgres_database}"
        )
        self.engine = create_engine(connection_string)
        self.SessionLocal = sessionmaker(bind=self.engine)

    @contextmanager
    def get_session(self) -> Session:
        """Context manager for database sessions"""
        if not self.SessionLocal:
            self.connect()
        session = self.SessionLocal()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    def store_raw_entity(
        self,
        entity_id: str,
        qid: str,
        raw_json: dict,
        file_path: str
    ):
        """Store raw JSON in database"""
        with self.get_session() as session:
            raw_entity = RawEntity(
                entity_id=entity_id,
                qid=qid,
                raw_json=raw_json,
                file_path=file_path
            )
            session.add(raw_entity)

    def store_entity_metadata(self, metadata: EntityMetadata):
        """Store entity metadata"""
        with self.get_session() as session:
            entity = Entity(
                entity_id=metadata.entity_id,
                qid=metadata.qid,
                title=metadata.title,
                entity_type=metadata.entity_type,
                description=metadata.description,
                wikipedia_url=metadata.wikipedia_url,
                properties=metadata.properties
            )
            session.merge(entity)  # UPSERT

    def store_text_chunk(self, chunk: DomainTextChunk):
        """Store text chunk"""
        with self.get_session() as session:
            db_chunk = TextChunk(
                chunk_id=chunk.chunk_id,
                entity_id=chunk.entity_id,
                qid=chunk.qid,
                content=chunk.content,
                chunk_index=chunk.chunk_index,
                start_pos=chunk.start_pos,
                end_pos=chunk.end_pos,
                metadata=chunk.metadata
            )
            session.merge(db_chunk)

    def update_chunk_qdrant_id(self, chunk_id: str, qdrant_point_id: str):
        """Update chunk with Qdrant point ID"""
        with self.get_session() as session:
            chunk = session.query(TextChunk).filter_by(chunk_id=chunk_id).first()
            if chunk:
                chunk.qdrant_point_id = qdrant_point_id

    def update_entity_cross_refs(
        self,
        entity_id: str,
        neo4j_node_id: str,
        qdrant_collection: str
    ):
        """Update entity with cross-database references"""
        with self.get_session() as session:
            entity = session.query(Entity).filter_by(entity_id=entity_id).first()
            if entity:
                entity.neo4j_node_id = neo4j_node_id
                entity.qdrant_collection = qdrant_collection

    def get_entity_metadata(self, entity_id: str) -> Optional[Dict]:
        """Retrieve entity metadata"""
        with self.get_session() as session:
            entity = session.query(Entity).filter_by(entity_id=entity_id).first()
            if entity:
                return {
                    'entity_id': entity.entity_id,
                    'qid': entity.qid,
                    'title': entity.title,
                    'entity_type': entity.entity_type,
                    'description': entity.description,
                    'wikipedia_url': entity.wikipedia_url,
                    'properties': entity.properties,
                    'neo4j_node_id': entity.neo4j_node_id,
                    'qdrant_collection': entity.qdrant_collection
                }
            return None

    def get_raw_entity(self, entity_id: str) -> Optional[Dict]:
        """Retrieve raw entity JSON"""
        with self.get_session() as session:
            raw = session.query(RawEntity).filter_by(entity_id=entity_id).first()
            if raw:
                return {
                    'id': raw.id,
                    'entity_id': raw.entity_id,
                    'qid': raw.qid,
                    'raw_json': raw.raw_json,
                    'file_path': raw.file_path
                }
            return None

    def store_validation_report(self, report: ValidationReport):
        """Store validation report in audit table"""
        with self.get_session() as session:
            audit = IngestionAudit(
                entity_id=report.entity_id,
                qid=report.qid,
                workflow_id='validation',
                step_name='validation',
                status='passed' if report.is_valid else 'failed',
                output_data={
                    'checks': report.checks,
                    'errors': report.errors,
                    'warnings': report.warnings,
                    'stats': report.stats
                }
            )
            session.add(audit)

# Singleton
postgres_service = PostgresService()
```

### Qdrant Service (`src/services/qdrant.py`)

```python
"""
Qdrant Vector Database Service
"""

from typing import List, Dict, Any, Optional
from qdrant_client import QdrantClient
from qdrant_client.models import PointStruct, Distance, VectorParams

from src.config.settings import settings

class QdrantService:
    def __init__(self):
        self.client: Optional[QdrantClient] = None

    def connect(self):
        """Connect to Qdrant"""
        self.client = QdrantClient(
            url=settings.qdrant_url,
            api_key=settings.qdrant_api_key if hasattr(settings, 'qdrant_api_key') else None
        )

    def ensure_collection(self, collection_name: str, vector_size: int = 1536):
        """Create collection if not exists"""
        if not self.client:
            self.connect()

        collections = self.client.get_collections().collections
        exists = any(c.name == collection_name for c in collections)

        if not exists:
            self.client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(
                    size=vector_size,
                    distance=Distance.COSINE
                )
            )

    def upsert_point(
        self,
        collection_name: str,
        point_id: str,
        vector: List[float],
        payload: Dict[str, Any]
    ) -> str:
        """Insert or update a point"""
        if not self.client:
            self.connect()

        self.ensure_collection(collection_name, len(vector))

        point = PointStruct(
            id=point_id,
            vector=vector,
            payload=payload
        )

        self.client.upsert(
            collection_name=collection_name,
            points=[point]
        )

        return point_id

    def get_points(
        self,
        collection_name: str,
        point_ids: List[str]
    ) -> List[Dict]:
        """Retrieve points by IDs"""
        if not self.client:
            self.connect()

        points = self.client retrieve(
            collection_name=collection_name,
            ids=point_ids,
            with_vectors=False
        )

        return [
            {
                'id': p.id,
                'payload': p.payload
            }
            for p in points
        ]

    def search(
        self,
        collection_name: str,
        query_vector: List[float],
        limit: int = 10,
        filter_dict: Optional[Dict] = None
    ) -> List[Dict]:
        """Semantic search"""
        if not self.client:
            self.connect()

        results = self.client.search(
            collection_name=collection_name,
            query_vector=query_vector,
            limit=limit,
            query_filter=filter_dict
        )

        return [
            {
                'id': r.id,
                'score': r.score,
                'payload': r.payload
            }
            for r in results
        ]

# Singleton
qdrant_service = QdrantService()
```

### Neo4j Service Extensions (`src/services/graph_db.py` - add methods)

```python
def create_entity_node(self, node: GraphNode) -> str:
    """Create entity node and return Neo4j internal ID"""
    if not self.driver:
        self.connect()

    labels = ':'.join(node.labels)
    query = f"""
    MERGE (e:{labels} {{qid: $qid}})
    SET e.entity_id = $entity_id,
        e += $properties,
        e.updated_at = timestamp()
    RETURN elementId(e) as node_id
    """

    with self.driver.session(database=settings.neo4j_database) as session:
        result = session.run(
            query,
            qid=node.qid,
            entity_id=node.entity_id,
            properties=node.properties
        )
        record = result.single()
        return record['node_id'] if record else None

def create_relationship(
    self,
    source_qid: str,
    target_qid: str,
    relationship_type: str,
    properties: Dict[str, Any]
):
    """Create relationship between entities"""
    if not self.driver:
        self.connect()

    query = f"""
    MATCH (source:Entity {{qid: $source_qid}})
    MATCH (target:Entity {{qid: $target_qid}})
    MERGE (source)-[r:{relationship_type}]->(target)
    SET r += $properties,
        r.updated_at = timestamp()
    RETURN r
    """

    with self.driver.session(database=settings.neo4j_database) as session:
        session.run(
            query,
            source_qid=source_qid,
            target_qid=target_qid,
            properties=properties
        )

def get_entity_by_qid(self, qid: str) -> Optional[Dict]:
    """Get entity by Wikidata QID"""
    if not self.driver:
        self.connect()

    query = "MATCH (e:Entity {qid: $qid}) RETURN e, elementId(e) as node_id"

    with self.driver.session(database=settings.neo4j_database) as session:
        result = session.run(query, qid=qid)
        record = result.single()
        if record:
            entity_data = dict(record['e'])
            entity_data['node_id'] = record['node_id']
            return entity_data
        return None

def add_entity_property(self, qid: str, key: str, value: Any):
    """Add/update property on entity"""
    if not self.driver:
        self.connect()

    query = """
    MATCH (e:Entity {qid: $qid})
    SET e[$key] = $value
    """

    with self.driver.session(database=settings.neo4j_database) as session:
        session.run(query, qid=qid, key=key, value=value)
```

---

## Configuration Updates

### Add to `src/config/settings.py`:

```python
# PostgreSQL Configuration
postgres_host: str = "localhost"
postgres_port: int = 5432
postgres_user: str = "postgres"
postgres_password: str = "password123"
postgres_database: str = "wikipedia_entities"

# Qdrant Configuration
qdrant_url: str = "http://localhost:6333"
qdrant_api_key: str = ""  # Optional for cloud

# Entity Ingestion Configuration
embedding_model: str = "text-embedding-ada-002"  # OpenAI model
embedding_dimension: int = 1536
max_links_to_process: int = 50
```

---

## CLI Updates

### Add to `cli/trigger.py`:

```python
@cli.command()
@click.option('-f', '--file', 'file_path', required=True, help='Path to Wikipedia entity JSON')
@click.option('-w', '--wait', is_flag=True, help='Wait for workflow to complete')
def ingest_entity(file_path: str, wait: bool):
    """
    Ingest Wikipedia entity into triple-database system

    Example:
        python cli/trigger.py ingest-entity -f wikipedia_data/human/Q42666530.json
    """
    asyncio.run(_ingest_entity(file_path, wait))

async def _ingest_entity(file_path: str, wait: bool):
    import os
    from src.workflows.entity_ingestion_workflow import EntityIngestionWorkflow

    if not os.path.exists(file_path):
        click.echo(f"Error: File not found: {file_path}", err=True)
        return

    client = await Client.connect(
        f"{settings.temporal_host}:{settings.temporal_port}",
        namespace=settings.temporal_namespace
    )

    # Generate workflow ID from filename
    basename = os.path.basename(file_path)
    qid = os.path.splitext(basename)[0]
    workflow_id = f"entity_ingestion_{qid}_{int(time.time())}"

    click.echo(f"Starting entity ingestion workflow: {workflow_id}")
    click.echo(f"File: {file_path}")

    handle = await client.start_workflow(
        EntityIngestionWorkflow.run,
        args=[file_path],
        id=workflow_id,
        task_queue=settings.temporal_task_queue,
    )

    click.echo(f"Workflow started: {handle.id}")
    click.echo(f"View in Temporal UI: http://localhost:8080/namespaces/default/workflows/{handle.id}")

    if wait:
        click.echo("Waiting for workflow to complete...")
        result = await handle.result()

        click.echo("\n=== Ingestion Result ===")
        click.echo(f"Entity ID: {result['entity_id']}")
        click.echo(f"QID: {result['qid']}")
        click.echo(f"Status: {result['status']}")
        click.echo(f"Steps: {'/'.join(result['steps_completed'])}")

        if result.get('validation_report'):
            report = result['validation_report']
            click.echo(f"\nValidation: {'✓ PASSED' if report['is_valid'] else '✗ FAILED'}")
            for check, passed in report['checks'].items():
                icon = '✓' if passed else '✗'
                click.echo(f"  {icon} {check}")

        if result.get('errors'):
            click.echo("\nErrors:")
            for error in result['errors']:
                click.echo(f"  - {error}")
```

---

## Setup & Usage

### 1. Install Dependencies

```bash
pip install sqlalchemy alembic psycopg2-binary qdrant-client
```

### 2. Initialize Databases

```bash
# PostgreSQL
createdb wikipedia_entities
cd src/database/postgres
alembic upgrade head

# Qdrant - auto-creates on first use

# Neo4j - run schema script
python -c "from src.database.neo4j.migrator import Neo4jMigrator; m = Neo4jMigrator('bolt://localhost:7687', 'neo4j', 'password123'); m.migrate_all()"
```

### 3. Start Infrastructure

```bash
make start-infra
```

### 4. Start Worker

```bash
python workers/main_worker.py
```

### 5. Ingest Entity

```bash
python cli/trigger.py ingest-entity -f wikipedia_data/human/Q42666530.json --wait
```

### 6. Query Data

**PostgreSQL:**
```sql
SELECT * FROM entities WHERE qid = 'Q42666530';
SELECT COUNT(*) FROM text_chunks;
```

**Qdrant:**
```python
from src.services.qdrant import qdrant_service
results = qdrant_service.search("wikipedia_entities", query_vector, limit=5)
```

**Neo4j:**
```cypher
MATCH (e:Entity {qid: 'Q42666530'})-[r]->(related)
RETURN e, r, related;
```

---

## Next Steps & Extensions

1. **Batch Ingestion**: Process multiple entities in parallel
2. **Relationship Enhancement**: Extract semantic relationships from text using LLM
3. **Entity Linking**: Link entities across documents
4. **Search API**: Build unified search across all 3 databases
5. **Monitoring**: Add metrics collection for each step
6. **Web UI**: Dashboard for browsing entities and relationships

---

## Benefits of This Design

✅ **Modular**: Each step is independent and reusable
✅ **Observable**: Full audit trail in Postgres
✅ **Resilient**: Temporal handles retries and failures
✅ **Flexible**: Easy to add/modify steps
✅ **Scalable**: Parallel processing for multiple entities
✅ **Queryable**: 3 specialized databases for different access patterns
✅ **Maintainable**: Clear separation of concerns
