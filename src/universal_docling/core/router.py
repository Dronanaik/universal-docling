"""Format detection and strategy routing."""

from __future__ import annotations

from universal_docling.core.registry import ProviderRegistry
from universal_docling.exceptions import UnsupportedFormatError
from universal_docling.formats.base import FormatExtractorStrategy
from universal_docling.models import DocumentFormat, DocumentSource
from universal_docling.utils.file_detection import detect_document_format


class FormatRouter:
    """Detects document format and resolves the matching extraction strategy."""

    def __init__(self, registry: ProviderRegistry) -> None:
        self.registry = registry

    def resolve_source_format(self, source: DocumentSource) -> DocumentSource:
        """Populate detected_format and format_group on DocumentSource if unset."""
        if source.detected_format != DocumentFormat.UNKNOWN and source.format_group is not None:
            return source

        detected_format, format_group = detect_document_format(
            file_path=source.local_path,
            original_filename=source.original_filename,
            content_type=source.content_type,
        )
        if detected_format == DocumentFormat.UNKNOWN or format_group is None:
            raise UnsupportedFormatError(
                f"Unsupported or unrecognized file format for '{source.original_filename}'.",
                filename=source.original_filename,
                stage="format_detection",
            )
        return source.model_copy(
            update={"detected_format": detected_format, "format_group": format_group}
        )

    def select_extractor(self, source: DocumentSource) -> FormatExtractorStrategy:
        """Select the registered FormatExtractorStrategy for the source's FormatGroup."""
        if source.format_group is None:
            raise UnsupportedFormatError(
                f"No format group resolved for '{source.original_filename}'.",
                filename=source.original_filename,
                stage="format_routing",
            )
        extractor = self.registry.get_format_extractor(source.format_group)
        if extractor is None:
            raise UnsupportedFormatError(
                f"No extractor registered for format group '{source.format_group.value}'.",
                filename=source.original_filename,
                stage="format_routing",
            )
        return extractor
