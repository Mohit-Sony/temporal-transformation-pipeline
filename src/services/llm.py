"""
Service Layer: LLM Integration

Handles entity extraction via LLMs.
Includes mock implementation for testing.
"""

import random
import logging
from typing import List
from uuid import uuid4

from src.domain.models import (
    Entity, 
    Relation, 
    ExtractionResult,
    EntityType,
    RelationType,
    DocumentChunk
)
from src.config.settings import settings

logger = logging.getLogger(__name__)


class LLMService:
    """
    LLM service for entity extraction.
    
    Supports:
    - Mock (for testing)
    - OpenAI
    - Anthropic
    """
    
    def __init__(self):
        self.provider = settings.llm_provider
        self.model = settings.llm_model
    
    def extract_entities(self, chunk: DocumentChunk) -> ExtractionResult:
        """
        Extract entities and relations from a document chunk.
        
        Returns:
            ExtractionResult with entities and relations
        """
        if self.provider == "mock":
            return self._mock_extraction(chunk)
        elif self.provider == "openai":
            return self._openai_extraction(chunk)
        elif self.provider == "anthropic":
            return self._anthropic_extraction(chunk)
        else:
            raise ValueError(f"Unknown LLM provider: {self.provider}")
    
    def _mock_extraction(self, chunk: DocumentChunk) -> ExtractionResult:
        """
        Mock extraction for testing.
        Generates synthetic entities based on text content.
        """
        logger.info(f"Mock extracting entities from chunk {chunk.id}")
        
        # Simple keyword-based extraction
        entities = []
        relations = []
        
        text = chunk.content.lower()
        
        # Mock person detection
        person_indicators = ["said", "told", "stated", "announced"]
        if any(word in text for word in person_indicators):
            entities.append(Entity(
                id=f"person_{uuid4().hex[:8]}",
                name="John Doe",
                type=EntityType.PERSON,
                confidence=0.85,
                source_chunk_id=chunk.id
            ))
        
        # Mock organization detection
        org_indicators = ["company", "corporation", "organization", "firm"]
        if any(word in text for word in org_indicators):
            entities.append(Entity(
                id=f"org_{uuid4().hex[:8]}",
                name="Acme Corp",
                type=EntityType.ORGANIZATION,
                confidence=0.75,
                source_chunk_id=chunk.id
            ))
        
        # Mock location detection
        location_indicators = ["city", "country", "state", "region"]
        if any(word in text for word in location_indicators):
            entities.append(Entity(
                id=f"loc_{uuid4().hex[:8]}",
                name="New York",
                type=EntityType.LOCATION,
                confidence=0.80,
                source_chunk_id=chunk.id
            ))
        
        # Mock event detection
        event_indicators = ["happened", "occurred", "event", "incident"]
        if any(word in text for word in event_indicators):
            entities.append(Entity(
                id=f"event_{uuid4().hex[:8]}",
                name="Historical Event",
                type=EntityType.EVENT,
                confidence=0.70,
                source_chunk_id=chunk.id
            ))
        
        # Create some mock relations if we have multiple entities
        if len(entities) >= 2:
            relations.append(Relation(
                source_entity_id=entities[0].id,
                target_entity_id=entities[1].id,
                relation_type=RelationType.RELATED_TO,
                confidence=0.65,
                source_chunk_id=chunk.id
            ))
        
        return ExtractionResult(
            chunk_id=chunk.id,
            entities=entities,
            relations=relations,
            model_used="mock-extractor-v1",
            extraction_metadata={
                "text_length": len(chunk.content),
                "entity_count": len(entities),
                "relation_count": len(relations)
            }
        )
    
    def _openai_extraction(self, chunk: DocumentChunk) -> ExtractionResult:
        """
        Extract using OpenAI API.
        TODO: Implement actual OpenAI integration
        """
        logger.warning("OpenAI extraction not implemented, using mock")
        return self._mock_extraction(chunk)
    
    def _anthropic_extraction(self, chunk: DocumentChunk) -> ExtractionResult:
        """
        Extract using Anthropic API.
        TODO: Implement actual Anthropic integration
        """
        logger.warning("Anthropic extraction not implemented, using mock")
        return self._mock_extraction(chunk)


# Singleton instance
llm_service = LLMService()
