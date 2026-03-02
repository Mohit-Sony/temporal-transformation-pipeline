"""
Service Layer: Neo4j Graph Database

Handles all graph persistence operations.
"""

from typing import List, Optional
from neo4j import GraphDatabase, Driver
import logging

from src.domain.models import Entity, Relation
from src.config.settings import settings

logger = logging.getLogger(__name__)


class GraphDBService:
    """
    Neo4j graph database client.
    Handles entity and relation persistence.
    """
    
    def __init__(self):
        self.driver: Optional[Driver] = None
    
    def connect(self):
        """Establish connection to Neo4j"""
        try:
            self.driver = GraphDatabase.driver(
                settings.neo4j_uri,
                auth=(settings.neo4j_user, settings.neo4j_password)
            )
            # Verify connectivity
            self.driver.verify_connectivity()
            logger.info(f"Connected to Neo4j at {settings.neo4j_uri}")
        except Exception as e:
            logger.error(f"Failed to connect to Neo4j: {e}")
            raise
    
    def close(self):
        """Close connection"""
        if self.driver:
            self.driver.close()
    
    def create_entity(self, entity: Entity) -> bool:
        """
        Create or update an entity node.
        Idempotent operation.
        
        Returns:
            True if successful
        """
        if not self.driver:
            self.connect()
        
        query = """
        MERGE (e:Entity {id: $id})
        SET e.name = $name,
            e.type = $type,
            e.confidence = $confidence,
            e.properties = $properties,
            e.source_chunk_id = $source_chunk_id,
            e.updated_at = timestamp()
        RETURN e
        """
        
        with self.driver.session(database=settings.neo4j_database) as session:
            try:
                result = session.run(
                    query,
                    id=entity.id,
                    name=entity.name,
                    type=entity.type.value,
                    confidence=entity.confidence,
                    properties=entity.properties,
                    source_chunk_id=entity.source_chunk_id
                )
                return result.single() is not None
            except Exception as e:
                logger.error(f"Error creating entity {entity.id}: {e}")
                raise
    
    def create_relation(self, relation: Relation) -> bool:
        """
        Create a relationship between two entities.
        Idempotent operation.
        
        Returns:
            True if successful
        """
        if not self.driver:
            self.connect()
        
        query = """
        MATCH (source:Entity {id: $source_id})
        MATCH (target:Entity {id: $target_id})
        MERGE (source)-[r:RELATES {type: $rel_type}]->(target)
        SET r.confidence = $confidence,
            r.properties = $properties,
            r.source_chunk_id = $source_chunk_id,
            r.updated_at = timestamp()
        RETURN r
        """
        
        with self.driver.session(database=settings.neo4j_database) as session:
            try:
                result = session.run(
                    query,
                    source_id=relation.source_entity_id,
                    target_id=relation.target_entity_id,
                    rel_type=relation.relation_type.value,
                    confidence=relation.confidence,
                    properties=relation.properties,
                    source_chunk_id=relation.source_chunk_id
                )
                return result.single() is not None
            except Exception as e:
                logger.error(
                    f"Error creating relation "
                    f"{relation.source_entity_id}->{relation.target_entity_id}: {e}"
                )
                raise
    
    def batch_create_entities(self, entities: List[Entity]) -> int:
        """
        Batch create multiple entities.
        
        Returns:
            Number of entities created/updated
        """
        count = 0
        for entity in entities:
            if self.create_entity(entity):
                count += 1
        return count
    
    def batch_create_relations(self, relations: List[Relation]) -> int:
        """
        Batch create multiple relations.
        
        Returns:
            Number of relations created/updated
        """
        count = 0
        for relation in relations:
            if self.create_relation(relation):
                count += 1
        return count
    
    def get_entity(self, entity_id: str) -> Optional[dict]:
        """Retrieve entity by ID"""
        if not self.driver:
            self.connect()
        
        query = "MATCH (e:Entity {id: $id}) RETURN e"
        
        with self.driver.session(database=settings.neo4j_database) as session:
            result = session.run(query, id=entity_id)
            record = result.single()
            return dict(record["e"]) if record else None
    
    def clear_database(self):
        """
        ⚠️  DANGEROUS: Delete all nodes and relationships.
        Only use in development/testing.
        """
        if not self.driver:
            self.connect()
        
        query = "MATCH (n) DETACH DELETE n"
        
        with self.driver.session(database=settings.neo4j_database) as session:
            session.run(query)
            logger.warning("Database cleared!")


# Singleton instance
graph_db = GraphDBService()
