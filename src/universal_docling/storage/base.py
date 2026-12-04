"""Storage provider adapter protocol."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from universal_docling.models import StorageMetadata


@runtime_checkable
class StorageProvider(Protocol):
    """Common interface implemented by all storage adapters."""

    @property
    def provider_name(self) -> str:
        """Return the unique identifier for this storage adapter."""
        ...

    def supports_source(self, source: str) -> bool:
        """Return True if this storage adapter can handle the given source URI or path."""
        ...

    def exists(self, source: str) -> bool:
        """Return True if the file exists in this storage backend."""
        ...

    def resolve_filename(self, source: str) -> str:
        """Extract the original filename from the source URI or path."""
        ...

    def get_metadata(self, source: str) -> StorageMetadata:
        """Retrieve file metadata from this storage backend."""
        ...

    def read_bytes(self, source: str) -> bytes:
        """Read the full file contents into memory."""
        ...

    def download_to_path(self, source: str, destination: Path) -> Path:
        """Download or copy the file to a local filesystem path."""
        ...
