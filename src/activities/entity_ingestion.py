"""
Execution Layer: Entity Ingestion Activities

Activities for ingesting Wikipedia entities into multi-database system.
Step 1: JSON Parsing & Validation → PostgreSQL storage
"""

import json
import logging
import hashlib
from pathlib import Path
from temporalio import activity

from src.domain.models import ParsedEntity
from src.services.postgres import postgres_service

logger = logging.getLogger(__name__)


@activity.defn
async def parse_wikipedia_entity(file_path: str) -> dict:
    """
    Step 1: Parse Wikipedia entity JSON file and save to PostgreSQL.

    This activity:
    1. Reads the JSON file
    2. Validates against ParsedEntity schema
    3. Generates a unique entity ID
    4. Saves raw entity to PostgreSQL raw_entities table

    Args:
        file_path: Path to Wikipedia entity JSON file

    Returns:
        Dictionary with:
        - entity_id: Generated entity ID
        - qid: Wikidata QID
        - title: Entity title
        - status: "PARSED"
        - postgres_id: Database record ID
    """
    logger.info(f"Parsing Wikipedia entity from: {file_path}")

    try:
        # Read JSON file
        with open(file_path, "r", encoding="utf-8") as f:
            raw_data = json.load(f)

        # Validate and parse into domain model
        parsed_entity = ParsedEntity(**raw_data)

        # Generate unique entity ID (hash of QID)
        entity_id = generate_entity_id(parsed_entity.qid)

        # Ensure PostgreSQL connection
        if not postgres_service.engine:
            postgres_service.connect()
            postgres_service.create_tables()

        # Save to PostgreSQL
        db_entity = postgres_service.save_raw_entity(
            parsed_entity=parsed_entity,
            entity_id=entity_id,
            source_file_path=file_path,
        )

        logger.info(
            f"Successfully parsed and saved entity: {parsed_entity.qid} "
            f"(Title: {parsed_entity.title})"
        )

        return {
            "entity_id": db_entity.id,
            "qid": db_entity.qid,
            "title": db_entity.title,
            "entity_type": db_entity.entity_type,
            "status": "PARSED",
            "postgres_id": db_entity.id,
            "page_id": db_entity.page_id,
            "internal_links_count": len(parsed_entity.internal_links),
        }

    except FileNotFoundError as e:
        logger.error(f"File not found: {file_path}")
        raise ValueError(f"Wikipedia entity file not found: {file_path}") from e

    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in file {file_path}: {e}")
        raise ValueError(f"Invalid JSON format in file: {file_path}") from e

    except Exception as e:
        logger.error(f"Error parsing Wikipedia entity: {e}", exc_info=True)
        postgres_service.update_entity_status(entity_id, "PARSE_FAILED")
        raise


def generate_entity_id(qid: str) -> str:
    """
    Generate a unique entity ID from Wikidata QID.

    Uses SHA-256 hash of QID to ensure uniqueness and consistency.

    Args:
        qid: Wikidata QID (e.g., "Q42666530")

    Returns:
        Hex string entity ID (first 16 chars of hash)
    """
    hash_obj = hashlib.sha256(qid.encode("utf-8"))
    return f"entity_{hash_obj.hexdigest()[:16]}"


# ============================================================================
# Future activities (Step 2-8) will be added here
# ============================================================================

# @activity.defn
# async def extract_entity_metadata(entity_id: str) -> dict:
#     """Step 2: Extract structured metadata from parsed entity"""
#     pass

# @activity.defn
# async def chunk_entity_text(entity_id: str) -> dict:
#     """Step 3: Chunk entity text for embedding generation"""
#     pass

# @activity.defn
# async def generate_and_store_embeddings(entity_id: str, chunks: List) -> dict:
#     """Step 4: Generate embeddings and store in Qdrant"""
#     pass

# @activity.defn
# async def extract_graph_entities(entity_id: str) -> dict:
#     """Step 5: Extract entity nodes for Neo4j graph"""
#     pass

# @activity.defn
# async def create_entity_relationships(entity_id: str) -> dict:
#     """Step 6: Create relationships in Neo4j"""
#     pass

# @activity.defn
# async def link_entity_across_dbs(entity_id: str) -> dict:
#     """Step 7: Link entity across PostgreSQL, Qdrant, and Neo4j"""
#     pass

# @activity.defn
# async def validate_entity_ingestion(entity_id: str) -> dict:
#     """Step 8: Validate complete entity ingestion"""
#     pass
