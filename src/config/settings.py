"""
Configuration Layer

All environment-specific settings.
"""

from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """
    Application settings loaded from environment.
    """
    
    # Temporal Configuration
    temporal_host: str = "localhost"
    temporal_port: int = 7233
    temporal_namespace: str = "default"
    temporal_task_queue: str = "ingestion-queue"
    
    # PostgreSQL Configuration
    postgres_host: str = "localhost"
    postgres_port: int = 5433
    postgres_user: str = "appuser"
    postgres_password: str = "appdb123"
    postgres_database: str = "appdb"

    @property
    def postgres_url(self) -> str:
        """Build PostgreSQL connection URL"""
        return (
            f"postgresql://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_database}"
        )

    # Neo4j Configuration
    neo4j_uri: str = "bolt://localhost:7687"
    neo4j_user: str = "neo4j"
    neo4j_password: str = "password123"
    neo4j_database: str = "neo4j"

    # Qdrant Configuration
    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    qdrant_api_key: Optional[str] = None
    qdrant_collection_name: str = "wikipedia_entities"
    qdrant_vector_size: int = 1536  # OpenAI embedding dimension
    
    # Storage Configuration
    storage_type: str = "local"  # or "s3" or "minio"
    storage_path: str = "/tmp/ingestion-storage"
    
    # S3/MinIO Configuration
    s3_endpoint: str = "http://localhost:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_bucket: str = "ingestion-artifacts"

    # Google Drive Configuration
    gdrive_credentials_path: str = "credentials.json"
    gdrive_token_path: str = "token.json"
    gdrive_input_folder_id: str = ""  # Folder ID for input files
    gdrive_output_folder_id: str = ""  # Folder ID for output/artifacts

    # LLM Configuration
    llm_provider: str = "mock"  # or "openai" or "anthropic"
    llm_model: str = "gpt-4"
    llm_api_key: str = ""
    llm_temperature: float = 0.1
    llm_max_tokens: int = 2000
    
    # Processing Configuration
    chunk_size: int = 1000  # characters
    chunk_overlap: int = 200
    max_entities_per_chunk: int = 50
    min_entity_confidence: float = 0.3
    
    # Worker Configuration
    worker_max_concurrent_activities: int = 10
    worker_max_concurrent_workflows: int = 100
    
    # Retry Configuration
    activity_retry_max_attempts: int = 3
    activity_retry_initial_interval_seconds: int = 1
    activity_retry_max_interval_seconds: int = 30
    
    # Logging
    log_level: str = "INFO"
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore"
    )


# Singleton instance
settings = Settings()
