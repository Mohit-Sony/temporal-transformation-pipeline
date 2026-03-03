"""
Temporal Worker

Registers and runs all workflows and activities.
"""

import asyncio
import logging
from temporalio.client import Client
from temporalio.worker import Worker

from src.config.settings import settings

# Import workflows
from src.workflows.ingestion_workflow import FullIngestionWorkflow
from src.workflows.extraction_workflow import ExtractionWorkflow
from src.workflows.entity_ingestion_workflow import EntityIngestionWorkflow
from src.workflows.human_data_ingestion_workflow import HumanDataIngestionWorkflow

# Import activities
from src.activities.ingestion import (
    normalize_text,
    chunk_document,
    load_chunk
)
from src.activities.extraction import (
    extract_entities,
    validate_extraction
)
from src.activities.persistence import (
    persist_to_graph,
    generate_embeddings
)
from src.activities.entity_ingestion import (
    parse_wikipedia_entity
)
from src.activities.human_data_extraction import (
    extract_person_specific_data
)

# Configure logging
logging.basicConfig(
    level=getattr(logging, settings.log_level),
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


async def main():
    """
    Start the Temporal worker.
    """
    # Connect to Temporal server
    client = await Client.connect(
        f"{settings.temporal_host}:{settings.temporal_port}",
        namespace=settings.temporal_namespace,
    )
    
    logger.info(
        f"Connected to Temporal at {settings.temporal_host}:{settings.temporal_port}"
    )
    
    # Create worker
    worker = Worker(
        client,
        task_queue=settings.temporal_task_queue,
        workflows=[
            FullIngestionWorkflow,
            ExtractionWorkflow,
            EntityIngestionWorkflow,
            HumanDataIngestionWorkflow,
        ],
        activities=[
            # Ingestion activities
            normalize_text,
            chunk_document,
            load_chunk,
            # Extraction activities
            extract_entities,
            validate_extraction,
            # Persistence activities
            persist_to_graph,
            generate_embeddings,
            # Entity ingestion activities
            parse_wikipedia_entity,
            # Human data extraction activities
            extract_person_specific_data,
        ],
        max_concurrent_activities=settings.worker_max_concurrent_activities,
        max_concurrent_workflow_tasks=settings.worker_max_concurrent_workflows,
    )
    
    logger.info(f"Worker started on task queue: {settings.temporal_task_queue}")
    logger.info(f"Max concurrent activities: {settings.worker_max_concurrent_activities}")
    logger.info(f"Max concurrent workflows: {settings.worker_max_concurrent_workflows}")
    logger.info("Waiting for tasks...")
    
    # Run worker
    await worker.run()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Worker stopped by user")
    except Exception as e:
        logger.error(f"Worker error: {e}")
        raise
