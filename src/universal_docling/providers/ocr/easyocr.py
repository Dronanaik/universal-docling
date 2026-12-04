"""EasyOCR provider adapter."""

from __future__ import annotations

import importlib.util
from typing import Any

from universal_docling.exceptions import OcrExtractionError
from universal_docling.providers.base import OcrRequest, OcrResponse


class EasyOcrProvider:
    """OCR adapter backed by EasyOCR."""

    def __init__(self, use_gpu: bool = False) -> None:
        self.use_gpu = use_gpu
        self.readers: dict[tuple[str, ...], Any] = {}

    @property
    def provider_name(self) -> str:
        """Return the identifier for this OCR provider."""
        return "easyocr"

    def is_available(self) -> bool:
        """Return True when easyocr is installed."""
        return importlib.util.find_spec("easyocr") is not None

    def get_reader(self, languages: list[str]) -> Any:
        """Lazily initialize and cache an EasyOCR Reader for the requested languages."""
        key = tuple(languages or ["en"])
        if key not in self.readers:
            import easyocr

            self.readers[key] = easyocr.Reader(list(key), gpu=self.use_gpu)
        return self.readers[key]

    def extract_text(self, request: OcrRequest) -> OcrResponse:
        """Extract text from image bytes using EasyOCR."""
        if not self.is_available():
            raise OcrExtractionError(
                "EasyOCR is unavailable. Install the 'ocr' extra to enable EasyOCR.",
                filename=request.filename,
                stage="ocr",
            )
        try:
            reader = self.get_reader(request.languages)
            results = reader.readtext(request.image_bytes)
            lines: list[str] = []
            confidences: list[float] = []
            for item in results:
                if len(item) >= 3:
                    lines.append(str(item[1]))
                    confidences.append(float(item[2]))
            avg_confidence = (
                sum(confidences) / len(confidences) if confidences else None
            )
            return OcrResponse(
                provider_name=self.provider_name,
                text="\n".join(lines).strip(),
                confidence=avg_confidence,
            )
        except Exception as exc:
            raise OcrExtractionError(
                f"EasyOCR extraction failed: {exc}",
                filename=request.filename,
                stage="ocr",
            ) from exc
