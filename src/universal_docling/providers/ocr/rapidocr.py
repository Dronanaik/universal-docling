"""RapidOCR provider adapter."""

from __future__ import annotations

import importlib.util
from typing import Any

from universal_docling.exceptions import OcrExtractionError
from universal_docling.providers.base import OcrRequest, OcrResponse


class RapidOcrProvider:
    """OCR adapter backed by RapidOCR."""

    def __init__(self) -> None:
        self.engine: Any | None = None

    @property
    def provider_name(self) -> str:
        """Return the identifier for this OCR provider."""
        return "rapidocr"

    def is_available(self) -> bool:
        """Return True when rapidocr or rapidocr_onnxruntime is installed."""
        return (
            importlib.util.find_spec("rapidocr") is not None
            or importlib.util.find_spec("rapidocr_onnxruntime") is not None
        )

    def get_engine(self) -> Any:
        """Lazily instantiate the RapidOCR engine."""
        if self.engine is None:
            if importlib.util.find_spec("rapidocr") is not None:
                from rapidocr import RapidOCR

                self.engine = RapidOCR()
            else:
                from rapidocr_onnxruntime import RapidOCR as OnnxRapidOCR

                self.engine = OnnxRapidOCR()
        return self.engine

    def extract_text(self, request: OcrRequest) -> OcrResponse:
        """Extract text from image bytes using RapidOCR."""
        if not self.is_available():
            raise OcrExtractionError(
                "RapidOCR is unavailable. Install 'rapidocr' or 'rapidocr-onnxruntime'.",
                filename=request.filename,
                stage="ocr",
            )
        try:
            engine = self.get_engine()
            raw_result = engine(request.image_bytes)
            lines: list[str] = []
            confidences: list[float] = []

            if hasattr(raw_result, "txts") and raw_result.txts:
                lines.extend(str(item) for item in raw_result.txts)
                if hasattr(raw_result, "scores") and raw_result.scores:
                    confidences.extend(float(score) for score in raw_result.scores)
            elif isinstance(raw_result, tuple) and raw_result and raw_result[0]:
                for item in raw_result[0]:
                    if len(item) >= 3:
                        lines.append(str(item[1]))
                        confidences.append(float(item[2]))

            avg_confidence = sum(confidences) / len(confidences) if confidences else None
            return OcrResponse(
                provider_name=self.provider_name,
                text="\n".join(lines).strip(),
                confidence=avg_confidence,
            )
        except Exception as exc:
            raise OcrExtractionError(
                f"RapidOCR extraction failed: {exc}",
                filename=request.filename,
                stage="ocr",
            ) from exc
