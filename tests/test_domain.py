"""
Basic tests for domain models and validation
"""

import pytest
from src.domain.models import (
    Entity, 
    Relation, 
    EntityType, 
    RelationType,
    ExtractionResult
)
from src.domain.validation import DomainValidator, EntityDeduplicator


def test_entity_creation():
    """Test creating a valid entity"""
    entity = Entity(
        id="test_1",
        name="John Doe",
        type=EntityType.PERSON,
        confidence=0.9
    )
    
    assert entity.id == "test_1"
    assert entity.name == "John Doe"
    assert entity.type == EntityType.PERSON
    assert entity.confidence == 0.9


def test_entity_name_validation():
    """Test entity name cannot be empty"""
    with pytest.raises(ValueError):
        Entity(
            id="test_1",
            name="",
            type=EntityType.PERSON
        )


def test_relation_creation():
    """Test creating a valid relation"""
    relation = Relation(
        source_entity_id="entity_1",
        target_entity_id="entity_2",
        relation_type=RelationType.RELATED_TO,
        confidence=0.8
    )
    
    assert relation.source_entity_id == "entity_1"
    assert relation.target_entity_id == "entity_2"


def test_extraction_validation():
    """Test validating an extraction result"""
    entity1 = Entity(
        id="e1",
        name="Alice",
        type=EntityType.PERSON,
        confidence=0.9
    )
    
    entity2 = Entity(
        id="e2",
        name="Acme Corp",
        type=EntityType.ORGANIZATION,
        confidence=0.8
    )
    
    relation = Relation(
        source_entity_id="e1",
        target_entity_id="e2",
        relation_type=RelationType.PART_OF,
        confidence=0.7
    )
    
    extraction = ExtractionResult(
        chunk_id="chunk_1",
        entities=[entity1, entity2],
        relations=[relation]
    )
    
    validation = DomainValidator.validate_extraction(extraction)
    
    assert validation.is_valid
    assert len(validation.validated_entities) == 2
    assert len(validation.validated_relations) == 1


def test_validation_fails_with_invalid_relation():
    """Test validation fails when relation references non-existent entity"""
    entity = Entity(
        id="e1",
        name="Alice",
        type=EntityType.PERSON
    )
    
    # Relation references non-existent entity
    relation = Relation(
        source_entity_id="e1",
        target_entity_id="e_nonexistent",
        relation_type=RelationType.RELATED_TO
    )
    
    extraction = ExtractionResult(
        chunk_id="chunk_1",
        entities=[entity],
        relations=[relation]
    )
    
    validation = DomainValidator.validate_extraction(extraction)
    
    assert not validation.is_valid
    assert len(validation.errors) > 0


def test_entity_deduplication():
    """Test deduplication merges similar entities"""
    entity1 = Entity(
        id="e1",
        name="John Doe",
        type=EntityType.PERSON,
        confidence=0.7
    )
    
    entity2 = Entity(
        id="e2",
        name="john doe",  # Same name, different case
        type=EntityType.PERSON,
        confidence=0.9  # Higher confidence
    )
    
    deduplicated = EntityDeduplicator.deduplicate([entity1, entity2])
    
    assert len(deduplicated) == 1
    assert deduplicated[0].confidence == 0.9  # Kept higher confidence version
