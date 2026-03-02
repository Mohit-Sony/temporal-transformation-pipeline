"""
Orchestration Layer: Ingestion Workflow

Main workflow for full document ingestion.
Pure orchestration - no business logic or I/O.
"""

import logging
from datetime import timedelta
from typing import List

from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from src.domain.models import IngestionResult, IngestionStatus
    from src.activities.ingestion import (
        normalize_text,
        chunk_document,
        load_chunk
    )
    from src.workflows.extraction_workflow import ExtractionWorkflow

logger = logging.getLogger(__name__)


@workflow.defn
class FullIngestionWorkflow:
    """
    Complete document ingestion workflow.
    
    Steps:
    1. Normalize text
    2. Chunk document
    3. Extract entities from each chunk (child workflow)
    4. Return aggregated results
    """
    
    @workflow.run
    async def run(self, document_id: str, raw_text: str) -> IngestionResult:
        """
        Execute full ingestion pipeline.
        
        Args:
            document_id: Unique document identifier
            raw_text: Raw document text
            
        Returns:
            IngestionResult with statistics and status
        """
        workflow_id = workflow.info().workflow_id
        started_at = workflow.now()
        
        logger.info(f"Starting ingestion workflow for document {document_id}")
        
        # Define retry policy for activities
        retry_policy = RetryPolicy(
            initial_interval=timedelta(seconds=1),
            maximum_interval=timedelta(seconds=30),
            maximum_attempts=3,
            backoff_coefficient=2.0,
        )
        
        try:
            # Step 1: Normalize text
            normalized_uri = await workflow.execute_activity(
                normalize_text,
                args=[document_id, raw_text],
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=retry_policy,
            )
            
            # Step 2: Chunk document
            chunk_uris = await workflow.execute_activity(
                chunk_document,
                args=[document_id, normalized_uri],
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=retry_policy,
            )
            
            logger.info(f"Created {len(chunk_uris)} chunks for document {document_id}")
            
            # Step 3: Process each chunk via child workflows
            total_entities = 0
            total_relations = 0
            errors = []
            
            for chunk_uri in chunk_uris:
                # Load chunk
                chunk = await workflow.execute_activity(
                    load_chunk,
                    args=[chunk_uri],
                    start_to_close_timeout=timedelta(minutes=2),
                    retry_policy=retry_policy,
                )
                
                # Execute extraction workflow for this chunk
                try:
                    extraction_result = await workflow.execute_child_workflow(
                        ExtractionWorkflow.run,
                        args=[chunk],
                        id=f"{workflow_id}_extraction_{chunk.id}",
                        task_queue=workflow.info().task_queue,
                    )
                    
                    total_entities += extraction_result["entities_created"]
                    total_relations += extraction_result["relations_created"]
                    
                    if extraction_result.get("errors"):
                        errors.extend(extraction_result["errors"])
                        
                except Exception as e:
                    error_msg = f"Failed to process chunk {chunk.id}: {str(e)}"
                    logger.error(error_msg)
                    errors.append(error_msg)
            
            # Determine final status
            if errors:
                status = IngestionStatus.COMPLETED if total_entities > 0 else IngestionStatus.FAILED
            else:
                status = IngestionStatus.COMPLETED
            
            result = IngestionResult(
                document_id=document_id,
                status=status,
                chunks_processed=len(chunk_uris),
                entities_extracted=total_entities,
                relations_extracted=total_relations,
                errors=errors,
                started_at=started_at,
                completed_at=workflow.now(),
                workflow_id=workflow_id
            )
            
            logger.info(
                f"Ingestion workflow completed for document {document_id}: "
                f"{total_entities} entities, {total_relations} relations"
            )
            
            return result
            
        except Exception as e:
            logger.error(f"Ingestion workflow failed for document {document_id}: {e}")
            
            return IngestionResult(
                document_id=document_id,
                status=IngestionStatus.FAILED,
                chunks_processed=0,
                entities_extracted=0,
                relations_extracted=0,
                errors=[str(e)],
                started_at=started_at,
                completed_at=workflow.now(),
                workflow_id=workflow_id
            )
