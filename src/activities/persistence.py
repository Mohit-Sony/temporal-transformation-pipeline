"""
Execution Layer: Persistence Activities

Activities for persisting validated data to Neo4j.
"""

import logging
from temporalio import activity

from src.domain.models import ValidationResult
from src.services.graph_db import graph_db
from src.services.storage import storage

logger = logging.getLogger(__name__)


@activity.defn
async def persist_to_graph(validation_uri: str) -> dict:
    """
    Persist validated entities and relations to Neo4j.
    
    Returns:
        Statistics about what was persisted
    """
    logger.info(f"Persisting to graph from {validation_uri}")
    
    # Load validation result
    validation_data = storage.load_artifact(validation_uri)
    validation = ValidationResult(**validation_data)
    
    if not validation.is_valid:
        logger.error("Cannot persist invalid extraction")
        return {
            "success": False,
            "entities_created": 0,
            "relations_created": 0,
            "errors": validation.errors
        }
    
    # Ensure connection
    try:
        if not graph_db.driver:
            graph_db.connect()
    except Exception as e:
        logger.error(f"Failed to connect to Neo4j: {e}")
        return {
            "success": False,
            "entities_created": 0,
            "relations_created": 0,
            "errors": [str(e)]
        }
    
    # Persist entities
    entities_created = graph_db.batch_create_entities(
        validation.validated_entities
    )
    
    # Persist relations
    relations_created = graph_db.batch_create_relations(
        validation.validated_relations
    )
    
    logger.info(
        f"Persisted {entities_created} entities, "
        f"{relations_created} relations to Neo4j"
    )
    
    return {
        "success": True,
        "entities_created": entities_created,
        "relations_created": relations_created,
        "errors": []
    }


@activity.defn
async def generate_embeddings(validation_uri: str) -> str:
    """
    Generate embeddings for entities.
    
    TODO: Implement actual embedding generation
    
    Returns:
        URI to embeddings artifact
    """
    logger.info(f"Generating embeddings from {validation_uri}")
    
    # Load validation result
    validation_data = storage.load_artifact(validation_uri)
    validation = ValidationResult(**validation_data)
    
    # Mock embeddings for now
    embeddings = {}
    for entity in validation.validated_entities:
        # In production, call embedding model here
        embeddings[entity.id] = [0.1, 0.2, 0.3]  # Mock 3D embedding
    
    # Extract document_id (validation URIs contain chunk_id)
    # This is a simplification; in production, track this properly
    document_id = "unknown"
    
    # Save embeddings
    uri = storage.save_artifact(
        artifact_type="embeddings",
        document_id=document_id,
        content=embeddings,
        filename="embeddings.json"
    )
    
    logger.info(f"Generated embeddings for {len(embeddings)} entities")
    return uri
