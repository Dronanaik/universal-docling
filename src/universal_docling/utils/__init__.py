"""Utility helpers for universal-docling."""

from universal_docling.utils.file_detection import (
    detect_document_format,
    detect_format_from_magic_bytes,
)
from universal_docling.utils.hashing import compute_file_sha256
from universal_docling.utils.mime_types import resolve_format_group, resolve_mime_type

__all__ = [
    "compute_file_sha256",
    "detect_document_format",
    "detect_format_from_magic_bytes",
    "resolve_format_group",
    "resolve_mime_type",
]
