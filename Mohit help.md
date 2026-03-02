# Application startup 


  # 1. Navigate to project directory
  cd "/Users/mohitsoni/Downloads/temporal based pipeline"

  # 2. Activate virtual environment
  source venv/bin/activate

  # 3. Set PYTHONPATH (important!)
  export PYTHONPATH="/Users/mohitsoni/Downloads/temporal based pipeline"

  # 4. Start Temporal worker (in background)
  python workers/main_worker.py &

  # 5. Wait a few seconds for worker to start
  sleep 3

  # 6. Ingest a single entity
  python cli/trigger.py ingest-entity -f wikipedia_data/human/Q42666530.json

  # 7. Check PostgreSQL database
  docker exec app-postgresql psql -U appuser -d appdb -c "SELECT id, qid, title, entity_type, ingestion_status FROM 
  raw_entities;"

  # 8. To ingest all entities in a folder (optional)
  # for file in wikipedia_data/human/*.json; do
  #   python cli/trigger.py ingest-entity -f "$file"
  #   sleep 2
  # done

  # 9. Stop worker when done (find process and kill it)
  pkill -f "python workers/main_worker.py"

  One-liner to run everything:
  cd "/Users/mohitsoni/Downloads/temporal based pipeline" && source venv/bin/activate && export
  PYTHONPATH="/Users/mohitsoni/Downloads/temporal based pipeline" && python workers/main_worker.py & sleep 3 && python
  cli/trigger.py ingest-entity -f wikipedia_data/human/Q42666530.json

  To view Temporal UI:
  http://localhost:8080

  To query PostgreSQL:
  docker exec -it app-postgresql psql -U appuser -d appdb