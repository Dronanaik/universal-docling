"""Central registry for storage, vision, OCR, format, and fallback adapters."""

from __future__ import annotations

from typing import Any

from universal_docling.exceptions import (
    ProviderConfigurationError,
    StorageProviderError,
)
from universal_docling.models import FormatGroup
from universal_docling.providers.base import OcrProvider, VisionProvider
from universal_docling.storage.base import StorageProvider


class ProviderRegistry:
    """Dynamic registry decoupling the core pipeline from concrete provider implementations."""

    def __init__(self) -> None:
        self.storage_providers: dict[str, StorageProvider] = {}
        self.vision_providers: dict[str, VisionProvider] = {}
        self.ocr_providers: dict[str, OcrProvider] = {}
        self.format_extractors: dict[FormatGroup, Any] = {}
        self.fallback_strategies: dict[str, Any] = {}

    def register_storage_provider(self, name: str, provider: StorageProvider) -> None:
        """Register a storage provider adapter under a unique name."""
        if not name.strip():
            raise ProviderConfigurationError("Storage provider name must not be empty.")
        self.storage_providers[name] = provider

    def resolve_storage_provider(
        self, source: str, preferred_name: str | None = None
    ) -> StorageProvider:
        """Select a storage provider explicitly by name or by matching the source URI."""
        if preferred_name:
            provider = self.storage_providers.get(preferred_name)
            if provider is None:
                raise ProviderConfigurationError(
                    f"Storage provider '{preferred_name}' is not registered.",
                    stage="storage",
                )
            return provider

        for provider in self.storage_providers.values():
            if provider.supports_source(source):
                return provider

        raise StorageProviderError(
            f"No registered storage provider supports source '{source}'.",
            stage="storage",
        )

    def register_vision_provider(self, name: str, provider: VisionProvider) -> None:
        """Register an AI vision provider adapter."""
        if not name.strip():
            raise ProviderConfigurationError("Vision provider name must not be empty.")
        self.vision_providers[name] = provider

    def get_vision_provider(self, name: str) -> VisionProvider:
        """Retrieve a registered vision provider by name."""
        provider = self.vision_providers.get(name)
        if provider is None:
            raise ProviderConfigurationError(
                f"Vision provider '{name}' is not registered.",
                stage="vision",
            )
        return provider

    def register_ocr_provider(self, name: str, provider: OcrProvider) -> None:
        """Register an OCR provider adapter."""
        if not name.strip():
            raise ProviderConfigurationError("OCR provider name must not be empty.")
        self.ocr_providers[name] = provider

    def get_ocr_provider(self, name: str) -> OcrProvider | None:
        """Retrieve a registered OCR provider by name, or None if not registered."""
        return self.ocr_providers.get(name)

    def register_format_extractor(self, format_group: FormatGroup, extractor: Any) -> None:
        """Register a primary extraction strategy for a FormatGroup."""
        self.format_extractors[format_group] = extractor

    def get_format_extractor(self, format_group: FormatGroup) -> Any | None:
        """Return the registered extractor for a FormatGroup, if any."""
        return self.format_extractors.get(format_group)

    def register_fallback_strategy(self, name: str, strategy: Any) -> None:
        """Register a named fallback extractor strategy."""
        if not name.strip():
            raise ProviderConfigurationError("Fallback strategy name must not be empty.")
        self.fallback_strategies[name] = strategy

    def get_fallback_strategy(self, name: str) -> Any | None:
        """Return a registered fallback strategy by name, if any."""
        return self.fallback_strategies.get(name)
