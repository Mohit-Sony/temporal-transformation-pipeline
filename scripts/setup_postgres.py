#!/usr/bin/env python3
"""
Setup PostgreSQL Database

Creates database, tables, and initializes schema for entity ingestion.
"""

import sys
import logging
from pathlib import Path

# Add project root to path
project_root = Path(__file__).parents[1]
sys.path.insert(0, str(project_root))

from src.config.settings import settings
from src.services.postgres import postgres_service

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def main():
    """Initialize PostgreSQL database"""

    logger.info("=" * 60)
    logger.info("PostgreSQL Database Setup")
    logger.info("=" * 60)

    logger.info(f"Host: {settings.postgres_host}")
    logger.info(f"Port: {settings.postgres_port}")
    logger.info(f"Database: {settings.postgres_database}")
    logger.info(f"User: {settings.postgres_user}")

    try:
        # Connect to PostgreSQL
        logger.info("\n1. Connecting to PostgreSQL...")
        postgres_service.connect()
        logger.info("✅ Connected successfully!")

        # Create tables
        logger.info("\n2. Creating tables...")
        postgres_service.create_tables()
        logger.info("✅ Tables created/verified!")

        # Verify tables exist
        logger.info("\n3. Verifying schema...")
        from sqlalchemy import inspect
        inspector = inspect(postgres_service.engine)
        tables = inspector.get_table_names()

        logger.info(f"Found {len(tables)} table(s):")
        for table in tables:
            columns = inspector.get_columns(table)
            logger.info(f"  - {table} ({len(columns)} columns)")

        logger.info("\n" + "=" * 60)
        logger.info("✅ PostgreSQL setup complete!")
        logger.info("=" * 60)
        logger.info("\nYou can now run entity ingestion workflows.")
        logger.info("\nNext steps:")
        logger.info("  1. Start Temporal worker: python workers/main_worker.py")
        logger.info("  2. Ingest entity: python cli/trigger.py ingest-entity -f <path>")

    except Exception as e:
        logger.error(f"\n❌ Setup failed: {e}")
        logger.error("\nTroubleshooting:")
        logger.error("  1. Make sure PostgreSQL is running")
        logger.error("  2. Check .env file for correct credentials")
        logger.error(f"  3. Verify database '{settings.postgres_database}' exists")
        logger.error(f"     Create it with: createdb {settings.postgres_database}")
        sys.exit(1)
    finally:
        postgres_service.close()


if __name__ == "__main__":
    main()
