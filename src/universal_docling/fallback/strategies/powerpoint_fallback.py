"""Traditional fallback strategy for PowerPoint presentations."""

from __future__ import annotations

import importlib.util

from universal_docling.config import ExtractionConfig
from universal_docling.core.registry import ProviderRegistry
from universal_docling.exceptions import (
    DocumentExtractionError,
    FallbackExtractionError,
)
from universal_docling.models import (
    ContentUnit,
    DocumentSource,
    ExtractionOutput,
    TableData,
    VisualDescription,
)
from universal_docling.observability.logging import get_logger
from universal_docling.providers.base import OcrProvider, OcrRequest

PPTX_LOGGER = get_logger("fallback.python_pptx")


class PythonPptxFallbackStrategy:
    """Fallback PPTX extractor preserving slide order, titles, text, tables, notes, and image OCR."""

    def __init__(self, registry: ProviderRegistry | None = None) -> None:
        self.registry = registry

    @property
    def strategy_name(self) -> str:
        return "python_pptx"

    def is_available(self) -> bool:
        return importlib.util.find_spec("pptx") is not None

    def extract(self, source: DocumentSource, config: ExtractionConfig) -> ExtractionOutput:
        if not self.is_available():
            raise FallbackExtractionError(
                "python-pptx is not installed. Install the 'office' extra.",
                filename=source.original_filename,
                stage="fallback:python_pptx",
            )
        try:
            from pptx import Presentation

            presentation = Presentation(str(source.local_path))
            units: list[ContentUnit] = []
            ocr_provider = self.select_ocr_provider(config)

            for index, slide in enumerate(presentation.slides, start=1):
                slide_title = (
                    slide.shapes.title.text.strip()
                    if slide.shapes.title and slide.shapes.title.text
                    else f"Slide {index}"
                )
                text_blocks: list[str] = []
                tables: list[TableData] = []
                visuals: list[VisualDescription] = []

                for shape in slide.shapes:
                    if shape.has_text_frame:
                        shape_text = shape.text_frame.text.strip()
                        if shape_text and shape_text != slide_title:
                            text_blocks.append(shape_text)
                    if shape.has_table:
                        rows = [
                            [cell.text.strip() for cell in row.cells]
                            for row in shape.table.rows
                        ]
                        non_empty = [row for row in rows if any(cell for cell in row)]
                        if non_empty:
                            tables.append(TableData(headers=non_empty[0], rows=non_empty[1:]))
                    if (
                        ocr_provider is not None
                        and config.enable_ocr
                        and getattr(shape, "shape_type", None) == 13
                    ):
                        try:
                            image_blob = shape.image.blob
                            ocr_resp = ocr_provider.extract_text(
                                OcrRequest(
                                    image_bytes=image_blob,
                                    languages=config.ocr_config.languages,
                                    filename=f"{source.original_filename}#slide-{index}",
                                )
                            )
                            if ocr_resp.text.strip():
                                visuals.append(
                                    VisualDescription(
                                        label=f"Slide {index} Image",
                                        description="Text extracted from embedded slide image via OCR.",
                                        provider_name=ocr_resp.provider_name,
                                        extracted_text=ocr_resp.text,
                                    )
                                )
                        except (DocumentExtractionError, OSError, RuntimeError, ValueError) as exc:
                            PPTX_LOGGER.warning(
                                "Slide %s embedded image OCR skipped: %s", index, exc
                            )

                speaker_notes: str | None = None
                if slide.has_notes_slide and slide.notes_slide.notes_text_frame:
                    notes_text = slide.notes_slide.notes_text_frame.text.strip()
                    if notes_text:
                        speaker_notes = notes_text

                units.append(
                    ContentUnit(
                        unit_key=f"slide-{index}",
                        unit_type="slide",
                        unit_index=index,
                        title=slide_title,
                        text="\n\n".join(text_blocks),
                        tables=tables,
                        visual_descriptions=visuals,
                        speaker_notes=speaker_notes,
                        engine_name=self.strategy_name,
                    )
                )

            return ExtractionOutput(
                units=units,
                engine_name=self.strategy_name,
                expected_unit_count=len(units),
            )
        except Exception as exc:
            raise FallbackExtractionError(
                f"python-pptx extraction failed: {exc}",
                filename=source.original_filename,
                stage="fallback:python_pptx",
            ) from exc

    def select_ocr_provider(self, config: ExtractionConfig) -> OcrProvider | None:
        if self.registry is None or not config.enable_ocr:
            return None
        for name in [config.ocr_config.primary_engine, *config.ocr_config.fallback_order]:
            provider = self.registry.get_ocr_provider(name)
            if provider is not None and provider.is_available():
                return provider
        return None
