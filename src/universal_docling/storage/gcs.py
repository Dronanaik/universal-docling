"""Google Cloud Storage (gs://) adapter."""

from __future__ import annotations

import importlib.util
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from universal_docling.exceptions import (
    StorageAuthenticationError,
    StorageProviderError,
)
from universal_docling.models import StorageMetadata


def parse_gcs_uri(source: str) -> tuple[str, str]:
    """Parse a gs://bucket/object URI into (bucket_name, blob_name)."""
    parsed = urlparse(source)
    if parsed.scheme != "gs" or not parsed.netloc or not parsed.path.lstrip("/"):
        raise StorageProviderError(
            f"Invalid GCS URI '{source}'. Expected format 'gs://<bucket>/<object>'.",
            stage="storage:gcs",
        )
    return parsed.netloc, parsed.path.lstrip("/")


class GcsStorageProvider:
    """Storage adapter for Google Cloud Storage using Application Default Credentials."""

    def __init__(self, client_factory: Callable[[], Any] | None = None) -> None:
        self.client_factory = client_factory
        self.cached_client: Any | None = None

    @property
    def provider_name(self) -> str:
        return "gcs"

    def supports_source(self, source: str) -> bool:
        return urlparse(source).scheme == "gs"

    def get_client(self) -> Any:
        """Lazily initialize the google-cloud-storage client."""
        if self.cached_client is not None:
            return self.cached_client
        if self.client_factory is not None:
            self.cached_client = self.client_factory()
            return self.cached_client
        if importlib.util.find_spec("google.cloud.storage") is None:
            raise StorageProviderError(
                "google-cloud-storage is not installed. Install the 'gcs' extra.",
                stage="storage:gcs",
            )
        try:
            from google.cloud import storage

            self.cached_client = storage.Client()
            return self.cached_client
        except Exception as exc:
            raise self.classify_gcs_error(exc, filename=None) from exc

    def resolve_filename(self, source: str) -> str:
        _, blob_name = parse_gcs_uri(source)
        return Path(blob_name).name

    def exists(self, source: str) -> bool:
        bucket_name, blob_name = parse_gcs_uri(source)
        try:
            client = self.get_client()
            return bool(client.bucket(bucket_name).blob(blob_name).exists())
        except StorageProviderError:
            raise
        except Exception as exc:
            raise self.classify_gcs_error(exc, filename=Path(blob_name).name) from exc

    def get_metadata(self, source: str) -> StorageMetadata:
        bucket_name, blob_name = parse_gcs_uri(source)
        filename = Path(blob_name).name
        try:
            client = self.get_client()
            blob = client.bucket(bucket_name).blob(blob_name)
            if hasattr(blob, "reload"):
                blob.reload()
            return StorageMetadata(
                provider_name=self.provider_name,
                source_uri=source,
                filename=filename,
                size_bytes=getattr(blob, "size", None),
                content_type=getattr(blob, "content_type", None),
                etag=getattr(blob, "etag", None),
                last_modified=getattr(blob, "updated", None),
            )
        except StorageProviderError:
            raise
        except Exception as exc:
            raise self.classify_gcs_error(exc, filename=filename) from exc

    def read_bytes(self, source: str) -> bytes:
        bucket_name, blob_name = parse_gcs_uri(source)
        filename = Path(blob_name).name
        try:
            client = self.get_client()
            return bytes(client.bucket(bucket_name).blob(blob_name).download_as_bytes())
        except StorageProviderError:
            raise
        except Exception as exc:
            raise self.classify_gcs_error(exc, filename=filename) from exc

    def download_to_path(self, source: str, destination: Path) -> Path:
        bucket_name, blob_name = parse_gcs_uri(source)
        filename = Path(blob_name).name
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            client = self.get_client()
            client.bucket(bucket_name).blob(blob_name).download_to_filename(str(destination))
            return destination
        except StorageProviderError:
            raise
        except Exception as exc:
            raise self.classify_gcs_error(exc, filename=filename) from exc

    def classify_gcs_error(
        self, exc: Exception, filename: str | None
    ) -> StorageProviderError:
        """Map authentication errors separately from general GCS storage failures."""
        message = str(exc)
        lowered = message.lower()
        if any(token in lowered for token in ("credential", "unauthorized", "forbidden", "403", "401")):
            return StorageAuthenticationError(
                f"GCS authentication/authorization failed: {message}",
                filename=filename,
                stage="storage:gcs",
            )
        return StorageProviderError(
            f"GCS storage operation failed: {message}",
            filename=filename,
            stage="storage:gcs",
        )
