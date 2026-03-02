# Quick Start Guide

Get up and running in 5 minutes.

## Step 1: Install Dependencies

```bash
pip install -r requirements.txt
```

Or use the Makefile:

```bash
make install
```

## Step 2: Start Infrastructure

Start Temporal, Neo4j, and MinIO:

```bash
make start-infra
```

Wait 30 seconds for services to initialize.

Verify services:
- Temporal UI: http://localhost:8233
- Neo4j Browser: http://localhost:7474 (login: neo4j/password123)

## Step 3: Start Worker

In a **new terminal**:

```bash
make worker
```

You should see:
```
Worker started on task queue: ingestion-queue
Waiting for tasks...
```

## Step 4: Trigger Sample Ingestion

In **another terminal**:

```bash
make ingest-sample
```

Or trigger manually:

```bash
python cli/trigger.py sample
```

## Step 5: Watch Progress

1. Check the worker terminal - you'll see activity logs
2. Open Temporal UI: http://localhost:8233
3. Click on your workflow to see the execution graph
4. Open Neo4j Browser: http://localhost:7474
5. Run this query to see extracted entities:

```cypher
MATCH (e:Entity)
RETURN e.name, e.type, e.confidence
LIMIT 20
```

## What Just Happened?

1. ✅ Document normalized
2. ✅ Split into chunks
3. ✅ Entities extracted via LLM (mock)
4. ✅ Validated against schema
5. ✅ Persisted to Neo4j graph
6. ✅ Embeddings generated (mock)

## Next Steps

### Ingest Your Own Document

```bash
python cli/trigger.py ingest -d /path/to/your/document.txt
```

### Check Workflow Status

```bash
python cli/trigger.py status -w <workflow-id>
```

### Query the Graph

```cypher
// Find all relationships
MATCH (a:Entity)-[r:RELATES]->(b:Entity)
RETURN a.name, r.type, b.name
LIMIT 10

// Find entities by type
MATCH (e:Entity {type: 'PERSON'})
RETURN e.name, e.confidence
```

### Stop Infrastructure

```bash
make stop-infra
```

## Troubleshooting

**Worker can't connect to Temporal:**
- Check Temporal is running: `docker ps`
- Verify port 7233 is accessible

**Neo4j connection fails:**
- Wait 30 seconds after `make start-infra`
- Check Neo4j logs: `docker logs neo4j`

**Import errors:**
- Run `pip install -r requirements.txt` again
- Check Python version (need 3.10+)

## Architecture Reminder

```
CLI → Temporal → Worker → Activities → Services → Storage/Neo4j
      (orchestration) (execution)  (I/O)      (persistence)
```

Each layer is independent and replaceable.
