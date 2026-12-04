"""AWS S3 (s3://) storage adapter."""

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


def parse_s3_uri(source: str) -> tuple[str, str]:
    """Parse an s3://bucket/key URI into (bucket_name, object_key)."""
    parsed = urlparse(source)
    if parsed.scheme != "s3" or not parsed.netloc or not parsed.path.lstrip("/"):
        raise StorageProviderError(
            f"Invalid S3 URI '{source}'. Expected format 's3://<bucket>/<key>'.",
            stage="storage:s3",
        )
    return parsed.netloc, parsed.path.lstrip("/")


class S3StorageProvider:
    """Storage adapter for AWS S3 using standard AWS credential chains / IAM roles."""

    def __init__(self, client_factory: Callable[[], Any] | None = None) -> None:
        self.client_factory = client_factory
        self.cached_client: Any | None = None

    @property
    def provider_name(self) -> str:
        return "s3"

    def supports_source(self, source: str) -> bool:
        return urlparse(source).scheme == "s3"

    def get_client(self) -> Any:
        """Lazily initialize the boto3 S3 client."""
        if self.cached_client is not None:
            return self.cached_client
        if self.client_factory is not None:
            self.cached_client = self.client_factory()
            return self.cached_client
        if importlib.util.find_spec("boto3") is None:
            raise StorageProviderError(
                "boto3 is not installed. Install the 's3' extra.",
                stage="storage:s3",
            )
        try:
            import boto3

            self.cached_client = boto3.client("s3")
            return self.cached_client
        except Exception as exc:
            raise self.classify_s3_error(exc, filename=None) from exc

    def resolve_filename(self, source: str) -> str:
        _, object_key = parse_s3_uri(source)
        return Path(object_key).name

    def exists(self, source: str) -> bool:
        bucket, key = parse_s3_uri(source)
        try:
            self.get_client().head_object(Bucket=bucket, Key=key)
            return True
        except StorageProviderError:
            raise
        except Exception as exc:
            message = str(exc).lower()
            if "404" in message or "not found" in message or "nosuchkey" in message:
                return False
            raise self.classify_s3_error(exc, filename=Path(key).name) from exc

    def get_metadata(self, source: str) -> StorageMetadata:
        bucket, key = parse_s3_uri(source)
        filename = Path(key).name
        try:
            response = self.get_client().head_object(Bucket=bucket, Key=key)
            return StorageMetadata(
                provider_name=self.provider_name,
                source_uri=source,
                filename=filename,
                size_bytes=response.get("ContentLength"),
                content_type=response.get("ContentType"),
                etag=response.get("ETag"),
                last_modified=response.get("LastModified"),
            )
        except StorageProviderError:
            raise
        except Exception as exc:
            raise self.classify_s3_error(exc, filename=filename) from exc

    def read_bytes(self, source: str) -> bytes:
        bucket, key = parse_s3_uri(source)
        filename = Path(key).name
        try:
            response = self.get_client().get_object(Bucket=bucket, Key=key)
            return bytes(response["Body"].read())
        except StorageProviderError:
            raise
        except Exception as exc:
            raise self.classify_s3_error(exc, filename=filename) from exc

    def download_to_path(self, source: str, destination: Path) -> Path:
        bucket, key = parse_s3_uri(source)
        filename = Path(key).name
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            self.get_client().download_file(bucket, key, str(destination))
            return destination
        except StorageProviderError:
            raise
        except Exception as exc:
            raise self.classify_s3_error(exc, filename=filename) from exc

    def classify_s3_error(
        self, exc: Exception, filename: str | None
    ) -> StorageProviderError:
        """Map AWS credential/permission failures to StorageAuthenticationError."""
        message = str(exc)
        lowered = message.lower()
        if any(
            token in lowered
            for token in ("accessdenied", "nocredentials", "invalidaccesskeyid", "403", "401")
        ):
            return StorageAuthenticationError(
                f"AWS S3 authentication/authorization failed: {message}",
                filename=filename,
                stage="storage:s3",
            )
        return StorageProviderError(
            f"AWS S3 storage operation failed: {message}",
            filename=filename,
            stage="storage:s3",
        )
