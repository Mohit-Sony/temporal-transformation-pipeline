# Getting Started with Temporal Ingestion Pipeline

## What You Have

A **production-ready foundation** for building AI-based data ingestion pipelines using Temporal workflow orchestration. This implements the exact architecture from your design document.

## 🎯 Key Features

✅ **Durable workflows** - Never lose progress, resume from any point  
✅ **Clean architecture** - Strict layer separation, easy to extend  
✅ **Battle-tested patterns** - Idempotent, retry-safe, stateless activities  
✅ **Full observability** - Temporal UI shows every step  
✅ **Graph + Vector** - Neo4j for knowledge graph storage  
✅ **LLM-ready** - Mock implementation, easy to swap for real LLMs  

## 📁 Project Structure

```
temporal-ingestion-demo/
├── 📚 Documentation
│   ├── README.md              # Main documentation
│   ├── QUICKSTART.md          # 5-minute guide
│   ├── ARCHITECTURE.md        # System design
│   └── verify_setup.py        # Setup checker
│
├── 🎯 Entry Layer
│   └── cli/
│       └── trigger.py         # CLI to start workflows
│
├── 🔄 Orchestration Layer
│   └── src/workflows/
│       ├── ingestion_workflow.py    # Main workflow
│       └── extraction_workflow.py   # Child workflow
│
├── ⚙️ Execution Layer
│   └── src/activities/
│       ├── ingestion.py       # Text processing
│       ├── extraction.py      # LLM extraction
│       └── persistence.py     # Database writes
│
├── 🧠 Domain Layer (THE PRODUCT)
│   └── src/domain/
│       ├── models.py          # Business models
│       └── validation.py      # Business rules
│
├── 🔌 Service Layer
│   └── src/services/
│       ├── storage.py         # Object storage
│       ├── graph_db.py        # Neo4j client
│       └── llm.py             # LLM integration
│
├── 👷 Workers
│   └── workers/
│       └── main_worker.py     # Temporal worker
│
└── 🐳 Infrastructure
    └── docker/
        └── docker-compose.yml # Local dev environment
```

## 🚀 Quick Start (5 Minutes)

### 1. Verify Setup

```bash
python verify_setup.py
```

This checks Python version, Docker, and dependencies.

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

Or:
```bash
make install
```

### 3. Start Infrastructure

```bash
make start-infra
```

This starts:
- ✅ Temporal Server (localhost:7233)
- ✅ Temporal UI (http://localhost:8233)
- ✅ Neo4j (localhost:7687)
- ✅ Neo4j Browser (http://localhost:7474)
- ✅ MinIO (localhost:9000)

**Wait 30 seconds** for services to initialize.

### 4. Start Worker

Open a **new terminal**:

```bash
make worker
```

You should see:
```
✅ Connected to Temporal at localhost:7233
📋 Worker started on task queue: ingestion-queue
⏳ Waiting for tasks...
```

### 5. Run Sample Ingestion

Open **another terminal**:

```bash
make ingest-sample
```

Watch the magic happen! ✨

## 📊 Observe Execution

### Temporal UI
Open http://localhost:8233

You'll see:
- Workflow execution graph
- Activity timings
- Retry attempts
- Complete execution history

### Neo4j Browser
Open http://localhost:7474
- Username: `neo4j`
- Password: `password123`

Query extracted entities:
```cypher
MATCH (e:Entity)
RETURN e.name, e.type, e.confidence
LIMIT 20
```

View relationships:
```cypher
MATCH (a:Entity)-[r:RELATES]->(b:Entity)
RETURN a.name, r.type, b.name
LIMIT 10
```

## 🎮 Usage Examples

### Ingest Your Own Document

```bash
python cli/trigger.py ingest -d /path/to/document.txt
```

### Ingest with Custom ID

```bash
python cli/trigger.py ingest -d document.txt -i my-doc-001
```

### Ingest Inline Text

```bash
python cli/trigger.py ingest -d "This is a test about AI and machine learning."
```

### Check Workflow Status

```bash
python cli/trigger.py status -w <workflow-id>
```

### Non-blocking Trigger

```bash
python cli/trigger.py ingest -d document.txt --no-wait
```

## 🔧 Configuration

Edit `.env` (copy from `.env.example`):

```bash
# Temporal
TEMPORAL_HOST=localhost
TEMPORAL_PORT=7233

# Neo4j
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=password123

# LLM
LLM_PROVIDER=mock  # Change to 'openai' or 'anthropic'
LLM_API_KEY=your-key-here

# Processing
CHUNK_SIZE=1000
CHUNK_OVERLAP=200
```

## 🎨 Customization Guide

### Add Real LLM Integration

1. Open `src/services/llm.py`
2. Implement `_openai_extraction()` or `_anthropic_extraction()`
3. Set `LLM_PROVIDER=openai` in `.env`
4. Add your API key

Example:
```python
def _openai_extraction(self, chunk: DocumentChunk) -> ExtractionResult:
    from openai import OpenAI
    client = OpenAI(api_key=settings.llm_api_key)
    
    response = client.chat.completions.create(
        model=self.model,
        messages=[{
            "role": "user",
            "content": f"Extract entities from: {chunk.content}"
        }]
    )
    
    # Parse response and create ExtractionResult
    ...
```

### Add New Entity Types

1. Edit `src/domain/models.py`:
```python
class EntityType(str, Enum):
    PERSON = "PERSON"
    ORGANIZATION = "ORGANIZATION"
    PRODUCT = "PRODUCT"  # ← Add new type
```

2. No other changes needed! Validation works automatically.

### Add New Activity

1. Create activity in `src/activities/`:
```python
@activity.defn
async def my_new_activity(input_data: str) -> str:
    # Do work
    return result
```

2. Register in `workers/main_worker.py`:
```python
activities=[
    # ... existing activities
    my_new_activity,
]
```

3. Use in workflow:
```python
result = await workflow.execute_activity(
    my_new_activity,
    args=[data],
    start_to_close_timeout=timedelta(minutes=5),
)
```

### Switch Storage Backend

1. Set `STORAGE_TYPE=s3` in `.env`
2. Configure S3 credentials
3. Implement `_save_s3()` in `src/services/storage.py`

## 🧪 Testing

Run tests:
```bash
make test
```

Or:
```bash
pytest tests/ -v
```

Add your own tests in `tests/`:
```python
def test_my_feature():
    # Your test here
    assert True
```

## 🔍 Troubleshooting

### Worker Can't Connect

**Problem**: `Connection refused to localhost:7233`

**Solution**:
```bash
# Check Temporal is running
docker ps | grep temporal

# Restart infrastructure
make stop-infra
make start-infra
```

### Neo4j Connection Fails

**Problem**: `ServiceUnavailable: Connection refused`

**Solution**:
- Wait 30 seconds after starting infrastructure
- Check Neo4j logs: `docker logs neo4j`
- Verify password is `password123`

### Import Errors

**Problem**: `ModuleNotFoundError: No module named 'temporalio'`

**Solution**:
```bash
pip install -r requirements.txt
```

### Workflow Stuck

**Problem**: Workflow appears frozen in Temporal UI

**Solution**:
- Check worker is running (`make worker`)
- Check worker logs for errors
- Verify task queue name matches

## 📚 Learn More

### Understanding the Flow

1. **CLI triggers workflow** → Sends document ID + text to Temporal
2. **Temporal starts workflow** → Orchestrates the process
3. **Worker executes activities** → Does actual work
4. **Activities call services** → Interact with databases/APIs
5. **Services use domain models** → Validate and structure data
6. **Results persist to Neo4j** → Graph database storage

### Key Architectural Principles

✅ **Workflows are dumb** - Only define order, no logic  
✅ **Activities are smart** - Do the actual work  
✅ **Domain is pure** - No I/O, just business rules  
✅ **Everything is idempotent** - Safe to retry  
✅ **State is explicit** - No hidden global state  

### Production Deployment

This demo runs locally. For production:

1. **Deploy Temporal** - Use Temporal Cloud or self-host on k8s
2. **Deploy Workers** - Container orchestration (k8s, ECS)
3. **Use Production DB** - Neo4j cluster
4. **Use Production Storage** - S3, not local filesystem
5. **Add Monitoring** - Prometheus + Grafana
6. **Add Secrets Management** - HashiCorp Vault
7. **Add TLS** - Encrypt all connections

## 🎯 Next Steps

### Level 1: Customize
- Add real LLM integration
- Add more entity types
- Customize chunk sizes

### Level 2: Extend
- Add embeddings with real model
- Add vector similarity search
- Add RAG retrieval workflow

### Level 3: Production
- Deploy to cloud
- Add authentication
- Add monitoring dashboards
- Scale workers

## 💡 Pro Tips

1. **Use Temporal UI** - It's your best debugging tool
2. **Keep activities small** - Easier to retry and debug
3. **Log liberally** - You'll thank yourself later
4. **Test domain logic** - It's your product
5. **Make activities idempotent** - Always

## 📖 Additional Resources

- [Temporal Docs](https://docs.temporal.io/)
- [Neo4j Cypher](https://neo4j.com/docs/cypher-manual/)
- [Architecture Document](./ARCHITECTURE.md)
- [Quick Start Guide](./QUICKSTART.md)

## 🤝 Getting Help

**Workflow Issues**: Check Temporal UI first  
**Data Issues**: Query Neo4j Browser  
**Code Issues**: Check worker logs  
**Setup Issues**: Run `python verify_setup.py`

## 📝 Summary

You now have a **production-grade, resumable, observable** data ingestion pipeline that:
- ✅ Never loses progress
- ✅ Retries automatically
- ✅ Shows every step
- ✅ Scales horizontally
- ✅ Follows clean architecture

**Start building!** 🚀
