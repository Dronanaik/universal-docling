"""Opt-in HTTP/HTTPS storage adapter."""

from __future__ import annotations

from pathlib import Path
from urllib.parse import unquote, urlparse

import httpx

from universal_docling.config import StorageConfig
from universal_docling.exceptions import (
    StorageAuthenticationError,
    StorageProviderError,
)
from universal_docling.models import StorageMetadata


class HttpStorageProvider:
    """Storage adapter for explicitly permitted HTTP/HTTPS document URLs."""

    def __init__(
        self,
        config: StorageConfig | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.config = config or StorageConfig(allow_http_sources=True)
        self.transport = transport

    @property
    def provider_name(self) -> str:
        return "http"

    def supports_source(self, source: str) -> bool:
        return urlparse(source).scheme in ("http", "https")

    def validate_url(self, source: str) -> None:
        """Ensure HTTP sources are enabled and the host is permitted."""
        if not self.config.allow_http_sources:
            raise StorageProviderError(
                "HTTP/HTTPS sources are disabled by default. Set StorageConfig(allow_http_sources=True).",
                stage="storage:http",
            )
        parsed = urlparse(source)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            raise StorageProviderError(
                f"Invalid HTTP/HTTPS URL '{source}'.",
                stage="storage:http",
            )
        if self.config.allowed_http_hosts and parsed.hostname not in self.config.allowed_http_hosts:
            raise StorageProviderError(
                f"Host '{parsed.hostname}' is not in allowed_http_hosts.",
                stage="storage:http",
            )

    def resolve_filename(self, source: str) -> str:
        parsed = urlparse(source)
        candidate = Path(unquote(parsed.path)).name
        return candidate or "downloaded_document"

    def exists(self, source: str) -> bool:
        self.validate_url(source)
        try:
            with httpx.Client(
                timeout=self.config.http_timeout_seconds,
                transport=self.transport,
                follow_redirects=True,
            ) as client:
                response = client.head(source)
                return response.status_code < 400
        except httpx.HTTPError as exc:
            raise StorageProviderError(
                f"Failed to check HTTP resource '{source}': {exc}",
                filename=self.resolve_filename(source),
                stage="storage:http",
            ) from exc

    def get_metadata(self, source: str) -> StorageMetadata:
        self.validate_url(source)
        filename = self.resolve_filename(source)
        try:
            with httpx.Client(
                timeout=self.config.http_timeout_seconds,
                transport=self.transport,
                follow_redirects=True,
            ) as client:
                response = client.head(source)
                if response.status_code in (401, 403):
                    raise StorageAuthenticationError(
                        f"HTTP {response.status_code} accessing '{source}'.",
                        filename=filename,
                        stage="storage:http",
                    )
                response.raise_for_status()
                content_length = response.headers.get("content-length")
                return StorageMetadata(
                    provider_name=self.provider_name,
                    source_uri=source,
                    filename=filename,
                    size_bytes=int(content_length) if content_length and content_length.isdigit() else None,
                    content_type=response.headers.get("content-type"),
                    etag=response.headers.get("etag"),
                )
        except StorageProviderError:
            raise
        except httpx.HTTPError as exc:
            raise StorageProviderError(
                f"Failed to retrieve metadata for '{source}': {exc}",
                filename=filename,
                stage="storage:http",
            ) from exc

    def read_bytes(self, source: str) -> bytes:
        self.validate_url(source)
        filename = self.resolve_filename(source)
        try:
            with httpx.Client(
                timeout=self.config.http_timeout_seconds,
                transport=self.transport,
                follow_redirects=True,
            ) as client:
                response = client.get(source)
                if response.status_code in (401, 403):
                    raise StorageAuthenticationError(
                        f"HTTP {response.status_code} downloading '{source}'.",
                        filename=filename,
                        stage="storage:http",
                    )
                response.raise_for_status()
                return response.content
        except StorageProviderError:
            raise
        except httpx.HTTPError as exc:
            raise StorageProviderError(
                f"Failed to download HTTP resource '{source}': {exc}",
                filename=filename,
                stage="storage:http",
            ) from exc

    def download_to_path(self, source: str, destination: Path) -> Path:
        content = self.read_bytes(source)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        return destination
