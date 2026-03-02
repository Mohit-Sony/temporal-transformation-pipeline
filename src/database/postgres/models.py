"""
PostgreSQL ORM Models using SQLAlchemy

These models define the database schema for entity ingestion.
"""

from datetime import datetime
from sqlalchemy import Column, String, Integer, DateTime, Text, JSON
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.sql import func

Base = declarative_base()


class RawEntity(Base):
    """
    Raw Wikipedia entity data (Step 1 output).
    Stores the full JSON after parsing and validation.
    """
    __tablename__ = "raw_entities"

    # Primary identification
    id = Column(String(100), primary_key=True, comment="Generated entity ID")
    qid = Column(String(20), unique=True, nullable=False, index=True, comment="Wikidata QID (e.g., Q42666530)")
    title = Column(String(500), nullable=False, index=True, comment="Wikipedia article title")
    entity_type = Column(String(50), nullable=False, index=True, comment="Entity type (e.g., 'human', 'organization')")

    # Content
    full_extract = Column(Text, comment="Full article text content")
    summary = Column(Text, comment="Short summary")
    description = Column(String(1000), comment="Brief description")

    # Wikipedia metadata
    page_id = Column(Integer, index=True, comment="Wikipedia page ID")
    namespace = Column(Integer, comment="Wikipedia namespace")
    rev_id = Column(Integer, comment="Revision ID")

    # Raw structured data (stored as JSONB for flexibility)
    raw_json = Column(JSON, comment="Complete raw JSON from Wikipedia")
    links_data = Column(JSON, comment="Links data (internal, external)")
    infobox_data = Column(JSON, comment="Infobox structured data")
    structured_key_data = Column(JSON, comment="Wikidata property values")
    additional_metadata = Column(JSON, comment="Additional metadata")
    categories = Column(JSON, comment="Wikipedia categories")

    # Processing metadata
    source_file_path = Column(String(1000), comment="Original JSON file path")
    ingestion_status = Column(String(50), default="PENDING", comment="Current processing status")

    # Cross-database references (filled in later steps)
    neo4j_node_id = Column(String(100), comment="Neo4j node ID reference")
    qdrant_collection = Column(String(100), comment="Qdrant collection name")

    # Timestamps
    created_at = Column(DateTime, server_default=func.now(), nullable=False)
    updated_at = Column(DateTime, server_default=func.now(), onupdate=func.now(), nullable=False)

    def __repr__(self):
        return f"<RawEntity(qid='{self.qid}', title='{self.title}')>"
