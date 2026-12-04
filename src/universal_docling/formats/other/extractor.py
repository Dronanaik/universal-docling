"""Other document formats (EPUB, Email, Audio, Video) extraction strategy."""

from __future__ import annotations

import email
from email import policy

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


def extract_eml_with_stdlib(source: DocumentSource) -> ExtractionOutput:
    """Parse an RFC 822 .eml email file into structured Markdown sections."""
    message = email.message_from_bytes(source.local_path.read_bytes(), policy=policy.default)
    header_lines: list[str] = []
    for header_name in ("Subject", "From", "To", "Cc", "Date"):
        header_value = message.get(header_name)
        if header_value:
            header_lines.append(f"**{header_name}:** {header_value}")

    body_parts: list[str] = []
    if message.is_multipart():
        for part in message.walk():
            if part.get_content_type() == "text/plain" and not part.get_filename():
                payload = part.get_content()
                if isinstance(payload, str) and payload.strip():
                    body_parts.append(payload.strip())
    else:
        payload = message.get_content()
        if isinstance(payload, str) and payload.strip():
            body_parts.append(payload.strip())

    combined = "\n\n".join(part for part in ["\n".join(header_lines), "\n\n".join(body_parts)] if part)
    return ExtractionOutput(
        units=[
            ContentUnit(
                unit_key="section-1",
                unit_type="section",
                unit_index=1,
                title=str(message.get("Subject") or source.original_filename),
                text=combined,
                engine_name="stdlib_email",
            )
        ],
        engine_name="stdlib_email",
        expected_unit_count=1,
    )


class OtherFormatExtractor(DoclingFormatExtractor):
    """Primary extractor for EPUB, Email, Audio, and Video files."""

    def __init__(self, docling_engine: DoclingEngine) -> None:
        super().__init__(format_group=FormatGroup.OTHER, docling_engine=docling_engine)

    def extract(self, source: DocumentSource, config: ExtractionConfig) -> ExtractionOutput:
        """Handle .eml with stdlib email parser and delegate EPUB/Audio/Video to Docling."""
        if source.detected_format == DocumentFormat.EML:
            return extract_eml_with_stdlib(source)
        return super().extract(source=source, config=config)
