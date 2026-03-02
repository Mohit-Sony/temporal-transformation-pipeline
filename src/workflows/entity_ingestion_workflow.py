"""
Orchestration Layer: Entity Ingestion Workflow

Workflow for ingesting Wikipedia entities into multi-database system.
Currently implements Step 1 only (JSON parsing & PostgreSQL storage).
"""

import logging
from datetime import timedelta
from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from src.activities.entity_ingestion import parse_wikipedia_entity

logger = logging.getLogger(__name__)


@workflow.defn
class EntityIngestionWorkflow:
    """
    Wikipedia Entity Ingestion Workflow - Step 1 Only

    Current implementation:
    - Step 1: Parse JSON and save to PostgreSQL

    Future steps (to be added):
    - Step 2: Extract metadata
    - Step 3: Chunk text
    - Step 4: Generate embeddings → Qdrant
    - Step 5: Extract graph entities
    - Step 6: Create relationships → Neo4j
    - Step 7: Cross-database linking
    - Step 8: Validation & audit
    """

    @workflow.run
    async def run(self, file_path: str) -> dict:
        """
        Execute entity ingestion workflow (Step 1 only for now).

        Args:
            file_path: Path to Wikipedia entity JSON file

        Returns:
            Dictionary with ingestion results:
            - entity_id: Generated entity ID
            - qid: Wikidata QID
            - title: Entity title
            - status: Current status
            - steps_completed: List of completed steps
        """
        workflow_id = workflow.info().workflow_id
        started_at = workflow.now()

        logger.info(f"Starting entity ingestion workflow for file: {file_path}")

        # Define retry policy for activities
        retry_policy = RetryPolicy(
            initial_interval=timedelta(seconds=1),
            maximum_interval=timedelta(seconds=30),
            maximum_attempts=3,
            backoff_coefficient=2.0,
        )

        try:
            # ========== Step 1: Parse JSON & Save to PostgreSQL ==========
            step1_result = await workflow.execute_activity(
                parse_wikipedia_entity,
                args=[file_path],
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=retry_policy,
            )

            logger.info(
                f"Step 1 completed: Parsed entity {step1_result['qid']} "
                f"(ID: {step1_result['entity_id']})"
            )

            # Prepare final result
            result = {
                "workflow_id": workflow_id,
                "entity_id": step1_result["entity_id"],
                "qid": step1_result["qid"],
                "title": step1_result["title"],
                "entity_type": step1_result["entity_type"],
                "status": "STEP_1_COMPLETED",
                "steps_completed": ["parse_and_store"],
                "step_results": {"step_1": step1_result},
                "started_at": started_at.isoformat(),
                "completed_at": workflow.now().isoformat(),
                "errors": [],
            }

            logger.info(
                f"Entity ingestion workflow completed for {step1_result['qid']}"
            )

            return result

        except Exception as e:
            logger.error(f"Entity ingestion workflow failed: {e}")

            return {
                "workflow_id": workflow_id,
                "entity_id": None,
                "qid": None,
                "title": None,
                "entity_type": None,
                "status": "FAILED",
                "steps_completed": [],
                "step_results": {},
                "started_at": started_at.isoformat(),
                "completed_at": workflow.now().isoformat(),
                "errors": [str(e)],
            }


# ============================================================================
# Future: Multi-Step Workflow (when Step 2-8 are implemented)
# ============================================================================

# @workflow.defn
# class FullEntityIngestionWorkflow:
#     """Complete 8-step entity ingestion workflow"""
#
#     @workflow.run
#     async def run(self, file_path: str) -> dict:
#         # Step 1: Parse & Store
#         step1 = await workflow.execute_activity(parse_wikipedia_entity, ...)
#
#         # Step 2: Extract Metadata
#         step2 = await workflow.execute_activity(extract_entity_metadata, ...)
#
#         # Step 3: Chunk Text
#         step3 = await workflow.execute_activity(chunk_entity_text, ...)
#
#         # Step 4: Generate Embeddings → Qdrant
#         step4 = await workflow.execute_activity(generate_and_store_embeddings, ...)
#
#         # Step 5: Extract Graph Entities
#         step5 = await workflow.execute_activity(extract_graph_entities, ...)
#
#         # Step 6: Create Relationships → Neo4j
#         step6 = await workflow.execute_activity(create_entity_relationships, ...)
#
#         # Step 7: Cross-DB Linking
#         step7 = await workflow.execute_activity(link_entity_across_dbs, ...)
#
#         # Step 8: Validation
#         step8 = await workflow.execute_activity(validate_entity_ingestion, ...)
#
#         return aggregated_result
