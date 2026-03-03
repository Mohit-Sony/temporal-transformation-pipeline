"""
Orchestration Layer: Human Data Ingestion Workflow

Workflow for ingesting human/person entities into the multi-database system.
Extends the base entity ingestion workflow with person-specific data extraction.
"""

import logging
from datetime import timedelta
from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from src.activities.entity_ingestion import parse_wikipedia_entity
    from src.activities.human_data_extraction import extract_person_specific_data

logger = logging.getLogger(__name__)


@workflow.defn
class HumanDataIngestionWorkflow:
    """
    Human/Person Entity Ingestion Workflow

    This workflow processes person entities through multiple stages:
    - Step 1: Parse JSON and save to PostgreSQL raw_entities table
    - Step 2: Extract person-specific data and save to persons table

    Future steps (to be added):
    - Step 3: Extract role-specific data (rulers, scholars, warriors, etc.)
    - Step 4: Extract relationships and family tree
    - Step 5: Generate embeddings → Qdrant
    - Step 6: Extract biographical events → Neo4j
    - Step 7: Cross-database linking
    - Step 8: Validation & audit
    """

    @workflow.run
    async def run(self, file_path: str) -> dict:
        """
        Execute human data ingestion workflow.

        Args:
            file_path: Path to Wikipedia person entity JSON file

        Returns:
            Dictionary with ingestion results:
            - entity_id: Generated entity ID
            - qid: Wikidata QID
            - title: Person name
            - entity_type: "PERSON"
            - person_type: Person classification (RULER, SCHOLAR, etc.)
            - status: Current status
            - steps_completed: List of completed steps
        """
        workflow_id = workflow.info().workflow_id
        started_at = workflow.now()

        logger.info(f"Starting human data ingestion workflow for file: {file_path}")

        # Define retry policy for activities
        retry_policy = RetryPolicy(
            initial_interval=timedelta(seconds=1),
            maximum_interval=timedelta(seconds=30),
            maximum_attempts=3,
            backoff_coefficient=2.0,
        )

        try:
            # ========== Step 1: Parse JSON & Save to PostgreSQL (raw_entities) ==========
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

            # ========== Step 2: Extract Person-Specific Data (persons table) ==========
            step2_result = await workflow.execute_activity(
                extract_person_specific_data,
                args=[step1_result['entity_id'], file_path],
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=retry_policy,
            )

            logger.info(
                f"Step 2 completed: Extracted person data for {step1_result['qid']} "
                f"(Type: {step2_result.get('person_type', 'UNKNOWN')})"
            )

            # Prepare final result
            result = {
                "workflow_id": workflow_id,
                "entity_id": step1_result["entity_id"],
                "qid": step1_result["qid"],
                "title": step1_result["title"],
                "entity_type": step1_result["entity_type"],
                "person_type": step2_result.get("person_type"),
                "gender": step2_result.get("gender"),
                "era": step2_result.get("era"),
                "status": "PERSON_DATA_EXTRACTED",
                "steps_completed": ["parse_and_store", "extract_person_data"],
                "step_results": {
                    "step_1": step1_result,
                    "step_2": step2_result
                },
                "started_at": started_at.isoformat(),
                "completed_at": workflow.now().isoformat(),
                "errors": [],
            }

            logger.info(
                f"Human data ingestion workflow completed for {step1_result['qid']}"
            )

            return result

        except Exception as e:
            logger.error(f"Human data ingestion workflow failed: {e}")

            return {
                "workflow_id": workflow_id,
                "entity_id": None,
                "qid": None,
                "title": None,
                "entity_type": "PERSON",
                "person_type": None,
                "status": "FAILED",
                "steps_completed": [],
                "step_results": {},
                "started_at": started_at.isoformat(),
                "completed_at": workflow.now().isoformat(),
                "errors": [str(e)],
            }


# ============================================================================
# Future: Multi-Step Human Workflow (when Step 3-8 are implemented)
# ============================================================================

# @workflow.defn
# class FullHumanDataIngestionWorkflow:
#     """Complete multi-step human data ingestion workflow"""
#
#     @workflow.run
#     async def run(self, file_path: str) -> dict:
#         # Step 1: Parse & Store (raw_entities)
#         step1 = await workflow.execute_activity(parse_wikipedia_entity, ...)
#
#         # Step 2: Extract Person Data (persons table)
#         step2 = await workflow.execute_activity(extract_person_specific_data, ...)
#
#         # Step 3: Extract Role-Specific Data (rulers/scholars/warriors tables)
#         step3 = await workflow.execute_activity(extract_role_specific_data, ...)
#
#         # Step 4: Extract Relationships & Family Tree
#         step4 = await workflow.execute_activity(extract_person_relationships, ...)
#
#         # Step 5: Generate Embeddings → Qdrant
#         step5 = await workflow.execute_activity(generate_person_embeddings, ...)
#
#         # Step 6: Extract Biographical Events → Neo4j
#         step6 = await workflow.execute_activity(extract_biographical_events, ...)
#
#         # Step 7: Cross-DB Linking
#         step7 = await workflow.execute_activity(link_person_across_dbs, ...)
#
#         # Step 8: Validation
#         step8 = await workflow.execute_activity(validate_person_ingestion, ...)
#
#         return aggregated_result
