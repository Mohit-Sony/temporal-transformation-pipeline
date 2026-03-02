"""
Service Layer: Google Drive

Handles Google Drive integration for file upload/download.
"""

import os
import io
from pathlib import Path
from typing import List, Dict, Optional

from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload, MediaIoBaseDownload, MediaIoBaseUpload
from googleapiclient.errors import HttpError


SCOPES = ['https://www.googleapis.com/auth/drive']


class GoogleDriveService:
    """
    Google Drive client for file operations.
    Handles authentication and file upload/download.
    """

    def __init__(self, credentials_path: str = "credentials.json", token_path: str = "token.json"):
        """
        Initialize Google Drive service.

        Args:
            credentials_path: Path to OAuth2 credentials file
            token_path: Path to store/load access token
        """
        self.credentials_path = credentials_path
        self.token_path = token_path
        self.creds = None
        self.service = None
        self._authenticate()

    def _authenticate(self):
        """Authenticate with Google Drive API"""
        # Load existing token if available
        if os.path.exists(self.token_path):
            self.creds = Credentials.from_authorized_user_file(self.token_path, SCOPES)

        # Refresh or get new credentials
        if not self.creds or not self.creds.valid:
            if self.creds and self.creds.expired and self.creds.refresh_token:
                self.creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(
                    self.credentials_path, SCOPES
                )
                self.creds = flow.run_local_server(port=0)

            # Save the credentials for next run
            with open(self.token_path, 'w') as token:
                token.write(self.creds.to_json())

        # Build the service
        self.service = build('drive', 'v3', credentials=self.creds)

    def download_file(self, file_id: str, destination: str) -> str:
        """
        Download a file from Google Drive.

        Args:
            file_id: Google Drive file ID
            destination: Local path to save the file

        Returns:
            Path to downloaded file
        """
        try:
            request = self.service.files().get_media(fileId=file_id)
            fh = io.BytesIO()
            downloader = MediaIoBaseDownload(fh, request)

            done = False
            while not done:
                status, done = downloader.next_chunk()
                print(f"Download {int(status.progress() * 100)}%")

            # Write to file
            with open(destination, 'wb') as f:
                f.write(fh.getvalue())

            print(f"✅ Downloaded file to {destination}")
            return destination

        except HttpError as error:
            print(f"❌ Error downloading file: {error}")
            raise

    def download_file_content(self, file_id: str) -> bytes:
        """
        Download file content without saving to disk.

        Args:
            file_id: Google Drive file ID

        Returns:
            File content as bytes
        """
        try:
            request = self.service.files().get_media(fileId=file_id)
            fh = io.BytesIO()
            downloader = MediaIoBaseDownload(fh, request)

            done = False
            while not done:
                status, done = downloader.next_chunk()

            return fh.getvalue()

        except HttpError as error:
            print(f"❌ Error downloading file content: {error}")
            raise

    def upload_file(self, file_path: str, folder_id: Optional[str] = None, filename: Optional[str] = None) -> str:
        """
        Upload a file to Google Drive.

        Args:
            file_path: Local path to file
            folder_id: Optional folder ID to upload to
            filename: Optional custom filename (defaults to original)

        Returns:
            Google Drive file ID
        """
        try:
            file_metadata = {
                'name': filename or Path(file_path).name
            }

            if folder_id:
                file_metadata['parents'] = [folder_id]

            media = MediaFileUpload(file_path, resumable=True)
            file = self.service.files().create(
                body=file_metadata,
                media_body=media,
                fields='id, name, webViewLink'
            ).execute()

            file_id = file.get('id')
            web_link = file.get('webViewLink')
            print(f"✅ Uploaded file: {file.get('name')}")
            print(f"   ID: {file_id}")
            print(f"   Link: {web_link}")

            return file_id

        except HttpError as error:
            print(f"❌ Error uploading file: {error}")
            raise

    def upload_content(self, content: bytes, filename: str, folder_id: Optional[str] = None, mime_type: str = 'text/plain') -> str:
        """
        Upload content directly to Google Drive without saving to disk first.

        Args:
            content: Content to upload as bytes
            filename: Filename for the uploaded file
            folder_id: Optional folder ID to upload to
            mime_type: MIME type of the content

        Returns:
            Google Drive file ID
        """
        try:
            file_metadata = {'name': filename}

            if folder_id:
                file_metadata['parents'] = [folder_id]

            media = MediaIoBaseUpload(
                io.BytesIO(content),
                mimetype=mime_type,
                resumable=True
            )

            file = self.service.files().create(
                body=file_metadata,
                media_body=media,
                fields='id, name, webViewLink'
            ).execute()

            file_id = file.get('id')
            print(f"✅ Uploaded content as: {file.get('name')}")
            print(f"   ID: {file_id}")

            return file_id

        except HttpError as error:
            print(f"❌ Error uploading content: {error}")
            raise

    def list_files(self, folder_id: Optional[str] = None, query: Optional[str] = None, page_size: int = 100) -> List[Dict]:
        """
        List files in Google Drive.

        Args:
            folder_id: Optional folder ID to list files from
            query: Optional custom query string
            page_size: Number of files to return (max 1000)

        Returns:
            List of file metadata dictionaries
        """
        try:
            q = None

            if folder_id:
                q = f"'{folder_id}' in parents and trashed=false"
            elif query:
                q = query
            else:
                q = "trashed=false"

            results = self.service.files().list(
                q=q,
                pageSize=min(page_size, 1000),
                fields="files(id, name, mimeType, createdTime, modifiedTime, size, webViewLink)"
            ).execute()

            files = results.get('files', [])
            return files

        except HttpError as error:
            print(f"❌ Error listing files: {error}")
            raise

    def get_file_metadata(self, file_id: str) -> Dict:
        """
        Get metadata for a specific file.

        Args:
            file_id: Google Drive file ID

        Returns:
            File metadata dictionary
        """
        try:
            file = self.service.files().get(
                fileId=file_id,
                fields="id, name, mimeType, size, createdTime, modifiedTime, webViewLink"
            ).execute()

            return file

        except HttpError as error:
            print(f"❌ Error getting file metadata: {error}")
            raise

    def create_folder(self, folder_name: str, parent_folder_id: Optional[str] = None) -> str:
        """
        Create a folder in Google Drive.

        Args:
            folder_name: Name of the folder
            parent_folder_id: Optional parent folder ID

        Returns:
            Created folder ID
        """
        try:
            file_metadata = {
                'name': folder_name,
                'mimeType': 'application/vnd.google-apps.folder'
            }

            if parent_folder_id:
                file_metadata['parents'] = [parent_folder_id]

            folder = self.service.files().create(
                body=file_metadata,
                fields='id, name'
            ).execute()

            folder_id = folder.get('id')
            print(f"✅ Created folder: {folder.get('name')}")
            print(f"   ID: {folder_id}")

            return folder_id

        except HttpError as error:
            print(f"❌ Error creating folder: {error}")
            raise

    def delete_file(self, file_id: str) -> bool:
        """
        Delete a file from Google Drive.

        Args:
            file_id: Google Drive file ID

        Returns:
            True if successful
        """
        try:
            self.service.files().delete(fileId=file_id).execute()
            print(f"✅ Deleted file: {file_id}")
            return True

        except HttpError as error:
            print(f"❌ Error deleting file: {error}")
            raise
