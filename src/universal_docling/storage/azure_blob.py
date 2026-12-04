"""Azure Blob Storage (azure:// and az://) adapter."""

from __future__ import annotations

import importlib.util
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from universal_docling.exceptions import (
    StorageAuthenticationError,
    StorageProviderError,
)
from universal_docling.models import StorageMetadata


def parse_azure_uri(source: str) -> tuple[str, str]:
    """Parse an azure://container/blob or az://container/blob URI."""
    parsed = urlparse(source)
    if parsed.scheme not in ("azure", "az") or not parsed.netloc or not parsed.path.lstrip("/"):
        raise StorageProviderError(
            f"Invalid Azure Blob URI '{source}'. Expected 'azure://<container>/<blob>'.",
            stage="storage:azure_blob",
        )
    return parsed.netloc, parsed.path.lstrip("/")


class AzureBlobStorageProvider:
    """Storage adapter for Azure Blob Storage using managed identity or env configuration."""

    def __init__(
        self,
        account_url: str | None = None,
        service_client_factory: Callable[[], Any] | None = None,
    ) -> None:
        self.account_url = account_url
        self.service_client_factory = service_client_factory
        self.cached_client: Any | None = None

    @property
    def provider_name(self) -> str:
        return "azure_blob"

    def supports_source(self, source: str) -> bool:
        return urlparse(source).scheme in ("azure", "az")

    def get_service_client(self) -> Any:
        """Lazily initialize BlobServiceClient from env connection string or DefaultAzureCredential."""
        if self.cached_client is not None:
            return self.cached_client
        if self.service_client_factory is not None:
            self.cached_client = self.service_client_factory()
            return self.cached_client
        if importlib.util.find_spec("azure.storage.blob") is None:
            raise StorageProviderError(
                "azure-storage-blob is not installed. Install the 'azure' extra.",
                stage="storage:azure_blob",
            )
        try:
            from azure.storage.blob import BlobServiceClient

            connection_string = os.environ.get("AZURE_STORAGE_CONNECTION_STRING")
            if connection_string:
                self.cached_client = BlobServiceClient.from_connection_string(connection_string)
                return self.cached_client

            resolved_url = self.account_url or os.environ.get("AZURE_STORAGE_ACCOUNT_URL")
            if not resolved_url:
                raise StorageAuthenticationError(
                    "Set AZURE_STORAGE_ACCOUNT_URL (for DefaultAzureCredential) or "
                    "AZURE_STORAGE_CONNECTION_STRING.",
                    stage="storage:azure_blob",
                )
            from azure.identity import DefaultAzureCredential

            self.cached_client = BlobServiceClient(
                account_url=resolved_url,
                credential=DefaultAzureCredential(),
            )
            return self.cached_client
        except StorageProviderError:
            raise
        except Exception as exc:
            raise self.classify_azure_error(exc, filename=None) from exc

    def resolve_filename(self, source: str) -> str:
        _, blob_name = parse_azure_uri(source)
        return Path(blob_name).name

    def exists(self, source: str) -> bool:
        container, blob_name = parse_azure_uri(source)
        try:
            blob_client = self.get_service_client().get_blob_client(container=container, blob=blob_name)
            return bool(blob_client.exists())
        except StorageProviderError:
            raise
        except Exception as exc:
            raise self.classify_azure_error(exc, filename=Path(blob_name).name) from exc

    def get_metadata(self, source: str) -> StorageMetadata:
        container, blob_name = parse_azure_uri(source)
        filename = Path(blob_name).name
        try:
            blob_client = self.get_service_client().get_blob_client(container=container, blob=blob_name)
            props = blob_client.get_blob_properties()
            content_settings = getattr(props, "content_settings", None)
            return StorageMetadata(
                provider_name=self.provider_name,
                source_uri=source,
                filename=filename,
                size_bytes=getattr(props, "size", None),
                content_type=getattr(content_settings, "content_type", None),
                etag=getattr(props, "etag", None),
                last_modified=getattr(props, "last_modified", None),
            )
        except StorageProviderError:
            raise
        except Exception as exc:
            raise self.classify_azure_error(exc, filename=filename) from exc

    def read_bytes(self, source: str) -> bytes:
        container, blob_name = parse_azure_uri(source)
        filename = Path(blob_name).name
        try:
            blob_client = self.get_service_client().get_blob_client(container=container, blob=blob_name)
            return bytes(blob_client.download_blob().readall())
        except StorageProviderError:
            raise
        except Exception as exc:
            raise self.classify_azure_error(exc, filename=filename) from exc

    def download_to_path(self, source: str, destination: Path) -> Path:
        data = self.read_bytes(source)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
        return destination

    def classify_azure_error(
        self, exc: Exception, filename: str | None
    ) -> StorageProviderError:
        """Map Azure authentication errors separately from general blob failures."""
        message = str(exc)
        lowered = message.lower()
        if any(token in lowered for token in ("authentication", "authorization", "credential", "401", "403")):
            return StorageAuthenticationError(
                f"Azure Blob authentication failed: {message}",
                filename=filename,
                stage="storage:azure_blob",
            )
        return StorageProviderError(
            f"Azure Blob storage operation failed: {message}",
            filename=filename,
            stage="storage:azure_blob",
        )
