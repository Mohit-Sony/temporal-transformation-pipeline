"""
Domain Layer: Validation Rules

Business rules and invariants.
"""

from typing import List, Tuple
from src.domain.models import (
    Entity, 
    Relation, 
    ExtractionResult, 
    ValidationResult,
    EntityType
)


class DomainValidator:
    """
    Enforces domain invariants.
    Pure functions, no I/O.
    """
    
    @staticmethod
    def validate_extraction(result: ExtractionResult) -> ValidationResult:
        """
        Validate an extraction result against domain rules.
        
        Rules:
        1. Entity names must not be empty
        2. Entities must have valid types
        3. Relations must reference existing entities
        4. Confidence scores must be in [0, 1]
        5. No duplicate entities with same ID
        """
        errors: List[str] = []
        warnings: List[str] = []
        
        # Check for duplicate entity IDs
        entity_ids = [e.id for e in result.entities]
        if len(entity_ids) != len(set(entity_ids)):
            errors.append("Duplicate entity IDs found")
        
        # Validate each entity
        valid_entities: List[Entity] = []
        for entity in result.entities:
            entity_errors = DomainValidator._validate_entity(entity)
            if entity_errors:
                errors.extend(entity_errors)
            else:
                valid_entities.append(entity)
        
        # Validate relations reference existing entities
        valid_relations: List[Relation] = []
        valid_entity_ids = {e.id for e in valid_entities}
        
        for relation in result.relations:
            relation_errors = DomainValidator._validate_relation(
                relation, 
                valid_entity_ids
            )
            if relation_errors:
                errors.extend(relation_errors)
            else:
                valid_relations.append(relation)
        
        # Generate warnings for low confidence
        for entity in valid_entities:
            if entity.confidence < 0.5:
                warnings.append(
                    f"Entity '{entity.name}' has low confidence: {entity.confidence}"
                )
        
        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            validated_entities=valid_entities,
            validated_relations=valid_relations
        )
    
    @staticmethod
    def _validate_entity(entity: Entity) -> List[str]:
        """Validate a single entity"""
        errors = []
        
        if not entity.name or not entity.name.strip():
            errors.append(f"Entity {entity.id} has empty name")
        
        if not isinstance(entity.type, EntityType):
            errors.append(f"Entity {entity.id} has invalid type")
        
        if not 0 <= entity.confidence <= 1:
            errors.append(
                f"Entity {entity.id} confidence {entity.confidence} out of range"
            )
        
        return errors
    
    @staticmethod
    def _validate_relation(
        relation: Relation, 
        valid_entity_ids: set
    ) -> List[str]:
        """Validate a single relation"""
        errors = []
        
        if relation.source_entity_id not in valid_entity_ids:
            errors.append(
                f"Relation references non-existent source: {relation.source_entity_id}"
            )
        
        if relation.target_entity_id not in valid_entity_ids:
            errors.append(
                f"Relation references non-existent target: {relation.target_entity_id}"
            )
        
        if not 0 <= relation.confidence <= 1:
            errors.append(
                f"Relation confidence {relation.confidence} out of range"
            )
        
        return errors


class EntityDeduplicator:
    """
    Merge duplicate entities based on business rules.
    """
    
    @staticmethod
    def deduplicate(entities: List[Entity]) -> List[Entity]:
        """
        Merge entities with similar names and same type.
        
        Rule: Keep highest confidence version.
        """
        # Group by (normalized_name, type)
        groups = {}
        
        for entity in entities:
            key = (entity.name.lower().strip(), entity.type)
            if key not in groups:
                groups[key] = []
            groups[key].append(entity)
        
        # Keep highest confidence from each group
        deduplicated = []
        for group in groups.values():
            best = max(group, key=lambda e: e.confidence)
            deduplicated.append(best)
        
        return deduplicated
