"""Word document format extraction strategy."""

from __future__ import annotations

from universal_docling.core.docling_engine import DoclingEngine
from universal_docling.formats.base import DoclingFormatExtractor
from universal_docling.models import FormatGroup


class WordFormatExtractor(DoclingFormatExtractor):
    """Primary extractor for DOCX, DOC, ODT, and RTF documents."""

    def __init__(self, docling_engine: DoclingEngine) -> None:
        super().__init__(format_group=FormatGroup.WORD, docling_engine=docling_engine)
