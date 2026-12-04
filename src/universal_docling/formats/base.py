"""Base protocol and shared implementation for format extraction strategies."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from universal_docling.config import ExtractionConfig
from universal_docling.core.docling_engine import DoclingEngine
from universal_docling.models import DocumentSource, ExtractionOutput, FormatGroup


@runtime_checkable
class FormatExtractorStrategy(Protocol):
    """Strategy interface implemented by format-specific extractors."""

    @property
    def format_group(self) -> FormatGroup:
        """Return the logical FormatGroup handled by this strategy."""
        ...

    def extract(self, source: DocumentSource, config: ExtractionConfig) -> ExtractionOutput:
        """Run primary extraction for the given DocumentSource."""
        ...


class DoclingFormatExtractor:
    """Reusable primary extractor delegating conversion to IBM Docling."""

    def __init__(self, format_group: FormatGroup, docling_engine: DoclingEngine) -> None:
        self.assigned_format_group = format_group
        self.docling_engine = docling_engine

    @property
    def format_group(self) -> FormatGroup:
        """Return the logical FormatGroup handled by this extractor."""
        return self.assigned_format_group

    def extract(self, source: DocumentSource, config: ExtractionConfig) -> ExtractionOutput:
        """Execute Docling conversion for the document."""
        return self.docling_engine.convert_document(source=source, config=config)
