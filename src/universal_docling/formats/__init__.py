"""Format-specific extraction strategies."""

from universal_docling.formats.base import (
    DoclingFormatExtractor,
    FormatExtractorStrategy,
)
from universal_docling.formats.excel import ExcelFormatExtractor
from universal_docling.formats.images import ImageFormatExtractor
from universal_docling.formats.other import OtherFormatExtractor
from universal_docling.formats.pdf import PdfFormatExtractor
from universal_docling.formats.powerpoint import PowerPointFormatExtractor
from universal_docling.formats.text import TextFormatExtractor
from universal_docling.formats.word import WordFormatExtractor

__all__ = [
    "DoclingFormatExtractor",
    "ExcelFormatExtractor",
    "FormatExtractorStrategy",
    "ImageFormatExtractor",
    "OtherFormatExtractor",
    "PdfFormatExtractor",
    "PowerPointFormatExtractor",
    "TextFormatExtractor",
    "WordFormatExtractor",
]
