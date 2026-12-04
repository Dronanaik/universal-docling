"""File format detection combining extensions, MIME hints, and magic bytes."""

from __future__ import annotations

from pathlib import Path

from universal_docling.models import DocumentFormat, FormatGroup
from universal_docling.utils.mime_types import (
    EXTENSION_TO_FORMAT,
    MIME_TO_FORMAT,
    resolve_format_group,
)


def detect_format_from_magic_bytes(file_path: Path) -> DocumentFormat:
    """Inspect leading file bytes to identify common binary formats."""
    try:
        with file_path.open("rb") as file_handle:
            header = file_handle.read(16)
    except OSError:
        return DocumentFormat.UNKNOWN

    if header.startswith(b"%PDF-"):
        return DocumentFormat.PDF
    if header.startswith(b"\x89PNG\r\n\x1a\n"):
        return DocumentFormat.PNG
    if header.startswith(b"\xff\xd8\xff"):
        return DocumentFormat.JPEG
    if header.startswith((b"II*\x00", b"MM\x00*")):
        return DocumentFormat.TIFF
    if header.startswith(b"BM"):
        return DocumentFormat.BMP
    if header.startswith((b"GIF87a", b"GIF89a")):
        return DocumentFormat.GIF
    if len(header) >= 12 and header[:4] == b"RIFF" and header[8:12] == b"WEBP":
        return DocumentFormat.WEBP
    if header.startswith(b"{\\rtf"):
        return DocumentFormat.RTF
    return DocumentFormat.UNKNOWN


def detect_document_format(
    file_path: Path,
    original_filename: str | None = None,
    content_type: str | None = None,
) -> tuple[DocumentFormat, FormatGroup | None]:
    """Detect DocumentFormat and FormatGroup from filename, MIME type, and magic bytes."""
    candidate_name = original_filename or file_path.name
    extension = Path(candidate_name).suffix.lower()

    detected = EXTENSION_TO_FORMAT.get(extension, DocumentFormat.UNKNOWN)
    if detected == DocumentFormat.UNKNOWN and content_type:
        normalized_mime = content_type.split(";")[0].strip().lower()
        if normalized_mime.startswith("audio/"):
            detected = DocumentFormat.AUDIO
        elif normalized_mime.startswith("video/"):
            detected = DocumentFormat.VIDEO
        else:
            detected = MIME_TO_FORMAT.get(normalized_mime, DocumentFormat.UNKNOWN)

    if detected == DocumentFormat.UNKNOWN and file_path.is_file():
        detected = detect_format_from_magic_bytes(file_path)

    return detected, resolve_format_group(detected)
