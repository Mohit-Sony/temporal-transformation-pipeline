"""
Orchestration Layer: Extraction Workflow

Child workflow for processing a single chunk.
"""

import logging
from datetime import timedelta
from typing import Dict

from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from src.domain.models import DocumentChunk
    from src.activities.extraction import (
        extract_entities,
        validate_extraction
    )
    from src.activities.persistence import (
        persist_to_graph,
        generate_embeddings
    )

logger = logging.getLogger(__name__)


@workflow.defn
class ExtractionWorkflow:
    """
    Extract, validate, and persist entities from a single chunk.
    
    Steps:
    1. Extract entities via LLM
    2. Validate extraction
    3. Persist to Neo4j
    4. Generate embeddings
    """
    
    @workflow.run
    async def run(self, chunk: DocumentChunk) -> Dict:
        """
        Process a single chunk.
        
        Args:
            chunk: DocumentChunk to process
            
        Returns:
            Dictionary with statistics
        """
        logger.info(f"Starting extraction workflow for chunk {chunk.id}")
        
        retry_policy = RetryPolicy(
            initial_interval=timedelta(seconds=1),
            maximum_interval=timedelta(seconds=30),
            maximum_attempts=3,
            backoff_coefficient=2.0,
        )
        
        try:
            # Step 1: Extract entities
            extraction_uri = await workflow.execute_activity(
                extract_entities,
                args=[chunk],
                start_to_close_timeout=timedelta(minutes=10),  # LLM can be slow
                retry_policy=retry_policy,
            )
            
            # Step 2: Validate
            validation_uri = await workflow.execute_activity(
                validate_extraction,
                args=[extraction_uri],
                start_to_close_timeout=timedelta(minutes=2),
                retry_policy=retry_policy,
            )
            
            # Step 3: Persist to graph
            persist_result = await workflow.execute_activity(
                persist_to_graph,
                args=[validation_uri],
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=retry_policy,
            )
            
            # Step 4: Generate embeddings (optional, can fail without breaking pipeline)
            try:
                embeddings_uri = await workflow.execute_activity(
                    generate_embeddings,
                    args=[validation_uri],
                    start_to_close_timeout=timedelta(minutes=5),
                    retry_policy=RetryPolicy(maximum_attempts=1),  # Don't retry embeddings
                )
                logger.info(f"Generated embeddings: {embeddings_uri}")
            except Exception as e:
                logger.warning(f"Embeddings generation failed (non-critical): {e}")
            
            logger.info(f"Extraction workflow completed for chunk {chunk.id}")
            
            return {
                "chunk_id": chunk.id,
                "entities_created": persist_result["entities_created"],
                "relations_created": persist_result["relations_created"],
                "errors": persist_result.get("errors", [])
            }
            
        except Exception as e:
            logger.error(f"Extraction workflow failed for chunk {chunk.id}: {e}")
            return {
                "chunk_id": chunk.id,
                "entities_created": 0,
                "relations_created": 0,
                "errors": [str(e)]
            }
