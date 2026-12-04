"""OCR and Vision fallback strategies for image documents."""

from __future__ import annotations

from universal_docling.config import ExtractionConfig
from universal_docling.core.registry import ProviderRegistry
from universal_docling.exceptions import FallbackExtractionError
from universal_docling.models import (
    ContentUnit,
    DocumentSource,
    ExtractionOutput,
    VisualDescription,
)
from universal_docling.providers.base import OcrRequest, VisionRequest
from universal_docling.utils.mime_types import resolve_mime_type


class ImageOcrFallbackStrategy:
    """Fallback image extractor backed by a named OCR provider from the registry."""

    def __init__(self, ocr_provider_name: str, registry: ProviderRegistry) -> None:
        self.ocr_provider_name = ocr_provider_name
        self.registry = registry

    @property
    def strategy_name(self) -> str:
        return self.ocr_provider_name

    def is_available(self) -> bool:
        provider = self.registry.get_ocr_provider(self.ocr_provider_name)
        return provider is not None and provider.is_available()

    def extract(self, source: DocumentSource, config: ExtractionConfig) -> ExtractionOutput:
        if not config.enable_ocr or not config.ocr_config.enabled:
            raise FallbackExtractionError(
                "OCR extraction is disabled by configuration.",
                filename=source.original_filename,
                stage=f"fallback:{self.ocr_provider_name}",
            )
        provider = self.registry.get_ocr_provider(self.ocr_provider_name)
        if provider is None or not provider.is_available():
            raise FallbackExtractionError(
                f"OCR provider '{self.ocr_provider_name}' is not available.",
                filename=source.original_filename,
                stage=f"fallback:{self.ocr_provider_name}",
            )
        image_bytes = source.local_path.read_bytes()
        mime_type = resolve_mime_type(source.detected_format)
        response = provider.extract_text(
            OcrRequest(
                image_bytes=image_bytes,
                mime_type=mime_type,
                languages=config.ocr_config.languages,
                filename=source.original_filename,
            )
        )
        return ExtractionOutput(
            units=[
                ContentUnit(
                    unit_key="image-1",
                    unit_type="image",
                    unit_index=1,
                    title=source.original_filename,
                    text=response.text,
                    engine_name=f"ocr:{provider.provider_name}",
                    warnings=response.warnings,
                )
            ],
            engine_name=f"ocr:{provider.provider_name}",
            expected_unit_count=1,
        )


class ImageVisionFallbackStrategy:
    """Fallback or enrichment image extractor backed by a registered VisionProvider."""

    def __init__(self, registry: ProviderRegistry) -> None:
        self.registry = registry

    @property
    def strategy_name(self) -> str:
        return "vision"

    def is_available(self) -> bool:
        return bool(self.registry.vision_providers)

    def extract(self, source: DocumentSource, config: ExtractionConfig) -> ExtractionOutput:
        if not config.enable_vision:
            raise FallbackExtractionError(
                "Vision extraction is disabled by configuration.",
                filename=source.original_filename,
                stage="fallback:vision",
            )
        provider_name = (
            config.vision_config.provider
            if config.vision_config is not None
            else next(iter(self.registry.vision_providers.keys()), None)
        )
        if not provider_name or provider_name not in self.registry.vision_providers:
            raise FallbackExtractionError(
                f"Configured vision provider '{provider_name}' is not registered.",
                filename=source.original_filename,
                stage="fallback:vision",
            )
        provider = self.registry.get_vision_provider(provider_name)
        image_bytes = source.local_path.read_bytes()
        mime_type = resolve_mime_type(source.detected_format)
        response = provider.extract_visual_content(
            VisionRequest(
                image_bytes=image_bytes,
                mime_type=mime_type,
                filename=source.original_filename,
            )
        )
        return ExtractionOutput(
            units=[
                ContentUnit(
                    unit_key="image-1",
                    unit_type="image",
                    unit_index=1,
                    title=source.original_filename,
                    text=response.extracted_text or "",
                    visual_descriptions=[
                        VisualDescription(
                            label=source.original_filename,
                            description=response.description,
                            provider_name=response.provider_name,
                            extracted_text=response.extracted_text,
                        )
                    ],
                    engine_name=f"vision:{response.provider_name}",
                )
            ],
            engine_name=f"vision:{response.provider_name}",
            expected_unit_count=1,
        )
