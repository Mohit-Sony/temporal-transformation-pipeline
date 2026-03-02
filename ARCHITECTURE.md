# Architecture Overview

## System Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                         Entry Layer                              │
│  (CLI, API, Batch Jobs - No Business Logic)                     │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Orchestration Layer                           │
│                       (Temporal)                                 │
│  ┌──────────────────┐     ┌──────────────────┐                 │
│  │ FullIngestion    │────▶│ Extraction       │                 │
│  │ Workflow         │     │ Workflow (Child) │                 │
│  └──────────────────┘     └──────────────────┘                 │
│  • Defines order                                                 │
│  • Handles retries                                               │
│  • No I/O or logic                                               │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Execution Layer                              │
│                      (Activities)                                │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────┐        │
│  │ normalize   │  │ extract      │  │ persist_to     │        │
│  │ _text       │  │ _entities    │  │ _graph         │        │
│  └─────────────┘  └──────────────┘  └────────────────┘        │
│  • Stateless                                                     │
│  • Idempotent                                                    │
│  • Retry-safe                                                    │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                      Domain Layer                                │
│                   (Business Logic)                               │
│  ┌──────────────────────────────────────────────────┐          │
│  │  Models: Entity, Relation, Document              │          │
│  │  Validation: DomainValidator                     │          │
│  │  Rules: EntityDeduplicator                       │          │
│  └──────────────────────────────────────────────────┘          │
│  • No I/O                                                        │
│  • Pure functions                                                │
│  • Single source of truth                                        │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                     Service Layer                                │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────┐        │
│  │ Storage     │  │ GraphDB      │  │ LLM            │        │
│  │ Service     │  │ Service      │  │ Service        │        │
│  └─────────────┘  └──────────────┘  └────────────────┘        │
└────────────────────────┬────────────────────────────────────────┘
                         │
                         ▼
┌─────────────────────────────────────────────────────────────────┐
│                   Persistence Layer                              │
│  ┌─────────────┐  ┌──────────────┐  ┌────────────────┐        │
│  │ Object      │  │ Neo4j        │  │ LLM            │        │
│  │ Storage     │  │ Graph DB     │  │ API            │        │
│  │ (S3/MinIO)  │  │              │  │                │        │
│  └─────────────┘  └──────────────┘  └────────────────┘        │
└─────────────────────────────────────────────────────────────────┘
```

## Data Flow

### Ingestion Pipeline

```
1. Document Input
   │
   ▼
2. Normalize Text
   │ (saves to: storage/normalized/)
   ▼
3. Chunk Document
   │ (saves to: storage/chunks/)
   ▼
4. For Each Chunk:
   │
   ├─▶ Extract Entities (LLM)
   │   (saves to: storage/extraction/)
   │
   ├─▶ Validate Extraction
   │   (saves to: storage/validation/)
   │
   ├─▶ Persist to Neo4j
   │   (writes to: graph database)
   │
   └─▶ Generate Embeddings
       (writes to: Neo4j vector index)
```

## File Structure Mapping

```
temporal-ingestion-demo/
│
├── src/                          # Source code
│   ├── domain/                   # Domain Layer (THE PRODUCT)
│   │   ├── models.py            # Core business models
│   │   └── validation.py        # Business rules
│   │
│   ├── activities/               # Execution Layer
│   │   ├── ingestion.py         # Text processing activities
│   │   ├── extraction.py        # LLM extraction activities
│   │   └── persistence.py       # Database activities
│   │
│   ├── workflows/                # Orchestration Layer
│   │   ├── ingestion_workflow.py
│   │   └── extraction_workflow.py
│   │
│   ├── services/                 # Service Layer
│   │   ├── storage.py
│   │   ├── graph_db.py
│   │   └── llm.py
│   │
│   └── config/
│       └── settings.py
│
├── workers/                      # Worker processes
│   └── main_worker.py
│
├── cli/                          # Entry points
│   └── trigger.py
│
├── docker/                       # Infrastructure
│   └── docker-compose.yml
│
└── tests/                        # Tests
    └── test_domain.py
```

## Key Design Decisions

### 1. Separation of Concerns

Each layer has a single responsibility:
- **Workflows**: Define WHEN things happen
- **Activities**: Define WHAT happens
- **Domain**: Define the TRUTH
- **Services**: Define HOW to interact with external systems

### 2. Dependency Rules

Dependencies flow downward only:
```
CLI → Workflows → Activities → Services → Domain
                                     ↓
                               External Systems
```

### 3. Idempotency

All activities can be safely retried:
- Storage uses MERGE/UPSERT operations
- Neo4j uses MERGE for entities
- Artifacts are saved with deterministic names

### 4. State Management

- **Workflows**: Hold no state (replay from history)
- **Activities**: Stateless (read input, return output)
- **Domain Models**: Immutable after validation
- **Persistence**: Single source of truth

### 5. Failure Handling

- Activities retry automatically
- Workflows resume from last checkpoint
- Partial failures don't corrupt data
- All operations are logged

## Extension Points

### Adding New Entity Types

1. Add to `EntityType` enum in `domain/models.py`
2. Update validation rules if needed
3. No changes to activities or workflows

### Adding New LLM Providers

1. Implement in `services/llm.py`
2. Add config in `settings.py`
3. No changes to workflows

### Adding New Storage Backends

1. Implement in `services/storage.py`
2. Add config in `settings.py`
3. No changes to activities

### Adding New Workflow Steps

1. Create activity in `activities/`
2. Update workflow in `workflows/`
3. Register in `workers/main_worker.py`

## Performance Characteristics

### Throughput

- Concurrent activities: Configurable (default: 10)
- Concurrent workflows: Configurable (default: 100)
- Bottleneck: LLM API rate limits

### Latency

- Per chunk: 5-30 seconds (LLM dependent)
- Full document: O(chunks) with parallelization

### Scalability

- Horizontal: Add more workers
- Vertical: Increase activity concurrency
- Neo4j: Cluster for large graphs

## Monitoring

### What to Monitor

1. **Workflow Metrics**
   - Success rate
   - Duration
   - Retry count

2. **Activity Metrics**
   - Execution time per activity
   - Failure rate
   - Queue depth

3. **Business Metrics**
   - Documents processed
   - Entities extracted
   - Graph size

### Where to Look

- Temporal UI: Workflow execution details
- Worker logs: Activity execution
- Neo4j: Data statistics
- Prometheus/Grafana: Time series metrics

## Security Considerations

### Current Implementation (MVP)

- Secrets in environment variables
- Docker network isolation
- Basic Neo4j authentication

### Production Recommendations

- Use HashiCorp Vault for secrets
- TLS for all connections
- Network policies in Kubernetes
- RBAC for Neo4j
- Audit logging
- Input sanitization
