"""Local filesystem storage adapter."""

from __future__ import annotations

import mimetypes
import shutil
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import unquote, urlparse

from universal_docling.exceptions import StorageProviderError
from universal_docling.models import StorageMetadata


class LocalStorageProvider:
    """Storage adapter for local filesystem paths and file:// URIs."""

    @property
    def provider_name(self) -> str:
        """Return the identifier for the local storage adapter."""
        return "local"

    def supports_source(self, source: str) -> bool:
        """Return True for local paths and file:// URIs."""
        parsed = urlparse(source)
        return parsed.scheme in ("", "file")

    def resolve_local_path(self, source: str) -> Path:
        """Convert a local path or file:// URI into a resolved Path."""
        parsed = urlparse(source)
        if parsed.scheme == "file":
            raw_path = unquote(parsed.path)
            return Path(raw_path).expanduser().resolve()
        return Path(source).expanduser().resolve()

    def exists(self, source: str) -> bool:
        """Return True if the local file exists and is a regular file."""
        return self.resolve_local_path(source).is_file()

    def resolve_filename(self, source: str) -> str:
        """Return the basename of the local file."""
        path = self.resolve_local_path(source)
        if not path.name:
            raise StorageProviderError(
                f"Unable to determine filename from local source '{source}'.",
                stage="storage",
            )
        return path.name

    def get_metadata(self, source: str) -> StorageMetadata:
        """Return filesystem metadata for the local file."""
        path = self.resolve_local_path(source)
        if not path.is_file():
            raise StorageProviderError(
                f"Local file not found: '{path}'.",
                filename=path.name or source,
                stage="storage",
            )
        try:
            stat_result = path.stat()
        except OSError as exc:
            raise StorageProviderError(
                f"Failed to read metadata for local file '{path}': {exc}",
                filename=path.name,
                stage="storage",
            ) from exc

        content_type, _ = mimetypes.guess_type(path.name)
        return StorageMetadata(
            provider_name=self.provider_name,
            source_uri=str(path),
            filename=path.name,
            size_bytes=stat_result.st_size,
            content_type=content_type,
            last_modified=datetime.fromtimestamp(stat_result.st_mtime, tz=UTC),
        )

    def read_bytes(self, source: str) -> bytes:
        """Read all bytes from the local file."""
        path = self.resolve_local_path(source)
        if not path.is_file():
            raise StorageProviderError(
                f"Local file not found: '{path}'.",
                filename=path.name or source,
                stage="storage",
            )
        try:
            return path.read_bytes()
        except OSError as exc:
            raise StorageProviderError(
                f"Failed to read local file '{path}': {exc}",
                filename=path.name,
                stage="storage",
            ) from exc

    def download_to_path(self, source: str, destination: Path) -> Path:
        """Copy the local file to the specified destination path."""
        source_path = self.resolve_local_path(source)
        if not source_path.is_file():
            raise StorageProviderError(
                f"Local file not found: '{source_path}'.",
                filename=source_path.name or source,
                stage="storage",
            )
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source_path, destination)
            return destination
        except OSError as exc:
            raise StorageProviderError(
                f"Failed to copy local file '{source_path}' to '{destination}': {exc}",
                filename=source_path.name,
                stage="storage",
            ) from exc
