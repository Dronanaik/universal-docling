"""Tesseract OCR provider adapter."""

from __future__ import annotations

import importlib.util
import io
import shutil

from universal_docling.exceptions import OcrExtractionError
from universal_docling.providers.base import OcrRequest, OcrResponse


class TesseractOcrProvider:
    """OCR adapter backed by pytesseract and the system tesseract binary."""

    @property
    def provider_name(self) -> str:
        """Return the identifier for this OCR provider."""
        return "tesseract"

    def is_available(self) -> bool:
        """Return True when pytesseract, Pillow, and the tesseract binary are available."""
        return (
            importlib.util.find_spec("pytesseract") is not None
            and importlib.util.find_spec("PIL") is not None
            and shutil.which("tesseract") is not None
        )

    def extract_text(self, request: OcrRequest) -> OcrResponse:
        """Extract text from image bytes using Tesseract OCR."""
        if not self.is_available():
            raise OcrExtractionError(
                "Tesseract OCR is unavailable. Install the 'ocr' extra and system 'tesseract-ocr'.",
                filename=request.filename,
                stage="ocr",
            )
        try:
            import pytesseract
            from PIL import Image

            image = Image.open(io.BytesIO(request.image_bytes))
            lang_arg = "+".join(request.languages) if request.languages else "eng"
            text = str(pytesseract.image_to_string(image, lang=lang_arg)).strip()
            return OcrResponse(provider_name=self.provider_name, text=text)
        except Exception as exc:
            raise OcrExtractionError(
                f"Tesseract OCR failed: {exc}",
                filename=request.filename,
                stage="ocr",
            ) from exc
