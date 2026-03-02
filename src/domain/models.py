"""
Domain Layer: Core Business Models

This layer defines the truth.
No I/O, no Temporal, no databases.
"""

from datetime import datetime
from enum import Enum
from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field, field_validator


class EntityType(str, Enum):
    """Types of entities we extract"""
    PERSON = "PERSON"
    ORGANIZATION = "ORGANIZATION"
    LOCATION = "LOCATION"
    EVENT = "EVENT"
    CONCEPT = "CONCEPT"
    DATE = "DATE"


class RelationType(str, Enum):
    """Types of relationships between entities"""
    RELATED_TO = "RELATED_TO"
    PART_OF = "PART_OF"
    LOCATED_IN = "LOCATED_IN"
    OCCURRED_AT = "OCCURRED_AT"
    PARTICIPATED_IN = "PARTICIPATED_IN"
    CAUSED_BY = "CAUSED_BY"


class Entity(BaseModel):
    """
    Core entity representation.
    Immutable after validation.
    """
    id: str = Field(..., description="Unique identifier")
    name: str = Field(..., min_length=1, description="Entity name")
    type: EntityType
    properties: Dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(ge=0.0, le=1.0, default=1.0)
    source_chunk_id: Optional[str] = None
    
    @field_validator('name')
    @classmethod
    def name_not_empty(cls, v: str) -> str:
        if not v.strip():
            raise ValueError("Entity name cannot be empty")
        return v.strip()


class Relation(BaseModel):
    """
    Relationship between two entities.
    """
    source_entity_id: str
    target_entity_id: str
    relation_type: RelationType
    properties: Dict[str, Any] = Field(default_factory=dict)
    confidence: float = Field(ge=0.0, le=1.0, default=1.0)
    source_chunk_id: Optional[str] = None


class DocumentChunk(BaseModel):
    """
    A processable chunk of a document.
    """
    id: str
    document_id: str
    content: str
    chunk_index: int
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class ExtractionResult(BaseModel):
    """
    Result of LLM extraction from a chunk.
    This is what Activities return.
    """
    chunk_id: str
    entities: List[Entity] = Field(default_factory=list)
    relations: List[Relation] = Field(default_factory=list)
    extraction_metadata: Dict[str, Any] = Field(default_factory=dict)
    model_used: Optional[str] = None
    timestamp: datetime = Field(default_factory=datetime.utcnow)


class ValidationResult(BaseModel):
    """
    Result of validating an extraction.
    """
    is_valid: bool
    errors: List[str] = Field(default_factory=list)
    warnings: List[str] = Field(default_factory=list)
    validated_entities: List[Entity] = Field(default_factory=list)
    validated_relations: List[Relation] = Field(default_factory=list)


class Document(BaseModel):
    """
    Source document metadata.
    """
    id: str
    title: Optional[str] = None
    source: str  # URI, path, or identifier
    content_type: str = "text/plain"
    metadata: Dict[str, Any] = Field(default_factory=dict)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class IngestionStatus(str, Enum):
    """Workflow execution status"""
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    RETRYING = "RETRYING"


class IngestionResult(BaseModel):
    """
    Final result of full ingestion workflow.
    This is what gets returned to the caller.
    """
    document_id: str
    status: IngestionStatus
    chunks_processed: int = 0
    entities_extracted: int = 0
    relations_extracted: int = 0
    errors: List[str] = Field(default_factory=list)
    started_at: datetime
    completed_at: Optional[datetime] = None
    workflow_id: str
