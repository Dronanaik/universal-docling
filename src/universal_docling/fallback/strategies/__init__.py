"""Fallback extraction strategy implementations."""

from universal_docling.fallback.strategies.excel_fallback import (
    OpenPyxlFallbackStrategy,
    PandasExcelFallbackStrategy,
)
from universal_docling.fallback.strategies.image_fallback import (
    ImageOcrFallbackStrategy,
    ImageVisionFallbackStrategy,
)
from universal_docling.fallback.strategies.pdf_fallback import (
    PdfOcrFallbackStrategy,
    PdfPlumberFallbackStrategy,
    PyMuPdfFallbackStrategy,
    PyPdfFallbackStrategy,
)
from universal_docling.fallback.strategies.powerpoint_fallback import (
    PythonPptxFallbackStrategy,
)
from universal_docling.fallback.strategies.text_fallback import (
    BeautifulSoupHtmlFallbackStrategy,
    StdlibTextFallbackStrategy,
)
from universal_docling.fallback.strategies.word_fallback import (
    LibreOfficeFallbackStrategy,
    PythonDocxFallbackStrategy,
)

__all__ = [
    "BeautifulSoupHtmlFallbackStrategy",
    "ImageOcrFallbackStrategy",
    "ImageVisionFallbackStrategy",
    "LibreOfficeFallbackStrategy",
    "OpenPyxlFallbackStrategy",
    "PandasExcelFallbackStrategy",
    "PdfOcrFallbackStrategy",
    "PdfPlumberFallbackStrategy",
    "PyMuPdfFallbackStrategy",
    "PyPdfFallbackStrategy",
    "PythonDocxFallbackStrategy",
    "PythonPptxFallbackStrategy",
    "StdlibTextFallbackStrategy",
]
