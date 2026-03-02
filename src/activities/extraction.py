"""
Execution Layer: Extraction Activities

LLM-based entity extraction activities.
"""

import logging
from temporalio import activity

from src.domain.models import DocumentChunk, ExtractionResult, ValidationResult
from src.domain.validation import DomainValidator, EntityDeduplicator
from src.services.llm import llm_service
from src.services.storage import storage

logger = logging.getLogger(__name__)


@activity.defn
async def extract_entities(chunk: DocumentChunk) -> str:
    """
    Extract entities from a chunk using LLM.
    
    Returns:
        URI to extraction result artifact
    """
    logger.info(f"Extracting entities from chunk {chunk.id}")
    
    # Call LLM service
    result = llm_service.extract_entities(chunk)
    
    # Save extraction result
    uri = storage.save_artifact(
        artifact_type="extraction",
        document_id=chunk.document_id,
        content=result,
        filename=f"{chunk.id}_extraction.json"
    )
    
    logger.info(
        f"Extracted {len(result.entities)} entities, "
        f"{len(result.relations)} relations from chunk {chunk.id}"
    )
    
    return uri


@activity.defn
async def validate_extraction(extraction_uri: str) -> str:
    """
    Validate extraction result against domain rules.
    
    Returns:
        URI to validation result artifact
    """
    logger.info(f"Validating extraction from {extraction_uri}")
    
    # Load extraction
    extraction_data = storage.load_artifact(extraction_uri)
    extraction = ExtractionResult(**extraction_data)
    
    # Validate
    validation = DomainValidator.validate_extraction(extraction)
    
    # Deduplicate entities if valid
    if validation.is_valid:
        validation.validated_entities = EntityDeduplicator.deduplicate(
            validation.validated_entities
        )
    
    # Extract document_id from chunk_id (format: doc_id_chunk_N)
    document_id = extraction.chunk_id.rsplit('_chunk_', 1)[0]
    
    # Save validation result
    uri = storage.save_artifact(
        artifact_type="validation",
        document_id=document_id,
        content=validation,
        filename=f"{extraction.chunk_id}_validation.json"
    )
    
    if validation.is_valid:
        logger.info(
            f"Validation passed: {len(validation.validated_entities)} entities, "
            f"{len(validation.validated_relations)} relations"
        )
    else:
        logger.warning(
            f"Validation failed with {len(validation.errors)} errors: "
            f"{validation.errors}"
        )
    
    return uri
