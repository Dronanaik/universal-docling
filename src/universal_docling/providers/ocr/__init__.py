"""OCR provider adapters for universal-docling."""

from universal_docling.providers.ocr.easyocr import EasyOcrProvider
from universal_docling.providers.ocr.rapidocr import RapidOcrProvider
from universal_docling.providers.ocr.tesseract import TesseractOcrProvider

__all__ = [
    "EasyOcrProvider",
    "RapidOcrProvider",
    "TesseractOcrProvider",
]
