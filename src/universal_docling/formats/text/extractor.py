"""Text, Markdown, HTML, and XML extraction strategy."""

from __future__ import annotations

from universal_docling.config import ExtractionConfig
from universal_docling.core.docling_engine import DoclingEngine
from universal_docling.formats.base import DoclingFormatExtractor
from universal_docling.models import (
    ContentUnit,
    DocumentFormat,
    DocumentSource,
    ExtractionOutput,
    FormatGroup,
)


def read_text_with_encoding_fallback(source: DocumentSource) -> str:
    """Read a text file using UTF-8 with graceful fallback to latin-1."""
    raw_bytes = source.local_path.read_bytes()
    try:
        return raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        return raw_bytes.decode("latin-1", errors="replace")


class TextFormatExtractor(DoclingFormatExtractor):
    """Primary extractor for TXT, Markdown, HTML, and XML files."""

    def __init__(self, docling_engine: DoclingEngine) -> None:
        super().__init__(format_group=FormatGroup.TEXT, docling_engine=docling_engine)

    def extract(self, source: DocumentSource, config: ExtractionConfig) -> ExtractionOutput:
        """Read plain text directly; delegate structured markup (HTML/XML/MD) to Docling."""
        if source.detected_format == DocumentFormat.TXT:
            text_content = read_text_with_encoding_fallback(source)
            return ExtractionOutput(
                units=[
                    ContentUnit(
                        unit_key="section-1",
                        unit_type="section",
                        unit_index=1,
                        title=source.original_filename,
                        text=text_content,
                        engine_name="stdlib_text",
                    )
                ],
                engine_name="stdlib_text",
                expected_unit_count=1,
            )
        return super().extract(source=source, config=config)
