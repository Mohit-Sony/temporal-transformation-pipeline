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


# ============================================================================
# Entity Ingestion Models (for Wikipedia entities)
# ============================================================================

class WikipediaLink(BaseModel):
    """Wikipedia internal link"""
    title: str
    pageid: int
    ns: int
    short_desc: Optional[str] = Field(None, alias="shortDesc")
    link: str
    type: Optional[str] = None
    qid: Optional[str] = None
    redirect_title: Optional[str] = Field(None, alias="redirectTitle")


class WikipediaContent(BaseModel):
    """Wikipedia content section"""
    extract: str  # Full article text
    summary: str  # Short summary
    description: Optional[str] = None
    page_id: int
    namespace: int


class ParsedEntity(BaseModel):
    """
    Parsed Wikipedia entity from JSON file.
    Represents the raw structure after JSON parsing.
    """
    title: str
    qid: str
    type: str
    content: WikipediaContent
    links: Dict[str, Any] = Field(default_factory=dict)
    infobox: Optional[Dict[str, Any]] = None
    structured_key_data: Optional[Dict[str, Any]] = None
    structured_key_data_extracted: Optional[Any] = None  # Can be bool or dict
    metadata: Optional[Dict[str, Any]] = None
    categories: Optional[List[str]] = None
    images: Optional[List[Dict[str, Any]]] = None
    tables: Optional[List[Dict[str, Any]]] = None
    references: Optional[List[Any]] = None  # Can be list of strings or dicts
    chunks: Optional[List[Dict[str, Any]]] = None
    extraction_metadata: Optional[Dict[str, Any]] = None
    wikitext: Optional[str] = None
    rev_id: Optional[int] = Field(None, alias="revId")

    # Internal links parsed
    @property
    def internal_links(self) -> List[WikipediaLink]:
        """Extract internal links"""
        if not self.links or "internal_links" not in self.links:
            return []
        return [WikipediaLink(**link) for link in self.links.get("internal_links", [])]
