"""
Service Layer: PostgreSQL Database

Handles all PostgreSQL persistence operations for entity ingestion.
"""

from typing import Optional
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.exc import SQLAlchemyError
import logging

from src.config.settings import settings
from src.database.postgres.models import Base, RawEntity
from src.domain.models import ParsedEntity

logger = logging.getLogger(__name__)


class PostgresService:
    """
    PostgreSQL database client for entity ingestion.
    Handles CRUD operations for raw entities.
    """

    def __init__(self):
        self.engine = None
        self.SessionLocal = None

    def connect(self):
        """Establish connection to PostgreSQL"""
        try:
            self.engine = create_engine(
                settings.postgres_url,
                echo=False,  # Set to True for SQL debug logging
                pool_pre_ping=True,  # Verify connections before using
                pool_size=10,
                max_overflow=20,
            )
            self.SessionLocal = sessionmaker(
                autocommit=False, autoflush=False, bind=self.engine
            )
            logger.info(f"Connected to PostgreSQL at {settings.postgres_host}")
        except Exception as e:
            logger.error(f"Failed to connect to PostgreSQL: {e}")
            raise

    def create_tables(self):
        """Create all tables if they don't exist"""
        if not self.engine:
            self.connect()
        Base.metadata.create_all(bind=self.engine)
        logger.info("Database tables created/verified")

    def get_session(self) -> Session:
        """Get a new database session"""
        if not self.SessionLocal:
            self.connect()
        return self.SessionLocal()

    def close(self):
        """Close database connection"""
        if self.engine:
            self.engine.dispose()
            logger.info("PostgreSQL connection closed")

    # ==================== Entity Operations ====================

    def save_raw_entity(
        self, parsed_entity: ParsedEntity, entity_id: str, source_file_path: str
    ) -> RawEntity:
        """
        Save parsed Wikipedia entity to raw_entities table.
        Idempotent operation (UPSERT).

        Args:
            parsed_entity: Validated ParsedEntity from Step 1
            entity_id: Generated unique entity ID
            source_file_path: Path to original JSON file

        Returns:
            RawEntity ORM object
        """
        session = self.get_session()
        try:
            # Check if entity already exists
            existing = (
                session.query(RawEntity).filter(RawEntity.qid == parsed_entity.qid).first()
            )

            if existing:
                # Update existing entity
                logger.info(f"Updating existing entity: {parsed_entity.qid}")
                db_entity = existing
                db_entity.title = parsed_entity.title
                db_entity.entity_type = parsed_entity.type
                db_entity.source_file_path = source_file_path
                db_entity.ingestion_status = "PARSED"
            else:
                # Create new entity
                logger.info(f"Creating new entity: {parsed_entity.qid}")
                db_entity = RawEntity(
                    id=entity_id,
                    qid=parsed_entity.qid,
                    title=parsed_entity.title,
                    entity_type=parsed_entity.type,
                    source_file_path=source_file_path,
                    ingestion_status="PARSED",
                )

            # Populate content fields
            db_entity.full_extract = parsed_entity.content.extract
            db_entity.summary = parsed_entity.content.summary
            db_entity.description = parsed_entity.content.description
            db_entity.page_id = parsed_entity.content.page_id
            db_entity.namespace = parsed_entity.content.namespace
            db_entity.rev_id = parsed_entity.rev_id

            # Store raw JSON data
            db_entity.raw_json = parsed_entity.model_dump(mode='json')
            db_entity.links_data = parsed_entity.links
            db_entity.infobox_data = parsed_entity.infobox
            db_entity.structured_key_data = parsed_entity.structured_key_data
            db_entity.additional_metadata = parsed_entity.metadata
            db_entity.categories = parsed_entity.categories

            if not existing:
                session.add(db_entity)

            session.commit()
            session.refresh(db_entity)

            logger.info(
                f"Saved entity {db_entity.qid} to PostgreSQL (ID: {db_entity.id})"
            )
            return db_entity

        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error saving entity {parsed_entity.qid}: {e}")
            raise
        finally:
            session.close()

    def get_raw_entity_by_qid(self, qid: str) -> Optional[RawEntity]:
        """Retrieve raw entity by Wikidata QID"""
        session = self.get_session()
        try:
            return session.query(RawEntity).filter(RawEntity.qid == qid).first()
        finally:
            session.close()

    def get_raw_entity_by_id(self, entity_id: str) -> Optional[RawEntity]:
        """Retrieve raw entity by ID"""
        session = self.get_session()
        try:
            return session.query(RawEntity).filter(RawEntity.id == entity_id).first()
        finally:
            session.close()

    def update_entity_status(self, entity_id: str, status: str) -> bool:
        """Update entity ingestion status"""
        session = self.get_session()
        try:
            entity = session.query(RawEntity).filter(RawEntity.id == entity_id).first()
            if entity:
                entity.ingestion_status = status
                session.commit()
                return True
            return False
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error updating entity status: {e}")
            return False
        finally:
            session.close()

    def update_cross_db_refs(
        self, entity_id: str, neo4j_node_id: Optional[str] = None, qdrant_collection: Optional[str] = None
    ) -> bool:
        """Update cross-database reference IDs (for later steps)"""
        session = self.get_session()
        try:
            entity = session.query(RawEntity).filter(RawEntity.id == entity_id).first()
            if entity:
                if neo4j_node_id:
                    entity.neo4j_node_id = neo4j_node_id
                if qdrant_collection:
                    entity.qdrant_collection = qdrant_collection
                session.commit()
                return True
            return False
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error updating cross-DB refs: {e}")
            return False
        finally:
            session.close()

    def clear_database(self):
        """
        ⚠️ DANGEROUS: Delete all data.
        Only use in development/testing.
        """
        session = self.get_session()
        try:
            session.query(RawEntity).delete()
            session.commit()
            logger.warning("All entities deleted from PostgreSQL!")
        except SQLAlchemyError as e:
            session.rollback()
            logger.error(f"Error clearing database: {e}")
            raise
        finally:
            session.close()


# Singleton instance
postgres_service = PostgresService()
