"""Traditional and OCR fallback strategies for PDF documents."""

from __future__ import annotations

import importlib.util
import io
from typing import Any

from universal_docling.config import ExtractionConfig
from universal_docling.core.registry import ProviderRegistry
from universal_docling.exceptions import FallbackExtractionError
from universal_docling.models import (
    ContentUnit,
    DocumentSource,
    ExtractionOutput,
    TableData,
)
from universal_docling.providers.base import OcrRequest


class PyMuPdfFallbackStrategy:
    """Fallback PDF extractor using PyMuPDF (fitz)."""

    @property
    def strategy_name(self) -> str:
        return "pymupdf"

    def is_available(self) -> bool:
        return importlib.util.find_spec("fitz") is not None

    def extract(self, source: DocumentSource, config: ExtractionConfig) -> ExtractionOutput:
        if not self.is_available():
            raise FallbackExtractionError(
                "PyMuPDF (fitz) is not installed. Install the 'pdf' extra.",
                filename=source.original_filename,
                stage="fallback:pymupdf",
            )
        try:
            import fitz

            units: list[ContentUnit] = []
            with fitz.open(source.local_path) as document:
                total_pages = len(document)
                for index, page in enumerate(document, start=1):
                    text = str(page.get_text("text")).strip()
                    units.append(
                        ContentUnit(
                            unit_key=f"page-{index}",
                            unit_type="page",
                            unit_index=index,
                            title=f"Page {index}",
                            text=text,
                            engine_name=self.strategy_name,
                        )
                    )
            return ExtractionOutput(
                units=units,
                engine_name=self.strategy_name,
                expected_unit_count=total_pages,
            )
        except Exception as exc:
            raise FallbackExtractionError(
                f"PyMuPDF extraction failed: {exc}",
                filename=source.original_filename,
                stage="fallback:pymupdf",
            ) from exc


class PdfPlumberFallbackStrategy:
    """Fallback PDF extractor using pdfplumber for text and table preservation."""

    @property
    def strategy_name(self) -> str:
        return "pdfplumber"

    def is_available(self) -> bool:
        return importlib.util.find_spec("pdfplumber") is not None

    def extract(self, source: DocumentSource, config: ExtractionConfig) -> ExtractionOutput:
        if not self.is_available():
            raise FallbackExtractionError(
                "pdfplumber is not installed. Install the 'pdf' extra.",
                filename=source.original_filename,
                stage="fallback:pdfplumber",
            )
        try:
            import pdfplumber

            units: list[ContentUnit] = []
            with pdfplumber.open(source.local_path) as pdf:
                total_pages = len(pdf.pages)
                for index, page in enumerate(pdf.pages, start=1):
                    text = str(page.extract_text() or "").strip()
                    raw_tables = page.extract_tables() or []
                    tables: list[TableData] = []
                    for raw_table in raw_tables:
                        cleaned_rows = [
                            [str(cell or "").strip() for cell in row]
                            for row in raw_table
                            if row and any(cell is not None and str(cell).strip() for cell in row)
                        ]
                        if cleaned_rows:
                            headers = cleaned_rows[0]
                            body_rows = cleaned_rows[1:]
                            tables.append(TableData(headers=headers, rows=body_rows))
                    units.append(
                        ContentUnit(
                            unit_key=f"page-{index}",
                            unit_type="page",
                            unit_index=index,
                            title=f"Page {index}",
                            text=text,
                            tables=tables,
                            engine_name=self.strategy_name,
                        )
                    )
            return ExtractionOutput(
                units=units,
                engine_name=self.strategy_name,
                expected_unit_count=total_pages,
            )
        except Exception as exc:
            raise FallbackExtractionError(
                f"pdfplumber extraction failed: {exc}",
                filename=source.original_filename,
                stage="fallback:pdfplumber",
            ) from exc


class PyPdfFallbackStrategy:
    """Fallback PDF extractor using pypdf."""

    @property
    def strategy_name(self) -> str:
        return "pypdf"

    def is_available(self) -> bool:
        return importlib.util.find_spec("pypdf") is not None

    def extract(self, source: DocumentSource, config: ExtractionConfig) -> ExtractionOutput:
        if not self.is_available():
            raise FallbackExtractionError(
                "pypdf is not installed. Install the 'pdf' extra.",
                filename=source.original_filename,
                stage="fallback:pypdf",
            )
        try:
            from pypdf import PdfReader

            reader = PdfReader(str(source.local_path))
            total_pages = len(reader.pages)
            units: list[ContentUnit] = []
            for index, page in enumerate(reader.pages, start=1):
                text = str(page.extract_text() or "").strip()
                units.append(
                    ContentUnit(
                        unit_key=f"page-{index}",
                        unit_type="page",
                        unit_index=index,
                        title=f"Page {index}",
                        text=text,
                        engine_name=self.strategy_name,
                    )
                )
            return ExtractionOutput(
                units=units,
                engine_name=self.strategy_name,
                expected_unit_count=total_pages,
            )
        except Exception as exc:
            raise FallbackExtractionError(
                f"pypdf extraction failed: {exc}",
                filename=source.original_filename,
                stage="fallback:pypdf",
            ) from exc


class PdfOcrFallbackStrategy:
    """Fallback PDF extractor that renders pages to images and applies registered OCR providers."""

    def __init__(self, registry: ProviderRegistry) -> None:
        self.registry = registry

    @property
    def strategy_name(self) -> str:
        return "ocr"

    def is_available(self) -> bool:
        has_renderer = (
            importlib.util.find_spec("pypdfium2") is not None
            or importlib.util.find_spec("fitz") is not None
        )
        return has_renderer and bool(self.registry.ocr_providers)

    def render_pdf_pages_as_png(self, source: DocumentSource) -> list[bytes]:
        """Render each PDF page to PNG bytes using pypdfium2 or PyMuPDF."""
        if importlib.util.find_spec("pypdfium2") is not None:
            import pypdfium2

            pdf = pypdfium2.PdfDocument(str(source.local_path))
            rendered_pages: list[bytes] = []
            try:
                for page_index in range(len(pdf)):
                    page = pdf[page_index]
                    pil_image = page.render(scale=2).to_pil()
                    buffer = io.BytesIO()
                    pil_image.save(buffer, format="PNG")
                    rendered_pages.append(buffer.getvalue())
            finally:
                pdf.close()
            return rendered_pages

        if importlib.util.find_spec("fitz") is not None:
            import fitz

            rendered_pages = []
            with fitz.open(source.local_path) as document:
                for page in document:
                    pixmap = page.get_pixmap(dpi=200)
                    rendered_pages.append(pixmap.tobytes("png"))
            return rendered_pages

        raise FallbackExtractionError(
            "No PDF page renderer (pypdfium2 or PyMuPDF) is available for PDF OCR.",
            filename=source.original_filename,
            stage="fallback:ocr",
        )

    def select_ocr_provider(self, config: ExtractionConfig) -> Any:
        """Select the first available OCR provider according to config order."""
        candidates = [config.ocr_config.primary_engine, *config.ocr_config.fallback_order]
        seen: set[str] = set()
        for name in candidates:
            if name in seen:
                continue
            seen.add(name)
            provider = self.registry.get_ocr_provider(name)
            if provider is not None and provider.is_available():
                return provider
        for provider in self.registry.ocr_providers.values():
            if provider.is_available():
                return provider
        return None

    def extract(self, source: DocumentSource, config: ExtractionConfig) -> ExtractionOutput:
        if not config.enable_ocr or not config.ocr_config.enabled:
            raise FallbackExtractionError(
                "OCR fallback is disabled by configuration.",
                filename=source.original_filename,
                stage="fallback:ocr",
            )
        ocr_provider = self.select_ocr_provider(config)
        if ocr_provider is None:
            raise FallbackExtractionError(
                "No available OCR provider found for PDF OCR fallback.",
                filename=source.original_filename,
                stage="fallback:ocr",
            )
        page_images = self.render_pdf_pages_as_png(source)
        units: list[ContentUnit] = []
        for index, image_bytes in enumerate(page_images, start=1):
            ocr_response = ocr_provider.extract_text(
                OcrRequest(
                    image_bytes=image_bytes,
                    mime_type="image/png",
                    languages=config.ocr_config.languages,
                    filename=f"{source.original_filename}#page-{index}",
                )
            )
            units.append(
                ContentUnit(
                    unit_key=f"page-{index}",
                    unit_type="page",
                    unit_index=index,
                    title=f"Page {index}",
                    text=ocr_response.text,
                    engine_name=f"ocr:{ocr_provider.provider_name}",
                )
            )
        return ExtractionOutput(
            units=units,
            engine_name=f"ocr:{ocr_provider.provider_name}",
            expected_unit_count=len(page_images),
        )
