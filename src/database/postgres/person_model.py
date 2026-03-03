"""
SQLAlchemy model for the persons table (entity type: PERSON).

The persons table extends the raw_entities table with person-specific fields
like birth/death dates, family relationships, and classification metadata.

Two-level structure:
- Level 1: RawEntity (raw_entities table) - stores basic entity data
- Level 2: Person (persons table) - stores person-specific details

Foreign Key Strategy:
- Use PostgreSQL primary key (raw_entities.id) for internal references
- Store Wikidata QID for external/cross-database references
- Family relationships: Reference persons.entity_id (typed as Person)
- Location relationships: Store location QID (will be FK when locations table exists)
"""

from datetime import date
from typing import Optional

import sqlalchemy as sa
from sqlalchemy import Column, String, Date, Boolean, ForeignKey, Index
from sqlalchemy.dialects.postgresql import DATE, VARCHAR, BOOLEAN, ENUM
from sqlalchemy.orm import relationship

from src.database.postgres.models import Base, RawEntity


# ============================================================================
# ENUM Definitions
# ============================================================================

class PersonTypeEnum(sa.Enum):
    """Person classification types."""
    RULER = "RULER"
    NOBLE = "NOBLE"
    WARRIOR = "WARRIOR"
    SCHOLAR = "SCHOLAR"
    RELIGIOUS = "RELIGIOUS"
    MERCHANT = "MERCHANT"
    ARTIST = "ARTIST"
    OTHER = "OTHER"


class GenderEnum(sa.Enum):
    """Gender classification."""
    MALE = "MALE"
    FEMALE = "FEMALE"
    OTHER = "OTHER"
    UNKNOWN = "UNKNOWN"


class ReligionEnum(sa.Enum):
    """Religious affiliation (Indian context)."""
    HINDUISM = "HINDUISM"
    ISLAM = "ISLAM"
    SIKHISM = "SIKHISM"
    BUDDHISM = "BUDDHISM"
    JAINISM = "JAINISM"
    CHRISTIANITY = "CHRISTIANITY"
    ZOROASTRIANISM = "ZOROASTRIANISM"
    TRIBAL = "TRIBAL"
    UNKNOWN = "UNKNOWN"
    MULTIPLE = "MULTIPLE"


class EraEnum(sa.Enum):
    """Historical era classification."""
    ANCIENT = "ANCIENT"                     # Before 600 CE
    EARLY_MEDIEVAL = "EARLY_MEDIEVAL"       # 600-1200 CE
    DELHI_SULTANATE = "DELHI_SULTANATE"     # 1206-1526 CE
    MUGHAL = "MUGHAL"                       # 1526-1857 CE
    MARATHA = "MARATHA"                     # 1674-1818 CE
    COLONIAL = "COLONIAL"                   # 1757-1947 CE
    MODERN = "MODERN"                       # 1947 onwards
    UNKNOWN = "UNKNOWN"


class SignificanceEnum(sa.Enum):
    """Historical significance level."""
    GLOBAL = "GLOBAL"           # Globally significant (e.g., Akbar, Gandhi)
    NATIONAL = "NATIONAL"       # National significance
    REGIONAL = "REGIONAL"       # Regional significance
    LOCAL = "LOCAL"             # Local significance
    MINOR = "MINOR"             # Minor historical figure


class ApproximationLevelEnum(sa.Enum):
    """Date approximation level."""
    EXACT = "exact"
    DAY = "day"
    WEEK = "week"
    MONTH = "month"
    YEAR = "year"
    DECADE = "decade"
    CENTURY = "century"
    BEFORE = "before"
    AFTER = "after"
    CIRCA = "circa"
    UNKNOWN = "unknown"


# ============================================================================
# Person Model
# ============================================================================

class Person(Base):
    """Person-specific entity data (extends raw_entities table).

    This table stores biographical data for PERSON entities including:
    - Birth/death dates with approximation and BC support
    - Family relationships (father, mother) using entity_id FK
    - Birth/death locations (as QIDs until locations table is created)
    - Person classification (type, gender, religion, era, significance)

    Primary key (entity_id) is also a foreign key to raw_entities.id.
    Two-step insert pattern:
    1. INSERT INTO raw_entities (id, qid, title, entity_type='PERSON', ...)
    2. INSERT INTO persons (entity_id, date_born, gender, ...)
    """

    __tablename__ = "persons"

    # ========================================================================
    # Primary Key (FK to raw_entities)
    # ========================================================================

    entity_id = Column(
        String(100),
        ForeignKey("raw_entities.id", ondelete="CASCADE"),
        primary_key=True,
        comment="Entity ID (foreign key to raw_entities table)"
    )

    # ========================================================================
    # Classification
    # ========================================================================

    person_type = Column(
        ENUM(
            "RULER", "NOBLE", "WARRIOR", "SCHOLAR", "RELIGIOUS",
            "MERCHANT", "ARTIST", "OTHER",
            name="person_type_enum",
            create_type=True
        ),
        nullable=True,
        index=True,
        comment="Person type classification"
    )

    gender = Column(
        ENUM(
            "MALE", "FEMALE", "OTHER", "UNKNOWN",
            name="gender_enum",
            create_type=True
        ),
        nullable=True,
        index=True,
        comment="Gender classification"
    )

    religion = Column(
        ENUM(
            "HINDUISM", "ISLAM", "SIKHISM", "BUDDHISM", "JAINISM",
            "CHRISTIANITY", "ZOROASTRIANISM", "TRIBAL", "UNKNOWN", "MULTIPLE",
            name="religion_enum",
            create_type=True
        ),
        nullable=True,
        index=True,
        comment="Religious affiliation"
    )

    era = Column(
        ENUM(
            "ANCIENT", "EARLY_MEDIEVAL", "DELHI_SULTANATE", "MUGHAL",
            "MARATHA", "COLONIAL", "MODERN", "UNKNOWN",
            name="era_enum",
            create_type=True
        ),
        nullable=True,
        index=True,
        comment="Historical era classification"
    )

    significance = Column(
        ENUM(
            "GLOBAL", "NATIONAL", "REGIONAL", "LOCAL", "MINOR",
            name="significance_enum",
            create_type=True
        ),
        nullable=True,
        comment="Historical significance level"
    )

    # ========================================================================
    # Birth Information
    # ========================================================================

    date_born = Column(
        DATE,
        nullable=True,
        index=True,
        comment="Birth date"
    )

    date_born_approximation = Column(
        ENUM(
            "exact", "day", "week", "month", "year", "decade", "century",
            "before", "after", "circa", "unknown",
            name="approximation_level_enum",
            create_type=True
        ),
        nullable=True,
        comment="Approximation level for birth date"
    )

    date_born_is_bc = Column(
        BOOLEAN,
        nullable=False,
        server_default="false",
        comment="True if birth date is BC/BCE"
    )

    # ========================================================================
    # Death Information
    # ========================================================================

    date_death = Column(
        DATE,
        nullable=True,
        index=True,
        comment="Death date (NULL if still alive or unknown)"
    )

    date_death_approximation = Column(
        ENUM(
            "exact", "day", "week", "month", "year", "decade", "century",
            "before", "after", "circa", "unknown",
            name="approximation_level_enum",
            create_type=False  # Reuse enum
        ),
        nullable=True,
        comment="Approximation level for death date"
    )

    date_death_is_bc = Column(
        BOOLEAN,
        nullable=False,
        server_default="false",
        comment="True if death date is BC/BCE"
    )

    # ========================================================================
    # Family Relationships (FK to persons.entity_id)
    # ========================================================================

    father_id = Column(
        String(100),
        ForeignKey("persons.entity_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Entity ID of father (self-reference to persons table)"
    )

    mother_id = Column(
        String(100),
        ForeignKey("persons.entity_id", ondelete="SET NULL"),
        nullable=True,
        index=True,
        comment="Entity ID of mother (self-reference to persons table)"
    )

    # ========================================================================
    # Location Relationships (stored as QIDs for now)
    # TODO: Convert to FK when locations table is created
    # ========================================================================

    born_location_qid = Column(
        VARCHAR(20),
        nullable=True,
        index=True,
        comment="QID of birth location (will be FK when locations table exists)"
    )

    death_location_qid = Column(
        VARCHAR(20),
        nullable=True,
        index=True,
        comment="QID of death location (will be FK when locations table exists)"
    )

    # ========================================================================
    # ORM Relationships
    # ========================================================================

    # Relationship to parent RawEntity
    raw_entity = relationship(
        "RawEntity",
        foreign_keys=[entity_id],
        backref="person_details"
    )

    # Self-referential relationships for family
    father = relationship(
        "Person",
        foreign_keys=[father_id],
        remote_side="Person.entity_id",
        backref="children_as_father"
    )

    mother = relationship(
        "Person",
        foreign_keys=[mother_id],
        remote_side="Person.entity_id",
        backref="children_as_mother"
    )

    # Location relationships will be added when locations table is created
    # born_location = relationship("Location", foreign_keys=[born_location_qid], ...)
    # death_location = relationship("Location", foreign_keys=[death_location_qid], ...)

    # ========================================================================
    # Indexes
    # ========================================================================

    __table_args__ = (
        # Composite index for date filtering
        Index(
            "ix_persons_dates",
            "date_born",
            "date_death"
        ),
        # Composite index for classification queries
        Index(
            "ix_persons_classification",
            "person_type",
            "era",
            "significance"
        ),
    )

    def __repr__(self) -> str:
        return f"<Person(entity_id='{self.entity_id}', type='{self.person_type}', gender='{self.gender}')>"
