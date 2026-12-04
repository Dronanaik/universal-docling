"""Excel and spreadsheet format extraction strategy."""

from __future__ import annotations

from universal_docling.core.docling_engine import DoclingEngine
from universal_docling.formats.base import DoclingFormatExtractor
from universal_docling.models import FormatGroup


class ExcelFormatExtractor(DoclingFormatExtractor):
    """Primary extractor for XLSX, XLS, CSV, and ODS spreadsheets."""

    def __init__(self, docling_engine: DoclingEngine) -> None:
        super().__init__(format_group=FormatGroup.EXCEL, docling_engine=docling_engine)
