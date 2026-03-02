"""
Execution Layer: Ingestion Activities

Stateless, idempotent activities for document ingestion.
"""

import re
import logging
from typing import List
from uuid import uuid4
from datetime import datetime

from temporalio import activity

from src.domain.models import Document, DocumentChunk
from src.services.storage import storage
from src.config.settings import settings

logger = logging.getLogger(__name__)


@activity.defn
async def normalize_text(document_id: str, raw_text: str) -> str:
    """
    Normalize and clean raw text.
    
    Returns:
        URI to normalized text artifact
    """
    logger.info(f"Normalizing text for document {document_id}")
    
    # Simple normalization
    normalized = raw_text.strip()
    normalized = re.sub(r'\s+', ' ', normalized)  # Collapse whitespace
    normalized = re.sub(r'\n{3,}', '\n\n', normalized)  # Max 2 newlines
    
    # Save artifact
    uri = storage.save_artifact(
        artifact_type="normalized",
        document_id=document_id,
        content=normalized,
        filename="normalized.txt"
    )
    
    logger.info(f"Normalized text saved to {uri}")
    return uri


@activity.defn
async def chunk_document(
    document_id: str, 
    normalized_text_uri: str
) -> List[str]:
    """
    Split document into processable chunks.
    
    Returns:
        List of chunk URIs
    """
    logger.info(f"Chunking document {document_id}")
    
    # Load normalized text
    text = storage.load_artifact(normalized_text_uri)
    
    # Simple chunking strategy
    chunk_size = settings.chunk_size
    overlap = settings.chunk_overlap
    
    chunks: List[DocumentChunk] = []
    start = 0
    chunk_index = 0
    
    while start < len(text):
        end = start + chunk_size
        chunk_text = text[start:end]
        
        chunk = DocumentChunk(
            id=f"{document_id}_chunk_{chunk_index}",
            document_id=document_id,
            content=chunk_text,
            chunk_index=chunk_index,
            metadata={
                "start_pos": start,
                "end_pos": end,
                "length": len(chunk_text)
            }
        )
        
        chunks.append(chunk)
        chunk_index += 1
        start = end - overlap
    
    # Save chunks
    chunk_uris = []
    for chunk in chunks:
        uri = storage.save_artifact(
            artifact_type="chunks",
            document_id=document_id,
            content=chunk,
            filename=f"{chunk.id}.json"
        )
        chunk_uris.append(uri)
    
    logger.info(f"Created {len(chunks)} chunks for document {document_id}")
    return chunk_uris


@activity.defn
async def load_chunk(chunk_uri: str) -> DocumentChunk:
    """
    Load a chunk from storage.
    
    Returns:
        DocumentChunk object
    """
    logger.info(f"Loading chunk from {chunk_uri}")
    chunk_data = storage.load_artifact(chunk_uri)
    return DocumentChunk(**chunk_data)
