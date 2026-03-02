"""
Service Layer: Storage

Handles artifact persistence (S3, MinIO, Google Drive, or local filesystem).
"""

import json
import os
from pathlib import Path
from typing import Any, Optional
from datetime import datetime

from src.config.settings import settings


class StorageService:
    """
    Abstract storage for artifacts.
    Can be backed by S3, MinIO, Google Drive, or local filesystem.
    """

    def __init__(self):
        self.storage_type = settings.storage_type

        if self.storage_type == "local":
            self.base_path = Path(settings.storage_path)
            self.base_path.mkdir(parents=True, exist_ok=True)
        elif self.storage_type == "google_drive":
            from src.services.google_drive import GoogleDriveService
            self.gdrive = GoogleDriveService(
                credentials_path=settings.gdrive_credentials_path,
                token_path=settings.gdrive_token_path
            )
            self.gdrive_input_folder_id = settings.gdrive_input_folder_id
            self.gdrive_output_folder_id = settings.gdrive_output_folder_id
    
    def save_artifact(
        self, 
        artifact_type: str,
        document_id: str,
        content: Any,
        filename: Optional[str] = None
    ) -> str:
        """
        Save an artifact and return its reference URI.
        
        Args:
            artifact_type: "raw", "chunks", "extraction", "validation"
            document_id: Document identifier
            content: Content to save (dict, str, bytes)
            filename: Optional specific filename
            
        Returns:
            URI reference to saved artifact
        """
        if filename is None:
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            filename = f"{artifact_type}_{timestamp}.json"
        
        if self.storage_type == "local":
            return self._save_local(artifact_type, document_id, content, filename)
        elif self.storage_type in ["s3", "minio"]:
            return self._save_s3(artifact_type, document_id, content, filename)
        elif self.storage_type == "google_drive":
            return self._save_gdrive(artifact_type, document_id, content, filename)
        else:
            raise ValueError(f"Unknown storage type: {self.storage_type}")
    
    def load_artifact(self, uri: str) -> Any:
        """
        Load an artifact by URI.
        
        Returns:
            Deserialized content
        """
        if self.storage_type == "local":
            return self._load_local(uri)
        elif self.storage_type in ["s3", "minio"]:
            return self._load_s3(uri)
        elif self.storage_type == "google_drive":
            return self._load_gdrive(uri)
        else:
            raise ValueError(f"Unknown storage type: {self.storage_type}")
    
    def _save_local(
        self, 
        artifact_type: str, 
        document_id: str, 
        content: Any, 
        filename: str
    ) -> str:
        """Save to local filesystem"""
        artifact_dir = self.base_path / artifact_type / document_id
        artifact_dir.mkdir(parents=True, exist_ok=True)
        
        file_path = artifact_dir / filename
        
        # Serialize content
        if isinstance(content, (dict, list)):
            file_path.write_text(json.dumps(content, indent=2))
        elif isinstance(content, str):
            file_path.write_text(content)
        elif isinstance(content, bytes):
            file_path.write_bytes(content)
        else:
            # Assume Pydantic model
            file_path.write_text(content.model_dump_json(indent=2))
        
        # Return URI
        return f"file://{file_path.absolute()}"
    
    def _load_local(self, uri: str) -> Any:
        """Load from local filesystem"""
        path = uri.replace("file://", "")
        file_path = Path(path)
        
        if not file_path.exists():
            raise FileNotFoundError(f"Artifact not found: {uri}")
        
        # Try to load as JSON first
        try:
            return json.loads(file_path.read_text())
        except json.JSONDecodeError:
            # Return as text
            return file_path.read_text()
    
    def _save_s3(
        self, 
        artifact_type: str, 
        document_id: str, 
        content: Any, 
        filename: str
    ) -> str:
        """Save to S3/MinIO (placeholder for now)"""
        # TODO: Implement S3 storage
        # For now, fall back to local
        print("⚠️  S3 storage not implemented, using local fallback")
        return self._save_local(artifact_type, document_id, content, filename)
    
    def _load_s3(self, uri: str) -> Any:
        """Load from S3/MinIO (placeholder)"""
        # TODO: Implement S3 retrieval
        print("⚠️  S3 storage not implemented, using local fallback")
        return self._load_local(uri)

    def _save_gdrive(
        self,
        artifact_type: str,
        document_id: str,
        content: Any,
        filename: str
    ) -> str:
        """Save to Google Drive"""
        # Serialize content
        if isinstance(content, (dict, list)):
            content_bytes = json.dumps(content, indent=2).encode('utf-8')
            mime_type = 'application/json'
        elif isinstance(content, str):
            content_bytes = content.encode('utf-8')
            mime_type = 'text/plain'
        elif isinstance(content, bytes):
            content_bytes = content
            mime_type = 'application/octet-stream'
        else:
            # Assume Pydantic model
            content_bytes = content.model_dump_json(indent=2).encode('utf-8')
            mime_type = 'application/json'

        # Create artifact-specific folder structure in output folder
        # output_folder / artifact_type / document_id / filename
        try:
            # Check if artifact_type folder exists, create if not
            artifact_folders = self.gdrive.list_files(
                folder_id=self.gdrive_output_folder_id,
                query=f"name='{artifact_type}' and mimeType='application/vnd.google-apps.folder' and trashed=false"
            )

            if artifact_folders:
                artifact_folder_id = artifact_folders[0]['id']
            else:
                artifact_folder_id = self.gdrive.create_folder(
                    artifact_type,
                    self.gdrive_output_folder_id
                )

            # Check if document_id folder exists, create if not
            doc_folders = self.gdrive.list_files(
                folder_id=artifact_folder_id,
                query=f"name='{document_id}' and mimeType='application/vnd.google-apps.folder' and trashed=false"
            )

            if doc_folders:
                doc_folder_id = doc_folders[0]['id']
            else:
                doc_folder_id = self.gdrive.create_folder(
                    document_id,
                    artifact_folder_id
                )

            # Upload file
            file_id = self.gdrive.upload_content(
                content_bytes,
                filename,
                doc_folder_id,
                mime_type
            )

            # Return URI in format: gdrive://file_id
            return f"gdrive://{file_id}"

        except Exception as e:
            print(f"❌ Error saving to Google Drive: {e}")
            raise

    def _load_gdrive(self, uri: str) -> Any:
        """Load from Google Drive"""
        # Parse URI: gdrive://file_id
        file_id = uri.replace("gdrive://", "")

        try:
            # Download file content
            content_bytes = self.gdrive.download_file_content(file_id)

            # Try to parse as JSON first
            try:
                return json.loads(content_bytes.decode('utf-8'))
            except json.JSONDecodeError:
                # Return as text
                return content_bytes.decode('utf-8')

        except Exception as e:
            print(f"❌ Error loading from Google Drive: {e}")
            raise

    def download_from_gdrive(self, file_id: str, destination: str) -> str:
        """
        Download a file from Google Drive.

        Args:
            file_id: Google Drive file ID
            destination: Local path to save file

        Returns:
            Path to downloaded file
        """
        if self.storage_type != "google_drive":
            raise ValueError("Storage type must be 'google_drive' to use this method")

        return self.gdrive.download_file(file_id, destination)

    def upload_to_gdrive(self, file_path: str, folder_id: Optional[str] = None) -> str:
        """
        Upload a file to Google Drive.

        Args:
            file_path: Local path to file
            folder_id: Optional folder ID (defaults to input folder)

        Returns:
            Google Drive file ID
        """
        if self.storage_type != "google_drive":
            raise ValueError("Storage type must be 'google_drive' to use this method")

        target_folder = folder_id or self.gdrive_input_folder_id
        return self.gdrive.upload_file(file_path, target_folder)

    def list_gdrive_files(self, folder_id: Optional[str] = None) -> list:
        """
        List files in Google Drive folder.

        Args:
            folder_id: Optional folder ID (defaults to input folder)

        Returns:
            List of file metadata
        """
        if self.storage_type != "google_drive":
            raise ValueError("Storage type must be 'google_drive' to use this method")

        target_folder = folder_id or self.gdrive_input_folder_id
        return self.gdrive.list_files(folder_id=target_folder)


# Singleton instance
storage = StorageService()
