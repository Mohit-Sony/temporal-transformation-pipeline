"""
Execution Layer: Human Data Extraction Activities

Activities for extracting person-specific data from Wikipedia entities
and persisting to the persons table in PostgreSQL.
"""

import json
import logging
from datetime import date
from typing import Optional, Dict, Any
from temporalio import activity

from src.database.postgres.person_model import (
    Person,
    PersonTypeEnum,
    GenderEnum,
    ReligionEnum,
    EraEnum,
    SignificanceEnum,
    ApproximationLevelEnum,
)
from src.services.postgres import postgres_service

logger = logging.getLogger(__name__)


@activity.defn
async def extract_person_specific_data(entity_id: str, file_path: str) -> dict:
    """
    Extract person-specific data and save to persons table.

    This activity:
    1. Reads the parsed entity from PostgreSQL raw_entities
    2. Extracts person-specific fields from the JSON
    3. Maps Wikidata properties to Person model fields
    4. Saves to PostgreSQL persons table

    Args:
        entity_id: The entity ID from raw_entities table
        file_path: Path to original Wikipedia entity JSON file

    Returns:
        Dictionary with:
        - entity_id: Entity ID
        - person_type: Person classification
        - gender: Gender classification
        - era: Historical era
        - date_born: Birth date
        - date_death: Death date
        - status: "PERSON_DATA_EXTRACTED"
    """
    logger.info(f"Extracting person-specific data for entity: {entity_id}")

    try:
        # Read JSON file to get Wikidata claims
        with open(file_path, "r", encoding="utf-8") as f:
            raw_data = json.load(f)

        # Extract person-specific fields from Wikidata claims
        person_data = extract_person_fields_from_wikidata(raw_data, entity_id)

        # Ensure PostgreSQL connection
        if not postgres_service.engine:
            postgres_service.connect()
            postgres_service.create_tables()

        # Save to persons table
        person_record = postgres_service.save_person_data(person_data)

        logger.info(
            f"Successfully extracted person data for {entity_id}: "
            f"Type={person_data.get('person_type')}, Gender={person_data.get('gender')}"
        )

        return {
            "entity_id": entity_id,
            "person_type": person_data.get("person_type"),
            "gender": person_data.get("gender"),
            "religion": person_data.get("religion"),
            "era": person_data.get("era"),
            "significance": person_data.get("significance"),
            "date_born": person_data.get("date_born").isoformat() if person_data.get("date_born") else None,
            "date_death": person_data.get("date_death").isoformat() if person_data.get("date_death") else None,
            "status": "PERSON_DATA_EXTRACTED",
        }

    except FileNotFoundError as e:
        logger.error(f"File not found: {file_path}")
        raise ValueError(f"Wikipedia entity file not found: {file_path}") from e

    except Exception as e:
        logger.error(f"Error extracting person data: {e}", exc_info=True)
        raise


def extract_person_fields_from_wikidata(raw_data: Dict[str, Any], entity_id: str) -> Dict[str, Any]:
    """
    Extract person-specific fields from Wikipedia structured_key_data.

    Args:
        raw_data: Wikipedia JSON data with structured_key_data field
        entity_id: Entity ID for foreign key

    Returns:
        Dictionary with person fields ready for Person model
    """
    # Get structured_key_data (preprocessed Wikidata properties)
    structured_data = raw_data.get("structured_key_data", {})

    # Initialize person data
    person_data = {
        "entity_id": entity_id,
    }

    # Extract person type (occupation/role)
    person_data["person_type"] = extract_person_type(structured_data)

    # Extract gender (P21)
    person_data["gender"] = extract_gender(structured_data)

    # Extract religion (P140)
    person_data["religion"] = extract_religion(structured_data)

    # Extract era (inferred from birth/death dates)
    person_data["era"] = extract_era(structured_data)

    # Extract significance (inferred from sitelinks count or categories)
    # Try sitelinks first, fallback to categories
    sitelinks_count = len(raw_data.get("sitelinks", {}))
    if sitelinks_count == 0:
        # Estimate from categories count as fallback
        categories_count = len(raw_data.get("categories", []))
        sitelinks_count = categories_count * 2  # Rough estimate
    person_data["significance"] = infer_significance(sitelinks_count)

    # Extract birth information
    birth_info = extract_date_info(structured_data, "P569")  # P569 = date of birth
    if birth_info:
        person_data["date_born"] = birth_info["date"]
        person_data["date_born_approximation"] = birth_info["approximation"]
        person_data["date_born_is_bc"] = birth_info["is_bc"]

    # Extract death information
    death_info = extract_date_info(structured_data, "P570")  # P570 = date of death
    if death_info:
        person_data["date_death"] = death_info["date"]
        person_data["date_death_approximation"] = death_info["approximation"]
        person_data["date_death_is_bc"] = death_info["is_bc"]

    # Extract birth location (P19)
    birth_location = extract_location_qid(structured_data, "P19")
    if birth_location:
        person_data["born_location_qid"] = birth_location

    # Extract death location (P20)
    death_location = extract_location_qid(structured_data, "P20")
    if death_location:
        person_data["death_location_qid"] = death_location

    # Extract family relationships
    father_qid = extract_person_qid(structured_data, "P22")  # P22 = father
    if father_qid:
        # TODO: Convert QID to entity_id by querying raw_entities table
        # For now, store as comment that this needs to be resolved
        person_data["father_id"] = None  # Will be resolved in future step

    mother_qid = extract_person_qid(structured_data, "P25")  # P25 = mother
    if mother_qid:
        # TODO: Convert QID to entity_id by querying raw_entities table
        person_data["mother_id"] = None  # Will be resolved in future step

    return person_data


def extract_person_type(structured_data: Dict[str, Any]) -> Optional[str]:
    """Extract person type from occupation (P106) in structured_key_data."""
    occupation_data = structured_data.get("P106")

    if not occupation_data:
        return "OTHER"

    # Map Wikidata occupation QIDs to PersonTypeEnum
    # This is a simplified mapping - expand as needed
    occupation_mapping = {
        "Q116": "RULER",       # monarch
        "Q7172": "RULER",      # king
        "Q12097": "RULER",     # emperor
        "Q82955": "NOBLE",     # politician
        "Q189290": "WARRIOR",  # military officer
        "Q1402592": "WARRIOR", # military personnel
        "Q901": "SCHOLAR",     # scientist
        "Q2500638": "SCHOLAR", # researcher
        "Q1622272": "RELIGIOUS", # religious leader
        "Q191808": "RELIGIOUS",  # priest
        "Q131524": "MERCHANT", # entrepreneur
        "Q1114448": "MERCHANT", # businessman
        "Q483501": "ARTIST",   # artist
        "Q1028181": "ARTIST",  # painter
        "Q49757": "ARTIST",    # poet
        "Q6059640": "ARTIST",  # panegyrist
    }

    # occupation_data["value"] can be a single object or an array
    value = occupation_data.get("value")

    if not value:
        return "OTHER"

    # Handle array of occupations
    if isinstance(value, list):
        # Check first occupation in list
        if len(value) > 0 and isinstance(value[0], dict):
            occupation_qid = value[0].get("qid")
            if occupation_qid in occupation_mapping:
                return occupation_mapping[occupation_qid]
    # Handle single occupation object
    elif isinstance(value, dict):
        occupation_qid = value.get("qid")
        if occupation_qid in occupation_mapping:
            return occupation_mapping[occupation_qid]

    return "OTHER"


def extract_gender(structured_data: Dict[str, Any]) -> Optional[str]:
    """Extract gender from P21 (sex or gender) in structured_key_data."""
    gender_data = structured_data.get("P21")

    if not gender_data:
        return "UNKNOWN"

    gender_mapping = {
        "Q6581097": "MALE",
        "Q6581072": "FEMALE",
    }

    value = gender_data.get("value")
    if isinstance(value, dict):
        gender_qid = value.get("qid")
        return gender_mapping.get(gender_qid, "OTHER")

    return "UNKNOWN"


def extract_religion(structured_data: Dict[str, Any]) -> Optional[str]:
    """Extract religion from P140 (religion) in structured_key_data."""
    religion_data = structured_data.get("P140")

    if not religion_data:
        return "UNKNOWN"

    religion_mapping = {
        "Q9089": "HINDUISM",
        "Q432": "ISLAM",
        "Q9586": "SIKHISM",
        "Q748": "BUDDHISM",
        "Q9232": "JAINISM",
        "Q5043": "CHRISTIANITY",
        "Q9089": "ZOROASTRIANISM",
    }

    value = religion_data.get("value")
    if isinstance(value, dict):
        religion_qid = value.get("qid")
        return religion_mapping.get(religion_qid, "UNKNOWN")

    return "UNKNOWN"


def extract_era(structured_data: Dict[str, Any]) -> Optional[str]:
    """Infer historical era from birth/death dates."""
    birth_info = extract_date_info(structured_data, "P569")

    if not birth_info or not birth_info["date"]:
        return "UNKNOWN"

    birth_date = birth_info["date"]
    year = birth_date.year

    # Infer era based on year
    if year < 600:
        return "ANCIENT"
    elif year < 1200:
        return "EARLY_MEDIEVAL"
    elif year < 1526:
        return "DELHI_SULTANATE"
    elif year < 1674:
        return "MUGHAL"
    elif year < 1757:
        return "MARATHA"
    elif year < 1947:
        return "COLONIAL"
    else:
        return "MODERN"


def infer_significance(sitelinks_count: int) -> Optional[str]:
    """Infer historical significance from Wikipedia sitelinks count."""
    if sitelinks_count >= 100:
        return "GLOBAL"
    elif sitelinks_count >= 50:
        return "NATIONAL"
    elif sitelinks_count >= 20:
        return "REGIONAL"
    elif sitelinks_count >= 5:
        return "LOCAL"
    else:
        return "MINOR"


def extract_date_info(structured_data: Dict[str, Any], property_id: str) -> Optional[Dict[str, Any]]:
    """
    Extract date information from structured_key_data.

    Args:
        structured_data: structured_key_data dictionary
        property_id: Property ID (e.g., "P569" for birth date)

    Returns:
        Dictionary with date, approximation, and is_bc fields, or None
    """
    date_data = structured_data.get(property_id)

    if not date_data:
        return None

    value = date_data.get("value")
    if not isinstance(value, dict):
        return None

    # Get date value and precision
    time_value = value.get("value")  # e.g., "1537" or "1556-02-14"
    precision = value.get("precision", 11)  # 9=YEAR, 10=MONTH, 11=DAY

    if not time_value:
        return None

    # Check if BC/BCE (starts with minus)
    is_bc = False
    if isinstance(time_value, str) and time_value.startswith("-"):
        is_bc = True
        time_value = time_value.lstrip("-")

    # Parse date based on precision
    try:
        # Handle different date formats
        if "-" in str(time_value):
            # Full date or partial date: "1556-02-14" or "1556-02"
            date_parts = str(time_value).split("-")
            year = int(date_parts[0])
            month = int(date_parts[1]) if len(date_parts) > 1 else 1
            day = int(date_parts[2]) if len(date_parts) > 2 else 1
        else:
            # Year only: "1537"
            year = int(time_value)
            month = 1
            day = 1

        # Convert precision to approximation level
        precision_mapping = {
            6: "century",      # millennium
            7: "century",      # century
            8: "decade",       # decade
            9: "year",         # year
            10: "month",       # month
            11: "day",         # day (exact)
        }
        approximation = precision_mapping.get(precision, "unknown")

        # Create date object
        parsed_date = date(year, month, day)

        return {
            "date": parsed_date,
            "approximation": approximation,
            "is_bc": is_bc,
        }

    except (ValueError, TypeError) as e:
        logger.warning(f"Failed to parse date from {property_id}: {time_value} - {e}")
        return None


def extract_location_qid(structured_data: Dict[str, Any], property_id: str) -> Optional[str]:
    """Extract location QID from structured_key_data."""
    location_data = structured_data.get(property_id)

    if not location_data:
        return None

    value = location_data.get("value")
    if isinstance(value, dict):
        return value.get("qid")

    return None


def extract_person_qid(structured_data: Dict[str, Any], property_id: str) -> Optional[str]:
    """Extract person QID from structured_key_data (for family relationships)."""
    person_data = structured_data.get(property_id)

    if not person_data:
        return None

    value = person_data.get("value")
    if isinstance(value, dict):
        return value.get("qid")

    return None
